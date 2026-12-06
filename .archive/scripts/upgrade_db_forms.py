#!/usr/bin/env python3
"""
Upgrade quetzal_database.db with full ROM species support (IDs 1..1528, NatDex 1..1034)
and maintain the complete 114-entry Legendaries / Mythicals / Ultra Beasts / Paradox catalog.
"""

import sqlite3
import struct
from typing import Dict, List, Optional, Tuple

ROM_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba"
DB_PATH = "/home/vibecoder/Projects/quetzal_database.db"

SPECIES_NAME_TABLE = 0x516B48
SPECIES_NAME_STRIDE = 13
ABILITY_NAME_TABLE = 0x539B42
ABILITY_NAME_STRIDE = 17
NATDEX_TABLE = 0x548F24
BASE_STATS_TABLE = 0x550A34
BASE_STATS_STRIDE = 36
EVO_TABLE = 0x59B61C
LEARNSET_PTR_TABLE = 0x5BC3B4

TYPE_NAMES = [
    "Normal", "Fighting", "Flying", "Poison", "Ground", "Rock", "Bug", "Ghost",
    "Steel", "Mystery", "Fire", "Water", "Grass", "Electric", "Psychic", "Ice",
    "Dragon", "Dark", "Fairy", "Stellar",
]

EVO_METHODS = {
    1: "High Friendship",
    2: "Friendship (Day)",
    3: "Friendship (Night)",
    4: "Level {param}",
    5: "Trade",
    6: "Trade holding {item}",
    7: "Use {item}",
    8: "Level Up (Atk > Def)",
    9: "Level Up (Atk = Def)",
    10: "Level Up (Atk < Def)",
    11: "Level Up (Personality A)",
    12: "Level Up (Personality B)",
    13: "Level Up (Create Ninjask)",
    14: "Level Up (Create Shedinja)",
    15: "High Beauty",
    16: "Level Up (Hold Item, Day)",
    17: "Level Up (Hold Item, Night)",
    18: "Level Up (Knowing Move)",
    19: "Level Up (With Pokémon in Party)",
    20: "Level Up (Male)",
    21: "Level Up (Female)",
    22: "Level Up (Specific Location)",
    23: "Use {item}",
    24: "Level Up (Rain)",
    25: "Level Up (Affection + Fairy Move)",
}

CHARMAP: Dict[int, str] = {}
for _i in range(26):
    CHARMAP[0xBB + _i] = chr(ord("A") + _i)
    CHARMAP[0xD5 + _i] = chr(ord("a") + _i)
for _i in range(10):
    CHARMAP[0xA1 + _i] = str(_i)
CHARMAP.update({
    0x00: " ", 0x1B: "é", 0xAC: "?", 0xAD: ".", 0xAE: "-",
    0xB4: "'", 0xB5: "♀", 0xB6: "♂", 0xB7: "'", 0xB8: ",",
    0xBA: "-", 0xF0: ":", 0xFF: "",
})

# Normalization for region generation buckets & splitting grouped entries into single rows.
GEN1_LABEL = "Gen 1 · Kanto"
GEN2_LABEL = "Gen 2 · Johto"
GEN3_LABEL = "Gen 3 · Hoenn"
GEN4_LABEL = "Gen 4 · Sinnoh"
GEN5_LABEL = "Gen 5 · Unova"
GEN6_LABEL = "Gen 6 · Kalos"
GEN7_LABEL = "Gen 7 · Alola & UBs"
GEN8_LABEL = "Gen 8 · Galar & Hisui"
GEN9_LABEL = "Gen 9 · Paldea & Paradox"

