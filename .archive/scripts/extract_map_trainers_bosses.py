#!/usr/bin/env python3
"""
Extract authentic 1-to-1 ROM map layouts, map connections, all trainers (normal + special),
and all static/boss wild encounters from Moemon Quetzal.gba into quetzal_database.db.
"""

import json
import re
import sqlite3
import struct
from typing import Any, Dict, List, Optional, Set, Tuple

ROM_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba"
DB_PATH = "/home/vibecoder/Projects/quetzal_database.db"

MAP_GROUPS_PTR = 0x93ADCC
NUM_MAP_GROUPS = 40
REGION_MAP_ENTRIES = 0x1232A00  # {u8 x, y, w, h; u32 name_ptr_ptr}
PERMANENT_MEGAS_OFF = 0x118DCC2  # 99 x {u16 species_id, u16 flag_id, u16 (mg<<8)|mn}
PERMANENT_MEGAS_COUNT = 99
MEGA_SPECIES_SET = frozenset(list(range(899, 949)) + list(range(1471, 1520)))
MEGA_ITEM_RE = re.compile(r"ite(?:\s+[xyz])?$", re.IGNORECASE)
NON_MEGA_ITE_ITEMS = frozenset({"eviolite", "armorite ore", "dynite ore", "lite"})

TRAINER_CLASSES_BASE = 0x50ED90
TRAINER_CLASS_STRIDE = 13
TRAINERS_BASE = 0x50F194
TRAINER_COUNT = 974  # 0..973
TRAINER_STRIDE = 32

SPECIAL_CLASSES = {31, 32, 33, 38, 50, 58, 59, 60, 61, 62, 63, 64, 65}
SPECIAL_NAMES = {
    "STEVEN", "WALLACE", "CYNTHIA", "RED", "LEAF", "BLUE", "LANCE", "GIOVANNI",
    "GOLD", "SILVER", "N", "ELIO", "SELENE", "LUCAS", "DAWN", "MAY", "BRENDAN",
    "WALLY", "MAXIE", "ARCHIE", "ZINNIA", "SADA", "TURO", "CLAIR", "MORTY",
    "WHITNEY", "ROXIE", "KORRINA", "NESSA", "PIERS", "MALLOW", "LANA", "SOPHOCLES",
    "LIKO", "AREZU", "MARS", "SONIA", "SHELLY", "COURTNEY", "TABITHA", "MATT",
    "ANABEL", "NOLAND", "TUCKER", "SPENSER", "GRETA", "BRANDON", "LUCY",
}

CHARMAP: Dict[int, str] = {}
for _i in range(26):
    CHARMAP[0xBB + _i] = chr(ord("A") + _i)
    CHARMAP[0xD5 + _i] = chr(ord("a") + _i)
for _i in range(10):
    CHARMAP[0xA1 + _i] = str(_i)
CHARMAP.update({
    0x00: " ", 0x1B: "é", 0xAC: "?", 0xAD: ".", 0xAE: "-", 0xB4: "'",
    0xB5: "♀", 0xB6: "♂", 0xB7: "'", 0xB8: ",", 0xBA: "-", 0xF0: ":",
    0xFA: " ", 0xFB: " ", 0xFE: " ", 0xFF: "",
})

