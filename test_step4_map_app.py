#!/usr/bin/env python3
"""Headless verification tests for Step 4 (updated): Hoenn-only 1-to-1 ROM Map, Trainers & Bosses."""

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
    win.switch_tab(3)
    app.processEvents()

    mv = win.map_view
    # Only Hoenn maps & trainers kept (no Kanto/Johto/Sevii clutter or fake group 34+ Dens)
    assert all(m["region"] == "Hoenn" for m in mv.maps_by_id.values())
    assert all(mg <= 33 for (mg, _mn) in mv.maps_by_id.keys())
    assert len(mv.maps_by_id) >= 450
    assert not any(b["kind"].startswith("boss_special_") for b in mv.all_bosses)
    uncatch_names = {b["species_name"] for b in mv.all_bosses if b["uncatchable"]}
    assert "Mega Rayquaza (Boss)" not in uncatch_names
    assert "Arceus" in uncatch_names
    mode_keys = [mv.mode_combo.itemData(i) for i in range(mv.mode_combo.count())]
    assert mode_keys == ["hoenn", "safari", "single"]

    assert mv.current_mode == "hoenn"
    assert len(mv.placed_offsets) == 49
    assert len(mv.canvas._pins) > 200

    # Verify non-black map terrain pixmap colors (ocean blue + green land)
    img = mv.canvas._terrain_pixmap.toImage()
    pixel_colors = {img.pixelColor(x, y).name() for x in range(0, img.width(), 8) for y in range(0, img.height(), 8)}
    assert "#1e3557" in pixel_colors or "#2f6ea8" in pixel_colors or "#4e7c5b" in pixel_colors

    # Verify search & jump to Arceus uncatchable encounter in Altering Cave (24, 106)
    mv.search_input.setText("Arceus")
    app.processEvents()
    assert mv.dir_model.rowCount() >= 1
    first_item = mv.dir_model.item_at(0)
    assert first_item["entry_kind"] == "boss"
    assert first_item["uncatchable"] is True
    mv.dir_list.setCurrentIndex(mv.dir_model.index(0, 0))
    app.processEvents()
    assert mv.current_mode == "single"
    assert mv.current_single_map == (24, 106)
    assert "UNCATCHABLE" in mv.insp_badge.text()

    # Verify searching Special Trainer shows full team details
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
