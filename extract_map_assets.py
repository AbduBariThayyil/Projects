#!/usr/bin/env python3
"""
Extract and cache authentic 16x16 in-game tileset textures for Hoenn maps (assets/map_tiles/{mg}_{mn}.png)
and overworld NPC/Trainer front sprites from gObjectEventGraphicsInfoPointers (assets/npc_sprites/{gfx_id}.png).
"""

import os
import sqlite3
import struct
from typing import Dict, List, Optional, Tuple
from PIL import Image

ROM_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba"
DB_PATH = "/home/vibecoder/Projects/quetzal_database.db"
BASE_DIR = "/home/vibecoder/Projects"
MAP_TILES_DIR = os.path.join(BASE_DIR, "assets", "map_tiles")
NPC_SPRITES_DIR = os.path.join(BASE_DIR, "assets", "npc_sprites")

MAP_GROUPS_PTR = 0x93ADCC
NUM_MAP_GROUPS = 40
GOBJ_TABLE_OFF = 0x10EADEC
NPC_PAL_TABLE_OFF = 0x10FE3A4


def ptr_to_off(ptr: int, rom_len: int) -> Optional[int]:
    if 0x08000000 <= ptr < 0x08000000 + rom_len:
        return ptr - 0x08000000
    return None


def decompress_lz77(rom: bytes, off: Optional[int]) -> bytes:
    if off is None or off + 4 > len(rom) or rom[off] != 0x10:
        return b""
    size = rom[off + 1] | (rom[off + 2] << 8) | (rom[off + 3] << 16)
    if size <= 0 or size > 0x40000:
        return b""
    out = bytearray()
    pos = off + 4
    rlen = len(rom)
    while len(out) < size and pos < rlen:
        flags = rom[pos]
        pos += 1
        for bit in range(8):
            if len(out) >= size or pos >= rlen:
                break
            if flags & (0x80 >> bit):
                if pos + 2 > rlen:
                    break
                b1, b2 = rom[pos], rom[pos + 1]
                pos += 2
                length = (b1 >> 4) + 3
                disp = (((b1 & 0x0F) << 8) | b2) + 1
                for _ in range(length):
                    if len(out) >= size:
                        break
                    out.append(out[-disp] if disp <= len(out) else 0)
            else:
                out.append(rom[pos])
                pos += 1
    return bytes(out[:size])


def decode_palettes(raw: bytes, pal_count: int = 16) -> List[List[Tuple[int, int, int, int]]]:
    pals: List[List[Tuple[int, int, int, int]]] = []
    for p in range(pal_count):
        base = p * 32
        if base + 32 > len(raw):
            pals.append([(0, 0, 0, 255)] * 16)
            continue
        pal = []
        vals = struct.unpack_from("<16H", raw, base)
        for ci, val in enumerate(vals):
            r = (val & 0x1F) * 255 // 31
            g = ((val >> 5) & 0x1F) * 255 // 31
            b = ((val >> 10) & 0x1F) * 255 // 31
            pal.append((r, g, b, 0 if ci == 0 else 255))
        pals.append(pal)
    return pals


def decode_tileset(rom: bytes, ts_ptr: int) -> Optional[dict]:
    off = ptr_to_off(ts_ptr, len(rom))
    if off is None or off + 24 > len(rom):
        return None
    comp, sec, _p1, _p2, tiles_p, pals_p, meta_p, attr_p, _cb = struct.unpack_from("<BBBB5I", rom, off)
    t_off = ptr_to_off(tiles_p, len(rom))
    p_off = ptr_to_off(pals_p, len(rom))
    m_off = ptr_to_off(meta_p, len(rom))
    if t_off is None or p_off is None or m_off is None:
        return None
    tiles = decompress_lz77(rom, t_off) if comp else rom[t_off : t_off + 512 * 32]
    pals = decode_palettes(rom[p_off : p_off + 16 * 32], 16)
    return {"tiles": tiles, "pals": pals, "meta_off": m_off, "attr_off": ptr_to_off(attr_p, len(rom))}


