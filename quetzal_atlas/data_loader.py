"""Quetzal Atlas — Data Loader & Save Engine (backed purely by ROM reverse engineering & DB)."""

import json
import os
import re
import sqlite3
import struct
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

PROJECTS_DIR = "/home/vibecoder/Projects"
if PROJECTS_DIR not in sys.path:
    sys.path.insert(0, PROJECTS_DIR)

from dexnav_app.dexnav_save_reader import DexNavSaveParser
from dexnav_app.dexnav_theme import DB_PATH, DEFAULT_ROM_PATH, DEFAULT_SAV_PATH, TYPE_COLORS, get_form_label
from quetzal_save_editor import QuetzalSaveEditor

ATLAS_DIR = os.path.dirname(os.path.abspath(__file__))
ITEM_SPRITES_DIR = os.path.join(ATLAS_DIR, "assets", "item_sprites")
SPRITES_DIR = os.path.join(PROJECTS_DIR, "assets", "sprites")
NPC_SPRITES_DIR = os.path.join(PROJECTS_DIR, "assets", "npc_sprites")
MAP_TILES_DIR = os.path.join(PROJECTS_DIR, "assets", "map_tiles")
WIKI_DATA_PATH = os.path.join(PROJECTS_DIR, "dexnav_app", "wiki_data.json")
TRAINERS_ITEMS_MD = os.path.join(PROJECTS_DIR, "dexnav_app", "docs", "TRAINERS_AND_ITEMS.md")


def _ro_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def resolve_pokemon_sprite_id(species_id: int, nat_dex: int = 0) -> int:
    for cid in (species_id, nat_dex):
        if cid and os.path.exists(os.path.join(SPRITES_DIR, f"{cid}.png")):
            return cid
    if species_id >= 899:
        for bc in (species_id - 898, species_id - 1470, species_id - 948):
            if 1 <= bc <= 1025 and os.path.exists(os.path.join(SPRITES_DIR, f"{bc}.png")):
                return bc
    return nat_dex or species_id


def resolve_item_sprite_id(item_id: int, item_name: str = "") -> int:
    if os.path.exists(os.path.join(ITEM_SPRITES_DIR, f"{item_id}.png")):
        return item_id
    low = (item_name or "").lower()
    if low.endswith("ite") or low.endswith("ite x") or low.endswith("ite y") or low.endswith("ite z"):
        return 534  # Venusaurite ROM icon
    if "candy" in low:
        return 50  # Rare Candy ROM icon
    if "pill" in low:
        return 194  # Ability Capsule ROM icon
    if "tm" in low or "hm" in low:
        return 328  # TM01 ROM icon
    return 0


def _classify_item(name: str, iid: int) -> str:
    low = name.lower()
    if low.endswith(" ball") or "ball" in low and iid <= 30:
        return "Poké Balls"
    if any(k in low for k in ("potion", "heal", "revive", "restore", "elixir", "ether", "antidote", "candy", "sacred ash", "milk", "water", "soda", "lemonade")):
        return "Medicine"
    if low.endswith("ite") or low.endswith("ite x") or low.endswith("ite y") or low.endswith("ite z") or "orb" in low and any(x in low for x in ("red", "blue")):
        return "Mega Stones"
    if "nium z" in low or "z-power" in low or "z ring" in low:
        return "Z-Crystals"
    if low.endswith(" berry"):
        return "Berries"
    if low.startswith("tm") or low.startswith("hm"):
        return "TMs & HMs"
    if any(k in low for k in ("ring", "rod", "bike", "ticket", "pass", "charm", "orb", "band", "flute", "radar", "detector", "case", "scanner")):
        return "Key Items"
    if any(k in low for k in ("stone", "scale", "coat", "claw", "fang", "crown", "incense", "nectar", "sweet", "apple", "scroll", "armor", "cord", "teacup")):
        return "Evolution"
    return "Battle & Misc"


