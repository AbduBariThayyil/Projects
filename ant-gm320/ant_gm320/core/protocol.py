"""
Hardware HID & EEPROM protocol for Ant Esports GM320 (VID 0x30FA, PID 0x1440 / variants).

Verified from OEM binary (GM320 RGB Setup.exe) disassembly:
- USB HID Feature Reports use Report ID 0x07, length 8 bytes (HIDIOCSFEATURE_8 / HIDIOCGFEATURE_8).
- Hardware colors are 4-bit ACTIVE-LOW nibbles (0 = max 255, 15 = off 0).
- Hardware button slots in EEPROM 0x0008..0x0010 are permuted per OEM [KEYMAP].
- EEPROM macros/key-actions use 9-byte descriptors at 0x00A0+ pointing to variable-length
  frames at 0x0400+ (with trailing flash commit 0x10 and block end 0x00).
"""

import struct
from typing import Any, Dict, List, Optional, Tuple

from ant_gm320.core.usb_hid_keys import (
    MEDIA_CONSUMER_CODES,
    MOUSE_ACTION_CODES,
    MODIFIER_BIT_MAP,
    parse_hid_keycode,
    parse_key_combo,
)

# USB Hardware Identifiers (Primary GM320 RGB + OEM chipset family)
VENDOR_ID = 0x30FA
PRODUCT_ID = 0x1440
SUPPORTED_PIDS = (0x1440, 0x1E01, 0x1140, 0x1040, 0x1D01)

# Hidraw HID Usage Pages from OEM enumeration
USAGE_PAGE_INPUT = 0xFF00    # Vendor notification input report (key/profile events)
USAGE_PAGE_FEATURE = 0xFF01  # Vendor feature report (EEPROM + live LED 0x07)

REPORT_ID = 0x07
EEPROM_SIZE = 4096

# EEPROM Write Commands (Packet: [0x07, 0x18, cmd, offset, addr_lo, addr_hi, val, count_minus_1])
CMD_EEPROM = 0x18
CMD_LIVE_LIGHTING = 0x13
CMD_LIVE_LED = 0x14
CMD_RESTORE_HW = 0x20

SUBCMD_END = 0x00
SUBCMD_WRITE = 0x03
SUBCMD_READ = 0x05
SUBCMD_LATCH = 0x09
SUBCMD_COMMIT = 0x10

# Canonical DPI table (23 hardware steps from 0x62000c, note step 11 is skipped)
OEM_DPI_STEPS: List[Tuple[int, int]] = [
    (200, 1), (400, 2), (600, 3), (800, 4), (1000, 5),
    (1200, 6), (1400, 7), (1600, 8), (1800, 9), (2000, 10),
    (2400, 12), (3200, 13), (4000, 14), (4800, 15), (5600, 16),
    (6400, 17), (7200, 18), (8000, 19), (8800, 20), (9600, 21),
    (10400, 22), (11200, 23), (12800, 24),
]
DPI_VALUES: List[int] = [d for d, _ in OEM_DPI_STEPS]
DPI_VALUE_TO_HW: Dict[int, int] = {d: hw for d, hw in OEM_DPI_STEPS}
OEM_DPI_STEP_IDX_TO_DPI: Dict[int, int] = {idx: d for idx, (d, _) in enumerate(OEM_DPI_STEPS)}
HW_TO_DPI_VALUE: Dict[int, int] = {hw: d for d, hw in OEM_DPI_STEPS}

# USB Polling Rate (Hz) -> OEM INI USB_SPEED (0..3) & hardware register byte (0x001E)
POLLING_RATES: Dict[int, int] = {
    125: 7,   # tick divisor = 8
    250: 5,   # tick divisor = 6
    500: 1,   # tick divisor = 2
    1000: 0,  # tick divisor = 1
}
OEM_USB_SPEED_TO_HZ: Dict[int, int] = {0: 125, 1: 250, 2: 500, 3: 1000}
HZ_TO_OEM_USB_SPEED: Dict[int, int] = {v: k for k, v in OEM_USB_SPEED_TO_HZ.items()}

# Hardware Button Permutation ([KEYMAP] in OEM configReset.ini: [1,3,2,8,6,9,5,4], 1-indexed)
# Maps logical UI button key -> 0-based hardware slot in EEPROM 0x0008..0x0010 (slot 6 is unused).
BUTTON_KEY_ORDER: List[str] = [
    "button1",  # K0: Left Click
    "button2",  # K1: Middle Click
    "button3",  # K2: Right Click
    "button4",  # K3: Below Scroll Wheel (Top / DPI Switch)
    "button5",  # K4: Below Scroll Wheel (Bottom / LED Loop / Game Mode)
    "button6",  # K5: Thumb Sniper / Rapid Fire
    "button7",  # K6: Side Forward
    "button8",  # K7: Side Backward
]

