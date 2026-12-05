#!/usr/bin/env python3
"""Headless verification tests for Step 3: Legendaries Completion Tracker."""

import sys

from PySide6.QtWidgets import QApplication, QLabel

sys.path.insert(0, "/home/vibecoder/Projects")
import quetzal_companion
from quetzal_app.theme import APP_STYLESHEET


def test_step3_legendaries_tracker_loads_and_matches_pc_readiness():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(APP_STYLESHEET)
    win = quetzal_companion.QuetzalCompanionApp()
    win.show()
    win.switch_tab(1)
    app.processEvents()

    leg = win.legendaries_view
    assert len(leg.all_legendaries) == 114
    assert leg.filter_mode == "missing"
    expected_missing = sum(1 for d in leg.all_legendaries if d["national_dex_num"] not in win.snapshot.nat_caught)
    assert len(leg.filtered_legendaries) == expected_missing
    assert f"{expected_missing} unique National Dex left" in leg.list_summary_lbl.text()

    # Verify Gen 1 & Gen 2 marked complete in generation dropdown
    gen_items = [leg.gen_combo.itemText(i) for i in range(leg.gen_combo.count())]
    assert any("Gen 1 · Kanto (8/8 ✓)" in t for t in gen_items)
    assert any("Gen 2 · Johto (6/6 ✓)" in t for t in gen_items)

    # Check All mode Uxie (caught or missing) shows safe Psychic picks and flags Lv.100/Box 45 Gardevoir as protected
    leg.set_filter_mode("all")
    uxie_row = next(i for i, d in enumerate(leg.filtered_legendaries) if d["name"] == "Uxie")
    leg.list_view.setCurrentIndex(leg.list_model.index(uxie_row, 0))
    app.processEvents()
    assert "Uxie" in leg.title_lbl.text()
    assert "Route 120" in leg.prereq_full_lbl.text()
    # Check compact PC matches
    assert leg.pc_count_lbl.text().startswith(("1", "2", "3", "4", "5", "6", "7", "8", "9"))
    # Check protected pick appears in PC matches
    pc_container = leg.pc_matches_container
    pc_text = ""
    for i in range(pc_container.layout().count()):
        w = pc_container.layout().itemAt(i).widget()
        if w and hasattr(w, 'children'):
            for child in w.findChildren(QLabel):
                pc_text += child.text() + " "
    assert "Gardevoir" in pc_text and ("Lv.100" in pc_text or "Box 45" in pc_text)

    # Check Paradox Legendary (Koraidon) & Enamorus are in missing list with full metadata
    leg.set_filter_mode("missing")
    missing_names = {d["name"] for d in leg.filtered_legendaries}
    for req_name in [
        "Koraidon", "Miraidon", "Walking Wake", "Iron Leaves",
        "Gouging Fire", "Raging Bolt", "Iron Boulder", "Iron Crown",
        "Enamorus", "Pecharunt", "Poipole", "Blacephalon",
    ]:
        assert req_name in missing_names

    # Verify Galarian Articuno shows caught under Caught mode
    leg.set_filter_mode("caught")
    caught_names = {d["name"] for d in leg.filtered_legendaries}
    assert {"Galarian Articuno", "Galarian Zapdos", "Galarian Moltres"}.issubset(caught_names)

    win.close()
    app.processEvents()
