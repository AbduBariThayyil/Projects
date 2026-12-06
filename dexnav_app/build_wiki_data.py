#!/usr/bin/env python3
"""Compile exported Discord guides + dexnav_database.db into clean English wiki_data.json."""

import glob
import json
import os
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Tuple

import requests

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(PROJECT_DIR, "discord_wiki_raw")
DB_PATH = os.path.join(PROJECT_DIR, "dexnav_database.db")
OUT_PATH = os.path.join(PROJECT_DIR, "wiki_data.json")
TRANS_CACHE_PATH = os.path.join(PROJECT_DIR, "wiki_translations_cache.json")

_ES_DETECT_RE = re.compile(
    r"\b(tienes|necesitas|despu[eé]s|cualquier|todos|puedes|equipar|hablar|primero|subir|entrar|salir|luego|donde|como|para|ubicaci[oó]n|recompensa|equipo|posici[oó]n|distintos|s[oó]tano|mansi[oó]n|cambio|mismos|puede|debe|solo|adem[aá]s|siguiente|antes|cuando|hacer|tener|llevar|ir|esta|este|estos|estas|una|unos|unas|del|con|los|las|por|que|sin)\b",
    re.IGNORECASE,
)

_TRANS_CACHE: Dict[str, str] = {}
if os.path.exists(TRANS_CACHE_PATH):
    try:
        _TRANS_CACHE = json.load(open(TRANS_CACHE_PATH, encoding="utf-8"))
    except Exception:
        _TRANS_CACHE = {}


def _auto_translate_es(text: str) -> str:
    """Translate remaining Spanish/Portuguese text to English via Google GTX, with local cache."""
    clean = text.strip()
    if not clean:
        return clean
    if not _ES_DETECT_RE.search(clean):
        return clean
    if clean in _TRANS_CACHE:
        return _TRANS_CACHE[clean]
    try:
        r = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "auto", "tl": "en", "dt": "t", "q": clean[:4000]},
            timeout=6,
        )
        if r.status_code == 200:
            translated = "".join(seg[0] for seg in r.json()[0] if seg and seg[0])
            if translated:
                _TRANS_CACHE[clean] = translated
                return translated
    except Exception:
        pass
    return clean

