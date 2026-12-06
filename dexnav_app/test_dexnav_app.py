#!/usr/bin/env python3
"""Smoke & integration tests for the 7-tab DexNav Companion App."""

import pytest
from PySide6.QtWidgets import QApplication

from dexnav_app.dexnav_companion import DexNavCompanionApp
from dexnav_app.dexnav_save_reader import DexNavSaveParser
from dexnav_app.dexnav_theme import APP_STYLESHEET, DB_PATH, DEFAULT_SAV_PATH


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    return app


def test_dexnav_save_parser():
    parser = DexNavSaveParser(DEFAULT_SAV_PATH, DB_PATH)
    parser.load()
    assert len(parser.sector_map) == 16
    info = parser.get_player_info()
    assert info["name"] != "Unknown"
    assert len(parser.get_pokedex_bitfield_natdex()) > 0
    party = parser.get_party_pokemon()
    assert len(party) >= 1
    assert any(m.get("shiny") and m.get("radiant") for m in party)


def test_dexnav_all_seven_tabs(qapp):
    win = DexNavCompanionApp()
    win.resize(1100, 760)
    win.show()
    qapp.processEvents()

    titles = [b.text() for b in win.nav_buttons]
    assert titles == ["Pokédex", "Legendaries", "Megas (99)", "1:1 Map", "Search ✓", "Breeding", "Battle"]

    for i in range(7):
        win.switch_tab(i)
        qapp.processEvents()
        assert win.stack.currentIndex() == i

    assert "NatDex:" in win.telemetry_lbl.text()
    assert "Radiant:" in win.telemetry_lbl.text()
    win.close()
