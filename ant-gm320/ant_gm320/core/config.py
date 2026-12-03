"""
Configuration and Profile Management for Ant Esports GM320.
Handles persistent storage in ~/.config/ant-gm320/config.json,
profile switching, importing/exporting JSON, OEM INI, and `.dat` macro packs.
"""

import copy
import json
import os
from typing import Any, Dict, List, Optional, Tuple

from ant_gm320.core.oem_presets import (
    decode_oem_dat_file,
    export_oem_ini,
    load_builtin_oem_macros,
    parse_oem_ini,
)

CONFIG_DIR = os.path.expanduser("~/.config/ant-gm320")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")


def _default_palette() -> List[List[int]]:
    return [
        [255, 0, 85],
        [0, 229, 255],
        [255, 220, 0],
        [0, 255, 136],
        [150, 0, 255],
        [255, 110, 0],
        [0, 120, 255],
    ]


def _default_custom_lighting() -> Dict[str, Any]:
    return {
        "enabled": False,
        "effect": "keyframe_wave",  # "keyframe_wave", "gradient_flow", "dpi_reactive", "click_burst", "system_temp"
        "fps": 30,
        "speed": 1.0,
        "brightness": 100,
        "reactive_trigger": "left_click",
        "keyframes": [
            {"color": [0, 229, 255], "duration_ms": 800, "transition": "smooth"},
            {"color": [121, 40, 202], "duration_ms": 800, "transition": "smooth"},
            {"color": [255, 0, 127], "duration_ms": 800, "transition": "smooth"},
        ],
    }


