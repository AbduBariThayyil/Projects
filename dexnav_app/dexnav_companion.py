#!/usr/bin/env python3
"""
DexNav — Complete Pokémon Quetzal Companion for 100% Game Completion
Workspace modules:
  1. Pokédex Completion Tracker (1,034 NatDex / 1,528 Forms) — shiny/radiant tracking
  2. Legendaries & Mythicals Tracker — prerequisites, PC readiness, encounter radar
  3. Permanent Megas & Primals Guide (99 ROM entries) — unlock recipes, Artisan Cave respawns
  4. 1:1 World Map — real 16x16 tilesets, clickable warps, live trainer/static pins
  5. Search & Checklist — unified search across all data, custom checklists
  6. Breeding Center — IV/EV calculator, egg move chains, shiny hunting odds
  7. Battle Sim — type effectiveness, damage calc, team builder
"""

import os
import sqlite3
import sys
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

if not __package__:
    _parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _parent not in sys.path:
        sys.path.insert(0, _parent)
    __package__ = "dexnav_app"

from .dexnav_save_reader import DexNavSaveParser
from .dexnav_save_sync import SaveSnapshot, SaveSyncController
from .dexnav_theme import APP_STYLESHEET, DB_PATH, DEFAULT_SAV_PATH

# Import views
from .dexnav_app.pokedex_view import PokedexTrackerView
from .dexnav_app.legendaries_view import LegendariesTrackerView
from .dexnav_app.megas_view import PermanentMegasView
from .dexnav_app.map_view import MapTrainersBossesView
from .dexnav_app.search_view import SearchChecklistView
from .dexnav_app.breeding_view import BreedingCenterView
from .dexnav_app.battle_view import BattleSimView


