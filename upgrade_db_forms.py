#!/usr/bin/env python3
"""
Upgrade quetzal_database.db with full ROM species support (IDs 1..1528, NatDex 1..1034)
and resolve regional/grouped species mappings in the legendaries table.
"""

import os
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

# Explicit overrides for legendary rows that represent regional forms or grouped encounters.
LEGENDARY_SPECIES_OVERRIDES: Dict[str, Tuple[int, str]] = {
    "Galarian Articuno": (975, "975"),
    "Galarian Zapdos": (976, "976"),
    "Galarian Moltres": (977, "977"),
    "Dialga & Palkia": (483, "483,484"),
    "Reshiram & Zekrom": (643, "643,644"),
    "Solgaleo / Lunala": (791, "791,792"),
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


def upgrade_database(rom_path: str = ROM_PATH, db_path: str = DB_PATH) -> Dict[str, int]:
    """Populate missing ROM species (1500..1528) and map legendary form species IDs."""
    with open(rom_path, "rb") as f:
        rom = f.read()

    conn = sqlite3.connect(db_path, timeout=15.0)
    cur = conn.cursor()

    moves_map = dict(cur.execute("SELECT id, name FROM moves").fetchall())
    items_map = dict(cur.execute("SELECT id, name FROM items").fetchall())

    # Insert/refresh species 1500..1528 (sp=1529+ is empty/placeholder).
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

    # Link every row in legendaries to explicit species_id / species_ids.
    ensure_column(cur, "legendaries", "species_id", "INTEGER")
    ensure_column(cur, "legendaries", "species_ids", "TEXT")

    leg_rows = cur.execute("SELECT rowid, name FROM legendaries").fetchall()
    mapped_count = 0
    for rowid, lname in leg_rows:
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
            "UPDATE legendaries SET species_id = ?, species_ids = ? WHERE rowid = ?",
            (sp_id, sp_ids, rowid),
        )

    conn.commit()
    total_pokemon = cur.execute("SELECT COUNT(*) FROM pokemon").fetchone()[0]
    total_natdex = cur.execute("SELECT COUNT(DISTINCT national_dex_num) FROM pokemon WHERE national_dex_num > 0").fetchone()[0]
    conn.close()

    return {
        "added_species": len(pokemon_rows),
        "added_learnsets": len(learnset_rows),
        "added_evolutions": len(evo_rows),
        "mapped_legendaries": mapped_count,
        "total_legendaries": len(leg_rows),
        "total_pokemon": total_pokemon,
        "total_natdex": total_natdex,
    }


if __name__ == "__main__":
    stats = upgrade_database()
    print("Database upgrade complete:", stats)
