#!/usr/bin/env python3
"""Verification tests for Step 5: Permanent Megas (99) Guide, Pokédex Live Box Inspector & Catch-Rate Advisor."""

import sys

from PySide6.QtWidgets import QApplication

sys.path.insert(0, "/home/vibecoder/Projects")
import quetzal_companion
from quetzal_app.theme import APP_STYLESHEET, get_form_label


def test_step5_permanent_megas_box_inspector_and_catch_calc():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(APP_STYLESHEET)
    win = quetzal_companion.QuetzalCompanionApp()
    win.show()
    app.processEvents()

    # 1. Verify exact 6 tabs (Pokédex, Legendaries, Megas (99), 1:1 Map, PC Boxes, Save Editor)
    tab_titles = [b.text() for b in win.nav_buttons]
    assert tab_titles == ["Pokédex", "Legendaries", "Megas (99)", "1:1 Map", "PC Boxes", "Save Editor"]

    # 2. Verify Primal IDs fix (947/948) and Z-A Mega range fix (1471-1519)
    assert get_form_label(947, 382, 382) == "Primal"
    assert get_form_label(948, 383, 383) == "Primal"
    assert get_form_label(939, 354, 354) == "Mega"
    assert get_form_label(1471, 36, 36) == "Mega"
    assert get_form_label(1500, 359, 359) == "Mega Z"

    # 3. Verify Permanent Megas tab (Tab 2): all 99 ROM entries, Classic vs Z-A filters, Map ↗
    win.switch_tab(2)
    app.processEvents()
    megav = win.megas_view
    assert len(megav._all_rows) == 99
    assert megav.model.rowCount() == 99

    megav._set_era("classic")
    app.processEvents()
    assert megav.model.rowCount() == 50

    megav._set_era("za")
    app.processEvents()
    assert megav.model.rowCount() == 49
    assert "Clefable" in megav.detail_name.text()

    megav._set_era("all")
    megav.search_input.setText("Rayquaza")
    app.processEvents()
    assert megav.model.rowCount() >= 1
    assert "SKY PILLAR" in megav.recipe_body.text()
    assert "Artisan Cave" in megav.recipe_body.text()

    # Clicking Map ↗ navigates to Tab 3 (1:1 Map) on Sky Pillar (24, 84)
    megav._on_open_map()
    app.processEvents()
    assert win.stack.currentIndex() == 3
    assert win.map_view.current_single_map == (24, 84)

    # 4. Verify Pokédex Live PC Box / Party Inspector & Catch-Rate Advisor
    win.switch_tab(0)
    app.processEvents()
    pv = win.pokedex_view
    # Bagon (371) is in Box 1 Slot 1 (Shiny, Lax, 6x31 IVs)
    pv.jump_to_species(371)
    app.processEvents()
    assert not pv.box_inspector_card.isHidden()
    assert "Box 1 Slot 1" in pv.inspector_title.text()
    assert "SHINY" in pv.inspector_title.text()
    assert "IVs" in pv.inspector_spread.text()
    assert "31/31/31/31/31/31" in pv.inspector_spread.text()

    # Catch-Rate Advisor computes ranked ball probabilities interactively
    pv.cc_hp_combo.setCurrentIndex(0)  # 1 HP
    pv.cc_status_combo.setCurrentIndex(1)  # Sleep 2.5x
    pv.cc_turn_spin.setValue(1)
    app.processEvents()
    txt1 = pv.cc_results_lbl.text()
    assert "Best Throw -> Quick Ball" in txt1
    pv.cc_turn_spin.setValue(12)
    app.processEvents()
    txt12 = pv.cc_results_lbl.text()
    assert "Timer Ball" in txt12 and txt1 != txt12

    # 5. Verify PC Boxes Explorer (Tab 4): Shiny, High-IV, and Nature filters
    win.switch_tab(4)
    app.processEvents()
    pcv = win.pc_box_view
    assert len(pcv._all_mons) >= 340
    pcv.chk_shiny.setChecked(True)
    app.processEvents()
    assert pcv.table.rowCount() >= 1
    pcv.chk_high_iv.setChecked(True)
    app.processEvents()
    assert any("Bagon" in pcv.table.item(r, 0).text() for r in range(pcv.table.rowCount()))

    win.close()
    app.processEvents()
