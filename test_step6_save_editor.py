#!/usr/bin/env python3
"""
Step 6 Verification: Comprehensive Save Editor (Backend + SaveEditorView UI).
All writes run against an isolated temporary copy of Moemon Quetzal.sav.
"""

import shutil
import struct

import pytest
from PySide6.QtWidgets import QApplication

from quetzal_companion import QuetzalCompanionApp
from quetzal_save_editor import QuetzalSaveEditor
from quetzal_save_reader import DEFAULT_DB_PATH, DEFAULT_SAVE_PATH, SECTOR_SIZE, QuetzalSaveParser, calc_sector_checksum


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _assert_all_checksums(sav_path: str) -> None:
    ed = QuetzalSaveEditor(sav_path, DEFAULT_DB_PATH)
    for sid, phys in ed.sector_map.items():
        sec = ed.data[phys * SECTOR_SIZE : (phys + 1) * SECTOR_SIZE]
        stored = struct.unpack_from("<H", sec, 0xFF6)[0]
        assert stored == calc_sector_checksum(sec), f"Sector {sid} checksum mismatch"


def test_save_editor_backend_roundtrip(tmp_path):
    tmp_sav = str(tmp_path / "test_quetzal.sav")
    shutil.copy2(DEFAULT_SAVE_PATH, tmp_sav)

    ed = QuetzalSaveEditor(tmp_sav, DEFAULT_DB_PATH)
    # Bag: add Sacred Ash x9999 & Master Ball x500
    ed.set_bag_item(54, 9999)
    ed.set_bag_item(4, 500)
    # Party: edit slot 1 & max PP
    ed.update_party_pokemon(1, level=77, ivs=[31] * 6, evs=[252, 0, 0, 252, 0, 4], shiny=True, ability_num=2)
    ed.max_party_pp(255)
    # PC Box: create Box 44 Slot 29 & delete
    ed.update_box_pokemon(44, 29, species_id=150, nickname="MEWTWO", exp=500000, shiny=True, nature_id=10, ivs=[31] * 6)
    # Trainer & flags
    ed.set_trainer_name("RED")
    ed.set_money(8888888)
    ed.unlock_all_megas()
    ed.complete_natdex()
    ed.save(create_backup=True)

    _assert_all_checksums(tmp_sav)
    assert (tmp_path / "test_quetzal.sav.bak").exists()

    p = QuetzalSaveParser(tmp_sav, DEFAULT_DB_PATH)
    assert p.get_player_info()["name"] == "RED"
    party = p.get_party_pokemon()
    assert party[0]["level"] == 77 and party[0]["ivs"] == [31] * 6 and party[0]["shiny"]
    boxes = [b for b in p.get_box_pokemon() if b["box"] == 44 and b["slot"] == 29]
    assert len(boxes) == 1 and boxes[0]["species_id"] == 150 and boxes[0]["shiny"]

    ed2 = QuetzalSaveEditor(tmp_sav, DEFAULT_DB_PATH)
    assert ed2.get_trainer_state()["money"] == 8888888
    assert ed2.get_trainer_state()["megas_unlocked"] == 99
    assert ed2.get_trainer_state()["dex_owned"] >= 1025
    bag = {it["item_id"]: it["qty"] for it in ed2.list_bag_items()}
    assert bag[54] == 9999 and bag[4] == 500

    # Delete boxed slot & remove item
    ed2.delete_box_pokemon(44, 29)
    ed2.set_bag_item(4, 0)
    ed2.save(create_backup=False)
    _assert_all_checksums(tmp_sav)


def test_save_editor_ui_integration(qapp, tmp_path):
    tmp_sav = str(tmp_path / "ui_quetzal.sav")
    shutil.copy2(DEFAULT_SAVE_PATH, tmp_sav)

    win = QuetzalCompanionApp(save_path=tmp_sav, db_path=DEFAULT_DB_PATH)
    win.resize(900, 680)
    win.show()
    qapp.processEvents()

    assert len(win.nav_buttons) == 6
    win.switch_tab(5)
    qapp.processEvents()
    assert win.stack.currentIndex() == 5

    se = win.save_editor_view
    assert se.party_slot_combo.count() > 0
    assert se.bag_table.rowCount() > 0
    assert se.statics_table.rowCount() > 0

    for sub_idx in range(se.subtabs.count()):
        se.subtabs.setCurrentIndex(sub_idx)
        qapp.processEvents()

    # Trigger max party PP via UI button handler on isolated tmp_sav
    se._on_max_party_pp()
    qapp.processEvents()
    assert "Saved!" in se.status_lbl.text()
    _assert_all_checksums(tmp_sav)

    win.close()