_ES_REPLACEMENTS = [
    (r"https?://discord\.com/channels/\S+", ""),
    (r"<a?:([a-zA-Z0-9_]+):\d+>", ""),
    (r":[a-zA-Z0-9_]+:", ""),
    (r"\bRecompensa\s*:", "Reward:"),
    (r"\bLocalizaci[oó]n\s*:", "Location:"),
    (r"\bUbicaci[oó]n\s*:", "Location:"),
    (r"\bEquipo\s*:", "Team:"),
    (r"\bRequisitos\s*:", "Requirements:"),
    (r"\bTeselia\b", "Unova"),
    (r"\bIsla Prima\b", "One Island"),
    (r"\bIsla Secunda\b", "Two Island"),
    (r"\bIsla Tera\b", "Three Island"),
    (r"\bIsla Quarta\b", "Four Island"),
    (r"\bIsla Inta\b", "Five Island"),
    (r"\bIsla Exta\b", "Six Island"),
    (r"\bIsla S[eé]tima\b", "Seven Island"),
    (r"\bMonte Plateado\b", "Mt. Silver"),
    (r"\bMonte Moon\b", "Mt. Moon"),
    (r"\bMonte Mortero\b", "Mt. Mortar"),
    (r"\bCueva Glaciada\b", "Icefall Cave"),
    (r"\bCueva Perdida\b", "Lost Cave"),
    (r"\bCueva Celeste\b", "Cerulean Cave"),
    (r"\bCiudad Celeste\b", "Cerulean City"),
    (r"\bCiudad Fucsia\b", "Fuchsia City"),
    (r"\bCiudad Azafr[aá]n\b", "Saffron City"),
    (r"\bCiudad Azulona\b", "Celadon City"),
    (r"\bCiudad Carm[ií]n\b", "Vermilion City"),
    (r"\bCiudad Plateada\b", "Pewter City"),
    (r"\bCiudad Verde\b", "Viridian City"),
    (r"\bPueblo Paleta\b", "Pallet Town"),
    (r"\bPueblo Lavanda\b", "Lavender Town"),
    (r"\bIsla Canela\b", "Cinnabar Island"),
    (r"\bIslas Espuma\b", "Seafoam Islands"),
    (r"\bTorre Quemada\b", "Burned Tower"),
    (r"\bTorre Campana\b", "Bell Tower"),
    (r"\bRuinas Alfa\b", "Ruins of Alph"),
    (r"\bBosque Verde\b", "Viridian Forest"),
    (r"\bBosque Encinar\b", "Ilex Forest"),
    (r"\bLago de la Furia\b", "Lake of Rage"),
    (r"\bRuta\s+", "Route "),
    (r"\b1era Posici[oó]n\b", "Slot 1"),
    (r"\bDISTINTOS\b", "DISTINCT"),
    (r"\bPok[eé]mon Psiquicos\b", "Psychic-type Pokémon"),
    (r"\bPok[eé]mon El[eé]ctricos\b", "Electric-type Pokémon"),
    (r"\bPok[eé]mon Fuego\b", "Fire-type Pokémon"),
    (r"\bPok[eé]mon Agua\b", "Water-type Pokémon"),
    (r"\bPok[eé]mon Hielo\b", "Ice-type Pokémon"),
    (r"\bPok[eé]mon Drag[oó]n\b", "Dragon-type Pokémon"),
    (r"\bde Galar\b", "(Galarian)"),
    (r"\bde Alola\b", "(Alolan)"),
    (r"\bde Hisui\b", "(Hisuian)"),
    (r"\bde Paldea\b", "(Paldean)"),
    (r"\bEntrada\b", "Entrance"),
    (r"\bExterior\b", "Exterior"),
    (r"\bZona de Nieve\b", "Snow Area"),
    (r"\bCambio su recompensa en la\b", "Reward updated in"),
    (r"\bCambió su recompensa en la\b", "Reward updated in"),
    (r"\bEn\s+([A-Z])", r"In \1"),
]

