"""DexNav — Unified Search & Custom Checklists for 100% Completion."""

import sqlite3
from typing import Any, Dict, List, Optional, Set

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..dexnav_theme import (
    APP_STYLESHEET,
    DB_PATH,
    TYPE_COLORS,
    format_species_display_name,
    get_sprite_pixmap,
    style_type_pill,
)

from ..dexnav_save_sync import SaveSnapshot


class SearchListModel(QAbstractListModel):
    """Virtual list model for unified search results."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._items: List[Dict[str, Any]] = []
        self._caught_species: Set[int] = set()
        self._seen_species: Set[int] = set()
        self._shiny_species: Set[int] = set()
        self._radiant_species: Set[int] = set()

    def set_items(self, items: List[Dict[str, Any]]) -> None:
        self.beginResetModel()
        self._items = items
        self.endResetModel()

    def set_save_state(
        self,
        caught_species: Set[int],
        seen_species: Set[int],
        shiny_species: Set[int],
        radiant_species: Set[int],
    ) -> None:
        self._caught_species = set(caught_species)
        self._seen_species = set(seen_species)
        self._shiny_species = set(shiny_species)
        self._radiant_species = set(radiant_species)
        if self._items:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._items) - 1, 0))

    def item_at(self, row: int) -> Optional[Dict[str, Any]]:
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        it = self._items[index.row()]
        sid = int(it.get("species_id") or 0)
        caught = sid in self._caught_species
        seen = sid in self._seen_species
        shiny = sid in self._shiny_species
        radiant = sid in self._radiant_species

        if role == Qt.DisplayRole:
            icon = "✦" if radiant else ("✧" if shiny else ("●" if caught else ("○" if seen else "·")))
            name = it.get("display_name") or it.get("name") or f"#{sid}"
            return f"{icon} {name}  —  {it.get('subtitle', '')}"
        if role == Qt.ForegroundRole:
            if radiant:
                return QColor("#fde047")
            if shiny:
                return QColor("#f7b277")
            if caught:
                return QColor("#6ee7b7")
            if seen:
                return QColor("#93c5fd")
            return QColor("#64748b")
        if role == Qt.DecorationRole:
            return get_sprite_pixmap(sid, 0, 32)
        if role == Qt.UserRole:
            return it
        return None


class ChecklistModel(QAbstractListModel):
    """Virtual list model for custom checklists."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._items: List[Dict[str, Any]] = []

    def set_items(self, items: List[Dict[str, Any]]) -> None:
        self.beginResetModel()
        self._items = items
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        it = self._items[index.row()]
        if role == Qt.DisplayRole:
            return f"{'☑' if it.get('checked') else '☐'} {it['title']}"
        if role == Qt.ForegroundRole:
            return QColor("#f7b277") if it.get("checked") else QColor("#c9bfcf")
        if role == Qt.CheckStateRole:
            return Qt.Checked if it.get("checked") else Qt.Unchecked
        if role == Qt.UserRole:
            return it
        return None

    def setData(self, index: QModelIndex, value: Any, role: int = Qt.EditRole) -> bool:
        if role == Qt.CheckStateRole and index.isValid() and 0 <= index.row() < len(self._items):
            self._items[index.row()]["checked"] = value == Qt.Checked
            self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.ForegroundRole, Qt.CheckStateRole])
            return True
        return False

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        if index.isValid() and 0 <= index.row() < len(self._items):
            return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable
        return Qt.NoItemFlags


