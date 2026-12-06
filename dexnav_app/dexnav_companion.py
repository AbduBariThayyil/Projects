#!/usr/bin/env python3
"""
DexNav — Modern Linear-Style Pokémon Quetzal Companion
Left Vertical Icon Rail (zero header clutter, auto-syncing):
  0. Pokédex (NatDex + Legendaries + Megas (99) + Shiny/Radiant + Tabbed Inspector)
  1. Map (Decluttered 1:1 Hoenn & Interiors with collapsible drawers)
  2. Save Editor (Party, PC Boxes, Bag, Trainer & Flags, Shiny + Radiant)
"""

import os
import sqlite3
import sys
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QThread, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

if not __package__:
    _parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _parent not in sys.path:
        sys.path.insert(0, _parent)
    __package__ = "dexnav_app"

from .dexnav_app.pokedex_view import PokedexTrackerView
from .dexnav_save_sync import SaveSnapshot, SaveSyncController
from .dexnav_theme import APP_STYLESHEET, DB_PATH, DEFAULT_SAV_PATH


def _draw_vector_icon(kind: str, active: bool = False) -> QIcon:
    """Render crisp 22x22 vector icons for the Left Icon Rail."""
    icon = QIcon()
    for state_active, color_hex in ((False, "#9CA3AF"), (True, "#F7B277")):
        pm = QPixmap(24, 24)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        pen = QPen(QColor(color_hex), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)

        if kind == "pokedex":
            # Pokeball / Dex icon
            p.drawEllipse(QRectF(4, 4, 16, 16))
            p.drawLine(QPointF(4, 12), QPointF(9.5, 12))
            p.drawLine(QPointF(14.5, 12), QPointF(20, 12))
            p.drawEllipse(QRectF(9.5, 9.5, 5, 5))
        elif kind == "map":
            # Map pin / compass icon
            p.drawEllipse(QRectF(5, 4, 14, 14))
            p.drawEllipse(QRectF(9.5, 8.5, 5, 5))
            p.drawLine(QPointF(12, 18), QPointF(12, 21))
        elif kind == "save":
            # Sliders / Save Editor icon
            for y, x_knob in ((7, 9), (12, 16), (17, 11)):
                p.drawLine(QPointF(4, y), QPointF(20, y))
                p.setBrush(QColor(color_hex))
                p.drawEllipse(QRectF(x_knob - 2, y - 2, 4, 4))
                p.setBrush(Qt.NoBrush)
        elif kind == "wiki":
            # Open book / Wiki icon
            p.drawRoundedRect(QRectF(4, 5, 16, 14), 2, 2)
            p.drawLine(QPointF(12, 5), QPointF(12, 19))
            p.drawLine(QPointF(6.5, 9), QPointF(10, 9))
            p.drawLine(QPointF(6.5, 12.5), QPointF(10, 12.5))
            p.drawLine(QPointF(14, 9), QPointF(17.5, 9))
            p.drawLine(QPointF(14, 12.5), QPointF(17.5, 12.5))

        p.end()
        icon.addPixmap(pm, QIcon.Normal, QIcon.On if state_active else QIcon.Off)
    return icon


class _PrewarmThread(QThread):
    """Pre-import heavy tab modules off the UI thread after startup."""

    def run(self) -> None:
        try:
            from .dexnav_app import map_view as _mv  # noqa: F401
            from .dexnav_app import save_editor_view as _sv  # noqa: F401
        except Exception:
            pass


