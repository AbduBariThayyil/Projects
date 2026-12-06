"""DexNav — Legendaries, Mythicals, Ultra Beasts, and Paradox completion tracker."""

import re
import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListView, QProgressBar, QPushButton, QScrollArea,
    QSplitter, QVBoxLayout, QWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QSpinBox, QCheckBox
)

from ..dexnav_save_reader import SaveSnapshot
from ..dexnav_delegates import LegendaryEntryDelegate
from ..dexnav_theme import DB_PATH, TYPE_COLORS, get_sprite_pixmap, style_type_pill

GEN_ORDER = [
    "All Generations",
    "Gen 1 · Kanto",
    "Gen 2 · Johto",
    "Gen 3 · Hoenn",
    "Gen 4 · Sinnoh",
    "Gen 5 · Unova",
    "Gen 6 · Kalos",
    "Gen 7 · Alola & UBs",
    "Gen 8 · Galar & Hisui",
    "Gen 9 · Paldea & Paradox",
]

NAT_GEN_RANGES: Dict[str, Tuple[int, int]] = {
    "Gen 4": (387, 493),
    "Gen 5": (494, 649),
    "Gen 6": (650, 721),
    "Gen 7": (722, 809),
    "Gen 8": (810, 905),
    "Paldea": (906, 1025),
}

ULTRA_BEAST_NATS = set(range(793, 800)) | {803, 804, 805, 806}

KEY_REQUIRED_SPECIES = [
    "Articuno", "Zapdos", "Moltres", "Mew", "Raikou", "Entei", "Suicune", "Celebi",
    "Wailord", "Relicanth", "Regirock", "Regice", "Registeel", "Regieleki", "Regidrago",
    "Dialga", "Palkia", "Giratina", "Manaphy", "Ditto", "Bidoof",
    "Cobalion", "Terrakion", "Virizion", "Tornadus", "Thundurus", "Landorus",
    "Reshiram", "Zekrom", "Carbink", "Cosmog", "Cosmoem", "Klink",
    "Decidueye", "Incineroar", "Primarina", "Poipole",
    "Glastrier", "Spectrier", "Okidogi", "Munkidori", "Fezandipiti",
    "Cyclizar", "Great Tusk", "Scream Tail", "Flutter Mane", "Brute Bonnet",
    "Iron Treads", "Iron Bundle", "Iron Hands", "Iron Jugulis",
]

AVATAR_NAMES = [
    "Gold", "Lucas", "Dawn", "Cynthia", "Rei", "Akari", "N",
    "Calem", "Serena", "Elio", "Selene", "Victor", "Gloria", "Florian", "Juliana", "Bidoof", "Aerodactyl",
]

TYPE_NAMES_SET = {t for t in TYPE_COLORS if t != "Stellar"}