LEGENDARY_GENERATION_OVERRIDES: Dict[str, str] = {
    "Articuno": GEN1_LABEL,
    "Zapdos": GEN1_LABEL,
    "Moltres": GEN1_LABEL,
    "Galarian Articuno": GEN1_LABEL,
    "Galarian Zapdos": GEN1_LABEL,
    "Galarian Moltres": GEN1_LABEL,
    "Mewtwo": GEN1_LABEL,
    "Mew": GEN1_LABEL,
    "Raikou": GEN2_LABEL,
    "Entei": GEN2_LABEL,
    "Suicune": GEN2_LABEL,
    "Lugia": GEN2_LABEL,
    "Ho-Oh": GEN2_LABEL,
    "Celebi": GEN2_LABEL,
    "Regirock": GEN3_LABEL,
    "Regice": GEN3_LABEL,
    "Registeel": GEN3_LABEL,
    "Latias": GEN3_LABEL,
    "Latios": GEN3_LABEL,
    "Kyogre": GEN3_LABEL,
    "Groudon": GEN3_LABEL,
    "Rayquaza": GEN3_LABEL,
    "Jirachi": GEN3_LABEL,
    "Deoxys": GEN3_LABEL,
    "Poipole": GEN7_LABEL,
    "Blacephalon": GEN7_LABEL,
}