_GAME_MODES_CURATED = [
    {
        "title": "Normal Mode",
        "sprite_id": 25,
        "sprite_nat": 25,
        "preview": "Standard Quetzal progression with expanded starters & full Hoenn/Kanto/Johto story",
        "sections": [
            {"heading": "Overview", "body": "Classic Pokémon Quetzal experience with all generations (Gen 1–10), Mega Evolution, Z-Moves, Dynamax, Terastallization, and full difficulty customization."},
            {"heading": "Starters & Perks", "body": "Choose from an expanded pool of starters across generations. Standard encounter tables, gym progression, and post-game Legendaries/Megas apply."},
        ],
    },
    {
        "title": "Randomizer Mode",
        "sprite_id": 151,
        "sprite_nat": 151,
        "preview": "100% randomized starters, wild encounters, trainer teams, items & abilities",
        "sections": [
            {"heading": "Overview", "body": "Randomizes wild Pokémon across all 1,034+ species, starter choices (100% random), trainer battles, abilities, and/or items depending on your New Game setup."},
            {"heading": "Notes", "body": "Recommended for replayability. Note that some static/wild-dependent requirements may vary depending on randomization settings."},
        ],
    },
    {
        "title": "Nuzlocke Mode",
        "sprite_id": 292,
        "sprite_nat": 292,
        "preview": "Permadeath on faint & first-encounter-per-route rules built into the ROM",
        "sections": [
            {"heading": "Core Rules", "body": "• Only the first wild Pokémon encountered on each route/area can be caught.\n• If a Pokémon faints, it is permanently unusable (sent to the graveyard / boxed).\n• Blacking out ends the challenge."},
        ],
    },
    {
        "title": "Cheat Mode",
        "sprite_id": 493,
        "sprite_nat": 493,
        "preview": "Unlocks the in-game Cheat Menu for instant items, levels, shinies & debugging",
        "sections": [
            {"heading": "Overview", "body": "Enables the built-in Quetzal Cheat Menu in the Start/Bag menu for spawning items, editing levels/IVs/EVs, forcing Shiny/Radiant spawns, and testing teams."},
            {"heading": "Warning", "body": "Cheat Mode saves are excluded from official Discord speedrun/event rankings and bug reports."},
        ],
    },
    {
        "title": "Shinylocke Mode",
        "sprite_id": 130,
        "sprite_nat": 130,
        "preview": "Nuzlocke variant where only Shiny Pokémon may be caught and used",
        "sections": [
            {"heading": "Rules", "body": "Combines Nuzlocke permadeath with Shiny-only catching rules. Pairs well with DexNav chaining and Quetzal's boosted Shiny/Radiant odds."},
        ],
    },
    {
        "title": "Radiantlocke Mode",
        "sprite_id": 250,
        "sprite_nat": 250,
        "preview": "Nuzlocke variant focused on Quetzal's ultra-rare Radiant Pokémon",
        "sections": [
            {"heading": "Rules", "body": "Only Radiant-variant Pokémon (Quetzal's custom golden/prismatic tier above Shiny) may be used under Nuzlocke rules."},
        ],
    },
    {
        "title": "Monotype Mode",
        "sprite_id": 133,
        "sprite_nat": 133,
        "preview": "Restricts your entire playthrough to Pokémon sharing a single chosen Type",
        "sections": [
            {"heading": "Rules", "body": "Every Pokémon on your team must share the chosen type (either as primary or secondary type)."},
        ],
    },
    {
        "title": "Randomtype Mode",
        "sprite_id": 352,
        "sprite_nat": 352,
        "preview": "Assigns a random Monotype restriction for your run",
        "sections": [
            {"heading": "Rules", "body": "At the start of the run, a random type is rolled and your team is restricted to Pokémon of that type."},
        ],
    },
    {
        "title": "Randomlocke Mode",
        "sprite_id": 175,
        "sprite_nat": 175,
        "preview": "Full Randomizer + Nuzlocke permadeath combined",
        "sections": [
            {"heading": "Rules", "body": "Combines Randomizer encounter/trainer randomization with strict Nuzlocke fainting and per-route catching limits."},
        ],
    },
    {
        "title": "Variety Mode",
        "sprite_id": 132,
        "sprite_nat": 132,
        "preview": "Expanded encounter variety & balanced mixed-generation pools",
        "sections": [
            {"heading": "Overview", "body": "Increases route encounter diversity so every area features a wide variety of species across generations."},
        ],
    },
    {
        "title": "Mirror Mode",
        "sprite_id": 202,
        "sprite_nat": 202,
        "preview": "Mirror-team / mirrored battle ruleset for tactical runs",
        "sections": [
            {"heading": "Overview", "body": "Applies mirrored team/battle modifiers for an extra strategic challenge."},
        ],
    },
    {
        "title": "Glasslocke Mode",
        "sprite_id": 718,
        "sprite_nat": 718,
        "preview": "High-risk Nuzlocke variant with strict survival & resource limits",
        "sections": [
            {"heading": "Overview", "body": "Hardcore challenge ruleset designed for experienced Quetzal players seeking maximum difficulty."},
        ],
    },
]


def _translate_es(text: str) -> str:
    for pat, repl in _ES_REPLACEMENTS:
        text = re.sub(pat, repl, text)
    return re.sub(r"[ \t]+", " ", text).strip()


