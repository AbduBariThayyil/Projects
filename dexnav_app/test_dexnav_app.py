#!/usr/bin/env python3
"""Integration tests for the Modern Left-Icon-Rail DexNav App."""

import shutil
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
    party = parser.get_party_pokemon()
    assert len(party) >= 1
    assert "shiny" in party[0] and "radiant" in party[0]
    boxes = parser.get_box_pokemon()
    assert len(boxes) > 0


def test_modern_dexnav_icon_rail_and_tabs(qapp, tmp_path):
    tmp_sav = str(tmp_path / "dexnav_test.sav")
    shutil.copy2(DEFAULT_SAV_PATH, tmp_sav)

    win = DexNavCompanionApp(save_path=tmp_sav, db_path=DB_PATH)
    win.resize(1100, 760)
    win.show()
    qapp.processEvents()

    # 4 icon-only rail buttons (Pokédex, Map, Save Editor, Wiki)
    assert len(win.nav_buttons) == 4
    assert all(b.text() == "" for b in win.nav_buttons)

    # Pokédex tab: Legendary & Mega toggles work
    win.pokedex_view.set_filter_mode("legendaries")
    qapp.processEvents()
    assert len(win.pokedex_view.filtered_entries) > 0
    assert win.pokedex_view.legendary_card.isVisible()

    win.pokedex_view.set_status_mode("all")
    win.pokedex_view.set_filter_mode("megas")
    qapp.processEvents()
    assert len(win.pokedex_view.filtered_entries) > 0

    # Sticky floating card for Zapdos (Legendary) & Mega
    win.pokedex_view.set_filter_mode("legendaries")
    win.pokedex_view.jump_to_species(145)  # Zapdos
    qapp.processEvents()
    win.pokedex_view._pin_legendary_card()
    qapp.processEvents()
    assert "leg:145" in win.pokedex_view._sticky_cards
    z_card = win.pokedex_view._sticky_cards["leg:145"]
    assert z_card.isVisible()
    z_card.close()

    # Map tab: drawers hidden by default, pins off by default
    win.switch_tab(1)
    qapp.processEvents()
    assert win.stack.currentIndex() == 1
    assert not win.map_view.left_drawer.isVisible()
    assert not win.map_view.right_drawer.isVisible()
    assert not win.map_view.btn_toggle_pins.isChecked()

    # Save Editor tab: Shiny + Radiant checkboxes present
    win.switch_tab(2)
    qapp.processEvents()
    assert win.stack.currentIndex() == 2
    assert win.save_editor_view.p_shiny.isVisible()
    assert win.save_editor_view.p_radiant.isVisible()
    win.save_editor_view.subtabs.setCurrentIndex(2)  # PC Boxes
    qapp.processEvents()
    assert win.save_editor_view.b_shiny.isVisible()
    assert win.save_editor_view.b_radiant.isVisible()

    # Wiki tab: loads exported Discord guides
    win.switch_tab(3)
    qapp.processEvents()
    assert win.stack.currentIndex() == 3
    assert len(win.wiki_view.articles) > 0

    win.close()