# Individual replacements / missing entries added cleanly to legendaries (total = 114).
LEGENDARY_UPSERTS: List[Tuple[str, str, str, str, str, str, str, int]] = [
    # Split Sinnoh/Unova/Alola grouped rows
    (
        "Dialga", GEN4_LABEL, "Lv 70", "Mt. Pyre summit",
        "Post-League. Defeat Lucas; catch Uxie, Mesprit, Azelf. Avatar: Lucas, Dawn, or Cynthia. Party: At least 5 Gen 4 Pokémon (Dex 387–493).",
        "At least 5 Gen 4 Pokémon (Dex 387–493)", "", 483,
    ),
    (
        "Palkia", GEN4_LABEL, "Lv 70", "Mt. Pyre summit",
        "Post-League. Defeat Lucas; catch Uxie, Mesprit, Azelf. Avatar: Lucas, Dawn, or Cynthia. Party: At least 5 Gen 4 Pokémon (Dex 387–493).",
        "At least 5 Gen 4 Pokémon (Dex 387–493)", "", 484,
    ),
    (
        "Reshiram", GEN5_LABEL, "Lv 70", "Sky Pillar summit",
        "Defeat Rayquaza, unlock Battle Frontier. Avatar: N. Party: 5 Gen 5 Pokémon.",
        "5 Gen 5 Pokémon", "", 643,
    ),
    (
        "Zekrom", GEN5_LABEL, "Lv 70", "Sky Pillar summit",
        "Defeat Rayquaza, unlock Battle Frontier. Avatar: N. Party: 5 Gen 5 Pokémon.",
        "5 Gen 5 Pokémon", "", 644,
    ),
    (
        "Solgaleo", GEN7_LABEL, "Evo", "Evolve Cosmoem (or Altering Cave)",
        "Use Sun Stone or Shiny Stone on Cosmoem. (Opposite box legend obtainable in Altering Cave via Play as Pokémon).",
        "Cosmoem + Sun/Shiny Stone", "", 791,
    ),
    (
        "Lunala", GEN7_LABEL, "Evo", "Evolve Cosmoem (or Altering Cave)",
        "Use Moon Stone or Dusk Stone on Cosmoem. (Opposite box legend obtainable in Altering Cave via Play as Pokémon).",
        "Cosmoem + Moon/Dusk Stone", "", 792,
    ),
    # Clarify evolution/egg entries & Enamorus
    (
        "Phione", GEN4_LABEL, "Egg", "Route 117 Day Care",
        "Breed Manaphy + Ditto at the Route 117 Day Care.",
        "Manaphy + Ditto", "", 489,
    ),
    (
        "Cosmoem", GEN7_LABEL, "Lv 43", "Evolution (from Cosmog)",
        "Level Cosmog up to Level 43.",
        "Cosmog Lv 43", "", 790,
    ),
    (
        "Enamorus", GEN8_LABEL, "Lv 70", "Ever Grande City (Hoenn Pokemon League Lobby)",
        "Accessible directly in Hoenn at Ever Grande City (16,10). Party: Tornadus (1), Thundurus (2), Landorus (3) + Fairy-types (e.g. Tapu Lele/Fini).",
        "Tornadus + Thundurus + Landorus + Fairy-types", "Hoenn Location Verified in ROM", 1213,
    ),
    # Missing / Hoenn-corrected Gen 7 & 9 entries
    (
        "Poipole", GEN7_LABEL, "Lv 25", "Meteor Falls (Hoenn entrance chamber 24,0)",
        "Accessible in Hoenn at Meteor Falls (Route 114/115). Party: 5–6 different Poison-types.",
        "5–6 Different Poison-types", "Hoenn Location Verified in ROM", 803,
    ),
    (
        "Naganadel", GEN7_LABEL, "Evo", "Evolution (from Poipole)",
        "Use Odd Incense on Poipole.",
        "Poipole + Odd Incense", "", 804,
    ),
    (
        "Type: Null", GEN7_LABEL, "Lv 30", "Aqua Hideout (Hoenn, East of Lilycove City 24,24)",
        "Accessible in Hoenn inside Aqua Hideout (map 24,24 @ 27,10). Evolves to Silvally at Lv 36.",
        "Aqua Hideout Event (Hoenn)", "Hoenn Location Verified in ROM", 772,
    ),
    (
        "Silvally", GEN7_LABEL, "Lv 36", "Evolution (from Type: Null)",
        "Level Type: Null to Level 36.",
        "Type: Null Lv 36", "", 773,
    ),
    (
        "Stakataka", GEN7_LABEL, "Lv 70", "Cave of Origin (Hoenn, Sootopolis City 24,37)",
        "Accessible in Hoenn inside Cave of Origin (map 24,37 @ 9,8). Cosmog/Evo lead + Ultra Beast / Alolan Rock-Steel check.",
        "Cave of Origin (Hoenn)", "Hoenn Location Verified in ROM", 805,
    ),
    (
        "Blacephalon", GEN7_LABEL, "Lv 70", "Fiery Path (Hoenn, Route 112 tunnel 24,14)",
        "Accessible in Hoenn inside Fiery Path (map 24,14 @ 7,30). Cosmog/Evo (Slot 1) + Pokémon knowing Explosion / Self-Destruct (wild Pineco Lv.22+ knows Self-Destruct).",
        "Cosmog/Evo + Explosion/Self-Destruct", "Hoenn Location Verified in ROM", 806,
    ),
    (
        "Meltan", GEN7_LABEL, "Lv 25", "Desert Underpass (Hoenn, Route 114 Fossil Maniac tunnel 24,98)",
        "Accessible in Hoenn inside Desert Underpass (map 24,98 @ 132,10). Evolves to Melmetal at Lv 42.",
        "Desert Underpass (Hoenn)", "Hoenn Location Verified in ROM", 808,
    ),
    (
        "Melmetal", GEN7_LABEL, "Lv 42", "Evolution (from Meltan)",
        "Level Meltan to Level 42.",
        "Meltan Lv 42", "", 809,
    ),
    (
        "Pecharunt", GEN9_LABEL, "Lv 70", "Mt. Pyre (Hoenn interior 24,21)",
        "Accessible in Hoenn inside Mt. Pyre (map 24,21 @ 9,9). Party: Okidogi (1), Munkidori (2), Fezandipiti (3) holding Pecha Berries + Poison-types.",
        "Okidogi + Munkidori + Fezandipiti (Pecha Berries) + Poison-types", "Hoenn Location Verified in ROM", 1378,
    ),
    # Missing Gen 9 Paradox Legendaries
    (
        "Koraidon", GEN9_LABEL, "Lv 70", "Cycling Road",
        "Past Paradox Core: Cyclizar (Slot 1) + 4 Past Paradoxes (Great Tusk, Scream Tail, Flutter Mane, Brute Bonnet).",
        "Cyclizar + 4 Past Paradox", "", 1336,
    ),
    (
        "Gouging Fire", GEN9_LABEL, "Lv 70", "Fiery Path",
        "Past Paradox Core: Entei (Slot 1) + 4 Past Paradoxes (Great Tusk, Scream Tail, Flutter Mane, Brute Bonnet).",
        "Entei + 4 Past Paradox", "", 1373,
    ),
    (
        "Raging Bolt", GEN9_LABEL, "Lv 70", "Safari Zone North",
        "Past Paradox Core: Raikou (Slot 1) + 4 Past Paradoxes (Great Tusk, Scream Tail, Flutter Mane, Brute Bonnet).",
        "Raikou + 4 Past Paradox", "", 1374,
    ),
    (
        "Walking Wake", GEN9_LABEL, "Lv 70", "Safari Zone Lake",
        "Past Paradox Core: Suicune (Slot 1) + 4 Past Paradoxes (Great Tusk, Scream Tail, Flutter Mane, Brute Bonnet).",
        "Suicune + 4 Past Paradox", "", 1338,
    ),
    (
        "Miraidon", GEN9_LABEL, "Lv 70", "Cycling Road",
        "Future Paradox Core: Cyclizar (Slot 1) + 4 Future Paradoxes (Iron Treads, Iron Bundle, Iron Hands, Iron Jugulis).",
        "Cyclizar + 4 Future Paradox", "", 1337,
    ),
    (
        "Iron Leaves", GEN9_LABEL, "Lv 70", "Safari Zone East",
        "Future Paradox Core: Virizion (Slot 1) + 4 Future Paradoxes (Iron Treads, Iron Bundle, Iron Hands, Iron Jugulis).",
        "Virizion + 4 Future Paradox", "", 1339,
    ),
    (
        "Iron Boulder", GEN9_LABEL, "Lv 70", "Safari Zone Breakable Rocks",
        "Future Paradox Core: Terrakion (Slot 1) + 4 Future Paradoxes (Iron Treads, Iron Bundle, Iron Hands, Iron Jugulis).",
        "Terrakion + 4 Future Paradox", "", 1375,
    ),
    (
        "Iron Crown", GEN9_LABEL, "Lv 70", "Route 114 Waterfall",
        "Future Paradox Core: Cobalion (Slot 1) + 4 Future Paradoxes (Iron Treads, Iron Bundle, Iron Hands, Iron Jugulis).",
        "Cobalion + 4 Future Paradox", "", 1376,
    ),
]