class DexNavCompanionApp(QMainWindow):
    """Main DexNav window with Left Vertical Icon Rail and zero top clutter."""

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
        self._map_view = None
        self._save_editor_view = None
        self._wiki_view = None

        self.setWindowTitle("DexNav")
        icon_path = "/home/vibecoder/Projects/dexnav_app/assets/dexnav_icon.png"
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.resize(1380, 880)
        self.setMinimumSize(680, 520)

        self._build_ui()
        self.sync_controller = SaveSyncController(save_path=save_path, db_path=db_path, parent=self)
        self.sync_controller.snapshot_updated.connect(self._on_snapshot_updated)
        self.sync_controller.refresh_now(force=True)
        self._prewarm_thread = _PrewarmThread(self)
        QTimer.singleShot(100, self._prewarm_thread.start)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Left Vertical Icon Rail ----
        rail = QFrame()
        rail.setObjectName("IconRail")
        rail.setFixedWidth(60)
        r_lay = QVBoxLayout(rail)
        r_lay.setContentsMargins(8, 12, 8, 12)
        r_lay.setSpacing(10)

        brand_lbl = QLabel("DN")
        brand_lbl.setAlignment(Qt.AlignCenter)
        brand_lbl.setFixedSize(42, 34)
        brand_lbl.setToolTip("DexNav — Quetzal 100% Completion")
        brand_lbl.setStyleSheet(
            "font-size: 13px; font-weight: 800; color: #F7B277; "
            "background-color: #151924; border: 1px solid #262C3E; border-radius: 9px;"
        )
        r_lay.addWidget(brand_lbl, 0, Qt.AlignHCenter)
        r_lay.addSpacing(6)

        self.nav_buttons = []
        nav_specs = [
            ("pokedex", "Pokédex (NatDex · Legendaries · Megas)"),
            ("map", "Map (Hoenn Overworld & Interiors)"),
            ("save", "Save Editor (Party · PC Boxes · Bag · Trainer)"),
            ("wiki", "Quetzal Wiki (Mechanics · Modes · Cheats · Legendaries · Trainers)"),
        ]
        for idx, (kind, tip) in enumerate(nav_specs):
            btn = QPushButton()
            btn.setObjectName("RailButton")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setFixedSize(42, 42)
            btn.setIcon(_draw_vector_icon(kind))
            btn.setIconSize(QSize(22, 22))
            btn.setToolTip(tip)
            btn.clicked.connect(lambda _c, i=idx: self.switch_tab(i))
            self.nav_buttons.append(btn)
            r_lay.addWidget(btn, 0, Qt.AlignHCenter)

        r_lay.addStretch(1)

        # Compact auto-sync progress badge at bottom of rail
        self.rail_pct_lbl = QLabel("—%")
        self.rail_pct_lbl.setAlignment(Qt.AlignCenter)
        self.rail_pct_lbl.setFixedSize(44, 28)
        self.rail_pct_lbl.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #34D399; "
            "background-color: #12151E; border: 1px solid #1F2433; border-radius: 7px;"
        )
        r_lay.addWidget(self.rail_pct_lbl, 0, Qt.AlignHCenter)

        root.addWidget(rail)

        # ---- Main Workspace Stack ----
        self.stack = QStackedWidget()

        self.pokedex_view = PokedexTrackerView(db_path=self.db_path)
        self.pokedex_view.manual_catch_changed.connect(self._on_manual_catch)
        self.pokedex_view.open_on_map.connect(self._open_location_on_map)
        self.pokedex_view.open_map_coords.connect(self._open_map_coords)

        self._map_placeholder = self._make_loading_placeholder(
            "Loading Hoenn Map...",
            "Preparing 1:1 tilesets, warp pins & encounter data",
        )
        self._save_placeholder = self._make_loading_placeholder(
            "Loading Save Editor...",
            "Reading party, PC boxes, bag pockets & trainer data",
        )
        self._wiki_placeholder = self._make_loading_placeholder(
            "Loading Quetzal Wiki...",
            "Indexing mechanics, game modes, cheats, trainers & legendaries",
        )

        self.stack.addWidget(self.pokedex_view)
        self.stack.addWidget(self._map_placeholder)
        self.stack.addWidget(self._save_placeholder)
        self.stack.addWidget(self._wiki_placeholder)
        root.addWidget(self.stack, 1)

    def _make_loading_placeholder(self, title: str, subtitle: str) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addStretch(1)
        card = QFrame()
        card.setObjectName("PanelCard")
        card.setFixedWidth(360)
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(24, 22, 24, 22)
        c_lay.setSpacing(10)
        t_lbl = QLabel(title)
        t_lbl.setAlignment(Qt.AlignCenter)
        t_lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #F7B277;")
        s_lbl = QLabel(subtitle)
        s_lbl.setAlignment(Qt.AlignCenter)
        s_lbl.setWordWrap(True)
        s_lbl.setStyleSheet("font-size: 12px; color: #9CA3AF;")
        bar = QProgressBar()
        bar.setRange(0, 0)
        bar.setTextVisible(False)
        bar.setFixedHeight(6)
        c_lay.addWidget(t_lbl)
        c_lay.addWidget(s_lbl)
        c_lay.addWidget(bar)
        lay.addWidget(card, 0, Qt.AlignHCenter)
        lay.addStretch(1)
        return page

    @property
    def map_view(self):
        if self._map_view is None:
            from .dexnav_app.map_view import MapTrainersBossesView
            self._map_view = MapTrainersBossesView(db_path=self.db_path)
            self._map_view.open_in_pokedex.connect(self._open_species_in_pokedex)
            self._map_view.set_snapshot(self.snapshot)
            was_current = self.stack.currentIndex() == 1
            self.stack.removeWidget(self._map_placeholder)
            self._map_placeholder.deleteLater()
            self.stack.insertWidget(1, self._map_view)
            if was_current:
                self.stack.setCurrentIndex(1)
        return self._map_view

    @property
    def save_editor_view(self):
        if self._save_editor_view is None:
            from .dexnav_app.save_editor_view import SaveEditorView
            self._save_editor_view = SaveEditorView(save_path=self.save_path, db_path=self.db_path)
            self._save_editor_view.save_written.connect(lambda: self.sync_controller.refresh_now(force=True))
            was_current = self.stack.currentIndex() == 2
            self.stack.removeWidget(self._save_placeholder)
            self._save_placeholder.deleteLater()
            self.stack.insertWidget(2, self._save_editor_view)
            if was_current:
                self.stack.setCurrentIndex(2)
        return self._save_editor_view

    @property
    def wiki_view(self):
        if self._wiki_view is None:
            from .dexnav_app.wiki_view import WikiView
            self._wiki_view = WikiView()
            was_current = self.stack.currentIndex() == 3
            self.stack.removeWidget(self._wiki_placeholder)
            self._wiki_placeholder.deleteLater()
            self.stack.insertWidget(3, self._wiki_view)
            if was_current:
                self.stack.setCurrentIndex(3)
        return self._wiki_view

    def switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for idx, btn in enumerate(self.nav_buttons):
            btn.setChecked(idx == index)
        if index == 1 and self._map_view is None:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QTimer.singleShot(20, lambda: self._finish_lazy_tab(1))
        elif index == 2 and self._save_editor_view is None:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QTimer.singleShot(20, lambda: self._finish_lazy_tab(2))
        elif index == 3 and self._wiki_view is None:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QTimer.singleShot(20, lambda: self._finish_lazy_tab(3))

    def closeEvent(self, event) -> None:
        if hasattr(self, "_prewarm_thread") and self._prewarm_thread.isRunning():
            self._prewarm_thread.wait(500)
        super().closeEvent(event)

    def _finish_lazy_tab(self, index: int) -> None:
        try:
            if index == 1 and self._map_view is None:
                _ = self.map_view
            elif index == 2 and self._save_editor_view is None:
                _ = self.save_editor_view
            elif index == 3 and self._wiki_view is None:
                _ = self.wiki_view
            if self.stack.currentIndex() == index:
                self.stack.setCurrentIndex(index)
        finally:
            QApplication.restoreOverrideCursor()

    def _open_species_in_pokedex(self, species_id: int) -> None:
        self.switch_tab(0)
        self.pokedex_view.jump_to_species(species_id)

    def _open_location_on_map(self, query_name: str) -> None:
        self.switch_tab(1)
        self.map_view.focus_location(query_name)

    def _open_map_coords(self, mg: int, mn: int) -> None:
        self.switch_tab(1)
        self.map_view.focus_location("", mg, mn)

    def _on_snapshot_updated(self, snap: SaveSnapshot) -> None:
        self.snapshot = snap
        self._refresh_rail_telemetry()
        self.pokedex_view.set_snapshot(snap)
        if self._map_view is not None:
            self._map_view.set_snapshot(snap)

    def _refresh_rail_telemetry(self) -> None:
        s = self.snapshot
        total_nat = len(self.pokedex_view.all_nat_entries) or 1034
        pct = (len(s.nat_caught) / total_nat * 100.0) if total_nat else 0.0
        self.rail_pct_lbl.setText(f"{pct:.0f}%")
        self.rail_pct_lbl.setToolTip(
            f"Auto-Sync Active ({s.synced_at})\n"
            f"Player: {s.player_name}\n"
            f"NatDex: {len(s.nat_caught)}/{total_nat} ({pct:.1f}%)\n"
            f"Shiny: {len(s.shiny_species)}  ·  Radiant: {len(s.radiant_species)}\n"
            f"Party: {s.party_count}  ·  PC: {s.box_count}"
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
        self._refresh_rail_telemetry()
        self.pokedex_view.set_snapshot(self.snapshot)
        if self._map_view is not None:
            self._map_view.set_snapshot(self.snapshot)


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    if not os.path.exists(DB_PATH):
        from .dexnav_database import build_database
        print("Building DexNav database...")
        build_database()

    win = DexNavCompanionApp()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
