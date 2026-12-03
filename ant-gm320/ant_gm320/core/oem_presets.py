"""
OEM Preset Loader, Macro `.dat` Decoder, and `.ini` Importer/Exporter
extracted cleanly from GM320 RGB Setup assets (`constMacro.dat`, `PUBG.dat`,
`CF 1 V5.28.dat`, `config.ini`, `configReset.ini`).
"""

import configparser
import os
import struct
from typing import Any, Dict, List, Optional, Tuple

from ant_gm320.core.macro_engine import Macro, MacroEvent
from ant_gm320.core.protocol import (
    HZ_TO_OEM_USB_SPEED,
    OEM_DPI_STEP_IDX_TO_DPI,
    OEM_FUN_TO_LEGACY_CODE,
    OEM_USB_SPEED_TO_HZ,
)
from ant_gm320.core.usb_hid_keys import (
    HID_CODE_TO_NAME,
    MOUSE_ACTION_CODES,
    WINDOWS_VK_TO_HID,
)

OEM_DATA_DIR = os.path.expanduser("~/.local/share/ant-esports-gm320")

# English names for Chinese OEM built-in constMacro.dat entries
_CN_SHORTCUT_RENAMES = {
    "复制": "Copy (Ctrl+C)",
    "粘贴": "Paste (Ctrl+V)",
    "我的电脑": "File Manager (Super+E)",
    "撤销": "Undo (Ctrl+Z)",
    "锁定电脑": "Lock Screen (Super+L)",
    "关闭窗口": "Close Window (Alt+F4)",
    "全选": "Select All (Ctrl+A)",
    "查找": "Search (Ctrl+F)",
}


def decode_oem_dat_file(dat_path: str, category: str = "OEM Preset") -> List[Macro]:
    """
    Decode an OEM `%03d`-packed `.dat` macro file (`constMacro.dat`, `PUBG.dat`, `CF 1 V5.28.dat`).
    """
    if not os.path.exists(dat_path):
        return []

    macros: List[Macro] = []
    with open(dat_path, "r", encoding="ascii", errors="replace") as f:
        lines = f.read().splitlines()

    for ln in lines:
        if "=" not in ln:
            continue
        k, v = ln.split("=", 1)
        if not k.strip().isdigit():
            continue
        v = v.strip()
        if len(v) < 240:
            continue

        raw = bytes(int(v[i : i + 3]) for i in range(0, len(v) - (len(v) % 3), 3))
        if len(raw) < 88:
            continue

        raw_name = raw[:60].decode("utf-16le", errors="replace").split("\x00", 1)[0].strip()
        name = _CN_SHORTCUT_RENAMES.get(raw_name, raw_name or f"Macro {k}")

        rep_mode_byte = raw[60]
        rep_count = max(1, raw[61])
        ev_count = raw[63]

        if rep_mode_byte == 2:
            cycle_mode = "until_released"
        elif rep_mode_byte == 1:
            cycle_mode = "until_clicked_again"
        else:
            cycle_mode = "repeat_count"

        events: List[MacroEvent] = []
        # Detect packed 8-byte step records at offset 80 (`constMacro` / `PUBG` / `CF`)
        for idx in range(ev_count):
            off = 80 + idx * 8
            if off + 8 > len(raw):
                break
            rec = raw[off : off + 8]
            action_kind = rec[1]
            vk = rec[2]
            param_lo = rec[5]
            delay_ms = rec[7] if rec[7] > 0 else 10

            if action_kind in (1, 2):  # Down / Up
                if vk >= 0xF0:
                    btn = {0xF0: "left", 0xF1: "right", 0xF2: "middle"}.get(vk, "left")
                    ev_t = "mouse_down" if action_kind == 1 else "mouse_up"
                    events.append(MacroEvent(ev_t, button=btn, delay_ms=delay_ms))
                else:
                    hid = WINDOWS_VK_TO_HID.get(vk, 0x04)
                    kname = HID_CODE_TO_NAME.get(hid, f"0x{hid:02x}")
                    ev_t = "key_down" if action_kind == 1 else "key_up"
                    events.append(MacroEvent(ev_t, key=kname, delay_ms=delay_ms))
                events.append(MacroEvent("delay", delay_ms=delay_ms))
            elif action_kind == 4 and vk == 0xF6:  # PUBG XY recoil compensation delta
                dy = struct.unpack_from("<b", rec, 5)[0]
                dx = struct.unpack_from("<b", rec, 4)[0]
                events.append(MacroEvent("xy_move", dx=int(dx), dy=int(dy), delay_ms=delay_ms))
                events.append(MacroEvent("delay", delay_ms=delay_ms))

        # Trim trailing redundant delay for cleaner UI editing
        if events and events[-1].event_type == "delay" and len(events) > 1:
            pass

        macros.append(
            Macro(
                name=name,
                events=events,
                cycle_mode=cycle_mode,
                repeat_count=rep_count,
                category=category,
            )
        )
    return macros


