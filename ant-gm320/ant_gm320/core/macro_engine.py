"""
Macro recording, editing, OEM bytecode compilation, and software playback engine
for the Ant Esports GM320.

Compiled macro format matches OEM firmware (GM320 RGB Setup.exe 0x4163b4..0x416b08):
- Header: uint16_le repeat_count
- Key/Mouse events: 2-byte frames [flags_and_delay_ticks, hid_code]
    MSB 0x80 set = Down, clear = Up; bits 6..0 = delay ticks (1..127)
    Mouse buttons use codes 0xF0..0xF4
- Relative XY move: 6-byte frame [delay_ticks, 0xF6, int16_le(dx), int16_le(dy)]
- Extra long delays: 2-byte [delay_ticks_1_127, 0x00]
"""

import struct
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Tuple

from PySide6.QtCore import QObject, Signal

from ant_gm320.core.usb_hid_keys import (
    MOUSE_ACTION_CODES,
    parse_hid_keycode,
)


@dataclass
class MacroEvent:
    event_type: str  # "key_down", "key_up", "mouse_click", "mouse_down", "mouse_up", "xy_move", "delay"
    key: str = ""
    button: str = ""
    delay_ms: int = 20
    dx: int = 0
    dy: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MacroEvent":
        valid = {f for f in cls.__dataclass_fields__}
        filtered = {k: v for k, v in data.items() if k in valid}
        return cls(**filtered)

    def display_text(self) -> str:
        if self.event_type == "key_down":
            return f"Key Down [{self.key.upper()}]"
        if self.event_type == "key_up":
            return f"Key Up [{self.key.upper()}]"
        if self.event_type == "mouse_down":
            return f"Mouse Down [{self.button.title()}]"
        if self.event_type == "mouse_up":
            return f"Mouse Up [{self.button.title()}]"
        if self.event_type == "mouse_click":
            return f"Mouse Click [{self.button.title()}]"
        if self.event_type == "xy_move":
            return f"Move Cursor (dx={self.dx:+d}, dy={self.dy:+d})"
        if self.event_type == "delay":
            return f"Delay: {self.delay_ms} ms"
        return "Unknown Event"