class DexNavCompanionApp(QMainWindow):
    """Main window hosting all DexNav companion views."""

    def __init__(
        self,
        save_path: str = DEFAULT_SAV_PATH,
        db_path: str = DB_PATH,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.save_path = save_path
        self.db_path = db_path
        self.snapshot = SaveSnapshot()

        self.setWindowTitle("DexNav — Quetzal 100% Completion")
        icon_path = "/home/vibecoder/Projects/dexnav_app/assets/dexnav_icon.png"
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.resize(1440, 920)
        self.setMinimumSize(720, 560)

        self._build_ui()
        self.sync_controller = SaveSyncController(save_path=save_path, db_path=db_path, parent=self)
        self.sync_controller.snapshot_updated.connect(self._on_snapshot_updated)
        self.sync_controller.refresh_now(force=True)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Top Bar ----
        header = QFrame()
        header.setObjectName("HeaderBar")
        header.setFixedHeight(56)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(12, 4, 12, 4)
        h_layout.setSpacing(8)

        brand = QLabel("DexNav")
        brand.setStyleSheet("font-size: 16px; font-weight: 800; color: #f8fafc; letter-spacing: 0.5px;")
        h_layout.addWidget(brand)

        # Navigation buttons
        self.nav_buttons = []
        nav_labels = [
            ("Pokédex", "Complete NatDex with shiny/radiant tracking"),
            ("Legendaries", "Mythicals, UBs, Paradox — prerequisites & encounter radar"),
            ("Megas (99)", "Permanent Megas/Primals — unlock recipes & Artisan Cave"),
            ("1:1 Map", "Real 16×16 tilesets — clickable warps & live pins"),
            ("Search ✓", "Unified search + custom checklists for 100% goals"),
            ("Breeding", "IV/EV calc, egg moves, shiny hunting odds"),
            ("Battle", "Type effectiveness, damage calc, team builder"),
        ]
        for idx, (text, tooltip) in enumerate(nav_labels):
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setFixedHeight(28)
            btn.setToolTip(tooltip)
            btn.setStyleSheet("padding: 2px 8px; font-size: 11px;")
            btn.clicked.connect(lambda _c, i=idx: self.switch_tab(i))
            self.nav_buttons.append(btn)
            h_layout.addWidget(btn)

        h_layout.addStretch(1)

        # Telemetry
        self.telemetry_lbl = QLabel("Loading save...")
        self.telemetry_lbl.setStyleSheet("color: #cbd5e1; font-size: 11px; font-weight: 600;")
        self.telemetry_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        h_layout.addWidget(self.telemetry_lbl, 1)

        self.sync_btn = QPushButton("↻ Sync")
        self.sync_btn.setFixedHeight(26)
        self.sync_btn.setStyleSheet("padding: 2px 8px; font-size: 11px;")
        self.sync_btn.clicked.connect(lambda: self.sync_controller.refresh_now(force=True))
        h_layout.addWidget(self.sync_btn)

        root.addWidget(header)

        # ---- Page Stack ----
        self.stack = QStackedWidget()

        # Tab 0: Pokédex
        self.pokedex_view = PokedexTrackerView(db_path=self.db_path)
        self.pokedex_view.manual_catch_changed.connect(self._on_manual_catch)

        # Tab 1: Legendaries
        self.legendaries_view = LegendariesTrackerView(db_path=self.db_path)
        self.legendaries_view.manual_catch_changed.connect(self._on_manual_catch)
        self.legendaries_view.open_in_pokedex.connect(self._open_species_in_pokedex)
        self.legendaries_view.open_on_map.connect(self._open_location_on_map)

        # Tab 2: Megas
        self.megas_view = PermanentMegasView(db_path=self.db_path)
        self.megas_view.open_species_in_pokedex.connect(self._open_species_in_pokedex)
        self.megas_view.navigate_to_map.connect(self._open_map_coords)

        # Tab 3: 1:1 Map
        self.map_view = MapTrainersBossesView(db_path=self.db_path)
        self.map_view.open_in_pokedex.connect(self._open_species_in_pokedex)

        # Tab 4: Search & Checklist
        self.search_view = SearchChecklistView(db_path=self.db_path)
        self.search_view.open_in_pokedex.connect(self._open_species_in_pokedex)
        self.search_view.open_on_map.connect(self._open_location_on_map)

        # Tab 5: Breeding Center
        self.breeding_view = BreedingCenterView(db_path=self.db_path)

        # Tab 6: Battle Sim
        self.battle_view = BattleSimView(db_path=self.db_path)

        for view in (
            self.pokedex_view,
            self.legendaries_view,
            self.megas_view,
            self.map_view,
            self.search_view,
            self.breeding_view,
            self.battle_view,
        ):
            self.stack.addWidget(view)

        root.addWidget(self.stack, 1)

    def switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for idx, btn in enumerate(self.nav_buttons):
            btn.setChecked(idx == index)

    def _open_species_in_pokedex(self, species_id: int) -> None:
        self.switch_tab(0)
        self.pokedex_view.jump_to_species(species_id)

    def _open_location_on_map(self, query_name: str) -> None:
        self.switch_tab(3)
        self.map_view.focus_location(query_name)

    def _open_map_coords(self, mg: int, mn: int) -> None:
        self.switch_tab(3)
        self.map_view.focus_location("", mg, mn)

    def _on_snapshot_updated(self, snap: SaveSnapshot) -> None:
        self.snapshot = snap
        self._refresh_header_telemetry()
        self.pokedex_view.set_snapshot(snap)
        self.legendaries_view.set_snapshot(snap)
        self.megas_view.update_save_snapshot(snap)
        self.map_view.set_snapshot(snap)
        self.search_view.set_snapshot(snap)

    def _refresh_header_telemetry(self) -> None:
        s = self.snapshot
        total_nat = len(self.pokedex_view.all_nat_entries) or 1034
        total_sp = len(self.pokedex_view.by_species_id) or 1528
        pct = (len(s.nat_caught) / total_nat * 100.0) if total_nat else 0.0
        rad_pct = (len(s.radiant_species) / total_sp * 100.0) if total_sp else 0.0
        shiny_count = len(s.shiny_species)

        self.telemetry_lbl.setText(
            f"Player: {s.player_name}  •  NatDex: {len(s.nat_caught)}/{total_nat} ({pct:.1f}%)  •  "
            f"Shiny: {shiny_count}  •  Radiant: {len(s.radiant_species)}/{total_sp} ({rad_pct:.1f}%)  •  "
            f"Seen: {len(s.nat_seen)}  •  Party {s.party_count} / PC {s.box_count}"
        )

    def _on_manual_catch(self, nat_dex: int, mark_caught: bool) -> None:
        forms = self.pokedex_view.nat_to_forms.get(nat_dex, [])
        sp_ids = [f["id"] for f in forms]
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()

        if mark_caught:
            self.snapshot.nat_caught.add(nat_dex)
            self.snapshot.nat_seen.add(nat_dex)
            self.snapshot.caught_species.update(sp_ids)
            for f in forms:
                cur.execute(
                    "INSERT OR REPLACE INTO caught_pokemon (species_id, species_name) VALUES (?, ?)",
                    (f["id"], f["name"]),
                )
                cur.execute(
                    "INSERT OR REPLACE INTO user_pokedex (species_id, caught, seen) VALUES (?, 1, 1)",
                    (f["id"],),
                )
        else:
            self.snapshot.nat_caught.discard(nat_dex)
            for f in forms:
                self.snapshot.caught_species.discard(f["id"])
                cur.execute("DELETE FROM caught_pokemon WHERE species_id = ?", (f["id"],))
                cur.execute("UPDATE user_pokedex SET caught = 0 WHERE species_id = ?", (f["id"],))

        conn.commit()
        conn.close()
        self._refresh_header_telemetry()
        self.pokedex_view.set_snapshot(self.snapshot)
        self.legendaries_view.set_snapshot(self.snapshot)
        self.megas_view.update_save_snapshot(self.snapshot)
        self.map_view.set_snapshot(self.snapshot)
        self.search_view.set_snapshot(self.snapshot)


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    # Initialize database on first run
    if not os.path.exists(DB_PATH):
        from .dexnav_database import build_database
        print("Building DexNav database...")
        build_database()

    win = DexNavCompanionApp()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())