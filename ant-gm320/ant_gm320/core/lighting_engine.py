"""
Custom Dynamic & Reactive Lighting Engine for Ant Esports GM320.

Generates smooth software-driven RGB frames over HID Opcode 0x13/0x14
without wearing onboard EEPROM flash, while sharing color calculation logic
with the Qt live mouse preview.
"""

import glob
import math
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QThread, Signal


def _lerp_rgb(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _hsv_to_rgb(h: float, s: float, v: float) -> Tuple[int, int, int]:
    h = h % 1.0
    i = int(h * 6.0)
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    r, g, b = [
        (v, t, p),
        (q, v, p),
        (p, v, t),
        (p, q, v),
        (t, p, v),
        (v, p, q),
    ][i % 6]
    return int(r * 255), int(g * 255), int(b * 255)


def _read_cpu_temp_celsius() -> Optional[float]:
    """Read Linux thermal zone sysfs temperature if exposed."""
    for p in sorted(glob.glob("/sys/class/thermal/thermal_zone*/temp")):
        try:
            with open(p, "r", encoding="utf-8") as f:
                val = int(f.read().strip())
            if val > 1000:
                return val / 1000.0
            if val > 0:
                return float(val)
        except OSError:
            continue
    return None


def sample_custom_lighting_rgb(
    custom_cfg: Dict[str, Any],
    elapsed_ms: float,
    burst_level: float = 0.0,
    dpi_cfg: Optional[Dict[str, Any]] = None,
) -> Tuple[int, int, int]:
    """
    Compute the current (R, G, B) frame for any Custom Lighting preset/builder config.
    Shared between live UI preview and hardware USB streamer.
    """
    effect = custom_cfg.get("effect", "keyframe_wave")
    speed = max(0.1, float(custom_cfg.get("speed", 1.0)))
    bright_scale = max(0.0, min(1.0, float(custom_cfg.get("brightness", 100)) / 100.0))
    keyframes = custom_cfg.get("keyframes", [])

    r = g = b = 0

    if effect == "keyframe_wave" and keyframes:
        scaled_ms = elapsed_ms * speed
        total_dur = sum(max(50, int(kf.get("duration_ms", 800))) for kf in keyframes)
        pos = scaled_ms % max(1, total_dur)
        accum = 0.0
        for idx, kf in enumerate(keyframes):
            dur = max(50, int(kf.get("duration_ms", 800)))
            if pos <= accum + dur or idx == len(keyframes) - 1:
                c1 = tuple(kf.get("color", [0, 229, 255])[:3])
                c2 = tuple(keyframes[(idx + 1) % len(keyframes)].get("color", [0, 229, 255])[:3])
                frac = (pos - accum) / dur
                if kf.get("transition", "smooth") == "step":
                    r, g, b = int(c1[0]), int(c1[1]), int(c1[2])
                else:
                    r, g, b = _lerp_rgb(c1, c2, frac)
                break
            accum += dur

    elif effect == "gradient_flow":
        hue = ((elapsed_ms * speed) / 4000.0) % 1.0
        r, g, b = _hsv_to_rgb(hue, 1.0, 1.0)

    elif effect == "dpi_reactive":
        dpi_cfg = dpi_cfg or {}
        stages = dpi_cfg.get("stages", [])
        active = int(dpi_cfg.get("active_stage", 0))
        if 0 <= active < len(stages):
            base = tuple(stages[active].get("color", [0, 229, 255])[:3])
        else:
            base = (0, 229, 255)
        if burst_level > 0.01:
            r, g, b = _lerp_rgb(base, (255, 255, 255), burst_level)
        else:
            r, g, b = int(base[0]), int(base[1]), int(base[2])

    elif effect == "click_burst":
        base = tuple(keyframes[0].get("color", [10, 40, 80])[:3]) if keyframes else (10, 40, 80)
        burst_c = tuple(keyframes[1].get("color", [0, 229, 255])[:3]) if len(keyframes) > 1 else (0, 229, 255)
        r, g, b = _lerp_rgb(base, burst_c, burst_level)

    elif effect == "system_temp":
        temp = _read_cpu_temp_celsius() or 45.0
        norm = max(0.0, min(1.0, (temp - 35.0) / 50.0))  # 35C=cyan/green -> 85C=red
        if norm < 0.5:
            r, g, b = _lerp_rgb((0, 229, 255), (255, 200, 0), norm * 2.0)
        else:
            r, g, b = _lerp_rgb((255, 200, 0), (255, 20, 40), (norm - 0.5) * 2.0)
    else:
        hue = ((elapsed_ms * speed) / 5000.0) % 1.0
        r, g, b = _hsv_to_rgb(hue, 0.9, 1.0)

    # Apply click burst boost if applicable on non-click-burst modes
    if effect not in ("click_burst", "dpi_reactive") and burst_level > 0.05:
        r, g, b = _lerp_rgb((r, g, b), (255, 255, 255), burst_level * 0.5)

    return (
        max(0, min(255, int(r * bright_scale))),
        max(0, min(255, int(g * bright_scale))),
        max(0, min(255, int(b * bright_scale))),
    )


class CustomLightingWorker(QThread):
    """Background streamer for Custom Software Lighting effects via Opcode 0x13/0x14."""

    frame_emitted = Signal(int, int, int)
    status_changed = Signal(bool, str)

    def __init__(self, driver, parent=None):
        super().__init__(parent)
        self.driver = driver
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._custom_cfg: Dict[str, Any] = {}
        self._dpi_cfg: Dict[str, Any] = {}
        self._burst_level = 0.0

    def configure(self, custom_cfg: Dict[str, Any], dpi_cfg: Optional[Dict[str, Any]] = None) -> None:
        with self._lock:
            self._custom_cfg = dict(custom_cfg)
            if dpi_cfg is not None:
                self._dpi_cfg = dict(dpi_cfg)

    def trigger_burst(self, strength: float = 1.0) -> None:
        with self._lock:
            self._burst_level = max(self._burst_level, min(1.0, strength))

    def start(self, priority=QThread.Priority.InheritPriority) -> None:
        self._stop_event.clear()
        super().start(priority)

    def stop(self) -> None:
        self._stop_event.set()
        self.wait(3000)

    def run(self) -> None:
        if self._stop_event.is_set():
            return

        self.driver.set_audio_mode()
        self.status_changed.emit(True, "Custom live lighting active")

        start_ts = time.perf_counter()
        last_sent: Optional[Tuple[int, int, int]] = None

        try:
            while not self._stop_event.is_set():
                with self._lock:
                    cfg = dict(self._custom_cfg)
                    dpi_cfg = dict(self._dpi_cfg)
                    burst = self._burst_level
                    self._burst_level = max(0.0, burst - 0.12)

                fps = max(5, min(40, int(cfg.get("fps", 25))))
                elapsed_ms = (time.perf_counter() - start_ts) * 1000.0
                r, g, b = sample_custom_lighting_rgb(cfg, elapsed_ms, burst_level=burst, dpi_cfg=dpi_cfg)

                self.frame_emitted.emit(r, g, b)
                if (r, g, b) != last_sent:
                    stage = int(dpi_cfg.get("active_stage", 0)) if dpi_cfg else 0
                    self.driver.send_live_led(stage, r, g, b)
                    last_sent = (r, g, b)

                if self._stop_event.wait(timeout=1.0 / fps):
                    break
        finally:
            try:
                self.driver.restore_hardware_mode()
            except Exception:
                pass
            self.status_changed.emit(False, "Custom live lighting stopped")
