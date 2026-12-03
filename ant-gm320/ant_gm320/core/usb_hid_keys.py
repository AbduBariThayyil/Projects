"""
Complete USB HID Usage Tables (Keyboard Page 0x07 & Consumer Page 0x0C)
plus OEM Windows Virtual-Key (VK_*) to USB HID conversion helpers
for the Ant Esports GM320 EEPROM compiler.
"""

from typing import Dict, List, Optional, Tuple


# USB HID Keyboard/Keypad Page (0x07)
HID_KEY_MAP: Dict[str, int] = {
    # Letters a-z
    "a": 0x04, "b": 0x05, "c": 0x06, "d": 0x07,
    "e": 0x08, "f": 0x09, "g": 0x0A, "h": 0x0B,
    "i": 0x0C, "j": 0x0D, "k": 0x0E, "l": 0x0F,
    "m": 0x10, "n": 0x11, "o": 0x12, "p": 0x13,
    "q": 0x14, "r": 0x15, "s": 0x16, "t": 0x17,
    "u": 0x18, "v": 0x19, "w": 0x1A, "x": 0x1B,
    "y": 0x1C, "z": 0x1D,

    # Top row digits
    "1": 0x1E, "2": 0x1F, "3": 0x20, "4": 0x21,
    "5": 0x22, "6": 0x23, "7": 0x24, "8": 0x25,
    "9": 0x26, "0": 0x27,

    # Controls & whitespace
    "enter": 0x28, "return": 0x28,
    "esc": 0x29, "escape": 0x29,
    "backspace": 0x2A,
    "tab": 0x2B,
    "space": 0x2C, "spacebar": 0x2C,

    # Punctuation
    "-": 0x2D, "minus": 0x2D,
    "=": 0x2E, "equal": 0x2E, "equals": 0x2E,
    "[": 0x2F, "lbracket": 0x2F,
    "]": 0x30, "rbracket": 0x30,
    "\\": 0x31, "backslash": 0x31,
    ";": 0x33, "semicolon": 0x33,
    "'": 0x34, "apostrophe": 0x34, "quote": 0x34,
    "`": 0x35, "grave": 0x35, "tilde": 0x35,
    ",": 0x36, "comma": 0x36,
    ".": 0x37, "period": 0x37, "dot": 0x37,
    "/": 0x38, "slash": 0x38,
    "capslock": 0x39, "caps_lock": 0x39,

    # Function keys F1-F24
    "f1": 0x3A, "f2": 0x3B, "f3": 0x3C, "f4": 0x3D,
    "f5": 0x3E, "f6": 0x3F, "f7": 0x40, "f8": 0x41,
    "f9": 0x42, "f10": 0x43, "f11": 0x44, "f12": 0x45,
    "f13": 0x68, "f14": 0x69, "f15": 0x6A, "f16": 0x6B,
    "f17": 0x6C, "f18": 0x6D, "f19": 0x6E, "f20": 0x6F,
    "f21": 0x70, "f22": 0x71, "f23": 0x72, "f24": 0x73,

    # System / Navigation
    "printscreen": 0x46, "prtsc": 0x46, "sysrq": 0x46,
    "scrolllock": 0x47, "scroll_lock": 0x47,
    "pause": 0x48, "break": 0x48,
    "insert": 0x49, "ins": 0x49,
    "home": 0x4A,
    "pageup": 0x4B, "page_up": 0x4B, "pgup": 0x4B,
    "delete": 0x4C, "del": 0x4C,
    "end": 0x4D,
    "pagedown": 0x4E, "page_down": 0x4E, "pgdn": 0x4E,
    "right": 0x4F, "rightarrow": 0x4F,
    "left": 0x50, "leftarrow": 0x50,
    "down": 0x51, "downarrow": 0x51,
    "up": 0x52, "uparrow": 0x52,
    "numlock": 0x53, "num_lock": 0x53,

    # Numpad
    "kp_divide": 0x54, "kp_multiply": 0x55, "kp_minus": 0x56,
    "kp_plus": 0x57, "kp_enter": 0x58,
    "kp_1": 0x59, "kp_2": 0x5A, "kp_3": 0x5B, "kp_4": 0x5C,
    "kp_5": 0x5D, "kp_6": 0x5E, "kp_7": 0x5F, "kp_8": 0x60,
    "kp_9": 0x61, "kp_0": 0x62, "kp_dot": 0x63,
    "menu": 0x65, "app": 0x65,

    # Modifiers (Standard USB HID usages 0xE0..0xE7)
    "lctrl": 0xE0, "ctrl": 0xE0, "control": 0xE0, "control_l": 0xE0,
    "lshift": 0xE1, "shift": 0xE1, "shift_l": 0xE1,
    "lalt": 0xE2, "alt": 0xE2, "alt_l": 0xE2,
    "lwin": 0xE3, "win": 0xE3, "super": 0xE3, "super_l": 0xE3, "meta": 0xE3,
    "rctrl": 0xE4, "control_r": 0xE4,
    "rshift": 0xE5, "shift_r": 0xE5,
    "ralt": 0xE6, "alt_r": 0xE6, "altgr": 0xE6,
    "rwin": 0xE7, "super_r": 0xE7,
}

# Reverse map from HID scancode to canonical key name
HID_CODE_TO_NAME: Dict[int, str] = {}
for _name, _code in HID_KEY_MAP.items():
    HID_CODE_TO_NAME.setdefault(_code, _name)