# Standard pokeemerald/Quetzal script command total byte lengths (opcode + args).
# Commands with variable trailing args (0x5C trainerbattle, 0xB6 setwildbattle, 0x30/0x6A/0x69) handled explicitly.
CMD_LENGTHS: Dict[int, int] = {
    0x00: 1, 0x01: 1, 0x02: 1, 0x03: 1, 0x04: 5, 0x05: 5, 0x06: 6, 0x07: 6,
    0x08: 5, 0x09: 2, 0x0A: 2, 0x0B: 1, 0x0C: 1, 0x0D: 1, 0x0E: 2, 0x0F: 5,
    0x10: 5, 0x11: 3, 0x12: 3, 0x13: 5, 0x14: 5, 0x15: 5, 0x16: 5, 0x17: 5,
    0x18: 5, 0x19: 5, 0x1A: 5, 0x1B: 5, 0x1C: 5, 0x1D: 5, 0x1E: 5, 0x1F: 5,
    0x20: 5, 0x21: 5, 0x22: 5, 0x23: 5, 0x24: 5, 0x25: 3, 0x26: 3, 0x27: 1,
    0x28: 3, 0x29: 3, 0x2A: 3, 0x2B: 3, 0x2C: 1, 0x2D: 1, 0x2E: 3, 0x2F: 3,
    0x31: 1, 0x32: 1, 0x33: 3, 0x34: 5, 0x35: 3, 0x36: 3, 0x37: 2, 0x38: 1,
    0x39: 6, 0x3A: 6, 0x3B: 6, 0x3C: 6, 0x3D: 6, 0x3E: 6, 0x3F: 6, 0x40: 6,
    0x41: 6, 0x42: 6, 0x43: 6, 0x44: 5, 0x45: 5, 0x46: 5, 0x47: 5, 0x48: 5,
    0x49: 5, 0x4A: 3, 0x4B: 3, 0x4C: 5, 0x4D: 3, 0x4E: 3, 0x4F: 3, 0x50: 3,
    0x51: 3, 0x52: 3, 0x53: 3, 0x54: 1, 0x55: 3, 0x56: 1, 0x57: 3, 0x58: 3,
    0x59: 1, 0x5A: 1, 0x5B: 1, 0x5D: 1, 0x5E: 1, 0x5F: 3, 0x60: 1, 0x61: 1,
    0x62: 5, 0x63: 5, 0x64: 5, 0x65: 3, 0x66: 1, 0x67: 5, 0x68: 1, 0x69: 1,
    0x6A: 1, 0x6B: 1, 0x6C: 1, 0x6D: 1, 0x6E: 3, 0x6F: 3, 0x70: 3, 0x71: 1,
    0x72: 1, 0x73: 3, 0x74: 3, 0x75: 1, 0x76: 1, 0x77: 2, 0x78: 2, 0x79: 5,
    0x7A: 1, 0x7B: 1, 0x7C: 3, 0x7D: 3, 0x7E: 5, 0x7F: 5, 0x80: 5, 0x81: 3,
    0x82: 3, 0x83: 3, 0x84: 3, 0x85: 3, 0x86: 3, 0x87: 3, 0x88: 3, 0x89: 3,
    0x8A: 3, 0x8B: 3, 0x8C: 3, 0x8D: 3, 0x8E: 1, 0x8F: 3, 0x90: 3, 0x91: 3,
    0x92: 3, 0x93: 3, 0x94: 3, 0x95: 3, 0x96: 3, 0x97: 2, 0x98: 2, 0x99: 1,
    0x9A: 1, 0x9B: 1, 0x9C: 3, 0x9D: 3, 0x9E: 3, 0x9F: 3, 0xA0: 3, 0xA1: 5,
    0xA2: 7, 0xA3: 1, 0xA4: 1, 0xA5: 1, 0xA6: 1, 0xA7: 3, 0xA8: 3, 0xA9: 3,
    0xAA: 3, 0xAB: 3, 0xAC: 2, 0xAD: 3, 0xAE: 1, 0xAF: 3, 0xB0: 2, 0xB1: 3,
    0xB2: 1, 0xB3: 3, 0xB4: 1, 0xB5: 2, 0xB7: 1, 0xB8: 1, 0xB9: 5, 0xBA: 3,
    0xBB: 3, 0xBC: 3, 0xBD: 3, 0xBE: 3, 0xBF: 3, 0xC0: 3, 0xC1: 1, 0xC2: 1,
    0xC3: 1, 0xC4: 1, 0xC5: 1, 0xC6: 5, 0xC7: 1, 0xC8: 2, 0xC9: 1, 0xCA: 1,
    0xCB: 2, 0xCC: 3, 0xCD: 3, 0xCE: 3, 0xCF: 1, 0xD0: 5, 0xD1: 1, 0xD2: 5,
    0xD3: 3, 0xD4: 2, 0xD5: 1,
}


def decode_gen3(data: bytes) -> str:
    """Decode Gen 3 text bytes into clean UTF-8."""
    out: List[str] = []
    for b in data:
        if b == 0xFF:
            break
        out.append(CHARMAP.get(b, ""))
    return "".join(out).strip()