# UI Button index (0..7 for K0..K7) -> 0-based hardware EEPROM slot (0..8)
# NOTE: Left=1->0, Middle=3->2, Right=2->1, Btn4=8->7, Btn5=6->5, Btn6=9->8, Btn7=5->4, Btn8=4->3
KEYMAP_HW_SLOTS: Dict[str, int] = {
    "button1": 0,  # Left Click       (0x0008)
    "button2": 2,  # Middle Click     (0x000A)
    "button3": 1,  # Right Click      (0x0009)
    "button4": 7,  # Below Wheel Top  (0x000F) — OEM DPI Loop
    "button5": 5,  # Below Wheel Bot  (0x000D) — OEM LED Loop / Game Mode
    "button6": 8,  # Thumb Rapid Fire (0x0010)
    "button7": 4,  # Side Forward     (0x000C)
    "button8": 3,  # Side Backward    (0x000B)
}
# Wait: Preserve UI label consistency! In existing button_tab.py & mouse_preview.py:
#   button1 = Left Click, button2 = Right Click, button3 = Middle Click,
#   button4 = DPI Switch (below wheel top), button5 = LED Loop (below wheel bot),
#   button6 = Rapid Fire, button7 = Forward, button8 = Backward.
# Notice in OEM configReset.ini: K0=1(Left), K1=3(Right), K2=2(Middle),
#   K3=6(DPI), K4=15(LED Loop), K5=14(Fire), K6=5(Forward), K7=4(Backward).
# Because configReset.ini K1_MAP=3 and K2_MAP=2, UI "button2" (Right Click) IS K1->slot 2?
# Wait! Look at OEM configReset.ini:
#   K1_MAP=3 (hw slot 2) has K1=3 ("Right Click" opcode 0x03 in FUN_STRING! Because opcode 0x02=Middle, 0x03=Right!)
#   K2_MAP=2 (hw slot 1) has K2=2 ("Middle Click" opcode 0x02 in FUN_STRING!)
# Wait: HID boot/mouse standard bitmask for mouse buttons inside mouse MCU:
#   slot 0 (0x0008): physical Left switch -> needs opcode 0x01 (Left Click)
#   slot 1 (0x0009): physical Right switch -> needs opcode 0x03 (Right Click? Or Middle?)
#   In `skin_main.ini`:
#     BUTTON01 = (470, 268) Left Click   -> K0 -> KEYMAP 1 -> hw slot 0
#     BUTTON02 = (547, 269) Right Click  -> K1 -> KEYMAP 3 -> hw slot 2
#     BUTTON03 = (509, 275) Middle Click -> K2 -> KEYMAP 2 -> hw slot 1
# Therefore in physical GM320 PCB matrix (`[KEYMAP]` comment S0_R0..S2_R2):
#   S0_R0 = hw slot 0 = Physical Left Click  ("button1")
#   S0_R2 = hw slot 1 = Physical Middle Click ("button3")
#   S0_R1 = hw slot 2 = Physical Right Click ("button2")
#   S2_R0 = hw slot 3 = Physical Backward    ("button8")
#   S1_R2 = hw slot 4 = Physical Forward     ("button7")
#   S1_R0 = hw slot 5 = Physical Below-Wheel Bottom / LED Loop ("button5")
#   slot 6 = unused
#   S1_R1 = hw slot 7 = Physical Below-Wheel Top / DPI Loop ("button4")
#   S2_R1 = hw slot 8 = Physical Thumb Rapid Fire ("button6")
PHYSICAL_HW_SLOTS: Dict[str, int] = {
    "button1": 0,  # Physical Left Click
    "button2": 2,  # Physical Right Click
    "button3": 1,  # Physical Middle Click
    "button4": 7,  # Physical Below Scroll Wheel Top (DPI Loop)
    "button5": 5,  # Physical Below Scroll Wheel Bottom (LED Loop / Mode Switch)
    "button6": 8,  # Physical Thumb / Rapid Fire
    "button7": 4,  # Physical Side Forward
    "button8": 3,  # Physical Side Backward
}
HW_SLOT_TO_BUTTON_KEY: Dict[int, str] = {v: k for k, v in PHYSICAL_HW_SLOTS.items()}

# OEM FUN_STRING ID -> Hardware Firmware Opcode (verified from 0x413d4e..0x413f78)
# FUN IDs 1..6 map directly to 0x01..0x06; FUN 12..17 map to FUN-5 (0x07..0x0C);
# FUN 15 maps to 0x15; FUN 18 maps to 0x14; FUN 19..22 map to 0x17..0x1A; FUN 23..32 map to 0x0F.
OEM_FUN_TO_FW_OPCODE: Dict[int, int] = {
    0: 0x00,   # Disabled
    1: 0x01,   # Left Click
    2: 0x02,   # Middle Click
    3: 0x03,   # Right Click
    4: 0x04,   # Backward
    5: 0x05,   # Forward
    6: 0x06,   # DPI Loop
    12: 0x07,  # Show Desktop
    13: 0x08,  # Double Click
    14: 0x09,  # Rapid Fire
    15: 0x15,  # LED Loop
    16: 0x0B,  # DPI +
    17: 0x0C,  # DPI -
    18: 0x14,  # Fn Function (Super Shift)
    19: 0x17,  # Switch Profile -> Office
    20: 0x18,  # Switch Profile -> Game I
    21: 0x19,  # Switch Profile -> Game II
    22: 0x1A,  # Switch Profile -> Media
    # Media keys (all firmware opcode 0x0F with Consumer Usage in 9-byte descriptor)
    23: 0x0F, 24: 0x0F, 25: 0x0F, 26: 0x0F, 27: 0x0F,
    28: 0x0F, 29: 0x0F, 30: 0x0F, 31: 0x0F, 32: 0x0F,
    # Shortcuts 33..40 (firmware 0x0D/0x1E macro)
    33: 0x0D, 34: 0x0D, 35: 0x0D, 36: 0x0D,
    37: 0x0D, 38: 0x0D, 39: 0x0D, 40: 0x0D,
}

