#!/usr/bin/env python3
"""
Pokémon Quetzal Companion App — Modern Clean Edition
Workspace modules:
  1. Pokédex Completion Tracker (1,034 NatDex / 1,528 Forms)
  2. Legendaries Completion Tracker (Step 3)
  3. 1-to-1 World Map, All Trainers & Boss Pokémon (Step 4)
"""

import os
import sqlite3
import sys
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from quetzal_app.legendaries_view import LegendariesTrackerView
from quetzal_app.pokedex_view import PokedexTrackerView
from quetzal_app.save_sync import SaveSnapshot, SaveSyncController
from quetzal_app.theme import APP_STYLESHEET, DB_PATH, DEFAULT_SAV_PATH


def _build_placeholder_page(title: str, subtitle: str) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setAlignment(Qt.AlignCenter)

    card = QFrame()
    card.setObjectName("PanelCard")
    card.setFixedWidth(520)
    card_layout = QVBoxLayout(card)
    card_layout.setContentsMargins(24, 24, 24, 24)
    card_layout.setSpacing(8)

    t_lbl = QLabel(title)
    t_lbl.setStyleSheet("font-size: 18px; font-weight: 700; color: #38bdf8;")
    s_lbl = QLabel(subtitle)
    s_lbl.setWordWrap(True)
    s_lbl.setStyleSheet("color: #94a3b8; font-size: 13px;")
    card_layout.addWidget(t_lbl)
    card_layout.addWidget(s_lbl)
    layout.addWidget(card)
    return page


class QuetzalCompanionApp(QMainWindow):
    """Main window hosting the three focused companion views."""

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

        self.setWindowTitle("Pokedex")
        icon_path = "/home/vibecoder/Projects/assets/quetzal_icon.png"
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.resize(1340, 860)
        self.setMinimumSize(1020, 680)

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
        header.setFixedHeight(60)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(16, 8, 16, 8)
        h_layout.setSpacing(12)

        brand = QLabel("Pokedex")
        brand.setStyleSheet("font-size: 17px; font-weight: 800; color: #f8fafc;")
        h_layout.addWidget(brand)

        # Navigation buttons
        self.nav_buttons = []
        nav_labels = [
            "Pokédex",
            "Legendaries",
            "1:1 Map && Bosses",
        ]
        for idx, text in enumerate(nav_labels):
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setFixedHeight(34)
            btn.clicked.connect(lambda _c, i=idx: self.switch_tab(i))
            self.nav_buttons.append(btn)
            h_layout.addWidget(btn)

        h_layout.addStretch()

        self.telemetry_lbl = QLabel("Loading save...")
        self.telemetry_lbl.setStyleSheet("color: #cbd5e1; font-size: 12px; font-weight: 600;")
        h_layout.addWidget(self.telemetry_lbl)

        self.sync_btn = QPushButton("↻ Sync Save")
        self.sync_btn.setFixedHeight(32)
        self.sync_btn.clicked.connect(lambda: self.sync_controller.refresh_now(force=True))
        h_layout.addWidget(self.sync_btn)

        root.addWidget(header)

        # ---- Page Stack ----
        self.stack = QStackedWidget()
        self.pokedex_view = PokedexTrackerView(db_path=self.db_path)
        self.pokedex_view.manual_catch_changed.connect(self._on_manual_catch)

        self.legendaries_view = LegendariesTrackerView(db_path=self.db_path)
        self.legendaries_view.manual_catch_changed.connect(self._on_manual_catch)
        self.legendaries_view.open_in_pokedex.connect(self._open_species_in_pokedex)

        self.map_page = _build_placeholder_page(
            "Step 4: 1-to-1 ROM Map, Trainers & Boss Pokémon",
            "Final rebuild step: authentic ROM-extracted 1:1 world map showing all normal & special trainers plus static/uncatchable Boss Pokémon locations.",
        )

        self.stack.addWidget(self.pokedex_view)
        self.stack.addWidget(self.legendaries_view)
        self.stack.addWidget(self.map_page)
        root.addWidget(self.stack, 1)

    def switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for idx, btn in enumerate(self.nav_buttons):
            btn.setChecked(idx == index)

    def _open_species_in_pokedex(self, species_id: int) -> None:
        self.switch_tab(0)
        self.pokedex_view.jump_to_species(species_id)

    def _on_snapshot_updated(self, snap: SaveSnapshot) -> None:
        self.snapshot = snap
        self._refresh_header_telemetry()
        self.pokedex_view.set_snapshot(snap)
        self.legendaries_view.set_snapshot(snap)

    def _refresh_header_telemetry(self) -> None:
        s = self.snapshot
        total_nat = len(self.pokedex_view.all_nat_entries) or 1034
        total_sp = len(self.pokedex_view.by_species_id) or 1528
        pct = (len(s.nat_caught) / total_nat * 100.0) if total_nat else 0.0
        self.telemetry_lbl.setText(
            f"Player: {s.player_name}  •  NatDex: {len(s.nat_caught)}/{total_nat} ({pct:.1f}%)  •  "
            f"Seen: {len(s.nat_seen)}  •  Forms: {len(s.caught_species)}/{total_sp}  •  "
            f"Party {s.party_count} / PC {s.box_count}"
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


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    win = QuetzalCompanionApp()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
