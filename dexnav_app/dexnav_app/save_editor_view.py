#!/usr/bin/env python3
"""
DexNav SaveEditorView: Full Save Editor with Quetzal Shiny + Radiant support.
Sub-tabs: Party Editor | Bag & Items | PC Boxes | Trainer & Flags
"""

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from quetzal_save_editor import POCKET_NAMES, QuetzalSaveEditor
from quetzal_save_reader import NATURES

from ..dexnav_save_reader import DexNavSaveParser
from ..dexnav_theme import DB_PATH, DEFAULT_ROM_PATH, DEFAULT_SAV_PATH, get_sprite_pixmap


def _make_searchable_combo(items: List[tuple], include_none: bool = False, none_label: str = "(None)") -> QComboBox:
    combo = QComboBox()
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.NoInsert)
    combo.setMinimumWidth(140)
    if include_none:
        combo.addItem(none_label, 0)
    for item_id, name in items:
        combo.addItem(f"#{item_id} {name}", item_id)
    completer = combo.completer()
    if completer:
        completer.setFilterMode(Qt.MatchContains)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
    return combo


def _set_combo_by_data(combo: QComboBox, val: int) -> None:
    idx = combo.findData(val)
    if idx >= 0:
        combo.setCurrentIndex(idx)


class SaveEditorView(QWidget):
    """Comprehensive Save Editor UI for DexNav with Shiny + Radiant support."""

    save_written = Signal()

    def __init__(
        self,
        save_path: str = DEFAULT_SAV_PATH,
        db_path: str = DB_PATH,
        rom_path: str = DEFAULT_ROM_PATH,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.save_path = save_path
        self.db_path = db_path
        self.rom_path = rom_path
        self.editor = QuetzalSaveEditor(save_path, db_path, rom_path)
        self._catalogs = self.editor.get_db_catalogs()
        self._valid_bag_items = self.editor.get_all_valid_bag_items()
        self._party_cache: List[Dict[str, Any]] = []
        self._box_cache: Dict[tuple, Dict[str, Any]] = {}

        self._build_ui()
        self.refresh_from_disk()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        banner = QFrame()
        banner.setObjectName("PanelCard")
        banner.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        b_lay = QHBoxLayout(banner)
        b_lay.setContentsMargins(12, 8, 12, 8)
        warn_lbl = QLabel(
            "<b>Save Editor</b> · Auto-backups to <code>.sav.bak</code> · "
            "<span style='color:#F7B277;'>Reset ROM → Continue after saving (avoid Save States .ss0)</span>"
        )
        warn_lbl.setWordWrap(True)
        b_lay.addWidget(warn_lbl, 1)

        reload_btn = QPushButton("Reload")
        reload_btn.clicked.connect(self.refresh_from_disk)
        b_lay.addWidget(reload_btn)
        root.addWidget(banner)

        self.status_lbl = QLabel("Ready.")
        self.status_lbl.setStyleSheet("color: #34D399; font-weight: 600; font-size: 12px;")

        self.subtabs = QTabWidget()
        self.subtabs.addTab(self._build_party_tab(), "Party Editor")
        self.subtabs.addTab(self._build_bag_tab(), "Bag && Items")
        self.subtabs.addTab(self._build_box_tab(), "PC Boxes")
        self.subtabs.addTab(self._build_trainer_tab(), "Trainer && Flags")
        root.addWidget(self.subtabs, 1)
        root.addWidget(self.status_lbl)

    def _commit_save(self, message: str) -> None:
        chks = self.editor.save(create_backup=True)
        chk_str = ", ".join(f"S{sid}:0x{v:04x}" for sid, v in sorted(chks.items()))
        self.status_lbl.setText(f"Saved! {message} ({chk_str or 'no changes'})")
        self.refresh_from_disk()
        self.save_written.emit()

    def refresh_from_disk(self) -> None:
        self.editor.reload()
        self._load_party_list()
        self._load_bag_table()
        self._load_box_list()
        self._load_trainer_state()

    # ------------------------------------------------------------------
    # Tab 1: Party Editor
    # ------------------------------------------------------------------
    def _build_party_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        top_card = QFrame()
        top_card.setObjectName("PanelCard")
        top_lay = QHBoxLayout(top_card)
        top_lay.setContentsMargins(10, 8, 10, 8)
        top_lay.addWidget(QLabel("Slot:"))
        self.party_slot_combo = QComboBox()
        self.party_slot_combo.currentIndexChanged.connect(self._on_party_slot_changed)
        top_lay.addWidget(self.party_slot_combo, 1)

        btn_max_pp = QPushButton("Max Party PP (255)")
        btn_max_pp.clicked.connect(self._on_max_party_pp)
        top_lay.addWidget(btn_max_pp)

        btn_heal = QPushButton("Full Heal Party")
        btn_heal.clicked.connect(self._on_heal_party)
        top_lay.addWidget(btn_heal)
        lay.addWidget(top_card)

        form_card = QFrame()
        form_card.setObjectName("PanelCard")
        grid = QGridLayout(form_card)
        grid.setContentsMargins(12, 10, 12, 10)
        grid.setSpacing(8)

        self.party_sprite = QLabel()
        self.party_sprite.setFixedSize(64, 64)
        self.party_sprite.setAlignment(Qt.AlignCenter)
        grid.addWidget(self.party_sprite, 0, 0, 2, 1)

        self.p_species = _make_searchable_combo(self._catalogs["pokemon"])
        self.p_nick = QLineEdit()
        self.p_nick.setMaxLength(10)
        self.p_level = QSpinBox()
        self.p_level.setRange(1, 100)
        self.p_exp = QSpinBox()
        self.p_exp.setRange(0, 2000000)
        self.p_item = _make_searchable_combo(self._catalogs["items"], include_none=True)
        self.p_ability = QComboBox()
        self.p_ability.addItems(["Slot 0 (Primary)", "Slot 1 (Secondary)", "Slot 2 (Hidden)"])

        sr_row = QHBoxLayout()
        self.p_shiny = QCheckBox("Shiny ★")
        self.p_radiant = QCheckBox("Radiant ✦")
        sr_row.addWidget(self.p_shiny)
        sr_row.addWidget(self.p_radiant)

        grid.addWidget(QLabel("Species:"), 0, 1)
        grid.addWidget(self.p_species, 0, 2)
        grid.addWidget(QLabel("Nickname:"), 0, 3)
        grid.addWidget(self.p_nick, 0, 4)
        grid.addWidget(QLabel("Level:"), 1, 1)
        grid.addWidget(self.p_level, 1, 2)
        grid.addWidget(QLabel("EXP:"), 1, 3)
        grid.addWidget(self.p_exp, 1, 4)
        grid.addWidget(QLabel("Held Item:"), 2, 1)
        grid.addWidget(self.p_item, 2, 2)
        grid.addWidget(QLabel("Ability:"), 2, 3)
        grid.addWidget(self.p_ability, 2, 4)
        grid.addLayout(sr_row, 2, 0)

        self.p_cur_hp = QSpinBox()
        self.p_cur_hp.setRange(0, 65535)
        grid.addWidget(QLabel("Current HP:"), 3, 1)
        grid.addWidget(self.p_cur_hp, 3, 2)

        preset_lay = QHBoxLayout()
        btn_6x31 = QPushButton("6×31 IVs")
        btn_6x31.clicked.connect(lambda: [s.setValue(31) for s in self.p_ivs])
        btn_0iv = QPushButton("0 IVs (Lv.1 / 1 HP)")
        btn_0iv.clicked.connect(self._on_preset_weakest)
        preset_lay.addWidget(btn_6x31)
        preset_lay.addWidget(btn_0iv)
        grid.addLayout(preset_lay, 3, 3, 1, 2)
        lay.addWidget(form_card)

        stat_card = QFrame()
        stat_card.setObjectName("PanelCard")
        sg = QGridLayout(stat_card)
        sg.setContentsMargins(12, 10, 12, 10)
        stat_labels = ["HP", "Atk", "Def", "Spe", "SpA", "SpD"]
        sg.addWidget(QLabel("<b>Stat</b>"), 0, 0)
        sg.addWidget(QLabel("<b>Value</b>"), 0, 1)
        sg.addWidget(QLabel("<b>IV (0-31)</b>"), 0, 2)
        sg.addWidget(QLabel("<b>EV (0-252)</b>"), 0, 3)

        self.p_stats: List[QSpinBox] = []
        self.p_ivs: List[QSpinBox] = []
        self.p_evs: List[QSpinBox] = []
        for idx, name in enumerate(stat_labels):
            sg.addWidget(QLabel(name), idx + 1, 0)
            st = QSpinBox()
            st.setRange(1, 65535)
            iv = QSpinBox()
            iv.setRange(0, 31)
            ev = QSpinBox()
            ev.setRange(0, 252)
            self.p_stats.append(st)
            self.p_ivs.append(iv)
            self.p_evs.append(ev)
            sg.addWidget(st, idx + 1, 1)
            sg.addWidget(iv, idx + 1, 2)
            sg.addWidget(ev, idx + 1, 3)
        lay.addWidget(stat_card)

        mv_card = QFrame()
        mv_card.setObjectName("PanelCard")
        mg = QGridLayout(mv_card)
        mg.setContentsMargins(12, 10, 12, 10)
        mg.addWidget(QLabel("<b>Move Slot</b>"), 0, 0)
        mg.addWidget(QLabel("<b>Move</b>"), 0, 1)
        mg.addWidget(QLabel("<b>PP (0-255)</b>"), 0, 2)
        self.p_moves: List[QComboBox] = []
        self.p_pp: List[QSpinBox] = []
        for j in range(4):
            mg.addWidget(QLabel(f"Move {j + 1}"), j + 1, 0)
            mc = _make_searchable_combo(self._catalogs["moves"], include_none=True)
            pp = QSpinBox()
            pp.setRange(0, 255)
            self.p_moves.append(mc)
            self.p_pp.append(pp)
            mg.addWidget(mc, j + 1, 1)
            mg.addWidget(pp, j + 1, 2)
        lay.addWidget(mv_card)

        apply_btn = QPushButton("Apply Party Slot Changes")
        apply_btn.setStyleSheet("font-weight: 700; padding: 8px; background-color: #F7B277; color: #0B0D12;")
        apply_btn.clicked.connect(self._on_apply_party)
        lay.addWidget(apply_btn)
        lay.addStretch(1)

        scroll.setWidget(inner)
        return scroll

    def _load_party_list(self) -> None:
        cur_idx = max(0, self.party_slot_combo.currentIndex())
        self._party_cache = self.editor.get_party_detailed()
        self.party_slot_combo.blockSignals(True)
        self.party_slot_combo.clear()
        for mon in self._party_cache:
            self.party_slot_combo.addItem(
                f"Slot {mon['slot']}: {mon['nickname']} (#{mon['species_id']} Lv.{mon['level']})",
                mon["slot"],
            )
        if self._party_cache:
            self.party_slot_combo.setCurrentIndex(min(cur_idx, len(self._party_cache) - 1))
        self.party_slot_combo.blockSignals(False)
        self._on_party_slot_changed()

    def _on_party_slot_changed(self) -> None:
        idx = self.party_slot_combo.currentIndex()
        if idx < 0 or idx >= len(self._party_cache):
            return
        mon = self._party_cache[idx]
        pix = get_sprite_pixmap(mon["species_id"], 0, 56)
        if pix:
            self.party_sprite.setPixmap(pix)
        _set_combo_by_data(self.p_species, mon["species_id"])
        self.p_nick.setText(mon["nickname"])
        self.p_level.setValue(mon["level"])
        self.p_exp.setValue(mon["exp"])
        _set_combo_by_data(self.p_item, mon["item_id"])
        self.p_ability.setCurrentIndex(min(2, mon["ability_num"]))
        self.p_shiny.setChecked(bool(mon.get("shiny")))
        self.p_radiant.setChecked(bool(mon.get("radiant")))
        self.p_cur_hp.setValue(mon["current_hp"])
        for i in range(6):
            self.p_stats[i].setValue(mon["stats"][i])
            self.p_ivs[i].setValue(mon["ivs"][i])
            self.p_evs[i].setValue(mon["evs"][i])
        for j in range(4):
            _set_combo_by_data(self.p_moves[j], mon["moves_raw"][j])
            self.p_pp[j].setValue(mon["pp"][j])

    def _on_preset_weakest(self) -> None:
        self.p_level.setValue(1)
        self.p_exp.setValue(0)
        self.p_cur_hp.setValue(1)
        for i in range(6):
            self.p_ivs[i].setValue(0)
            self.p_evs[i].setValue(0)
            self.p_stats[i].setValue(1)

    def _on_apply_party(self) -> None:
        slot = self.party_slot_combo.currentData()
        if not slot:
            return
        self.editor.update_party_pokemon(
            slot,
            species_id=self.p_species.currentData(),
            nickname=self.p_nick.text(),
            level=self.p_level.value(),
            exp=self.p_exp.value(),
            current_hp=self.p_cur_hp.value(),
            stats=[s.value() for s in self.p_stats],
            ivs=[s.value() for s in self.p_ivs],
            evs=[s.value() for s in self.p_evs],
            moves=[c.currentData() or 0 for c in self.p_moves],
            pp=[s.value() for s in self.p_pp],
            item_id=self.p_item.currentData() or 0,
            ability_num=self.p_ability.currentIndex(),
            shiny=self.p_shiny.isChecked(),
            radiant=self.p_radiant.isChecked(),
        )
        self._commit_save(f"Updated Party Slot {slot}")

    def _on_max_party_pp(self) -> None:
        cnt = self.editor.max_party_pp(255)
        self._commit_save(f"Maxed PP (255) on {cnt} party moves")

    def _on_heal_party(self) -> None:
        cnt = self.editor.heal_party()
        self._commit_save(f"Healed {cnt} party Pokémon")

    # ------------------------------------------------------------------
    # Tab 2: Bag & Items
    # ------------------------------------------------------------------
    def _build_bag_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        pack_card = QFrame()
        pack_card.setObjectName("PanelCard")
        pack_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        pl = QHBoxLayout(pack_card)
        pl.setContentsMargins(10, 8, 10, 8)
        for label, cb in [
            ("9999 Sacred Ash", lambda: self._apply_pack([(54, 9999)], "Sacred Ash x9999")),
            ("999 Master Balls", lambda: self._apply_pack([(4, 999)], "Master Ball x999")),
            (
                "Max Medicine Pack",
                lambda: self._apply_pack(
                    [(32, 999), (34, 999), (54, 9999), (52, 999), (66, 999), (64, 999)],
                    "Max Medicine Pack",
                ),
            ),
        ]:
            btn = QPushButton(label)
            btn.clicked.connect(cb)
            pl.addWidget(btn)
        lay.addWidget(pack_card)

        add_card = QFrame()
        add_card.setObjectName("PanelCard")
        add_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        al = QHBoxLayout(add_card)
        al.setContentsMargins(10, 8, 10, 8)
        self.bag_add_combo = _make_searchable_combo(
            [(iid, f"{name} ({POCKET_NAMES.get(pk, pk)})") for iid, name, pk in self._valid_bag_items]
        )
        self.bag_add_qty = QSpinBox()
        self.bag_add_qty.setRange(1, 9999)
        self.bag_add_qty.setValue(999)
        btn_add = QPushButton("Add / Set Item")
        btn_add.clicked.connect(self._on_add_bag_item)
        al.addWidget(self.bag_add_combo, 1)
        al.addWidget(QLabel("Qty:"))
        al.addWidget(self.bag_add_qty)
        al.addWidget(btn_add)
        lay.addWidget(add_card)

        # Pocket Tabs (authentic Bag feel)
        self.bag_pocket_tabs = QTabBar()
        self.bag_pocket_tabs.setExpanding(False)
        self.bag_pocket_tabs.addTab("All")
        self.bag_pocket_tabs.setTabData(0, 0)
        for pid in (1, 2, 3, 4, 5, 6, 7):
            idx = self.bag_pocket_tabs.addTab(POCKET_NAMES.get(pid, f"Pocket {pid}"))
            self.bag_pocket_tabs.setTabData(idx, pid)
        self.bag_pocket_tabs.currentChanged.connect(lambda _i: self._load_bag_table())
        lay.addWidget(self.bag_pocket_tabs)

        self.bag_search = QLineEdit()
        self.bag_search.setPlaceholderText("Filter current pocket...")
        self.bag_search.textChanged.connect(self._load_bag_table)
        lay.addWidget(self.bag_search)

        self.bag_table = QTableWidget(0, 5)
        self.bag_table.setMinimumHeight(280)
        self.bag_table.verticalHeader().setDefaultSectionSize(42)
        self.bag_table.verticalHeader().setVisible(False)
        self.bag_table.setHorizontalHeaderLabels(["Pocket", "Item", "Qty", "Set", "Max"])
        hdr = self.bag_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        lay.addWidget(self.bag_table, 1)
        scroll.setWidget(w)
        return scroll

    def _load_bag_table(self) -> None:
        items = self.editor.list_bag_items()
        cur_tab = self.bag_pocket_tabs.currentIndex()
        pf = self.bag_pocket_tabs.tabData(cur_tab) if cur_tab >= 0 else 0
        q = self.bag_search.text().strip().lower()
        filtered = [
            it for it in items
            if (pf == 0 or it["pocket"] == pf) and (not q or q in it["name"].lower())
        ]
        self.bag_table.setRowCount(len(filtered))
        for row, it in enumerate(filtered):
            self.bag_table.setItem(row, 0, QTableWidgetItem(it["pocket_name"]))
            self.bag_table.setItem(row, 1, QTableWidgetItem(f"#{it['item_id']} {it['name']}"))

            spin = QSpinBox()
            spin.setRange(0, 9999)
            spin.setValue(it["qty"])
            spin.setMinimumWidth(96)
            spin.setMinimumHeight(30)
            self.bag_table.setCellWidget(row, 2, spin)

            btn_set = QPushButton("Set")
            btn_set.setMinimumWidth(52)
            btn_set.setMinimumHeight(30)
            btn_set.clicked.connect(lambda _=False, iid=it["item_id"], sp=spin: self._on_set_bag_qty(iid, sp.value()))
            self.bag_table.setCellWidget(row, 3, btn_set)

            btn_max = QPushButton("9999")
            btn_max.setMinimumWidth(58)
            btn_max.setMinimumHeight(30)
            btn_max.clicked.connect(lambda _=False, iid=it["item_id"]: self._on_set_bag_qty(iid, 9999))
            self.bag_table.setCellWidget(row, 4, btn_max)

    def _on_add_bag_item(self) -> None:
        iid = self.bag_add_combo.currentData()
        if not iid:
            return
        self.editor.set_bag_item(iid, self.bag_add_qty.value())
        self._commit_save(f"Set Item #{iid} x{self.bag_add_qty.value()}")

    def _on_set_bag_qty(self, item_id: int, qty: int) -> None:
        self.editor.set_bag_item(item_id, qty)
        self._commit_save(f"Updated Item #{item_id} -> x{qty}")

    def _apply_pack(self, pairs: List[tuple], label: str) -> None:
        for iid, qty in pairs:
            self.editor.set_bag_item(iid, qty)
        self._commit_save(f"Applied {label}")

    # ------------------------------------------------------------------
    # Tab 3: PC Box Editor (with Shiny + Radiant!)
    # ------------------------------------------------------------------
    def _build_box_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        sel_card = QFrame()
        sel_card.setObjectName("PanelCard")
        sl = QHBoxLayout(sel_card)
        sl.setContentsMargins(10, 8, 10, 8)
        self.box_num = QSpinBox()
        self.box_num.setRange(1, 45)
        self.box_slot = QSpinBox()
        self.box_slot.setRange(1, 30)
        self.box_num.valueChanged.connect(self._on_box_coord_changed)
        self.box_slot.valueChanged.connect(self._on_box_coord_changed)

        self.box_quick_combo = QComboBox()
        self.box_quick_combo.currentIndexChanged.connect(self._on_box_quick_selected)

        sl.addWidget(QLabel("Box:"))
        sl.addWidget(self.box_num)
        sl.addWidget(QLabel("Slot:"))
        sl.addWidget(self.box_slot)
        sl.addWidget(self.box_quick_combo, 1)
        lay.addWidget(sel_card)

        form_card = QFrame()
        form_card.setObjectName("PanelCard")
        fg = QGridLayout(form_card)
        fg.setContentsMargins(12, 10, 12, 10)
        fg.setSpacing(8)
        self.box_sprite = QLabel()
        self.box_sprite.setFixedSize(64, 64)
        self.box_sprite.setAlignment(Qt.AlignCenter)
        fg.addWidget(self.box_sprite, 0, 0, 2, 1)

        self.b_species = _make_searchable_combo(self._catalogs["pokemon"])
        self.b_species.currentIndexChanged.connect(self._update_box_sprite)
        self.b_nick = QLineEdit()
        self.b_nick.setMaxLength(10)
        self.b_exp = QSpinBox()
        self.b_exp.setRange(0, 1059860)
        self.b_item = _make_searchable_combo(self._catalogs["items"], include_none=True)
        self.b_nature = QComboBox()
        self.b_nature.addItems(NATURES)
        self.b_ability = QComboBox()
        self.b_ability.addItems(["Slot 0", "Slot 1", "Slot 2 (HA)"])
        self.b_shiny = QCheckBox("Shiny ★")
        self.b_radiant = QCheckBox("Radiant ✦")

        fg.addWidget(QLabel("Species:"), 0, 1)
        fg.addWidget(self.b_species, 0, 2)
        fg.addWidget(QLabel("Nickname:"), 0, 3)
        fg.addWidget(self.b_nick, 0, 4)
        fg.addWidget(QLabel("EXP:"), 1, 1)
        fg.addWidget(self.b_exp, 1, 2)
        fg.addWidget(QLabel("Held Item:"), 1, 3)
        fg.addWidget(self.b_item, 1, 4)
        fg.addWidget(QLabel("Nature:"), 2, 1)
        fg.addWidget(self.b_nature, 2, 2)
        fg.addWidget(QLabel("Ability:"), 2, 3)
        fg.addWidget(self.b_ability, 2, 4)

        b_sr_row = QHBoxLayout()
        b_sr_row.addWidget(self.b_shiny)
        b_sr_row.addWidget(self.b_radiant)
        fg.addLayout(b_sr_row, 2, 0)

        btn_b_6x31 = QPushButton("6×31 IVs")
        btn_b_6x31.clicked.connect(lambda: [s.setValue(31) for s in self.b_ivs])
        fg.addWidget(btn_b_6x31, 3, 1, 1, 4)
        lay.addWidget(form_card)

        iv_card = QFrame()
        iv_card.setObjectName("PanelCard")
        ig = QGridLayout(iv_card)
        ig.setContentsMargins(12, 10, 12, 10)
        stat_labels = ["HP", "Atk", "Def", "Spe", "SpA", "SpD"]
        self.b_ivs: List[QSpinBox] = []
        self.b_evs: List[QSpinBox] = []
        for idx, name in enumerate(stat_labels):
            ig.addWidget(QLabel(f"{name} IV/EV"), idx, 0)
            iv = QSpinBox()
            iv.setRange(0, 31)
            ev = QSpinBox()
            ev.setRange(0, 252)
            self.b_ivs.append(iv)
            self.b_evs.append(ev)
            ig.addWidget(iv, idx, 1)
            ig.addWidget(ev, idx, 2)

        self.b_moves: List[QComboBox] = []
        for j in range(4):
            ig.addWidget(QLabel(f"Move {j + 1}"), j, 3)
            mc = _make_searchable_combo(self._catalogs["moves"], include_none=True)
            self.b_moves.append(mc)
            ig.addWidget(mc, j, 4)
        lay.addWidget(iv_card)

        btn_row = QHBoxLayout()
        btn_save_box = QPushButton("Save / Create Box Slot")
        btn_save_box.setStyleSheet("font-weight: 700; padding: 8px; background-color: #F7B277; color: #0B0D12;")
        btn_save_box.clicked.connect(self._on_apply_box)
        btn_del_box = QPushButton("Delete Box Slot")
        btn_del_box.clicked.connect(self._on_delete_box)
        btn_row.addWidget(btn_save_box, 1)
        btn_row.addWidget(btn_del_box)
        lay.addLayout(btn_row)
        lay.addStretch(1)

        scroll.setWidget(inner)
        return scroll

    def _load_box_list(self) -> None:
        dn = DexNavSaveParser(self.save_path, self.db_path)
        dn.load()
        mons = dn.get_box_pokemon()
        self._box_cache = {(m["box"], m["slot"]): m for m in mons}
        self.box_quick_combo.blockSignals(True)
        self.box_quick_combo.clear()
        self.box_quick_combo.addItem("-- Jump to occupied slot --", None)
        for m in mons:
            tags = ("★" if m.get("shiny") else "") + ("✦" if m.get("radiant") else "")
            self.box_quick_combo.addItem(
                f"Box {m['box']:02d} Slot {m['slot']:02d}: {m['nickname']} (#{m['species_id']}) {tags}",
                (m["box"], m["slot"]),
            )
        self.box_quick_combo.blockSignals(False)
        self._on_box_coord_changed()

    def _on_box_quick_selected(self) -> None:
        coord = self.box_quick_combo.currentData()
        if not coord:
            return
        self.box_num.blockSignals(True)
        self.box_slot.blockSignals(True)
        self.box_num.setValue(coord[0])
        self.box_slot.setValue(coord[1])
        self.box_num.blockSignals(False)
        self.box_slot.blockSignals(False)
        self._on_box_coord_changed()

    def _on_box_coord_changed(self) -> None:
        coord = (self.box_num.value(), self.box_slot.value())
        m = self._box_cache.get(coord)
        if not m:
            self.box_sprite.clear()
            self.b_nick.clear()
            self.b_exp.setValue(0)
            self.b_shiny.setChecked(False)
            self.b_radiant.setChecked(False)
            return
        _set_combo_by_data(self.b_species, m["species_id"])
        self._update_box_sprite()
        self.b_nick.setText(m["nickname"])
        self.b_exp.setValue(m["exp"])
        _set_combo_by_data(self.b_item, m["item_id"])
        self.b_nature.setCurrentIndex(min(24, m["nature_id"]))
        self.b_ability.setCurrentIndex(min(2, m["ability_num"]))
        self.b_shiny.setChecked(bool(m.get("shiny")))
        self.b_radiant.setChecked(bool(m.get("radiant")))
        for i in range(6):
            self.b_ivs[i].setValue(m["ivs"][i])
            self.b_evs[i].setValue(m["evs"][i])
        moves = m["moves"] + [0] * (4 - len(m["moves"]))
        for j in range(4):
            _set_combo_by_data(self.b_moves[j], moves[j])

    def _update_box_sprite(self) -> None:
        sp = self.b_species.currentData() or 0
        if sp:
            pix = get_sprite_pixmap(sp, 0, 56)
            if pix:
                self.box_sprite.setPixmap(pix)
                return
        self.box_sprite.clear()

    def _on_apply_box(self) -> None:
        b, s = self.box_num.value(), self.box_slot.value()
        self.editor.update_box_pokemon(
            b,
            s,
            species_id=self.b_species.currentData(),
            nickname=self.b_nick.text() or None,
            exp=self.b_exp.value(),
            item_id=self.b_item.currentData() or 0,
            shiny=self.b_shiny.isChecked(),
            radiant=self.b_radiant.isChecked(),
            nature_id=self.b_nature.currentIndex(),
            ability_num=self.b_ability.currentIndex(),
            ivs=[x.value() for x in self.b_ivs],
            evs=[x.value() for x in self.b_evs],
            moves=[c.currentData() or 0 for c in self.b_moves],
        )
        self._commit_save(f"Saved PC Box {b} Slot {s}")

    def _on_delete_box(self) -> None:
        b, s = self.box_num.value(), self.box_slot.value()
        self.editor.delete_box_pokemon(b, s)
        self._commit_save(f"Cleared PC Box {b} Slot {s}")

    # ------------------------------------------------------------------
    # Tab 4: Trainer & Flags
    # ------------------------------------------------------------------
    def _build_trainer_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        tr_card = QFrame()
        tr_card.setObjectName("PanelCard")
        tr_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        tg = QGridLayout(tr_card)
        tg.setContentsMargins(12, 10, 12, 10)
        self.t_name = QLineEdit()
        self.t_name.setMaxLength(7)
        self.t_money = QSpinBox()
        self.t_money.setRange(0, 9999999)
        btn_max_money = QPushButton("Max (9,999,999)")
        btn_max_money.clicked.connect(lambda: self.t_money.setValue(9999999))
        btn_save_tr = QPushButton("Save Trainer Info")
        btn_save_tr.clicked.connect(self._on_save_trainer)

        tg.addWidget(QLabel("Player Name:"), 0, 0)
        tg.addWidget(self.t_name, 0, 1)
        tg.addWidget(QLabel("Money:"), 1, 0)
        tg.addWidget(self.t_money, 1, 1)
        tg.addWidget(btn_max_money, 1, 2)
        tg.addWidget(btn_save_tr, 2, 0, 1, 3)
        lay.addWidget(tr_card)

        cheat_card = QFrame()
        cheat_card.setObjectName("PanelCard")
        cheat_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        cl = QHBoxLayout(cheat_card)
        cl.setContentsMargins(12, 10, 12, 10)
        self.btn_unlock_megas = QPushButton("Unlock All 99 Permanent Megas")
        self.btn_unlock_megas.clicked.connect(self._on_unlock_megas)
        self.btn_complete_dex = QPushButton("Complete NatDex (Seen + Owned)")
        self.btn_complete_dex.clicked.connect(self._on_complete_dex)
        cl.addWidget(self.btn_unlock_megas)
        cl.addWidget(self.btn_complete_dex)
        lay.addWidget(cheat_card)

        resp_lbl = QLabel("<b>Static & Legendary Encounters (Respawn / Flag Manager)</b>")
        lay.addWidget(resp_lbl)

        self.statics_table = QTableWidget(0, 5)
        self.statics_table.setMinimumHeight(260)
        self.statics_table.verticalHeader().setDefaultSectionSize(38)
        self.statics_table.verticalHeader().setVisible(False)
        self.statics_table.setHorizontalHeaderLabels(["Pokémon", "Lv", "Map", "Status", "Action"])
        hdr = self.statics_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        lay.addWidget(self.statics_table, 1)
        scroll.setWidget(w)
        return scroll

    def _load_trainer_state(self) -> None:
        st = self.editor.get_trainer_state()
        self.t_name.setText(st["name"])
        self.t_money.setValue(min(9999999, max(0, st["money"])))
        self.btn_unlock_megas.setText(f"Unlock All 99 Permanent Megas ({st['megas_unlocked']}/99)")
        self.btn_complete_dex.setText(f"Complete NatDex ({st['dex_owned']} owned / {st['dex_seen']} seen)")

        statics = self.editor.get_respawnable_statics()
        self.statics_table.setRowCount(len(statics))
        for row, s in enumerate(statics):
            self.statics_table.setItem(row, 0, QTableWidgetItem(s["species_name"]))
            self.statics_table.setItem(row, 1, QTableWidgetItem(str(s["level"])))
            self.statics_table.setItem(row, 2, QTableWidgetItem(s["map_name"]))
            status_txt = "Hidden/Caught" if s["is_hidden"] else "Ready"
            self.statics_table.setItem(row, 3, QTableWidgetItem(status_txt))
            btn = QPushButton("Respawn" if s["is_hidden"] else "Hide")
            btn.clicked.connect(
                lambda _=False, fid=s["flag_id"], hidden=s["is_hidden"], nm=s["species_name"]: self._on_toggle_static(fid, not hidden, nm)
            )
            self.statics_table.setCellWidget(row, 4, btn)

    def _on_save_trainer(self) -> None:
        self.editor.set_trainer_name(self.t_name.text())
        self.editor.set_money(self.t_money.value())
        self._commit_save("Updated Trainer Name & Money")

    def _on_unlock_megas(self) -> None:
        self.editor.unlock_all_megas()
        self._commit_save("Unlocked all 99 Permanent Megas")

    def _on_complete_dex(self) -> None:
        reply = QMessageBox.question(
            self,
            "Complete National Pokédex",
            "Mark all National Pokédex species (1–1025) as Seen and Owned?",
        )
        if reply == QMessageBox.Yes:
            self.editor.complete_natdex()
            self._commit_save("Completed NatDex (1–1025)")

    def _on_toggle_static(self, flag_id: int, hide: bool, name: str) -> None:
        self.editor.set_flag(flag_id, hide)
        self._commit_save(f"{'Hid' if hide else 'Respawned'} {name} (flag 0x{flag_id:X})")