class SearchChecklistView(QWidget):
    """Unified Search across all data + Custom Checklists for 100% goals."""

    open_in_pokedex = Signal(int)
    open_on_map = Signal(str)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self._snapshot: Optional[SaveSnapshot] = None
        self._all_pokemon: List[Dict[str, Any]] = []
        self._all_trainers: List[Dict[str, Any]] = []
        self._all_items: List[Dict[str, Any]] = []
        self._all_moves: List[Dict[str, Any]] = []
        self._all_locations: List[Dict[str, Any]] = []
        self._checklists: List[Dict[str, Any]] = []
        self._current_checklist_id: Optional[int] = None

        self._load_data()
        self._build_ui()
        self._load_checklists()

    def _load_data(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        cur = conn.cursor()

        # Pokemon
        for row in cur.execute("SELECT id, name, hp, atk, def, spa, spd, spe, bst, type1, type2, national_dex_num, abilities, hidden_ability FROM pokemon ORDER BY id").fetchall():
            nat_dex = row[11] if row[11] else row[0]
            self._all_pokemon.append({
                "id": row[0],
                "name": row[1],
                "display_name": row[1],
                "nat_dex": nat_dex,
                "stats": (row[2], row[3], row[4], row[5], row[6], row[7]),
                "bst": row[8],
                "type1": row[9] or "",
                "type2": row[10] or "",
                "abilities": row[12] or "",
                "hidden_ability": row[13] or "",
                "subtitle": f"BST {row[8]} · {row[9]}/{row[10]} · #{nat_dex:04d}",
            })

        # Trainers
        for row in cur.execute("""
            SELECT trainer_id, name, class_name, region, location, is_special, has_mega, level_max, party_json
            FROM trainers_full ORDER BY is_special DESC, has_mega DESC, level_max DESC
        """).fetchall():
            party = []
            try:
                import json
                party = json.loads(row[8] or "[]")
            except:
                pass
            self._all_trainers.append({
                "id": row[0],
                "name": row[1],
                "class_name": row[2] or "",
                "region": row[3] or "",
                "location": row[4] or "",
                "is_special": bool(row[5]),
                "has_mega": bool(row[6]),
                "level_max": int(row[7] or 0),
                "party": party,
                "display_name": f"{row[2]} {row[1]}",
                "subtitle": f"{'★ ' if row[5] else ''}{'✦ ' if row[6] else ''}Lv.{row[7]} · {row[4]} · {len(party)} mon",
            })

        # Items
        for row in cur.execute("SELECT id, name FROM items ORDER BY name").fetchall():
            self._all_items.append({"id": row[0], "name": row[1], "display_name": row[1], "subtitle": f"Item ID {row[0]}"})

        # Moves
        for row in cur.execute("SELECT id, name, power, type, accuracy, pp, priority FROM moves ORDER BY name").fetchall():
            self._all_moves.append({
                "id": row[0], "name": row[1], "display_name": row[1],
                "power": row[2], "type": row[3], "acc": row[4], "pp": row[5], "pri": row[6],
                "subtitle": f"Pow {row[2] or '—'} · {row[3]} · Acc {row[4] or '—'} · PP {row[5]}",
            })

        # Locations (maps)
        for row in cur.execute("SELECT map_group, map_num, name, region, width, height FROM maps WHERE region = 'Hoenn' ORDER BY map_group, map_num").fetchall():
            self._all_locations.append({
                "map_group": row[0], "map_num": row[1], "name": row[2], "region": row[3],
                "width": row[4], "height": row[5],
                "display_name": f"{row[2]} ({row[0]},{row[1]})",
                "subtitle": f"{row[3]} · {row[4]}×{row[5]} tiles",
            })

        conn.close()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter)

        # ========== LEFT: SEARCH ==========
        left_panel = QFrame()
        left_panel.setObjectName("PanelCard")
        left_panel.setMinimumWidth(300)
        left_panel.setMaximumWidth(400)
        l_lay = QVBoxLayout(left_panel)
        l_lay.setContentsMargins(8, 8, 8, 8)
        l_lay.setSpacing(8)

        # Search header
        search_hdr = QHBoxLayout()
        search_hdr.addWidget(QLabel("🔍 Unified Search"))
        self.search_scope = QComboBox()
        self.search_scope.addItems(["All", "Pokémon", "Trainers", "Items", "Moves", "Locations"])
        self.search_scope.setCurrentIndex(0)
        self.search_scope.currentIndexChanged.connect(self._on_search)
        search_hdr.addWidget(self.search_scope)
        l_lay.addLayout(search_hdr)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search Pokémon, Trainers, Items, Moves, Locations...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search)
        l_lay.addWidget(self.search_input)

        # Quick filters
        filter_row = QHBoxLayout()
        self.filter_caught = QCheckBox("Caught")
        self.filter_caught.setChecked(False)
        self.filter_caught.toggled.connect(self._on_search)
        self.filter_shiny = QCheckBox("Shiny")
        self.filter_shiny.setChecked(False)
        self.filter_shiny.toggled.connect(self._on_search)
        self.filter_radiant = QCheckBox("Radiant")
        self.filter_radiant.setChecked(False)
        self.filter_radiant.toggled.connect(self._on_search)
        filter_row.addWidget(self.filter_caught)
        filter_row.addWidget(self.filter_shiny)
        filter_row.addWidget(self.filter_radiant)
        filter_row.addStretch()
        l_lay.addLayout(filter_row)

        # Results count
        self.results_lbl = QLabel("0 results")
        self.results_lbl.setStyleSheet("color: #a69eb8; font-size: 11px;")
        l_lay.addWidget(self.results_lbl)

        # Search results list
        self.search_model = SearchListModel(self)
        self.search_list = QListView()
        self.search_list.setModel(self.search_model)
        self.search_list.setUniformItemSizes(True)
        self.search_list.setSpacing(2)
        self.search_list.doubleClicked.connect(self._on_search_double_click)
        self.search_list.clicked.connect(self._on_search_clicked)
        l_lay.addWidget(self.search_list, 1)

        splitter.addWidget(left_panel)

        # ========== RIGHT: CHECKLISTS ==========
        right_panel = QFrame()
        right_panel.setObjectName("PanelCard")
        right_panel.setMinimumWidth(300)
        right_panel.setMaximumWidth(420)
        r_lay = QVBoxLayout(right_panel)
        r_lay.setContentsMargins(8, 8, 8, 8)
        r_lay.setSpacing(8)

        # Checklist header
        hdr_row = QHBoxLayout()
        hdr_row.addWidget(QLabel("✓ Custom Checklists"))
        self.checklist_combo = QComboBox()
        self.checklist_combo.currentIndexChanged.connect(self._on_checklist_selected)
        hdr_row.addWidget(self.checklist_combo, 1)
        r_lay.addLayout(hdr_row)

        # Checklist actions
        action_row = QHBoxLayout()
        self.btn_new_checklist = QPushButton("New")
        self.btn_new_checklist.clicked.connect(self._new_checklist)
        self.btn_rename_checklist = QPushButton("Rename")
        self.btn_rename_checklist.clicked.connect(self._rename_checklist)
        self.btn_delete_checklist = QPushButton("Delete")
        self.btn_delete_checklist.clicked.connect(self._delete_checklist)
        action_row.addWidget(self.btn_new_checklist)
        action_row.addWidget(self.btn_rename_checklist)
        action_row.addWidget(self.btn_delete_checklist)
        r_lay.addLayout(action_row)

        # Add item row
        add_row = QHBoxLayout()
        self.new_item_input = QLineEdit()
        self.new_item_input.setPlaceholderText("Add item to checklist...")
        self.new_item_input.returnPressed.connect(self._add_checklist_item)
        self.btn_add_item = QPushButton("+")
        self.btn_add_item.setFixedWidth(36)
        self.btn_add_item.clicked.connect(self._add_checklist_item)
        add_row.addWidget(self.new_item_input)
        add_row.addWidget(self.btn_add_item)
        r_lay.addLayout(add_row)

        # Quick-add buttons for common goals
        quick_row = QHBoxLayout()
        self.btn_add_legendary = QPushButton("Add Legendary")
        self.btn_add_legendary.clicked.connect(lambda: self._quick_add_category("legendary"))
        self.btn_add_mega = QPushButton("Add Mega")
        self.btn_add_mega.clicked.connect(lambda: self._quick_add_category("mega"))
        self.btn_add_shiny = QPushButton("Add Shiny Hunt")
        self.btn_add_shiny.clicked.connect(lambda: self._quick_add_category("shiny"))
        quick_row.addWidget(self.btn_add_legendary)
        quick_row.addWidget(self.btn_add_mega)
        quick_row.addWidget(self.btn_add_shiny)
        r_lay.addLayout(quick_row)

        # Checklist items list
        self.checklist_model = ChecklistModel(self)
        self.checklist_list = QListView()
        self.checklist_list.setModel(self.checklist_model)
        self.checklist_list.setUniformItemSizes(True)
        self.checklist_list.setSpacing(2)
        r_lay.addWidget(self.checklist_list, 1)

        # Progress bar
        self.checklist_progress = QLabel("0 / 0 (0%)")
        self.checklist_progress.setStyleSheet("color: #f7b277; font-weight: 700; font-size: 12px;")
        r_lay.addWidget(self.checklist_progress)

        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([380, 340])

    def _on_search(self) -> None:
        query = self.search_input.text().strip().lower()
        scope = self.search_scope.currentText().lower()
        filter_caught = self.filter_caught.isChecked()
        filter_shiny = self.filter_shiny.isChecked()
        filter_radiant = self.filter_radiant.isChecked()

        results: List[Dict[str, Any]] = []

        if scope in ("all", "pokémon"):
            for p in self._all_pokemon:
                sid = p["id"]
                if query and query not in p["name"].lower() and query not in str(sid) and query not in p.get("abilities", "").lower():
                    continue
                if filter_caught and sid not in (self._snapshot.caught_species if self._snapshot else set()):
                    continue
                if filter_shiny and sid not in (self._snapshot.shiny_species if self._snapshot else set()):
                    continue
                if filter_radiant and sid not in (self._snapshot.radiant_species if self._snapshot else set()):
                    continue
                results.append({**p, "entry_kind": "pokemon"})

        if scope in ("all", "trainers"):
            for t in self._all_trainers:
                if query and query not in t["name"].lower() and query not in t["class_name"].lower() and query not in t["location"].lower():
                    continue
                results.append({**t, "entry_kind": "trainer"})

        if scope in ("all", "items"):
            for i in self._all_items:
                if query and query not in i["name"].lower():
                    continue
                results.append({**i, "entry_kind": "item"})

        if scope in ("all", "moves"):
            for m in self._all_moves:
                if query and query not in m["name"].lower() and query not in m["type"].lower():
                    continue
                results.append({**m, "entry_kind": "move"})

        if scope in ("all", "locations"):
            for loc in self._all_locations:
                if query and query not in loc["name"].lower() and query not in f"{loc['map_group']},{loc['map_num']}":
                    continue
                results.append({**loc, "entry_kind": "location"})

        # Limit results
        results = results[:500]
        self.search_model.set_items(results)
        self.results_lbl.setText(f"{len(results)} results")

    def _on_search_clicked(self, index: QModelIndex) -> None:
        if not index.isValid():
            return
        it = self.search_model.item_at(index.row())
        if not it:
            return
        kind = it.get("entry_kind")
        if kind == "pokemon":
            self.open_in_pokedex.emit(it["id"])
        elif kind == "location":
            self.open_on_map.emit(it["name"])
        # Add more handlers as needed

    def _on_search_double_click(self, index: QModelIndex) -> None:
        self._on_search_clicked(index)

    # ========== CHECKLIST METHODS ==========
    def _load_checklists(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_checklists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS checklist_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    checklist_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    checked BOOLEAN DEFAULT 0,
                    kind TEXT,
                    target_id INTEGER,
                    FOREIGN KEY(checklist_id) REFERENCES user_checklists(id)
                )
            """)
            conn.commit()

            self._checklists = []
            for row in cur.execute("SELECT id, name FROM user_checklists ORDER BY created_at DESC").fetchall():
                self._checklists.append({"id": row[0], "name": row[1]})
        finally:
            conn.close()

        self.checklist_combo.clear()
        for cl in self._checklists:
            self.checklist_combo.addItem(cl["name"], cl["id"])
        if self._checklists:
            self.checklist_combo.setCurrentIndex(0)
            self._load_checklist_items(self._checklists[0]["id"])
        else:
            self._create_default_checklist()

    def _create_default_checklist(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO user_checklists (name) VALUES (?)", ("100% Completion",))
            cl_id = cur.lastrowid
            # Add some default items
            defaults = [
                ("Catch all 1034 NatDex Pokémon", "legendary", 0),
                ("Get all 99 Permanent Megas/Primals", "mega", 0),
                ("Shiny hunt your starter", "shiny", 0),
                ("Complete Artisan Cave (Mega Rayquaza)", "location", 0),
                ("Defeat all Frontier Brains", "trainer", 0),
            ]
            for title, kind, target in defaults:
                cur.execute(
                    "INSERT INTO checklist_items (checklist_id, title, kind, target_id) VALUES (?, ?, ?, ?)",
                    (cl_id, title, kind, target),
                )
            conn.commit()
            self._checklists.append({"id": cl_id, "name": "100% Completion"})
            self.checklist_combo.addItem("100% Completion", cl_id)
            self.checklist_combo.setCurrentIndex(0)
            self._load_checklist_items(cl_id)
        finally:
            conn.close()

    def _on_checklist_selected(self, idx: int) -> None:
        if idx >= 0 and idx < len(self._checklists):
            self._current_checklist_id = self._checklists[idx]["id"]
            self._load_checklist_items(self._current_checklist_id)

    def _load_checklist_items(self, cl_id: int) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()
        try:
            items = []
            for row in cur.execute("SELECT id, title, description, checked, kind, target_id FROM checklist_items WHERE checklist_id = ? ORDER BY id", (cl_id,)).fetchall():
                items.append({
                    "id": row[0],
                    "title": row[1],
                    "description": row[2] or "",
                    "checked": bool(row[3]),
                    "kind": row[4] or "",
                    "target_id": row[5] or 0,
                })
            self.checklist_model.set_items(items)
            self._update_checklist_progress()
        finally:
            conn.close()

    def _update_checklist_progress(self) -> None:
        items = self.checklist_model._items
        if not items:
            self.checklist_progress.setText("0 / 0 (0%)")
            return
        done = sum(1 for i in items if i.get("checked"))
        total = len(items)
        pct = (done / total * 100) if total else 0
        self.checklist_progress.setText(f"{done} / {total} ({pct:.0f}%)")

    def _new_checklist(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "New Checklist", "Checklist name:")
        if ok and name.strip():
            conn = sqlite3.connect(self.db_path, timeout=10.0)
            cur = conn.cursor()
            try:
                cur.execute("INSERT INTO user_checklists (name) VALUES (?)", (name.strip(),))
                cl_id = cur.lastrowid
                conn.commit()
                self._checklists.insert(0, {"id": cl_id, "name": name.strip()})
                self.checklist_combo.insertItem(0, name.strip(), cl_id)
                self.checklist_combo.setCurrentIndex(0)
                self._load_checklist_items(cl_id)
            finally:
                conn.close()

    def _rename_checklist(self) -> None:
        if self._current_checklist_id is None:
            return
        from PySide6.QtWidgets import QInputDialog
        current_name = next((c["name"] for c in self._checklists if c["id"] == self._current_checklist_id), "")
        name, ok = QInputDialog.getText(self, "Rename Checklist", "New name:", text=current_name)
        if ok and name.strip():
            conn = sqlite3.connect(self.db_path, timeout=10.0)
            cur = conn.cursor()
            try:
                cur.execute("UPDATE user_checklists SET name = ? WHERE id = ?", (name.strip(), self._current_checklist_id))
                conn.commit()
                for c in self._checklists:
                    if c["id"] == self._current_checklist_id:
                        c["name"] = name.strip()
                        break
                idx = self.checklist_combo.currentIndex()
                self.checklist_combo.setItemText(idx, name.strip())
            finally:
                conn.close()

    def _delete_checklist(self) -> None:
        if self._current_checklist_id is None or len(self._checklists) <= 1:
            return
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(self, "Delete Checklist", "Delete this checklist permanently?") != QMessageBox.Yes:
            return
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()
        try:
            cur.execute("DELETE FROM checklist_items WHERE checklist_id = ?", (self._current_checklist_id,))
            cur.execute("DELETE FROM user_checklists WHERE id = ?", (self._current_checklist_id,))
            conn.commit()
            self._checklists = [c for c in self._checklists if c["id"] != self._current_checklist_id]
            self.checklist_combo.removeItem(self.checklist_combo.currentIndex())
            if self._checklists:
                self.checklist_combo.setCurrentIndex(0)
                self._load_checklist_items(self._checklists[0]["id"])
            else:
                self._create_default_checklist()
        finally:
            conn.close()

    def _add_checklist_item(self) -> None:
        if self._current_checklist_id is None:
            return
        title = self.new_item_input.text().strip()
        if not title:
            return
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO checklist_items (checklist_id, title) VALUES (?, ?)",
                (self._current_checklist_id, title),
            )
            conn.commit()
            self._load_checklist_items(self._current_checklist_id)
            self.new_item_input.clear()
        finally:
            conn.close()

    def _quick_add_category(self, category: str) -> None:
        if self._current_checklist_id is None:
            return
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()
        try:
            if category == "legendary":
                # Add all uncaught legendaries
                legendary_species = set()
                for row in cur.execute("SELECT species_id FROM legendaries WHERE species_id IS NOT NULL").fetchall():
                    legendary_species.add(row[0])
                caught = self._snapshot.caught_species if self._snapshot else set()
                for sid in legendary_species:
                    if sid not in caught:
                        cur.execute(
                            "SELECT name FROM pokemon WHERE id = ?",
                            (sid,)
                        )
                        p = cur.fetchone()
                        if p:
                            cur.execute(
                                "INSERT INTO checklist_items (checklist_id, title, kind, target_id) VALUES (?, ?, ?, ?)",
                                (self._current_checklist_id, f"Catch {p[0]}", "legendary", sid),
                            )
            elif category == "mega":
                for row in cur.execute("SELECT species_id, display_name FROM permanent_megas ORDER BY idx").fetchall():
                    cur.execute(
                        "INSERT INTO checklist_items (checklist_id, title, kind, target_id) VALUES (?, ?, ?, ?)",
                        (self._current_checklist_id, f"Unlock {row[1]}", "mega", row[0]),
                    )
            elif category == "shiny":
                # Add shiny hunting goals
                shiny_goals = [
                    "Shiny Starter", "Shiny Rayquaza", "Shiny Kyogre", "Shiny Groudon",
                    "Shiny Latios/Latias", "Shiny Deoxys", "Shiny Mew", "Shiny Jirachi",
                ]
                for goal in shiny_goals:
                    cur.execute(
                        "INSERT INTO checklist_items (checklist_id, title, kind) VALUES (?, ?, ?)",
                        (self._current_checklist_id, goal, "shiny"),
                    )
            conn.commit()
            self._load_checklist_items(self._current_checklist_id)
        finally:
            conn.close()

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        self._snapshot = snapshot
        self.search_model.set_save_state(
            snapshot.caught_species,
            snapshot.seen_species,
            snapshot.shiny_species,
            snapshot.radiant_species,
        )
        self._on_search()
        self._update_checklist_progress()