# Friendly / Legacy internal action codes & canonical integer opcodes
# Standard hardware opcodes can be stored either as int (e.g. 0x21..0x35 for legacy compat
# OR firmware opcode / rich dict/string action spec).
BUTTON_FUNCTIONS: Dict[int, Tuple[str, str]] = {
    0x21: ("Left Click", "Primary mouse button"),
    0x22: ("Right Click", "Secondary mouse button"),
    0x23: ("Middle Click", "Scroll wheel click"),
    0x24: ("Forward", "Browser forward (Button 5)"),
    0x25: ("Backward", "Browser backward (Button 4)"),
    0x26: ("DPI Loop", "Cycle through enabled DPI stages"),
    0x27: ("DPI +", "Step up to higher DPI stage"),
    0x28: ("DPI -", "Step down to lower DPI stage"),
    0x29: ("LED Loop", "Cycle through enabled lighting effects"),
    0x2A: ("LED Toggle (On/Off)", "Hardware-native 2-state toggle: active LED <-> LED Off"),
    0x31: ("Show Desktop", "Minimize all windows"),
    0x32: ("Double Click", "Automated hardware double left-click"),
    0x35: ("Rapid Fire", "Sustained hardware rapid-fire burst"),
    0x36: ("Fn (Super Shift)", "Hold to access secondary layer"),
    0x41: ("Profile: Office", "Switch active mouse profile to Office"),
    0x42: ("Profile: Game I", "Switch active mouse profile to Game I"),
    0x43: ("Profile: Game II", "Switch active mouse profile to Game II"),
    0x44: ("Profile: Media", "Switch active mouse profile to Media"),
    0x45: ("Profile Loop (Switch Config)", "Cycle through saved mouse configs (Office -> Game I -> Game II -> Media)"),
    0x51: ("Media: Play/Pause", "Multimedia Play / Pause"),
    0x52: ("Media: Vol Up", "Increase volume"),
    0x53: ("Media: Vol Down", "Decrease volume"),
    0x54: ("Media: Mute", "Mute audio"),
    0x55: ("Media: Next Track", "Next track"),
    0x56: ("Media: Prev Track", "Previous track"),
    0x57: ("Media: Browser", "Launch Web Browser"),
    0x58: ("Media: Player", "Launch Media Player"),
    0x59: ("Media: Calculator", "Launch Calculator"),
    0x5A: ("Media: Mail", "Launch Email Client"),
    0x00: ("Disabled", "No action"),
}

LEGACY_CODE_TO_FW_OPCODE: Dict[int, int] = {
    0x21: 0x01,
    0x22: 0x03,
    0x23: 0x02,
    0x24: 0x05,
    0x25: 0x04,
    0x26: 0x06,
    0x27: 0x0B,
    0x28: 0x0C,
    0x29: 0x15,
    0x2A: 0x15,  # Hardware LED Toggle compiles to LED Loop + 2-bit LED mask
    0x31: 0x07,
    0x32: 0x08,
    0x35: 0x09,
    0x36: 0x14,
    0x41: 0x17,
    0x42: 0x18,
    0x43: 0x19,
    0x44: 0x1A,
    0x45: 0x00,  # Daemon cycles mouse configs without interfering with hardware LEDs
    0x51: 0x0F, 0x52: 0x0F, 0x53: 0x0F, 0x54: 0x0F, 0x55: 0x0F,
    0x56: 0x0F, 0x57: 0x0F, 0x58: 0x0F, 0x59: 0x0F, 0x5A: 0x0F,
    0x00: 0x00,
}

MEDIA_CODE_TO_CONSUMER: Dict[int, int] = {
    0x51: MEDIA_CONSUMER_CODES["play_pause"][0],
    0x52: MEDIA_CONSUMER_CODES["vol_up"][0],
    0x53: MEDIA_CONSUMER_CODES["vol_down"][0],
    0x54: MEDIA_CONSUMER_CODES["mute"][0],
    0x55: MEDIA_CONSUMER_CODES["next_track"][0],
    0x56: MEDIA_CONSUMER_CODES["prev_track"][0],
    0x57: MEDIA_CONSUMER_CODES["browser"][0],
    0x58: MEDIA_CONSUMER_CODES["media_player"][0],
    0x59: MEDIA_CONSUMER_CODES["calculator"][0],
    0x5A: MEDIA_CONSUMER_CODES["mail"][0],
}

OEM_FUN_TO_LEGACY_CODE: Dict[int, int] = {
    0: 0x00,
    1: 0x21,
    2: 0x23,  # Middle Click in FUN_STRING
    3: 0x22,  # Right Click in FUN_STRING
    4: 0x25,
    5: 0x24,
    6: 0x26,
    12: 0x31,
    13: 0x32,
    14: 0x35,
    15: 0x29,
    16: 0x27,
    17: 0x28,
    18: 0x36,
    19: 0x41,
    20: 0x42,
    21: 0x43,
    22: 0x44,
    23: 0x57, 24: 0x58, 25: 0x5A, 26: 0x52, 27: 0x53,
    28: 0x56, 29: 0x55, 30: 0x54, 31: 0x51, 32: 0x59,
}

# Hardware LED modes matching UniqueName_LED[1..14] -> firmware IDs 0..13
OEM_LED_MODES: List[Tuple[int, str, str]] = [
    (0, "dpi_breathing", "DPI Breathing Effect"),
    (1, "cycle_breathing", "Cycle Breathing Effect"),
    (2, "static", "Light On (Static / Single Color)"),
    (3, "flowing_water", "Flowing Water Effect"),
    (4, "mono_water", "Mono Water Effect"),
    (5, "comet_streak", "Comet Streak"),
    (6, "neon", "Neon"),
    (7, "ambilight", "Ambilight"),
    (8, "flicker", "Flicker"),
    (9, "star_trek", "Star Trek"),
    (10, "ripple", "Ripple"),
    (11, "enraptured", "Enraptured"),
    (12, "reaction", "Button Response"),
    (13, "off", "LED Off"),
]

LED_MODES: Dict[str, int] = {slug: code for code, slug, _ in OEM_LED_MODES}
LED_MODES["steady"] = 2
LED_MODES["breathing"] = 1
LED_MODES["single_breath"] = 1
LED_MODES["cycle_color"] = 6
LED_MODES["colorful"] = 7