def _extract_us_block(content: str) -> str:
    """Extract only the English (🇺🇸) section from a multilingual Discord message."""
    if "🇺🇸" not in content:
        return ""
    part = content.split("🇺🇸", 1)[1]
    for stop_flag in ("🇧🇷", "🇪🇸", "🇫🇷", "---- 🇧🇷", "---- 🇪🇸"):
        if stop_flag in part:
            part = part.split(stop_flag, 1)[0]
    part = re.sub(r"^[-\s]+", "", part)
    part = re.sub(r"[-\s]+$", "", part)
    part = re.sub(r"<a?:([a-zA-Z0-9_]+):\d+>", "", part)
    part = re.sub(r":[a-zA-Z0-9_]+:", "", part)
    part = re.sub(r"https?://discord\.com/channels/\S+", "", part)
    return part.strip()


def _clean_title(raw: str) -> str:
    t = re.sub(r"<a?:([a-zA-Z0-9_]+):\d+>", "", raw)
    t = re.sub(r":[a-zA-Z0-9_]+:", "", t)
    t = re.sub(r"[#*`_~]+", "", t)
    t = re.sub(r"^[^\w(]+|[^\w)]+$", "", t.strip())
    return _translate_es(t)


def _load_db_lookups() -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    sp_by_name: Dict[str, Dict[str, Any]] = {}
    items: List[Dict[str, Any]] = []
    legs: List[Dict[str, Any]] = []
    megas: List[Dict[str, Any]] = []
    if not os.path.exists(DB_PATH):
        return sp_by_name, items, legs, megas
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    for r in conn.execute("SELECT id, national_dex_num, name, type1, type2 FROM pokemon ORDER BY id ASC").fetchall():
        nm = r["name"].lower()
        if nm not in sp_by_name:
            sp_by_name[nm] = dict(r)
    for r in conn.execute("SELECT * FROM items ORDER BY id ASC").fetchall():
        items.append(dict(r))
    for r in conn.execute("SELECT * FROM legendaries ORDER BY species_id ASC").fetchall():
        legs.append(dict(r))
    for r in conn.execute("SELECT * FROM permanent_megas ORDER BY species_id ASC").fetchall():
        megas.append(dict(r))
    conn.close()
    return sp_by_name, items, legs, megas


def _guess_sprite(title: str, sp_by_name: Dict[str, Dict[str, Any]]) -> Tuple[Optional[int], int]:
    low = title.lower()
    for word in re.split(r"[\s|\-—/()]+", low):
        if word in sp_by_name:
            sp = sp_by_name[word]
            return sp["id"], sp["national_dex_num"]
    return None, 0


