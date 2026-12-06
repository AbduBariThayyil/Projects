#!/usr/bin/env python3
"""
DexNav Database Builder
Clones quetzal_database.db -> dexnav_app/dexnav_database.db and enriches
breeding (egg_group1, egg_group2, egg_cycles, base_exp), battle (moves.category),
and trainer search (trainers_full.location) columns from Moemon Quetzal.gba.
"""

import os
import shutil
import sqlite3
import struct

from dexnav_theme import DB_PATH, DEFAULT_ROM_PATH

SOURCE_DB_PATH = "/home/vibecoder/Projects/quetzal_database.db"

# gSpeciesInfo base in Moemon Quetzal.gba (36 bytes/species)
ROM_SPECIES_INFO_BASE = 0x550A34
ROM_SPECIES_INFO_STRIDE = 36

# Gen 1-3 special types fallback when split isn't explicitly known
_SPECIAL_TYPES = {"Fire", "Water", "Grass", "Electric", "Ice", "Psychic", "Dragon", "Dark", "Fairy"}


def _ensure_column(cur: sqlite3.Cursor, table: str, col: str, ddl: str) -> None:
    cols = {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}
    if col not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def build_database(db_path: str = DB_PATH, rom_path: str = DEFAULT_ROM_PATH) -> str:
    """Build or upgrade dexnav_database.db from quetzal_database.db + ROM."""
    if not os.path.exists(SOURCE_DB_PATH):
        raise FileNotFoundError(f"Source database missing: {SOURCE_DB_PATH}")

    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    if not os.path.exists(db_path):
        shutil.copy2(SOURCE_DB_PATH, db_path)

    conn = sqlite3.connect(db_path, timeout=15.0)
    cur = conn.cursor()

    # 1. Enrich pokemon table with egg groups, egg cycles, base_exp
    _ensure_column(cur, "pokemon", "egg_group1", "INTEGER DEFAULT 15")
    _ensure_column(cur, "pokemon", "egg_group2", "INTEGER DEFAULT 15")
    _ensure_column(cur, "pokemon", "egg_cycles", "INTEGER DEFAULT 20")
    _ensure_column(cur, "pokemon", "base_exp", "INTEGER DEFAULT 100")

    if os.path.exists(rom_path):
        with open(rom_path, "rb") as f:
            rom = f.read()
        sp_ids = [r[0] for r in cur.execute("SELECT id FROM pokemon").fetchall()]
        updates = []
        for sp_id in sp_ids:
            off = ROM_SPECIES_INFO_BASE + sp_id * ROM_SPECIES_INFO_STRIDE
            if 0 <= off + ROM_SPECIES_INFO_STRIDE <= len(rom):
                d = rom[off : off + ROM_SPECIES_INFO_STRIDE]
                base_exp = d[10] | (d[11] << 8)
                egg_cycles = d[19] or 20
                egg1 = d[22] or 15
                egg2 = d[23] or egg1
                updates.append((egg1, egg2, egg_cycles, base_exp, sp_id))
        cur.executemany(
            "UPDATE pokemon SET egg_group1 = ?, egg_group2 = ?, egg_cycles = ?, base_exp = ? WHERE id = ?",
            updates,
        )

    # 2. Enrich moves table with category (Physical / Special / Status)
    _ensure_column(cur, "moves", "category", "TEXT DEFAULT 'Physical'")
    move_rows = cur.execute("SELECT id, power, type, name FROM moves").fetchall()
    m_updates = []
    for mid, power, mtype, mname in move_rows:
        if not power or power == 0:
            cat = "Status"
        elif mtype in _SPECIAL_TYPES and not any(
            k in (mname or "") for k in ("Punch", "Fang", "Claw", "Tackle", "Rush", "Dive", "Blade", "Kick", "Whip", "Crunch", "Bite", "Crash")
        ):
            cat = "Special"
        else:
            cat = "Physical"
        m_updates.append((cat, mid))
    cur.executemany("UPDATE moves SET category = ? WHERE id = ?", m_updates)

    # 3. Enrich trainers_full with location alias from map_name
    _ensure_column(cur, "trainers_full", "location", "TEXT DEFAULT ''")
    cur.execute("UPDATE trainers_full SET location = COALESCE(map_name, '') WHERE location IS NULL OR location = ''")

    # 4. Ensure checklist tables exist
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_checklists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS checklist_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            checklist_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            checked INTEGER DEFAULT 0,
            kind TEXT DEFAULT 'custom',
            target_id INTEGER DEFAULT 0,
            FOREIGN KEY (checklist_id) REFERENCES user_checklists(id)
        )
    """)

    conn.commit()
    conn.close()
    return db_path


if __name__ == "__main__":
    out = build_database()
    print("Built:", out)
