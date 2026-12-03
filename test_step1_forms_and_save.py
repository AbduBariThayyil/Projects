#!/usr/bin/env python3
"""Headless verification tests for Step 1: Extended Forms DB, Save Parser, and GUI Form Sync."""

import os
import sqlite3
import sys

import pytest

sys.path.insert(0, "/home/vibecoder/Projects")
import quetzal_save_reader

DB_PATH = "/home/vibecoder/Projects/quetzal_database.db"
SAV_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.sav"


def test_database_has_extended_species_and_legendary_links():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    total_species = cur.execute("SELECT COUNT(*), MAX(id) FROM pokemon").fetchone()
    assert total_species == (1528, 1528)

    total_nat = cur.execute(
        "SELECT COUNT(DISTINCT national_dex_num), MAX(national_dex_num) FROM pokemon WHERE national_dex_num > 0"
    ).fetchone()
    assert total_nat == (1034, 1034)

    starters = cur.execute(
        "SELECT id, name, national_dex_num FROM pokemon WHERE id IN (1520, 1523, 1526) ORDER BY id"
    ).fetchall()
    assert starters == [(1520, "Browt", 1026), (1523, "Pombon", 1029), (1526, "Gecqua", 1032)]

    unmapped = cur.execute("SELECT name FROM legendaries WHERE species_id IS NULL").fetchall()
    assert unmapped == []

    galarian = cur.execute(
        "SELECT name, species_id FROM legendaries WHERE name LIKE 'Galarian %' ORDER BY species_id"
    ).fetchall()
    assert galarian == [
        ("Galarian Articuno", 975),
        ("Galarian Zapdos", 976),
        ("Galarian Moltres", 977),
    ]
    conn.close()


def test_save_parser_detects_three_new_forms_and_legendary_forms():
    if not os.path.exists(SAV_PATH):
        pytest.skip("Save file not found")

    parser = quetzal_save_reader.QuetzalSaveParser(SAV_PATH, db_path=DB_PATH)
    nat_caught = parser.get_pokedex_bitfield_natdex()
    assert {1026, 1029, 1032}.issubset(nat_caught)

    caught_sp = parser.get_all_caught_species()
    assert {1520, 1523, 1526}.issubset(caught_sp)
    assert {975, 976, 977}.issubset(caught_sp)

    # Confirm bogus raw NatDex IDs 1026/1029/1032 did NOT leak as Swablu/Castform forms
    # unless genuinely caught under their own NatDex.
    swablu_nat = parser.species_to_nat.get(1026)
    assert swablu_nat != 1026

    c_cnt, s_cnt = quetzal_save_reader.update_database_user_pokedex(SAV_PATH, DB_PATH)
    assert c_cnt == len(caught_sp)
    assert s_cnt >= c_cnt


def test_gui_detects_forms_and_extended_species_headless():
    os.environ["QUETZAL_NO_SFX"] = "1"
    from PySide6.QtWidgets import QApplication
    import quetzal_dex_gui

    app = QApplication.instance() or QApplication([])
    win = quetzal_dex_gui.QuetzalMasterApp()

    assert win.total_pokemon_count == 1528
    assert {1520, 1523, 1526}.issubset(win.caught_species)
    assert {975, 976, 977}.issubset(win.caught_species)

    win.populate_legendaries_cards()
    by_name = {d["name"]: d for d in win.all_legendary_data}
    for gname, expected_id in [
        ("Galarian Articuno", 975),
        ("Galarian Zapdos", 976),
        ("Galarian Moltres", 977),
    ]:
        assert by_name[gname]["species_id"] == expected_id
        assert by_name[gname]["is_caught"] is True

    assert "1,528" in win.save_status_lbl.text()
    win.close()
    app.processEvents()
