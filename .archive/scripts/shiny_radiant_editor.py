#!/usr/bin/env python3
"""
Quick script to add Shiny and Radiant (perfect IVs) to a Pokémon in Moemon Quetzal save.
Run this to modify the Party Blaziken (Slot 1, Species 921) right now.
"""

import struct
import os

SAVE_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.sav"
BACKUP_PATH = SAVE_PATH + ".bak_shiny"

SECTOR_SIZE = 0x1000
SECTOR_DATA_SIZE = 0xF80  # 3968 bytes of data per sector (0x1000 - 0x80 checksum)

# Shiny determination in Gen 3:
# shiny = ((TID_high ^ TID_low) ^ (pid_high ^ pid_low)) < 8
# where TID_high = ot_id >> 16, TID_low = ot_id & 0xFFFF
# pid_high = pid >> 16, pid_low = pid & 0xFFFF

def calc_checksum(data: bytes) -> int:
    """Calculate Gen 3 save sector checksum (sum of 16-bit words)."""
    total = 0
    for i in range(0, len(data), 2):
        if i + 1 < len(data):
            total += struct.unpack_from("<H", data, i)[0]
    return total & 0xFFFF

def read_u16(data, off):
    return struct.unpack_from("<H", data, off)[0]

def write_u16(data, off, val):
    struct.pack_into("<H", data, off, val)

def read_u32(data, off):
    return struct.unpack_from("<I", data, off)[0]

def write_u32(data, off, val):
    struct.pack_into("<I", data, off, val)

def make_shiny(pid: int, ot_id: int) -> int:
    """Calculate a PID that makes the Pokémon shiny given OT ID."""
    # shiny if: ((ot_id_high ^ ot_id_low) ^ (pid_high ^ pid_low)) < 8
    ot_high = ot_id >> 16
    ot_low = ot_id & 0xFFFF
    target = ot_high ^ ot_low
    # We need (pid_high ^ pid_low) = target ^ k where k < 8
    # Pick k=0: pid_high ^ pid_low = target
    # Choose pid_low = 0, then pid_high = target
    pid_high = target & 0xFFFF
    pid_low = 0
    new_pid = (pid_high << 16) | pid_low
    return new_pid

def main():
    # Backup first
    import shutil
    shutil.copy2(SAVE_PATH, BACKUP_PATH)
    print(f"Backed up to {BACKUP_PATH}")

    with open(SAVE_PATH, "rb") as f:
        raw = bytearray(f.read())

    # Active SaveBlock1 is at physical sector 15 (found via parser)
    phys = 15
    sec1 = bytearray(raw[phys * SECTOR_SIZE : phys * SECTOR_SIZE + SECTOR_DATA_SIZE])

    # Party Pokémon starts at 0x6A8, each is 104 bytes (0x68)
    party_start = 0x6A8
    party_size = 104

    # Party count at 0x6A4
    party_count = min(sec1[0x6A4], 6)
    print(f"Party count: {party_count}")

    # Slot 1 (index 0)
    slot = 0
    party_off = party_start + slot * party_size

    print(f"Party slot {slot+1} at offset 0x{party_off:X}")

    # Read current data
    pid = read_u32(sec1, party_off + 0x00)
    ot_id = read_u32(sec1, party_off + 0x04)
    species = read_u16(sec1, party_off + 0x28)
    item = read_u16(sec1, party_off + 0x2A)
    exp = read_u32(sec1, party_off + 0x2C)
    level = sec1[party_off + 0x58]
    current_hp = read_u16(sec1, party_off + 0x23)
    max_hp = read_u16(sec1, party_off + 0x5A)

    print(f"Species: {species}")
    print(f"Level: {level}")
    print(f"PID: 0x{pid:08X}")
    print(f"OT ID: 0x{ot_id:08X}")

    # IVs at 0x50 (packed in 32-bit word)
    iv_w = read_u32(sec1, party_off + 0x50)
    ivs = [(iv_w >> (5 * i)) & 31 for i in range(6)]
    print(f"Current IVs: {ivs}")

    # EVs at 0x40-0x45 (6 bytes)
    evs = list(sec1[party_off + 0x40 : party_off + 0x46])
    print(f"Current EVs: {evs}")

    # Nature from PID
    nature_id = pid % 25
    print(f"Current nature (from PID): {nature_id}")

    # Ability (0x57 upper 2 bits)
    ability_num = (sec1[party_off + 0x57] >> 4) & 3
    print(f"Current ability slot: {ability_num}")

    # Shiny check
    shiny = (((ot_id >> 16) ^ (ot_id & 0xFFFF) ^ (pid >> 16) ^ (pid & 0xFFFF)) < 8)
    print(f"Current shiny: {shiny}")

    # ===== MODIFICATIONS =====

    # 1. Make Shiny - modify PID
    new_pid = make_shiny(pid, ot_id)
    print(f"New shiny PID: 0x{new_pid:08X}")
    write_u32(sec1, party_off + 0x00, new_pid)

    # 2. Make Radiant - Perfect IVs (31 each)
    # IVs are packed in 0x50: 5 bits each, 6 stats = 30 bits
    iv_packed = 0
    for i in range(6):
        iv_packed |= (31 << (5 * i))
    write_u32(sec1, party_off + 0x50, iv_packed)
    print("Set IVs to 31/31/31/31/31/31")

    # 3. Max EVs (252 HP, 252 Atk, 4 Def = 508 total, close to 510 cap)
    max_evs = [252, 252, 4, 0, 0, 0]
    for i, ev in enumerate(max_evs):
        sec1[party_off + 0x40 + i] = ev
    print(f"Set EVs to {max_evs}")

    # 4. Set beneficial nature (Adamant = 1 for physical attacker)
    # Nature is derived from PID % 25, so we need PID % 25 = 1
    target_nature = 1  # Adamant
    pid_high = new_pid >> 16
    base_mod = (pid_high << 16) % 25
    pid_low = (target_nature - base_mod) % 25
    new_pid = (pid_high << 16) | pid_low
    write_u32(sec1, party_off + 0x00, new_pid)
    print(f"Adjusted PID for Adamant nature: 0x{new_pid:08X}")

    # 5. Set ability to Hidden Ability (slot 2)
    # ability_num is at 0x57 upper 2 bits
    current_ability_byte = sec1[party_off + 0x57]
    sec1[party_off + 0x57] = (current_ability_byte & 0x0F) | (2 << 4)
    print("Set ability slot to Hidden Ability (2)")

    # ===== WRITE BACK =====

    # Recalculate checksum
    checksum = calc_checksum(sec1)
    write_u16(raw, phys * SECTOR_SIZE + SECTOR_DATA_SIZE - 4, checksum)
    raw[phys * SECTOR_SIZE : phys * SECTOR_SIZE + SECTOR_DATA_SIZE] = sec1

    with open(SAVE_PATH, "wb") as f:
        f.write(raw)

    print(f"\nDone! Modified save written to {SAVE_PATH}")
    print("Restart your emulator and load the save (don't load a save state).")

if __name__ == "__main__":
    main()