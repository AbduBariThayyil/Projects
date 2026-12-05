"""Informational Hoenn Permanent Megas & Primals guide view (all 99 ROM entries)."""

import sqlite3
from typing import Any, Dict, List, Optional, Set

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .save_sync import SaveSnapshot
from .theme import DB_PATH, TYPE_COLORS, get_sprite_pixmap, style_type_pill
from .delegates import MegaEntryDelegate


class PermanentMegaListModel(QAbstractListModel):
    """Virtual model for the 99 Permanent Megas."""

    def __init__(self, rows: Optional[List[Dict[str, Any]]] = None, parent=None):
        super().__init__(parent)
        self._rows: List[Dict[str, Any]] = rows or []
        self._unlocked_flags: Set[int] = set()

    def set_data(self, rows: List[Dict[str, Any]], unlocked_flags: Optional[Set[int]] = None) -> None:
        self.beginResetModel()
        self._rows = rows
        if unlocked_flags is not None:
            self._unlocked_flags = set(unlocked_flags)
        self.endResetModel()

    def set_unlocked_flags(self, flags: Set[int]) -> None:
        self._unlocked_flags = set(flags)
        if self._rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._rows) - 1, 0))

    def row_at(self, idx: int) -> Optional[Dict[str, Any]]:
        if 0 <= idx < len(self._rows):
            return self._rows[idx]
        return None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._rows)):
            return None
        row = self._rows[index.row()]
        if role == Qt.UserRole:
            return row
        if role == Qt.ForegroundRole:
            if row["flag_id"] in self._unlocked_flags:
                return QColor("#6fd69e")
            if row["is_za"]:
                return QColor("#a5c9ff")
            return QColor("#f3e3b4")
        return None


