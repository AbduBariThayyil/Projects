"""Searchable & sortable PC Box & Party Explorer with Shiny, High-IV, and Nature filters."""

import sqlite3
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from quetzal_save_reader import NATURES
from .save_sync import SaveSnapshot
from .theme import DB_PATH, format_species_display_name, get_sprite_pixmap


class PCBoxExplorerView(QWidget):
    """Unified grid browser across Party + PC Boxes with Shiny/IV/Nature/Box filtering."""

    open_in_pokedex = Signal(int)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self._snapshot = SaveSnapshot()
        self._species_meta: Dict[int, Dict[str, Any]] = {}
        self._all_mons: List[Dict[str, Any]] = []
        self._filtered_mons: List[Dict[str, Any]] = []

        self._load_species_meta()
        self._build_ui()

    def _load_species_meta(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        rows = conn.execute(
            "SELECT id, name, national_dex_num, type1, type2 FROM pokemon"
        ).fetchall()
        conn.close()
        for pid, nm, nat, t1, t2 in rows:
            self._species_meta[int(pid)] = {
                "name": nm,
                "disp": format_species_display_name(int(pid), nm),
                "nat": int(nat or pid),
                "type1": t1 or "Normal",
                "type2": t2 or t1 or "Normal",
            }

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        bar = QFrame()
        bar.setObjectName("PanelCard")
        bar_lay = QVBoxLayout(bar)
        bar_lay.setContentsMargins(12, 10, 12, 10)
        bar_lay.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search Species, Nickname, Held Item, Ability, or Move...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filters)
        row1.addWidget(self.search_input, 2)

        self.chk_shiny = QCheckBox("★ Shiny")
        self.chk_shiny.toggled.connect(self._apply_filters)
        self.chk_high_iv = QCheckBox("5–6×31 IV")
        self.chk_high_iv.toggled.connect(self._apply_filters)
        self.chk_party_only = QCheckBox("Party Only")
        self.chk_party_only.toggled.connect(self._apply_filters)
        row1.addWidget(self.chk_shiny)
        row1.addWidget(self.chk_high_iv)
        row1.addWidget(self.chk_party_only)

        self.nature_combo = QComboBox()
        self.nature_combo.addItem("All Natures")
        for nat in NATURES:
            self.nature_combo.addItem(nat)
        self.nature_combo.currentTextChanged.connect(self._apply_filters)
        row1.addWidget(self.nature_combo)

        self.sort_combo = QComboBox()
        self.sort_combo.addItem("Sort: Storage Order", "loc")
        self.sort_combo.addItem("Sort: IV Total (High→Low)", "iv_desc")
        self.sort_combo.addItem("Sort: Level (High→Low)", "lv_desc")
        self.sort_combo.addItem("Sort: Shiny First", "shiny")
        self.sort_combo.addItem("Sort: Name (A→Z)", "name")
        self.sort_combo.currentIndexChanged.connect(self._apply_filters)
        row1.addWidget(self.sort_combo)

        bar_lay.addLayout(row1)

        row2 = QHBoxLayout()
        self.summary_lbl = QLabel("0 Pokémon in Storage")
        self.summary_lbl.setStyleSheet("font-size: 12px; color: #9ea6c2; font-weight: 600;")
        self.btn_open_dex = QPushButton("Open Selected in Pokédex ↗")
        self.btn_open_dex.setStyleSheet("padding: 4px 10px; font-size: 12px;")
        self.btn_open_dex.clicked.connect(self._open_selected)
        row2.addWidget(self.summary_lbl, 1)
        row2.addWidget(self.btn_open_dex, 0)
        bar_lay.addLayout(row2)

        root.addWidget(bar)

        card = QFrame()
        card.setObjectName("PanelCard")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(8, 8, 8, 8)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Pokémon", "Location", "Lv", "Nature", "Ability", "Item", "IVs (H/A/D/S/SA/SD)", "IV Sum", "Moves"
        ])
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(8, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.cellDoubleClicked.connect(lambda _r, _c: self._open_selected())
        c_lay.addWidget(self.table, 1)

        root.addWidget(card, 1)

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        self._snapshot = snapshot
        mons: List[Dict[str, Any]] = []
        for sid, insts in snapshot.held_instances.items():
            meta = self._species_meta.get(sid, {"name": f"#{sid}", "disp": f"#{sid}", "nat": sid})
            for ins in insts:
                ivs = list(ins.get("ivs") or [0] * 6)
                perf_cnt = sum(1 for v in ivs if v == 31)
                mons.append({
                    **ins,
                    "disp_name": meta["disp"],
                    "nat_dex": meta["nat"],
                    "iv_sum": sum(ivs),
                    "perf_ivs": perf_cnt,
                })
        self._all_mons = mons
        self._apply_filters()

    def _apply_filters(self) -> None:
        q = self.search_input.text().strip().lower()
        shiny_only = self.chk_shiny.isChecked()
        high_iv = self.chk_high_iv.isChecked()
        party_only = self.chk_party_only.isChecked()
        nat_sel = self.nature_combo.currentText()

        out: List[Dict[str, Any]] = []
        for m in self._all_mons:
            if shiny_only and not m.get("shiny"):
                continue
            if high_iv and m.get("perf_ivs", 0) < 5:
                continue
            if party_only and not m.get("is_party"):
                continue
            if nat_sel != "All Natures" and m.get("nature") != nat_sel:
                continue
            if q:
                hay = (
                    f"{m['disp_name']} {m.get('nickname', '')} {m['loc']} "
                    f"{m.get('item', '')} {m.get('ability', '')} {' '.join(m.get('moves', []))}"
                ).lower()
                if q not in hay:
                    continue
            out.append(m)

        skey = self.sort_combo.currentData()
        if skey == "iv_desc":
            out.sort(key=lambda m: (-m["iv_sum"], -m["perf_ivs"], m["disp_name"]))
        elif skey == "lv_desc":
            out.sort(key=lambda m: (-int(m.get("level") or 0), -m["iv_sum"], m["disp_name"]))
        elif skey == "shiny":
            out.sort(key=lambda m: (0 if m.get("shiny") else 1, -m["iv_sum"], m["disp_name"]))
        elif skey == "name":
            out.sort(key=lambda m: (m["disp_name"], -m["iv_sum"]))
        else:
            out.sort(key=lambda m: (0 if m.get("is_party") else 1, m["loc"]))

        self._filtered_mons = out
        shiny_cnt = sum(1 for m in out if m.get("shiny"))
        perf_cnt = sum(1 for m in out if m.get("perf_ivs", 0) >= 5)
        self.summary_lbl.setText(
            f"Showing {len(out)} / {len(self._all_mons)} Pokémon  •  ★ {shiny_cnt} Shiny  •  {perf_cnt} with 5–6×31 IVs"
        )
        self._populate_table(out[:450])

    def _populate_table(self, rows: List[Dict[str, Any]]) -> None:
        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(rows))
        for r_idx, m in enumerate(rows):
            star = "★ " if m.get("shiny") else ""
            nick = m.get("nickname") or ""
            label = f"{star}{m['disp_name']}" + (f" ({nick})" if nick and nick.lower() != m["disp_name"].lower() else "")
            it_name = QTableWidgetItem(label)
            pm = get_sprite_pixmap(m["species_id"], m.get("nat_dex", 0), size=24)
            if pm is not None:
                it_name.setIcon(pm)
            if m.get("shiny"):
                it_name.setForeground(QColor("#fde047"))
            self.table.setItem(r_idx, 0, it_name)
            self.table.setItem(r_idx, 1, QTableWidgetItem(m["loc"]))
            self.table.setItem(r_idx, 2, QTableWidgetItem(str(m.get("level", "?"))))
            self.table.setItem(r_idx, 3, QTableWidgetItem(m.get("nature", "Hardy")))
            self.table.setItem(r_idx, 4, QTableWidgetItem(m.get("ability", "—")))
            self.table.setItem(r_idx, 5, QTableWidgetItem(m.get("item", "None")))
            ivs_str = "/".join(str(v) for v in (m.get("ivs") or [0] * 6))
            it_ivs = QTableWidgetItem(ivs_str)
            if m.get("perf_ivs", 0) >= 5:
                it_ivs.setForeground(QColor("#6ee7b7"))
            self.table.setItem(r_idx, 6, it_ivs)
            self.table.setItem(r_idx, 7, QTableWidgetItem(f"{m['iv_sum']}/186"))
            self.table.setItem(r_idx, 8, QTableWidgetItem(", ".join(m.get("moves") or [])))
        self.table.setUpdatesEnabled(True)

    def _open_selected(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self._filtered_mons):
            self.open_in_pokedex.emit(int(self._filtered_mons[row]["species_id"]))
