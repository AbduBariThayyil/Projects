#!/usr/bin/env python3
"""Extract all 24x24 4bpp item sprites directly from Moemon Quetzal.gba."""

import os
import sqlite3
import struct
from PIL import Image

ROM_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba"
DB_PATH = "/home/vibecoder/Projects/dexnav_app/dexnav_database.db"
OUT_DIR = "/home/vibecoder/Projects/quetzal_atlas/assets/item_sprites"
G_ITEM_ICON_TABLE = 0x12C69E4


def lz77_decomp(data: bytes, off: int):
    if off < 0 or off + 4 >= len(data) or data[off] != 0x10:
        return None
    out_len = struct.unpack_from("<I", data, off)[0] >> 8
    if out_len > 65536 or out_len == 0:
        return None
    out = bytearray()
    pos = off + 4
    while len(out) < out_len and pos < len(data):
        flags = data[pos]
        pos += 1
        for b in range(8):
            if len(out) >= out_len:
                break
            if flags & (0x80 >> b):
                if pos + 1 >= len(data):
                    break
                hi, lo = data[pos], data[pos + 1]
                pos += 2
                cnt = (hi >> 4) + 3
                disp = (((hi & 0xF) << 8) | lo) + 1
                for _ in range(cnt):
                    out.append(out[-disp] if disp <= len(out) else 0)
            else:
                out.append(data[pos])
                pos += 1
    return bytes(out)


def decode_item_24x24(tiles: bytes, pal_bytes: bytes) -> Image.Image:
    pal = []
    for i in range(16):
        c = struct.unpack_from("<H", pal_bytes, i * 2)[0]
        r = (c & 0x1F) << 3
        g = ((c >> 5) & 0x1F) << 3
        b = ((c >> 10) & 0x1F) << 3
        pal.append((r, g, b, 0 if i == 0 else 255))

    # 24x24 = 3x3 tiles of 8x8 (288 bytes)
    im = Image.new("RGBA", (24, 24))
    px = im.load()
    for t in range(min(9, len(tiles) // 32)):
        tx = (t % 3) * 8
        ty = (t // 3) * 8
        for y in range(8):
            for x in range(0, 8, 2):
                byte = tiles[t * 32 + y * 4 + x // 2]
                px[tx + x, ty + y] = pal[byte & 0xF]
                px[tx + x + 1, ty + y] = pal[(byte >> 4) & 0xF]
    return im


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    rom = open(ROM_PATH, "rb").read()
    conn = sqlite3.connect(DB_PATH)
    item_ids = [r[0] for r in conn.execute("SELECT id FROM items ORDER BY id").fetchall()]
    conn.close()

    ok = 0
    for iid in [0] + item_ids:
        off = G_ITEM_ICON_TABLE + iid * 8
        if off + 8 > len(rom):
            break
        t_ptr, p_ptr = struct.unpack_from("<II", rom, off)
        if not (0x08000000 <= t_ptr < 0x0A000000 and 0x08000000 <= p_ptr < 0x0A000000):
            continue
        tiles = lz77_decomp(rom, t_ptr - 0x08000000)
        pal = lz77_decomp(rom, p_ptr - 0x08000000)
        if not tiles or not pal or len(pal) < 32:
            continue
        im = decode_item_24x24(tiles, pal)
        im.save(os.path.join(OUT_DIR, f"{iid}.png"))
        ok += 1

    print(f"Extracted {ok} / {len(item_ids) + 1} item sprites from {ROM_PATH} -> {OUT_DIR}")


if __name__ == "__main__":
    main()