def build() -> Dict[str, Any]:
    sp_by_name, db_items, db_legs, db_megas = _load_db_lookups()
    cards: List[Dict[str, Any]] = []
    item_obtain: Dict[str, List[str]] = {}

    # 1. Mechanics (extract English Q&A blocks from mecanicas threads)
    mech_map = {
        "1320205906029314139": ("Mega Evolution", 900, 6, "How to get the Mega Ring, Mega Stones & Mega Evolve"),
        "1320234214549094513": ("Z-Moves", 1185, 800, "Z-Power Ring & where to buy Z-Crystals in Slateport City"),
        "1320557237927805051": ("Dynamax / Gigantamax", 1435, 6, "How to unlock the Dynamax Band (Post-Game Leon & Cheat Mode)"),
        "1320561262001782804": ("Terastallization", 1024, 1024, "Tera Orb, Tera Shards in Slateport/Port City & changing Tera Types"),
        "1320565269126709330": ("Quetzal Mechanics", 384, 384, "Automatic Fishing, Rods (Old/Good/Super) & Quetzal-exclusive features"),
    }
    for path in sorted(glob.glob(os.path.join(RAW_DIR, "*mecanicas - *.json"))):
        d = json.load(open(path, encoding="utf-8"))
        cid = str(d.get("channel", {}).get("id", ""))
        if cid not in mech_map:
            continue
        title, sp_id, sp_nat, preview = mech_map[cid]
        sections: List[Dict[str, Any]] = []
        for m in d.get("messages", []):
            us = _extract_us_block(m.get("content") or "")
            if not us:
                continue
            # Clean up Question n1 / A: formatting
            lines = [ln.strip() for ln in us.splitlines() if ln.strip()]
            heading = ""
            body_lines: List[str] = []
            for ln in lines:
                if ln.startswith("# "):
                    heading = ln[2:].strip()
                elif re.match(r"^(?:📝\s*)?Question\s+n?\d*:?", ln, re.IGNORECASE):
                    continue
                elif not heading and ln.endswith("?"):
                    heading = ln.lstrip("📝 ").strip()
                else:
                    body_lines.append(ln.lstrip("📝 ").strip())
            body_txt = "\n".join(body_lines).strip()
            atts = [a.get("url") for a in m.get("attachments", []) if a.get("url") and any(a.get("fileName", "").lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"))]
            if body_txt or atts:
                sections.append({"heading": heading or title, "body": body_txt, "images": atts})
        if sections:
            cards.append({
                "title": title,
                "section": "Mechanics",
                "subtitle": f"{len(sections)} Q&A guides",
                "preview": preview,
                "sprite_id": sp_id,
                "sprite_nat": sp_nat,
                "sections": sections,
            })

    # 2. Game Modes (curated English)
    for gm in _GAME_MODES_CURATED:
        cards.append({
            "title": gm["title"],
            "section": "Game Modes",
            "subtitle": "Game Mode",
            "preview": gm["preview"],
            "sprite_id": gm["sprite_id"],
            "sprite_nat": gm["sprite_nat"],
            "sections": gm["sections"],
        })

    # 3. Trainers (105 Special Trainers)
    for path in sorted(glob.glob(os.path.join(RAW_DIR, "*entrenadores - *.json"))):
        d = json.load(open(path, encoding="utf-8"))
        msgs = d.get("messages", [])
        if not msgs:
            continue
        title = _clean_title(d.get("channel", {}).get("name", ""))
        reward = ""
        location = ""
        team: List[Dict[str, Any]] = []
        notes: List[str] = []
        images: List[str] = []

        for idx, m in enumerate(msgs):
            for a in m.get("attachments", []):
                if a.get("url") and any(a.get("fileName", "").lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif")):
                    images.append(a["url"])
            txt = _translate_es((m.get("content") or "").strip())
            if not txt:
                continue
            lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            mode = None
            has_kw = False
            for ln in lines:
                low = ln.lower()
                if low.startswith("reward:"):
                    has_kw = True
                    mode = "reward"
                    v = ln.split(":", 1)[1].strip()
                    if v:
                        reward = v.rstrip(".")
                elif low.startswith("location:"):
                    has_kw = True
                    mode = "location"
                    v = ln.split(":", 1)[1].strip()
                    if v:
                        location = v.rstrip(".")
                elif low.startswith("team:"):
                    has_kw = True
                    mode = "team"
                    v = ln.split(":", 1)[1].strip()
                    for part in re.split(r"[,/]", v):
                        cand = part.strip(" :-.").lower()
                        if cand in sp_by_name:
                            team.append(sp_by_name[cand])
                elif mode == "reward" and not reward:
                    reward = ln.rstrip(".")
                    mode = None
                elif mode == "location" and not location:
                    location = ln.rstrip(".")
                    mode = None
                elif mode == "team":
                    cand = ln.rstrip(":.").split("(")[0].strip().lower()
                    if cand in sp_by_name:
                        team.append(sp_by_name[cand])
            if not has_kw or idx > 0:
                if idx > 0 or not team:
                    notes.append(txt)

        if reward:
            loc_str = f" ({location})" if location else ""
            item_obtain.setdefault(reward, []).append(f"Defeat {title}{loc_str}")

        ace = team[0] if team else None
        prev_parts = []
        if reward:
            prev_parts.append(f"Reward: {reward}")
        if location:
            prev_parts.append(location)
        cards.append({
            "title": title,
            "section": "Trainers",
            "subtitle": f"{len(team)} Pokémon" if team else "Special Trainer",
            "preview": " · ".join(prev_parts) or "Special Trainer battle",
            "sprite_id": ace["id"] if ace else None,
            "sprite_nat": ace["national_dex_num"] if ace else 0,
            "trainer": {
                "location": location,
                "reward": reward,
                "team": team,
                "notes": notes,
                "images": images,
            },
        })

    # 4. Legendaries (Hoenn DB + Kanto/Johto Discord exports)
    seen_leg_titles = set()
    for leg in db_legs:
        sp = sp_by_name.get(leg["name"].lower())
        cards.append({
            "title": f"{leg['name']} (Hoenn)",
            "section": "Legendaries",
            "subtitle": f"{leg['generation']} · {leg['level']}",
            "preview": leg["location"],
            "sprite_id": leg["species_id"],
            "sprite_nat": sp["national_dex_num"] if sp else leg["species_id"],
            "sections": [
                {"heading": "Location", "body": leg["location"], "accent": "#38BDF8"},
                {"heading": "Requirements", "body": leg["requirements"], "accent": "#F59E0B"},
            ],
        })
        seen_leg_titles.add(leg["name"].lower())

    for region_label, pat in [("Kanto", "*legends-kanto - *.json"), ("Johto", "*legends-johto - *.json")]:
        for path in sorted(glob.glob(os.path.join(RAW_DIR, pat))):
            d = json.load(open(path, encoding="utf-8"))
            msgs = d.get("messages", [])
            if not msgs:
                continue
            raw_title = _clean_title(d.get("channel", {}).get("name", ""))
            title = f"{raw_title} ({region_label})"
            sp_id, sp_nat = _guess_sprite(raw_title, sp_by_name)
            sections = []
            preview = f"{region_label} Legendary"
            for m in msgs:
                raw_c = (m.get("content") or "").strip()
                us = _extract_us_block(raw_c) if "🇺🇸" in raw_c else _translate_es(raw_c)
                if not us:
                    continue
                if preview == f"{region_label} Legendary":
                    for ln in us.splitlines():
                        cl = ln.strip("-•* ").strip()
                        if cl:
                            preview = cl[:90]
                            break
                atts = [a.get("url") for a in m.get("attachments", []) if a.get("url") and any(a.get("fileName", "").lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"))]
                sections.append({"heading": f"{region_label} Guide", "body": us, "images": atts, "accent": "#F59E0B"})
            if sections:
                cards.append({
                    "title": title,
                    "section": "Legendaries",
                    "subtitle": f"{region_label} Legendary",
                    "preview": preview,
                    "sprite_id": sp_id,
                    "sprite_nat": sp_nat,
                    "sections": sections,
                })

    # 5. Megas (Kanto / Johto Discord exports + Hoenn DB)
    kj_megas: Dict[str, List[str]] = {}
    for path in sorted(glob.glob(os.path.join(RAW_DIR, "*megas-kanto-johto - *.json"))):
        d = json.load(open(path, encoding="utf-8"))
        nm = _clean_title(d.get("channel", {}).get("name", ""))
        locs = [_translate_es(m.get("content", "").strip()) for m in d.get("messages", []) if m.get("content", "").strip()]
        if locs:
            kj_megas[nm.lower()] = locs

    for mg in db_megas:
        base_nm = mg["base_name"]
        disp = mg["display_name"]
        sections = [
            {"heading": "Hoenn Trial Location", "body": f"{mg['map_name']} (5% Lv.100 encounter) → Unlimited Lv.50 in Artisan Cave (24, 99)", "accent": "#38BDF8"},
            {"heading": "Party Requirement", "body": f"Lead: {base_nm} (#{mg['base_species_id']}) + all 6 party Pokémon sharing {mg['type1']}/{mg['type2']}", "accent": "#FCD34D"},
        ]
        # Match Kanto/Johto locations if present
        key_match = disp.replace("Mega ", "").replace("Primal ", "").lower()
        if key_match in kj_megas:
            sections.append({"heading": "Kanto / Johto Locations", "body": "\n".join(kj_megas[key_match]), "accent": "#EC4899"})
        cards.append({
            "title": disp,
            "section": "Megas",
            "subtitle": "Permanent Mega Unlock",
            "preview": f"Hoenn: {mg['map_name']} · Lead {base_nm} + 6 {mg['type1']}",
            "sprite_id": mg["species_id"],
            "sprite_nat": sp_by_name.get(base_nm.lower(), {}).get("national_dex_num", mg["base_species_id"]),
            "sections": sections,
        })

    # 6. Items (Trainer rewards + Mechanic key items)
    item_obtain.setdefault("Mega Ring", []).append("Automatically placed in your Bag at the start of the game")
    item_obtain.setdefault("Mega Stones", []).append("Bought/obtained in Slateport City or unlocked via Permanent Mega trials")
    item_obtain.setdefault("Z-Power Ring", []).append("Automatically placed in your Bag at the start of the game")
    item_obtain.setdefault("Z-Crystals", []).append("Purchased in Slateport City")
    item_obtain.setdefault("Dynamax Band", []).append("Post-Game: Defeat Leon (or enable Cheat Mode)")
    item_obtain.setdefault("Tera Orb", []).append("Post-Game: Defeat Liko (or enable Cheat Mode)")
    item_obtain.setdefault("Tera Shards", []).append("Talk to the Chef in Slateport / Port City")
    item_obtain.setdefault("Old Rod", []).append("Dewford Town — Fisherman next to the Gym")

    for iname, srcs in sorted(item_obtain.items()):
        cards.append({
            "title": iname,
            "section": "Items",
            "subtitle": f"{len(srcs)} obtain method{'s' if len(srcs) != 1 else ''}",
            "preview": "; ".join(srcs),
            "sprite_id": None,
            "sprite_nat": 0,
            "sections": [
                {"heading": "How to Obtain", "body": "\n".join(f"• {s}" for s in srcs), "accent": "#14B8A6"},
            ],
        })

    # Auto-translate any remaining Spanish/Portuguese bodies & previews in parallel
    to_translate: List[str] = []
    for c in cards:
        if c.get("preview") and _ES_DETECT_RE.search(c["preview"]):
            to_translate.append(c["preview"])
        for sec in c.get("sections", []):
            if sec.get("body") and _ES_DETECT_RE.search(sec["body"]):
                to_translate.append(sec["body"])
        if "trainer" in c:
            for nt in c["trainer"].get("notes", []):
                if _ES_DETECT_RE.search(nt):
                    to_translate.append(nt)
    uniq_to_trans = [t for t in dict.fromkeys(to_translate) if t not in _TRANS_CACHE]
    if uniq_to_trans:
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(_auto_translate_es, uniq_to_trans))
        with open(TRANS_CACHE_PATH, "w", encoding="utf-8") as tf:
            json.dump(_TRANS_CACHE, tf, ensure_ascii=False, indent=2)

    for c in cards:
        if c.get("preview"):
            c["preview"] = _auto_translate_es(c["preview"])
        for sec in c.get("sections", []):
            if sec.get("body"):
                sec["body"] = _auto_translate_es(sec["body"])
        if "trainer" in c:
            c["trainer"]["notes"] = [_auto_translate_es(nt) for nt in c["trainer"].get("notes", [])]

    # Build search_blob for every card
    for c in cards:
        parts = [c["title"], c["section"], c.get("preview", "")]
        for sec in c.get("sections", []):
            parts.append(sec.get("heading", ""))
            parts.append(sec.get("body", ""))
        if "trainer" in c:
            tr = c["trainer"]
            parts.extend([tr.get("location", ""), tr.get("reward", "")])
            parts.extend(m["name"] for m in tr.get("team", []))
        c["search_blob"] = "\n".join(parts).lower()

    out = {"cards": cards}
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(f"Compiled {len(cards)} Wiki cards -> {OUT_PATH}")
    return out


if __name__ == "__main__":
    build()
