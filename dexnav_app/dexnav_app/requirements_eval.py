"""Live save-state evaluation & wild helper suggestions for Legendary and Mega requirements."""

import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from .sticky_card import _extract_legendary_party

_TYPE_NAMES = (
    "Normal", "Fire", "Water", "Grass", "Electric", "Ice", "Fighting", "Poison",
    "Ground", "Flying", "Psychic", "Bug", "Rock", "Ghost", "Dragon", "Dark", "Steel", "Fairy",
)

_GEN_BOUNDS = {
    1: (1, 151),
    2: (152, 251),
    3: (252, 386),
    4: (387, 493),
    5: (494, 649),
    6: (650, 721),
    7: (722, 809),
    8: (810, 905),
    9: (906, 1025),
}

_REQUIRED_SPECIES_NATS = {
    "xerneas": 716,
    "yveltal": 717,
    "articuno": 144,
    "zapdos": 145,
    "moltres": 146,
    "regirock": 377,
    "regice": 378,
    "registeel": 379,
    "regidrago": 895,
    "regieleki": 894,
    "groudon": 383,
    "kyogre": 382,
    "reshiram": 643,
    "zekrom": 644,
    "tornadus": 641,
    "thundurus": 642,
    "landorus": 645,
    "dialga": 483,
    "palkia": 484,
    "giratina": 487,
    "raikou": 243,
    "entei": 244,
    "suicune": 245,
    "lugia": 249,
    "ho-oh": 250,
    "cobalion": 638,
    "terrakion": 639,
    "virizion": 640,
    "wailord": 321,
    "relicanth": 369,
}

_CHECK_MOVES = ("Wish", "Surf", "Dive", "Flash", "Rock Smash", "Dig", "Waterfall", "Strength")

# Exact NatDex IDs accepted by ROM function IsSpeciesLegendaryOrMythical (0x081bab98)
_LEGENDARY_MYTHICAL_NATS = frozenset(
    list(range(144, 147)) + [150, 151]
    + list(range(243, 246)) + list(range(249, 252))
    + list(range(377, 387))
    + list(range(480, 495))
    + list(range(638, 650))
    + list(range(716, 722)) + [772, 773]
    + list(range(785, 810))
    + list(range(888, 899))
)