def get_default_profiles() -> Dict[str, Any]:
    """Generate factory-aligned OEM default profiles: Office, Game I, Game II, Media."""
    return {
        "Office": {
            "buttons": {
                "button1": 0x21,  # Left Click
                "button2": 0x22,  # Right Click
                "button3": 0x23,  # Middle Click
                "button4": 0x2A,  # DPI Button (Top below wheel) -> LED Toggle (On/Off)
                "button5": 0x45,  # Mode Button (Bottom below wheel) -> Switch Mouse Configs
                "button6": 0x35,  # Rapid Fire
                "button7": 0x24,  # Forward
                "button8": 0x25,  # Backward
            },
            "dpi": {
                "active_stage": 1,
                "stages": [
                    {"dpi": 1200, "enabled": True, "color": [0, 0, 255]},
                    {"dpi": 1600, "enabled": True, "color": [0, 229, 255]},
                    {"dpi": 2400, "enabled": True, "color": [0, 255, 0]},
                    {"dpi": 3200, "enabled": True, "color": [255, 0, 187]},
                    {"dpi": 4800, "enabled": True, "color": [255, 255, 0]},
                    {"dpi": 6400, "enabled": True, "color": [255, 60, 0]},
                ],
            },
            "lighting": {
                "mode": 7,  # Ambilight
                "speed": 3,
                "brightness": 4,
                "direction": "ccw",
                "symmetry": True,
                "single_color": False,
                "overwrite": False,
                "colors": _default_palette(),
                "color_enables": [True] * 7,
                "button_response": {
                    "enables": [True] * 8,
                    "types": [0, 0, 0, 0, 0, 0, 0, 3],
                },
                "custom": _default_custom_lighting(),
            },
            "performance": {
                "polling_rate": 500,
                "sensitivity": 6,
                "scroll_speed": 4,
                "double_click_speed": 140,
                "fire_delay": 50,
            },
        },
        "Game I": {
            "buttons": {
                "button1": 0x21,
                "button2": 0x22,
                "button3": 0x23,
                "button4": 0x26,
                "button5": 0x29,
                "button6": 0x35,
                "button7": 0x24,
                "button8": 0x25,
            },
            "dpi": {
                "active_stage": 1,
                "stages": [
                    {"dpi": 400, "enabled": True, "color": [255, 0, 0]},
                    {"dpi": 800, "enabled": True, "color": [0, 150, 255]},
                    {"dpi": 1200, "enabled": True, "color": [255, 255, 0]},
                    {"dpi": 1600, "enabled": True, "color": [0, 255, 0]},
                    {"dpi": 3200, "enabled": True, "color": [255, 0, 255]},
                    {"dpi": 6400, "enabled": True, "color": [0, 255, 255]},
                ],
            },
            "lighting": {
                "mode": 6,  # Neon
                "speed": 5,
                "brightness": 5,
                "direction": "cw",
                "symmetry": True,
                "single_color": False,
                "overwrite": False,
                "colors": _default_palette(),
                "color_enables": [True] * 7,
                "button_response": {
                    "enables": [True] * 8,
                    "types": [2, 2, 0, 0, 0, 1, 1, 1],
                },
                "custom": _default_custom_lighting(),
            },
            "performance": {
                "polling_rate": 1000,
                "sensitivity": 6,
                "scroll_speed": 4,
                "double_click_speed": 130,
                "fire_delay": 40,
            },
        },
        "Game II": {
            "buttons": {
                "button1": 0x21,
                "button2": 0x22,
                "button3": 0x23,
                "button4": 0x26,
                "button5": 0x29,
                "button6": 0x35,
                "button7": 0x24,
                "button8": 0x25,
            },
            "dpi": {
                "active_stage": 2,
                "stages": [
                    {"dpi": 800, "enabled": True, "color": [0, 255, 255]},
                    {"dpi": 1600, "enabled": True, "color": [255, 0, 150]},
                    {"dpi": 2400, "enabled": True, "color": [255, 255, 0]},
                    {"dpi": 3200, "enabled": True, "color": [0, 255, 50]},
                    {"dpi": 6400, "enabled": True, "color": [255, 50, 0]},
                    {"dpi": 12800, "enabled": True, "color": [180, 0, 255]},
                ],
            },
            "lighting": {
                "mode": 1,  # Cycle Breathing
                "speed": 5,
                "brightness": 4,
                "direction": "cw",
                "symmetry": False,
                "single_color": False,
                "overwrite": False,
                "colors": _default_palette(),
                "color_enables": [True] * 7,
                "button_response": {
                    "enables": [True] * 8,
                    "types": [0] * 8,
                },
                "custom": _default_custom_lighting(),
            },
            "performance": {
                "polling_rate": 1000,
                "sensitivity": 7,
                "scroll_speed": 5,
                "double_click_speed": 130,
                "fire_delay": 35,
            },
        },
        "Media": {
            "buttons": {
                "button1": 0x21,
                "button2": 0x22,
                "button3": 0x23,
                "button4": 0x26,
                "button5": 0x29,
                "button6": 0x51,  # Play / Pause
                "button7": 0x55,  # Next Track
                "button8": 0x56,  # Prev Track
            },
            "dpi": {
                "active_stage": 1,
                "stages": [
                    {"dpi": 1000, "enabled": True, "color": [0, 200, 255]},
                    {"dpi": 1600, "enabled": True, "color": [255, 150, 0]},
                    {"dpi": 2400, "enabled": True, "color": [255, 0, 100]},
                    {"dpi": 3200, "enabled": True, "color": [0, 255, 100]},
                    {"dpi": 4800, "enabled": False, "color": [255, 255, 0]},
                    {"dpi": 6400, "enabled": False, "color": [255, 0, 0]},
                ],
            },
            "lighting": {
                "mode": 2,  # Static Light On
                "speed": 4,
                "brightness": 3,
                "direction": "cw",
                "symmetry": False,
                "single_color": True,
                "overwrite": False,
                "colors": _default_palette(),
                "color_enables": [True] * 7,
                "button_response": {
                    "enables": [True] * 8,
                    "types": [0] * 8,
                },
                "custom": _default_custom_lighting(),
            },
            "performance": {
                "polling_rate": 500,
                "sensitivity": 6,
                "scroll_speed": 4,
                "double_click_speed": 140,
                "fire_delay": 50,
            },
        },
    }


def _default_daemon_settings() -> Dict[str, Any]:
    return {
        "enabled": False,
        "start_minimized": False,
        "auto_profile_rules": [],  # [{"wm_class": "steam_app_...", "profile": "Game I"}]
    }


