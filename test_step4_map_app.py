#!/usr/bin/env python3
"""Headless verification tests for Step 4: 1-to-1 ROM Map, All Trainers & Boss Pokémon."""

import sys

from PySide6.QtWidgets import QApplication

sys.path.insert(0, "/home/vibecoder/Projects")
import quetzal_companion
from quetzal_app.theme import APP_STYLESHEET


def test_step4_map_trainers_and_bosses():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(APP_STYLESHEET)
    win = quetzal_companion.QuetzalCompanionApp()
    win.show()
    win.switch_tab(2)
    app.processEvents()

    mv = win.map_view
    assert len(mv.maps_by_id) >= 1100
    assert len(mv.all_trainers) >= 1100
    assert len(mv.all_bosses) >= 145

    # Hoenn 1:1 stitched overworld places all 49 connected surface maps cleanly (excluding Z-layer underwater maps)
    assert mv.current_mode == "hoenn"
    assert len(mv.placed_offsets) == 49
    assert len(mv.canvas._pins) > 200

    # Verify search & jump to uncatchable Mega Rayquaza Boss
    mv.search_input.setText("Mega Rayquaza")
    app.processEvents()
    assert mv.dir_model.rowCount() >= 1
    first_item = mv.dir_model.item_at(0)
    assert first_item["entry_kind"] == "boss"
    assert first_item["uncatchable"] is True
    mv.dir_list.setCurrentIndex(mv.dir_model.index(0, 0))
    app.processEvents()
    assert mv.current_mode == "single"
    assert mv.current_single_map == (24, 85)
    assert "UNCATCHABLE BOSS" in mv.insp_badge.text()

    # Verify searching Special Trainer (Zinnia or Nemona) shows full team details
    mv.search_input.setText("Nemona")
    app.processEvents()
    tr_idx = next(
        i for i in range(mv.dir_model.rowCount())
        if mv.dir_model.item_at(i)["entry_kind"] == "special_trainer"
    )
    mv.dir_list.setCurrentIndex(mv.dir_model.index(tr_idx, 0))
    app.processEvents()
    assert "SPECIAL TRAINER" in mv.insp_badge.text()
    assert "Team (" in mv.insp_details.text()

    win.close()
    app.processEvents()