def build_metatile_cache(
    rom: bytes,
    ts1: dict,
    ts2: Optional[dict],
) -> Dict[int, Image.Image]:
    """Build cached 16x16 RGBA PIL images lazily per metatile id for a (ts1, ts2) pair."""
    if ts2 is not None:
        pals = ts1["pals"][:6] + ts2["pals"][6:13] + ts1["pals"][13:16]
    else:
        pals = ts1["pals"]

    subtile_cache: Dict[Tuple[int, bool], List[Tuple[int, int, int, int]]] = {}

    def get_subtile(st_word: int, opaque: bool) -> Optional[List[Tuple[int, int, int, int]]]:
        key = (st_word, opaque)
        cached = subtile_cache.get(key)
        if cached is not None:
            return cached
        tid = st_word & 0x3FF
        hflip = (st_word >> 10) & 1
        vflip = (st_word >> 11) & 1
        pal_id = (st_word >> 12) & 0xF
        pal = pals[pal_id]
        if tid < 512:
            t_buf = ts1["tiles"]
            t_idx = tid
        elif ts2 is not None:
            t_buf = ts2["tiles"]
            t_idx = tid - 512
        else:
            return None
        base = t_idx * 32
        if base + 32 > len(t_buf):
            return None
        pixels: List[Tuple[int, int, int, int]] = [(0, 0, 0, 0)] * 64
        for sy in range(8):
            ry = (7 - sy) if vflip else sy
            row_off = base + ry * 4
            dst_row = sy * 8
            for sx in range(8):
                rx = (7 - sx) if hflip else sx
                b = t_buf[row_off + (rx >> 1)]
                ci = (b >> 4) if (rx & 1) else (b & 0xF)
                if ci == 0:
                    if opaque:
                        r, g, b_, _ = pal[0]
                        pixels[dst_row + sx] = (r, g, b_, 255)
                else:
                    pixels[dst_row + sx] = pal[ci]
        subtile_cache[key] = pixels
        return pixels

    mt_cache: Dict[int, Image.Image] = {}

    def get_metatile(mid: int) -> Image.Image:
        img = mt_cache.get(mid)
        if img is not None:
            return img
        if mid < 512:
            mo = ts1["meta_off"] + mid * 16
        elif ts2 is not None:
            mo = ts2["meta_off"] + (mid - 512) * 16
        else:
            blank = Image.new("RGBA", (16, 16), (0, 0, 0, 255))
            mt_cache[mid] = blank
            return blank

        if mo + 16 > len(rom):
            blank = Image.new("RGBA", (16, 16), (0, 0, 0, 255))
            mt_cache[mid] = blank
            return blank

        sub = struct.unpack_from("<8H", rom, mo)
        buf = [(0, 0, 0, 255)] * 256
        # Bottom layer (0..3)
        for qx, qy, word in ((0, 0, sub[0]), (8, 0, sub[1]), (0, 8, sub[2]), (8, 8, sub[3])):
            spix = get_subtile(word, True)
            if spix:
                for sy in range(8):
                    row_dst = (qy + sy) * 16 + qx
                    row_src = sy * 8
                    buf[row_dst : row_dst + 8] = spix[row_src : row_src + 8]
        # Top layer (4..7) alpha blend
        for qx, qy, word in ((0, 0, sub[4]), (8, 0, sub[5]), (0, 8, sub[6]), (8, 8, sub[7])):
            spix = get_subtile(word, False)
            if spix:
                for sy in range(8):
                    row_dst = (qy + sy) * 16 + qx
                    row_src = sy * 8
                    for sx in range(8):
                        px_rgba = spix[row_src + sx]
                        if px_rgba[3]:
                            buf[row_dst + sx] = px_rgba

        mt_img = Image.new("RGBA", (16, 16))
        mt_img.putdata(buf)
        mt_cache[mid] = mt_img
        return mt_img

    return get_metatile  # type: ignore[return-value]


