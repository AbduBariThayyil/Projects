#!/usr/bin/env python3
"""Headless verification tests for Step 5: Optimal Sweep Plans & NatDex Route Cleanup."""

import sys

from PySide6.QtWidgets import QApplication

sys.path.insert(0, "/home/vibecoder/Projects")
import quetzal_companion
from quetzal_app.theme import APP_STYLESHEET


def test_step5_plans_and_routes_workspace():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(APP_STYLESHEET)
    win = quetzal_companion.QuetzalCompanionApp()
    win.show()
    win.switch_tab(2)
    app.processEvents()

    rv = win.routes_view
    assert rv.plan_mode == "legendaries"
    assert rv.plan_model.rowCount() == 8

    # Sweep 1 includes wild Lunatone Moonlight / Jigglypuff Sing shortcuts + Safe PC Psychic picks
    assert "Lunatone" in rv.prep_body_lbl.text()
    assert "Sing" in rv.prep_body_lbl.text()
    assert "Safe PC Box Matches" in rv.prep_body_lbl.text()

    # Sweep 2 covers Hoenn Poipole, Loyal Three, Ogerpon, Pecharunt with Shaymin/Tapu Bulu re-catch note
    rv.plan_list.setCurrentIndex(rv.plan_model.index(1, 0))
    app.processEvents()
    assert "Poipole" in rv.plan_sub_lbl.text() or "Pecharunt" in rv.plan_sub_lbl.text()
    assert "Altering Cave" in rv.prep_body_lbl.text()
    assert "Oddish" in rv.prep_body_lbl.text() or "Toxic" in rv.prep_body_lbl.text()

    # Switch to Phase 2: Wild Dex Cleanup Routes
    rv.set_plan_mode("pokedex")
    app.processEvents()
    assert rv.plan_model.rowCount() >= 20
    top_route = rv.plan_model.item_at(0)
    assert top_route["missing_count"] > 0

    win.close()
    app.processEvents()
