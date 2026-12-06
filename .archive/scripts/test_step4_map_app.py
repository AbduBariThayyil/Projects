#!/usr/bin/env python3
"""Verification tests for Step 4: Authentic 16x16 1-to-1 Hoenn Map, Warps, Auto-LOD Sprites & Live Save Sync."""

import os
import sys

from PySide6.QtWidgets import QApplication

sys.path.insert(0, "/home/vibecoder/Projects")
import quetzal_companion
from quetzal_app.theme import APP_STYLESHEET, get_map_tile_pixmap


def test_step4_map_textures_warps_and_trainers():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(APP_STYLESHEET)
    win = quetzal_companion.QuetzalCompanionApp()
    win.show()
    win.switch_tab(3)
    app.processEvents()

    mv = win.map_view
    # Only Hoenn maps & trainers loaded, ZERO uncatchable bosses
    assert all(m["region"] == "Hoenn" for m in mv.maps_by_id.values())
    assert len(mv.maps_by_id) >= 480
    assert not hasattr(mv, "chk_uncatchable")
    assert all("uncatchable" not in s for s in mv.all_statics)
    assert "Arceus" not in {s["species_name"] for s in mv.all_statics}

    # Verify cached real 16x16 in-game tileset PNGs loaded cleanly
    pm_littleroot = get_map_tile_pixmap(0, 9)
    assert pm_littleroot is not None and pm_littleroot.width() == 20 * 16 and pm_littleroot.height() == 20 * 16
    pm_sky_pillar = get_map_tile_pixmap(24, 84)
    assert pm_sky_pillar is not None and not pm_sky_pillar.isNull()

    # Overworld stitched mode + pins
    assert mv.current_mode == "hoenn"
    assert len(mv.placed_offsets) >= 48
    assert len(mv.canvas._pins) > 200
    assert len(mv.canvas._warps_world) > 100

    # Click/enter a cave/house warp and step outside via outdoor exit -> restores full Hoenn Overworld!
    mv.enter_warp_destination(1, 4)  # Birch's Lab inside Littleroot
    app.processEvents()
    assert mv.current_mode == "single"
    assert mv.current_single_map == (1, 4)
    assert mv.btn_back.isEnabled()
    assert "Hoenn Overworld →" in mv.breadcrumb_lbl.text()

    # Exiting Birch's Lab back to Littleroot (0, 9) opens full 49-map Hoenn Overworld instead of a 1-map box
    mv.enter_warp_destination(0, 9)
    app.processEvents()
    assert mv.current_mode == "hoenn"
    assert len(mv.placed_offsets) == 49
    # Verify Route 117 & Mauville Town seam is 0 blocks off vertically
    ox117, oy117 = mv.placed_offsets[(0, 32)]
    oxm, oym = mv.placed_offsets[(0, 2)]
    assert oy117 == oym and ox117 + 60 == oxm

    mv._reset_to_overworld()
    app.processEvents()
    assert mv.current_mode == "hoenn"

    # Verify Where am I? locates live save player coordinates
    mv.locate_player()
    app.processEvents()
    pg, mn, px, py = win.snapshot.player_pos
    assert (pg, mn) in mv.placed_offsets
    assert mv.canvas._player_marker == (pg, mn, px, py)

    # Verify static legendaries DO NOT show false-positive ✓ when uncaught (e.g. Kartana 798)
    kartana = next(s for s in mv.all_statics if s["species_id"] == 798)
    assert kartana["species_id"] not in win.snapshot.caught_species
    assert mv._is_static_done(kartana) is False

    # Verify Wild Encounters Radar populates when clicking Route 102 (0, 17)
    mv._on_map_tile_clicked((0, 17), 20, 10)
    app.processEvents()
    assert not mv.wild_box.isHidden()
    assert mv.wild_layout.count() >= 4

    # Verify collapsible filter drawer + quick filter combo
    assert mv.adv_filter_box.isHidden()
    mv.btn_adv_filters.setChecked(True)
    app.processEvents()
    assert not mv.adv_filter_box.isHidden()

    # Verify Mega Trainer filter + properly formatted Mega/Primal party strings
    mv.chk_mega_only.setChecked(True)
    app.processEvents()
    assert mv.dir_model.rowCount() >= 5
    first_mega_tr = next(
        mv.dir_model.item_at(i)
        for i in range(mv.dir_model.rowCount())
        if mv.dir_model.item_at(i)["entry_kind"] in ("trainer", "special_trainer")
    )
    assert first_mega_tr["has_mega"] is True
    mv._show_trainer_details(first_mega_tr)
    assert "Team (" in mv.insp_details.text()
    mv.chk_mega_only.setChecked(False)

    # Search Nemona Special Trainer & verify live display
    mv.search_input.setText("Nemona")
    app.processEvents()
    tr_idx = next(
        i for i in range(mv.dir_model.rowCount())
        if mv.dir_model.item_at(i)["entry_kind"] == "special_trainer"
    )
    mv.dir_list.setCurrentIndex(mv.dir_model.index(tr_idx, 0))
    app.processEvents()
    assert "SPECIAL" in mv.insp_badge.text() or "MEGA TRAINER" in mv.insp_badge.text()

    win.close()
    app.processEvents()
