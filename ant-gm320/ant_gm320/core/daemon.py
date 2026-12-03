"""
Zero-Polling Event-Driven Background Daemon & System Tray Service for Ant Esports GM320.

Features:
- Listens via QSocketNotifier (kernel epoll/select wakeup, zero CPU polling!) on:
  1. GM320 UsagePage 0xFF00 hidraw input interface for vendor button/profile events [0xF0+slot, state]
  2. Optional X11 root PropertyChangeMask (_NET_ACTIVE_WINDOW) for window-focus auto-profiles
- Executes user-configured Linux/X11 shell commands on remapped mouse buttons.
- Provides instant live LED On <-> Off toggle via HID Opcode 0x13 (restoring exact mode/brightness).
- Integrates smoothly with CustomLightingWorker and System Tray UI.
"""

import os
import subprocess
from typing import Any, Dict, Optional

from PySide6.QtCore import QObject, QSocketNotifier, Signal

from ant_gm320.core.protocol import HW_SLOT_TO_BUTTON_KEY


class GM320EventDaemon(QObject):
    """
    Event-driven listener for GM320 vendor HID events (0xFF00) and X11 active window changes.
    Runs inside Qt's event loop via QSocketNotifier with zero idle polling.
    """

    led_toggled = Signal(bool)       # True = LEDs turned Off, False = Restored On
    profile_auto_switched = Signal(str)
    button_event_received = Signal(str, int)  # (button_key, raw_state)
    action_executed = Signal(str)

    def __init__(self, driver, config_mgr, lighting_worker=None, parent=None):
        super().__init__(parent)
        self.driver = driver
        self.config_mgr = config_mgr
        self.lighting_worker = lighting_worker

        self._hid_fd: Optional[int] = None
        self._hid_notifier: Optional[QSocketNotifier] = None

        self._x11_disp = None
        self._x11_notifier: Optional[QSocketNotifier] = None

        self._led_is_off = False
        self._active = False

    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def led_is_off(self) -> bool:
        return self._led_is_off

    def start(self) -> bool:
        """Attach event-driven socket notifiers."""
        if self._active:
            return True

        self._attach_hidraw_notifier()
        self._attach_x11_notifier()
        self._active = True
        return True

    def stop(self) -> None:
        """Cleanly detach socket notifiers and close open descriptors."""
        self._active = False
        if self._hid_notifier:
            self._hid_notifier.setEnabled(False)
            self._hid_notifier.deleteLater()
            self._hid_notifier = None
        if self._hid_fd is not None:
            try:
                os.close(self._hid_fd)
            except OSError:
                pass
            self._hid_fd = None

        if self._x11_notifier:
            self._x11_notifier.setEnabled(False)
            self._x11_notifier.deleteLater()
            self._x11_notifier = None
        if self._x11_disp is not None:
            try:
                self._x11_disp.close()
            except Exception:
                pass
            self._x11_disp = None

    def reattach_hid(self) -> None:
        """Re-scan and attach UsagePage 0xFF00 input node after USB reconnect."""
        if self._hid_notifier:
            self._hid_notifier.setEnabled(False)
            self._hid_notifier.deleteLater()
            self._hid_notifier = None
        if self._hid_fd is not None:
            try:
                os.close(self._hid_fd)
            except OSError:
                pass
            self._hid_fd = None
        if self._active:
            self._attach_hidraw_notifier()

    def _attach_hidraw_notifier(self) -> None:
        self.driver.find_device()
        in_path = self.driver.input_device_path
        if not in_path or not os.path.exists(in_path):
            return
        try:
            fd = os.open(in_path, os.O_RDONLY | os.O_NONBLOCK)
            self._hid_fd = fd
            self._hid_notifier = QSocketNotifier(fd, QSocketNotifier.Type.Read, self)
            self._hid_notifier.activated.connect(self._on_hid_readable)
        except OSError:
            self._hid_fd = None

    def _on_hid_readable(self, fd: int) -> None:
        try:
            while True:
                data = os.read(fd, 64)
                if not data:
                    break
                self.process_vendor_packet(data)
        except BlockingIOError:
            pass
        except OSError:
            self.reattach_hid()

    def process_vendor_packet(self, data: bytes) -> None:
        """
        Parse OEM UsagePage 0xFF00 notification packet (0x41b7xx):
        Byte 1 (0xF0..0xF8): hardware button event, Byte 2 (>0x80 press, 0x80 release).
        Also triggers click bursts for reactive custom lighting.
        """
        if len(data) < 3:
            return

        # Find marker byte 0xF0..0xF9 depending on report ID presence
        marker = data[1] if data[0] in (0x04, 0x05, 0x06, 0x07) else data[0]
        state = data[2] if data[0] in (0x04, 0x05, 0x06, 0x07) else data[1]

        if not (0xF0 <= marker <= 0xF8):
            return

        hw_slot = marker - 0xF0
        btn_key = HW_SLOT_TO_BUTTON_KEY.get(hw_slot)
        if not btn_key:
            return

        is_press = state > 0x80
        self.button_event_received.emit(btn_key, state)

        if not is_press:
            return

        if self.lighting_worker and self.lighting_worker.isRunning():
            self.lighting_worker.trigger_burst(1.0)

        profile = self.config_mgr.current_profile
        action = profile.get("buttons", {}).get(btn_key)
        self._dispatch_button_action(action)

    def _dispatch_button_action(self, action: Any) -> None:
        if isinstance(action, int):
            if action == 0x45:
                self.cycle_profile_next()
            elif 0x41 <= action <= 0x44:
                names = list(self.config_mgr.profiles.keys())
                idx = action - 0x41
                if 0 <= idx < len(names):
                    self.switch_to_profile(names[idx])
            return

        if isinstance(action, str):
            if action == "led_toggle_live":
                self.toggle_led_live()
            elif action.startswith("linux_cmd:"):
                self._run_linux_command(action.split(":", 1)[1])
            return

        if isinstance(action, dict):
            atype = action.get("type")
            if atype == "led_toggle" and action.get("mode", "hardware") == "live":
                self.toggle_led_live()
            elif atype == "linux_action":
                cmd = action.get("command", "").strip()
                if cmd:
                    self._run_linux_command(cmd)

    def cycle_profile_next(self) -> Optional[str]:
        """Cycle to the next configured profile and update mouse lighting live."""
        names = list(self.config_mgr.profiles.keys())
        if not names:
            return None
        cur = self.config_mgr.active_profile_name
        idx = (names.index(cur) + 1) % len(names) if cur in names else 0
        return self.switch_to_profile(names[idx])

    def switch_to_profile(self, target_profile: str) -> Optional[str]:
        if target_profile not in self.config_mgr.profiles:
            return None
        self.config_mgr.set_active_profile(target_profile)
        led = self.config_mgr.current_profile.get("lighting", {})
        self._led_is_off = int(led.get("mode", 7)) in (13, 14)
        self.driver.send_live_lighting(
            mode=int(led.get("mode", 7)),
            speed=int(led.get("speed", 4)),
            brightness=int(led.get("brightness", 4)),
            symmetry=bool(led.get("symmetry", False)),
            direction_ccw=led.get("direction", "cw") == "ccw",
            single_color=bool(led.get("single_color", False)),
        )
        self.profile_auto_switched.emit(target_profile)
        return target_profile

    def toggle_led_live(self) -> bool:
        """Toggle mouse lighting On <-> Off immediately via Opcode 0x13."""
        led_cfg = self.config_mgr.current_profile.get("lighting", {})
        if not self._led_is_off:
            self.driver.send_live_lighting(mode=13, speed=7, brightness=0)
            self._led_is_off = True
        else:
            mode = int(led_cfg.get("mode", 7))
            if mode in (13, 14):
                mode = int(led_cfg.get("last_active_mode", 7))
            speed = int(led_cfg.get("speed", 4))
            bright = int(led_cfg.get("brightness", 4))
            symm = bool(led_cfg.get("symmetry", False))
            ccw = led_cfg.get("direction", "cw") == "ccw"
            single = bool(led_cfg.get("single_color", False))
            self.driver.send_live_lighting(
                mode=mode,
                speed=speed,
                brightness=bright,
                symmetry=symm,
                direction_ccw=ccw,
                single_color=single,
            )
            self._led_is_off = False
        self.led_toggled.emit(self._led_is_off)
        return self._led_is_off

    def _run_linux_command(self, cmd: str) -> None:
        if not cmd:
            return
        try:
            subprocess.Popen(cmd, shell=True, start_new_session=True)
            self.action_executed.emit(cmd)
        except Exception:
            pass

    def _attach_x11_notifier(self) -> None:
        """Subscribe to X11 _NET_ACTIVE_WINDOW changes (100% event-driven, zero polling)."""
        rules = self.config_mgr.daemon.get("auto_profile_rules", [])
        if not rules or not os.environ.get("DISPLAY"):
            return
        try:
            from Xlib import X, display

            disp = display.Display()
            root = disp.screen().root
            root.change_attributes(event_mask=X.PropertyChangeMask)
            self._net_active_atom = disp.intern_atom("_NET_ACTIVE_WINDOW")
            disp.flush()
            self._x11_disp = disp
            self._x11_notifier = QSocketNotifier(disp.fileno(), QSocketNotifier.Type.Read, self)
            self._x11_notifier.activated.connect(self._on_x11_event)
        except Exception:
            self._x11_disp = None

    def _on_x11_event(self, _fd: int) -> None:
        if not self._x11_disp:
            return
        try:
            while self._x11_disp.pending_events():
                ev = self._x11_disp.next_event()
                if hasattr(ev, "atom") and ev.atom == getattr(self, "_net_active_atom", None):
                    self._check_active_window_profile()
        except Exception:
            pass

    def _check_active_window_profile(self) -> None:
        rules = self.config_mgr.daemon.get("auto_profile_rules", [])
        if not rules or not self._x11_disp:
            return
        try:
            root = self._x11_disp.screen().root
            prop = root.get_full_property(self._net_active_atom, 0)
            if not prop or not prop.value:
                return
            win_id = prop.value[0]
            if not win_id:
                return
            win = self._x11_disp.create_resource_object("window", win_id)
            wm_class = win.get_wm_class() or ()
            wm_name = win.get_wm_name() or ""
            haystack = " ".join([str(c) for c in wm_class] + [str(wm_name)]).lower()

            for rule in rules:
                pattern = str(rule.get("match", "")).strip().lower()
                target_profile = rule.get("profile")
                if pattern and target_profile in self.config_mgr.profiles and pattern in haystack:
                    if target_profile != self.config_mgr.active_profile_name:
                        self.config_mgr.set_active_profile(target_profile)
                        led = self.config_mgr.current_profile.get("lighting", {})
                        self.driver.send_live_lighting(
                            mode=int(led.get("mode", 7)),
                            speed=int(led.get("speed", 4)),
                            brightness=int(led.get("brightness", 4)),
                            symmetry=bool(led.get("symmetry", False)),
                            direction_ccw=led.get("direction", "cw") == "ccw",
                            single_color=bool(led.get("single_color", False)),
                        )
                        self.profile_auto_switched.emit(target_profile)
                    break
        except Exception:
            pass