def ptr_to_off(ptr: int, rom_len: int) -> Optional[int]:
    if 0x08000000 <= ptr < 0x08000000 + rom_len:
        return ptr - 0x08000000
    return None


def get_mapsec_info(rom: bytes, mapsec_id: int) -> Tuple[str, int, int, int, int]:
    """Return (name, mapsec_x, mapsec_y, w, h) from gRegionMapEntries."""
    if mapsec_id >= 213:
        return f"AREA_{mapsec_id}", 0, 0, 1, 1
    off = REGION_MAP_ENTRIES + mapsec_id * 8
    x, y, w, h, p = struct.unpack_from("<BBBBI", rom, off)
    p1 = ptr_to_off(p, len(rom))
    if p1 is not None:
        p2 = ptr_to_off(struct.unpack_from("<I", rom, p1)[0], len(rom))
        if p2 is not None:
            nm = decode_gen3(rom[p2 : p2 + 32])
            if nm:
                return nm, x, y, w, h
    return f"AREA_{mapsec_id}", x, y, w, h


def classify_region(grp: int, mapsec: int, name: str) -> str:
    """Classify map into Hoenn / Johto / Kanto / Sevii Islands / Special."""
    if grp in (36, 37, 38, 39):
        if mapsec in range(143, 195):
            return "Sevii Islands"
        return "Kanto"
    if grp in (34, 35):
        if mapsec in range(88, 143):
            return "Kanto"
        if mapsec in range(143, 195):
            return "Sevii Islands"
        if "JOHTO" in name.upper() or mapsec >= 195:
            return "Johto"
        return "Hoenn"
    if 88 <= mapsec <= 142:
        return "Kanto"
    if 143 <= mapsec <= 194:
        return "Sevii Islands"
    if mapsec >= 195:
        return "Johto"
    return "Hoenn"


def extract_all_trainers(
    rom: bytes,
    sp_names: Dict[int, str],
    move_names: Dict[int, str],
    item_names: Dict[int, str],
) -> List[Dict[str, Any]]:
    """Decode all 973 trainers from gTrainers table in ROM."""
    trainers: List[Dict[str, Any]] = []
    for tid in range(1, TRAINER_COUNT):
        off = TRAINERS_BASE + tid * TRAINER_STRIDE
        rec = rom[off : off + TRAINER_STRIDE]
        t_class = rec[4]
        t_pic = rec[6]
        t_name = decode_gen3(rec[7:19]) or f"Trainer #{tid}"
        party_size = min(rec[19], 6)
        party_mode = rec[20]
        p_off = ptr_to_off(struct.unpack_from("<I", rec, 24)[0], len(rom))

        cls_off = TRAINER_CLASSES_BASE + t_class * TRAINER_CLASS_STRIDE
        cls_name = decode_gen3(rom[cls_off : cls_off + TRAINER_CLASS_STRIDE]) if cls_off + 13 <= len(rom) else ""
        cls_name = cls_name or f"Class {t_class}"

        is_special = int(t_class in SPECIAL_CLASSES or t_name.upper() in SPECIAL_NAMES)

        party: List[Dict[str, Any]] = []
        if p_off is not None and party_size > 0:
            use_extended = False
            if party_mode != 1 and p_off + party_size * 28 <= len(rom):
                lv_c = struct.unpack_from("<H", rom, p_off + 8)[0]
                sp_c = struct.unpack_from("<H", rom, p_off + 10)[0]
                if 1 <= lv_c <= 100 and 1 <= sp_c <= 1528:
                    use_extended = True

            for pi in range(party_size):
                if use_extended:
                    m_off = p_off + pi * 28
                    if m_off + 28 > len(rom):
                        break
                    lv = struct.unpack_from("<H", rom, m_off + 8)[0]
                    sp = struct.unpack_from("<H", rom, m_off + 10)[0]
                    held = struct.unpack_from("<H", rom, m_off + 12)[0]
                    moves = [struct.unpack_from("<H", rom, m_off + 18 + 2 * j)[0] for j in range(4)]
                else:
                    m_off = p_off + pi * 8
                    if m_off + 8 > len(rom):
                        break
                    lv = struct.unpack_from("<H", rom, m_off + 2)[0]
                    sp = struct.unpack_from("<H", rom, m_off + 4)[0]
                    held = 0
                    moves = []

                if not (1 <= sp <= 1528 and 1 <= lv <= 100):
                    continue
                party.append({
                    "species_id": sp,
                    "species_name": sp_names.get(sp, f"Species #{sp}"),
                    "level": lv,
                    "item": item_names.get(held, "") if held else "",
                    "moves": [move_names[m] for m in moves if m and m in move_names],
                })

        level_max = max((p["level"] for p in party), default=0)
        has_mega = 0
        for p in party:
            it_low = (p.get("item") or "").lower()
            if p["species_id"] in MEGA_SPECIES_SET or it_low in ("red orb", "blue orb") or (
                it_low not in NON_MEGA_ITE_ITEMS and bool(MEGA_ITEM_RE.search(it_low))
            ):
                has_mega = 1
                break

        trainers.append({
            "trainer_id": tid,
            "name": t_name,
            "trainer_class": t_class,
            "class_name": cls_name,
            "trainer_pic": t_pic,
            "is_special": is_special,
            "party_size": len(party) or party_size,
            "level_max": level_max,
            "has_mega": has_mega,
            "party": party,
        })
    return trainers


