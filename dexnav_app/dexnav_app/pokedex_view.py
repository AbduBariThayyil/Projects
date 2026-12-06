"""DexNav — Pokédex Completion Tracker with Shiny/Radiant tracking."""

import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import (
    QAbstractListModel, QElapsedTimer, QEvent, QModelIndex, QSize, Qt, Signal
)
from PySide6.QtGui import QColor, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListView, QProgressBar, QPushButton, QScrollArea,
    QSplitter, QTabWidget, QVBoxLayout, QWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QSpinBox, QCheckBox
)

from ..dexnav_save_reader import SaveSnapshot
from ..dexnav_delegates import DexNavEntryDelegate
from ..dexnav_theme import DB_PATH, TYPE_COLORS, get_sprite_pixmap, style_type_pill, get_form_label
from .sticky_card import StickyCardWindow, _extract_legendary_party
from .requirements_eval import evaluate_legendary_requirements, evaluate_mega_requirements

GEN_RANGES: List[Tuple[str, Optional[Tuple[int, int]]]] = [
    ("All Generations", None),
    ("Gen 1 · Kanto (#1–151)", (1, 151)),
    ("Gen 2 · Johto (#152–251)", (152, 251)),
    ("Gen 3 · Hoenn (#252–386)", (252, 386)),
    ("Gen 4 · Sinnoh (#387–493)", (387, 493)),
    ("Gen 5 · Unova (#494–649)", (494, 649)),
    ("Gen 6 · Kalos (#650–721)", (650, 721)),
    ("Gen 7 · Alola (#722–809)", (722, 809)),
    ("Gen 8 · Galar/Hisui (#810–905)", (810, 905)),
    ("Gen 9 · Paldea (#906–1025)", (906, 1025)),
    ("Gen 10 · Winds/Waves (#1026–1034)", (1026, 1034)),
]