def get_party_slots(snapshot: Any, by_species_id: Dict[int, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return active party Pokémon sorted by slot 1..6 with species metadata."""
    party: List[Dict[str, Any]] = []
    for sid, instances in snapshot.held_instances.items():
        sp = by_species_id.get(sid, {})
        for inst in instances:
            if not inst.get("is_party"):
                continue
            loc = inst.get("loc", "")
            m = re.search(r"Party Slot (\d+)", loc)
            slot_num = int(m.group(1)) if m else 99
            party.append({
                "slot": slot_num,
                "species_id": sid,
                "national_dex_num": sp.get("national_dex_num", sid),
                "name": sp.get("name", f"#{sid}"),
                "type1": sp.get("type1", ""),
                "type2": sp.get("type2", ""),
                "level": inst.get("level", 1),
                "moves": [str(mv).lower() for mv in (inst.get("moves") or [])],
            })
    party.sort(key=lambda x: x["slot"])
    return party


def _find_wild_helpers(
    ro_conn: sqlite3.Connection,
    cache: Dict[str, List[str]],
    move_name: Optional[str] = None,
    types: Optional[List[str]] = None,
    limit: int = 5,
) -> List[str]:
    """Query up to 5 wild Pokémon matching a required move or type."""
    key = f"{move_name or ''}|{'/'.join(types or [])}"
    if key in cache:
        return cache[key]

    cur = ro_conn.cursor()
    results: List[str] = []
    if move_name:
        rows = cur.execute(
            """
            SELECT p.name, e.location_name, MIN(e.min_level), MAX(e.max_level)
            FROM learnsets l
            JOIN pokemon p ON l.pokemon_id = p.id
            JOIN encounters e ON e.species_id = p.id
            WHERE LOWER(l.move_name) = LOWER(?)
            GROUP BY p.national_dex_num
            ORDER BY MAX(e.chance) DESC, p.national_dex_num ASC
            LIMIT ?
            """,
            (move_name, limit),
        ).fetchall()
        for nm, loc, min_l, max_l in rows:
            lv = f"Lv.{min_l}" if min_l == max_l else f"Lv.{min_l}–{max_l}"
            results.append(f"{nm} ({loc} · {lv})")
    elif types:
        placeholders = ",".join("?" for _ in types)
        lowered = [t.lower() for t in types]
        rows = cur.execute(
            f"""
            SELECT p.name, e.location_name, MIN(e.min_level), MAX(e.max_level)
            FROM pokemon p
            JOIN encounters e ON e.species_id = p.id
            WHERE LOWER(p.type1) IN ({placeholders}) OR LOWER(p.type2) IN ({placeholders})
            GROUP BY p.national_dex_num
            ORDER BY MAX(e.chance) DESC, p.national_dex_num ASC
            LIMIT ?
            """,
            (*lowered, *lowered, limit),
        ).fetchall()
        for nm, loc, min_l, max_l in rows:
            lv = f"Lv.{min_l}" if min_l == max_l else f"Lv.{min_l}–{max_l}"
            results.append(f"{nm} ({loc} · {lv})")

    cache[key] = results
    return results


def _format_summary(checks: List[Tuple[str, Optional[bool]]]) -> str:
    checkable = [c for c in checks if c[1] is not None]
    if not checkable:
        return ""
    done = sum(1 for _, ok in checkable if ok)
    total = len(checkable)
    rem = total - done
    if rem == 0:
        return f"All {total} requirements done ✓"
    return f"{done}/{total} requirements done · {rem} more to go"


def evaluate_legendary_requirements(
    leg: Dict[str, Any],
    snapshot: Any,
    by_species_id: Dict[int, Dict[str, Any]],
    ro_conn: sqlite3.Connection,
    wild_cache: Dict[str, List[str]],
) -> Dict[str, Any]:
    """Split Location, Party Requirements, Checklist & Wild Helpers for a Legendary."""
    req = (leg.get("requirements") or "").strip()
    req_low = req.lower()
    party = get_party_slots(snapshot, by_species_id)
    checks: List[Tuple[str, Optional[bool]]] = []

    # 1. League / Progression
    if "post-league" in req_low or "beat the league" in req_low:
        checks.append(("Beat the Pokémon League", 0x8C4 in snapshot.set_flags))
    elif "pre-league" in req_low:
        checks.append(("Pre-League accessible", True))

    # 2. Required caught Pokémon (exclude self)
    self_nat = leg.get("species_id")
    if "catch" in req_low or "defeat/catch" in req_low:
        for nm, nat in _REQUIRED_SPECIES_NATS.items():
            if nat == self_nat:
                continue
            if re.search(rf"\b{re.escape(nm)}\b", req_low):
                checks.append((f"Catch {nm.title()}", nat in snapshot.nat_caught))

    # 3. Party Type requirement (e.g. "6 Electric-type Pokémon" or "4 Fighting-types")
    req_types: List[str] = []
    m_type = re.search(r"(\d+)\s+([A-Za-z]+)-types?\b", req, re.IGNORECASE)
    if m_type:
        needed_n = int(m_type.group(1))
        t_raw = m_type.group(2).capitalize()
        if t_raw in _TYPE_NAMES:
            req_types.append(t_raw)
            have_n = sum(1 for m in party if t_raw in (m["type1"], m["type2"]))
            checks.append((f"{needed_n} {t_raw}-type Pokémon in party ({have_n}/{needed_n})", have_n >= needed_n))

    # 4. Party Generation requirement (e.g. "6 Gen 6 Pokémon")
    m_gen = re.search(r"(\d+)\s+Gen\s+(\d+)\s+Pok[eé]mon", req, re.IGNORECASE)
    if m_gen:
        needed_n = int(m_gen.group(1))
        gen_num = int(m_gen.group(2))
        lo, hi = _GEN_BOUNDS.get(gen_num, (0, 0))
        have_n = sum(1 for m in party if lo <= m["national_dex_num"] <= hi)
        checks.append((f"{needed_n} Gen {gen_num} Pokémon in party ({have_n}/{needed_n})", have_n >= needed_n))

    # 5. Party Level 100 requirement
    if "level 100" in req_low or "lv.100" in req_low:
        all_100 = len(party) > 0 and all(m["level"] >= 100 for m in party)
        checks.append(("Party Pokémon at Level 100", all_100))

    # 5b. Party 5-6 Legendary/Mythical requirement (e.g. Type: Null special 0x0265)
    if "legendary/mythical" in req_low:
        leg_cnt = sum(1 for m in party if m["national_dex_num"] in _LEGENDARY_MYTHICAL_NATS)
        ok = len(party) >= 5 and leg_cnt == len(party)
        checks.append((f"5–6 Legendary/Mythical Pokémon, all party ({leg_cnt}/{max(5, len(party))})", ok))

    # 6. Slot 1 / Slot 6 species requirements
    for m_slot in re.finditer(r"([A-Za-z\-]+)\s+(?:in\s+)?Slot\s+(\d)", req, re.IGNORECASE):
        sp_word = m_slot.group(1).lower()
        slot_idx = int(m_slot.group(2))
        if sp_word in _REQUIRED_SPECIES_NATS:
            req_nat = _REQUIRED_SPECIES_NATS[sp_word]
            ok = any(m["slot"] == slot_idx and m["national_dex_num"] == req_nat for m in party)
            checks.append((f"{sp_word.title()} in Party Slot {slot_idx}", ok))

    # 7. Move requirements (Wish, Surf, Dive, Flash, Rock Smash, Dig)
    req_move: Optional[str] = None
    for mv in _CHECK_MOVES:
        if re.search(rf"\b{re.escape(mv)}\b", req, re.IGNORECASE):
            mv_low = mv.lower()
            if "all 6" in req_low and f"know {mv_low}" in req_low:
                have_n = sum(1 for m in party if mv_low in m["moves"])
                checks.append((f"All 6 party Pokémon know {mv} ({have_n}/6)", have_n >= 6))
                req_move = mv
            else:
                has_mv = any(mv_low in m["moves"] for m in party)
                checks.append((f"Party Pokémon knowing {mv}", has_mv))
                if req_move is None:
                    req_move = mv

    # 8. Wild helper Pokémon (up to 5)
    wild_helpers: List[str] = []
    if req_move:
        wild_helpers = _find_wild_helpers(ro_conn, wild_cache, move_name=req_move, limit=5)
    elif req_types:
        wild_helpers = _find_wild_helpers(ro_conn, wild_cache, types=req_types, limit=5)

    return {
        "location": leg["location"],
        "party_text": _extract_legendary_party(leg),
        "checks": checks,
        "summary": _format_summary(checks),
        "notes": req,
        "wild_helpers": wild_helpers,
        "wild_label": f"Wild {req_move} Users (5)" if req_move else (f"Wild {'/'.join(req_types)} Helpers (5)" if req_types else ""),
    }


def evaluate_mega_requirements(
    mega: Dict[str, Any],
    snapshot: Any,
    by_species_id: Dict[int, Dict[str, Any]],
    ro_conn: sqlite3.Connection,
    wild_cache: Dict[str, List[str]],
) -> Dict[str, Any]:
    """Split Location, Party Requirements, Checklist & Wild Helpers for a Permanent Mega."""
    party = get_party_slots(snapshot, by_species_id)
    base_sp = by_species_id.get(mega["base_species_id"], {})
    base_nat = base_sp.get("national_dex_num", mega["base_species_id"])

    types_list = [mega["type1"]]
    if mega["type2"] and mega["type2"] != mega["type1"] and mega["type2"] != "None":
        types_list.append(mega["type2"])
    types_txt = " / ".join(types_list)

    lead_ok = len(party) >= 1 and party[0]["national_dex_num"] == base_nat
    type_count = sum(1 for m in party if any(t in (m["type1"], m["type2"]) for t in types_list))
    all_share_ok = len(party) == 6 and type_count == 6
    trial_ok = mega["flag_id"] in snapshot.set_flags

    checks: List[Tuple[str, Optional[bool]]] = [
        (f"{mega['base_name']} in Party Slot 1", lead_ok),
        (f"All 6 party share {types_txt} ({type_count}/6)", all_share_ok),
        (f"Defeat/catch in {mega['map_name']} trial", trial_ok),
    ]

    wild_helpers = _find_wild_helpers(ro_conn, wild_cache, types=types_list, limit=5)
    return {
        "location": f"{mega['map_name']} (5% Lv.100 Trial) → Artisan Cave (24, 99)",
        "party_text": f"Lead: {mega['base_name']} (#{mega['base_species_id']}) + all 6 party share {types_txt}",
        "checks": checks,
        "summary": _format_summary(checks),
        "wild_helpers": wild_helpers,
        "wild_label": f"Wild {types_txt} Helpers (5)",
    }
