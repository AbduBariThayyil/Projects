#!/usr/bin/env python3
"""Safely max PP for a party Pokémon's move in Moemon Quetzal.sav (defaults to Slot 1, Move 1 -> 255 PP)."""

import argparse
import os
import shutil
import struct
import sys

from quetzal_save_reader import (
    DEFAULT_SAVE_PATH,
    SECTOR_SIZE,
    QuetzalSaveParser,
    calc_sector_checksum,
)


def max_party_move_pp(
    save_path: str = DEFAULT_SAVE_PATH,
    slot: int = 1,
    move_num: int = 1,
    pp_value: int = 255,
    backup: bool = True,
) -> dict:
    """Set current PP of party `slot` (1-6) move `move_num` (1-4) to `pp_value` (0-255) and update sector checksum."""
    if not (1 <= slot <= 6):
        raise ValueError(f"slot must be 1..6, got {slot}")
    if not (1 <= move_num <= 4):
        raise ValueError(f"move_num must be 1..4, got {move_num}")
    if not (0 <= pp_value <= 255):
        raise ValueError(f"pp_value must be 0..255 (u8 limit), got {pp_value}")

    parser = QuetzalSaveParser(save_path)
    sec1_phys = parser.sector_map.get(1)
    if sec1_phys is None:
        raise RuntimeError("Could not locate SaveBlock1 (Sector ID 1) in active save slot.")

    raw = bytearray(parser.raw_data)
    sec_start = sec1_phys * SECTOR_SIZE
    sec1 = bytearray(raw[sec_start : sec_start + SECTOR_SIZE])

    party_count = min(sec1[0x6A4], 6)
    if slot > party_count:
        raise ValueError(f"Party only has {party_count} Pokémon (requested Slot {slot}).")

    mon_off = 0x6A8 + (slot - 1) * 104
    species_id = int.from_bytes(sec1[mon_off + 0x28 : mon_off + 0x2A], "little")
    move_id = int.from_bytes(
        sec1[mon_off + 0x34 + 2 * (move_num - 1) : mon_off + 0x36 + 2 * (move_num - 1)],
        "little",
    )
    if move_id == 0:
        raise ValueError(f"Slot {slot} has no move in Move {move_num}.")

    pp_off = mon_off + 0x3C + (move_num - 1)
    old_pp = sec1[pp_off]
    sec1[pp_off] = pp_value

    # Recompute Sector 1 checksum (bytes 0x000..0xFF4 -> u16 @ 0xFF6)
    new_chk = calc_sector_checksum(bytes(sec1))
    struct.pack_into("<H", sec1, 0xFF6, new_chk)
    raw[sec_start : sec_start + SECTOR_SIZE] = sec1

    if backup:
        bak_path = f"{save_path}.bak"
        shutil.copy2(save_path, bak_path)

    tmp_path = f"{save_path}.tmp"
    with open(tmp_path, "wb") as f:
        f.write(raw)
    os.replace(tmp_path, save_path)

    return {
        "active_slot": parser.active_slot,
        "party_slot": slot,
        "species_id": species_id,
        "move_num": move_num,
        "move_id": move_id,
        "old_pp": old_pp,
        "new_pp": pp_value,
        "checksum": f"0x{new_chk:04x}",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Max PP for a party Pokémon move in Moemon Quetzal.sav")
    ap.add_argument("--save", default=DEFAULT_SAVE_PATH, help="Path to .sav file")
    ap.add_argument("--slot", type=int, default=1, help="Party slot 1..6 (default: 1)")
    ap.add_argument("--move", type=int, default=1, help="Move slot 1..4 (default: 1)")
    ap.add_argument("--pp", type=int, default=255, help="Target PP 0..255 (default: 255)")
    ap.add_argument("--no-backup", action="store_true", help="Skip creating .sav.bak")
    args = ap.parse_args()

    res = max_party_move_pp(
        save_path=args.save,
        slot=args.slot,
        move_num=args.move,
        pp_value=args.pp,
        backup=not args.no_backup,
    )
    print(
        f"Updated Slot {res['party_slot']} (Species #{res['species_id']}) Move {res['move_num']} "
        f"(#{res['move_id']}): PP {res['old_pp']} -> {res['new_pp']} (Sector 1 checksum {res['checksum']})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