class NatDexListModel(QAbstractListModel):
    """Virtualized list model for instant 1,034-species filtering."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._entries: List[Dict[str, Any]] = []
        self._nat_caught: Set[int] = set()
        self._nat_seen: Set[int] = set()
        self._held_locs: Dict[int, List[str]] = {}
        self._nat_forms: Dict[int, List[Dict[str, Any]]] = {}
        self._radiant_nat: Set[int] = set()

    def set_data(
        self,
        entries: List[Dict[str, Any]],
        nat_caught: Set[int],
        nat_seen: Set[int],
        radiant_nat: Set[int],
        held_locs: Dict[int, List[str]],
        nat_forms: Dict[int, List[Dict[str, Any]]],
    ) -> None:
        self.beginResetModel()
        self._entries = entries
        self._nat_caught = nat_caught
        self._nat_seen = nat_seen
        self._radiant_nat = radiant_nat
        self._held_locs = held_locs
        self._nat_forms = nat_forms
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
        entry = self._entries[index.row()]
        nat = entry["national_dex_num"]
        sp_id = entry["id"]
        forms = self._nat_forms.get(nat, [entry])

        if role == Qt.UserRole:
            return entry
        if role == Qt.ForegroundRole:
            caught = nat in self._nat_caught
            seen = nat in self._nat_seen
            radiant = nat in getattr(self, '_radiant_nat', set())
            if caught:
                return QColor("#8dd39e")
            if radiant:
                return QColor("#c084fc")
            if seen:
                return QColor("#8ecae6")
            return QColor("#f3e6dc")

        return None


class PokedexTrackerView(QWidget):
    """Two-pane modern Pokédex completion view focused on obtaining missing species + shiny/radiant hunting."""

    manual_catch_changed = Signal(int, bool)
    open_on_map = Signal(str)
    open_map_coords = Signal(int, int)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self.snapshot = SaveSnapshot()
        self._sticky_cards: Dict[str, StickyCardWindow] = {}
        self._current_leg: Optional[Dict[str, Any]] = None
        self._current_mega: Optional[Dict[str, Any]] = None
        self._click_timer = QElapsedTimer()
        self._last_click_row = -1
        self._click_count = 0
        self._ro_conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True, timeout=10.0)
        self._obtainability_cache: Dict[int, Tuple[Any, Any, Any, Any]] = {}
        self._wild_helper_cache: Dict[str, List[str]] = {}

        self.all_nat_entries: List[Dict[str, Any]] = []
        self.by_species_id: Dict[int, Dict[str, Any]] = {}
        self.by_nat_base: Dict[int, Dict[str, Any]] = {}
        self.nat_to_forms: Dict[int, List[Dict[str, Any]]] = {}
        self.wild_nat_set: Set[int] = set()
        self.legendary_nat_set: Set[int] = set()
        self.legendary_by_nat: Dict[int, Dict[str, Any]] = {}
        self.mega_nat_set: Set[int] = set()
        self.megas_by_species: Dict[int, Dict[str, Any]] = {}
        self.mega_base_to_megas: Dict[int, List[Dict[str, Any]]] = {}
        self.filtered_entries: List[Dict[str, Any]] = []

        self.cat_mode = "natdex"      # "natdex" | "legendaries" | "megas"
        self.status_mode = "missing"  # "all" | "missing" | "caught"
        self.filter_mode = "missing"
        self.current_nat: int = 1
        self.current_species_id: int = 1

        self._load_catalog()
        self._build_ui()
        self.apply_filters()
        for card in list(self._sticky_cards.values()):
            if card.kind == "legendary" and card.nat_dex is not None:
                card.update_status(card.nat_dex in snapshot.nat_caught)
            elif card.kind == "mega" and card.flag_id is not None:
                card.update_status(card.flag_id in snapshot.set_flags)

    def _load_catalog(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()

        rows = cur.execute(
            """
            SELECT id, name, hp, atk, def, spa, spd, spe, bst,
                   type1, type2, catch_rate, hidden_ability, abilities, national_dex_num
            FROM pokemon
            WHERE national_dex_num > 0
            ORDER BY national_dex_num ASC, id ASC
            """
        ).fetchall()

        wild_rows = cur.execute(
            """
            SELECT DISTINCT p.national_dex_num
            FROM encounters e
            JOIN pokemon p ON e.species_id = p.id
            WHERE p.national_dex_num > 0
            """
        ).fetchall()
        self.wild_nat_set = {r[0] for r in wild_rows}

        # Legendaries metadata
        leg_rows = cur.execute(
            "SELECT name, generation, level, location, requirements, synergy, notes, species_id FROM legendaries"
        ).fetchall()
        # Permanent Megas metadata
        mega_rows = cur.execute(
            "SELECT species_id, display_name, base_species_id, base_name, type1, type2, is_za, flag_id, map_group, map_num, map_name "
            "FROM permanent_megas ORDER BY idx"
        ).fetchall()
        conn.close()

        self.by_species_id.clear()
        self.by_nat_base.clear()
        self.nat_to_forms.clear()

        for r in rows:
            sp_id = r[0]
            nat = r[14]
            mon = {
                "id": sp_id,
                "name": r[1],
                "hp": r[2],
                "atk": r[3],
                "def": r[4],
                "spa": r[5],
                "spd": r[6],
                "spe": r[7],
                "bst": r[8],
                "type1": r[9] or "Normal",
                "type2": r[10] or r[9] or "Normal",
                "catch_rate": r[11] or 0,
                "hidden_ability": r[12] or "None",
                "abilities": r[13] or "None",
                "national_dex_num": nat,
            }
            self.by_species_id[sp_id] = mon
            if nat not in self.by_nat_base:
                self.by_nat_base[nat] = mon

            base_id = self.by_nat_base[nat]["id"]
            mon["form_label"] = get_form_label(sp_id, nat, base_id, mon["type1"], mon["type2"])
            self.nat_to_forms.setdefault(nat, []).append(mon)

        self.all_nat_entries = [self.by_nat_base[n] for n in sorted(self.by_nat_base)]

        self.legendary_nat_set.clear()
        self.legendary_by_nat.clear()
        for lname, lgen, llevel, lloc, lreq, lsyn, lnotes, lsp_id in leg_rows:
            nat = self.by_species_id.get(lsp_id, {}).get("national_dex_num") or lsp_id
            if nat:
                self.legendary_nat_set.add(nat)
                self.legendary_by_nat[nat] = {
                    "name": lname, "generation": lgen, "level": llevel,
                    "location": lloc or "Unknown", "requirements": lreq or "None",
                    "synergy": lsyn or "", "notes": lnotes or "", "species_id": lsp_id,
                }

        self.mega_nat_set.clear()
        self.megas_by_species.clear()
        self.mega_base_to_megas.clear()
        for msp, mdisp, bsp, bname, t1, t2, is_za, fid, mg, mn, mname in mega_rows:
            rec = {
                "species_id": msp, "display_name": mdisp, "base_species_id": bsp,
                "base_name": bname, "type1": t1 or "Normal", "type2": t2 or t1 or "Normal",
                "is_za": bool(is_za), "flag_id": fid or 0,
                "map_group": mg or 0, "map_num": mn or 0, "map_name": mname or "Hoenn",
            }
            self.megas_by_species[msp] = rec
            self.mega_base_to_megas.setdefault(bsp, []).append(rec)
            nat = self.by_species_id.get(bsp, {}).get("national_dex_num") or bsp
            if nat:
                self.mega_nat_set.add(nat)

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter)

        # ---- Left pane: Filters + Virtualized NatDex List ----
        left_panel = QFrame()
        left_panel.setObjectName("PanelCard")
        left_panel.setMinimumWidth(340)
        left_panel.setMaximumWidth(460)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search #Dex, Name, or Type...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.apply_filters)
        left_layout.addWidget(self.search_input)

        self.gen_combo = QComboBox()
        for label, _rng in GEN_RANGES:
            self.gen_combo.addItem(label)
        self.gen_combo.currentIndexChanged.connect(self.apply_filters)
        left_layout.addWidget(self.gen_combo)

        self.type_combo = QComboBox()
        self.type_combo.addItem("All Types", None)
        for tname in TYPE_COLORS:
            if tname != "Stellar":
                self.type_combo.addItem(tname, tname.lower())
        self.type_combo.currentIndexChanged.connect(self.apply_filters)
        left_layout.addWidget(self.type_combo)

        # Category row: NatDex | Legendaries | Megas
        cat_row = QHBoxLayout()
        cat_row.setSpacing(6)
        self.cat_buttons: Dict[str, QPushButton] = {}
        for key, label in [
            ("natdex", "NatDex"),
            ("legendaries", "Legendaries"),
            ("megas", "Megas"),
        ]:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(key == self.cat_mode)
            btn.setStyleSheet("padding: 5px 8px; font-size: 11px;")
            btn.clicked.connect(lambda _c, k=key: self.set_category_mode(k))
            self.cat_buttons[key] = btn
            cat_row.addWidget(btn)
        left_layout.addLayout(cat_row)

        # Status row: All | Missing | Caught (applies to whichever category is active)
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.status_buttons: Dict[str, QPushButton] = {}
        for key, label in [
            ("all", "All"),
            ("missing", "Missing"),
            ("caught", "Caught"),
        ]:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(key == self.status_mode)
            btn.setStyleSheet("padding: 5px 8px; font-size: 11px;")
            btn.clicked.connect(lambda _c, k=key: self.set_status_mode(k))
            self.status_buttons[key] = btn
            status_row.addWidget(btn)
        left_layout.addLayout(status_row)
        self.mode_buttons = {**self.cat_buttons, **self.status_buttons}

        self.list_summary_lbl = QLabel("0 entries shown")
        self.list_summary_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        left_layout.addWidget(self.list_summary_lbl)

        self.list_model = NatDexListModel(self)
        self.list_view = QListView()
        self.list_view.setModel(self.list_model)
        self.list_view.setItemDelegate(DexNavEntryDelegate(self.list_view))
        self.list_view.setUniformItemSizes(True)
        self.list_view.setSpacing(2)
        self.list_view.selectionModel().currentChanged.connect(self._on_row_selected)
        self.list_view.viewport().installEventFilter(self)
        self._pin_shortcut = QShortcut(QKeySequence("P"), self)
        self._pin_shortcut.activated.connect(self._on_pin_shortcut)
        left_layout.addWidget(self.list_view, 1)

        splitter.addWidget(left_panel)

        # ---- Right pane: Actionable Obtainability & Details ----
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(0, 0, 4, 0)
        right_layout.setSpacing(12)

        # Header card
        header_card = QFrame()
        header_card.setObjectName("PanelCard")
        hdr_v = QVBoxLayout(header_card)
        hdr_v.setContentsMargins(16, 14, 16, 14)
        hdr_v.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        self.sprite_lbl = QLabel()
        self.sprite_lbl.setFixedSize(96, 96)
        self.sprite_lbl.setAlignment(Qt.AlignCenter)
        self.sprite_lbl.setStyleSheet(
            "background-color: #0f131e; border: 1px solid #2d3248; border-radius: 10px;"
        )
        top_row.addWidget(self.sprite_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(6)

        self.mon_title_lbl = QLabel("#0001 Bulbasaur")
        self.mon_title_lbl.setStyleSheet("font-size: 22px; font-weight: 700; color: #f8fafc; letter-spacing: 0.3px;")
        title_col.addWidget(self.mon_title_lbl)

        pills_row = QHBoxLayout()
        pills_row.setSpacing(8)
        self.type1_lbl = QLabel("Grass")
        self.type2_lbl = QLabel("Poison")
        self.status_pill = QLabel("MISSING")
        self.radiant_pill = QLabel("")
        self.radiant_pill.setVisible(False)
        self.radiant_pill.setStyleSheet(
            "background-color: #7c3aed; color: #e9d5ff; border-radius: 4px; "
            "padding: 3px 8px; font-weight: 700; font-size: 11px;"
        )
        pills_row.addWidget(self.type1_lbl)
        pills_row.addWidget(self.type2_lbl)
        pills_row.addWidget(self.status_pill)
        pills_row.addWidget(self.radiant_pill)
        pills_row.addStretch()
        title_col.addLayout(pills_row)

        self.storage_lbl = QLabel("Storage: Checking save...")
        self.storage_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        self.storage_lbl.setWordWrap(True)
        title_col.addWidget(self.storage_lbl)

        self.storage_chips_bar = QWidget()
        self.storage_chips_bar.setStyleSheet("background: transparent;")
        self.storage_chips_layout = QHBoxLayout(self.storage_chips_bar)
        self.storage_chips_layout.setContentsMargins(0, 2, 0, 0)
        self.storage_chips_layout.setSpacing(6)
        title_col.addWidget(self.storage_chips_bar)

        top_row.addLayout(title_col, 1)

        self.toggle_caught_btn = QPushButton("Mark Caught")
        self.toggle_caught_btn.setFixedHeight(36)
        self.toggle_caught_btn.setStyleSheet("font-size: 13px; font-weight: 600; padding: 8px 16px;")
        self.toggle_caught_btn.clicked.connect(self._toggle_manual_catch)
        top_row.addWidget(self.toggle_caught_btn, alignment=Qt.AlignTop)

        hdr_v.addLayout(top_row)

        self.forms_bar = QWidget()
        self.forms_bar.setStyleSheet("background: transparent;")
        self.forms_layout = QHBoxLayout(self.forms_bar)
        self.forms_layout.setContentsMargins(0, 2, 0, 0)
        self.forms_layout.setSpacing(6)
        hdr_v.addWidget(self.forms_bar)

        # Live PC Box & Party Mon Inspector drawer
        self.box_inspector_card = QFrame()
        self.box_inspector_card.setStyleSheet(
            "QFrame { background: #141926; border: 1px solid #35415c; border-radius: 8px; }"
        )
        ins_lay = QVBoxLayout(self.box_inspector_card)
        ins_lay.setContentsMargins(12, 10, 12, 10)
        ins_lay.setSpacing(5)
        self.inspector_title = QLabel("Live PC / Party Inspector")
        self.inspector_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #6ee7b7; border: none;")
        self.inspector_meta = QLabel("")
        self.inspector_meta.setWordWrap(True)
        self.inspector_meta.setStyleSheet("font-size: 12px; color: #e2e8f0; border: none;")
        self.inspector_spread = QLabel("")
        self.inspector_spread.setWordWrap(True)
        self.inspector_spread.setStyleSheet("font-size: 11px; color: #93c5fd; border: none;")
        self.inspector_moves = QLabel("")
        self.inspector_moves.setWordWrap(True)
        self.inspector_moves.setStyleSheet("font-size: 11px; color: #fcd34d; border: none;")
        ins_lay.addWidget(self.inspector_title)
        ins_lay.addWidget(self.inspector_meta)
        ins_lay.addWidget(self.inspector_spread)
        ins_lay.addWidget(self.inspector_moves)
        self.box_inspector_card.hide()
        hdr_v.addWidget(self.box_inspector_card)

        right_layout.addWidget(header_card)

        # ---- Tabbed Right Inspector (Zero Clutter) ----
        self.inspector_tabs = QTabWidget()
        right_layout.addWidget(self.inspector_tabs, 1)

        # Tab 0: Overview (Legendary / Mega cards + Wild Locations + Stats)
        tab_overview = QWidget()
        ov_lay = QVBoxLayout(tab_overview)
        ov_lay.setContentsMargins(10, 10, 10, 10)
        ov_lay.setSpacing(10)

        # Legendary Info & Prerequisites Card (auto-shown for Legendaries)
        self.legendary_card = QFrame()
        self.legendary_card.setObjectName("PanelCard")
        leg_lay = QVBoxLayout(self.legendary_card)
        leg_lay.setContentsMargins(14, 12, 14, 12)
        leg_lay.setSpacing(6)
        leg_hdr = QHBoxLayout()
        self.leg_title_lbl = QLabel("Legendary Encounter & Prerequisites")
        self.leg_title_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #F7B277;")
        self.leg_map_btn = QPushButton("Show on Map ↗")
        self.leg_map_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        self.leg_map_btn.clicked.connect(self._on_open_legendary_map)
        self.leg_pin_btn = QPushButton("Pin Card 📌")
        self.leg_pin_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        self.leg_pin_btn.clicked.connect(self._pin_legendary_card)
        leg_hdr.addWidget(self.leg_title_lbl)
        leg_hdr.addStretch()
        leg_hdr.addWidget(self.leg_pin_btn)
        leg_hdr.addWidget(self.leg_map_btn)
        leg_lay.addLayout(leg_hdr)
        self.leg_loc_lbl = QLabel("")
        self.leg_loc_lbl.setWordWrap(True)
        self.leg_loc_lbl.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: 600;")
        self.leg_party_lbl = QLabel("")
        self.leg_party_lbl.setWordWrap(True)
        self.leg_party_lbl.setStyleSheet("color: #FCD34D; font-size: 12px; font-weight: 600;")
        self.leg_summary_lbl = QLabel("")
        self.leg_summary_lbl.setStyleSheet("color: #F7B277; font-size: 11px; font-weight: 700;")
        self.leg_checks_lbl = QLabel("")
        self.leg_checks_lbl.setWordWrap(True)
        self.leg_checks_lbl.setStyleSheet("color: #E5E7EB; font-size: 12px;")
        self.leg_wild_lbl = QLabel("")
        self.leg_wild_lbl.setWordWrap(True)
        self.leg_wild_lbl.setStyleSheet("color: #93C5FD; font-size: 11px;")
        self.leg_req_lbl = QLabel("")
        self.leg_req_lbl.setWordWrap(True)
        self.leg_req_lbl.setStyleSheet("color: #E5E7EB; font-size: 12px;")
        self.leg_notes_lbl = QLabel("")
        self.leg_notes_lbl.setWordWrap(True)
        self.leg_notes_lbl.setStyleSheet("color: #9CA3AF; font-size: 11px;")
        leg_lay.addWidget(self.leg_loc_lbl)
        leg_lay.addWidget(self.leg_party_lbl)
        leg_lay.addWidget(self.leg_summary_lbl)
        leg_lay.addWidget(self.leg_checks_lbl)
        leg_lay.addWidget(self.leg_wild_lbl)
        leg_lay.addWidget(self.leg_req_lbl)
        leg_lay.addWidget(self.leg_notes_lbl)
        self.legendary_card.hide()
        ov_lay.addWidget(self.legendary_card)

        # Permanent Mega Card (auto-shown for Megas / species with Megas)
        self.mega_card = QFrame()
        self.mega_card.setObjectName("PanelCard")
        meg_lay = QVBoxLayout(self.mega_card)
        meg_lay.setContentsMargins(14, 12, 14, 12)
        meg_lay.setSpacing(6)
        meg_hdr = QHBoxLayout()
        self.mega_title_lbl = QLabel("Permanent Mega / Primal Unlock")
        self.mega_title_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #F7B277;")
        self.mega_status_pill = QLabel("LOCKED")
        self.mega_map_btn = QPushButton("View Trial on Map ↗")
        self.mega_map_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        self.mega_map_btn.clicked.connect(self._on_open_mega_map)
        self.mega_pin_btn = QPushButton("Pin Card 📌")
        self.mega_pin_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        self.mega_pin_btn.clicked.connect(self._pin_mega_card)
        meg_hdr.addWidget(self.mega_title_lbl)
        meg_hdr.addWidget(self.mega_status_pill)
        meg_hdr.addStretch()
        meg_hdr.addWidget(self.mega_pin_btn)
        meg_hdr.addWidget(self.mega_map_btn)
        meg_lay.addLayout(meg_hdr)
        self.mega_loc_lbl = QLabel("")
        self.mega_loc_lbl.setWordWrap(True)
        self.mega_loc_lbl.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: 600;")
        self.mega_party_lbl = QLabel("")
        self.mega_party_lbl.setWordWrap(True)
        self.mega_party_lbl.setStyleSheet("color: #FCD34D; font-size: 12px; font-weight: 600;")
        self.mega_summary_lbl = QLabel("")
        self.mega_summary_lbl.setStyleSheet("color: #F7B277; font-size: 11px; font-weight: 700;")
        self.mega_checks_lbl = QLabel("")
        self.mega_checks_lbl.setWordWrap(True)
        self.mega_checks_lbl.setStyleSheet("color: #E5E7EB; font-size: 12px;")
        self.mega_wild_lbl = QLabel("")
        self.mega_wild_lbl.setWordWrap(True)
        self.mega_wild_lbl.setStyleSheet("color: #93C5FD; font-size: 11px;")
        meg_lay.addWidget(self.mega_loc_lbl)
        meg_lay.addWidget(self.mega_party_lbl)
        meg_lay.addWidget(self.mega_summary_lbl)
        meg_lay.addWidget(self.mega_checks_lbl)
        meg_lay.addWidget(self.mega_wild_lbl)
        self.mega_card.hide()
        ov_lay.addWidget(self.mega_card)

        # Wild Encounters card
        obtain_card = QFrame()
        obtain_card.setObjectName("PanelCard")
        obt_layout = QVBoxLayout(obtain_card)
        obt_layout.setContentsMargins(14, 12, 14, 12)
        obt_layout.setSpacing(8)

        obt_title = QLabel("Wild Encounters")
        obt_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #F7B277;")
        obt_layout.addWidget(obt_title)

        self.enc_empty_lbl = QLabel("No wild encounters in database.")
        self.enc_empty_lbl.setStyleSheet("color: #f59e0b; font-size: 12px; padding: 4px 0;")
        obt_layout.addWidget(self.enc_empty_lbl)

        self.enc_table = QTableWidget(0, 5)
        self.enc_table.setHorizontalHeaderLabels(["Region", "Location", "Method", "Level", "Chance"])
        self.enc_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.enc_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.enc_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.enc_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.enc_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.enc_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.enc_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.enc_table.verticalHeader().setVisible(False)
        self.enc_table.setMinimumHeight(150)
        self.enc_table.setMaximumHeight(240)
        obt_layout.addWidget(self.enc_table)

        ov_lay.addWidget(obtain_card)

        # Stats & Abilities card
        stats_card = QFrame()
        stats_card.setObjectName("PanelCard")
        st_layout = QVBoxLayout(stats_card)
        st_layout.setContentsMargins(16, 14, 16, 14)
        st_layout.setSpacing(8)

        st_hdr = QHBoxLayout()
        st_title = QLabel("Base Stats & Abilities")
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

        self.bst_lbl = QLabel("BST: 0 • Catch Rate: 0")
        self.bst_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: 600;")
        st_layout.addWidget(self.bst_lbl)

        ov_lay.addWidget(stats_card)
        ov_lay.addStretch()
        self.inspector_tabs.addTab(tab_overview, "Overview")

        # Tab 1: Moves & Evolutions
        tab_moves = QWidget()
        mv_lay = QVBoxLayout(tab_moves)
        mv_lay.setContentsMargins(10, 10, 10, 10)
        mv_lay.setSpacing(10)

        evo_card = QFrame()
        evo_card.setObjectName("PanelCard")
        ec_lay = QVBoxLayout(evo_card)
        ec_lay.setContentsMargins(14, 12, 14, 12)
        ec_lay.setSpacing(8)
        ec_title = QLabel("Evolution Chain")
        ec_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #F7B277;")
        ec_lay.addWidget(ec_title)
        self.evo_container = QWidget()
        self.evo_container.setStyleSheet("background: transparent;")
        self.evo_layout = QHBoxLayout(self.evo_container)
        self.evo_layout.setContentsMargins(0, 0, 0, 0)
        self.evo_layout.setSpacing(8)
        ec_lay.addWidget(self.evo_container)
        mv_lay.addWidget(evo_card)

        # Interactive Catch-Rate & Ball Advisor card
        self.catch_calc_card = QFrame()
        self.catch_calc_card.setObjectName("PanelCard")
        cc_lay = QVBoxLayout(self.catch_calc_card)
        cc_lay.setContentsMargins(16, 14, 16, 14)
        cc_lay.setSpacing(8)

        cc_hdr = QHBoxLayout()
        cc_title = QLabel("Catch-Rate & Poké Ball Advisor")
        cc_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #f7b277;")
        self.cc_rate_lbl = QLabel("Base Catch Rate: —")
        self.cc_rate_lbl.setStyleSheet("font-size: 12px; color: #cbd5e1;")
        cc_hdr.addWidget(cc_title)
        cc_hdr.addStretch()
        cc_hdr.addWidget(self.cc_rate_lbl)
        cc_lay.addLayout(cc_hdr)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(10)
        self.cc_hp_combo = QComboBox()
        self.cc_hp_combo.addItem("False Swipe (1 HP)", 0.01)
        self.cc_hp_combo.addItem("Red HP (~15%)", 0.15)
        self.cc_hp_combo.addItem("Yellow HP (~40%)", 0.40)
        self.cc_hp_combo.addItem("Full HP (100%)", 1.00)
        self.cc_hp_combo.currentIndexChanged.connect(self._recompute_catch_odds)

        self.cc_status_combo = QComboBox()
        self.cc_status_combo.addItem("No Status (1.0x)", 1.0)
        self.cc_status_combo.addItem("Sleep / Freeze (2.5x)", 2.5)
        self.cc_status_combo.addItem("Paralyze / Burn / Poison (1.5x)", 1.5)
        self.cc_status_combo.setCurrentIndex(1)
        self.cc_status_combo.currentIndexChanged.connect(self._recompute_catch_odds)

        self.cc_cave_chk = QCheckBox("Cave / Night")
        self.cc_cave_chk.toggled.connect(self._recompute_catch_odds)

        turn_lbl = QLabel("Turn:")
        turn_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        self.cc_turn_spin = QSpinBox()
        self.cc_turn_spin.setRange(1, 50)
        self.cc_turn_spin.setValue(1)
        self.cc_turn_spin.valueChanged.connect(self._recompute_catch_odds)

        ctrl_row.addWidget(self.cc_hp_combo)
        ctrl_row.addWidget(self.cc_status_combo)
        ctrl_row.addWidget(self.cc_cave_chk)
        ctrl_row.addWidget(turn_lbl)
        ctrl_row.addWidget(self.cc_turn_spin)
        ctrl_row.addStretch()
        cc_lay.addLayout(ctrl_row)

        self.cc_results_lbl = QLabel("")
        self.cc_results_lbl.setWordWrap(True)
        self.cc_results_lbl.setStyleSheet(
            "background: #141926; border: 1px solid #2b344d; border-radius: 6px; "
            "padding: 8px 10px; font-size: 12px; color: #e2e8f0;"
        )
        cc_lay.addWidget(self.cc_results_lbl)

        # Tab 3: Catch Calc
        tab_calc = QWidget()
        tc_lay = QVBoxLayout(tab_calc)
        tc_lay.setContentsMargins(10, 10, 10, 10)
        tc_lay.addWidget(self.catch_calc_card)
        tc_lay.addStretch()

        # Learnset card
        learn_card = QFrame()
        learn_card.setObjectName("PanelCard")
        ln_layout = QVBoxLayout(learn_card)
        ln_layout.setContentsMargins(16, 14, 16, 14)
        ln_layout.setSpacing(8)

        ln_title = QLabel("Level-Up Moves")
        ln_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #f7b277;")
        ln_layout.addWidget(ln_title)

        self.learn_table = QTableWidget(0, 6)
        self.learn_table.setHorizontalHeaderLabels(["Lv", "Move", "Type", "Power", "Acc", "PP"])
        self.learn_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.learn_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        for col in (2, 3, 4, 5):
            self.learn_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.learn_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.learn_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.learn_table.verticalHeader().setVisible(False)
        self.learn_table.setMinimumHeight(180)
        ln_layout.addWidget(self.learn_table)

        mv_lay.addWidget(learn_card, 1)
        self.inspector_tabs.addTab(tab_moves, "Moves && Evos")
        self.inspector_tabs.addTab(tab_calc, "Catch Calc")

        scroll.setWidget(right_container)
        splitter.addWidget(scroll)
        splitter.setSizes([360, 880])

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        """Refresh UI using updated SaveSnapshot."""
        self.snapshot = snapshot
        # Update delegate data
        delegate = self.list_view.itemDelegate()
        if hasattr(delegate, 'update_data'):
            delegate.update_data(
                caught_nat=snapshot.nat_caught,
                seen_nat=snapshot.nat_seen,
                nat_radiant=snapshot.radiant_species,
                held_locs=snapshot.held_locations
            )
        self.apply_filters()
        for card in list(self._sticky_cards.values()):
            if card.kind == "legendary" and card.nat_dex is not None:
                card.update_status(card.nat_dex in snapshot.nat_caught)
            elif card.kind == "mega" and card.flag_id is not None:
                card.update_status(card.flag_id in snapshot.set_flags)

    def set_category_mode(self, mode: str) -> None:
        self.cat_mode = mode
        for key, btn in self.cat_buttons.items():
            btn.setChecked(key == mode)
        self.apply_filters()
        for card in list(self._sticky_cards.values()):
            if card.kind == "legendary" and card.nat_dex is not None:
                card.update_status(card.nat_dex in snapshot.nat_caught)
            elif card.kind == "mega" and card.flag_id is not None:
                card.update_status(card.flag_id in snapshot.set_flags)

    def set_status_mode(self, mode: str) -> None:
        self.status_mode = mode
        for key, btn in self.status_buttons.items():
            btn.setChecked(key == mode)
        self.apply_filters()
        for card in list(self._sticky_cards.values()):
            if card.kind == "legendary" and card.nat_dex is not None:
                card.update_status(card.nat_dex in snapshot.nat_caught)
            elif card.kind == "mega" and card.flag_id is not None:
                card.update_status(card.flag_id in snapshot.set_flags)

    def set_filter_mode(self, mode: str) -> None:
        self.filter_mode = mode
        if mode in self.cat_buttons:
            self.set_category_mode(mode)
        elif mode in self.status_buttons:
            self.set_status_mode(mode)
        else:
            self.apply_filters()
        for card in list(self._sticky_cards.values()):
            if card.kind == "legendary" and card.nat_dex is not None:
                card.update_status(card.nat_dex in snapshot.nat_caught)
            elif card.kind == "mega" and card.flag_id is not None:
                card.update_status(card.flag_id in snapshot.set_flags)

    def apply_filters(self) -> None:
        query = self.search_input.text().strip().lower()
        gen_range = GEN_RANGES[self.gen_combo.currentIndex()][1]
        selected_type = self.type_combo.currentData()
        nat_caught = self.snapshot.nat_caught

        if self.cat_mode == "legendaries":
            base_pool = [e for e in self.all_nat_entries if e["national_dex_num"] in self.legendary_nat_set]
        elif self.cat_mode == "megas":
            base_pool = [e for e in self.all_nat_entries if e["national_dex_num"] in self.mega_nat_set]
        else:
            base_pool = self.all_nat_entries

        missing_total = sum(1 for e in base_pool if e["national_dex_num"] not in nat_caught)
        caught_total = len(base_pool) - missing_total
        self.cat_buttons["natdex"].setText(f"NatDex ({len(self.all_nat_entries)})")
        self.cat_buttons["legendaries"].setText(f"Legendaries ({len(self.legendary_nat_set)})")
        self.cat_buttons["megas"].setText("Megas (99)")
        self.status_buttons["all"].setText(f"All ({len(base_pool)})")
        self.status_buttons["missing"].setText(f"Missing ({missing_total})")
        self.status_buttons["caught"].setText(f"Caught ({caught_total})")

        filtered: List[Dict[str, Any]] = []
        for entry in base_pool:
            nat = entry["national_dex_num"]
            is_c = nat in nat_caught

            if self.status_mode == "missing" and is_c:
                continue
            if self.status_mode == "caught" and not is_c:
                continue

            if gen_range is not None and not (gen_range[0] <= nat <= gen_range[1]):
                continue

            if selected_type:
                forms = self.nat_to_forms.get(nat, [entry])
                form_types = {
                    (f.get(k) or "").lower()
                    for f in forms
                    for k in ("type1", "type2")
                }
                if selected_type not in form_types:
                    continue

            if query:
                forms = self.nat_to_forms.get(nat, [entry])
                names_blob = " ".join(f["name"] for f in forms).lower()
                haystack = f"{nat} #{nat:04d} {names_blob} {entry['type1']} {entry['type2']}".lower()
                if query not in haystack:
                    continue

            filtered.append(entry)

        self.filtered_entries = filtered
        self.list_model.set_data(
            filtered,
            self.snapshot.nat_caught,
            self.snapshot.nat_seen,
            self.snapshot.radiant_species,
            self.snapshot.held_locations,
            self.nat_to_forms,
        )
        self.list_summary_lbl.setText(f"Showing {len(filtered)} of {len(self.all_nat_entries)} National Dex Pokémon")

        if filtered:
            target_row = next(
                (idx for idx, e in enumerate(filtered) if e["national_dex_num"] == self.current_nat),
                0,
            )
            idx = self.list_model.index(target_row, 0)
            self.list_view.setCurrentIndex(idx)
            chosen = filtered[target_row]
            sp = self.current_species_id if self.current_species_id in [f["id"] for f in self.nat_to_forms.get(chosen["national_dex_num"], [])] else chosen["id"]
            self.select_species(sp)
        else:
            self.mon_title_lbl.setText("No matching Pokémon")
            self.enc_table.setRowCount(0)
            self.learn_table.setRowCount(0)

    def _on_row_selected(self, current: QModelIndex, _previous: QModelIndex) -> None:
        if not current.isValid():
            return
        entry = self.list_model.entry_at(current.row())
        if entry:
            self.select_species(entry["id"])

    def select_species(self, species_id: int) -> None:
        """Load complete details, wild encounters, evolutions, and learnset for species_id."""
        mon = self.by_species_id.get(species_id)
        if not mon:
            return

        nat = mon["national_dex_num"]
        self.current_nat = nat
        self.current_species_id = species_id

        pm = get_sprite_pixmap(species_id, nat, size=86)
        if pm is not None:
            self.sprite_lbl.setPixmap(pm)
        else:
            self.sprite_lbl.setText(f"#{nat}")

        form_label = mon.get("form_label", "Standard")
        suffix = f" · {form_label}" if form_label != "Standard" else ""
        self.mon_title_lbl.setText(f"#{nat:04d}  {mon['name']}{suffix}")

        style_type_pill(self.type1_lbl, mon["type1"])
        if mon["type2"] and mon["type2"] != mon["type1"] and mon["type2"] != "None":
            style_type_pill(self.type2_lbl, mon["type2"])
            self.type2_lbl.show()
        else:
            self.type2_lbl.hide()

        is_caught = nat in self.snapshot.nat_caught
        is_seen = nat in self.snapshot.nat_seen
        is_radiant = nat in self.snapshot.radiant_species
        is_shiny = nat in self.snapshot.shiny_species

        if is_caught:
            self.status_pill.setText("CAUGHT")
            self.status_pill.setStyleSheet(
                "background-color: #065f46; color: #6ee7b7; border-radius: 4px; padding: 3px 8px; font-weight: 700; font-size: 11px;"
            )
            self.toggle_caught_btn.setText("Mark Uncaught")
        elif is_radiant:
            self.status_pill.setText("RADIANT")
            self.status_pill.setStyleSheet(
                "background-color: #7c3aed; color: #e9d5ff; border-radius: 4px; padding: 3px 8px; font-weight: 700; font-size: 11px;"
            )
            self.toggle_caught_btn.setText("Mark Caught")
        elif is_seen:
            self.status_pill.setText("SEEN ONLY")
            self.status_pill.setStyleSheet(
                "background-color: #1e3a8a; color: #93c5fd; border-radius: 4px; padding: 3px 8px; font-weight: 700; font-size: 11px;"
            )
            self.toggle_caught_btn.setText("Mark Caught")
        else:
            self.status_pill.setText("MISSING")
            self.status_pill.setStyleSheet(
                "background-color: #78350f; color: #fcd34d; border-radius: 4px; padding: 3px 8px; font-weight: 700; font-size: 11px;"
            )
            self.toggle_caught_btn.setText("Mark Caught")

        self.radiant_pill.setVisible(False)

        # Storage location details for this species and sibling forms
        held_here = self.snapshot.held_locations.get(species_id, [])
        held_objs = self.snapshot.held_instances.get(species_id, [])
        all_forms = self.nat_to_forms.get(nat, [])
        other_held = [
            f"{f['form_label']}: {', '.join(self.snapshot.held_locations[f['id']][:2])}"
            for f in all_forms
            if f["id"] != species_id and f["id"] in self.snapshot.held_locations
        ]
        self._clear_layout(self.storage_chips_layout)
        if held_here:
            msg = f"In Storage ({len(held_here)}): {', '.join(held_here[:3])}"
            if other_held:
                msg += f"  |  Other Forms: {'; '.join(other_held)}"
            self.storage_lbl.setText(msg)
            self.storage_lbl.setStyleSheet("color: #34d399; font-size: 12px; font-weight: 600;")
            for idx_inst, inst in enumerate(held_objs[:5]):
                star = "★ " if inst.get("shiny") else ""
                rad = " ✦" if inst.get("radiant") else ""
                chip = QPushButton(f"{star}{inst['loc']}{rad}")
                chip.setCheckable(True)
                chip.setChecked(idx_inst == 0)
                chip.setStyleSheet(
                    "QPushButton { background: #17272e; border: 1px solid #2d6658; color: #8ff0cc; "
                    "padding: 2px 8px; border-radius: 5px; font-size: 11px; font-weight: 600; }"
                    "QPushButton:checked { background: #26594c; border-color: #5eead4; color: #ffffff; }"
                )
                chip.clicked.connect(lambda _c, ins=inst, b=chip: self._inspect_instance(ins, b))
                self.storage_chips_layout.addWidget(chip)
            self.storage_chips_layout.addStretch()
            self.storage_chips_bar.show()
            if held_objs:
                self._inspect_instance(held_objs[0], None)
        elif other_held:
            self.storage_lbl.setText(f"Other form in Storage: {'; '.join(other_held)}")
            self.storage_lbl.setStyleSheet("color: #38bdf8; font-size: 12px;")
            self.storage_chips_bar.hide()
            self.box_inspector_card.hide()
        else:
            self.storage_lbl.setText("Not currently in Party or PC Boxes")
            self.storage_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
            self.storage_chips_bar.hide()
            self.box_inspector_card.hide()

        # Form switcher buttons
        self._clear_layout(self.forms_layout)

        if len(all_forms) > 6:
            self.forms_bar.show()
            lbl = QLabel(f"Forms ({len(all_forms)}):")
            lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
            self.forms_layout.addWidget(lbl)
            combo = QComboBox()
            combo.setIconSize(QSize(22, 22))
            combo.setMinimumWidth(220)
            combo.setMaxVisibleItems(14)
            active_idx = 0
            for i, f_mon in enumerate(all_forms):
                fid = f_mon["id"]
                in_box = " ●" if fid in self.snapshot.held_locations else ""
                fpm = get_sprite_pixmap(fid, nat, size=22)
                if fpm is not None:
                    combo.addItem(QIcon(fpm), f"{f_mon['form_label']}{in_box}", fid)
                else:
                    combo.addItem(f"{f_mon['form_label']}{in_box}", fid)
                if fid == species_id:
                    active_idx = i
            combo.setCurrentIndex(active_idx)
            combo.currentIndexChanged.connect(
                lambda idx, c=combo: self.select_species(c.itemData(idx)) if c.itemData(idx) is not None else None
            )
            self.forms_layout.addWidget(combo)
            self.forms_layout.addStretch()
        elif len(all_forms) > 1:
            self.forms_bar.show()
            lbl = QLabel("Forms:")
            lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
            self.forms_layout.addWidget(lbl)
            for f_mon in all_forms:
                fid = f_mon["id"]
                in_box = " ●" if fid in self.snapshot.held_locations else ""
                btn = QPushButton(f"{f_mon['form_label']}{in_box}")
                btn.setCheckable(True)
                btn.setChecked(fid == species_id)
                fpm = get_sprite_pixmap(fid, nat, size=20)
                if fpm is not None:
                    btn.setIcon(QIcon(fpm))
                    btn.setIconSize(QSize(20, 20))
                btn.setStyleSheet(
                    "QPushButton { padding: 4px 10px; font-size: 11px; color: #D1D5DB; }"
                    "QPushButton:checked { background-color: #F7B277; color: #0B0D12; border-color: #F7B277; font-weight: 700; }"
                )
                btn.clicked.connect(lambda _c, target=fid: self.select_species(target))
                self.forms_layout.addWidget(btn)
            self.forms_layout.addStretch()
        else:
            self.forms_bar.hide()

        # Stats & Abilities
        for key in ("hp", "atk", "def", "spa", "spd", "spe"):
            val = mon[key]
            val_lbl, bar = self.stat_bars[key]
            val_lbl.setText(str(val))
            bar.setValue(min(255, val))

        ha_part = f" • Hidden: {mon['hidden_ability']}" if mon["hidden_ability"] and mon["hidden_ability"] != "None" else ""
        self.abilities_lbl.setText(f"Abilities: {mon['abilities']}{ha_part}")
        self.bst_lbl.setText(f"Base Stat Total: {mon['bst']}  •  Catch Rate: {mon['catch_rate']}")
        self._recompute_catch_odds()

        # Legendary Info Card
        leg = self.legendary_by_nat.get(nat)
        self._current_leg = leg
        if leg:
            self._current_leg_loc = leg["location"]
            lv_txt = str(leg["level"]).strip()
            if not lv_txt.lower().startswith("lv"):
                lv_txt = f"Lv.{lv_txt}"
            self.leg_title_lbl.setText(f"Legendary · {leg['name']} ({leg['generation']}, {lv_txt})")
            ev = evaluate_legendary_requirements(
                leg, self.snapshot, self.by_species_id, self._ro_conn, self._wild_helper_cache
            )
            self.leg_loc_lbl.setText(f"Location: {ev['location']}")
            self.leg_party_lbl.setText(f"Party: {ev['party_text']}")
            self.leg_party_lbl.setVisible(ev["party_text"] != "Any party")
            self.leg_summary_lbl.setText(ev["summary"])
            self.leg_summary_lbl.setVisible(bool(ev["summary"]))
            if "All " in ev["summary"]:
                self.leg_summary_lbl.setStyleSheet("color: #34D399; font-size: 11px; font-weight: 700;")
            else:
                self.leg_summary_lbl.setStyleSheet("color: #F7B277; font-size: 11px; font-weight: 700;")
            if ev["checks"]:
                lines = []
                for lbl, ok in ev["checks"]:
                    mark = "<span style='color:#34D399;'>✓</span>" if ok else "<span style='color:#9CA3AF;'>○</span>"
                    lines.append(f"{mark} {lbl}")
                self.leg_checks_lbl.setText("<br>".join(lines))
                self.leg_checks_lbl.show()
            else:
                self.leg_checks_lbl.hide()
            if ev["wild_helpers"]:
                self.leg_wild_lbl.setText(f"<b>{ev['wild_label']}:</b> {', '.join(ev['wild_helpers'])}")
                self.leg_wild_lbl.show()
            else:
                self.leg_wild_lbl.hide()
            self.leg_req_lbl.setText(f"Details: {leg['requirements']}")
            extra = "  ·  ".join(x for x in (leg.get("synergy"), leg.get("notes")) if x)
            self.leg_notes_lbl.setText(extra)
            self.leg_notes_lbl.setVisible(bool(extra))
            self.legendary_card.show()
        else:
            self._current_leg_loc = ""
            self.legendary_card.hide()

        # Permanent Mega Card
        mega = self.megas_by_species.get(species_id)
        if not mega:
            megas_for_base = self.mega_base_to_megas.get(species_id, [])
            mega = megas_for_base[0] if megas_for_base else None
        self._current_mega = mega
        if mega:
            self._current_mega_coords = (mega["map_group"], mega["map_num"])
            unlocked = mega["flag_id"] in self.snapshot.set_flags
            self.mega_title_lbl.setText(f"Permanent Mega · {mega['display_name']}")
            self.mega_status_pill.setText("UNLOCKED" if unlocked else "LOCKED")
            self.mega_status_pill.setStyleSheet(
                "background-color: #064E3B; color: #34D399; border-radius: 4px; padding: 2px 8px; font-size: 11px; font-weight: 700;"
                if unlocked else
                "background-color: #78350F; color: #FCD34D; border-radius: 4px; padding: 2px 8px; font-size: 11px; font-weight: 700;"
            )
            ev_m = evaluate_mega_requirements(
                mega, self.snapshot, self.by_species_id, self._ro_conn, self._wild_helper_cache
            )
            self.mega_loc_lbl.setText(f"Location: {ev_m['location']}")
            self.mega_party_lbl.setText(f"Party: {ev_m['party_text']}")
            self.mega_summary_lbl.setText(ev_m["summary"])
            if "All " in ev_m["summary"]:
                self.mega_summary_lbl.setStyleSheet("color: #34D399; font-size: 11px; font-weight: 700;")
            else:
                self.mega_summary_lbl.setStyleSheet("color: #F7B277; font-size: 11px; font-weight: 700;")
            lines = []
            for lbl, ok in ev_m["checks"]:
                mark = "<span style='color:#34D399;'>✓</span>" if ok else "<span style='color:#9CA3AF;'>○</span>"
                lines.append(f"{mark} {lbl}")
            self.mega_checks_lbl.setText("<br>".join(lines))
            if ev_m["wild_helpers"]:
                self.mega_wild_lbl.setText(f"<b>{ev_m['wild_label']}:</b> {', '.join(ev_m['wild_helpers'])}")
                self.mega_wild_lbl.show()
            else:
                self.mega_wild_lbl.hide()
            self.mega_card.show()
        else:
            self._current_mega_coords = None
            self.mega_card.hide()

        self._load_obtainability_and_learnset(species_id)

    def _on_open_legendary_map(self) -> None:
        loc = getattr(self, "_current_leg_loc", "")
        if loc:
            self.open_on_map.emit(loc)

    def _on_pin_shortcut(self) -> None:
        if isinstance(QApplication.focusWidget(), QLineEdit):
            return
        self._pin_current_card()

    def _pin_current_card(self) -> None:
        if self._current_leg is not None:
            self._pin_legendary_card()
        elif self._current_mega is not None:
            self._pin_mega_card()

    def eventFilter(self, obj, event) -> bool:
        if obj is self.list_view.viewport() and event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick):
            if event.button() == Qt.LeftButton:
                idx = self.list_view.indexAt(event.position().toPoint())
                row = idx.row() if idx.isValid() else -1
                if row >= 0:
                    if row == self._last_click_row and self._click_timer.isValid() and self._click_timer.elapsed() < 650:
                        self._click_count += 1
                    else:
                        self._click_count = 1
                        self._last_click_row = row
                    self._click_timer.restart()
                    if self._click_count >= 3:
                        self._click_count = 0
                        self.list_view.setCurrentIndex(idx)
                        self._pin_current_card()
        return super().eventFilter(obj, event)

    def _pin_legendary_card(self) -> None:
        leg = self._current_leg
        if not leg:
            return
        nat = self.current_nat
        key = f"leg:{nat}"
        existing = self._sticky_cards.get(key)
        if existing is not None:
            existing.show()
            existing.raise_()
            existing.activateWindow()
            return
        lv_txt = str(leg["level"]).strip()
        if not lv_txt.lower().startswith("lv"):
            lv_txt = f"Lv.{lv_txt}"
        req_parts = [leg.get("requirements") or ""]
        if leg.get("notes"):
            req_parts.append(leg["notes"])
        req_text = " · ".join(p for p in req_parts if p) or "—"
        sp_id = leg.get("species_id") or self.current_species_id
        card = StickyCardWindow(
            card_key=key,
            kind="legendary",
            title=f"{leg['name']} · {lv_txt}",
            species_id=sp_id,
            location_text=leg["location"],
            party_text=_extract_legendary_party(leg),
            requirements_text=req_text,
            is_completed=nat in self.snapshot.nat_caught,
            nat_dex=nat,
        )
        loc = leg["location"]
        card.open_map_requested.connect(lambda l=loc: self.open_on_map.emit(l))
        card.destroyed.connect(lambda _o=None, k=key: self._sticky_cards.pop(k, None))
        self._sticky_cards[key] = card
        card.show()

    def _pin_mega_card(self) -> None:
        mega = self._current_mega
        if not mega:
            return
        key = f"mega:{mega['species_id']}"
        existing = self._sticky_cards.get(key)
        if existing is not None:
            existing.show()
            existing.raise_()
            existing.activateWindow()
            return
        types_txt = mega["type1"] if mega["type2"] == mega["type1"] else f"{mega['type1']} / {mega['type2']}"
        party_txt = f"Lead: {mega['base_name']} (#{mega['base_species_id']}) + all 6 party share {types_txt}"
        loc_txt = f"{mega['map_name']} (5% Lv.100 Trial) → Artisan Cave (24, 99)"
        req_txt = f"Encounter & defeat/catch {mega['display_name']} in {mega['map_name']} to unlock permanently."
        mg, mn = mega["map_group"], mega["map_num"]
        card = StickyCardWindow(
            card_key=key,
            kind="mega",
            title=mega["display_name"],
            species_id=mega["species_id"],
            location_text=loc_txt,
            party_text=party_txt,
            requirements_text=req_txt,
            is_completed=mega["flag_id"] in self.snapshot.set_flags,
            flag_id=mega["flag_id"],
        )
        card.open_map_requested.connect(lambda g=mg, n=mn: self.open_map_coords.emit(g, n))
        card.destroyed.connect(lambda _o=None, k=key: self._sticky_cards.pop(k, None))
        self._sticky_cards[key] = card
        card.show()

    def _on_open_mega_map(self) -> None:
        coords = getattr(self, "_current_mega_coords", None)
        if coords:
            self.open_map_coords.emit(coords[0], coords[1])

    def _inspect_instance(self, inst: Dict[str, Any], active_btn: Optional[QPushButton]) -> None:
        if active_btn is not None:
            for i in range(self.storage_chips_layout.count()):
                w = self.storage_chips_layout.itemAt(i).widget()
                if isinstance(w, QPushButton):
                    w.setChecked(w is active_btn)
        shiny_tag = "★ SHINY" if inst.get("shiny") else "Normal"
        rad_tag = " ✦ RADIANT" if inst.get("radiant") else ""
        nick = inst.get("nickname") or "—"
        prot = "  •  PROTECTED" if inst.get("is_protected") else ""
        self.inspector_title.setText(f"{inst['loc']}  •  Lv.{inst.get('level', '?')}  •  {shiny_tag}{rad_tag}  •  \"{nick}\"{prot}")
        self.inspector_meta.setText(
            f"Nature: {inst.get('nature', 'Hardy')}   •   Ability: {inst.get('ability', '—')}   •   Held Item: {inst.get('item', 'None')}"
        )
        ivs = inst.get("ivs") or [0] * 6
        evs = inst.get("evs") or [0] * 6
        self.inspector_spread.setText(
            f"IVs (HP/Atk/Def/Spe/SpA/SpD): {'/'.join(str(v) for v in ivs)}   •   "
            f"EVs: {'/'.join(str(v) for v in evs)}"
        )
        moves = inst.get("moves") or []
        move_strs = []
        if moves:
            if not hasattr(self, "_move_name_map"):
                c = sqlite3.connect(self.db_path, timeout=10.0)
                self._move_name_map = dict(c.execute("SELECT id, name FROM moves").fetchall())
                c.close()
            for mv in moves:
                if isinstance(mv, int):
                    move_strs.append(self._move_name_map.get(mv, f"Move #{mv}"))
                else:
                    move_strs.append(str(mv))
        self.inspector_moves.setText("Moves: " + ("  ·  ".join(move_strs) if move_strs else "None"))
        self.box_inspector_card.show()

    def _recompute_catch_odds(self) -> None:
        mon = self.by_species_id.get(getattr(self, "current_species_id", 0))
        if not mon:
            return
        rate = max(1, int(mon.get("catch_rate") or 3))
        self.cc_rate_lbl.setText(f"Base Catch Rate: {rate} / 255")

        hp_frac = float(self.cc_hp_combo.currentData() or 0.01)
        status_mult = float(self.cc_status_combo.currentData() or 1.0)
        is_dark = self.cc_cave_chk.isChecked()
        turn = int(self.cc_turn_spin.value())
        already_caught = int(mon.get("national_dex_num") or 0) in self.snapshot.nat_caught
        types = {mon.get("type1"), mon.get("type2")}

        balls: List[Tuple[str, float, str]] = [
            ("Quick Ball", 5.0 if turn == 1 else 1.0, "Turn 1 = 5.0x" if turn == 1 else "Turn >1 = 1.0x"),
            ("Dusk Ball", 3.0 if is_dark else 1.0, "Cave/Night = 3.0x" if is_dark else "Day = 1.0x"),
            ("Timer Ball", min(4.0, round(1.0 + 0.3 * max(0, turn - 1), 2)), f"Turn {turn} = {min(4.0, 1.0 + 0.3 * max(0, turn - 1)):.1f}x"),
            ("Net Ball", 3.5 if ("Water" in types or "Bug" in types) else 1.0, "Water/Bug = 3.5x" if ("Water" in types or "Bug" in types) else "Other = 1.0x"),
            ("Repeat Ball", 3.5 if already_caught else 1.0, "Owned = 3.5x" if already_caught else "New = 1.0x"),
            ("Ultra Ball", 2.0, "2.0x"),
            ("Great Ball", 1.5, "1.5x"),
            ("Poké Ball", 1.0, "1.0x"),
        ]

        hp_term = max(0.05, (3.0 - 2.0 * hp_frac) / 3.0)
        scored: List[Tuple[float, str, str]] = []
        for bname, bmult, note in balls:
            a = hp_term * rate * bmult * status_mult
            prob = 100.0 if a >= 255.0 else min(100.0, ((a / 255.0) ** 0.75) * 100.0)
            scored.append((prob, bname, note))
        scored.sort(key=lambda x: (-x[0], x[1]))

        top_lines = [f"Best Throw -> {scored[0][1]} ({scored[0][0]:.1f}% per ball)"]
        chips = [f"{name}: {pct:.1f}% ({note})" for pct, name, note in scored[:6]]
        self.cc_results_lbl.setText(top_lines[0] + "\n" + "   |   ".join(chips))

    def _clear_layout(self, layout: QHBoxLayout) -> None:
        while layout.count():
            it = layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _load_obtainability_and_learnset(self, species_id: int) -> None:
        cached = self._obtainability_cache.get(species_id)
        if cached is not None:
            prev_evos, next_evos, enc_rows, learn_rows = cached
        else:
            cur = self._ro_conn.cursor()

            nat = self.by_species_id[species_id]["national_dex_num"]
            related_ids = [f["id"] for f in self.nat_to_forms.get(nat, [])] or [species_id]
            placeholders = ",".join("?" for _ in related_ids)

            prev_evos = cur.execute(
                f"SELECT DISTINCT pokemon_id, pokemon_name, method_desc FROM evolutions WHERE target_id IN ({placeholders})",
                related_ids,
            ).fetchall()
            next_evos = cur.execute(
                "SELECT DISTINCT target_id, target_name, method_desc FROM evolutions WHERE pokemon_id = ?",
                (species_id,),
            ).fetchall()

            enc_rows = cur.execute(
                """
                SELECT region, location_name, method, min_level, max_level, MAX(chance)
                FROM encounters
                WHERE species_id = ?
                GROUP BY region, location_name, method, min_level, max_level
                ORDER BY MAX(chance) DESC, region ASC, location_name ASC
                """,
                (species_id,),
            ).fetchall()
            if not enc_rows and len(related_ids) > 1:
                enc_rows = cur.execute(
                    f"""
                    SELECT region, location_name, method, min_level, max_level, MAX(chance)
                    FROM encounters
                    WHERE species_id IN ({placeholders})
                    GROUP BY region, location_name, method, min_level, max_level
                    ORDER BY MAX(chance) DESC, region ASC, location_name ASC
                    """,
                    related_ids,
                ).fetchall()

            learn_rows = cur.execute(
                """
                SELECT l.level, l.move_name, m.type, m.power, m.accuracy, m.pp
                FROM learnsets l
                LEFT JOIN moves m ON l.move_id = m.id
                WHERE l.pokemon_id = ?
                ORDER BY l.level ASC, l.move_name ASC
                """,
                (species_id,),
            ).fetchall()
            self._obtainability_cache[species_id] = (prev_evos, next_evos, enc_rows, learn_rows)

        # Evolution links
        self._clear_layout(self.evo_layout)
        if prev_evos or next_evos:
            self.evo_container.show()
            for pid, pname, mdesc in prev_evos:
                btn = QPushButton(f"← From {pname} ({mdesc})")
                btn.setStyleSheet("padding: 4px 10px; font-size: 12px;")
                btn.clicked.connect(lambda _c, target=pid: self.jump_to_species(target))
                self.evo_layout.addWidget(btn)
            for tid, tname, mdesc in next_evos:
                btn = QPushButton(f"Evolves → {tname} ({mdesc})")
                btn.setStyleSheet("padding: 4px 10px; font-size: 12px; border-color: #0284c7;")
                btn.clicked.connect(lambda _c, target=tid: self.jump_to_species(target))
                self.evo_layout.addWidget(btn)
            self.evo_layout.addStretch()
        else:
            self.evo_container.hide()

        # Encounters table
        self.enc_table.setUpdatesEnabled(False)
        self.enc_table.setRowCount(len(enc_rows))
        if enc_rows:
            self.enc_empty_lbl.hide()
            self.enc_table.show()
            for r_idx, (reg, loc, meth, min_l, max_l, chance) in enumerate(enc_rows):
                lvl_txt = str(min_l) if min_l == max_l else f"{min_l}–{max_l}"
                for c_idx, txt in enumerate([reg, loc, meth, f"Lv.{lvl_txt}", f"{chance}%"]):
                    self.enc_table.setItem(r_idx, c_idx, QTableWidgetItem(txt))
        else:
            self.enc_table.hide()
            if prev_evos:
                src = ", ".join(f"{p[1]} ({p[2]})" for p in prev_evos[:2])
                self.enc_empty_lbl.setText(f"Not caught in wild — evolve from {src}.")
            else:
                self.enc_empty_lbl.setText("No wild encounters recorded (Special Event / Legendary / Gift / Starter).")
            self.enc_empty_lbl.show()
        self.enc_table.setUpdatesEnabled(True)

        # Learnsets table
        self.learn_table.setUpdatesEnabled(False)
        self.learn_table.setRowCount(len(learn_rows))
        for r_idx, (lv, mname, mtype, pwr, acc, pp) in enumerate(learn_rows):
            vals = [
                f"Lv.{lv}" if lv else "Start",
                mname or "—",
                mtype or "—",
                str(pwr) if pwr else "—",
                f"{acc}%" if acc else "—",
                str(pp) if pp else "—",
            ]
            for c_idx, txt in enumerate(vals):
                self.learn_table.setItem(r_idx, c_idx, QTableWidgetItem(txt))
        self.learn_table.setUpdatesEnabled(True)

    def jump_to_species(self, species_id: int) -> None:
        """Select species_id, switching filter to All if missing from current filter."""
        mon = self.by_species_id.get(species_id)
        if not mon:
            return
        nat = mon["national_dex_num"]
        row = next((i for i, e in enumerate(self.filtered_entries) if e["national_dex_num"] == nat), None)
        if row is None:
            self.current_nat = nat
            self.current_species_id = species_id
            self.gen_combo.setCurrentIndex(0)
            self.type_combo.setCurrentIndex(0)
            self.search_input.clear()
            self.set_filter_mode("all")
        else:
            self.list_view.setCurrentIndex(self.list_model.index(row, 0))
            self.select_species(species_id)

    def _toggle_manual_catch(self) -> None:
        nat = self.current_nat
        now_caught = nat not in self.snapshot.nat_caught
        self.manual_catch_changed.emit(nat, now_caught)