class LegendaryListModel(QAbstractListModel):
    """Lightweight list model for the 114-entry Legendaries checklist."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._entries: List[Dict[str, Any]] = []
        self._caught_nat: Set[int] = set()
        self._radiant_nat: Set[int] = set()
        self._held_locs: Dict[int, List[str]] = {}

    def set_data(
        self,
        entries: List[Dict[str, Any]],
        caught_nat: Set[int],
        radiant_nat: Set[int],
        held_locs: Dict[int, List[str]],
    ) -> None:
        self.beginResetModel()
        self._entries = entries
        self._caught_nat = caught_nat
        self._radiant_nat = radiant_nat
        self._held_locs = held_locs
        self.endResetModel()

    def entry_at(self, row: int) -> Optional[Dict[str, Any]]:
        if 0 <= row < len(self._entries):
            return self._entries[row]
        return None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._entries)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        d = self._entries[index.row()]
        if role == Qt.UserRole:
            return d
        return None


class LegendariesTrackerView(QWidget):
    """Two-pane Legendaries completion view with PC Box eligibility matching."""

    open_in_pokedex = Signal(int)
    open_on_map = Signal(str)
    manual_catch_changed = Signal(int, bool)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self.snapshot = SaveSnapshot()

        self.all_legendaries: List[Dict[str, Any]] = []
        self.filtered_legendaries: List[Dict[str, Any]] = []
        self.pokemon_lookup: Dict[int, Dict[str, Any]] = {}
        self.name_to_ids: Dict[str, List[int]] = {}
        self.filter_mode = "missing"
        self.current_name: str = ""
        self.current_entry: Optional[Dict[str, Any]] = None

        self._load_data()
        self._build_ui()
        self.apply_filters()

    def _load_data(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()

        for pid, name, nat, t1, t2 in cur.execute(
            "SELECT id, name, national_dex_num, type1, type2 FROM pokemon"
        ).fetchall():
            info = {
                "id": pid,
                "name": name,
                "nat": nat or pid,
                "type1": t1 or "Normal",
                "type2": t2 or t1 or "Normal",
            }
            self.pokemon_lookup[pid] = info
            self.name_to_ids.setdefault(name.lower(), []).append(pid)

        rows = cur.execute(
            """
            SELECT l.name, l.generation, l.level, l.location, l.requirements, l.synergy, l.notes,
                   COALESCE(l.species_id, p.id) AS sp_id,
                   p.type1, p.type2, p.hp, p.atk, p.def, p.spa, p.spd, p.spe, p.bst, p.catch_rate,
                   p.abilities, p.hidden_ability, p.national_dex_num
            FROM legendaries l
            LEFT JOIN pokemon p ON p.id = l.species_id
            ORDER BY l.generation ASC, p.national_dex_num ASC, l.name ASC
            """
        ).fetchall()
        conn.close()

        self.all_legendaries.clear()
        for r in rows:
            sp_id = r[7] or 0
            nat = r[20] if r[20] is not None else self.pokemon_lookup.get(sp_id, {}).get("nat", sp_id)
            self.all_legendaries.append({
                "name": r[0],
                "generation": r[1] or "Other",
                "level": r[2] or "—",
                "location": r[3] or "—",
                "requirements": r[4] or "—",
                "synergy": r[5] or "",
                "notes": r[6] or "",
                "species_id": sp_id,
                "national_dex_num": nat,
                "type1": r[8] or "Normal",
                "type2": r[9] or r[8] or "Normal",
                "hp": r[10] or 0,
                "atk": r[11] or 0,
                "def": r[12] or 0,
                "spa": r[13] or 0,
                "spd": r[14] or 0,
                "spe": r[15] or 0,
                "bst": r[16] or 0,
                "catch_rate": r[17] or 3,
                "abilities": r[18] or "None",
                "hidden_ability": r[19] or "None",
            })

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter)

        # ---- Left pane ----
        left_panel = QFrame()
        left_panel.setObjectName("PanelCard")
        left_panel.setMinimumWidth(360)
        left_panel.setMaximumWidth(460)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search Legendary, Location, Move, Avatar...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.apply_filters)
        left_layout.addWidget(self.search_input)

        self.gen_combo = QComboBox()
        for g in GEN_ORDER:
            self.gen_combo.addItem(g, g)
        self.gen_combo.currentIndexChanged.connect(self.apply_filters)
        left_layout.addWidget(self.gen_combo)

        btn_grid = QGridLayout()
        btn_grid.setSpacing(6)
        self.mode_buttons: Dict[str, QPushButton] = {}
        for idx, (key, label) in enumerate([
            ("missing", "Missing"),
            ("ready", "Ready Now"),
            ("caught", "Caught"),
            ("radiant", "Radiant"),
            ("evo", "Evo / Undoc."),
            ("all", "All"),
        ]):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(key == self.filter_mode)
            btn.clicked.connect(lambda _c, k=key: self.set_filter_mode(k))
            self.mode_buttons[key] = btn
            btn_grid.addWidget(btn, idx // 3 if idx < 3 else 1, idx % 3 if idx < 3 else idx - 2)
        left_layout.addLayout(btn_grid)

        self.list_summary_lbl = QLabel("0 entries shown")
        self.list_summary_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        left_layout.addWidget(self.list_summary_lbl)

        self.list_model = LegendaryListModel(self)
        self.list_view = QListView()
        self.list_view.setModel(self.list_model)
        self.list_view.setItemDelegate(LegendaryEntryDelegate(self.list_view))
        self.list_view.setUniformItemSizes(True)
        self.list_view.setSpacing(2)
        self.list_view.selectionModel().currentChanged.connect(self._on_row_selected)
        left_layout.addWidget(self.list_view, 1)

        splitter.addWidget(left_panel)

        # ---- Right pane ----
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(0, 0, 4, 0)
        right_layout.setSpacing(12)

        # Identity Header Card
        hdr_card = QFrame()
        hdr_card.setObjectName("PanelCard")
        hdr_v = QVBoxLayout(hdr_card)
        hdr_v.setContentsMargins(16, 14, 16, 14)
        hdr_v.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(16)

        self.sprite_lbl = QLabel()
        self.sprite_lbl.setFixedSize(96, 96)
        self.sprite_lbl.setAlignment(Qt.AlignCenter)
        self.sprite_lbl.setStyleSheet(
            "background-color: #0f131e; border: 1px solid #2d3248; border-radius: 10px;"
        )
        top_row.addWidget(self.sprite_lbl)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)

        self.title_lbl = QLabel("Select a Legendary")
        self.title_lbl.setStyleSheet("font-size: 22px; font-weight: 700; color: #f8fafc; letter-spacing: 0.3px;")
        info_col.addWidget(self.title_lbl)

        pills_row = QHBoxLayout()
        pills_row.setSpacing(8)
        self.type1_lbl = QLabel("Type1")
        self.type2_lbl = QLabel("Type2")
        self.status_pill = QLabel("MISSING")
        self.radiant_pill = QLabel("")
        self.radiant_pill.setVisible(False)
        self.radiant_pill.setStyleSheet(
            "background-color: #7c3aed; color: #e9d5ff; border-radius: 4px; "
            "padding: 3px 8px; font-weight: 700; font-size: 11px;"
        )
        self.meta_pill = QLabel("Gen 1 · Lv 70")
        self.meta_pill.setStyleSheet(
            "background-color: #0b1220; color: #94a3b8; border: 1px solid #334155; "
            "border-radius: 4px; padding: 4px 10px; font-size: 11px; font-weight: 600;"
        )
        pills_row.addWidget(self.type1_lbl)
        pills_row.addWidget(self.type2_lbl)
        pills_row.addWidget(self.status_pill)
        pills_row.addWidget(self.radiant_pill)
        pills_row.addWidget(self.meta_pill)
        pills_row.addStretch()
        info_col.addLayout(pills_row)

        self.storage_lbl = QLabel("")
        self.storage_lbl.setWordWrap(True)
        info_col.addWidget(self.storage_lbl)

        top_row.addLayout(info_col, 1)

        actions_col = QVBoxLayout()
        actions_col.setSpacing(8)
        self.toggle_caught_btn = QPushButton("Mark Caught")
        self.toggle_caught_btn.setFixedHeight(36)
        self.toggle_caught_btn.setStyleSheet("font-size: 13px; font-weight: 600; padding: 8px 16px;")
        self.toggle_caught_btn.clicked.connect(self._toggle_manual_catch)
        self.view_dex_btn = QPushButton("Open in Pokédex ↗")
        self.view_dex_btn.setFixedHeight(32)
        self.view_dex_btn.clicked.connect(self._jump_to_pokedex)
        self.view_map_btn = QPushButton("View on 1:1 Map ↗")
        self.view_map_btn.setFixedHeight(32)
        self.view_map_btn.clicked.connect(self._jump_to_map)
        actions_col.addWidget(self.toggle_caught_btn)
        actions_col.addWidget(self.view_dex_btn)
        actions_col.addWidget(self.view_map_btn)
        top_row.addLayout(actions_col)

        hdr_v.addLayout(top_row)
        right_layout.addWidget(hdr_card)

        # ---- Prerequisites Card ----
        prereq_card = QFrame()
        prereq_card.setObjectName("PanelCard")
        prereq_layout = QVBoxLayout(prereq_card)
        prereq_layout.setContentsMargins(16, 14, 16, 14)
        prereq_layout.setSpacing(10)

        prereq_title = QLabel("Prerequisites")
        prereq_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #f7b277;")
        prereq_layout.addWidget(prereq_title)

        prereq_grid = QGridLayout()
        prereq_grid.setSpacing(8)
        self.prereq_species_lbl = QLabel("—")
        self.prereq_story_lbl = QLabel("—")
        self.prereq_avatar_lbl = QLabel("Any")
        self.prereq_full_lbl = QLabel("—")

        for r_idx, (hdr_txt, lbl, clr) in enumerate([
            ("Required Species", self.prereq_species_lbl, "#fbbf24"),
            ("Story Flags", self.prereq_story_lbl, "#c084fc"),
            ("Avatar Setting", self.prereq_avatar_lbl, "#38bdf8"),
            ("Full Details", self.prereq_full_lbl, "#cbd5e1"),
        ]):
            hl = QLabel(hdr_txt)
            hl.setFixedWidth(130)
            hl.setStyleSheet("color: #94a3b8; font-weight: 600; font-size: 12px;")
            hl.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            lbl.setWordWrap(True)
            lbl.setStyleSheet(f"color: {clr}; font-size: 13px; line-height: 1.4;")
            prereq_grid.addWidget(hl, r_idx, 0)
            prereq_grid.addWidget(lbl, r_idx, 1)

        prereq_layout.addLayout(prereq_grid)
        right_layout.addWidget(prereq_card)

        # ---- Party Requirements Card ----
        party_card = QFrame()
        party_card.setObjectName("PanelCard")
        party_layout = QVBoxLayout(party_card)
        party_layout.setContentsMargins(16, 14, 16, 14)
        party_layout.setSpacing(10)

        party_title = QLabel("Party Requirements (Type / Gen / Form Filters)")
        party_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #8dd39e;")
        party_layout.addWidget(party_title)

        self.party_req_lbl = QLabel("No fixed type/gen filter required for this encounter.")
        self.party_req_lbl.setWordWrap(True)
        self.party_req_lbl.setStyleSheet("color: #cbd5e1; font-size: 13px; line-height: 1.5;")
        party_layout.addWidget(self.party_req_lbl)

        right_layout.addWidget(party_card)

        # ---- PC Box Matches (Compact rows) ----
        pc_card = QFrame()
        pc_card.setObjectName("PanelCard")
        pc_layout = QVBoxLayout(pc_card)
        pc_layout.setContentsMargins(16, 14, 16, 14)
        pc_layout.setSpacing(8)

        pc_hdr = QHBoxLayout()
        pc_title = QLabel("Matching PC / Party Pokémon")
        pc_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #8dd39e;")
        pc_hdr.addWidget(pc_title)
        pc_hdr.addStretch()
        self.pc_count_lbl = QLabel("0 matches")
        self.pc_count_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 600;")
        pc_hdr.addWidget(self.pc_count_lbl)
        pc_layout.addLayout(pc_hdr)

        pc_scroll = QScrollArea()
        pc_scroll.setWidgetResizable(True)
        pc_scroll.setFrameShape(QFrame.NoFrame)
        pc_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        pc_scroll.setMaximumHeight(180)

        self.pc_matches_container = QWidget()
        self.pc_matches_layout = QVBoxLayout(self.pc_matches_container)
        self.pc_matches_layout.setContentsMargins(0, 0, 0, 0)
        self.pc_matches_layout.setSpacing(4)
        self.pc_matches_layout.addStretch(1)
        pc_scroll.setWidget(self.pc_matches_container)
        pc_layout.addWidget(pc_scroll)

        right_layout.addWidget(pc_card)

        # Base Stats Card
        stats_card = QFrame()
        stats_card.setObjectName("PanelCard")
        st_layout = QVBoxLayout(stats_card)
        st_layout.setContentsMargins(16, 14, 16, 14)
        st_layout.setSpacing(8)

        st_hdr = QHBoxLayout()
        st_title = QLabel("Base Stats & Catch Rate")
        st_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #f7b277;")
        self.abilities_lbl = QLabel("Abilities: —")
        self.abilities_lbl.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        st_hdr.addWidget(st_title)
        st_hdr.addStretch()
        st_hdr.addWidget(self.abilities_lbl)
        st_layout.addLayout(st_hdr)

        stats_grid = QGridLayout()
        stats_grid.setSpacing(6)
        self.stat_bars: Dict[str, Tuple[QLabel, QProgressBar]] = {}
        for idx, (skey, slabel, color) in enumerate([
            ("hp", "HP", "#22c55e"),
            ("atk", "Attack", "#ef4444"),
            ("def", "Defense", "#f59e0b"),
            ("spa", "Sp. Atk", "#3b82f6"),
            ("spd", "Sp. Def", "#a855f7"),
            ("spe", "Speed", "#06b6d4"),
        ]):
            lbl = QLabel(slabel)
            lbl.setFixedWidth(56)
            lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
            val_lbl = QLabel("0")
            val_lbl.setFixedWidth(32)
            val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            bar = QProgressBar()
            bar.setRange(0, 255)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            bar.setStyleSheet(
                f"QProgressBar {{ background-color: #0b1220; border-radius: 4px; }}"
                f"QProgressBar::chunk {{ background-color: {color}; border-radius: 4px; }}"
            )
            stats_grid.addWidget(lbl, idx, 0)
            stats_grid.addWidget(val_lbl, idx, 1)
            stats_grid.addWidget(bar, idx, 2)
            self.stat_bars[skey] = (val_lbl, bar)
        st_layout.addLayout(stats_grid)

        self.bst_lbl = QLabel("BST: 0 • Catch Rate: 3")
        self.bst_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: 600;")
        st_layout.addWidget(self.bst_lbl)

        right_layout.addWidget(stats_card)
        right_layout.addStretch()

        scroll.setWidget(right_container)
        splitter.addWidget(scroll)
        splitter.setSizes([380, 820])

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        self.snapshot = snapshot
        self._update_gen_dropdown_counts()
        if hasattr(self.list_view.itemDelegate(), 'update_data'):
            self.list_view.itemDelegate().update_data(
                caught_nat=snapshot.nat_caught,
                nat_radiant=snapshot.radiant_species,
                held_locs=snapshot.held_locations
            )
        self.apply_filters()

    def _update_gen_dropdown_counts(self) -> None:
        nat_caught = self.snapshot.nat_caught
        cur_idx = self.gen_combo.currentIndex()
        self.gen_combo.blockSignals(True)
        for idx, gen_key in enumerate(GEN_ORDER):
            if idx == 0:
                total = len(self.all_legendaries)
                caught = sum(1 for d in self.all_legendaries if d["national_dex_num"] in nat_caught)
                self.gen_combo.setItemText(idx, f"All Generations ({caught}/{total})")
            else:
                subset = [d for d in self.all_legendaries if d["generation"] == gen_key]
                caught = sum(1 for d in subset if d["national_dex_num"] in nat_caught)
                done = " ✓" if subset and caught == len(subset) else ""
                self.gen_combo.setItemText(idx, f"{gen_key} ({caught}/{len(subset)}{done})")
        self.gen_combo.setCurrentIndex(cur_idx)
        self.gen_combo.blockSignals(False)

    def set_filter_mode(self, mode: str) -> None:
        self.filter_mode = mode
        for key, btn in self.mode_buttons.items():
            btn.setChecked(key == mode)
        self.apply_filters()

    def apply_filters(self) -> None:
        nat_caught = self.snapshot.nat_caught
        radiant_nat = self.snapshot.radiant_species
        query = self.search_input.text().strip().lower()
        gen_key = self.gen_combo.currentData() or "All Generations"

        caught_cnt = sum(1 for d in self.all_legendaries if d["national_dex_num"] in nat_caught)
        radiant_cnt = sum(1 for d in self.all_legendaries if d["national_dex_num"] in radiant_nat)
        missing_cnt = len(self.all_legendaries) - caught_cnt
        ready_cnt = sum(1 for d in self.all_legendaries if d["national_dex_num"] not in nat_caught and self._is_ready_in_pc(d))
        self.mode_buttons["missing"].setText(f"Missing ({missing_cnt})")
        self.mode_buttons["ready"].setText(f"Ready ({ready_cnt})")
        self.mode_buttons["caught"].setText(f"Caught ({caught_cnt})")
        self.mode_buttons["radiant"].setText(f"Radiant ({radiant_cnt})")
        self.mode_buttons["all"].setText(f"All ({len(self.all_legendaries)})")

        filtered: List[Dict[str, Any]] = []
        for d in self.all_legendaries:
            is_c = d["national_dex_num"] in nat_caught
            is_r = d["national_dex_num"] in radiant_nat
            if self.filter_mode == "missing" and is_c:
                continue
            if self.filter_mode == "ready" and (is_c or not self._is_ready_in_pc(d)):
                continue
            if self.filter_mode == "caught" and not is_c:
                continue
            if self.filter_mode == "radiant" and not is_r:
                continue
            if self.filter_mode == "evo":
                if not any(tag in (d["level"] + d["location"] + d["notes"]) for tag in ("Evo", "Egg", "Lv 43", "Lv 36", "Lv 42", "Undocumented", "Multi-Region")):
                    continue

            if gen_key != "All Generations" and d["generation"] != gen_key:
                continue

            if query:
                haystack = f"{d['name']} {d['generation']} {d['location']} {d['requirements']} {d['synergy']}".lower()
                if query not in haystack:
                    continue

            filtered.append(d)

        self.filtered_legendaries = filtered
        self.list_model.set_data(filtered, nat_caught, radiant_nat, self.snapshot.held_locations)

        unique_missing_nats = len({
            d["national_dex_num"] for d in self.all_legendaries if d["national_dex_num"] not in nat_caught
        })
        self.list_summary_lbl.setText(
            f"Showing {len(filtered)} entries · {unique_missing_nats} unique National Dex left"
        )

        if filtered:
            row = next((i for i, d in enumerate(filtered) if d["name"] == self.current_name), 0)
            self.list_view.setCurrentIndex(self.list_model.index(row, 0))
            self._display_entry(filtered[row])
        else:
            self.current_entry = None
            self.title_lbl.setText("No matching Legendaries")

    def _on_row_selected(self, current: QModelIndex, _prev: QModelIndex) -> None:
        if not current.isValid():
            return
        entry = self.list_model.entry_at(current.row())
        if entry:
            self._display_entry(entry)

    def _display_entry(self, d: Dict[str, Any]) -> None:
        self.current_entry = d
        self.current_name = d["name"]
        sp_id = d["species_id"]
        nat = d["national_dex_num"]

        pm = get_sprite_pixmap(sp_id, nat, size=86)
        if pm is not None:
            self.sprite_lbl.setPixmap(pm)
        else:
            self.sprite_lbl.setText(f"#{nat}")

        self.title_lbl.setText(f"#{nat:04d}  {d['name']}")
        style_type_pill(self.type1_lbl, d["type1"])
        if d["type2"] and d["type2"] != d["type1"] and d["type2"] != "None":
            style_type_pill(self.type2_lbl, d["type2"])
            self.type2_lbl.show()
        else:
            self.type2_lbl.hide()

        self.meta_pill.setText(f"{d['generation']}  ·  {d['level']}")

        is_caught = nat in self.snapshot.nat_caught
        is_radiant = nat in self.snapshot.radiant_species
        held_exact = self.snapshot.held_locations.get(sp_id, [])

        if is_caught:
            self.status_pill.setText("CAUGHT")
            self.status_pill.setStyleSheet(
                "background-color: #065f46; color: #6ee7b7; border-radius: 4px; padding: 4px 10px; font-weight: 700; font-size: 11px;"
            )
            self.toggle_caught_btn.setText("Mark Uncaught")
        elif is_radiant:
            self.status_pill.setText("RADIANT")
            self.status_pill.setStyleSheet(
                "background-color: #7c3aed; color: #e9d5ff; border-radius: 4px; padding: 4px 10px; font-weight: 700; font-size: 11px;"
            )
            self.toggle_caught_btn.setText("Mark Caught")
        else:
            self.status_pill.setText("IN BOX" if held_exact else "MISSING")
            self.status_pill.setStyleSheet(
                "background-color: #1e3d32; color: #6fd69e; border-radius: 4px; padding: 4px 10px; font-weight: 700; font-size: 11px;"
            ) if held_exact else self.status_pill.setStyleSheet(
                "background-color: #78350f; color: #fcd34d; border-radius: 4px; padding: 4px 10px; font-weight: 700; font-size: 11px;"
            )
            self.toggle_caught_btn.setText("Mark Caught")

        if is_radiant:
            self.radiant_pill.setText("★ RADIANT")
            self.radiant_pill.setVisible(True)
        else:
            self.radiant_pill.setVisible(False)

        if held_exact:
            self.storage_lbl.setText(f"Form in Storage: {', '.join(held_exact[:4])}")
            self.storage_lbl.setStyleSheet("color: #34d399; font-size: 12px; font-weight: 600;")
        elif is_caught:
            self.storage_lbl.setText("Registered in National Pokédex (specific form not currently in PC/Party)")
            self.storage_lbl.setStyleSheet("color: #38bdf8; font-size: 12px;")
        else:
            self.storage_lbl.setText("Not yet caught")
            self.storage_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")

        # ---- Prerequisites ----
        req_blob = f"{d['requirements']} {d['synergy']}"

        # Required Species
        mentioned = [nm for nm in KEY_REQUIRED_SPECIES if nm != d["name"] and re.search(rf"\b{nm}\b", req_blob)]
        if mentioned:
            parts = []
            for nm in mentioned:
                ids = self.name_to_ids.get(nm.lower(), [])
                held = []
                for sid in ids:
                    held.extend(self.snapshot.held_locations.get(sid, []))
                in_dex = any(
                    self.pokemon_lookup.get(sid, {}).get("nat") in self.snapshot.nat_caught
                    for sid in ids
                )
                if held:
                    parts.append(f"✓ {nm} ({held[0]})")
                elif in_dex:
                    parts.append(f"◐ {nm} (Dex only — Altering Cave / retrieve)")
                else:
                    parts.append(f"✗ {nm} (Missing)")
            self.prereq_species_lbl.setText("   •   ".join(parts))
        else:
            self.prereq_species_lbl.setText("None (no named species prerequisites)")

        # Story Flags
        story_flags = []
        if "Champion" in req_blob:
            story_flags.append("Champion defeated")
        if "Hall of Fame" in req_blob:
            story_flags.append("Hall of Fame")
        if "Post-Game" in req_blob or "post-game" in req_blob.lower():
            story_flags.append("Post-game unlocked")
        if "Sealed Chamber" in req_blob:
            story_flags.append("Sealed Chamber puzzle solved")
        if "Regi" in req_blob:
            story_flags.append("Regi puzzle (Wailord + Relicanth)")
        if "Distortion World" in req_blob:
            story_flags.append("Distortion World access")
        if "Ultra Wormhole" in req_blob:
            story_flags.append("Ultra Wormhole access")
        if "Dynamax" in req_blob or "Max Raid" in req_blob:
            story_flags.append("Dynamax / Max Raid access")
        if not story_flags:
            story_flags.append("Standard encounter (no special story flags)")
        self.prereq_story_lbl.setText("  •  ".join(story_flags))

        # Avatar Setting
        avatars = [av for av in AVATAR_NAMES if re.search(rf"\b{av}\b", req_blob)]
        self.prereq_avatar_lbl.setText(", ".join(avatars) if avatars else "Any")

        # Full Details
        self.prereq_full_lbl.setText(d["requirements"])

        # ---- Party Requirements ----
        req_types = [t for t in TYPE_NAMES_SET if re.search(rf"\b{t}\b", req_blob, re.IGNORECASE)]
        nat_range: Optional[Tuple[int, int]] = None
        for tag, rng in NAT_GEN_RANGES.items():
            if tag in req_blob:
                nat_range = rng
                break
        alola_only = "Alolan" in req_blob
        ub_only = "Ultra Beasts" in req_blob
        gmax_only = "G-Max" in req_blob or "Gigantamax" in req_blob
        paradox_only = "Paradox" in req_blob

        party_parts = []
        if req_types:
            party_parts.append(f"Types: {', '.join(req_types)}")
        if nat_range:
            gen_name = "Gen 4" if nat_range == (387, 493) else \
                       "Gen 5" if nat_range == (494, 649) else \
                       "Gen 6" if nat_range == (650, 721) else \
                       "Gen 7" if nat_range == (722, 809) else \
                       "Gen 8" if nat_range == (810, 905) else \
                       "Paldea" if nat_range == (906, 1025) else f"#{nat_range[0]}–{nat_range[1]}"
            party_parts.append(f"Gen/Region: {gen_name} (NatDex {nat_range[0]}–{nat_range[1]})")
        if alola_only:
            party_parts.append("Form: Alolan only")
        if ub_only:
            party_parts.append("Ultra Beasts only")
        if gmax_only:
            party_parts.append("Gigantamax forms only")
        if paradox_only:
            party_parts.append("Paradox forms only")

        if party_parts:
            self.party_req_lbl.setText("  •  ".join(party_parts))
        else:
            self.party_req_lbl.setText("No fixed type/gen/form filter required for this encounter.")

        # ---- PC Box Matches ----
        self._build_compact_pc_matches(d)

        # Stats
        for key in ("hp", "atk", "def", "spa", "spd", "spe"):
            val_lbl, bar = self.stat_bars[key]
            val = d[key]
            val_lbl.setText(str(val))
            bar.setValue(min(255, val))

        ha_part = f" • Hidden: {d['hidden_ability']}" if d["hidden_ability"] and d["hidden_ability"] != "None" else ""
        self.abilities_lbl.setText(f"Abilities: {d['abilities']}{ha_part}")
        self.bst_lbl.setText(f"Base Stat Total: {d['bst']}  •  Catch Rate: {d['catch_rate']}")

    def _build_compact_pc_matches(self, d: Dict[str, Any]) -> None:
        while self.pc_matches_layout.count() > 1:
            item = self.pc_matches_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        req_blob = f"{d['requirements']} {d['synergy']}"
        req_types = [t for t in TYPE_NAMES_SET if re.search(rf"\b{t}\b", req_blob, re.IGNORECASE)]
        nat_range: Optional[Tuple[int, int]] = None
        for tag, rng in NAT_GEN_RANGES.items():
            if tag in req_blob:
                nat_range = rng
                break
        alola_only = "Alolan" in req_blob
        ub_only = "Ultra Beasts" in req_blob

        safe_picks: List[str] = []
        protected_picks: List[str] = []
        for sid, locs in sorted(self.snapshot.held_locations.items()):
            info = self.pokemon_lookup.get(sid)
            if not info:
                continue
            if req_types and info["type1"] not in req_types and info["type2"] not in req_types:
                continue
            if nat_range and not (nat_range[0] <= info["nat"] <= nat_range[1]):
                continue
            if alola_only and not ((722 <= info["nat"] <= 809) or (949 <= sid <= 966)):
                continue
            if ub_only and info["nat"] not in ULTRA_BEAST_NATS:
                continue

            for loc in locs:
                tag = f"{info['name']} [{loc}]"
                if loc in self.snapshot.protected_species_locs:
                    protected_picks.append(tag)
                else:
                    safe_picks.append(tag)

        total_matches = len(safe_picks) + len(protected_picks)
        self.pc_count_lbl.setText(f"{total_matches} match{'es' if total_matches != 1 else ''}")

        def make_pc_row(text: str, is_protected: bool) -> QWidget:
            row = QFrame()
            row.setFixedHeight(28)
            row.setStyleSheet(
                f"background-color: {'#2d3a2e' if is_protected else '#1c2130'}; "
                f"border: 1px solid {'#489973' if is_protected else '#2d3248'}; border-radius: 4px;"
            )
            lay = QHBoxLayout(row)
            lay.setContentsMargins(8, 2, 8, 2)
            lay.setSpacing(6)

            lbl = QLabel(text)
            lbl.setStyleSheet(f"color: {'#6fd69e' if is_protected else '#cbd5e1'}; font-size: 11px;")
            lay.addWidget(lbl)

            if is_protected:
                badge = QLabel("Lv.100/Box45")
                badge.setStyleSheet("color: #fbbf24; font-size: 9px; font-weight: 700; padding: 1px 4px; background: #3d2e0f; border-radius: 3px;")
                lay.addWidget(badge)

            lay.addStretch()
            return row

        for pick in safe_picks[:15]:
            self.pc_matches_layout.insertWidget(self.pc_matches_layout.count() - 1, make_pc_row(pick, False))

        for pick in protected_picks[:8]:
            self.pc_matches_layout.insertWidget(self.pc_matches_layout.count() - 1, make_pc_row(pick, True))

        if not safe_picks and not protected_picks:
            empty_lbl = QLabel("No matching Pokémon currently in PC/Party storage.")
            empty_lbl.setStyleSheet("color: #64748b; font-size: 11px; padding: 8px;")
            self.pc_matches_layout.insertWidget(self.pc_matches_layout.count() - 1, empty_lbl)

    def _is_ready_in_pc(self, d: Dict[str, Any]) -> bool:
        req_blob = f"{d['requirements']} {d['synergy']}"
        mentioned = [nm for nm in KEY_REQUIRED_SPECIES if nm != d["name"] and re.search(rf"\b{nm}\b", req_blob)]
        if not mentioned:
            return not any(tag in (d["level"] + d["location"]) for tag in ("Evo", "Egg"))
        for nm in mentioned:
            ids = self.name_to_ids.get(nm.lower(), [])
            if not any(sid in self.snapshot.held_locations for sid in ids):
                return False
        return True

    def _jump_to_pokedex(self) -> None:
        if self.current_entry and self.current_entry.get("species_id"):
            self.open_in_pokedex.emit(self.current_entry["species_id"])

    def _jump_to_map(self) -> None:
        if self.current_entry and self.current_entry.get("name"):
            self.open_on_map.emit(self.current_entry["name"])

    def _toggle_manual_catch(self) -> None:
        if not self.current_entry:
            return
        nat = self.current_entry["national_dex_num"]
        now_caught = nat not in self.snapshot.nat_caught
        self.manual_catch_changed.emit(nat, now_caught)