LEGENDARY_SPECIES_OVERRIDES: Dict[str, Tuple[int, str]] = {
    "Galarian Articuno": (975, "975"),
    "Galarian Zapdos": (976, "976"),
    "Galarian Moltres": (977, "977"),
}


def decode_gen3(data: bytes) -> str:
    """Decode a Gen 3 fixed-width string up to 0xFF terminator."""
    out: List[str] = []
    for b in data:
        if b == 0xFF:
            break
        out.append(CHARMAP.get(b, chr(b) if 32 <= b < 127 else ""))
    return "".join(out).strip()


def ptr_to_off(ptr: int, rom_len: int) -> Optional[int]:
    """Convert GBA ROM pointer (0x08.. or 0x09..) to file offset."""
    if 0x08000000 <= ptr < 0x08000000 + rom_len:
        return ptr - 0x08000000
    return None


def read_species_name(rom: bytes, species_id: int) -> str:
    off = SPECIES_NAME_TABLE + species_id * SPECIES_NAME_STRIDE
    if off + SPECIES_NAME_STRIDE > len(rom):
        return f"Species_{species_id}"
    return decode_gen3(rom[off : off + SPECIES_NAME_STRIDE]) or f"Species_{species_id}"


def read_ability_name(rom: bytes, ability_id: int) -> str:
    if ability_id == 0:
        return "None"
    off = ABILITY_NAME_TABLE + ability_id * ABILITY_NAME_STRIDE
    if off + ABILITY_NAME_STRIDE > len(rom):
        return f"Ability_{ability_id}"
    return decode_gen3(rom[off : off + ABILITY_NAME_STRIDE]) or "None"


