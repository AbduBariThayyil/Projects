"""DexNav — Breeding Center: IV/EV Calculator, Egg Move Chains, Shiny Hunting Odds."""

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


# Gen 3/4/5/6/7/8/9 breeding mechanics constants
EGG_GROUPS = {
    1: "Monster", 2: "Water 1", 3: "Bug", 4: "Flying", 5: "Field",
    6: "Fairy", 7: "Grass", 8: "Human-Like", 9: "Water 3",
    10: "Mineral", 11: "Amorphous", 12: "Water 2", 13: "Ditto",
    14: "Dragon", 15: "Undiscovered",
}

# IV inheritance: 3 IVs passed from parents (5 in Gen 6+ with Destiny Knot)
# In Gen 3-5: 3 random IVs from either parent
# In Gen 6+: 5 IVs with Destiny Knot, 3 without
# Everstone passes nature (Gen 5+)

# Shiny odds
BASE_SHINY_ODDS = 1 / 4096  # Gen 6+
MASUDA_METHOD_MULTIPLIER = 6  # Gen 6+
SHINY_CHARM_MULTIPLIER = 3  # Gen 6+
# Quetzal may have custom rates


class BreedingCalculatorView(QWidget):
    """IV/EV Calculator, Egg Move Chains, Shiny Hunting Odds."""

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self._snapshot: Optional[SaveSnapshot] = None
        self._pokemon_data: Dict[int, Dict[str, Any]] = {}
        self._learnsets: Dict[int, List[Dict[str, Any]]] = {}
        self._egg_groups: Dict[int, List[int]] = {}
        self._egg_moves: Dict[int, List[int]] = {}

        self._load_data()
        self._build_ui()

    def _load_data(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        cur = conn.cursor()

        # Load pokemon base stats, types, egg groups
        for row in cur.execute("""
            SELECT id, name, hp, atk, def, spa, spd, spe, bst, type1, type2,
                   national_dex_num, abilities, hidden_ability, egg_group1, egg_group2
            FROM pokemon ORDER BY id
        """).fetchall():
            self._pokemon_data[row[0]] = {
                "id": row[0], "name": row[1], "base_stats": row[2:8],
                "bst": row[8], "type1": row[9] or "", "type2": row[10] or "",
                "nat_dex": row[11] if row[11] else row[0],
                "abilities": row[12] or "", "hidden_ability": row[13] or "",
                "egg_group1": row[14] if row[14] else 15,
                "egg_group2": row[15] if row[15] else 15,
            }
            eg1, eg2 = row[14] or 15, row[15] or 15
            self._egg_groups[row[0]] = [eg1] + ([eg2] if eg2 != eg1 else [])

        # Load learnsets (level-up, TM, egg moves)
        for row in cur.execute("SELECT pokemon_id, level, move_id, move_name FROM learnsets ORDER BY pokemon_id, level").fetchall():
            pid = row[0]
            if pid not in self._learnsets:
                self._learnsets[pid] = []
            self._learnsets[pid].append({"level": row[1], "move_id": row[2], "move_name": row[3]})

        # Load egg moves (moves learned only via breeding)
        # For now, identify egg moves as those with level=0 or specific flag
        # In a real implementation, there'd be an egg_moves table
        for pid, moves in self._learnsets.items():
            egg_moves = [m for m in moves if m["level"] == 0]
            if egg_moves:
                self._egg_moves[pid] = [m["move_id"] for m in egg_moves]

        conn.close()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        # Title
        title = QLabel("🐣 Breeding Center")
        title.setStyleSheet("font-size: 20px; font-weight: 800; color: #f8fafc;")
        root.addWidget(title)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter, 1)

        # ========== LEFT: IV/EV CALCULATOR ==========
        left = QFrame()
        left.setObjectName("PanelCard")
        left.setMinimumWidth(400)
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(10)

        # Parent Selection
        parents_box = QGroupBox("👨‍👩‍👧 Parent Selection")
        parents_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        p_lay = QGridLayout(parents_box)
        p_lay.setSpacing(8)

        # Father
        p_lay.addWidget(QLabel("Father:"), 0, 0)
        self.father_combo = QComboBox()
        self.father_combo.addItem("— Select Father —", 0)
        for pid, p in sorted(self._pokemon_data.items(), key=lambda x: x[1]["name"]):
            self.father_combo.addItem(f"{p['name']} (#{pid})", pid)
        self.father_combo.currentIndexChanged.connect(self._update_calculations)
        p_lay.addWidget(self.father_combo, 0, 1, 1, 3)

        # Mother
        p_lay.addWidget(QLabel("Mother:"), 1, 0)
        self.mother_combo = QComboBox()
        self.mother_combo.addItem("— Select Mother —", 0)
        for pid, p in sorted(self._pokemon_data.items(), key=lambda x: x[1]["name"]):
            self.mother_combo.addItem(f"{p['name']} (#{pid})", pid)
        self.mother_combo.currentIndexChanged.connect(self._update_calculations)
        p_lay.addWidget(self.mother_combo, 1, 1, 1, 3)

        # Ditto checkbox
        self.ditto_check = QCheckBox("Using Ditto (genderless breeding)")
        self.ditto_check.toggled.connect(self._update_calculations)
        p_lay.addWidget(self.ditto_check, 2, 0, 1, 4)

        # Held items
        p_lay.addWidget(QLabel("Father Item:"), 3, 0)
        self.father_item = QComboBox()
        self.father_item.addItems(["None", "Destiny Knot", "Everstone", "Power Weight", "Power Bracer", "Power Belt", "Power Lens", "Power Band", "Power Anklet"])
        self.father_item.currentIndexChanged.connect(self._update_calculations)
        p_lay.addWidget(self.father_item, 3, 1, 1, 3)

        p_lay.addWidget(QLabel("Mother Item:"), 4, 0)
        self.mother_item = QComboBox()
        self.mother_item.addItems(["None", "Destiny Knot", "Everstone", "Power Weight", "Power Bracer", "Power Belt", "Power Lens", "Power Band", "Power Anklet"])
        self.mother_item.currentIndexChanged.connect(self._update_calculations)
        p_lay.addWidget(self.mother_item, 4, 1, 1, 3)

        l_lay.addWidget(parents_box)

        # IV Inputs
        iv_box = QGroupBox("🧬 IV Inputs (0-31)")
        iv_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        iv_lay = QGridLayout(iv_box)
        iv_lay.setSpacing(6)

        stat_names = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"]
        self.father_ivs = []
        self.mother_ivs = []

        for i, stat in enumerate(stat_names):
            iv_lay.addWidget(QLabel(stat), i, 0)
            f_spin = QSpinBox()
            f_spin.setRange(0, 31)
            f_spin.setValue(31)
            f_spin.valueChanged.connect(self._update_calculations)
            self.father_ivs.append(f_spin)
            iv_lay.addWidget(f_spin, i, 1)

            m_spin = QSpinBox()
            m_spin.setRange(0, 31)
            m_spin.setValue(31)
            m_spin.valueChanged.connect(self._update_calculations)
            self.mother_ivs.append(m_spin)
            iv_lay.addWidget(m_spin, i, 2)

            # Result display
            res_lbl = QLabel("—")
            res_lbl.setStyleSheet("font-weight: 700; color: #6ee7b7; min-width: 50px;")
            iv_lay.addWidget(res_lbl, i, 3)
            if not hasattr(self, "iv_result_labels"):
                self.iv_result_labels = []
            self.iv_result_labels.append(res_lbl)

        # Quick set buttons
        btn_row = QHBoxLayout()
        self.btn_max_ivs = QPushButton("Max All (31)")
        self.btn_max_ivs.clicked.connect(lambda: self._set_all_ivs(31))
        self.btn_min_ivs = QPushButton("Min All (0)")
        self.btn_min_ivs.clicked.connect(lambda: self._set_all_ivs(0))
        self.btn_random_ivs = QPushButton("Randomize")
        self.btn_random_ivs.clicked.connect(self._randomize_ivs)
        btn_row.addWidget(self.btn_max_ivs)
        btn_row.addWidget(self.btn_min_ivs)
        btn_row.addWidget(self.btn_random_ivs)
        iv_lay.addLayout(btn_row, 6, 0, 1, 4)

        l_lay.addWidget(iv_box)

        # EV Calculator
        ev_box = QGroupBox("⚡ EV Calculator (Gen 3-5: 510 total, 252 max per stat)")
        ev_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        ev_lay = QGridLayout(ev_box)
        ev_lay.setSpacing(6)

        self.target_evs = []
        self.vitamin_counts = []
        for i, stat in enumerate(stat_names):
            ev_lay.addWidget(QLabel(stat), i, 0)
            spin = QSpinBox()
            spin.setRange(0, 252)
            spin.setValue(0)
            spin.valueChanged.connect(self._update_ev_totals)
            self.target_evs.append(spin)
            ev_lay.addWidget(spin, i, 1)

            vit = QSpinBox()
            vit.setRange(0, 51)  # 10 EVs each, max 252
            vit.setValue(0)
            vit.valueChanged.connect(self._update_ev_totals)
            self.vitamin_counts.append(vit)
            ev_lay.addWidget(QLabel("Vitamins (10 EVs):"), i, 2)
            ev_lay.addWidget(vit, i, 3)

        self.ev_total_lbl = QLabel("Total: 0 / 510")
        self.ev_total_lbl.setStyleSheet("font-weight: 700; color: #f7b277;")
        ev_lay.addWidget(self.ev_total_lbl, 6, 0, 1, 4)

        # EV training spots
        ev_spots = QLabel("💡 Quetzal EV Spots: HP: Whismur (Rusturf) · Atk: Shroomish (Petalburg) · Def: Geodude (Granite) · SpA: Spinda (Rt113) · SpD: Tentacool (Surf) · Spe: Zigzagoon (Rt101)")
        ev_spots.setWordWrap(True)
        ev_spots.setStyleSheet("color: #8dd39e; font-size: 11px;")
        ev_lay.addWidget(ev_spots, 7, 0, 1, 4)

        l_lay.addWidget(ev_box)

        # Offspring prediction
        pred_box = QGroupBox("🔮 Offspring Prediction")
        pred_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        pred_lay = QVBoxLayout(pred_box)

        self.offspring_species_lbl = QLabel("Species: —")
        self.offspring_species_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #f8fafc;")
        pred_lay.addWidget(self.offspring_species_lbl)

        self.inheritance_lbl = QLabel("IV Inheritance: 3 random IVs from parents (5 with Destiny Knot)")
        self.inheritance_lbl.setStyleSheet("color: #a69eb8; font-size: 11px;")
        pred_lay.addWidget(self.inheritance_lbl)

        self.ability_lbl = QLabel("Ability: —")
        self.ability_lbl.setStyleSheet("color: #c9bfcf; font-size: 11px;")
        pred_lay.addWidget(self.ability_lbl)

        self.nature_lbl = QLabel("Nature: — (Everstone on mother passes nature)")
        self.nature_lbl.setStyleSheet("color: #c9bfcf; font-size: 11px;")
        pred_lay.addWidget(self.nature_lbl)

        l_lay.addWidget(pred_box)
        l_lay.addStretch()

        l_scroll = QScrollArea()
        l_scroll.setWidgetResizable(True)
        l_scroll.setFrameShape(QFrame.NoFrame)
        l_scroll.setWidget(left)
        splitter.addWidget(l_scroll)

        # ========== RIGHT: EGG MOVES & SHINY HUNTING ==========
        right = QFrame()
        right.setObjectName("PanelCard")
        right.setMinimumWidth(400)
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(12, 12, 12, 12)
        r_lay.setSpacing(10)

        # Egg Move Chains
        egg_box = QGroupBox("🥚 Egg Move Chains")
        egg_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        egg_lay = QVBoxLayout(egg_box)

        egg_top = QHBoxLayout()
        egg_top.addWidget(QLabel("Target Species:"))
        self.egg_target_combo = QComboBox()
        self.egg_target_combo.addItem("— Select —", 0)
        for pid, p in sorted(self._pokemon_data.items(), key=lambda x: x[1]["name"]):
            self.egg_target_combo.addItem(f"{p['name']} (#{pid})", pid)
        self.egg_target_combo.currentIndexChanged.connect(self._show_egg_moves)
        egg_top.addWidget(self.egg_target_combo, 1)
        egg_lay.addLayout(egg_top)

        self.egg_moves_list = QListView()
        self.egg_moves_list.setStyleSheet("background: #0f131e; border: 1px solid #2d3248; border-radius: 6px;")
        egg_lay.addWidget(self.egg_moves_list, 1)

        self.egg_moves_model = EggMovesModel(self)
        self.egg_moves_list.setModel(self.egg_moves_model)

        r_lay.addWidget(egg_box, 1)

        # Shiny Hunting
        shiny_box = QGroupBox("✨ Shiny Hunting Calculator")
        shiny_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        shiny_lay = QVBoxLayout(shiny_box)

        # Method selection
        method_grid = QGridLayout()
        method_grid.setSpacing(8)

        self.shiny_charm = QCheckBox("Shiny Charm")
        self.shiny_charm.toggled.connect(self._update_shiny_odds)
        method_grid.addWidget(self.shiny_charm, 0, 0)

        self.masuda_method = QCheckBox("Masuda Method (Foreign Parent)")
        self.masuda_method.toggled.connect(self._update_shiny_odds)
        method_grid.addWidget(self.masuda_method, 0, 1)

        self.dexnav_chaining = QCheckBox("DexNav Chaining (ORAS/Quetzal)")
        self.dexnav_chaining.toggled.connect(self._update_shiny_odds)
        method_grid.addWidget(self.dexnav_chaining, 1, 0)

        self.chain_length = QSpinBox()
        self.chain_length.setRange(0, 999)
        self.chain_length.setValue(0)
        self.chain_length.valueChanged.connect(self._update_shiny_odds)
        method_grid.addWidget(QLabel("Chain Length:"), 1, 1)
        method_grid.addWidget(self.chain_length, 1, 2)

        shiny_lay.addLayout(method_grid)

        # Odds display
        self.shiny_odds_lbl = QLabel("Base Odds: 1/4096 (0.0244%)")
        self.shiny_odds_lbl.setStyleSheet("font-size: 16px; font-weight: 800; color: #fde047;")
        shiny_lay.addWidget(self.shiny_odds_lbl)

        self.shiny_odds_detail = QLabel("")
        self.shiny_odds_detail.setWordWrap(True)
        self.shiny_odds_detail.setStyleSheet("color: #a69eb8; font-size: 11px;")
        shiny_lay.addWidget(self.shiny_odds_detail)

        # Eggs needed for probability
        prob_grid = QGridLayout()
        prob_grid.setSpacing(6)
        prob_grid.addWidget(QLabel("Eggs for 50% chance:"), 0, 0)
        self.eggs_50 = QLabel("—")
        self.eggs_50.setStyleSheet("font-weight: 700; color: #6ee7b7;")
        prob_grid.addWidget(self.eggs_50, 0, 1)

        prob_grid.addWidget(QLabel("Eggs for 90% chance:"), 1, 0)
        self.eggs_90 = QLabel("—")
        self.eggs_90.setStyleSheet("font-weight: 700; color: #6ee7b7;")
        prob_grid.addWidget(self.eggs_90, 1, 1)

        prob_grid.addWidget(QLabel("Eggs for 99% chance:"), 2, 0)
        self.eggs_99 = QLabel("—")
        self.eggs_99.setStyleSheet("font-weight: 700; color: #6ee7b7;")
        prob_grid.addWidget(self.eggs_99, 2, 1)

        shiny_lay.addLayout(prob_grid)

        # Hatching speed
        hatch_box = QGroupBox("🚀 Hatching Speed")
        hatch_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        hatch_lay = QVBoxLayout(hatch_box)

        self.flame_body = QCheckBox("Flame Body / Magma Armor / Steam Engine in party (2x speed)")
        self.flame_body.setChecked(True)
        self.flame_body.toggled.connect(self._update_hatch_info)
        hatch_lay.addWidget(self.flame_body)

        self.hatch_power = QComboBox()
        self.hatch_power.addItems(["None", "Hatching Power Lv.1 (1.25x)", "Hatching Power Lv.2 (1.5x)", "Hatching Power Lv.3 (2x)"])
        self.hatch_power.currentIndexChanged.connect(self._update_hatch_info)
        hatch_lay.addWidget(QLabel("Hatching Power:"))
        hatch_lay.addWidget(self.hatch_power)

        self.hatch_info = QLabel("")
        self.hatch_info.setStyleSheet("color: #c9bfcf; font-size: 11px;")
        hatch_lay.addWidget(self.hatch_info)

        shiny_lay.addWidget(hatch_box)
        r_lay.addWidget(shiny_box)

        # Egg cycles reference
        ref_box = QGroupBox("📚 Egg Cycle Reference (Fastest Hatchers)")
        ref_box.setStyleSheet("QGroupBox { font-weight: 700; color: #f7b277; }")
        ref_lay = QVBoxLayout(ref_box)

        fastest = [
            ("Magikarp", 1, "5 cycles (1,280 steps)"),
            ("Pichu/Cleffa/Igglybuff", 1, "10 cycles (2,560 steps)"),
            ("Togepi", 1, "10 cycles (2,560 steps)"),
            ("Azurill", 1, "10 cycles (2,560 steps)"),
            ("Wynaut", 1, "10 cycles (2,560 steps)"),
            ("Budew/Chingling/Bonsly/Mime Jr./Happiny/Munchlax/Riolu/Mantyke", 1, "10 cycles"),
        ]
        for name, eg, cycles in fastest:
            lbl = QLabel(f"  {name} (Egg Group: {EGG_GROUPS.get(eg, '?')}) — {cycles}")
            lbl.setStyleSheet("color: #c9bfcf; font-size: 11px;")
            ref_lay.addWidget(lbl)

        r_lay.addWidget(ref_box)
        r_lay.addStretch()

        r_scroll = QScrollArea()
        r_scroll.setWidgetResizable(True)
        r_scroll.setFrameShape(QFrame.NoFrame)
        r_scroll.setWidget(right)
        splitter.addWidget(r_scroll)
        splitter.setSizes([480, 480])

        # Initialize calculations
        self._update_calculations()
        self._update_shiny_odds()
        self._update_hatch_info()

    def _set_all_ivs(self, val: int) -> None:
        for s in self.father_ivs + self.mother_ivs:
            s.setValue(val)

    def _randomize_ivs(self) -> None:
        import random
        for s in self.father_ivs + self.mother_ivs:
            s.setValue(random.randint(0, 31))

    def _update_calculations(self) -> None:
        father_id = self.father_combo.currentData()
        mother_id = self.mother_combo.currentData()
        using_ditto = self.ditto_check.isChecked()

        # Offspring species
        if using_ditto and father_id and mother_id:
            # With Ditto, offspring is the non-Ditto parent's species (or its pre-evolution)
            non_ditto = mother_id if father_id == 132 else father_id  # Ditto is #132
            self.offspring_species_lbl.setText(f"Species: {self._pokemon_data.get(non_ditto, {}).get('name', '?')} (breeding with Ditto)")
        elif father_id and mother_id:
            # Normal breeding: offspring is mother's species (or pre-evo)
            mother_data = self._pokemon_data.get(mother_id, {})
            self.offspring_species_lbl.setText(f"Species: {mother_data.get('name', '?')} (follows mother)")
        else:
            self.offspring_species_lbl.setText("Species: —")

        # IV Inheritance
        father_item = self.father_item.currentText()
        mother_item = self.mother_item.currentText()
        has_destiny_knot = "Destiny Knot" in (father_item, mother_item)

        if has_destiny_knot:
            self.inheritance_lbl.setText("IV Inheritance: 5 IVs from parents (Destiny Knot) + 1 random")
        else:
            self.inheritance_lbl.setText("IV Inheritance: 3 random IVs from either parent")

        # Calculate expected IV ranges
        for i in range(6):
            f_iv = self.father_ivs[i].value()
            m_iv = self.mother_ivs[i].value()
            min_iv = min(f_iv, m_iv)
            max_iv = max(f_iv, m_iv)
            # With Destiny Knot, 5 stats inherit; without, 3 stats inherit
            if has_destiny_knot:
                self.iv_result_labels[i].setText(f"Range: {min_iv}-{max_iv} (likely inherited)")
            else:
                self.iv_result_labels[i].setText(f"Range: {min_iv}-{max_iv} (33% inherit chance)")

        # Ability
        if mother_id:
            m_data = self._pokemon_data.get(mother_id, {})
            abilities = m_data.get("abilities", "").split("/")
            hidden = m_data.get("hidden_ability", "")
            if using_ditto:
                self.ability_lbl.setText(f"Ability: 60% {abilities[0] if abilities else '?'} / 20% {abilities[1] if len(abilities)>1 else '?'} / 20% {hidden or 'Hidden'} (Ditto breeding)")
            else:
                self.ability_lbl.setText(f"Ability: 80% {abilities[0] if abilities else '?'} / 20% {hidden or 'Hidden'} (follows mother)")

        # Nature
        if mother_item == "Everstone" or father_item == "Everstone":
            self.nature_lbl.setText("Nature: Guaranteed from Everstone holder")
        else:
            self.nature_lbl.setText("Nature: Random (25 natures, Everstone on parent passes nature)")

        self._update_ev_totals()

    def _update_ev_totals(self) -> None:
        total = sum(s.value() for s in self.target_evs)
        vitamin_total = sum(v.value() * 10 for v in self.vitamin_counts)
        self.ev_total_lbl.setText(f"Total EVs: {total} / 510  •  From Vitamins: {vitamin_total}")
        if total > 510:
            self.ev_total_lbl.setStyleSheet("font-weight: 700; color: #ef4444;")
        elif total == 510:
            self.ev_total_lbl.setStyleSheet("font-weight: 700; color: #6ee7b7;")
        else:
            self.ev_total_lbl.setStyleSheet("font-weight: 700; color: #f7b277;")

    def _show_egg_moves(self) -> None:
        target_id = self.egg_target_combo.currentData()
        if not target_id:
            self.egg_moves_model.set_moves([])
            return

        # Get egg moves for target
        egg_move_ids = self._egg_moves.get(target_id, [])
        moves_data = []
        for mid in egg_move_ids:
            # Find move details
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            cur = conn.cursor()
            row = cur.execute("SELECT name, power, type, accuracy, pp FROM moves WHERE id = ?", (mid,)).fetchone()
            conn.close()
            if row:
                moves_data.append({
                    "name": row[0], "power": row[1], "type": row[2],
                    "acc": row[3], "pp": row[4],
                })

        # Also find chain breeding parents
        chain_parents = self._find_chain_parents(target_id, egg_move_ids)
        if chain_parents:
            moves_data.insert(0, {"name": "— CHAIN BREEDING PATHS —", "power": None, "type": "", "acc": None, "pp": None})
            for cp in chain_parents:
                moves_data.append({
                    "name": f"  ← {cp['species']} learns {cp['move']} at Lv.{cp['level']}",
                    "power": None, "type": "", "acc": None, "pp": None,
                })

        self.egg_moves_model.set_moves(moves_data)

    def _find_chain_parents(self, target_id: int, move_ids: List[int]) -> List[Dict[str, Any]]:
        """Find species that can learn these moves and are in compatible egg groups."""
        results = []
        target_groups = self._egg_groups.get(target_id, [15])

        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()
        for mid in move_ids:
            move_name = cur.execute("SELECT name FROM moves WHERE id = ?", (mid,)).fetchone()
            if not move_name:
                continue
            move_name = move_name[0]

            # Find species that learn this move by level-up and share egg group
            for row in cur.execute("""
                SELECT l.pokemon_id, l.level, p.name, p.egg_group1, p.egg_group2
                FROM learnsets l JOIN pokemon p ON l.pokemon_id = p.id
                WHERE l.move_id = ? AND l.level > 0
                ORDER BY l.level ASC LIMIT 5
            """, (mid,)).fetchall():
                pid, level, name, eg1, eg2 = row
                if pid == target_id:
                    continue
                if eg1 in target_groups or (eg2 and eg2 in target_groups):
                    results.append({"species": f"{name} (#{pid})", "move": move_name, "level": level})
        conn.close()
        return results[:10]

    def _update_shiny_odds(self) -> None:
        base = BASE_SHINY_ODDS
        multiplier = 1.0

        if self.shiny_charm.isChecked():
            multiplier *= SHINY_CHARM_MULTIPLIER
        if self.masuda_method.isChecked():
            multiplier *= MASUDA_METHOD_MULTIPLIER
        if self.dexnav_chaining.isChecked():
            chain = self.chain_length.value()
            if chain >= 200:
                multiplier *= 7  # DexNav max chain bonus
            elif chain >= 100:
                multiplier *= 5
            elif chain >= 50:
                multiplier *= 3
            elif chain >= 20:
                multiplier *= 2

        final_odds = base * multiplier
        odds_denom = int(1 / final_odds) if final_odds > 0 else 999999
        pct = final_odds * 100

        self.shiny_odds_lbl.setText(f"Final Odds: 1/{odds_denom:,} ({pct:.4f}%)")

        detail = []
        if self.shiny_charm.isChecked():
            detail.append(f"Shiny Charm ({SHINY_CHARM_MULTIPLIER}x)")
        if self.masuda_method.isChecked():
            detail.append(f"Masuda Method ({MASUDA_METHOD_MULTIPLIER}x)")
        if self.dexnav_chaining.isChecked():
            chain = self.chain_length.value()
            if chain >= 200:
                detail.append(f"DexNav Chain {chain} (7x)")
            elif chain >= 100:
                detail.append(f"DexNav Chain {chain} (5x)")
            elif chain >= 50:
                detail.append(f"DexNav Chain {chain} (3x)")
            elif chain >= 20:
                detail.append(f"DexNav Chain {chain} (2x)")
        self.shiny_odds_detail.setText("Active: " + " + ".join(detail) if detail else "No bonuses active")

        # Eggs for probability
        import math
        if final_odds > 0:
            eggs_50 = math.log(0.5) / math.log(1 - final_odds)
            eggs_90 = math.log(0.1) / math.log(1 - final_odds)
            eggs_99 = math.log(0.01) / math.log(1 - final_odds)
            self.eggs_50.setText(f"{int(eggs_50):,} eggs")
            self.eggs_90.setText(f"{int(eggs_90):,} eggs")
            self.eggs_99.setText(f"{int(eggs_99):,} eggs")
        else:
            self.eggs_50.setText("∞")
            self.eggs_90.setText("∞")
            self.eggs_99.setText("∞")

    def _update_hatch_info(self) -> None:
        multiplier = 1.0
        if self.flame_body.isChecked():
            multiplier *= 2
        hp_idx = self.hatch_power.currentIndex()
        if hp_idx == 1:
            multiplier *= 1.25
        elif hp_idx == 2:
            multiplier *= 1.5
        elif hp_idx == 3:
            multiplier *= 2

        base_cycles = 25  # Average
        effective_cycles = base_cycles / multiplier
        steps_per_cycle = 256
        total_steps = effective_cycles * steps_per_cycle

        self.hatch_info.setText(
            f"Effective multiplier: {multiplier:.2f}x  •  "
            f"Avg cycles: {effective_cycles:.1f}  •  "
            f"~{int(total_steps):,} steps per egg  •  "
            f"~{int(total_steps/1000):.1f}km at running speed"
        )


class EggMovesModel(QAbstractListModel):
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
            if m.get("power") is None:
                return m["name"]
            return f"{m['name']}  •  Pow: {m['power'] or '—'}  •  {m['type']}  •  Acc: {m['acc'] or '—'}  •  PP: {m['pp']}"
        if role == Qt.ForegroundRole:
            if m.get("power") is None:
                return QColor("#f7b277")
            return QColor("#c9bfcf")
        return None


class BreedingCenterView(QWidget):
    """Main Breeding Center widget integrating calculator and reference."""

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self._snapshot: Optional[SaveSnapshot] = None

        self._build_ui()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.calculator = BreedingCalculatorView(self.db_path, self)
        lay.addWidget(self.calculator, 1)

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        self._snapshot = snapshot
        # Could update with party Pokemon for quick parent selection


# Export
__all__ = ["BreedingCenterView", "BreedingCalculatorView", "EggMovesModel"]