"""DexNav App — Modern dark theme, type colors, and sprite utilities."""

import os
from typing import Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

# ─── Paths ──────────────────────────────────────────────────────────────
PROJECT_DIR = "/home/vibecoder/Projects/dexnav_app"
DB_PATH = os.path.join(PROJECT_DIR, "dexnav_database.db")
DEFAULT_SAV_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.sav"
DEFAULT_ROM_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba"
ASSETS_SPRITES_DIR = os.path.join(PROJECT_DIR, "assets", "sprites")
ASSETS_MAP_TILES_DIR = os.path.join(PROJECT_DIR, "assets", "map_tiles")
ASSETS_NPC_SPRITES_DIR = os.path.join(PROJECT_DIR, "assets", "npc_sprites")

# ─── Type Colors ────────────────────────────────────────────────────────
TYPE_COLORS: Dict[str, str] = {
    "Normal": "#94a3b8",
    "Fire": "#ef4444",
    "Water": "#3b82f6",
    "Grass": "#22c55e",
    "Electric": "#eab308",
    "Ice": "#06b6d4",
    "Fighting": "#dc2626",
    "Poison": "#a855f7",
    "Ground": "#d97706",
    "Flying": "#818cf8",
    "Psychic": "#ec4899",
    "Bug": "#84cc16",
    "Rock": "#a16207",
    "Ghost": "#6366f1",
    "Dragon": "#4f46e5",
    "Dark": "#475569",
    "Steel": "#64748b",
    "Fairy": "#f472b6",
    "Stellar": "#14b8a6",
}

# ─── Caches ─────────────────────────────────────────────────────────────
_SPRITE_CACHE: Dict[tuple, Optional[QPixmap]] = {}
_NPC_SPRITE_CACHE: Dict[int, Optional[QPixmap]] = {}
_MAP_TILE_CACHE: Dict[tuple, Optional[QPixmap]] = {}

# ─── Stylesheet ─────────────────────────────────────────────────────────
APP_STYLESHEET = """
/* DexNav — Modern Dark (matches Quetzal Companion) */
QMainWindow, QWidget {
    background-color: #141926;
    color: #f3e6dc;
    font-family: 'Inter', 'Noto Sans', 'Segoe UI', sans-serif;
    font-size: 13px;
}
QFrame#PanelCard {
    background-color: #1c2130;
    border: 1px solid #2d3248;
    border-radius: 8px;
}
QFrame#HeaderBar {
    background-color: #0f131e;
    border-bottom: 1px solid #2d3248;
}
QFrame#PanelCard QLabel, QFrame#HeaderBar QLabel {
    background-color: transparent;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #0f131e;
    color: #f3e6dc;
    border: 1px solid #2d3248;
    border-radius: 6px;
    padding: 6px 10px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #f7b277;
}
QComboBox::drop-down { border: none; width: 22px; }
QPushButton {
    background-color: #1c2130;
    color: #f3e6dc;
    border: 1px solid #2d3248;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #252b42;
    border-color: #575272;
    color: #fcf4eb;
}
QPushButton:checked {
    background-color: #f7b277;
    border-color: #f7b277;
    color: #0f131e;
}
QListView, QTableWidget, QTreeWidget {
    background-color: #0f131e;
    border: 1px solid #2d3248;
    border-radius: 6px;
    outline: none;
}
QListView::item, QTableWidget::item {
    padding: 6px 8px;
    border-bottom: 1px solid #1c2130;
}
QListView::item:selected, QTableWidget::item:selected {
    background-color: #f7b277;
    color: #0f131e;
    font-weight: 700;
}
QHeaderView::section {
    background-color: #1c2130;
    color: #f7b277;
    border: none;
    border-bottom: 1px solid #2d3248;
    padding: 6px 8px;
    font-weight: 600;
    font-size: 12px;
}
QScrollBar:vertical {
    background: #0f131e;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #575272;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QCheckBox { spacing: 6px; color: #f3e6dc; }
QCheckBox::indicator {
    width: 14px; height: 14px;
    border: 1px solid #575272;
    border-radius: 3px;
    background-color: #0f131e;
}
QCheckBox::indicator:checked {
    border-color: #f7b277;
    background-color: #f7b277;
}
QProgressBar {
    background-color: #0f131e;
    border-radius: 4px;
    text-align: center;
    color: #0f131e;
    font-weight: 700;
}
QProgressBar::chunk { border-radius: 4px; }
QToolTip {
    background-color: #1c2130;
    color: #f3e6dc;
    border: 1px solid #2d3248;
    border-radius: 4px;
    padding: 4px 8px;
}
"""

# ─── Helper Functions ──────────────────────────────────────────────────