class PermanentMegasView(QWidget):
    """Information-only guide for all 99 Permanent Megas & Artisan Cave respawns."""

    navigate_to_map = Signal(int, int)
    open_species_in_pokedex = Signal(int)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self._all_rows: List[Dict[str, Any]] = []
        self._filtered_rows: List[Dict[str, Any]] = []
        self._selected: Optional[Dict[str, Any]] = None
        self._snapshot: Optional[SaveSnapshot] = None
        self._era_filter: str = "all"

        self._load_megas()
        self._build_ui()
        self._apply_filters()

    def _load_megas(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        rows = cur.execute(
            """
            SELECT pm.idx, pm.species_id, pm.name, pm.display_name,
                   pm.base_species_id, pm.base_name, pm.type1, pm.type2,
                   pm.is_za, pm.flag_id, pm.map_group, pm.map_num, pm.map_name, pm.region,
                   p.hp, p.atk, p.def, p.spa, p.spd, p.spe, p.bst,
                   p.abilities, p.hidden_ability, p.national_dex_num
            FROM permanent_megas pm
            LEFT JOIN pokemon p ON p.id = pm.species_id
            ORDER BY pm.idx ASC
            """
        ).fetchall()
        conn.close()
        self._all_rows = [dict(r) for r in rows]

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # Informational rule banner (no checklist / progress bar per user preference)
        banner = QFrame()
        banner.setObjectName("PanelCard")
        banner_lay = QHBoxLayout(banner)
        banner_lay.setContentsMargins(12, 8, 12, 8)
        banner_lay.setSpacing(10)

        rule_col = QVBoxLayout()
        rule_col.setSpacing(2)
        title = QLabel("Hoenn Permanent Megas & Primals Guide (99 ROM Entries)")
        title.setStyleSheet("font-size: 14px; font-weight: 700; color: #f4b860;")
        rule_txt = QLabel(
            "Post-Champion Rule: Slot 1 Lead = Base Species + all 6 party Pokémon share ≥1 Type with the Mega. "
            "5% Lv.100 wild encounter (uncatchable trial) in Hoenn unlocks unlimited Lv.50 respawns in Artisan Cave (24, 99)."
        )
        rule_txt.setWordWrap(True)
        rule_txt.setStyleSheet("font-size: 11px; color: #c7cde3;")
        rule_col.addWidget(title)
        rule_col.addWidget(rule_txt)
        banner_lay.addLayout(rule_col, 1)

        btn_artisan = QPushButton("Artisan Cave ↗")
        btn_artisan.setStyleSheet(
            "QPushButton { background: #2d4466; border: 1px solid #5985b8; color: #e2eeff; "
            "padding: 6px 12px; font-weight: 700; border-radius: 6px; }"
            "QPushButton:hover { background: #3b5882; }"
        )
        btn_artisan.clicked.connect(lambda: self.navigate_to_map.emit(24, 99))
        banner_lay.addWidget(btn_artisan, 0)
        root.addWidget(banner)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)

        # Left panel: Filters & list
        left = QFrame()
        left.setObjectName("PanelCard")
        left.setMinimumWidth(200)
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(10, 10, 10, 10)
        left_lay.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search Mega, Base, or Cave...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filters)
        left_lay.addWidget(self.search_input)

        era_row = QHBoxLayout()
        era_row.setSpacing(4)
        self._era_btns: Dict[str, QPushButton] = {}
        for key, lbl in (("all", "All (99)"), ("classic", "Classic (50)"), ("za", "Z-A (49)")):
            b = QPushButton(lbl)
            b.setCheckable(True)
            b.setChecked(key == "all")
            b.setStyleSheet("padding: 4px 6px; font-size: 11px;")
            b.clicked.connect(lambda _c, k=key: self._set_era(k))
            self._era_btns[key] = b
            era_row.addWidget(b)
        left_lay.addLayout(era_row)

        self.type_combo = QComboBox()
        self.type_combo.addItem("All Types")
        for t in sorted(TYPE_COLORS.keys()):
            if t != "Unknown":
                self.type_combo.addItem(t)
        self.type_combo.currentTextChanged.connect(self._apply_filters)
        left_lay.addWidget(self.type_combo)

        self.count_lbl = QLabel("99 Permanent Megas")
        self.count_lbl.setStyleSheet("font-size: 11px; color: #9ea6c2;")
        left_lay.addWidget(self.count_lbl)

        self.model = PermanentMegaListModel()
        self.list_view = QListView()
        self.list_view.setModel(self.model)
        self.list_view.setItemDelegate(MegaEntryDelegate(self.list_view))
        self.list_view.setUniformItemSizes(True)
        self.list_view.setSpacing(2)
        self.list_view.selectionModel().currentChanged.connect(self._on_selected)
        left_lay.addWidget(self.list_view, 1)

        splitter.addWidget(left)

        # Right panel: Detailed guide card
        right = QFrame()
        right.setObjectName("PanelCard")
        right.setMinimumWidth(280)
        r_scroll = QScrollArea()
        r_scroll.setWidgetResizable(True)
        r_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        r_scroll.setFrameShape(QFrame.NoFrame)

        detail_host = QWidget()
        self.detail_lay = QVBoxLayout(detail_host)
        self.detail_lay.setContentsMargins(12, 12, 12, 12)
        self.detail_lay.setSpacing(10)

        # Header block
        hdr = QFrame()
        hdr.setObjectName("PanelCard")
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(12, 12, 12, 12)
        hdr_lay.setSpacing(12)

        self.mega_sprite_lbl = QLabel()
        self.mega_sprite_lbl.setFixedSize(76, 76)
        self.mega_sprite_lbl.setAlignment(Qt.AlignCenter)
        self.mega_sprite_lbl.setStyleSheet("background: #171a26; border: 1px solid #353c59; border-radius: 10px;")
        hdr_lay.addWidget(self.mega_sprite_lbl, 0)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.detail_name = QLabel("Select a Permanent Mega")
        self.detail_name.setWordWrap(True)
        self.detail_name.setStyleSheet("font-size: 18px; font-weight: 700; color: #edf0f7;")
        self.detail_sub = QLabel("")
        self.detail_sub.setWordWrap(True)
        self.detail_sub.setStyleSheet("font-size: 11px; color: #a8b0cb;")
        self.type_pills_row = QHBoxLayout()
        self.type_pills_row.setSpacing(6)
        self.type_pills_row.setAlignment(Qt.AlignLeft)
        self.unlock_badge = QLabel("")
        self.unlock_badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.unlock_badge.setVisible(False)

        title_col.addWidget(self.detail_name)
        title_col.addWidget(self.detail_sub)
        title_col.addLayout(self.type_pills_row)
        title_col.addWidget(self.unlock_badge)
        hdr_lay.addLayout(title_col, 1)

        base_col = QVBoxLayout()
        base_col.setAlignment(Qt.AlignCenter)
        self.base_sprite_lbl = QLabel()
        self.base_sprite_lbl.setFixedSize(52, 52)
        self.base_sprite_lbl.setAlignment(Qt.AlignCenter)
        self.base_sprite_lbl.setStyleSheet("background: #171a26; border: 1px solid #2e344e; border-radius: 8px;")
        self.base_caption = QLabel("Slot 1 Lead")
        self.base_caption.setStyleSheet("font-size: 10px; color: #8c95b3;")
        self.base_caption.setAlignment(Qt.AlignCenter)
        base_col.addWidget(self.base_sprite_lbl)
        base_col.addWidget(self.base_caption)
        hdr_lay.addLayout(base_col, 0)

        self.detail_lay.addWidget(hdr)

        # Unlock Recipe & Route Card
        recipe_card = QFrame()
        recipe_card.setObjectName("PanelCard")
        rec_lay = QVBoxLayout(recipe_card)
        rec_lay.setContentsMargins(12, 10, 12, 10)
        rec_lay.setSpacing(8)
        rec_hdr = QLabel("PARTY REQUIREMENT & HOENN SPAWN LOCATION")
        rec_hdr.setStyleSheet("font-size: 11px; font-weight: 700; color: #f4b860;")
        rec_lay.addWidget(rec_hdr)

        self.recipe_body = QLabel("")
        self.recipe_body.setWordWrap(True)
        self.recipe_body.setStyleSheet("font-size: 12px; color: #dce2f4; line-height: 1.4;")
        rec_lay.addWidget(self.recipe_body)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        self.btn_open_map = QPushButton("View on 1:1 Map ↗")
        self.btn_open_map.setStyleSheet(
            "QPushButton { background: #365078; border: 1px solid #5c83bd; color: #f0f5ff; "
            "padding: 6px 10px; font-weight: 700; border-radius: 6px; font-size: 12px; }"
            "QPushButton:hover { background: #466699; }"
        )
        self.btn_open_map.clicked.connect(self._on_open_map)

        self.btn_open_dex = QPushButton("Open Base Pokédex ↗")
        self.btn_open_dex.setStyleSheet("padding: 6px 10px; font-size: 12px;")
        self.btn_open_dex.clicked.connect(self._on_open_pokedex)

        btn_row.addWidget(self.btn_open_map)
        btn_row.addWidget(self.btn_open_dex)
        btn_row.addStretch(1)
        rec_lay.addLayout(btn_row)
        self.detail_lay.addWidget(recipe_card)

        # Base Stats & Abilities Card
        stats_card = QFrame()
        stats_card.setObjectName("PanelCard")
        st_lay = QVBoxLayout(stats_card)
        st_lay.setContentsMargins(14, 12, 14, 12)
        st_lay.setSpacing(8)
        st_hdr = QLabel("MEGA BASE STATS & ABILITIES")
        st_hdr.setStyleSheet("font-size: 11px; font-weight: 700; color: #8c95b3;")
        st_lay.addWidget(st_hdr)

        self.abilities_lbl = QLabel("")
        self.abilities_lbl.setWordWrap(True)
        self.abilities_lbl.setStyleSheet("font-size: 12px; color: #cdd4ea;")
        st_lay.addWidget(self.abilities_lbl)

        self.stats_grid = QGridLayout()
        self.stats_grid.setSpacing(6)
        self._stat_labels: Dict[str, QLabel] = {}
        stat_keys = ("HP", "Atk", "Def", "SpA", "SpD", "Spe", "BST")
        for ci, key in enumerate(stat_keys):
            box = QFrame()
            box.setStyleSheet("background: #171a26; border: 1px solid #2b314a; border-radius: 6px;")
            blay = QVBoxLayout(box)
            blay.setContentsMargins(6, 5, 6, 5)
            blay.setSpacing(2)
            k_lbl = QLabel(key)
            k_lbl.setAlignment(Qt.AlignCenter)
            k_lbl.setStyleSheet("font-size: 10px; color: #8c95b3; font-weight: 700;")
            v_lbl = QLabel("—")
            v_lbl.setAlignment(Qt.AlignCenter)
            v_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #edf0f7;")
            blay.addWidget(k_lbl)
            blay.addWidget(v_lbl)
            self._stat_labels[key] = v_lbl
            self.stats_grid.addWidget(box, ci // 4, ci % 4)
        st_lay.addLayout(self.stats_grid)
        self.detail_lay.addWidget(stats_card)

        self.detail_lay.addStretch(1)
        r_scroll.setWidget(detail_host)
        right_outer = QVBoxLayout(right)
        right_outer.setContentsMargins(0, 0, 0, 0)
        right_outer.addWidget(r_scroll)
        splitter.addWidget(right)

        splitter.setSizes([380, 620])
        root.addWidget(splitter, 1)

    def _set_era(self, key: str) -> None:
        self._era_filter = key
        for k, btn in self._era_btns.items():
            btn.setChecked(k == key)
        self._apply_filters()

    def _apply_filters(self) -> None:
        q = self.search_input.text().strip().lower()
        t_sel = self.type_combo.currentText()
        out: List[Dict[str, Any]] = []
        for row in self._all_rows:
            if self._era_filter == "classic" and row["is_za"]:
                continue
            if self._era_filter == "za" and not row["is_za"]:
                continue
            if t_sel != "All Types" and row["type1"] != t_sel and row["type2"] != t_sel:
                continue
            if q:
                hay = f"{row['display_name']} {row['base_name']} {row['map_name']} {row['type1']} {row['type2']}".lower()
                if q not in hay:
                    continue
            out.append(row)

        self._filtered_rows = out
        flags = self._snapshot.set_flags if self._snapshot else set()
        self.model.set_data(out, flags)
        # Update delegate data
        delegate = self.list_view.itemDelegate()
        if hasattr(delegate, 'update_data'):
            delegate.update_data(unlocked_flags=flags)
        self.count_lbl.setText(f"{len(out)} matching Permanent Megas (out of {len(self._all_rows)})")
        if out:
            self.list_view.setCurrentIndex(self.model.index(0, 0))
            self._display_row(out[0])

    def update_save_snapshot(self, snap: SaveSnapshot) -> None:
        self._snapshot = snap
        self.model.set_unlocked_flags(snap.set_flags)
        # Update delegate data
        delegate = self.list_view.itemDelegate()
        if hasattr(delegate, 'update_data'):
            delegate.update_data(unlocked_flags=snap.set_flags)
        if self._selected:
            self._display_row(self._selected)

    def _on_selected(self, current: QModelIndex, _prev: QModelIndex) -> None:
        row = self.model.row_at(current.row())
        if row:
            self._display_row(row)

    def _display_row(self, row: Dict[str, Any]) -> None:
        self._selected = row
        self.mega_sprite_lbl.setPixmap(get_sprite_pixmap(row["species_id"], size=84))
        self.base_sprite_lbl.setPixmap(get_sprite_pixmap(row["base_species_id"], size=48))
        self.base_caption.setText(f"Lead: {row['base_name']}")

        era = "Legends Z-A Mega" if row["is_za"] else "Classic Mega / Primal"
        self.detail_name.setText(row["display_name"])
        self.detail_sub.setText(
            f"Form ID #{row['species_id']} · NatDex #{row.get('national_dex_num') or '?'} · {era} · Flag 0x{row['flag_id']:04X}"
        )

        # Rebuild type pills immediately (detach before deleteLater so zero ghost pills float)
        while self.type_pills_row.count():
            item = self.type_pills_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        t1, t2 = row["type1"] or "Normal", row["type2"] or ""
        types = [t1] if (not t2 or t2 == t1 or t2 == "None") else [t1, t2]
        for tp in types:
            pill = QLabel()
            pill.setFixedHeight(22)
            pill.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            style_type_pill(pill, tp)
            self.type_pills_row.addWidget(pill)
        self.type_pills_row.addStretch(1)

        # Save unlock indicator (informational only)
        if self._snapshot and row["flag_id"] in self._snapshot.set_flags:
            self.unlock_badge.setText("★ Unlocked in Save — Catchable Lv.50 in Artisan Cave!")
            self.unlock_badge.setStyleSheet(
                "font-size: 11px; font-weight: 700; color: #6fd69e; background: #1e3d32; "
                "border: 1px solid #489973; border-radius: 5px; padding: 3px 8px;"
            )
            self.unlock_badge.setVisible(True)
        else:
            self.unlock_badge.setVisible(False)

        type_str = " or ".join(types)
        self.recipe_body.setText(
            f"1. Champion Status: Beat the Pokémon League Champion first.\n"
            f"2. Party Slot 1 (Lead): Place {row['base_name']} (#{row['base_species_id']}) as your lead.\n"
            f"3. Full 6-Mon Party Type Match: All 6 party Pokémon (including lead) must have {type_str} as one of their types.\n"
            f"4. Trial Spawn (5% Wild Rate, Lv.100 Uncatchable): Encounter & defeat it in {row['map_name']} "
            f"(Map {row['map_group']},{row['map_num']}).\n"
            f"5. Unlimited Catchable Respawn: Catch infinite Lv.50 copies in Artisan Cave (24, 99) afterwards!"
        )

        ab_str = row.get("abilities") or "—"
        hab = row.get("hidden_ability") or ""
        ab_full = f"Ability: {ab_str}" + (f" · Hidden: {hab}" if hab and hab not in ("None", "-", "") else "")
        self.abilities_lbl.setText(ab_full)

        stat_vals = {
            "HP": row.get("hp"),
            "Atk": row.get("atk"),
            "Def": row.get("def"),
            "SpA": row.get("spa"),
            "SpD": row.get("spd"),
            "Spe": row.get("spe"),
            "BST": row.get("bst"),
        }
        for k, v in stat_vals.items():
            self._stat_labels[k].setText(str(v) if v is not None else "—")

    def _on_open_map(self) -> None:
        if self._selected:
            self.navigate_to_map.emit(int(self._selected["map_group"]), int(self._selected["map_num"]))

    def _on_open_pokedex(self) -> None:
        if self._selected:
            self.open_species_in_pokedex.emit(int(self._selected["base_species_id"]))