def load_builtin_oem_macros() -> List[Dict[str, Any]]:
    """
    Return all OEM built-in macros:
    - Windows Shortcuts (Copy, Paste, File Manager, Undo, Lock Screen, Close Window, Select All, Search)
    - PUBG Weapon Recoil Presets (AKM, M16, M4, UMP9, SCAR-L, TOMPSON, UZI, 556/762 4x)
    - CF 3-Round Burst
    """
    all_macros: List[Macro] = []

    dat_sources = [
        (os.path.join(OEM_DATA_DIR, "skins/config/constMacro.dat"), "OEM Shortcuts"),
        (os.path.join(OEM_DATA_DIR, "skins/1_INI_EN/PUBG.dat"), "PUBG Macros"),
        (os.path.join(OEM_DATA_DIR, "skins/config/PUBG_EN.dat"), "PUBG Macros"),
        (os.path.join(OEM_DATA_DIR, "skins/1_INI_EN/macroReset/CF 1 V5.28.dat"), "FPS Burst"),
    ]
    seen_names = set()
    for p, cat in dat_sources:
        if os.path.exists(p):
            for m in decode_oem_dat_file(p, category=cat):
                if m.name not in seen_names:
                    seen_names.add(m.name)
                    all_macros.append(m)

    if not all_macros:
        # Pure-Python embedded fallback if OEM assets directory is unavailable
        all_macros = _embedded_oem_macros()

    return [m.to_dict() for m in all_macros]


def _embedded_oem_macros() -> List[Macro]:
    """Embedded standalone copies of core OEM shortcuts and PUBG/FPS presets."""
    def shortcut(name: str, mod: str, key: str) -> Macro:
        return Macro(
            name=name,
            category="OEM Shortcuts",
            cycle_mode="repeat_count",
            repeat_count=1,
            events=[
                MacroEvent("key_down", key=mod, delay_ms=15),
                MacroEvent("delay", delay_ms=15),
                MacroEvent("key_down", key=key, delay_ms=15),
                MacroEvent("delay", delay_ms=15),
                MacroEvent("key_up", key=key, delay_ms=15),
                MacroEvent("delay", delay_ms=15),
                MacroEvent("key_up", key=mod, delay_ms=15),
            ],
        )

    def gun(name: str, dy: int, down_ms: int = 4, hold_ms: int = 4) -> Macro:
        return Macro(
            name=name,
            category="PUBG Macros",
            cycle_mode="until_released",
            repeat_count=1,
            events=[
                MacroEvent("mouse_down", button="left", delay_ms=down_ms),
                MacroEvent("delay", delay_ms=down_ms),
                MacroEvent("xy_move", dx=0, dy=dy, delay_ms=hold_ms),
                MacroEvent("delay", delay_ms=hold_ms),
                MacroEvent("mouse_up", button="left", delay_ms=1),
            ],
        )

    return [
        shortcut("Copy (Ctrl+C)", "lctrl", "c"),
        shortcut("Paste (Ctrl+V)", "lctrl", "v"),
        shortcut("File Manager (Super+E)", "lwin", "e"),
        shortcut("Undo (Ctrl+Z)", "lctrl", "z"),
        shortcut("Lock Screen (Super+L)", "lwin", "l"),
        shortcut("Close Window (Alt+F4)", "lalt", "f4"),
        shortcut("Select All (Ctrl+A)", "lctrl", "a"),
        shortcut("Search (Ctrl+F)", "lctrl", "f"),
        Macro(
            name="the three rapid-fire",
            category="FPS Burst",
            cycle_mode="repeat_count",
            repeat_count=1,
            events=[
                MacroEvent("mouse_down", button="left", delay_ms=10),
                MacroEvent("delay", delay_ms=10),
                MacroEvent("mouse_up", button="left", delay_ms=50),
                MacroEvent("delay", delay_ms=50),
                MacroEvent("mouse_down", button="left", delay_ms=10),
                MacroEvent("delay", delay_ms=10),
                MacroEvent("mouse_up", button="left", delay_ms=50),
                MacroEvent("delay", delay_ms=50),
                MacroEvent("mouse_down", button="left", delay_ms=10),
                MacroEvent("delay", delay_ms=10),
                MacroEvent("mouse_up", button="left", delay_ms=50),
            ],
        ),
        gun("AKM", dy=2, down_ms=4, hold_ms=4),
        gun("M16", dy=4, down_ms=5, hold_ms=5),
        gun("M4", dy=16, down_ms=5, hold_ms=3),
        gun("UMP9", dy=10, down_ms=100, hold_ms=1),
        gun("SCAR-L", dy=16, down_ms=100, hold_ms=1),
        gun("TOMPSON", dy=8, down_ms=100, hold_ms=1),
        gun("UZI", dy=6, down_ms=100, hold_ms=1),
        gun("556 bullets", dy=4, down_ms=5, hold_ms=5),
        gun("556 4 times scope", dy=8, down_ms=5, hold_ms=5),
        gun("762 bullets", dy=2, down_ms=5, hold_ms=5),
    ]


