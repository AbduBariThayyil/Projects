"""DexNav — Battle Simulator: Type Effectiveness, Damage Calculator, Team Builder."""

import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QAbstractListModel, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..dexnav_theme import (
    DB_PATH,
    TYPE_COLORS,
    format_species_display_name,
    get_sprite_pixmap,
    style_type_pill,
)

from ..dexnav_save_sync import SaveSnapshot


# Type effectiveness chart (Gen 6+)
TYPE_CHART = {
    "Normal": {"Rock": 0.5, "Ghost": 0, "Steel": 0.5},
    "Fire": {"Fire": 0.5, "Water": 0.5, "Grass": 2, "Ice": 2, "Bug": 2, "Rock": 0.5, "Dragon": 0.5, "Steel": 2},
    "Water": {"Fire": 2, "Water": 0.5, "Grass": 0.5, "Ground": 2, "Rock": 2, "Dragon": 0.5},
    "Electric": {"Water": 2, "Electric": 0.5, "Grass": 0.5, "Ground": 0, "Flying": 2, "Dragon": 0.5},
    "Grass": {"Fire": 0.5, "Water": 2, "Grass": 0.5, "Poison": 0.5, "Ground": 2, "Flying": 0.5, "Bug": 0.5, "Rock": 2, "Dragon": 0.5, "Steel": 0.5},
    "Ice": {"Fire": 0.5, "Water": 0.5, "Grass": 2, "Ice": 0.5, "Ground": 2, "Flying": 2, "Dragon": 2, "Steel": 0.5},
    "Fighting": {"Normal": 2, "Ice": 2, "Poison": 0.5, "Flying": 0.5, "Psychic": 0.5, "Bug": 0.5, "Rock": 2, "Ghost": 0, "Dark": 2, "Steel": 2, "Fairy": 0.5},
    "Poison": {"Grass": 2, "Poison": 0.5, "Ground": 0.5, "Rock": 0.5, "Ghost": 0.5, "Steel": 0, "Fairy": 2},
    "Ground": {"Fire": 2, "Electric": 2, "Grass": 0.5, "Poison": 2, "Flying": 0, "Bug": 0.5, "Rock": 2, "Steel": 2},
    "Flying": {"Electric": 0.5, "Grass": 2, "Fighting": 2, "Bug": 2, "Rock": 0.5, "Steel": 0.5},
    "Psychic": {"Fighting": 2, "Poison": 2, "Psychic": 0.5, "Dark": 0, "Steel": 0.5},
    "Bug": {"Fire": 0.5, "Grass": 2, "Fighting": 0.5, "Poison": 0.5, "Flying": 0.5, "Psychic": 2, "Ghost": 0.5, "Dark": 2, "Steel": 0.5, "Fairy": 0.5},
    "Rock": {"Fire": 2, "Ice": 2, "Fighting": 0.5, "Ground": 0.5, "Flying": 2, "Bug": 2, "Steel": 0.5},
    "Ghost": {"Normal": 0, "Psychic": 2, "Ghost": 2, "Dark": 0.5},
    "Dragon": {"Dragon": 2, "Steel": 0.5, "Fairy": 0},
    "Dark": {"Fighting": 0.5, "Psychic": 2, "Ghost": 2, "Dark": 0.5, "Fairy": 0.5},
    "Steel": {"Fire": 0.5, "Water": 0.5, "Electric": 0.5, "Ice": 2, "Rock": 2, "Steel": 0.5, "Fairy": 2},
    "Fairy": {"Fire": 0.5, "Fighting": 2, "Poison": 0.5, "Dragon": 2, "Dark": 2, "Steel": 0.5},
    "Stellar": {},
}

ALL_TYPES = list(TYPE_CHART.keys())


def get_effectiveness(attack_type: str, defend_types: Tuple[str, str]) -> float:
    """Calculate type effectiveness multiplier."""
    if attack_type not in TYPE_CHART:
        return 1.0
    mult = 1.0
    for dt in defend_types:
        if dt and dt in TYPE_CHART[attack_type]:
            mult *= TYPE_CHART[attack_type][dt]
    return mult