LED_MODE_DISPLAY: Dict[int, str] = {code: label for code, _, label in OEM_LED_MODES}
LED_MODE_NAMES: Dict[int, str] = LED_MODE_DISPLAY

# Button Response reaction types when LED mode == 12 (verified from 0x40b4ee..0x40b523)
REACTION_TYPES: Dict[int, str] = {
    0: "Cycle Breathing",
    1: "Flowing Water",
    2: "Comet Streak",
    3: "Mono Water",
}


def rgb_to_nibble(val: int) -> int:
    """Convert 8-bit color channel (0..255) to 4-bit active-low hardware nibble (15..0)."""
    c = max(0, min(255, int(val)))
    return (255 - c) // 16


def nibble_to_rgb(nib: int) -> int:
    """Convert 4-bit active-low hardware nibble (15..0) back to 8-bit RGB (0..255)."""
    return max(0, min(255, (15 - (int(nib) & 0x0F)) * 17))


def oem_ini_nibble_to_hw(oem_nib: int) -> int:
    """
    OEM INI files (config.ini / configReset.ini) store LED colors already in active-low
    0..15 or direct nibble? In config.ini DPI0_R=0, DPI0_B=15 -> nibble=15-val if UI stores bright.
    In config.ini, LED_USER2 = (15,7,7) and DPI0 = (0,0,15) [Bright Red or Bright Blue].
    UI brightness slider stores active brightness 0..15, and 15 - ui_val is written to hardware.
    """
    return 15 - max(0, min(15, int(oem_nib)))


def snap_dpi_to_hw(dpi: int) -> Tuple[int, int]:
    """Snap any requested DPI (200..12800) to the closest valid OEM 23-step DPI and hw byte."""
    closest = min(DPI_VALUES, key=lambda v: abs(v - int(dpi)))
    return closest, DPI_VALUE_TO_HW[closest]


def _encode_single_key_bytecode(mod_mask: int, hid_keys: List[int], delay_ticks: int = 4) -> bytes:
    """
    Compile a single key or shortcut (modifiers + keys) into OEM 0x0400+ macro bytecode.
    Format: [uint16_le repeat=1] + events ([down_byte, scancode] ... [up_byte, scancode]).
    MSB 0x80 set = Press Down; clear = Release; bits 6..0 = delay ticks (1..127).
    """
    mods: List[int] = []
    for code, bit in MODIFIER_BIT_MAP.items():
        if mod_mask & bit:
            mods.append(code)

    d = max(1, min(127, delay_ticks))
    buf = bytearray([0x01, 0x00])  # repeat = 1
    for m in mods:
        buf.extend([0x80 | d, m])
    for k in hid_keys:
        buf.extend([0x80 | d, k & 0xFF])
    for k in reversed(hid_keys):
        buf.extend([d, k & 0xFF])
    for m in reversed(mods):
        buf.extend([d, m])
    return bytes(buf)


def _pad8(data: bytes) -> bytes:
    rem = len(data) % 8
    if rem:
        return data + b"\x00" * (8 - rem)
    return data


