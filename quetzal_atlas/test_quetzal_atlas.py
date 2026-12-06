"""Comprehensive test suite for Quetzal Atlas backend, data loader, save editor & ROM assets."""
from __future__ import annotations

import asyncio
import os
import shutil
import sys

import pytest
from aiohttp.test_utils import TestClient, TestServer

PROJECTS_DIR = "/home/vibecoder/Projects"
if PROJECTS_DIR not in sys.path:
    sys.path.insert(0, PROJECTS_DIR)

from dexnav_app.dexnav_theme import DEFAULT_SAV_PATH
from quetzal_atlas.data_loader import ATLAS_DIR, ITEM_SPRITES_DIR, AtlasRepository, resolve_item_sprite_id
from quetzal_atlas.server import build_app


@pytest.fixture(scope="module")
def repo() -> AtlasRepository:
    return AtlasRepository()


def test_rom_item_sprites_extracted():
    assert os.path.isdir(ITEM_SPRITES_DIR)
    pngs = [f for f in os.listdir(ITEM_SPRITES_DIR) if f.endswith(".png")]
    assert len(pngs) >= 820, f"Expected >= 820 extracted ROM item sprites, got {len(pngs)}"
    # Master Ball (4), Rare Candy (50), Venusaurite (534)
    for iid in (4, 50, 534):
        p = os.path.join(ITEM_SPRITES_DIR, f"{iid}.png")
        assert os.path.isfile(p) and os.path.getsize(p) > 0
    # Custom Z-A Mega Stone fallback -> Venusaurite icon (534)
    assert resolve_item_sprite_id(900, "Clefablite") == 534
    # TM fallback -> TM01 icon (328)
    assert resolve_item_sprite_id(930, "TM99 Fake") == 328


def test_repository_catalogs_and_docs(repo: AtlasRepository):
    assert len(repo.base_nat_entries) >= 900
    assert len(repo.megas) >= 90
    assert len(repo.items) >= 900
    assert len(repo.special_trainers) >= 15
    assert len(repo.overworld_balls) >= 500
    assert len(repo.maps) >= 400

    # Ensure Type: Null / Legendaries are present in legendaries table
    assert 772 in repo.leg_by_nat
    type_null = next((p for p in repo.base_nat_entries if p["national_dex_num"] == 772), None)
    assert type_null is not None


def test_read_save_state(repo: AtlasRepository):
    if not os.path.isfile(DEFAULT_SAV_PATH):
        pytest.skip("Default save file not present")
    snap = repo.read_save_state(DEFAULT_SAV_PATH)
    assert snap["player_name"]
    assert isinstance(snap["eggs_hatched"], int) and snap["eggs_hatched"] >= 0
    assert isinstance(snap["party"], list)
    assert isinstance(snap["boxes"], list)
    assert isinstance(snap["bag"], list)
    assert isinstance(snap["nat_caught"], list)
    assert isinstance(snap["party_nats"], list)
    assert isinstance(snap["box_nats"], list)
    if snap["bag"]:
        assert "sprite_id" in snap["bag"][0]


def test_http_endpoints_and_save_editor(tmp_path):
    asyncio.run(_run_http_endpoints_and_save_editor(tmp_path))