def parse_oem_ini(ini_path: str) -> Tuple[bool, str, Dict[str, Any], str]:
    """
    Parse OEM Windows INI config (`save.ini`, `config.ini`, `configReset.ini`).
    Returns (ok, message, profiles_dict, active_profile_name).
    """
    try:
        ini = configparser.ConfigParser(strict=False, inline_comment_prefixes=("//", ";"))
        try:
            ini.read(ini_path, encoding="gbk")
        except Exception:
            ini.read(ini_path, encoding="utf-8", errors="ignore")

        share = ini["ShareData"] if "ShareData" in ini else {}
        init_sec = ini["Init"] if "Init" in ini else {}

        def get_int(sec: Any, key: str, default: int) -> int:
            val = sec.get(key, share.get(key, default)) if hasattr(sec, "get") else default
            try:
                return int(str(val).split("//")[0].strip())
            except ValueError:
                return default

        # Shared DPI
        active_dpi = get_int(share, "DPI_LEVEL", 0)
        usb_idx = get_int(share, "USB_SPEED", 2)
        poll_rate = OEM_USB_SPEED_TO_HZ.get(usb_idx, 500)

        led_mode = get_int(share, "LED_TYPE", 7)
        led_speed = get_int(share, "LED_CYC_TIME", get_int(share, "LED_CYCTIME", 4))
        led_symm = get_int(share, "LED_FEATURE_SYMMETRY", 0) == 1
        led_direc = "ccw" if get_int(share, "LED_FEATURE_DIREC", 0) == 1 else "cw"
        led_bright = max(1, min(5, get_int(share, "LED_BRIGHT", 4)))
        cyc_mask = get_int(share, "CYC_7COL_EN", 127)

        shared_colors = []
        shared_enables = []
        for i in range(7):
            r = min(15, get_int(share, f"LED_USER{i}_R", 0)) * 17
            g = min(15, get_int(share, f"LED_USER{i}_G", 15)) * 17
            b = min(15, get_int(share, f"LED_USER{i}_B", 15)) * 17
            shared_colors.append([r, g, b])
            shared_enables.append(bool(cyc_mask & (1 << i)))

        profile_names = ["Office", "Game I", "Game II", "Media"]
        for i, key in enumerate(["ConfigName1_EN", "ConfigName2_EN", "ConfigName3_EN", "ConfigName4_EN"]):
            if key in init_sec and init_sec[key].strip():
                profile_names[i] = init_sec[key].strip()

        profiles: Dict[str, Any] = {}
        for p_idx, p_name in enumerate(profile_names):
            sec = ini[f"Config{p_idx}"] if f"Config{p_idx}" in ini else {}
            k_defaults = [1, 3, 2, 6, 15, 14, 5, 4]
            btn_keys = ["button1", "button2", "button3", "button4", "button5", "button6", "button7", "button8"]
            buttons = {}
            for ui_i, bkey in enumerate(btn_keys):
                fun_id = get_int(sec, f"K{ui_i}", k_defaults[ui_i])
                buttons[bkey] = OEM_FUN_TO_LEGACY_CODE.get(fun_id, 0x00)

            p_stages = []
            for i in range(6):
                step_idx = get_int(sec, f"DPI_SET{i}", [6, 8, 11, 12, 14, 17][i])
                dpi_val = OEM_DPI_STEP_IDX_TO_DPI.get(step_idx, 1200)
                en = get_int(sec, f"DPI_SET_EN{i}", 1) == 1
                dr = min(15, get_int(sec, f"DPI{i}_R", 0)) * 17
                dg = min(15, get_int(sec, f"DPI{i}_G", 15)) * 17
                db = min(15, get_int(sec, f"DPI{i}_B", 15)) * 17
                p_stages.append({"dpi": dpi_val, "enabled": en, "color": [dr, dg, db]})

            p_r_ens = [get_int(sec, f"LED_REACT_EN{i}", 1) == 1 for i in range(8)]
            p_r_types = [get_int(sec, f"LED_REACT_TYPE{i}", 0) for i in range(8)]

            profiles[p_name] = {
                "buttons": buttons,
                "dpi": {
                    "active_stage": max(0, min(5, get_int(sec, "DPI_LEVEL", active_dpi))),
                    "stages": p_stages,
                },
                "lighting": {
                    "mode": get_int(sec, "LED_TYPE", led_mode),
                    "speed": get_int(sec, "LED_CYC_TIME", get_int(sec, "LED_CYCTIME", led_speed)),
                    "brightness": max(1, min(5, get_int(sec, "LED_BRIGHT", led_bright))),
                    "direction": "ccw" if get_int(sec, "LED_FEATURE_DIREC", 1 if led_direc == "ccw" else 0) == 1 else "cw",
                    "symmetry": get_int(sec, "LED_FEATURE_SYMMETRY", 1 if led_symm else 0) == 1,
                    "colors": [list(c) for c in shared_colors],
                    "color_enables": list(shared_enables),
                    "button_response": {
                        "enables": p_r_ens,
                        "types": p_r_types,
                    },
                },
                "performance": {
                    "polling_rate": OEM_USB_SPEED_TO_HZ.get(get_int(sec, "USB_SPEED", usb_idx), poll_rate),
                    "sensitivity": get_int(sec, "DPI_SPEED", 6),
                    "scroll_speed": get_int(sec, "WHEEL_SPEED", 4),
                    "double_click_speed": 140,
                    "fire_delay": get_int(sec, "FIRE_TIME", 50),
                },
            }

        cur_idx = max(0, min(len(profile_names) - 1, get_int(init_sec, "CurConfig", 0)))
        return True, f"Imported OEM INI with {len(profiles)} profiles.", profiles, profile_names[cur_idx]
    except Exception as exc:
        return False, f"Failed to parse OEM INI: {exc}", {}, "Office"