def ensure_column(cur: sqlite3.Cursor, table: str, column: str, col_type: str) -> None:
    cols = {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")


def normalize_generation_bucket(name: str, old_gen: str) -> str:
    if name in LEGENDARY_GENERATION_OVERRIDES:
        return LEGENDARY_GENERATION_OVERRIDES[name]
    g = (old_gen or "").lower()
    if "1" in g or "kanto" in g:
        return GEN1_LABEL
    if "2" in g or "johto" in g:
        return GEN2_LABEL
    if "hoenn" in g or "3" in g:
        return GEN3_LABEL
    if "4" in g or "sinnoh" in g:
        return GEN4_LABEL
    if "5" in g or "unova" in g:
        return GEN5_LABEL
    if "6" in g or "kalos" in g:
        return GEN6_LABEL
    if "7" in g or "alola" in g:
        return GEN7_LABEL
    if "8" in g or "galar" in g or "hisui" in g:
        return GEN8_LABEL
    if "9" in g or "paldea" in g:
        return GEN9_LABEL
    return old_gen


def upgrade_database(rom_path: str = ROM_PATH, db_path: str = DB_PATH) -> Dict[str, int]:
    """Populate missing ROM species (1500..1528) and standardize all 114 legendary entries."""
    with open(rom_path, "rb") as f:
        rom = f.read()

    conn = sqlite3.connect(db_path, timeout=15.0)
    cur = conn.cursor()

    moves_map = dict(cur.execute("SELECT id, name FROM moves").fetchall())
    items_map = dict(cur.execute("SELECT id, name FROM items").fetchall())

    pokemon_rows = []
    learnset_rows = []
    evo_rows = []

    for sp_id in range(1500, 1529):
        nat_dex = struct.unpack_from("<H", rom, NATDEX_TABLE + sp_id * 2)[0]
        if nat_dex == 0:
            continue

        name = read_species_name(rom, sp_id)
        st_off = BASE_STATS_TABLE + sp_id * BASE_STATS_STRIDE
        hp, atk, df, spe, spa, spd = struct.unpack_from("<6B", rom, st_off)
        t1_idx, t2_idx = rom[st_off + 6], rom[st_off + 7]
        catch_rate = rom[st_off + 8]
        type1 = TYPE_NAMES[t1_idx] if t1_idx < len(TYPE_NAMES) else f"Type_{t1_idx}"
        type2 = TYPE_NAMES[t2_idx] if t2_idx < len(TYPE_NAMES) else f"Type_{t2_idx}"
        bst = hp + atk + df + spa + spd + spe

        a1, a2, ha = struct.unpack_from("<3H", rom, st_off + 24)
        ab1_name = read_ability_name(rom, a1)
        ab2_name = read_ability_name(rom, a2)
        abilities_str = ab1_name if (ab2_name == "None" or ab2_name == ab1_name) else f"{ab1_name} / {ab2_name}"
        ha_name = read_ability_name(rom, ha)

        pokemon_rows.append((
            sp_id, name, hp, atk, df, spa, spd, spe, bst,
            type1, type2, catch_rate, ha_name, abilities_str, "None", nat_dex,
        ))

        l_ptr = struct.unpack_from("<I", rom, LEARNSET_PTR_TABLE + sp_id * 4)[0]
        l_off = ptr_to_off(l_ptr, len(rom))
        if l_off is not None:
            while l_off + 4 <= len(rom):
                move_id, lvl = struct.unpack_from("<HH", rom, l_off)
                if move_id == 0xFFFF:
                    break
                m_name = moves_map.get(move_id, f"Move_{move_id}")
                learnset_rows.append((sp_id, name, lvl, move_id, m_name))
                l_off += 4

        for slot in range(11):
            e_off = EVO_TABLE + sp_id * 88 + slot * 8
            meth, param, target, _ = struct.unpack_from("<4H", rom, e_off)
            if meth != 0 and target != 0:
                target_name = read_species_name(rom, target)
                tmpl = EVO_METHODS.get(meth, f"Method {meth}")
                if "{item}" in tmpl:
                    desc = tmpl.format(item=items_map.get(param, f"Item_{param}"))
                elif "{param}" in tmpl:
                    desc = tmpl.format(param=param)
                else:
                    desc = tmpl
                evo_rows.append((sp_id, name, target, target_name, desc))

    cur.execute("DELETE FROM pokemon WHERE id >= 1500")
    cur.executemany(
        """
        INSERT INTO pokemon
        (id, name, hp, atk, def, spa, spd, spe, bst, type1, type2, catch_rate,
         hidden_ability, abilities, held_items, national_dex_num)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        pokemon_rows,
    )

    cur.execute("DELETE FROM learnsets WHERE pokemon_id >= 1500")
    cur.executemany("INSERT INTO learnsets VALUES (?,?,?,?,?)", learnset_rows)

    cur.execute("DELETE FROM evolutions WHERE pokemon_id >= 1500 OR target_id >= 1500")
    cur.executemany("INSERT INTO evolutions VALUES (?,?,?,?,?)", evo_rows)

    # Standardize legendaries table: split grouped rows, add missing Paradox/Gen7 entries, map species_id.
    ensure_column(cur, "legendaries", "species_id", "INTEGER")
    ensure_column(cur, "legendaries", "species_ids", "TEXT")

    cur.execute(
        "DELETE FROM legendaries WHERE name IN ('Dialga & Palkia', 'Reshiram & Zekrom', 'Solgaleo / Lunala')"
    )
    for lname, gen, lvl, loc, req, syn, notes, sp_id in LEGENDARY_UPSERTS:
        cur.execute(
            """
            INSERT INTO legendaries (name, generation, level, location, requirements, synergy, notes, species_id, species_ids)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                generation = excluded.generation,
                level = excluded.level,
                location = excluded.location,
                requirements = excluded.requirements,
                synergy = excluded.synergy,
                notes = excluded.notes,
                species_id = excluded.species_id,
                species_ids = excluded.species_ids
            """,
            (lname, gen, lvl, loc, req, syn, notes, sp_id, str(sp_id)),
        )

    leg_rows = cur.execute("SELECT rowid, name, generation FROM legendaries").fetchall()
    mapped_count = 0
    for rowid, lname, old_gen in leg_rows:
        new_gen = normalize_generation_bucket(lname, old_gen)
        if lname in LEGENDARY_SPECIES_OVERRIDES:
            sp_id, sp_ids = LEGENDARY_SPECIES_OVERRIDES[lname]
        else:
            matches = cur.execute(
                "SELECT id FROM pokemon WHERE LOWER(name) = LOWER(?) ORDER BY id ASC",
                (lname,),
            ).fetchall()
            if matches:
                sp_id = matches[0][0]
                sp_ids = str(sp_id)
            else:
                sp_id = None
                sp_ids = None
        if sp_id is not None:
            mapped_count += 1
        cur.execute(
            "UPDATE legendaries SET generation = ?, species_id = ?, species_ids = ? WHERE rowid = ?",
            (new_gen, sp_id, sp_ids, rowid),
        )

    conn.commit()
    total_pokemon = cur.execute("SELECT COUNT(*) FROM pokemon").fetchone()[0]
    total_natdex = cur.execute("SELECT COUNT(DISTINCT national_dex_num) FROM pokemon WHERE national_dex_num > 0").fetchone()[0]
    total_legendaries = cur.execute("SELECT COUNT(*) FROM legendaries").fetchone()[0]
    conn.close()

    return {
        "added_species": len(pokemon_rows),
        "added_learnsets": len(learnset_rows),
        "added_evolutions": len(evo_rows),
        "mapped_legendaries": mapped_count,
        "total_legendaries": total_legendaries,
        "total_pokemon": total_pokemon,
        "total_natdex": total_natdex,
    }


if __name__ == "__main__":
    stats = upgrade_database()
    print("Database upgrade complete:", stats)