# Modifier HID code -> 8-bit HID modifier mask bit
MODIFIER_BIT_MAP: Dict[int, int] = {
    0xE0: 0x01,  # Left Ctrl
    0xE1: 0x02,  # Left Shift
    0xE2: 0x04,  # Left Alt
    0xE3: 0x08,  # Left Super / GUI
    0xE4: 0x10,  # Right Ctrl
    0xE5: 0x20,  # Right Shift
    0xE6: 0x40,  # Right Alt
    0xE7: 0x80,  # Right Super / GUI
}

# Consumer Page (0x0C) 16-bit Usages matching OEM FUN 23..32
MEDIA_CONSUMER_CODES: Dict[str, Tuple[int, str]] = {
    "browser": (0x0223, "Web Browser"),
    "media_player": (0x0183, "Media Player"),
    "mail": (0x018A, "Email Client"),
    "vol_up": (0x00E9, "Volume Up"),
    "vol_down": (0x00EA, "Volume Down"),
    "prev_track": (0x00B6, "Previous Track"),
    "next_track": (0x00B5, "Next Track"),
    "mute": (0x00E2, "Mute Audio"),
    "play_pause": (0x00CD, "Play / Pause"),
    "calculator": (0x0192, "Calculator"),
    "stop": (0x00B7, "Media Stop"),
}

# Windows VK_* codes used in OEM .dat macro files -> USB HID Usage ID
WINDOWS_VK_TO_HID: Dict[int, int] = {
    0x08: 0x2A,  # VK_BACK
    0x09: 0x2B,  # VK_TAB
    0x0D: 0x28,  # VK_RETURN
    0x10: 0xE1,  # VK_SHIFT
    0x11: 0xE0,  # VK_CONTROL
    0x12: 0xE2,  # VK_MENU
    0x13: 0x48,  # VK_PAUSE
    0x14: 0x39,  # VK_CAPITAL
    0x1B: 0x29,  # VK_ESCAPE
    0x20: 0x2C,  # VK_SPACE
    0x21: 0x4B,  # VK_PRIOR
    0x22: 0x4E,  # VK_NEXT
    0x23: 0x4D,  # VK_END
    0x24: 0x4A,  # VK_HOME
    0x25: 0x50,  # VK_LEFT
    0x26: 0x52,  # VK_UP
    0x27: 0x4F,  # VK_RIGHT
    0x28: 0x51,  # VK_DOWN
    0x2C: 0x46,  # VK_SNAPSHOT
    0x2D: 0x49,  # VK_INSERT
    0x2E: 0x4C,  # VK_DELETE
    **{0x30 + d: (0x27 if d == 0 else 0x1D + d) for d in range(10)},
    **{0x41 + i: 0x04 + i for i in range(26)},  # A-Z
    0x5B: 0xE3,  # VK_LWIN
    0x5C: 0xE7,  # VK_RWIN
    0x5D: 0x65,  # VK_APPS
    **{0x60 + d: (0x62 if d == 0 else 0x58 + d) for d in range(10)},
    0x6A: 0x55, 0x6B: 0x57, 0x6D: 0x56, 0x6E: 0x63, 0x6F: 0x54,
    **{0x70 + i: 0x3A + i for i in range(12)},  # F1-F12
    **{0x7C + i: 0x68 + i for i in range(12)},  # F13-F24
    0x90: 0x53, 0x91: 0x47,
    0xA0: 0xE1, 0xA1: 0xE5,
    0xA2: 0xE0, 0xA3: 0xE4,
    0xA4: 0xE2, 0xA5: 0xE6,
    0xBA: 0x33, 0xBB: 0x2E, 0xBC: 0x36, 0xBD: 0x2D,
    0xBE: 0x37, 0xBF: 0x38, 0xC0: 0x35,
    0xDB: 0x2F, 0xDC: 0x31, 0xDD: 0x30, 0xDE: 0x34,
}

# Hardware mouse action codes inside compiled EEPROM bytecode (high bit set)
MOUSE_ACTION_CODES: Dict[str, int] = {
    "left": 0xF0,
    "right": 0xF1,
    "middle": 0xF2,
    "back": 0xF3,
    "backward": 0xF3,
    "forward": 0xF4,
}


def parse_hid_keycode(spec: str) -> Optional[int]:
    """
    Parse a key name (e.g. 'a', 'f13', 'space') or hex scancode ('0x68', 'hid:0x68')
    into an integer USB HID Page 0x07 scancode (0x04..0xFF).
    """
    if not spec:
        return None
    s = spec.strip().lower()
    if s.startswith("hid:"):
        s = s[4:].strip()
    if s in HID_KEY_MAP:
        return HID_KEY_MAP[s]
    if s.startswith("0x"):
        try:
            val = int(s, 16)
            return val if 0x01 <= val <= 0xFF else None
        except ValueError:
            return None
    if s.isdigit():
        val = int(s, 10)
        return val if 0x01 <= val <= 0xFF else None
    return None


def parse_key_combo(combo: str) -> Tuple[int, List[int]]:
    """
    Parse a shortcut like 'ctrl+shift+s' or 'super+l' or '0x68'
    into (modifier_mask_byte, [hid_keycodes...]).
    """
    mod_mask = 0
    keys: List[int] = []
    for part in combo.replace(" ", "").split("+"):
        if not part:
            continue
        code = parse_hid_keycode(part)
        if code is None:
            continue
        if code in MODIFIER_BIT_MAP:
            mod_mask |= MODIFIER_BIT_MAP[code]
        else:
            keys.append(code)
    return mod_mask, keys


def format_hid_label(code: int) -> str:
    """Return human-readable label for a USB HID scancode."""
    name = HID_CODE_TO_NAME.get(code)
    if name:
        return f"{name.upper()} (0x{code:02X})"
    return f"HID 0x{code:02X}"