def export_oem_ini(profiles: Dict[str, Any], active_profile_name: str, out_path: str) -> None:
    """Export current profiles to an OEM-compatible `.ini` file."""
    legacy_to_fun = {v: k for k, v in OEM_FUN_TO_LEGACY_CODE.items()}
    names = list(profiles.keys())[:4]
    while len(names) < 4:
        names.append(names[-1])

    active_cfg = profiles.get(active_profile_name, profiles[names[0]])
    led = active_cfg.get("lighting", {})
    perf = active_cfg.get("performance", {})
    dpi_cfg = active_cfg.get("dpi", {})

    lines = [
        "[Init]",
        f"CurConfig={names.index(active_profile_name) if active_profile_name in names else 0}",
        f"ConfigNum={len(names)}",
        f"ConfigName1_EN={names[0]}",
        f"ConfigName2_EN={names[1]}",
        f"ConfigName3_EN={names[2]}",
        f"ConfigName4_EN={names[3]}",
        "",
        "[ShareData]",
        f"DPI_LEVEL={dpi_cfg.get('active_stage', 0)}",
        f"USB_SPEED={HZ_TO_OEM_USB_SPEED.get(perf.get('polling_rate', 500), 2)}",
        f"LED_TYPE={led.get('mode', 7)}",
        f"LED_CYC_TIME={led.get('speed', 4)}",
        f"LED_BRIGHT={led.get('brightness', 4)}",
        f"LED_FEATURE_SYMMETRY={1 if led.get('symmetry') else 0}",
        f"LED_FEATURE_DIREC={1 if led.get('direction') == 'ccw' else 0}",
        f"DPI_SPEED={perf.get('sensitivity', 6)}",
        f"WHEEL_SPEED={perf.get('scroll_speed', 4)}",
        f"FIRE_TIME={perf.get('fire_delay', 50)}",
    ]

    for p_idx, pname in enumerate(names):
        pcfg = profiles[pname]
        btns = pcfg.get("buttons", {})
        react = pcfg.get("lighting", {}).get("button_response", {})
        r_ens = react.get("enables", [True] * 8)
        r_types = react.get("types", [0] * 8)
        lines.append(f"\n[Config{p_idx}]")
        for ui_i in range(8):
            val = btns.get(f"button{ui_i + 1}", 0x21)
            fun_id = legacy_to_fun.get(val, 0) if isinstance(val, int) else 0
            lines.append(f"K{ui_i}={fun_id}")
        for i in range(8):
            lines.append(f"LED_REACT_EN{i}={1 if (i < len(r_ens) and r_ens[i]) else 0}")
        for i in range(8):
            lines.append(f"LED_REACT_TYPE{i}={int(r_types[i]) if i < len(r_types) else 0}")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
