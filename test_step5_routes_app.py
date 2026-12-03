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

    # Sweep 1 locks in an exact 5-mon squad with Slot 6 empty (no vague "e.g." / "+more" options)
    body1 = rv.prep_body_lbl.text()
    assert "Slot 1:" in body1 and "Slot 5:" in body1
    assert "Slot 6:  LEAVE EMPTY" in body1
    assert "e.g." not in body1
    assert "more)" not in body1
    assert "Lunatone" in body1
    assert "Sing" in body1

    # Sweep 2 locks in concrete slots including Altering Cave re-catches (Shaymin / Tapu Bulu)
    rv.plan_list.setCurrentIndex(rv.plan_model.index(1, 0))
    app.processEvents()
    body2 = rv.prep_body_lbl.text()
    assert "Poipole" in rv.plan_sub_lbl.text() or "Pecharunt" in rv.plan_sub_lbl.text()
    assert "ALTERING CAVE" in body2
    assert "Oddish" in body2 or "Toxic" in body2

    # Switch to Phase 2: Wild Dex Cleanup Routes
    rv.set_plan_mode("pokedex")
    app.processEvents()
    assert rv.plan_model.rowCount() >= 20
    top_route = rv.plan_model.item_at(0)
    assert top_route["missing_count"] > 0
    assert "Catch " in rv.prep_body_lbl.text()

    win.close()
    app.processEvents()