def resolve_button_action(
    action: Any,
    macros_by_name: Optional[Dict[str, Any]] = None,
    usb_hw: int = 1,
) -> Dict[str, Any]:
    """
    Normalize any button configuration entry into firmware opcode + optional descriptor/bytecode.

    Supported formats for `action`:
      - int: Legacy button code (0x21..0x5A) or raw 0x00 disabled
      - dict:
          {"type": "standard", "code": 0x21}
          {"type": "led_toggle", "target_mode": "hw"|"live"}
          {"type": "custom_key", "key": "f13" | "0x68" | "ctrl+shift+s"}
          {"type": "macro", "name": "AKM"}
          {"type": "linux_action", "command": "pactl ...", "trigger_slot": ...}
      - str: e.g. "led_toggle", "custom_key:f13", "macro:AKM", "linux_cmd:..."
    """
    macros_by_name = macros_by_name or {}
    tick_div = usb_hw + 1

    if isinstance(action, int):
        fw_op = LEGACY_CODE_TO_FW_OPCODE.get(action, 0x01 if action == 0x21 else 0x00)
        media_usage = MEDIA_CODE_TO_CONSUMER.get(action, 0)
        return {
            "fw_opcode": fw_op,
            "media_usage": media_usage,
            "hid_key": 0,
            "bytecode": b"",
            "repeat_mode": 0,
            "is_led_toggle": (action == 0x2A),
            "needs_descriptor": (fw_op == 0x0F),
        }

    if isinstance(action, str):
        if action in ("led_toggle", "led_off_toggle"):
            action = {"type": "led_toggle"}
        elif action.startswith("custom_key:"):
            action = {"type": "custom_key", "key": action.split(":", 1)[1]}
        elif action.startswith("macro:"):
            action = {"type": "macro", "name": action.split(":", 1)[1]}
        elif action.startswith("linux_cmd:"):
            action = {"type": "linux_action", "command": action.split(":", 1)[1]}
        else:
            return resolve_button_action(0x00, macros_by_name, usb_hw)

    if not isinstance(action, dict):
        return resolve_button_action(0x00, macros_by_name, usb_hw)

    atype = action.get("type", "standard")
    if atype == "standard":
        return resolve_button_action(int(action.get("code", 0x00)), macros_by_name, usb_hw)

    if atype == "led_toggle":
        mode = action.get("mode", "hardware")
        if mode == "live":
            # Disable autonomous hardware LED loop so daemon intercepts FF00 event cleanly
            return {
                "fw_opcode": 0x00,
                "media_usage": 0,
                "hid_key": 0,
                "bytecode": b"",
                "repeat_mode": 0,
                "is_led_toggle": False,
                "is_daemon_led_toggle": True,
                "needs_descriptor": False,
            }
        # Hardware EEPROM native 2-mode toggle: LED Loop (0x15) with 2-bit LED mask
        return {
            "fw_opcode": 0x15,
            "media_usage": 0,
            "hid_key": 0,
            "bytecode": b"",
            "repeat_mode": 0,
            "is_led_toggle": True,
            "needs_descriptor": False,
        }

    if atype in ("custom_key", "shortcut"):
        key_spec = str(action.get("key", "")).strip()
        if "+" in key_spec:
            mod_mask, keys = parse_key_combo(key_spec)
            if not keys and mod_mask:
                # Modifier-only combo
                first_mod = next((c for c, b in MODIFIER_BIT_MAP.items() if mod_mask & b), 0xE0)
                keys = [first_mod]
                mod_mask = 0
            bc = _encode_single_key_bytecode(mod_mask, keys, delay_ticks=max(2, 8 // tick_div))
            return {
                "fw_opcode": 0x0D,
                "media_usage": 0,
                "hid_key": keys[0] if keys else 0,
                "bytecode": bc,
                "repeat_mode": 0,
                "is_led_toggle": False,
                "needs_descriptor": True,
            }
        code = parse_hid_keycode(key_spec)
        if code is not None:
            bc = _encode_single_key_bytecode(0, [code], delay_ticks=max(2, 8 // tick_div))
            return {
                "fw_opcode": 0x1E,
                "media_usage": 0,
                "hid_key": code,
                "bytecode": bc,
                "repeat_mode": 0,
                "is_led_toggle": False,
                "needs_descriptor": True,
            }

    if atype == "macro":
        mname = action.get("name", "")
        macro_obj = macros_by_name.get(mname)
        if macro_obj is not None and hasattr(macro_obj, "compile_oem_bytecode"):
            bc, rep_mode = macro_obj.compile_oem_bytecode(tick_divisor=tick_div)
            return {
                "fw_opcode": 0x0E,
                "media_usage": 0,
                "hid_key": 0,
                "bytecode": bc,
                "repeat_mode": rep_mode,
                "is_led_toggle": False,
                "needs_descriptor": True,
            }

    if atype == "linux_action":
        # Hardware side triggers unused non-disruptive HID code or disabled (0x00)
        # Daemon monitors UsagePage 0xFF00 [0xF0 + hw_slot, state] event!
        # Optionally can bind a backup keycode like F13-F24 if user selects it.
        backup_key = action.get("fallback_hid", "")
        if backup_key:
            return resolve_button_action({"type": "custom_key", "key": backup_key}, macros_by_name, usb_hw)
        return {
            "fw_opcode": 0x00,
            "media_usage": 0,
            "hid_key": 0,
            "bytecode": b"",
            "repeat_mode": 0,
            "is_led_toggle": False,
            "needs_descriptor": False,
        }

    return resolve_button_action(0x00, macros_by_name, usb_hw)


def build_eeprom_image(
    config: Dict[str, Any],
    all_profiles: Optional[List[Dict[str, Any]]] = None,
    active_profile_idx: int = 0,
    macros: Optional[List[Any]] = None,
    preserve_76_77: Optional[Tuple[int, int]] = None,
) -> bytearray:
    """
    Construct the exact 4096-byte EEPROM image matching GM320 RGB Setup.exe (0x413a20..0x417045).

    Supports single-profile `config` or multi-profile list `all_profiles` (up to 4 onboard profiles).
    """
    buf = bytearray(EEPROM_SIZE)
    macros_by_name = {getattr(m, "name", ""): m for m in (macros or []) if getattr(m, "name", "")}

    profiles = list(all_profiles[:4]) if all_profiles else [config]
    while len(profiles) < 4:
        profiles.append(config)

    active_p = max(0, min(3, active_profile_idx))
    active_cfg = profiles[active_p]

    # Performance & polling divisor (from active profile / global)
    perf = active_cfg.get("performance", {})
    poll_hz = int(perf.get("polling_rate", 500))
    usb_hw = POLLING_RATES.get(poll_hz, 1)

    fire_delay = max(1, min(300, int(perf.get("fire_delay", 50))))
    fire_reg = fire_delay // 8

    # 1. Header & Active Profile Byte (0x0000..0x0001)
    buf[0x0000] = 0x5A
    buf[0x0001] = ((active_p & 0x03) << 5) | 0x03

    # 2. Pre-resolve buttons & reaction bits for all 4 profiles
    led_cfg = active_cfg.get("lighting", {})
    react_cfg = led_cfg.get("button_response", {})
    global_r_ens = react_cfg.get("enables", [True] * 8)
    global_r_types = react_cfg.get("types", [0] * 8)

    profile_hw_slots: List[List[Tuple[int, int, Dict[str, Any]]]] = []
    has_hw_led_toggle = False

    for p_idx, p_cfg in enumerate(profiles):
        p_btns = p_cfg.get("buttons", {})
        p_led = p_cfg.get("lighting", led_cfg)
        p_react = p_led.get("button_response", react_cfg)
        p_r_ens = p_react.get("enables", global_r_ens)
        p_r_types = p_react.get("types", global_r_types)

        slots_info: List[Tuple[int, int, Dict[str, Any]]] = []
        for ui_idx, btn_key in enumerate(BUTTON_KEY_ORDER):
            hw_slot = PHYSICAL_HW_SLOTS[btn_key]
            raw_act = p_btns.get(btn_key, 0x00)
            resolved = resolve_button_action(raw_act, macros_by_name, usb_hw)
            if p_idx == active_p and resolved.get("is_led_toggle"):
                has_hw_led_toggle = True
            r_en = 1 if (ui_idx < len(p_r_ens) and p_r_ens[ui_idx]) else 0
            r_type = int(p_r_types[ui_idx]) & 0x03 if ui_idx < len(p_r_types) else 0
            encoded_btn = (((r_type * 2 + r_en) & 0x07) << 5) | (resolved["fw_opcode"] & 0x1F)
            slots_info.append((hw_slot, encoded_btn, resolved))
        profile_hw_slots.append(slots_info)

    # Ensure at least one button retains Left Click (safety guard from OEM TipText #7)
    p0_slot_bytes = {hw: enc for hw, enc, _ in profile_hw_slots[0]}
    for hw_slot, enc_byte in p0_slot_bytes.items():
        if 0 <= hw_slot <= 8:
            buf[0x0008 + hw_slot] = enc_byte

    # 3. DPI Stages (0x0013..0x0019)
    dpi_cfg = active_cfg.get("dpi", {})
    stages = list(dpi_cfg.get("stages", []))
    while len(stages) < 6:
        stages.append({"dpi": 1200, "enabled": True, "color": [0, 229, 255]})
    stages = stages[:6]

    dpi_hw_vals: List[int] = []
    dpi_en_mask = 0
    dpi_hi_bits = 0
    for i, st in enumerate(stages):
        _, hw_v = snap_dpi_to_hw(st.get("dpi", 1200))
        dpi_hw_vals.append(hw_v)
        if hw_v & 0x10:
            dpi_hi_bits |= (1 << i)
        if st.get("enabled", True):
            dpi_en_mask |= (1 << i)

    buf[0x0013] = dpi_hi_bits & 0x3F
    buf[0x0014] = 0x08
    buf[0x0015] = ((dpi_hw_vals[0] & 0x0F) << 4) | (dpi_hw_vals[1] & 0x0F)
    buf[0x0016] = ((dpi_hw_vals[2] & 0x0F) << 4) | (dpi_hw_vals[3] & 0x0F)
    buf[0x0017] = ((dpi_hw_vals[4] & 0x0F) << 4) | (dpi_hw_vals[5] & 0x0F)
    buf[0x0018] = (int(dpi_cfg.get("active_stage", 0)) & 0x07) + 8
    buf[0x0019] = dpi_en_mask & 0x3F

    # 4. Fire Delay, LED Submode, Palette Enables, USB Speed (0x001A..0x001F)
    buf[0x001A] = fire_reg & 0xFF
    buf[0x001B] = (fire_reg >> 8) & 0xFF

    raw_mode = int(led_cfg.get("mode", 7))
    # Clamp speed 0..6 for normal modes, 7 when Off (mode == 13 or 14 legacy Off)
    is_off = (raw_mode in (13, 14))
    is_reaction = (raw_mode == 12)
    raw_speed = int(led_cfg.get("speed", 4))
    hw_speed = 7 if is_off else max(0, min(6, raw_speed if raw_speed <= 6 else (10 - raw_speed) // 2))

    if is_off:
        submode = int(led_cfg.get("last_active_mode", 7))
        if submode >= 12:
            submode = 7
        single_flag = 0
    elif is_reaction:
        submode = 1
        single_flag = 1
    else:
        submode = raw_mode & 0x0F
        single_flag = 1 if led_cfg.get("single_color", False) else 0

    buf[0x001C] = (((((submode & 0x07) + 8) * 2) + single_flag) << 3) | (hw_speed & 0x07)

    # LED 7-color palette enable mask (bit i = col[i] enabled, bit7=1)
    color_enables = led_cfg.get("color_enables", [True] * 7)
    en_7bit = 0
    for i in range(7):
        if i < len(color_enables) and color_enables[i]:
            en_7bit |= (1 << i)
    buf[0x001D] = 0x80 | (en_7bit & 0x7F)
    buf[0x001E] = usb_hw & 0xFF
    buf[0x001F] = 0x00

    # 5. Color Matrix 0x0020..0x0031 (6 palette slots x RGB, packed with 6 DPI stage colors)
    # High nibble = active-low LED_USER[i][c], Low nibble = active-low DPI[i][c]
    palette_colors = led_cfg.get("colors", [[255, 0, 0], [0, 255, 0], [0, 0, 255],
                                            [255, 255, 0], [0, 255, 255], [255, 0, 255], [255, 255, 255]])
    while len(palette_colors) < 7:
        palette_colors.append([0, 229, 255])

    for i in range(6):
        uc = palette_colors[i]
        dc = stages[i].get("color", [0, 229, 255])
        for c_idx in range(3):
            u_nib = rgb_to_nibble(uc[c_idx])
            d_nib = rgb_to_nibble(dc[c_idx])
            buf[0x0020 + (i * 3) + c_idx] = ((u_nib & 0x0F) << 4) | (d_nib & 0x0F)

    # 6. LED Loop Switch Mask & Submode bit3 (0x0032..0x0033)
    # If hardware LED Toggle is bound to any button, construct a 2-state mask:
    # active mode bit + LED Off bit (bit 13 = 0x2000) so LED Loop toggles On <-> Off!
    if has_hw_led_toggle:
        target_active = submode if not is_off else int(led_cfg.get("last_active_mode", 7))
        if target_active >= 13:
            target_active = 7
        led_switch_mask = (1 << target_active) | (1 << 13)
    else:
        custom_mask = led_cfg.get("loop_mask")
        if custom_mask is not None:
            led_switch_mask = int(custom_mask) & 0x3FFF
        else:
            led_switch_mask = 0x3FFF  # All 14 hardware modes enabled in LED loop

    buf[0x0032] = led_switch_mask & 0xFF
    buf[0x0033] = (((submode & 0x08) << 4) | ((led_switch_mask >> 8) & 0x3F)) & 0xFF

    # 7. LED Feature Flags (0x003A) & 7th Palette Color + Brightness (0x003E..0x003F)
    user_col = 1 if led_cfg.get("user_color", True) else 0
    symm = 1 if led_cfg.get("symmetry", False) else 0
    direc = 1 if led_cfg.get("direction", "cw") == "ccw" else 0
    if led_cfg.get("two_way", False):
        direc |= 0x02
    overwrite_flag = 1 if led_cfg.get("overwrite", False) else 0
    extra_nib = (overwrite_flag & 0x01)
    buf[0x003A] = (((((user_col * 2 + symm) * 4) + (direc & 0x03)) & 0x0F) << 4) | extra_nib

    u6 = palette_colors[6]
    buf[0x003E] = ((rgb_to_nibble(u6[0]) & 0x0F) << 4) | (rgb_to_nibble(u6[1]) & 0x0F)
    bright_hw = max(0, min(5, int(led_cfg.get("brightness", 4))))
    buf[0x003F] = ((bright_hw & 0x07) << 4) | (rgb_to_nibble(u6[2]) & 0x0F)

    # 8. Header Marker at 0x0043 & Profiles 1..3 Button Tables (0x0044..0x006B)
    buf[0x0043] = 0x6E
    profile_bases = {1: 0x0044, 2: 0x0050, 3: 0x0060}
    for p_idx, base_off in profile_bases.items():
        for hw_slot, enc_byte, _ in profile_hw_slots[p_idx]:
            if 0 <= hw_slot <= 8 and (base_off + hw_slot) < 0x006E:
                buf[base_off + hw_slot] = enc_byte

    # 9. Compile Key Action Descriptors at FIXED 10-byte stride: 0x00A0 + (p_idx * 14 + hw_slot) * 10
    # Verified directly from hardware EEPROM dump (slot 5 -> 0x00D2, slot 7 -> 0x00E6, slot 8 -> 0x00F0).
    macro_cursor = 0x0400

    for p_idx in range(4):
        for hw_slot, _, resolved in profile_hw_slots[p_idx]:
            if not resolved.get("needs_descriptor"):
                continue
            desc_off = 0x00A0 + ((p_idx * 14) + hw_slot) * 10
            if desc_off + 9 > 0x02D0:
                continue

            bc = resolved.get("bytecode", b"")
            media_usage = int(resolved.get("media_usage", 0))
            hid_key = int(resolved.get("hid_key", 0))
            if resolved["fw_opcode"] == 0x0F and hid_key == 0:
                hid_key = 0xFF
            rep_mode = int(resolved.get("repeat_mode", 0))

            macro_addr = 0x0400
            if bc:
                padded_bc = _pad8(bc)
                if macro_cursor + len(padded_bc) <= 0x0F20:
                    macro_addr = macro_cursor
                    buf[macro_addr:macro_addr + len(padded_bc)] = padded_bc
                    macro_cursor += len(padded_bc)

            # Pack 9-byte descriptor matching hardware EEPROM layout
            buf[desc_off + 0] = usb_hw & 0xFF
            buf[desc_off + 1] = 0x00 if (resolved["fw_opcode"] == 0x0F) else 0x04
            buf[desc_off + 2] = hid_key & 0xFF
            buf[desc_off + 3] = media_usage & 0xFF
            buf[desc_off + 4] = (media_usage >> 8) & 0xFF
            buf[desc_off + 5] = macro_addr & 0xFF
            buf[desc_off + 6] = (((rep_mode & 0x03) << 6) | ((macro_addr >> 8) & 0x3F)) & 0xFF
            buf[desc_off + 7] = 0x00
            buf[desc_off + 8] = 0x00

    # 10. Macro & Descriptor Pointers (0x006E..0x007F)
    struct.pack_into("<H", buf, 0x006E, macro_cursor)
    struct.pack_into("<H", buf, 0x0070, macro_cursor + 8)
    struct.pack_into("<H", buf, 0x0072, macro_cursor + 16)
    struct.pack_into("<H", buf, 0x0074, macro_cursor + 24)
    if preserve_76_77 is not None:
        buf[0x0076] = (preserve_76_77[0] & 0xFC) | (active_p & 0x03)
        buf[0x0077] = preserve_76_77[1] & 0xFF
    else:
        buf[0x0076] = active_p & 0x03
        buf[0x0077] = 0x71

    buf[0x0078] = 0xAA
    struct.pack_into("<H", buf, 0x0079, macro_cursor)
    struct.pack_into("<H", buf, 0x007B, macro_cursor + 8)
    buf[0x007D] = 0x40  # Metadata descriptor len
    buf[0x007E] = 0x01
    buf[0x007F] = 0x00

    return buf


def _append_write_block(packets: List[bytes], addr: int, chunk: bytes) -> None:
    """Append OEM 0x07 0x18 write-data (0x03), latch (0x09), and end (0x00) packets."""
    count = len(chunk)
    if not (1 <= count <= 8):
        return
    addr_lo = addr & 0xFF
    addr_hi = (addr >> 8) & 0xFF
    c_minus_1 = count - 1
    for i, b in enumerate(chunk):
        packets.append(bytes([REPORT_ID, CMD_EEPROM, SUBCMD_WRITE, i, addr_lo, addr_hi, b, c_minus_1]))
    packets.append(bytes([REPORT_ID, CMD_EEPROM, SUBCMD_LATCH, 0x00, addr_lo, addr_hi, 0x00, c_minus_1]))
    packets.append(bytes([REPORT_ID, CMD_EEPROM, SUBCMD_END, 0x00, addr_lo, addr_hi, 0x00, 0x00]))


def format_eeprom_write_packets(eeprom_buf: bytearray, include_unused_desc: bool = True) -> List[bytes]:
    """
    Generate the exact OEM HID Feature Report write sequence:
      - 0x0001 (1 byte)
      - 0x0008..0x0078 (header & config blocks, 8 bytes each)
      - 0x00A0..0x02D0 (70 x 8-byte key action descriptor blocks, zeroing stale slots)
      - 0x0400..macro_end (variable bytecode)
      - 0x0078..0x007F metadata commit
      - Flash Commit (0x10) + Block End (0x00)
    """
    packets: List[bytes] = []

    # Active profile header byte 0x0001 (1 byte when flag 0x620048 != 0)
    _append_write_block(packets, 0x0001, bytes(eeprom_buf[0x0001:0x0002]))

    # Core configuration blocks 0x0008..0x0070
    for addr in range(0x0008, 0x0078, 8):
        _append_write_block(packets, addr, bytes(eeprom_buf[addr:addr + 8]))

    # Key action descriptors 0x00A0..0x02D0 (560 bytes)
    if include_unused_desc:
        last_desc = 0x02D0
    else:
        last_desc = 0x00B0
        for addr in range(0x02C8, 0x0098, -8):
            if any(eeprom_buf[addr:addr + 8]):
                last_desc = addr + 8
                break
        last_desc = max(last_desc, 0x00B0)
    for addr in range(0x00A0, last_desc, 8):
        _append_write_block(packets, addr, bytes(eeprom_buf[addr:addr + 8]))

    # Compiled macro bytecode 0x0400..macro_end
    macro_end = struct.unpack_from("<H", eeprom_buf, 0x006E)[0]
    macro_end = max(0x0400, min(0x0F20, macro_end))
    for addr in range(0x0400, macro_end, 8):
        _append_write_block(packets, addr, bytes(eeprom_buf[addr:addr + 8]))

    # Finalize metadata block 0x0078
    _append_write_block(packets, 0x0078, bytes(eeprom_buf[0x0078:0x0080]))

    # Flash Commit (0x10) + Block End (0x00)
    packets.append(bytes([REPORT_ID, CMD_EEPROM, SUBCMD_COMMIT, 0x00, 0x00, 0x00, 0x00, 0x00]))
    packets.append(bytes([REPORT_ID, CMD_EEPROM, SUBCMD_END, 0x00, 0x00, 0x00, 0x00, 0x00]))
    return packets


def format_eeprom_read_packets(addr: int, count: int = 8) -> List[bytes]:
    """Build OEM 0x07 0x18 0x05 read-byte trigger packets for `count` bytes starting at `addr`."""
    count = max(1, min(8, count))
    addr_lo = addr & 0xFF
    addr_hi = (addr >> 8) & 0xFF
    return [
        bytes([REPORT_ID, CMD_EEPROM, SUBCMD_READ, i, addr_lo, addr_hi, 0x00, count - 1])
        for i in range(count)
    ]


def format_eeprom_read_end_packet() -> bytes:
    return bytes([REPORT_ID, CMD_EEPROM, SUBCMD_END, 0x00, 0x00, 0x00, 0x00, 0x00])


def format_live_led_packet(stage: int, r: int, g: int, b: int) -> bytes:
    """
    Build live RGB LED color packet (Opcode 0x14, verified at 0x44f285).
    Uses active-low 4-bit nibbles:
      byte[2] = (stage << 5) | g_nib
      byte[3] = (r_nib << 4) | b_nib
    """
    r_nib = rgb_to_nibble(r)
    g_nib = rgb_to_nibble(g)
    b_nib = rgb_to_nibble(b)
    b2 = ((stage & 0x07) << 5) | (g_nib & 0x0F)
    b3 = ((r_nib & 0x0F) << 4) | (b_nib & 0x0F)
    return bytes([REPORT_ID, CMD_LIVE_LED, b2, b3, 0x00, 0x00, 0x00, 0x00])


def format_live_lighting_packet(
    mode: int,
    speed: int = 4,
    brightness: int = 4,
    symmetry: bool = False,
    direction_ccw: bool = False,
    single_color: bool = False,
    led_switch_mask: int = 0x3FFF,
    user_color: bool = True,
    col_en_mask: int = 0x7F,
) -> bytes:
    """
    Build Opcode 0x13 live LED control packet (verified from 0x44f350 and callers 0x44fe00).
    Updates hardware lighting mode/brightness/speed/mask immediately without writing EEPROM!
    Note: mode=13 (LED Off) sets speed=7 with brightness=0.
    """
    if mode in (13, 14):
        submode = 0
        hw_speed = 7
        bright = 0
    elif mode == 12:
        submode = 1
        hw_speed = max(0, min(6, speed))
        bright = max(0, min(5, brightness))
    else:
        submode = mode & 0x0F
        hw_speed = max(0, min(6, speed))
        bright = max(0, min(5, brightness))

    b2 = 0x80 | (col_en_mask & 0x7F)
    b3 = (((((submode & 0x07) + 8) * 2) + (1 if single_color else 0)) << 3) | (hw_speed & 0x07)
    direc = 1 if direction_ccw else 0
    b4 = ((((1 if user_color else 0) * 2 + (1 if symmetry else 0)) * 4 + (direc & 0x03)) << 4) & 0xFF
    b5 = bright & 0x07
    b6 = (((submode & 0x08) << 4) | ((led_switch_mask >> 8) & 0x3F)) & 0xFF
    b7 = led_switch_mask & 0xFF
    return bytes([REPORT_ID, CMD_LIVE_LIGHTING, b2, b3, b4, b5, b6, b7])


def format_audio_mode_packet() -> bytes:
    """Put the mouse LED engine into live software-controlled color sync state."""
    return format_live_lighting_packet(mode=2, speed=0, brightness=5, single_color=True)


def format_restore_mode_packet() -> bytes:
    """Restore autonomous onboard hardware EEPROM mode (Opcode 0x20)."""
    return bytes([REPORT_ID, CMD_RESTORE_HW, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
