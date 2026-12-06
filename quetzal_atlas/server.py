#!/usr/bin/env python3
"""Quetzal Atlas — aiohttp Backend Server & Save API."""

import json
import os
import sys
from aiohttp import web

PROJECTS_DIR = "/home/vibecoder/Projects"
if PROJECTS_DIR not in sys.path:
    sys.path.insert(0, PROJECTS_DIR)

from dexnav_app.dexnav_theme import DB_PATH, DEFAULT_ROM_PATH, DEFAULT_SAV_PATH, TYPE_COLORS
from quetzal_save_editor import QuetzalSaveEditor, NATURES
from quetzal_atlas.data_loader import (
    ATLAS_DIR,
    ITEM_SPRITES_DIR,
    MAP_TILES_DIR,
    NPC_SPRITES_DIR,
    SPRITES_DIR,
    AtlasRepository,
    resolve_pokemon_sprite_id,
)

STATIC_DIR = os.path.join(ATLAS_DIR, "static")


def build_app(save_path: str = DEFAULT_SAV_PATH) -> web.Application:
    repo = AtlasRepository()
    app = web.Application()
    app["repo"] = repo
    app["save_path"] = save_path

    async def index(_req: web.Request) -> web.Response:
        return web.FileResponse(os.path.join(STATIC_DIR, "index.html"))

    async def api_save(_req: web.Request) -> web.Response:
        return web.json_response(repo.read_save_state(app["save_path"]))

    async def api_pokedex(_req: web.Request) -> web.Response:
        entries = []
        for base in repo.base_nat_entries:
            nat = base["national_dex_num"]
            forms = repo.nat_to_forms.get(nat, [base])
            leg = repo.leg_by_nat.get(nat)
            megas_for = repo.mega_by_base.get(base["id"], [])
            # Collect concise location summary
            locs: list[str] = []
            if leg:
                locs.append(leg["location"])
            for f in forms:
                for e in repo.enc_by_sp.get(f["id"], [])[:4]:
                    lbl = f"{e['location_name']} ({e['method']} Lv.{e['min_lv']}–{e['max_lv']}, {e['chance']}%)"
                    if lbl not in locs:
                        locs.append(lbl)
            for mg in megas_for:
                locs.append(f"Trial: {mg['map_name']} → Artisan Cave")

            entries.append({
                "id": base["id"],
                "nat": nat,
                "name": base["name"],
                "type1": base["type1"],
                "type2": base["type2"],
                "sprite_id": base.get("sprite_id", nat),
                "is_legendary": leg is not None,
                "is_mega": len(megas_for) > 0 or any(f["id"] in repo.mega_by_sp for f in forms),
                "legendary": leg,
                "megas": megas_for,
                "locations": locs[:8],
                "forms": [
                    {
                        "id": f["id"],
                        "label": f["form_label"],
                        "type1": f["type1"],
                        "type2": f["type2"],
                        "sprite_id": f.get("sprite_id", f["id"]),
                        "hp": f["hp"], "atk": f["atk"], "def": f["def"],
                        "spa": f["spa"], "spd": f["spd"], "spe": f["spe"], "bst": f["bst"],
                        "abilities": f["abilities"], "hidden_ability": f["hidden_ability"],
                        "catch_rate": f["catch_rate"],
                    }
                    for f in forms
                ],
            })
        return web.json_response({"entries": entries, "type_colors": TYPE_COLORS})

    async def api_species_detail(req: web.Request) -> web.Response:
        sid = int(req.match_info["species_id"])
        mon = repo.by_species_id.get(sid)
        if not mon:
            return web.json_response({"error": "Not found"}, status=404)
        nat = mon["national_dex_num"]
        related = [f["id"] for f in repo.nat_to_forms.get(nat, [mon])]
        evos = [e for e in repo.evolutions if e["pokemon_id"] in related or e["target_id"] in related]
        encs = []
        for rid in related:
            encs.extend(repo.enc_by_sp.get(rid, []))
        return web.json_response({"mon": mon, "evolutions": evos, "encounters": encs[:30]})

    async def api_trainers(_req: web.Request) -> web.Response:
        return web.json_response({
            "special_trainers": repo.special_trainers,
            "major_bosses": repo.major_bosses,
        })

    async def api_items(_req: web.Request) -> web.Response:
        return web.json_response({"items": repo.items_catalog})

    async def api_mechanics(_req: web.Request) -> web.Response:
        mech_cards = [c for c in repo.wiki_cards if c.get("section") in ("Mechanics", "Game Modes")]
        special_evos = []
        for e in repo.evolutions:
            desc = (e.get("method_desc") or "").lower()
            if not re_is_level_only(desc):
                sp_from = repo.by_species_id.get(e["pokemon_id"], {})
                sp_to = repo.by_species_id.get(e["target_id"], {})
                special_evos.append({
                    **e,
                    "from_sprite": resolve_pokemon_sprite_id(e["pokemon_id"], sp_from.get("national_dex_num", 0)),
                    "to_sprite": resolve_pokemon_sprite_id(e["target_id"], sp_to.get("national_dex_num", 0)),
                })
        return web.json_response({
            "cards": mech_cards,
            "megas": [
                {
                    **m,
                    "sprite_id": resolve_pokemon_sprite_id(m["species_id"], repo.by_species_id.get(m["base_species_id"], {}).get("national_dex_num", m["base_species_id"])),
                }
                for m in repo.megas
            ],
            "special_evolutions": special_evos[:260],
            "shiny_odds": [
                {"tier": "Very High", "shiny": "1 / 128", "radiant": "1 / 256"},
                {"tier": "High", "shiny": "1 / 512", "radiant": "1 / 1024"},
                {"tier": "Normal", "shiny": "1 / 2048", "radiant": "1 / 4096"},
                {"tier": "Low", "shiny": "1 / 8192", "radiant": "1 / 16384"},
                {"tier": "Always", "shiny": "1 / 1", "radiant": "1 / 1"},
            ],
        })

    async def api_map_data(_req: web.Request) -> web.Response:
        maps_out = []
        for m in repo.maps:
            mg, mn = m["map_group"], m["map_num"]
            has_tile = os.path.exists(os.path.join(MAP_TILES_DIR, f"{mg}_{mn}.png"))
            if has_tile:
                maps_out.append({
                    "mg": mg,
                    "mn": mn,
                    "name": m["name"],
                    "region": m["region"] or "Hoenn",
                    "w": m["width"],
                    "h": m["height"],
                    "connections": json.loads(m["connections_json"] or "[]"),
                    "warps": json.loads(m["warps_json"] or "[]"),
                    "tile_url": f"/assets/map_tiles/{mg}_{mn}.png",
                })
        boss_pins = [
            {
                "species_id": b["species_id"],
                "name": b["species_name"],
                "level": b["level"],
                "mg": b["map_group"],
                "mn": b["map_num"],
                "map_name": b["map_name"],
                "x": b["x"],
                "y": b["y"],
                "flag": b["object_flag_id"],
                "sprite_id": resolve_pokemon_sprite_id(b["species_id"], b["species_id"]),
            }
            for b in repo.boss_pokemon
        ]
        return web.json_response({
            "maps": maps_out,
            "boss_pins": boss_pins,
            "item_balls": repo.overworld_balls,
        })

    async def api_catalogs(_req: web.Request) -> web.Response:
        return web.json_response({
            "species": [{"id": r["id"], "name": r["name"]} for r in repo.pokemon_rows],
            "items": [{"id": it["id"], "name": it["name"]} for it in repo.items],
            "moves": [{"id": mv["id"], "name": mv["name"]} for mv in repo.moves],
            "natures": NATURES,
        })

    async def api_save_trainer(req: web.Request) -> web.Response:
        body = await req.json()
        ed = QuetzalSaveEditor(app["save_path"], DB_PATH, DEFAULT_ROM_PATH)
        if "name" in body:
            ed.set_trainer_name(str(body["name"])[:7])
        if "money" in body:
            ed.set_money(int(body["money"]))
        chks = ed.save(create_backup=True)
        return web.json_response({"ok": True, "checksums": chks, "save": repo.read_save_state(app["save_path"])})

    async def api_save_bag(req: web.Request) -> web.Response:
        body = await req.json()
        ed = QuetzalSaveEditor(app["save_path"], DB_PATH, DEFAULT_ROM_PATH)
        ed.set_bag_item(int(body["item_id"]), int(body["qty"]))
        chks = ed.save(create_backup=True)
        return web.json_response({"ok": True, "checksums": chks, "save": repo.read_save_state(app["save_path"])})

    async def api_save_party(req: web.Request) -> web.Response:
        body = await req.json()
        ed = QuetzalSaveEditor(app["save_path"], DB_PATH, DEFAULT_ROM_PATH)
        ed.update_party_pokemon(
            int(body["slot"]),
            species_id=body.get("species_id"),
            nickname=body.get("nickname"),
            level=body.get("level"),
            item_id=body.get("item_id"),
            shiny=body.get("shiny"),
            radiant=body.get("radiant"),
            ivs=body.get("ivs"),
            evs=body.get("evs"),
            moves=body.get("moves"),
        )
        chks = ed.save(create_backup=True)
        return web.json_response({"ok": True, "checksums": chks, "save": repo.read_save_state(app["save_path"])})

    async def api_save_box(req: web.Request) -> web.Response:
        body = await req.json()
        ed = QuetzalSaveEditor(app["save_path"], DB_PATH, DEFAULT_ROM_PATH)
        if body.get("delete"):
            ed.delete_box_pokemon(int(body["box"]), int(body["slot"]))
        else:
            ed.update_box_pokemon(
                int(body["box"]),
                int(body["slot"]),
                species_id=body.get("species_id"),
                nickname=body.get("nickname"),
                exp=body.get("exp"),
                item_id=body.get("item_id"),
                shiny=body.get("shiny"),
                radiant=body.get("radiant"),
                nature_id=body.get("nature_id"),
                ivs=body.get("ivs"),
                evs=body.get("evs"),
                moves=body.get("moves"),
            )
        chks = ed.save(create_backup=True)
        return web.json_response({"ok": True, "checksums": chks, "save": repo.read_save_state(app["save_path"])})

    async def api_save_action(req: web.Request) -> web.Response:
        body = await req.json()
        action = body.get("action")
        ed = QuetzalSaveEditor(app["save_path"], DB_PATH, DEFAULT_ROM_PATH)
        if action == "heal_party":
            ed.heal_party()
        elif action == "max_pp":
            ed.max_party_pp()
        elif action == "unlock_all_megas":
            ed.unlock_all_megas()
        elif action == "complete_natdex":
            ed.complete_natdex()
        else:
            return web.json_response({"error": f"Unknown action: {action}"}, status=400)
        chks = ed.save(create_backup=True)
        return web.json_response({"ok": True, "checksums": chks, "save": repo.read_save_state(app["save_path"])})

    app.router.add_get("/", index)
    app.router.add_get("/api/save", api_save)
    app.router.add_get("/api/pokedex", api_pokedex)
    app.router.add_get("/api/species/{species_id}", api_species_detail)
    app.router.add_get("/api/trainers", api_trainers)
    app.router.add_get("/api/items", api_items)
    app.router.add_get("/api/mechanics", api_mechanics)
    app.router.add_get("/api/map", api_map_data)
    app.router.add_get("/api/catalogs", api_catalogs)
    app.router.add_post("/api/save/trainer", api_save_trainer)
    app.router.add_post("/api/save/bag", api_save_bag)
    app.router.add_post("/api/save/party", api_save_party)
    app.router.add_post("/api/save/box", api_save_box)
    app.router.add_post("/api/save/action", api_save_action)

    app.router.add_static("/static", STATIC_DIR)
    app.router.add_static("/assets/sprites", SPRITES_DIR)
    app.router.add_static("/assets/item_sprites", ITEM_SPRITES_DIR)
    app.router.add_static("/assets/npc_sprites", NPC_SPRITES_DIR)
    app.router.add_static("/assets/map_tiles", MAP_TILES_DIR)
    return app


def re_is_level_only(desc: str) -> bool:
    return desc.startswith("level ") and desc.replace("level ", "").strip().isdigit()


def main() -> None:
    port = int(os.environ.get("QUETZAL_ATLAS_PORT", "8765"))
    app = build_app()
    print(f"Quetzal Atlas running at http://127.0.0.1:{port}")
    web.run_app(app, host="127.0.0.1", port=port, print=None)


if __name__ == "__main__":
    main()