_ES_REPLACEMENTS = [
    ("Battle Frontierier", "Battle Frontier"),
    ("Arrecípoles", "Sootopolis City"),
    ("Cueva Ancestral", "Cave of Origin"),
    ("Cueva Cardumen", "Shoal Cave"),
    ("cueva congelada de Shoal Cave", "Ice Room of Shoal Cave"),
    ("Floristeria Pitiminí", "Pretty Petal Flower Shop"),
    ("Floristería Pitiminí", "Pretty Petal Flower Shop"),
    ("Escuela de Entrenadores", "Trainer's School"),
    ("escuela de Rustboro City", "Trainer's School in Rustboro City"),
    ("Devon S.A", "Devon Corp"),
    ("Devon Corp de Rustboro City", "Devon Corp in Rustboro City"),
    ("Terraza del Centro Comercial de", "Rooftop of the Department Store in"),
    ("Frente Batalla", "Battle Frontier"),
    ("Frente batalla", "Battle Frontier"),
    ("Torre Batalla", "Battle Tower"),
    ("serpiente de Battle Frontierier", "Battle Pike in Battle Frontier"),
    ("serpiente de Battle Frontier", "Battle Pike in Battle Frontier"),
    ("Sky Pilar", "Sky Pillar"),
    ("Liga Pokémon", "Pokémon League"),
    ("Liga Pokemon", "Pokémon League"),
    ("Centro Pokémon", "Pokémon Center"),
    ("Centro Pokemon", "Pokémon Center"),
    ("Pokeflauta", "Poké Flute"),
    ("Nossdeep City", "Mossdeep City"),
    ("Lilicove City", "Lilycove City"),
    ("Gimnasio de", "Gym in"),
    ("Gimnacio de", "Gym in"),
    ("gimnasio de", "Gym in"),
    ("En lo mas profundo de", "Deep inside"),
    ("En lo más profundo de", "Deep inside"),
    ("En el ultimo piso de la torre de desierto (Mirage Tower) de la", "On the top floor of Mirage Tower on"),
    ("En el ultimo piso de", "On the top floor of"),
    ("En el segundo piso de", "On the 2nd floor of"),
    ("En el interior de", "Inside"),
    ("En el Laboratorio de", "Inside the Lab in"),
    ("En el Casino de", "Inside the Game Corner in"),
    ("En el museo de", "Inside the Museum in"),
    ("En el area de concursos de", "Inside the Contest Hall in"),
    ("Dentro del salon de concursos de", "Inside the Contest Hall in"),
    ("En el teleférico de la", "At the Cable Car on"),
    ("En la playa de la", "On the beach of"),
    ("En la playa de", "On the beach of"),
    ("En la ruta ", "On Route "),
    ("en la ruta ", "on Route "),
    ("en la Route ", "on Route "),
    ("al lado de la senda de bicicletas", "next to Cycling Road"),
    ("senda de bicicletas", "Cycling Road"),
    ("En el Gimnasio", "In the Gym"),
    ("En el Gimnacio", "In the Gym"),
    ("En la entrada de la", "At the entrance of"),
    ("en la entrada de la", "at the entrance of"),
    ("en la entrada de", "at the entrance of"),
    ("En la entrada de", "At the entrance of"),
    ("fuera de la", "outside"),
    ("fuera de", "outside"),
    ("dentro de la casa del", "inside the house of the"),
    ("dentro de la", "inside"),
    ("dentro de ", "inside "),
    ("Dentro de una de las casas por la derecha de", "Inside one of the houses on the right side of"),
    ("Dentro del ferry", "Inside the S.S. Tidal ferry"),
    ("Dentro de", "Inside"),
    ("Esta en ", "Located in "),
    ("situado en ", "located in "),
    ("Detras de", "Behind"),
    ("Al lado del", "Next to the"),
    ("al lado de la Guardería", "next to the Day Care"),
    ("Al sur del desierto de la", "South of the desert on"),
    ("Buceando en la", "Diving on"),
    ("subiendo la cascada", "up the waterfall"),
    ("Viajando en ferry a", "Taking the ferry to"),
    ("viajando en ferry", "taking the ferry"),
    ("pasando las corrientes de agua", "past the water currents"),
    ("casa de una viejita que cura tus Pokémon", "at the Rest House (old lady who heals your Pokémon)"),
    ("en la senda de bicis", "on Cycling Road"),
    ("por la senda de bicis", "along Cycling Road"),
    ("por la Route ", "along Route "),
    ("disfrazada de un arbol", "disguised as a tree"),
    ("disfrazado de arbol", "disguised as a tree"),
    ("que esta en la", "on"),
    ("que está en la", "on"),
    ("🇪🇸 El team rocket aparece en un lugar de estos de forma aleatoria (despues de llegar al Battle Frontier)", "Team Rocket appears randomly at one of these locations (after reaching the Battle Frontier)"),
    ("Dos Charmanders Radiantes equipados con Charizarita X e Y", "Two Radiant Charmanders holding Charizardite X & Y"),
    ("equipado con la Cemeruptnita", "holding Cameruptite"),
    ("equipados con ", "holding "),
    ("equipado con ", "holding "),
    ("Radiante Shiny", "Radiant Shiny"),
    ("con factor Gigamax", "with Gigantamax factor"),
    ("con Battle Bound", "with Battle Bond"),
    ("Pikachus con gorra", "Cap Pikachus"),
    ("Un fosil de Unova", "A Unova Fossil"),
    ("un fosil de Unova", "a Unova Fossil"),
    ("En la ", "In "),
    ("En el ", "In "),
    (" y ", " & "),
]