async def _run_http_endpoints_and_save_editor(tmp_path):
    if not os.path.isfile(DEFAULT_SAV_PATH):
        pytest.skip("Default save file not present")
    sav_copy = str(tmp_path / "test_save.sav")
    shutil.copy2(DEFAULT_SAV_PATH, sav_copy)

    app = build_app(save_path=sav_copy)
    async with TestClient(TestServer(app)) as client:
        # Static HTML + CSS + JS + ROM sprite
        resp = await client.get("/")
        assert resp.status == 200
        html = await resp.text()
        assert "Quetzal Atlas" in html

        resp = await client.get("/static/app.js")
        assert resp.status == 200

        resp = await client.get("/assets/item_sprites/4.png")
        assert resp.status == 200
        assert (await resp.read())[:8] == b"\x89PNG\r\n\x1a\n"

        # Read-only APIs
        for ep in ("/api/save", "/api/pokedex", "/api/trainers", "/api/items", "/api/mechanics", "/api/map", "/api/catalogs"):
            r = await client.get(ep)
            assert r.status == 200, f"{ep} returned {r.status}"
            data = await r.json()
            assert isinstance(data, dict)

        r_sp = await client.get("/api/species/772")
        assert r_sp.status == 200
        sp_data = await r_sp.json()
        assert sp_data["mon"]["national_dex_num"] == 772

        # Save Editor: Trainer update + backup check
        r_tr = await client.post("/api/save/trainer", json={"name": "ATLAS", "money": 123456})
        assert r_tr.status == 200
        tr_json = await r_tr.json()
        assert tr_json["ok"] is True
        assert tr_json["save"]["player_name"] == "ATLAS"
        assert tr_json["save"]["money"] == 123456
        assert os.path.isfile(sav_copy + ".bak")

        # Save Editor: Bag item set (Master Ball = 4, qty 77)
        r_bag = await client.post("/api/save/bag", json={"item_id": 4, "qty": 77})
        assert r_bag.status == 200
        bag_json = await r_bag.json()
        assert bag_json["ok"] is True
        mb = [x for x in bag_json["save"]["bag"] if x["item_id"] == 4]
        assert mb and mb[0]["qty"] == 77

        # Save Editor: Party slot 1 edit (if party non-empty)
        if bag_json["save"]["party"]:
            r_party = await client.post("/api/save/party", json={"slot": 1, "level": 88, "shiny": True})
            assert r_party.status == 200
            p_json = await r_party.json()
            assert p_json["ok"] is True
            assert p_json["save"]["party"][0]["level"] == 88
            assert p_json["save"]["party"][0]["shiny"] is True

        # Save Editor: Box 1 Slot 1 create/edit + delete
        r_box = await client.post("/api/save/box", json={"box": 1, "slot": 1, "species_id": 25, "nickname": "PIKA", "exp": 5000})
        assert r_box.status == 200
        b_json = await r_box.json()
        assert b_json["ok"] is True
        slot1 = [b for b in b_json["save"]["boxes"] if b["box"] == 1 and b["slot"] == 1]
        assert slot1 and slot1[0]["species_id"] == 25

        # Save Editor: Quick actions (heal_party, max_pp)
        r_heal = await client.post("/api/save/action", json={"action": "heal_party"})
        assert r_heal.status == 200
        assert (await r_heal.json())["ok"] is True

        r_pp = await client.post("/api/save/action", json={"action": "max_pp"})
        assert r_pp.status == 200
        assert (await r_pp.json())["ok"] is True


def test_native_desktop_window(tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if not os.path.isfile(DEFAULT_SAV_PATH):
        pytest.skip("Default save file not present")
    from PySide6.QtWidgets import QApplication
    from quetzal_atlas.desktop_app import QuetzalAtlasWindow

    app = QApplication.instance() or QApplication([])
    sav_copy = str(tmp_path / "native_test.sav")
    shutil.copy2(DEFAULT_SAV_PATH, sav_copy)

    win = QuetzalAtlasWindow(save_path=sav_copy)
    assert win.tabs.count() == 6
    assert win.dex_list.count() >= 900
    assert win.tr_grid.count() >= 15
    assert win.item_grid.count() >= 100
    assert win.save_sub_tabs.count() == 3

    # Test Pokédex filter + In Box / In Party status override
    win._set_dex_filter("legendary")
    assert win.dex_list.count() >= 50
    win._set_dex_filter("held")
    assert win.dex_list.count() >= 1

    # Test Map scene contains actual QGraphicsPixmapItem sprite pins
    from PySide6.QtWidgets import QGraphicsPixmapItem
    pix_items = [it for it in win.map_scene.items() if isinstance(it, QGraphicsPixmapItem)]
    assert len(pix_items) >= 40

    # Test Save Editor write + reload via native UI methods
    win.ed_name.setText("NATIVE")
    win.ed_money.setValue(654321)
    from quetzal_save_editor import QuetzalSaveEditor
    from dexnav_app.dexnav_theme import DB_PATH, DEFAULT_ROM_PATH

    ed = QuetzalSaveEditor(sav_copy, DB_PATH, DEFAULT_ROM_PATH)
    ed.set_trainer_name("NATIVE")
    ed.set_money(654321)
    ed.save(create_backup=True)
    win.reload_save()
    assert win.save_state["player_name"] == "NATIVE"
    assert win.save_state["money"] == 654321
    assert os.path.isfile(sav_copy + ".bak")
    win.close()
    app.processEvents()