@dataclass
class Macro:
    name: str
    events: List[MacroEvent] = field(default_factory=list)
    cycle_mode: str = "until_released"  # "until_released", "until_clicked_again", "repeat_count"
    repeat_count: int = 1
    category: str = "Custom"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "cycle_mode": self.cycle_mode,
            "repeat_count": self.repeat_count,
            "category": self.category,
            "events": [e.to_dict() for e in self.events],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Macro":
        events = [MacroEvent.from_dict(e) for e in data.get("events", [])]
        return cls(
            name=data.get("name", "New Macro"),
            events=events,
            cycle_mode=data.get("cycle_mode", "until_released"),
            repeat_count=int(data.get("repeat_count", 1)),
            category=data.get("category", "Custom"),
        )

    def _emit_ticks(self, bytecode: bytearray, total_ticks: int, first_byte_code: Optional[int], base_frame: bytes) -> None:
        """Emit primary event frame with clamped 1..127 ticks plus trailing delay frames."""
        ticks = max(1, min(65535, total_ticks))
        head = min(127, ticks)
        if first_byte_code is not None:
            flag_byte = (0x80 if first_byte_code else 0x00) | head
            bytecode.append(flag_byte)
            bytecode.extend(base_frame)
        else:
            bytecode.append(head)
            bytecode.extend(base_frame)

        rem = ticks - head
        while rem > 0:
            chunk = min(127, rem)
            bytecode.extend([chunk, 0x00])
            rem -= chunk

    def compile_oem_bytecode(self, tick_divisor: int = 2) -> Tuple[bytes, int]:
        """
        Compile macro events into OEM GM320 EEPROM bytecode (0x4163b4..0x416b08).
        Returns (bytecode_bytes, repeat_mode_id) where repeat_mode_id is:
          0 = fixed repeat_count, 1 = toggle until clicked again, 2 = while pressed.
        """
        tick_div = max(1, int(tick_divisor))
        if self.cycle_mode == "until_released":
            rep_mode = 2
            hdr_repeat = 1
        elif self.cycle_mode == "until_clicked_again":
            rep_mode = 1
            hdr_repeat = 1
        else:
            rep_mode = 0
            hdr_repeat = max(1, min(65535, int(self.repeat_count)))

        bc = bytearray(struct.pack("<H", hdr_repeat))

        # Flatten click events into down/delay/up and fold explicit delays into preceding event
        raw_steps: List[Tuple[str, int, int, int, int]] = []  # (kind, code, dx, dy, delay_ms)
        for ev in self.events:
            if ev.event_type == "delay":
                if raw_steps:
                    kind, code, dx, dy, prev_d = raw_steps[-1]
                    raw_steps[-1] = (kind, code, dx, dy, prev_d + max(1, ev.delay_ms))
                else:
                    raw_steps.append(("delay", 0x00, 0, 0, max(1, ev.delay_ms)))
            elif ev.event_type == "key_down":
                sc = parse_hid_keycode(ev.key) or 0x04
                raw_steps.append(("down", sc, 0, 0, max(1, ev.delay_ms)))
            elif ev.event_type == "key_up":
                sc = parse_hid_keycode(ev.key) or 0x04
                raw_steps.append(("up", sc, 0, 0, max(1, ev.delay_ms)))
            elif ev.event_type == "mouse_down":
                mc = MOUSE_ACTION_CODES.get(ev.button.lower(), 0xF0)
                raw_steps.append(("down", mc, 0, 0, max(1, ev.delay_ms)))
            elif ev.event_type == "mouse_up":
                mc = MOUSE_ACTION_CODES.get(ev.button.lower(), 0xF0)
                raw_steps.append(("up", mc, 0, 0, max(1, ev.delay_ms)))
            elif ev.event_type == "mouse_click":
                mc = MOUSE_ACTION_CODES.get(ev.button.lower(), 0xF0)
                d = max(1, ev.delay_ms)
                raw_steps.append(("down", mc, 0, 0, d))
                raw_steps.append(("up", mc, 0, 0, d))
            elif ev.event_type == "xy_move":
                raw_steps.append(("xy", 0xF6, int(ev.dx), int(ev.dy), max(1, ev.delay_ms)))

        for kind, code, dx, dy, delay_ms in raw_steps:
            ticks = max(1, delay_ms // tick_div)
            if kind == "down":
                self._emit_ticks(bc, ticks, 1, bytes([code & 0xFF]))
            elif kind == "up":
                self._emit_ticks(bc, ticks, 0, bytes([code & 0xFF]))
            elif kind == "xy":
                head = min(127, ticks)
                bc.extend(struct.pack("<BBhh", head, 0xF6, dx, dy))
                rem = ticks - head
                while rem > 0:
                    c = min(127, rem)
                    bc.extend([c, 0x00])
                    rem -= c
            else:
                self._emit_ticks(bc, ticks, None, b"\x00")

        return bytes(bc), rep_mode

    def to_hardware_bytecode(self) -> bytes:
        """Return raw event bytecode stream (excluding 2-byte repeat header)."""
        compiled, _ = self.compile_oem_bytecode(tick_divisor=2)
        return compiled[2:]


class MacroRecorder(QObject):
    """High-precision event recorder emitting events with millisecond deltas."""
    event_recorded = Signal(MacroEvent)
    state_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_recording = False
        self._last_timestamp = 0.0
        self._events: List[MacroEvent] = []

    @property
    def is_recording(self) -> bool:
        return self._is_recording

    def start_recording(self):
        self._is_recording = True
        self._last_timestamp = time.perf_counter()
        self._events.clear()
        self.state_changed.emit(True)

    def stop_recording(self) -> List[MacroEvent]:
        self._is_recording = False
        self.state_changed.emit(False)
        return list(self._events)

    def record_key_event(self, event_type: str, key_name: str):
        if not self._is_recording:
            return
        now = time.perf_counter()
        delta_ms = int((now - self._last_timestamp) * 1000)
        self._last_timestamp = now

        if delta_ms > 5 and self._events:
            delay_event = MacroEvent(event_type="delay", delay_ms=delta_ms)
            self._events.append(delay_event)
            self.event_recorded.emit(delay_event)

        action_event = MacroEvent(event_type=event_type, key=key_name.lower())
        self._events.append(action_event)
        self.event_recorded.emit(action_event)

    def record_mouse_click(self, button_name: str):
        if not self._is_recording:
            return
        now = time.perf_counter()
        delta_ms = int((now - self._last_timestamp) * 1000)
        self._last_timestamp = now

        if delta_ms > 5 and self._events:
            delay_event = MacroEvent(event_type="delay", delay_ms=delta_ms)
            self._events.append(delay_event)
            self.event_recorded.emit(delay_event)

        action_event = MacroEvent(event_type="mouse_click", button=button_name.lower())
        self._events.append(action_event)
        self.event_recorded.emit(action_event)