def get_form_label(
    species_id: int,
    nat_dex: int,
    base_species_id: int,
    type1: str = "",
    type2: str = "",
) -> str:
    """Classify form variants cleanly for UI badges."""
    if species_id == base_species_id:
        return "Standard"
    if 899 <= species_id <= 948:
        if species_id in (900, 912):
            return "Mega X"
        if species_id in (901, 913):
            return "Mega Y"
        if species_id in (947, 948):
            return "Primal"
        return "Mega"
    if 949 <= species_id <= 966:
        return "Alolan"
    if 967 <= species_id <= 985:
        return "Galarian"
    if 986 <= species_id <= 999:
        return f"Cap {species_id - 985}"
    if 1028 <= species_id <= 1030:
        return {1028: "Sunny", 1029: "Rainy", 1030: "Snowy"}.get(species_id, "Form")
    if 1031 <= species_id <= 1033:
        return {1031: "Attack", 1032: "Defense", 1033: "Speed"}.get(species_id, "Form")
    if 1041 <= species_id <= 1045:
        return {1041: "Heat", 1042: "Wash", 1043: "Frost", 1044: "Fan", 1045: "Mow"}.get(species_id, "Rotom")
    if species_id == 1046:
        return "Origin"
    if species_id == 1047:
        return "Sky"
    if 1065 <= species_id <= 1067:
        return "Therian"
    if species_id == 1077:
        return "Black"
    if species_id == 1078:
        return "White"
    if 1223 <= species_id <= 1239:
        return "Hisuian"
    if 1363 <= species_id <= 1369:
        return "Paldean"
    if 1435 <= species_id <= 1470:
        return "G-Max"
    if 1471 <= species_id <= 1519:
        if species_id == 1497:
            return "Mega X"
        if species_id == 1498:
            return "Mega Y"
        if species_id in (1500, 1502, 1503):
            return "Mega Z"
        return "Mega"
    clean_t = type1 if (not type2 or type2 == type1 or type2 == "None") else f"{type1}/{type2}"
    return clean_t or f"Form #{species_id}"


MEGA_SPECIES_IDS = frozenset(list(range(899, 949)) + list(range(1471, 1520)))


def format_species_display_name(species_id: int, base_name: str) -> str:
    """Return human-readable Mega/Primal/Form name for trainers & UI badges."""
    if species_id in (947, 948):
        return f"Primal {base_name}"
    if species_id in (900, 912, 1497):
        return f"Mega {base_name} X"
    if species_id in (901, 913, 1498):
        return f"Mega {base_name} Y"
    if species_id in (1500, 1502, 1503):
        return f"Mega {base_name} Z"
    if species_id in MEGA_SPECIES_IDS:
        return f"Mega {base_name}"
    return base_name


def get_sprite_pixmap(species_id: int, nat_dex: int = 0, size: int = 72) -> Optional[QPixmap]:
    """Load scaled sprite PNG from assets/sprites with NatDex fallback and Mega→Base fallback."""
    key = (species_id, nat_dex, size)
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    candidates = [species_id]
    if nat_dex and nat_dex != species_id:
        candidates.append(nat_dex)
    # Mega fallback: try base species
    if species_id >= 899:
        for bc in (species_id - 898, species_id - 1470, species_id - 948):
            if 1 <= bc <= 1025:
                candidates.append(bc)

    pixmap: Optional[QPixmap] = None
    for cid in candidates:
        path = os.path.join(ASSETS_SPRITES_DIR, f"{cid}.png")
        if os.path.exists(path):
            raw = QPixmap(path)
            if not raw.isNull():
                pixmap = raw.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                break

    _SPRITE_CACHE[key] = pixmap
    return pixmap


def style_type_pill(label, tname: str) -> None:
    """Apply rounded Pokémon type badge styling to a QLabel."""
    color = TYPE_COLORS.get(tname, "#475569")
    label.setText(tname.upper())
    label.setStyleSheet(
        f"background-color: {color}; color: #ffffff; border-radius: 4px; "
        f"padding: 3px 9px; font-weight: 700; font-size: 11px;"
    )


def get_npc_sprite_pixmap(gfx_id: int) -> Optional[QPixmap]:
    """Load cached NPC/Trainer overworld front sprite from assets/npc_sprites."""
    if gfx_id < 0:
        return None
    if gfx_id in _NPC_SPRITE_CACHE:
        return _NPC_SPRITE_CACHE[gfx_id]
    path = os.path.join(ASSETS_NPC_SPRITES_DIR, f"{gfx_id}.png")
    pm: Optional[QPixmap] = None
    if os.path.exists(path):
        raw = QPixmap(path)
        if not raw.isNull():
            pm = raw
    _NPC_SPRITE_CACHE[gfx_id] = pm
    return pm


def get_map_tile_pixmap(map_group: int, map_num: int) -> Optional[QPixmap]:
    """Load cached 16x16 in-game tileset PNG for a Hoenn map."""
    key = (map_group, map_num)
    if key in _MAP_TILE_CACHE:
        return _MAP_TILE_CACHE[key]
    path = os.path.join(ASSETS_MAP_TILES_DIR, f"{map_group}_{map_num}.png")
    pm: Optional[QPixmap] = None
    if os.path.exists(path):
        raw = QPixmap(path)
        if not raw.isNull():
            pm = raw
    _MAP_TILE_CACHE[key] = pm
    return pm