def _to_english(text: str) -> str:
    """Translate leftover Spanish wiki location/obtention phrases into English."""
    if not text:
        return text
    out = text.strip()
    for src, dst in _ES_REPLACEMENTS:
        if src in out:
            out = out.replace(src, dst)
    return re.sub(r"\s{2,}", " ", out).strip()


def _parse_rom_item_sources() -> Tuple[Dict[str, List[str]], List[Dict[str, Any]]]:
    """Parse Poké Marts (2.3) and Overworld Item Balls (2.4) from TRAINERS_AND_ITEMS.md."""
    sources: Dict[str, List[str]] = {}
    overworld_balls: List[Dict[str, Any]] = []
    if not os.path.exists(TRAINERS_ITEMS_MD):
        return sources, overworld_balls

    text = open(TRAINERS_ITEMS_MD, encoding="utf-8").read()

    mode = None
    for ln in text.splitlines():
        if ln.startswith("### 2.3 Poké Marts"):
            mode = "marts"
            continue
        if ln.startswith("### 2.4 Overworld Item Balls"):
            mode = "balls"
            continue
        if mode and (ln.startswith("## ") or ln.startswith("### ")):
            mode = None
            continue
        if not mode or not ln.startswith("|"):
            continue

        cols = [c.strip().strip("`") for c in ln.split("|")[1:-1]]
        if not cols or cols[0] in ("Region", "---") or cols[0].startswith("---"):
            continue

        if mode == "marts" and len(cols) >= 4:
            region, map_name, _ptr, inv_str = cols[:4]
            for raw_item in inv_str.split(","):
                iname = raw_item.strip()
                if iname:
                    sources.setdefault(iname.lower(), []).append(f"Poké Mart ({region}): {map_name}")
        elif mode == "balls" and len(cols) >= 6:
            region, map_name, coords, iname, qty, flag_s = cols[:6]
            if iname and iname != "---":
                sources.setdefault(iname.lower(), []).append(f"Overworld ({region}): {map_name} {coords} (×{qty})")
                cx, cy = 0, 0
                cm = re.search(r"\((\d+),\s*(\d+)\)", coords)
                if cm:
                    cx, cy = int(cm.group(1)), int(cm.group(2))
                overworld_balls.append({
                    "map_label": map_name,
                    "region": region,
                    "x": cx,
                    "y": cy,
                    "item_name": iname,
                    "qty": qty,
                    "flag": flag_s,
                })
    return sources, overworld_balls