def scan_script_events(
    rom: bytes,
    start_off: int,
    sp_names: Dict[int, str],
) -> Tuple[List[int], List[Dict[str, Any]]]:
    """Safely disassemble bytecode from start_off (following call/goto) for trainers & boss wild battles."""
    trainers_found: List[int] = []
    wilds_found: List[Dict[str, Any]] = []
    visited: Set[int] = set()
    queue: List[int] = [start_off]

    while queue and len(visited) < 24:
        off = queue.pop(0)
        if off in visited or off >= len(rom) - 6:
            continue
        visited.add(off)

        flags_recent: Set[int] = set()
        specials_recent: Set[int] = set()
        var_8004: Optional[int] = None
        var_8005: Optional[int] = None
        totem_boost = False
        steps = 0
        pos = off

        while pos < len(rom) - 4 and steps < 180:
            steps += 1
            op = rom[pos]

            if op in (0x02, 0x03, 0x0A, 0x0D):
                break

            if op == 0x04:  # goto
                tgt = ptr_to_off(struct.unpack_from("<I", rom, pos + 1)[0], len(rom))
                if tgt is not None:
                    queue.append(tgt)
                break
            if op == 0x05:  # call
                tgt = ptr_to_off(struct.unpack_from("<I", rom, pos + 1)[0], len(rom))
                if tgt is not None:
                    queue.append(tgt)
                pos += 5
                continue
            if op in (0x06, 0x07):  # compare goto/call
                tgt = ptr_to_off(struct.unpack_from("<I", rom, pos + 2)[0], len(rom))
                if tgt is not None:
                    queue.append(tgt)
                pos += 6
                continue

            if op == 0x16 and pos + 5 <= len(rom):  # setvar
                var_id, val = struct.unpack_from("<HH", rom, pos + 1)
                if var_id == 0x8004:
                    var_8004 = val
                elif var_id == 0x8005:
                    var_8005 = val
                elif var_id in (0x8001, 0x8002, 0x8003) and val == 6:
                    totem_boost = True
                pos += 5
                continue

            if op == 0x25 and pos + 3 <= len(rom):  # special
                sp_fn = struct.unpack_from("<H", rom, pos + 1)[0]
                specials_recent.add(sp_fn)
                if sp_fn == 0x01EE and var_8004 and 1 <= var_8004 <= 1528:
                    wilds_found.append({
                        "species_id": var_8004,
                        "species_name": sp_names.get(var_8004, f"Species #{var_8004}"),
                        "level": var_8005 or 50,
                        "kind": "special_01ee",
                        "uncatchable": False,
                        "totem_boost": totem_boost or (0x01EF in specials_recent),
                    })
                elif sp_fn == 0x01EF and wilds_found:
                    wilds_found[-1]["totem_boost"] = True
                elif sp_fn in (0x0301, 0x02C5):
                    wilds_found.append({
                        "species_id": 0,
                        "species_name": "Boss / Totem Pool Encounter",
                        "level": 70,
                        "kind": f"boss_special_{sp_fn:04x}",
                        "uncatchable": True,
                        "totem_boost": True,
                    })
                pos += 3
                continue

            if op == 0x29 and pos + 3 <= len(rom):  # setflag
                flg = struct.unpack_from("<H", rom, pos + 1)[0]
                flags_recent.add(flg)
                if flg in (0x0028, 0x2215) and wilds_found:
                    wilds_found[-1]["uncatchable"] = True
                pos += 3
                continue

            if op == 0x2A and pos + 3 <= len(rom):  # clearflag
                flg = struct.unpack_from("<H", rom, pos + 1)[0]
                flags_recent.discard(flg)
                pos += 3
                continue

            if op == 0x5C and pos + 6 <= len(rom):  # trainerbattle
                subtype = rom[pos + 1]
                tid = struct.unpack_from("<H", rom, pos + 2)[0]
                if 1 <= tid < TRAINER_COUNT:
                    trainers_found.append(tid)
                # Standard trainerbattle sizes by subtype
                if subtype in (1, 2, 4, 7):
                    pos += 17
                elif subtype in (6, 8):
                    pos += 21
                elif subtype == 3:
                    pos += 9
                else:
                    pos += 13
                continue

            if op == 0xB6 and pos + 13 <= len(rom):  # setwildbattle (Quetzal 13-byte form)
                sp = struct.unpack_from("<H", rom, pos + 1)[0]
                lv = rom[pos + 3]
                if 1 <= sp <= 1528 and 1 <= lv <= 100:
                    wilds_found.append({
                        "species_id": sp,
                        "species_name": sp_names.get(sp, f"Species #{sp}"),
                        "level": lv,
                        "kind": "static_wild",
                        "uncatchable": bool(flags_recent & {0x0028, 0x2215}) or (0x0303 in specials_recent),
                        "totem_boost": 0x0303 in specials_recent,
                    })
                pos += 13
                continue

            if op == 0x6A:  # lock/special? Wait: in Quetzal 0x6A/0x30 can precede 2-byte arg or 1-byte
                pos += 1
                continue

            step = CMD_LENGTHS.get(op, 1)
            pos += step

    return trainers_found, wilds_found