class ConfigManager:
    """Manages persistent profiles, OEM presets, macros, and daemon rules."""

    def __init__(self, config_file: Optional[str] = None):
        self.config_file = config_file or CONFIG_FILE
        self.profiles: Dict[str, Any] = {}
        self.active_profile_name: str = "Office"
        self.macros: List[Dict[str, Any]] = []
        self.daemon: Dict[str, Any] = _default_daemon_settings()
        self.load()

    def load(self) -> None:
        """Load JSON config, or auto-seed OEM defaults + OEM macros."""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.profiles = data.get("profiles", {})
                self.active_profile_name = data.get("active_profile", "Office")
                self.macros = data.get("macros", [])
                self.daemon = {**_default_daemon_settings(), **data.get("daemon", {})}
                if self.profiles:
                    if self.active_profile_name not in self.profiles:
                        self.active_profile_name = next(iter(self.profiles.keys()), "Office")
                    if not self.macros:
                        self.macros = load_builtin_oem_macros()
                    return
            except Exception:
                pass

        user_save_ini = os.path.expanduser("~/Downloads/save.ini")
        if os.path.exists(user_save_ini):
            ok, _ = self.import_ini(user_save_ini)
            if ok:
                if not self.macros:
                    self.macros = load_builtin_oem_macros()
                    self.save()
                return

        self.profiles = get_default_profiles()
        self.active_profile_name = "Office"
        self.macros = load_builtin_oem_macros()
        self.daemon = _default_daemon_settings()
        self.save()

    def save(self) -> None:
        """Persist current configuration atomically."""
        cfg_dir = os.path.dirname(self.config_file) or CONFIG_DIR
        os.makedirs(cfg_dir, exist_ok=True)
        data = {
            "active_profile": self.active_profile_name,
            "profiles": self.profiles,
            "macros": self.macros,
            "daemon": self.daemon,
        }
        tmp_path = f"{self.config_file}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp_path, self.config_file)

    @property
    def current_profile(self) -> Dict[str, Any]:
        if self.active_profile_name not in self.profiles:
            self.active_profile_name = next(iter(self.profiles.keys()), "Office")
        return self.profiles[self.active_profile_name]

    def set_active_profile(self, name: str) -> None:
        if name in self.profiles:
            self.active_profile_name = name
            self.save()

    def add_profile(self, name: str, clone_from: Optional[str] = None) -> None:
        if clone_from and clone_from in self.profiles:
            self.profiles[name] = copy.deepcopy(self.profiles[clone_from])
        else:
            self.profiles[name] = copy.deepcopy(get_default_profiles()["Office"])
        self.active_profile_name = name
        self.save()

    def delete_profile(self, name: str) -> bool:
        if len(self.profiles) <= 1:
            return False
        if name in self.profiles:
            del self.profiles[name]
            if self.active_profile_name == name:
                self.active_profile_name = next(iter(self.profiles.keys()))
            self.save()
            return True
        return False

    def reset_to_defaults(self, reset_macros: bool = False) -> None:
        self.profiles = get_default_profiles()
        self.active_profile_name = "Office"
        if reset_macros:
            self.macros = load_builtin_oem_macros()
        self.save()

    def export_profile(self, file_path: str, profile_name: Optional[str] = None) -> None:
        if file_path.lower().endswith(".ini"):
            export_oem_ini(self.profiles, profile_name or self.active_profile_name, file_path)
            return
        name = profile_name or self.active_profile_name
        data = {
            "version": "2.0",
            "device": "Ant Esports GM320 RGB",
            "profile_name": name,
            "profile_data": self.profiles.get(name, {}),
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def import_ini(self, ini_path: str) -> Tuple[bool, str]:
        ok, msg, new_profiles, active = parse_oem_ini(ini_path)
        if not ok:
            return False, msg
        self.profiles = new_profiles
        self.active_profile_name = active
        if not self.macros:
            self.macros = load_builtin_oem_macros()
        self.save()
        return True, msg

    def import_dat_macros(self, dat_path: str) -> Tuple[bool, str]:
        loaded = decode_oem_dat_file(dat_path, category=os.path.basename(dat_path))
        if not loaded:
            return False, "No valid macros found in .dat file."
        existing_names = {m.get("name") for m in self.macros}
        added = 0
        for m in loaded:
            d = m.to_dict()
            if d["name"] not in existing_names:
                self.macros.append(d)
                existing_names.add(d["name"])
                added += 1
        self.save()
        return True, f"Imported {added} macros from {os.path.basename(dat_path)}."

    def import_profile(self, file_path: str) -> Tuple[bool, str]:
        lower = file_path.lower()
        if lower.endswith(".ini"):
            return self.import_ini(file_path)
        if lower.endswith(".dat"):
            return self.import_dat_macros(file_path)
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            name = data.get("profile_name", "Imported Profile")
            profile_data = data.get("profile_data")
            if not profile_data:
                return False, "Invalid profile JSON format."

            base_name = name
            counter = 1
            while name in self.profiles:
                name = f"{base_name} ({counter})"
                counter += 1

            self.profiles[name] = profile_data
            self.active_profile_name = name
            self.save()
            return True, f"Imported profile '{name}' successfully!"
        except Exception as exc:
            return False, f"Failed to import profile: {exc}"