class AtlasRepository:
    """In-memory indexed repository of all Quetzal ROM, DB, and Wiki data."""

    def __init__(self) -> None:
        conn = _ro_conn()
        self.pokemon_rows = [dict(r) for r in conn.execute("SELECT * FROM pokemon ORDER BY national_dex_num, id").fetchall()]
        self.by_species_id: Dict[int, Dict[str, Any]] = {r["id"]: r for r in self.pokemon_rows}
        self.sp_by_name: Dict[str, Dict[str, Any]] = {}
        self.nat_to_forms: Dict[int, List[Dict[str, Any]]] = {}
        self.base_nat_entries: List[Dict[str, Any]] = []
        seen_nat: Set[int] = set()

        for r in self.pokemon_rows:
            nat = r["national_dex_num"]
            if nat <= 0:
                continue
            nm_low = r["name"].lower()
            if nm_low not in self.sp_by_name:
                self.sp_by_name[nm_low] = r
            self.nat_to_forms.setdefault(nat, []).append(r)
            if nat not in seen_nat:
                seen_nat.add(nat)
                self.base_nat_entries.append(r)

        for nat, forms in self.nat_to_forms.items():
            base_id = forms[0]["id"]
            for f in forms:
                f["form_label"] = get_form_label(f["id"], nat, base_id, f["type1"], f["type2"])
                f["sprite_id"] = resolve_pokemon_sprite_id(f["id"], nat)

        self.legendaries = [dict(r) for r in conn.execute("SELECT * FROM legendaries ORDER BY species_id").fetchall()]
        self.leg_by_nat = {r["species_id"]: r for r in self.legendaries}

        self.megas = [dict(r) for r in conn.execute("SELECT * FROM permanent_megas ORDER BY species_id").fetchall()]
        self.mega_by_sp = {r["species_id"]: r for r in self.megas}
        self.mega_by_base: Dict[int, List[Dict[str, Any]]] = {}
        for m in self.megas:
            self.mega_by_base.setdefault(m["base_species_id"], []).append(m)

        # Primary wild locations summary per species_id
        self.enc_by_sp: Dict[int, List[Dict[str, Any]]] = {}
        for r in conn.execute(
            "SELECT species_id, region, location_name, method, MIN(min_level) as min_lv, MAX(max_level) as max_lv, MAX(chance) as chance "
            "FROM encounters GROUP BY species_id, region, location_name, method ORDER BY chance DESC"
        ).fetchall():
            self.enc_by_sp.setdefault(r["species_id"], []).append(dict(r))

        self.evolutions = [dict(r) for r in conn.execute("SELECT * FROM evolutions ORDER BY pokemon_id, target_id").fetchall()]
        self.items = [dict(r) for r in conn.execute("SELECT * FROM items ORDER BY id").fetchall()]
        self.moves = [dict(r) for r in conn.execute("SELECT * FROM moves ORDER BY id").fetchall()]
        self.maps = [dict(r) for r in conn.execute("SELECT id, map_group, map_num, name, region, mapsec, mapsec_x, mapsec_y, mapsec_w, mapsec_h, width, height, connections_json, warps_json FROM maps ORDER BY map_group, map_num").fetchall()]
        self.major_bosses = [dict(r) for r in conn.execute("SELECT * FROM trainers ORDER BY id").fetchall()]
        self.trainers_full = [dict(r) for r in conn.execute("SELECT * FROM trainers_full ORDER BY id").fetchall()]
        self.boss_pokemon = [dict(r) for r in conn.execute("SELECT * FROM boss_pokemon ORDER BY species_id, id").fetchall()]
        conn.close()

        # Load wiki_data.json (Special Trainers, Items, Mechanics, Game Modes)
        self.wiki_cards: List[Dict[str, Any]] = []
        if os.path.exists(WIKI_DATA_PATH):
            self.wiki_cards = json.load(open(WIKI_DATA_PATH, encoding="utf-8")).get("cards", [])

        self.rom_item_sources, self.overworld_balls = _parse_rom_item_sources()
        self._resolve_overworld_ball_maps()
        self._build_items_catalog()
        self._build_special_trainers()

    def _resolve_overworld_ball_maps(self) -> None:
        item_id_by_name = {it["name"].lower(): it["id"] for it in self.items}
        map_lookup: Dict[tuple[str, str], tuple[int, int]] = {}
        map_by_name: Dict[str, tuple[int, int]] = {}
        for m in self.maps:
            nm = re.sub(r"[^a-z0-9]", "", (m["name"] or "").lower())
            reg = (m["region"] or "Hoenn").lower()
            map_lookup.setdefault((nm, reg), (m["map_group"], m["map_num"]))
            map_by_name.setdefault(nm, (m["map_group"], m["map_num"]))
        for b in self.overworld_balls:
            nm = re.sub(r"[^a-z0-9]", "", b["map_label"].lower())
            reg = (b.get("region") or "Hoenn").lower()
            mg_mn = map_lookup.get((nm, reg)) or map_by_name.get(nm)
            if mg_mn:
                b["mg"], b["mn"] = mg_mn
            iid = item_id_by_name.get(b["item_name"].lower(), 1)
            b["item_id"] = iid
            b["sprite_id"] = resolve_item_sprite_id(iid, b["item_name"])

    def _build_items_catalog(self) -> None:
        wiki_item_sources: Dict[str, List[str]] = {}
        for c in self.wiki_cards:
            if c.get("section") == "Items":
                srcs = []
                for sec in c.get("sections", []):
                    for ln in sec.get("body", "").splitlines():
                        ln = ln.strip("•- ").strip()
                        if ln:
                            srcs.append(ln)
                wiki_item_sources[c["title"].lower()] = [_to_english(s) for s in srcs]

        self.items_catalog: List[Dict[str, Any]] = []
        for it in self.items:
            iid = it["id"]
            nm = it["name"]
            low = nm.lower()
            obtain: List[str] = []
            obtain.extend(wiki_item_sources.get(low, []))
            obtain.extend(self.rom_item_sources.get(low, []))
            # Deduplicate preserving order
            obtain = list(dict.fromkeys(obtain))
            self.items_catalog.append({
                "id": iid,
                "name": nm,
                "category": _classify_item(nm, iid),
                "sprite_id": resolve_item_sprite_id(iid, nm),
                "obtain": obtain,
            })

    def _build_special_trainers(self) -> None:
        # Optional reward lookup from wiki_cards (English-cleaned)
        reward_by_key: Dict[str, str] = {}
        for c in self.wiki_cards:
            if c.get("section") != "Trainers":
                continue
            tr = c.get("trainer") or {}
            base_nm = re.sub(r"\([^)]*\)", "", c["title"]).strip()
            k = re.sub(r"[^a-z0-9]", "", base_nm.lower())
            rw = _to_english(tr.get("reward") or "")
            if k and rw and k not in reward_by_key:
                reward_by_key[k] = rw

        self.special_trainers: List[Dict[str, Any]] = []
        seen_names: Set[tuple[str, int, int]] = set()
        for tf in self.trainers_full:
            if not tf.get("is_special"):
                continue
            nm = (tf.get("name") or "").strip()
            mg = int(tf.get("map_group") or 0)
            mn = int(tf.get("map_num") or 0)
            dedup_key = (nm.lower(), mg, mn)
            if dedup_key in seen_names:
                continue
            seen_names.add(dedup_key)

            team = []
            for mon in json.loads(tf.get("party_json") or "[]"):
                sid = int(mon.get("species_id") or 0)
                sp = self.by_species_id.get(sid, {})
                nat = sp.get("national_dex_num", sid)
                team.append({
                    "id": sid,
                    "nat": nat,
                    "name": mon.get("species_name") or sp.get("name", f"#{sid}"),
                    "level": int(mon.get("level") or 0),
                    "item": mon.get("item") or "",
                    "type1": sp.get("type1", "Normal"),
                    "type2": sp.get("type2", "Normal"),
                    "sprite_id": resolve_pokemon_sprite_id(sid, nat),
                })

            gfx_id = int(tf.get("object_gfx_id") or -1)
            has_npc = gfx_id >= 0 and os.path.exists(os.path.join(NPC_SPRITES_DIR, f"{gfx_id}.png"))
            k_nm = re.sub(r"[^a-z0-9]", "", nm.lower())
            loc_str = f"{tf.get('map_name', 'Unknown')} ({tf.get('region', 'Hoenn')})"
            self.special_trainers.append({
                "name": nm.title(),
                "title": nm.title(),
                "trainer_id": tf.get("trainer_id"),
                "npc_gfx_id": gfx_id if has_npc else None,
                "sprite": f"{gfx_id}.png" if has_npc else "",
                "location": loc_str,
                "map_group": mg,
                "map_num": mn,
                "x": int(tf.get("x") or 0),
                "y": int(tf.get("y") or 0),
                "level_max": int(tf.get("level_max") or 0),
                "reward": reward_by_key.get(k_nm, "Special Trainer Battle / Story Event"),
                "team": team,
            })

    def read_save_state(self, save_path: str = DEFAULT_SAV_PATH) -> Dict[str, Any]:
        p = DexNavSaveParser(save_path, DB_PATH)
        p.load()
        info = p.get_player_info()
        sb1 = p.get_save_block1()
        lo = struct.unpack_from("<H", sb1, 0x3EA)[0]
        hi = sb1[0x3EC]
        eggs_hatched = ((hi << 12) | (lo >> 4)) & 0xFFFFF

        party_raw = p.get_party_pokemon()
        boxes_raw = p.get_box_pokemon()
        nat_caught = p.get_pokedex_bitfield_natdex()
        nat_seen = p.get_pokedex_bitfield_seen_natdex()
        set_flags = p.get_set_flags()
        defeated_trainers = p.get_defeated_trainers()

        party_nats: Set[int] = set()
        box_nats: Set[int] = set()
        held_locs: Dict[int, List[str]] = {}

        party_out = []
        for m in party_raw:
            sid = m.get("species_id", 0)
            sp = self.by_species_id.get(sid, {})
            nat = sp.get("national_dex_num", sid)
            if nat:
                party_nats.add(nat)
            loc = f"Party Slot {m.get('slot', 1)}"
            held_locs.setdefault(nat, []).append(loc)
            party_out.append({**m, "name": sp.get("name", f"#{sid}"), "nat": nat, "sprite_id": resolve_pokemon_sprite_id(sid, nat)})

        boxes_out = []
        for m in boxes_raw:
            sid = m.get("species_id", 0)
            sp = self.by_species_id.get(sid, {})
            nat = sp.get("national_dex_num", sid)
            if nat:
                box_nats.add(nat)
            loc = f"Box {m.get('box')} Slot {m.get('slot')}"
            held_locs.setdefault(nat, []).append(loc)
            boxes_out.append({**m, "name": sp.get("name", f"#{sid}"), "nat": nat, "sprite_id": resolve_pokemon_sprite_id(sid, nat)})

        ed = QuetzalSaveEditor(save_path, DB_PATH, DEFAULT_ROM_PATH)
        bag_items = [
            {**it, "sprite_id": resolve_item_sprite_id(it["item_id"], it.get("name", ""))}
            for it in ed.list_bag_items()
        ]

        megas_unlocked = sum(1 for fid in range(0xCA7, 0xCA7 + 99) if fid in set_flags)
        return {
            "player_name": info["name"],
            "tid": info["tid"],
            "sid": info["sid"],
            "play_time": info["play_time_str"],
            "money": p.get_money(),
            "eggs_hatched": eggs_hatched,
            "player_pos": p.get_player_location(),
            "nat_caught": sorted(nat_caught),
            "nat_seen": sorted(nat_seen),
            "party_nats": sorted(party_nats),
            "box_nats": sorted(box_nats),
            "held_locs": {str(k): v for k, v in held_locs.items()},
            "party": party_out,
            "boxes": boxes_out,
            "bag": bag_items,
            "defeated_trainers": sorted(defeated_trainers),
            "set_flags": sorted(set_flags),
            "megas_unlocked": megas_unlocked,
            "league_cleared": 0x8C4 in set_flags,
        }