def pack_terrain_grid(rom: bytes, layout_off: int) -> Tuple[int, int, str]:
    """Encode mapLayout metatile collision/water states as a compact string."""
    w, h, _border_ptr, map_ptr = struct.unpack_from("<IIII", rom, layout_off)
    moff = ptr_to_off(map_ptr, len(rom))
    if moff is None or moff + w * h * 2 > len(rom):
        return w, h, ""

    tiles = struct.unpack_from(f"<{w * h}H", rom, moff)
    chars: List[str] = []
    for t in tiles:
        col = (t >> 10) & 3
        elev = (t >> 12) & 15
        if col != 0:
            chars.append("#")
        elif elev == 1:
            chars.append("~")
        else:
            chars.append(".")
    return w, h, "".join(chars)


def extract_to_db(rom_path: str = ROM_PATH, db_path: str = DB_PATH) -> Dict[str, int]:
    """Extract maps, all trainers + coordinates, and boss/static Pokémon into SQLite."""
    with open(rom_path, "rb") as f:
        rom = f.read()

    conn = sqlite3.connect(db_path, timeout=15.0)
    cur = conn.cursor()

    sp_names = dict(cur.execute("SELECT id, name FROM pokemon").fetchall())
    move_names = dict(cur.execute("SELECT id, name FROM moves").fetchall())
    item_names = dict(cur.execute("SELECT id, name FROM items").fetchall())

    trainers = extract_all_trainers(rom, sp_names, move_names, item_names)
    trainer_map: Dict[int, Dict[str, Any]] = {t["trainer_id"]: t for t in trainers}

    cur.execute("DROP TABLE IF EXISTS maps")
    cur.execute("""
    CREATE TABLE maps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        map_group INTEGER,
        map_num INTEGER,
        name TEXT,
        region TEXT,
        mapsec INTEGER,
        mapsec_x INTEGER,
        mapsec_y INTEGER,
        mapsec_w INTEGER,
        mapsec_h INTEGER,
        width INTEGER,
        height INTEGER,
        connections_json TEXT,
        warps_json TEXT,
        terrain_grid TEXT,
        UNIQUE(map_group, map_num)
    )
    """)

    cur.execute("DROP TABLE IF EXISTS trainers_full")
    cur.execute("""
    CREATE TABLE trainers_full (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trainer_id INTEGER,
        name TEXT,
        trainer_class INTEGER,
        class_name TEXT,
        is_special INTEGER,
        party_size INTEGER,
        level_max INTEGER,
        has_mega INTEGER,
        object_gfx_id INTEGER,
        object_flag_id INTEGER,
        party_json TEXT,
        map_group INTEGER,
        map_num INTEGER,
        map_name TEXT,
        region TEXT,
        x INTEGER,
        y INTEGER
    )
    """)

    cur.execute("DROP TABLE IF EXISTS boss_pokemon")
    cur.execute("""
    CREATE TABLE boss_pokemon (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        species_id INTEGER,
        species_name TEXT,
        level INTEGER,
        kind TEXT,
        uncatchable INTEGER,
        totem_boost INTEGER,
        object_gfx_id INTEGER,
        object_flag_id INTEGER,
        map_group INTEGER,
        map_num INTEGER,
        map_name TEXT,
        region TEXT,
        x INTEGER,
        y INTEGER,
        script_offset TEXT
    )
    """)

    cur.execute("DROP TABLE IF EXISTS permanent_megas")
    cur.execute("""
    CREATE TABLE permanent_megas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        idx INTEGER,
        species_id INTEGER,
        name TEXT,
        display_name TEXT,
        base_species_id INTEGER,
        base_name TEXT,
        type1 TEXT,
        type2 TEXT,
        is_za INTEGER,
        flag_id INTEGER,
        map_group INTEGER,
        map_num INTEGER,
        map_name TEXT,
        region TEXT
    )
    """)

    map_rows = []
    map_lookup: Dict[Tuple[int, int], Tuple[str, str]] = {}
    trainer_placements: Dict[int, List[Tuple[int, int, str, str, int, int, int, int]]] = {}
    boss_rows = []
    seen_boss_keys: Set[Tuple[int, int, int, int, int]] = set()

    for g in range(NUM_MAP_GROUPS):
        gp_off = ptr_to_off(struct.unpack_from("<I", rom, MAP_GROUPS_PTR + g * 4)[0], len(rom))
        if gp_off is None:
            continue
        nxt_off = None
        if g < NUM_MAP_GROUPS - 1:
            nxt_off = ptr_to_off(struct.unpack_from("<I", rom, MAP_GROUPS_PTR + (g + 1) * 4)[0], len(rom))

        for m in range(150):
            if nxt_off is not None and gp_off + m * 4 >= nxt_off:
                break
            h_ptr = struct.unpack_from("<I", rom, gp_off + m * 4)[0]
            h_off = ptr_to_off(h_ptr, len(rom))
            if h_off is None:
                break

            l_ptr, ev_ptr, _ms_ptr, conn_ptr = struct.unpack_from("<4I", rom, h_off)
            l_off = ptr_to_off(l_ptr, len(rom))
            ev_off = ptr_to_off(ev_ptr, len(rom))
            if l_off is None or ev_off is None:
                break

            w, h = struct.unpack_from("<II", rom, l_off)
            if w == 0 or h == 0 or w > 500 or h > 500:
                break

            ms = rom[h_off + 0x14]
            loc_name, ms_x, ms_y, ms_w, ms_h = get_mapsec_info(rom, ms)
            region = classify_region(g, ms, loc_name)
            _, _, terrain_grid = pack_terrain_grid(rom, l_off)

            conns: List[Dict[str, Any]] = []
            c_off = ptr_to_off(conn_ptr, len(rom))
            if c_off is not None:
                c_cnt, cd_ptr = struct.unpack_from("<II", rom, c_off)
                cd_off = ptr_to_off(cd_ptr, len(rom))
                if cd_off is not None and c_cnt <= 24:
                    for ci in range(c_cnt):
                        c_dir, c_off_tile, tg, tm = struct.unpack_from("<IiBB", rom, cd_off + ci * 12)
                        if 1 <= c_dir <= 6:
                            conns.append({
                                "dir": c_dir,
                                "offset": c_off_tile,
                                "group": tg,
                                "num": tm,
                            })

            n_obj, n_warp, n_coord, _n_bg = rom[ev_off], rom[ev_off + 1], rom[ev_off + 2], rom[ev_off + 3]
            obj_off = ptr_to_off(struct.unpack_from("<I", rom, ev_off + 4)[0], len(rom))
            warp_off = ptr_to_off(struct.unpack_from("<I", rom, ev_off + 8)[0], len(rom))
            coord_off = ptr_to_off(struct.unpack_from("<I", rom, ev_off + 12)[0], len(rom))

            warps_list: List[Dict[str, int]] = []
            if warp_off is not None and n_warp < 100:
                for wi in range(n_warp):
                    wx, wy, _welev, wid, dm, dg = struct.unpack_from("<hhBBBB", rom, warp_off + wi * 8)
                    if 0 <= wx < w and 0 <= wy < h:
                        warps_list.append({
                            "x": wx,
                            "y": wy,
                            "warp_id": wid,
                            "dest_group": dg,
                            "dest_num": dm,
                        })

            map_rows.append((
                g, m, loc_name, region, ms, ms_x, ms_y, ms_w, ms_h, w, h,
                json.dumps(conns), json.dumps(warps_list), terrain_grid,
            ))
            map_lookup[(g, m)] = (loc_name, region)

            if obj_off is not None and n_obj < 120:
                for oi in range(n_obj):
                    obj = rom[obj_off + oi * 24 : obj_off + (oi + 1) * 24]
                    gfx_id = struct.unpack_from("<H", obj, 2)[0]
                    ox, oy = struct.unpack_from("<hh", obj, 4)
                    flag_id = struct.unpack_from("<H", obj, 20)[0]
                    sc_off = ptr_to_off(struct.unpack_from("<I", obj, 16)[0], len(rom))
                    if sc_off is None:
                        continue
                    t_hits, w_hits = scan_script_events(rom, sc_off, sp_names)
                    for tid in t_hits:
                        trainer_placements.setdefault(tid, []).append((g, m, loc_name, region, ox, oy, gfx_id, flag_id))
                    for wh in w_hits:
                        if wh["uncatchable"]:
                            continue
                        bkey = (wh["species_id"], g, m, ox, oy)
                        if bkey not in seen_boss_keys:
                            seen_boss_keys.add(bkey)
                            boss_rows.append((
                                wh["species_id"], wh["species_name"], wh["level"],
                                wh["kind"], 0, int(wh["totem_boost"]), gfx_id, flag_id,
                                g, m, loc_name, region, ox, oy, hex(sc_off),
                            ))

            if coord_off is not None and n_coord < 120:
                for ci in range(n_coord):
                    ce = rom[coord_off + ci * 16 : coord_off + (ci + 1) * 16]
                    cx, cy = struct.unpack_from("<hh", ce, 0)
                    sc_off = ptr_to_off(struct.unpack_from("<I", ce, 12)[0], len(rom))
                    if sc_off is None:
                        continue
                    t_hits, w_hits = scan_script_events(rom, sc_off, sp_names)
                    for tid in t_hits:
                        trainer_placements.setdefault(tid, []).append((g, m, loc_name, region, cx, cy, -1, 0))
                    for wh in w_hits:
                        if wh["uncatchable"]:
                            continue
                        bkey = (wh["species_id"], g, m, cx, cy)
                        if bkey not in seen_boss_keys:
                            seen_boss_keys.add(bkey)
                            boss_rows.append((
                                wh["species_id"], wh["species_name"], wh["level"],
                                wh["kind"], 0, int(wh["totem_boost"]), -1, 0,
                                g, m, loc_name, region, cx, cy, hex(sc_off),
                            ))

    # Build final trainers_full rows: placed instances + unplaced special/rematch trainers
    trainer_rows = []
    placed_tids: Set[int] = set()
    for tid, locs in trainer_placements.items():
        tr = trainer_map.get(tid)
        if not tr:
            continue
        placed_tids.add(tid)
        pjson = json.dumps(tr["party"])
        for g, m, loc_name, region, ox, oy, gfx_id, flag_id in locs:
            trainer_rows.append((
                tid, tr["name"], tr["trainer_class"], tr["class_name"],
                tr["is_special"], tr["party_size"], tr["level_max"], tr["has_mega"],
                gfx_id, flag_id, pjson,
                g, m, loc_name, region, ox, oy,
            ))

    for tid, tr in trainer_map.items():
        if tid not in placed_tids:
            trainer_rows.append((
                tid, tr["name"], tr["trainer_class"], tr["class_name"],
                tr["is_special"], tr["party_size"], tr["level_max"], tr["has_mega"],
                -1, 0, json.dumps(tr["party"]),
                -1, -1, "Special / Unplaced Event", "Special", 0, 0,
            ))

    # Build permanent_megas table from 0x118DCC2
    poke_meta = {
        pid: (nm, t1, t2)
        for pid, nm, t1, t2 in cur.execute("SELECT id, name, type1, type2 FROM pokemon").fetchall()
    }
    base_by_name: Dict[str, int] = {}
    for pid in sorted(poke_meta):
        if pid not in MEGA_SPECIES_SET and pid <= 1470:
            nm = poke_meta[pid][0]
            if nm not in base_by_name:
                base_by_name[nm] = pid

    mega_rows = []
    for idx in range(PERMANENT_MEGAS_COUNT):
        sp_id, flag_id, pmap = struct.unpack_from("<HHH", rom, PERMANENT_MEGAS_OFF + idx * 6)
        mg, mn = (pmap >> 8), (pmap & 0xFF)
        nm, t1, t2 = poke_meta.get(sp_id, (f"Species #{sp_id}", "Normal", "Normal"))
        base_id = base_by_name.get(nm, sp_id)
        if sp_id in (947, 948):
            disp = f"Primal {nm}"
        elif sp_id in (900, 912, 1497):
            disp = f"Mega {nm} X"
        elif sp_id in (901, 913, 1498):
            disp = f"Mega {nm} Y"
        elif sp_id in (1500, 1502, 1503):
            disp = f"Mega {nm} Z"
        else:
            disp = f"Mega {nm}"
        m_name, m_reg = map_lookup.get((mg, mn), (f"Map ({mg},{mn})", "Hoenn"))
        mega_rows.append((
            idx, sp_id, nm, disp, base_id, nm, t1, t2,
            int(sp_id >= 1471), flag_id, mg, mn, m_name, m_reg,
        ))

    cur.executemany(
        "INSERT INTO maps (map_group, map_num, name, region, mapsec, mapsec_x, mapsec_y, mapsec_w, mapsec_h, width, height, connections_json, warps_json, terrain_grid) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        map_rows,
    )
    cur.executemany(
        "INSERT INTO trainers_full (trainer_id, name, trainer_class, class_name, is_special, party_size, level_max, has_mega, object_gfx_id, object_flag_id, party_json, map_group, map_num, map_name, region, x, y) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        trainer_rows,
    )
    cur.executemany(
        "INSERT INTO boss_pokemon (species_id, species_name, level, kind, uncatchable, totem_boost, object_gfx_id, object_flag_id, map_group, map_num, map_name, region, x, y, script_offset) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        boss_rows,
    )
    cur.executemany(
        "INSERT INTO permanent_megas (idx, species_id, name, display_name, base_species_id, base_name, type1, type2, is_za, flag_id, map_group, map_num, map_name, region) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        mega_rows,
    )

    conn.commit()
    conn.close()

    return {
        "maps": len(map_rows),
        "trainers_placed": sum(1 for r in trainer_rows if r[11] >= 0),
        "trainers_total_rows": len(trainer_rows),
        "mega_trainers": sum(1 for r in trainer_rows if r[7] == 1),
        "special_trainers": sum(1 for r in trainer_rows if r[4] == 1),
        "static_pokemon": len(boss_rows),
        "permanent_megas": len(mega_rows),
    }


if __name__ == "__main__":
    print("Extracting ROM maps, trainers, and boss Pokémon...")
    res = extract_to_db()
    print("Done:", res)