class BattleSimulatorView(QWidget):
    """Type Effectiveness, Damage Calculator, Team Builder."""

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self._snapshot: Optional[SaveSnapshot] = None
        self._pokemon_data: Dict[int, Dict[str, Any]] = {}
        self._moves_data: Dict[int, Dict[str, Any]] = {}
        self._abilities_data: Dict[str, Dict[str, Any]] = {}
        self._items_data: Dict[int, Dict[str, Any]] = {}

        self._load_data()
        self._build_ui()

    def _load_data(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        cur = conn.cursor()

        # Pokemon
        for row in cur.execute("SELECT id, name, hp, atk, def, spa, spd, spe, bst, type1, type2, national_dex_num, abilities, hidden_ability, base_exp FROM pokemon ORDER BY id").fetchall():
            self._pokemon_data[row[0]] = {
                "id": row[0], "name": row[1], "base_stats": {"hp": row[2], "atk": row[3], "def": row[4], "spa": row[5], "spd": row[6], "spe": row[7]},
                "bst": row[8], "type1": row[9] or "", "type2": row[10] or "",
                "nat_dex": row[11] if row[11] else row[0],
                "abilities": row[12] or "", "hidden_ability": row[13] or "",
                "base_exp": row[14],
            }

        # Moves
        for row in cur.execute("SELECT id, name, power, type, accuracy, pp, effect, priority, category FROM moves ORDER BY name").fetchall():
            self._moves_data[row[0]] = {
                "id": row[0], "name": row[1], "power": row[2], "type": row[3], "accuracy": row[4],
                "pp": row[5], "effect": row[6], "priority": row[7], "category": row[8] or "Physical",
            }

        # Items (relevant for battle)
        for row in cur.execute("SELECT id, name FROM items WHERE name LIKE '%Choice%' OR name LIKE '%Life Orb%' OR name LIKE '%Assault%' OR name LIKE '%Focus%' OR name LIKE '%Leftovers%' OR name LIKE '%Rocky Helmet%' OR name LIKE '%Weakness Policy%' OR name LIKE '%Expert Belt%' OR name LIKE '%Muscle Band%' OR name LIKE '%Wise Glasses%' OR name LIKE '%Scope Lens%' OR name LIKE '%Razor Claw%' OR name LIKE '%Light Clay%' OR name LIKE '%Terrain Extender%' OR name LIKE '%Heavy-Duty Boots%' ORDER BY name").fetchall():
            self._items_data[row[0]] = {"id": row[0], "name": row[1]}

        conn.close()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        title = QLabel("⚔️ Battle Simulator")
        title.setStyleSheet("font-size: 20px; font-weight: 800; color: #f8fafc;")
        root.addWidget(title)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter, 1)

        # ========== LEFT: DAMAGE CALCULATOR ==========
        left = QFrame()
        left.setObjectName("PanelCard")
        left.setMinimumWidth(450)
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(10)

        # Attacker setup
        atk_box = QGroupBox("🗡️ Attacker")
        atk_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        atk_lay = QGridLayout(atk_box)
        atk_lay.setSpacing(8)

        atk_lay.addWidget(QLabel("Species:"), 0, 0)
        self.atk_species = QComboBox()
        self.atk_species.addItem("— Select —", 0)
        for pid, p in sorted(self._pokemon_data.items(), key=lambda x: x[1]["name"]):
            self.atk_species.addItem(f"{p['name']} (#{pid})", pid)
        self.atk_species.currentIndexChanged.connect(self._on_attacker_changed)
        atk_lay.addWidget(self.atk_species, 0, 1, 1, 3)

        atk_lay.addWidget(QLabel("Level:"), 1, 0)
        self.atk_level = QSpinBox()
        self.atk_level.setRange(1, 100)
        self.atk_level.setValue(50)
        self.atk_level.valueChanged.connect(self._calc_damage)
        atk_lay.addWidget(self.atk_level, 1, 1)

        atk_lay.addWidget(QLabel("Nature:"), 1, 2)
        self.atk_nature = QComboBox()
        self.atk_nature.addItems(["Hardy", "Lonely", "Brave", "Adamant", "Naughty", "Bold", "Docile", "Relaxed", "Impish", "Lax",
                                   "Timid", "Hasty", "Serious", "Jolly", "Naive", "Modest", "Mild", "Quiet", "Bashful", "Rash",
                                   "Calm", "Gentle", "Sassy", "Careful", "Quirky"])
        self.atk_nature.currentIndexChanged.connect(self._calc_damage)
        atk_lay.addWidget(self.atk_nature, 1, 3)

        # IVs
        atk_lay.addWidget(QLabel("IVs:"), 2, 0)
        self.atk_ivs = {}
        for i, stat in enumerate(["HP", "Atk", "Def", "SpA", "SpD", "Spe"]):
            spin = QSpinBox()
            spin.setRange(0, 31)
            spin.setValue(31)
            spin.valueChanged.connect(self._calc_damage)
            self.atk_ivs[stat] = spin
            atk_lay.addWidget(QLabel(stat), 2, i+1)
            atk_lay.addWidget(spin, 3, i+1)

        # EVs
        atk_lay.addWidget(QLabel("EVs:"), 4, 0)
        self.atk_evs = {}
        for i, stat in enumerate(["HP", "Atk", "Def", "SpA", "SpD", "Spe"]):
            spin = QSpinBox()
            spin.setRange(0, 252)
            spin.setValue(252 if stat in ("Atk", "SpA", "Spe") else 0)
            spin.valueChanged.connect(self._calc_damage)
            self.atk_evs[stat] = spin
            atk_lay.addWidget(QLabel(stat), 4, i+1)
            atk_lay.addWidget(spin, 5, i+1)

        atk_lay.addWidget(QLabel("Ability:"), 6, 0)
        self.atk_ability = QComboBox()
        self.atk_ability.addItem("— Auto —", "")
        atk_lay.addWidget(self.atk_ability, 6, 1, 1, 3)

        atk_lay.addWidget(QLabel("Item:"), 7, 0)
        self.atk_item = QComboBox()
        self.atk_item.addItem("None", 0)
        for iid, item in self._items_data.items():
            self.atk_item.addItem(item["name"], iid)
        self.atk_item.currentIndexChanged.connect(self._calc_damage)
        atk_lay.addWidget(self.atk_item, 7, 1, 1, 3)

        atk_lay.addWidget(QLabel("Move:"), 8, 0)
        self.atk_move = QComboBox()
        self.atk_move.currentIndexChanged.connect(self._calc_damage)
        atk_lay.addWidget(self.atk_move, 8, 1, 1, 3)

        atk_lay.addWidget(QLabel("Crit Stage:"), 9, 0)
        self.atk_crit = QSpinBox()
        self.atk_crit.setRange(0, 3)
        self.atk_crit.setValue(0)
        self.atk_crit.valueChanged.connect(self._calc_damage)
        atk_lay.addWidget(self.atk_crit, 9, 1)

        atk_lay.addWidget(QLabel("Stat Stages:"), 10, 0)
        self.atk_atk_stage = QSpinBox()
        self.atk_atk_stage.setRange(-6, 6)
        self.atk_atk_stage.setValue(0)
        self.atk_atk_stage.valueChanged.connect(self._calc_damage)
        self.atk_spa_stage = QSpinBox()
        self.atk_spa_stage.setRange(-6, 6)
        self.atk_spa_stage.setValue(0)
        self.atk_spa_stage.valueChanged.connect(self._calc_damage)
        atk_lay.addWidget(QLabel("Atk:"), 10, 1)
        atk_lay.addWidget(self.atk_atk_stage, 10, 2)
        atk_lay.addWidget(QLabel("SpA:"), 10, 3)
        atk_lay.addWidget(self.atk_spa_stage, 10, 4)

        l_lay.addWidget(atk_box)

        # Defender setup
        def_box = QGroupBox("🛡️ Defender")
        def_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        def_lay = QGridLayout(def_box)
        def_lay.setSpacing(8)

        def_lay.addWidget(QLabel("Species:"), 0, 0)
        self.def_species = QComboBox()
        self.def_species.addItem("— Select —", 0)
        for pid, p in sorted(self._pokemon_data.items(), key=lambda x: x[1]["name"]):
            self.def_species.addItem(f"{p['name']} (#{pid})", pid)
        self.def_species.currentIndexChanged.connect(self._on_defender_changed)
        def_lay.addWidget(self.def_species, 0, 1, 1, 3)

        def_lay.addWidget(QLabel("Level:"), 1, 0)
        self.def_level = QSpinBox()
        self.def_level.setRange(1, 100)
        self.def_level.setValue(50)
        self.def_level.valueChanged.connect(self._calc_damage)
        def_lay.addWidget(self.def_level, 1, 1)

        def_lay.addWidget(QLabel("Nature:"), 1, 2)
        self.def_nature = QComboBox()
        self.def_nature.addItems(["Hardy", "Lonely", "Brave", "Adamant", "Naughty", "Bold", "Docile", "Relaxed", "Impish", "Lax",
                                   "Timid", "Hasty", "Serious", "Jolly", "Naive", "Modest", "Mild", "Quiet", "Bashful", "Rash",
                                   "Calm", "Gentle", "Sassy", "Careful", "Quirky"])
        self.def_nature.currentIndexChanged.connect(self._calc_damage)
        def_lay.addWidget(self.def_nature, 1, 3)

        def_lay.addWidget(QLabel("IVs:"), 2, 0)
        self.def_ivs = {}
        for i, stat in enumerate(["HP", "Atk", "Def", "SpA", "SpD", "Spe"]):
            spin = QSpinBox()
            spin.setRange(0, 31)
            spin.setValue(31)
            spin.valueChanged.connect(self._calc_damage)
            self.def_ivs[stat] = spin
            def_lay.addWidget(QLabel(stat), 2, i+1)
            def_lay.addWidget(spin, 3, i+1)

        def_lay.addWidget(QLabel("EVs:"), 4, 0)
        self.def_evs = {}
        for i, stat in enumerate(["HP", "Atk", "Def", "SpA", "SpD", "Spe"]):
            spin = QSpinBox()
            spin.setRange(0, 252)
            spin.setValue(252 if stat in ("HP", "Def", "SpD") else 0)
            spin.valueChanged.connect(self._calc_damage)
            self.def_evs[stat] = spin
            def_lay.addWidget(QLabel(stat), 4, i+1)
            def_lay.addWidget(spin, 5, i+1)

        def_lay.addWidget(QLabel("Ability:"), 6, 0)
        self.def_ability = QComboBox()
        self.def_ability.addItem("— Auto —", "")
        def_lay.addWidget(self.def_ability, 6, 1, 1, 3)

        def_lay.addWidget(QLabel("Item:"), 7, 0)
        self.def_item = QComboBox()
        self.def_item.addItem("None", 0)
        for iid, item in self._items_data.items():
            self.def_item.addItem(item["name"], iid)
        self.def_item.currentIndexChanged.connect(self._calc_damage)
        def_lay.addWidget(self.def_item, 7, 1, 1, 3)

        def_lay.addWidget(QLabel("Stat Stages:"), 8, 0)
        self.def_def_stage = QSpinBox()
        self.def_def_stage.setRange(-6, 6)
        self.def_def_stage.setValue(0)
        self.def_def_stage.valueChanged.connect(self._calc_damage)
        self.def_spd_stage = QSpinBox()
        self.def_spd_stage.setRange(-6, 6)
        self.def_spd_stage.setValue(0)
        self.def_spd_stage.valueChanged.connect(self._calc_damage)
        def_lay.addWidget(QLabel("Def:"), 8, 1)
        def_lay.addWidget(self.def_def_stage, 8, 2)
        def_lay.addWidget(QLabel("SpD:"), 8, 3)
        def_lay.addWidget(self.def_spd_stage, 8, 4)

        # Field conditions
        field_box = QGroupBox("🌍 Field Conditions")
        field_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        field_lay = QGridLayout(field_box)
        field_lay.setSpacing(6)

        self.field_weather = QComboBox()
        self.field_weather.addItems(["None", "Sun", "Rain", "Sandstorm", "Hail", "Harsh Sunlight", "Heavy Rain", "Strong Winds"])
        self.field_weather.currentIndexChanged.connect(self._calc_damage)
        field_lay.addWidget(QLabel("Weather:"), 0, 0)
        field_lay.addWidget(self.field_weather, 0, 1)

        self.field_terrain = QComboBox()
        self.field_terrain.addItems(["None", "Electric", "Grassy", "Misty", "Psychic"])
        self.field_terrain.currentIndexChanged.connect(self._calc_damage)
        field_lay.addWidget(QLabel("Terrain:"), 0, 2)
        field_lay.addWidget(self.field_terrain, 0, 3)

        self.reflect = QCheckBox("Reflect")
        self.reflect.toggled.connect(self._calc_damage)
        self.light_screen = QCheckBox("Light Screen")
        self.light_screen.toggled.connect(self._calc_damage)
        self.aurora_veil = QCheckBox("Aurora Veil")
        self.aurora_veil.toggled.connect(self._calc_damage)
        field_lay.addWidget(self.reflect, 1, 0)
        field_lay.addWidget(self.light_screen, 1, 1)
        field_lay.addWidget(self.aurora_veil, 1, 2)

        self.stealth_rock = QCheckBox("Stealth Rock")
        self.stealth_rock.toggled.connect(self._calc_damage)
        self.spikes = QSpinBox()
        self.spikes.setRange(0, 3)
        self.spikes.setValue(0)
        self.spikes.valueChanged.connect(self._calc_damage)
        self.toxic_spikes = QSpinBox()
        self.toxic_spikes.setRange(0, 2)
        self.toxic_spikes.setValue(0)
        self.toxic_spikes.valueChanged.connect(self._calc_damage)
        field_lay.addWidget(self.stealth_rock, 2, 0)
        field_lay.addWidget(QLabel("Spikes:"), 2, 1)
        field_lay.addWidget(self.spikes, 2, 2)
        field_lay.addWidget(QLabel("Toxic Spikes:"), 2, 3)
        field_lay.addWidget(self.toxic_spikes, 2, 4)

        def_lay.addWidget(field_box, 9, 0, 1, 5)

        l_lay.addWidget(def_box)

        # Damage Result
        result_box = QGroupBox("💥 Damage Result")
        result_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        res_lay = QVBoxLayout(result_box)

        self.damage_main = QLabel("Select Pokémon and Move")
        self.damage_main.setStyleSheet("font-size: 24px; font-weight: 800; color: #fde047; text-align: center;")
        self.damage_main.setAlignment(Qt.AlignCenter)
        res_lay.addWidget(self.damage_main)

        self.damage_detail = QLabel("")
        self.damage_detail.setStyleSheet("color: #a69eb8; font-size: 12px; text-align: center;")
        self.damage_detail.setAlignment(Qt.AlignCenter)
        res_lay.addWidget(self.damage_detail)

        self.damage_breakdown = QLabel("")
        self.damage_breakdown.setWordWrap(True)
        self.damage_breakdown.setStyleSheet("color: #c9bfcf; font-size: 11px; font-family: monospace;")
        res_lay.addWidget(self.damage_breakdown)

        l_lay.addWidget(result_box)
        l_lay.addStretch()

        l_scroll = QScrollArea()
        l_scroll.setWidgetResizable(True)
        l_scroll.setFrameShape(QFrame.NoFrame)
        l_scroll.setWidget(left)
        splitter.addWidget(l_scroll)

        # ========== RIGHT: TYPE EFFECTIVENESS & TEAM BUILDER ==========
        right = QFrame()
        right.setObjectName("PanelCard")
        right.setMinimumWidth(400)
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(12, 12, 12, 12)
        r_lay.setSpacing(10)

        # Type Effectiveness Matrix
        type_box = QGroupBox("📊 Type Effectiveness Matrix")
        type_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        type_lay = QVBoxLayout(type_box)

        # Attacking type selector
        atk_type_row = QHBoxLayout()
        atk_type_row.addWidget(QLabel("Attacking Type:"))
        self.atk_type_combo = QComboBox()
        self.atk_type_combo.addItems(["All"] + ALL_TYPES)
        self.atk_type_combo.currentIndexChanged.connect(self._update_type_chart)
        atk_type_row.addWidget(self.atk_type_combo)
        atk_type_row.addStretch()
        type_lay.addLayout(atk_type_row)

        # Defending types
        def_type_row = QHBoxLayout()
        def_type_row.addWidget(QLabel("Defending Type 1:"))
        self.def_type1 = QComboBox()
        self.def_type1.addItems(["None"] + ALL_TYPES)
        self.def_type1.currentIndexChanged.connect(self._update_type_chart)
        def_type_row.addWidget(self.def_type1)
        def_type_row.addWidget(QLabel("Type 2:"))
        self.def_type2 = QComboBox()
        self.def_type2.addItems(["None"] + ALL_TYPES)
        self.def_type2.currentIndexChanged.connect(self._update_type_chart)
        def_type_row.addWidget(self.def_type2)
        type_lay.addLayout(def_type_row)

        # Effectiveness display
        self.type_chart_lbl = QLabel("")
        self.type_chart_lbl.setStyleSheet("font-family: monospace; font-size: 11px; color: #c9bfcf;")
        self.type_chart_lbl.setWordWrap(True)
        type_lay.addWidget(self.type_chart_lbl)

        r_lay.addWidget(type_box)

        # Team Builder
        team_box = QGroupBox("👥 Team Builder (6 Pokémon)")
        team_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        team_lay = QVBoxLayout(team_box)

        self.team_slots = []
        team_grid = QGridLayout()
        for i in range(6):
            slot = QComboBox()
            slot.addItem(f"Slot {i+1}: Empty", 0)
            for pid, p in sorted(self._pokemon_data.items(), key=lambda x: x[1]["name"]):
                slot.addItem(f"{p['name']}", pid)
            slot.currentIndexChanged.connect(self._update_team_analysis)
            self.team_slots.append(slot)
            team_grid.addWidget(slot, i // 2, i % 2)
        team_lay.addLayout(team_grid)

        # Team analysis
        self.team_coverage = QLabel("Defensive Coverage: —")
        self.team_coverage.setStyleSheet("color: #6ee7b7; font-weight: 700; font-size: 12px;")
        team_lay.addWidget(self.team_coverage)

        self.team_weaknesses = QLabel("Notable Weaknesses: —")
        self.team_weaknesses.setWordWrap(True)
        self.team_weaknesses.setStyleSheet("color: #f87171; font-size: 11px;")
        team_lay.addWidget(self.team_weaknesses)

        self.team_resistances = QLabel("Key Resistances: —")
        self.team_resistances.setWordWrap(True)
        self.team_resistances.setStyleSheet("color: #6ee7b7; font-size: 11px;")
        team_lay.addWidget(self.team_resistances)

        r_lay.addWidget(team_box)

        # Move Database Search
        move_box = QGroupBox("📖 Move Database")
        move_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        move_lay = QVBoxLayout(move_box)

        move_search = QHBoxLayout()
        self.move_search = QLineEdit()
        self.move_search.setPlaceholderText("Search moves...")
        self.move_search.textChanged.connect(self._filter_moves)
        move_search.addWidget(self.move_search)
        move_lay.addLayout(move_search)

        self.move_list = QListView()
        self.move_list.setStyleSheet("background: #0f131e; border: 1px solid #2d3248; border-radius: 6px;")
        move_lay.addWidget(self.move_list, 1)

        self.move_model = MoveListModel(self)
        self.move_list.setModel(self.move_model)
        self._filter_moves("")

        r_lay.addWidget(move_box, 1)
        r_lay.addStretch()

        r_scroll = QScrollArea()
        r_scroll.setWidgetResizable(True)
        r_scroll.setFrameShape(QFrame.NoFrame)
        r_scroll.setWidget(right)
        splitter.addWidget(r_scroll)
        splitter.setSizes([550, 450])

        # Initialize
        self._update_type_chart()
        self._update_team_analysis()

    def _on_attacker_changed(self) -> None:
        pid = self.atk_species.currentData()
        if pid:
            p = self._pokemon_data.get(pid, {})
            abilities = p.get("abilities", "").split("/")
            hidden = p.get("hidden_ability", "")
            self.atk_ability.clear()
            self.atk_ability.addItem("— Auto —", "")
            for a in abilities:
                if a:
                    self.atk_ability.addItem(a, a)
            if hidden:
                self.atk_ability.addItem(f"{hidden} (Hidden)", hidden)

            # Populate moves
            self.atk_move.clear()
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            cur = conn.cursor()
            for row in cur.execute("""
                SELECT m.id, m.name, m.power, m.type, m.accuracy, m.pp, m.category, l.level
                FROM moves m JOIN learnsets l ON m.id = l.move_id
                WHERE l.pokemon_id = ? ORDER BY l.level DESC, m.name
            """, (pid,)).fetchall():
                cat = row[6] or "Physical"
                self.atk_move.addItem(f"{row[1]} ({cat}) Pow:{row[2] or '—'} {row[3]} Acc:{row[4] or '—'} PP:{row[5]} Lv.{row[7]}", row[0])
            conn.close()

        self._calc_damage()

    def _on_defender_changed(self) -> None:
        pid = self.def_species.currentData()
        if pid:
            p = self._pokemon_data.get(pid, {})
            abilities = p.get("abilities", "").split("/")
            hidden = p.get("hidden_ability", "")
            self.def_ability.clear()
            self.def_ability.addItem("— Auto —", "")
            for a in abilities:
                if a:
                    self.def_ability.addItem(a, a)
            if hidden:
                self.def_ability.addItem(f"{hidden} (Hidden)", hidden)
        self._calc_damage()

    def _calc_damage(self) -> None:
        atk_id = self.atk_species.currentData()
        def_id = self.def_species.currentData()
        move_id = self.atk_move.currentData()

        if not atk_id or not def_id or not move_id:
            self.damage_main.setText("Select Pokémon and Move")
            self.damage_detail.setText("")
            self.damage_breakdown.setText("")
            return

        atk = self._pokemon_data[atk_id]
        dfn = self._pokemon_data[def_id]
        move = self._moves_data[move_id]

        # Calculate stats
        atk_stats = self._calc_stats(atk["base_stats"], self.atk_level.value(),
                                      {k: v.value() for k, v in self.atk_ivs.items()},
                                      {k: v.value() for k, v in self.atk_evs.items()},
                                      self.atk_nature.currentText())
        def_stats = self._calc_stats(dfn["base_stats"], self.def_level.value(),
                                      {k: v.value() for k, v in self.def_ivs.items()},
                                      {k: v.value() for k, v in self.def_evs.items()},
                                      self.def_nature.currentText())

        # Apply stat stages
        atk_stage = self.atk_atk_stage.value()
        spa_stage = self.atk_spa_stage.value()
        def_stage = self.def_def_stage.value()
        spd_stage = self.def_spd_stage.value()

        stage_mult = { -6: 2/8, -5: 2/7, -4: 2/6, -3: 2/5, -2: 2/4, -1: 2/3,
                       0: 1, 1: 1.5, 2: 2, 3: 2.5, 4: 3, 5: 3.5, 6: 4 }

        move_category = move.get("category", "Physical")
        if move_category == "Physical":
            attack = atk_stats["atk"] * stage_mult.get(atk_stage, 1)
            defense = def_stats["def"] * stage_mult.get(def_stage, 1)
        else:
            attack = atk_stats["spa"] * stage_mult.get(spa_stage, 1)
            defense = def_stats["spd"] * stage_mult.get(spd_stage, 1)

        # Type effectiveness
        move_type = move.get("type", "Normal")
        def_types = (dfn["type1"], dfn["type2"])
        effectiveness = get_effectiveness(move_type, def_types)

        # STAB
        stab = 1.5 if move_type in (atk["type1"], atk["type2"]) else 1.0

        # Power
        power = move.get("power") or 0
        if power == 0:
            self.damage_main.setText("Status Move")
            self.damage_detail.setText("No direct damage")
            return

        # Base damage formula (Gen 5+)
        level = self.atk_level.value()
        base_damage = int(int(int(2 * level / 5 + 2) * power * attack / defense) / 50 + 2)

        # Modifiers
        modifier = effectiveness * stab

        # Weather
        weather = self.field_weather.currentText()
        if weather in ("Sun", "Harsh Sunlight") and move_type == "Fire":
            modifier *= 1.5
        elif weather in ("Sun", "Harsh Sunlight") and move_type == "Water":
            modifier *= 0.5
        elif weather in ("Rain", "Heavy Rain") and move_type == "Water":
            modifier *= 1.5
        elif weather in ("Rain", "Heavy Rain") and move_type == "Fire":
            modifier *= 0.5

        # Terrain
        terrain = self.field_terrain.currentText()
        if terrain == "Electric" and move_type == "Electric":
            modifier *= 1.3
        elif terrain == "Grassy" and move_type == "Grass":
            modifier *= 1.3
        elif terrain == "Psychic" and move_type == "Psychic":
            modifier *= 1.3
        elif terrain == "Misty" and move_type == "Dragon":
            modifier *= 0.5

        # Screens
        if move_category == "Physical" and self.reflect.isChecked():
            modifier *= 0.5
        if move_category == "Special" and self.light_screen.isChecked():
            modifier *= 0.5
        if (move_category == "Physical" or move_category == "Special") and self.aurora_veil.isChecked():
            modifier *= 0.5

        # Burn (if physical and attacker burned - simplified)
        # Items
        atk_item = self.atk_item.currentData()
        if atk_item:
            # Simplified item effects
            pass

        def_item = self.def_item.currentData()
        if def_item:
            pass

        # Critical hit
        crit_stage = self.atk_crit.value()
        crit_mult = 1.5
        is_crit = False
        if crit_stage > 0:
            is_crit = True
            modifier *= crit_mult

        # Random factor (85-100%)
        min_damage = int(base_damage * modifier * 0.85)
        max_damage = int(base_damage * modifier * 1.0)

        hp = def_stats["hp"]
        min_pct = min_damage / hp * 100
        max_pct = max_damage / hp * 100

        # Display
        eff_text = {0: "No Effect", 0.25: "¼×", 0.5: "½×", 1: "1×", 2: "2×", 4: "4×"}.get(effectiveness, f"{effectiveness}×")
        eff_color = {0: "#64748b", 0.25: "#f87171", 0.5: "#f87171", 1: "#c9bfcf", 2: "#6ee7b7", 4: "#6ee7b7"}.get(effectiveness, "#c9bfcf")

        self.damage_main.setText(f"{min_damage} - {max_damage}  ({min_pct:.1f}% - {max_pct:.1f}%)")
        self.damage_detail.setText(f"Type: {eff_text}  •  STAB: {'Yes' if stab > 1 else 'No'}  •  Category: {move_category}")
        if is_crit:
            self.damage_detail.setText(self.damage_detail.text() + "  •  CRITICAL HIT!")

        # Breakdown
        breakdown = f"""Base Power: {power}
Attacker {move_category} Stat: {int(attack)}
Defender {'Def' if move_category == 'Physical' else 'SpD'} Stat: {int(defense)}
Base Damage: {base_damage}
Effectiveness: {effectiveness}x
STAB: {stab}x
Weather/Terrain/Screens: {modifier / (effectiveness * stab):.2f}x
Crit: {crit_mult if is_crit else 1}x
Final Range: {min_damage}-{max_damage}"""
        self.damage_breakdown.setText(breakdown)

    def _calc_stats(self, base: Dict[str, int], level: int, ivs: Dict[str, int], evs: Dict[str, int], nature: str) -> Dict[str, int]:
        """Calculate actual stats at given level."""
        # Nature modifiers
        nature_mods = {
            "Lonely": ("atk", "def"), "Brave": ("atk", "spe"), "Adamant": ("atk", "spa"), "Naughty": ("atk", "spd"),
            "Bold": ("def", "atk"), "Relaxed": ("def", "spe"), "Impish": ("def", "spa"), "Lax": ("def", "spd"),
            "Timid": ("spe", "atk"), "Hasty": ("spe", "def"), "Jolly": ("spe", "spa"), "Naive": ("spe", "spd"),
            "Modest": ("spa", "atk"), "Mild": ("spa", "def"), "Quiet": ("spa", "spe"), "Rash": ("spa", "spd"),
            "Calm": ("spd", "atk"), "Gentle": ("spd", "def"), "Sassy": ("spd", "spe"), "Careful": ("spd", "spa"),
        }
        inc, dec = nature_mods.get(nature, (None, None))

        stats = {}
        # HP formula
        stats["hp"] = int((2 * base["hp"] + ivs["HP"] + evs["HP"] // 4) * level / 100) + level + 10

        for stat in ["atk", "def", "spa", "spd", "spe"]:
            base_val = base[stat]
            iv = ivs[stat.capitalize()]
            ev = evs[stat.capitalize()]
            val = int((2 * base_val + iv + ev // 4) * level / 100) + 5
            if stat == inc:
                val = int(val * 1.1)
            elif stat == dec:
                val = int(val * 0.9)
            stats[stat] = val

        return stats

    def _update_type_chart(self) -> None:
        atk_type = self.atk_type_combo.currentText()
        def1 = self.def_type1.currentText()
        def2 = self.def_type2.currentText()

        if atk_type == "All":
            # Show full chart for defending types
            lines = [f"Effectiveness against {def1}/{def2 if def2 != 'None' else ''}:"]
            for t in ALL_TYPES:
                eff = get_effectiveness(t, (def1 if def1 != "None" else "", def2 if def2 != "None" else ""))
                if eff != 1.0:
                    color = {0: "#64748b", 0.25: "#f87171", 0.5: "#f87171", 2: "#6ee7b7", 4: "#6ee7b7"}.get(eff, "#c9bfcf")
                    lines.append(f"  {t:12s}: {eff}x")
            self.type_chart_lbl.setText("\n".join(lines))
        else:
            # Show effectiveness of this attacking type against all defending combinations
            lines = [f"{atk_type} effectiveness:"]
            for d1 in ALL_TYPES:
                for d2 in [""] + ALL_TYPES:
                    if d2 and d2 == d1:
                        continue
                    eff = get_effectiveness(atk_type, (d1, d2))
                    if eff != 1.0:
                        def_str = f"{d1}/{d2}" if d2 else d1
                        lines.append(f"  vs {def_str:20s}: {eff}x")
            self.type_chart_lbl.setText("\n".join(lines[:50]))  # Limit lines

    def _update_team_analysis(self) -> None:
        team = []
        for slot in self.team_slots:
            pid = slot.currentData()
            if pid:
                team.append(self._pokemon_data[pid])

        if not team:
            self.team_coverage.setText("Defensive Coverage: —")
            self.team_weaknesses.setText("Notable Weaknesses: —")
            self.team_resistances.setText("Key Resistances: —")
            return

        # Calculate defensive profile
        type_count = {}
        weaknesses = {}
        resistances = {}
        immunities = {}

        for p in team:
            types = [p["type1"]]
            if p["type2"] and p["type2"] != p["type1"]:
                types.append(p["type2"])

            for atk_type in ALL_TYPES:
                eff = get_effectiveness(atk_type, tuple(types))
                if eff == 0:
                    immunities[atk_type] = immunities.get(atk_type, 0) + 1
                elif eff < 1:
                    resistances[atk_type] = resistances.get(atk_type, 0) + 1
                elif eff > 1:
                    weaknesses[atk_type] = weaknesses.get(atk_type, 0) + 1

        # Find shared weaknesses (2+ mons weak)
        shared_weak = {t: c for t, c in weaknesses.items() if c >= 2}
        shared_resist = {t: c for t, c in resistances.items() if c >= 2}

        self.team_coverage.setText(f"Defensive Coverage: {len(immunities)} Immunities · {len([t for t,c in resistances.items() if c>=3])} Triple Resists")

        if shared_weak:
            weak_str = ", ".join([f"{t} ({c}x)" for t, c in sorted(shared_weak.items(), key=lambda x: -x[1])[:5]])
            self.team_weaknesses.setText(f"⚠ Shared Weaknesses: {weak_str}")
        else:
            self.team_weaknesses.setText("✓ No shared weaknesses (2+ Pokémon)")

        if shared_resist:
            resist_str = ", ".join([f"{t} ({c}x)" for t, c in sorted(shared_resist.items(), key=lambda x: -x[1])[:5]])
            self.team_resistances.setText(f"✓ Shared Resistances: {resist_str}")
        else:
            self.team_resistances.setText("—")

    def _filter_moves(self, query: str) -> None:
        query = query.lower()
        moves = []
        for mid, m in self._moves_data.items():
            if not query or query in m["name"].lower() or query in m["type"].lower():
                moves.append(m)
        moves.sort(key=lambda x: x["name"])
        self.move_model.set_moves(moves[:200])

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        self._snapshot = snapshot


class MoveListModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._moves: List[Dict[str, Any]] = []

    def set_moves(self, moves: List[Dict[str, Any]]) -> None:
        self.beginResetModel()
        self._moves = moves
        self.endResetModel()

    def rowCount(self, parent=None) -> int:
        return len(self._moves)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self._moves):
            return None
        m = self._moves[index.row()]
        if role == Qt.DisplayRole:
            cat = m.get("category", "Physical")
            return f"{m['name']}  •  {cat}  •  Pow:{m['power'] or '—'}  •  {m['type']}  •  Acc:{m['accuracy'] or '—'}  •  PP:{m['pp']}"
        if role == Qt.ForegroundRole:
            return QColor(TYPE_COLORS.get(m.get("type", ""), "#c9bfcf"))
        return None


class BattleSimView(QWidget):
    """Main Battle Simulator widget."""

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self._snapshot: Optional[SaveSnapshot] = None

        self._build_ui()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.simulator = BattleSimulatorView(self.db_path, self)
        lay.addWidget(self.simulator, 1)

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        self._snapshot = snapshot
        self.simulator.set_snapshot(snapshot)


# Export
__all__ = ["BattleSimView", "BattleSimulatorView", "MoveListModel"]