def extract_map_tiles(rom: bytes, db_path: str = DB_PATH) -> int:
    os.makedirs(MAP_TILES_DIR, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    rows = conn.execute(
        "SELECT map_group, map_num FROM maps WHERE region='Hoenn' OR map_group <= 33 ORDER BY map_group, map_num"
    ).fetchall()
    conn.close()

    ts_cache: Dict[int, Optional[dict]] = {}
    mt_fn_cache: Dict[Tuple[int, int], object] = {}

    rendered = 0
    for mg, mn in rows:
        gp_off = ptr_to_off(struct.unpack_from("<I", rom, MAP_GROUPS_PTR + mg * 4)[0], len(rom))
        if gp_off is None:
            continue
        hp_off = ptr_to_off(struct.unpack_from("<I", rom, gp_off + mn * 4)[0], len(rom))
        if hp_off is None:
            continue
        l_off = ptr_to_off(struct.unpack_from("<I", rom, hp_off)[0], len(rom))
        if l_off is None:
            continue
        w, h, _b_ptr, m_ptr, t1_ptr, t2_ptr = struct.unpack_from("<6I", rom, l_off)
        m_off = ptr_to_off(m_ptr, len(rom))
        if m_off is None or w <= 0 or h <= 0 or m_off + w * h * 2 > len(rom):
            continue

        if t1_ptr not in ts_cache:
            ts_cache[t1_ptr] = decode_tileset(rom, t1_ptr)
        if t2_ptr not in ts_cache:
            ts_cache[t2_ptr] = decode_tileset(rom, t2_ptr) if t2_ptr else None

        ts1 = ts_cache[t1_ptr]
        ts2 = ts_cache[t2_ptr]
        if ts1 is None:
            continue

        pair_key = (t1_ptr, t2_ptr)
        get_metatile = mt_fn_cache.get(pair_key)
        if get_metatile is None:
            get_metatile = build_metatile_cache(rom, ts1, ts2)
            mt_fn_cache[pair_key] = get_metatile

        grid = struct.unpack_from(f"<{w * h}H", rom, m_off)
        canvas = Image.new("RGB", (w * 16, h * 16), (0, 0, 0))
        for my in range(h):
            y_px = my * 16
            row_start = my * w
            for mx in range(w):
                mid = grid[row_start + mx] & 0x3FF
                tile_img = get_metatile(mid)  # type: ignore[operator]
                canvas.paste(tile_img, (mx * 16, y_px))

        out_path = os.path.join(MAP_TILES_DIR, f"{mg}_{mn}.png")
        canvas.save(out_path, format="PNG", optimize=False)
        rendered += 1

    return rendered


def extract_npc_sprites(rom: bytes, db_path: str = DB_PATH) -> int:
    os.makedirs(NPC_SPRITES_DIR, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    used_gfxs = sorted(
        {
            r[0]
            for r in conn.execute("SELECT DISTINCT object_gfx_id FROM trainers_full WHERE object_gfx_id >= 0").fetchall()
        }
        | {
            r[0]
            for r in conn.execute("SELECT DISTINCT object_gfx_id FROM boss_pokemon WHERE object_gfx_id >= 0").fetchall()
        }
    )
    conn.close()

    # Load all object event sprite palettes by tag
    pals_by_tag: Dict[int, List[Tuple[int, int, int, int]]] = {}
    for i in range(3200):
        off = NPC_PAL_TABLE_OFF + i * 8
        if off + 8 > len(rom):
            break
        p, tag = struct.unpack_from("<IH", rom, off)
        if p == 0 and tag == 0:
            break
        po = ptr_to_off(p, len(rom))
        if po is not None and tag:
            pals_by_tag[tag] = decode_palettes(rom[po : po + 32], 1)[0]

    extracted = 0
    for gfx_id in used_gfxs:
        ptr_off = GOBJ_TABLE_OFF + gfx_id * 4
        if ptr_off + 4 > len(rom):
            continue
        po = ptr_to_off(struct.unpack_from("<I", rom, ptr_off)[0], len(rom))
        if po is None or po + 36 > len(rom):
            continue
        _tt, pal_tag, _pt2, sz, wid, hgt, _bits = struct.unpack_from("<HHHHhhI", rom, po)
        if wid <= 0 or hgt <= 0 or wid > 64 or hgt > 64:
            continue
        pal = pals_by_tag.get(pal_tag)
        if pal is None:
            continue
        imgs_off = ptr_to_off(struct.unpack_from("<I", rom, po + 28)[0], len(rom))
        if imgs_off is None or imgs_off + 8 > len(rom):
            continue
        f0_ptr, f0_sz = struct.unpack_from("<IH", rom, imgs_off)
        d_off = ptr_to_off(f0_ptr, len(rom))
        if d_off is None:
            continue
        if rom[d_off : d_off + 4] == b"FFP2":
            off0 = struct.unpack_from("<I", rom, d_off + 0x10)[0] & 0x7FFFFFFF
            raw = rom[d_off + off0 : d_off + off0 + f0_sz]
        else:
            raw = rom[d_off : d_off + f0_sz]
        if len(raw) < wid * hgt // 2:
            continue

        im = Image.new("RGBA", (wid, hgt), (0, 0, 0, 0))
        px = im.load()
        txc, tyc = wid // 8, hgt // 8
        for ty in range(tyc):
            for tx in range(txc):
                tbase = (ty * txc + tx) * 32
                for sy in range(8):
                    for sx in range(8):
                        b = raw[tbase + sy * 4 + (sx >> 1)]
                        ci = (b >> 4) if (sx & 1) else (b & 0xF)
                        if ci != 0:
                            px[tx * 8 + sx, ty * 8 + sy] = pal[ci]

        im.save(os.path.join(NPC_SPRITES_DIR, f"{gfx_id}.png"), format="PNG")
        extracted += 1

    return extracted


if __name__ == "__main__":
    with open(ROM_PATH, "rb") as f:
        rom_bytes = f.read()
    m_cnt = extract_map_tiles(rom_bytes)
    n_cnt = extract_npc_sprites(rom_bytes)
    print(f"Rendered {m_cnt} Hoenn map tile PNGs and {n_cnt} NPC overworld sprite PNGs.")
