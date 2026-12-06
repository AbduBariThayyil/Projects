#!/usr/bin/env python3
"""Headless verification tests for Step 2: Rebuilt Modern Companion Shell & Pokédex Tracker."""

import os
import sys

import pytest
from PySide6.QtWidgets import QApplication

sys.path.insert(0, "/home/vibecoder/Projects")
import quetzal_companion
from quetzal_app.theme import APP_STYLESHEET


def test_step2_pokedex_app_loads_and_filters_accurately():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(APP_STYLESHEET)
    win = quetzal_companion.QuetzalCompanionApp()
    win.show()
    app.processEvents()

    dex = win.pokedex_view
    assert len(dex.all_nat_entries) == 1034
    assert len(dex.by_species_id) == 1528
    caught_n = len(win.snapshot.nat_caught)
    assert caught_n >= 394
    assert f"{caught_n}/1034" in win.telemetry_lbl.text()

    # Default mode is Missing (1034 - caught_n)
    assert dex.filter_mode == "missing"
    assert len(dex.filtered_entries) == 1034 - caught_n
    assert all(e["national_dex_num"] not in win.snapshot.nat_caught for e in dex.filtered_entries)

    # Check Gen 10 new starters (#1026 Browt, #1029 Pombon, #1032 Gecqua) under Caught
    dex.set_filter_mode("caught")
    assert len(dex.filtered_entries) == caught_n
    dex.jump_to_species(1520)
    assert dex.current_nat == 1026
    assert "Browt" in dex.mon_title_lbl.text()
    assert "Box 11" in dex.storage_lbl.text() or "PC" in dex.storage_lbl.text() or "Box" in dex.storage_lbl.text()
    assert "Browt 2" in " ".join(
        dex.evo_layout.itemAt(i).widget().text()
        for i in range(dex.evo_layout.count())
        if dex.evo_layout.itemAt(i).widget()
    )

    # Verify form switcher displays Galarian form for Articuno (#144)
    dex.jump_to_species(975)
    assert dex.current_nat == 144
    form_texts = [
        dex.forms_layout.itemAt(i).widget().text()
        for i in range(dex.forms_layout.count())
        if dex.forms_layout.itemAt(i).widget()
    ]
    assert any("Galarian" in t for t in form_texts)

    # Verify Wild Encounters table populates for Bulbasaur or wild species (#16 Pidgey)
    dex.jump_to_species(16)
    assert dex.enc_table.isVisible()
    assert dex.enc_table.rowCount() > 0

    win.close()
    app.processEvents()
