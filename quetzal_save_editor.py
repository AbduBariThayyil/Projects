#!/usr/bin/env python3
"""
Pokémon Quetzal Comprehensive Save Editor Engine
Safely edits Trainer metadata, Money, Flags, Permanent Megas, NatDex,
22-bit packed Bag pockets, 104-byte Party Pokémon, and 31-byte packed PC Boxes.
Always creates a .sav.bak backup and recalculates modified sector checksums.
"""

import os
import shutil
import sqlite3
import struct
from typing import Any, Dict, List, Optional, Tuple

from quetzal_save_reader import (
    DEFAULT_DB_PATH,
    DEFAULT_SAVE_PATH,
    GEN3_CHARMAP,
    NATURES,
    SECTOR_DATA_SIZE,
    SECTOR_SIZE,
    QuetzalSaveParser,
    calc_sector_checksum,
    decode_gen3_text,
    get_bitfield,
    read_bits,
)

DEFAULT_ROM_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba"

MAX_BAG_QUANTITY = 9999
MAX_MONEY = 9999999
PARTY_MON_SIZE = 104
PARTY_OFFSET = 0x6A8
PARTY_COUNT_OFFSET = 0x6A4
MONEY_OFFSET = 0x918
ENC_KEY_OFFSET = 0x2C
NATDEX_OWNED_OFFSET = 0x9D0  # Sector 4
NATDEX_SEEN_OFFSET = 0xAE0   # Sector 4
NATDEX_BYTES = 130           # 1040 bits

# ROM offsets for gItems (pocket) and item -> local_idx mapping
ROM_GITEMS_ADDR = 0x091EECE8  # unused fallback
ROM_ITEM_STRUCT_ADDR = 0x091E8B90
ROM_ITEM_STRUCT_SIZE = 0x1C
ROM_ITEM_POCKET_OFF = 0x12
ROM_LOCAL_IDX_ADDR = 0x09200966
ROM_POCKET_PTRS_ADDR = 0x09200924
ROM_POCKET_SIZES_ADDR = 0x09200950

POCKET_NAMES = {
    1: "Items",
    2: "Medicine",
    3: "Poké Balls",
    4: "TMs & HMs",
    5: "Berries",
    6: "Key Items",
    7: "Mega Stones",
    8: "Treasures",
    9: "Mint / Candy",
    10: "Extra",
}

# Build reverse Gen3 charmap
_REV_GEN3: Dict[str, int] = {}
for _code, _ch in GEN3_CHARMAP.items():
    if _ch and _ch not in _REV_GEN3:
        _REV_GEN3[_ch] = _code
_REV_GEN3[" "] = 0x00


def encode_gen3_text(text: str, length: int) -> bytes:
    """Encode string into fixed-length Gen 3 0xFF-terminated byte array."""
    out = bytearray([0xFF] * length)
    for i, ch in enumerate(text[:length]):
        out[i] = _REV_GEN3.get(ch, 0x00)
    return bytes(out)


def set_bitfield(val: int, offset: int, width: int, new_val: int) -> int:
    """Set width bits at offset in integer val."""
    mask = ((1 << width) - 1) << offset
    return (val & ~mask) | ((new_val & ((1 << width) - 1)) << offset)


def write_bits(val: int, n_bytes: int) -> bytes:
    """Serialize little-endian integer into n_bytes."""
    return val.to_bytes(n_bytes, "little")


def _bag_byte_addr(byte_idx: int) -> int:
    """Map virtual bag byte index to SaveBlock1 offset (ROM 0x08142A74)."""
    if byte_idx <= 0x0C07:
        return 0x0940 + byte_idx
    rel = (byte_idx - 0x0C08) & 0xFFFF
    if rel <= 0x04D7:
        return 0x29D8 + rel
    return 0x3535 + rel


class QuetzalSaveEditor:
    """Safe, full-featured Save Editor for Pokémon Quetzal (.sav)."""

    def __init__(
        self,
        save_path: str = DEFAULT_SAVE_PATH,
        db_path: str = DEFAULT_DB_PATH,
        rom_path: str = DEFAULT_ROM_PATH,
    ):
        self.save_path = save_path
        self.db_path = db_path
        self.rom_path = rom_path
        self.parser = QuetzalSaveParser(save_path, db_path)
        self.data = bytearray(self.parser.raw_data)
        self.sector_map = dict(self.parser.sector_map)
        self.dirty_sectors: set[int] = set()
        self._rom_bytes: Optional[bytes] = None

    def _get_rom(self) -> bytes:
        if self._rom_bytes is None:
            if not os.path.exists(self.rom_path):
                raise FileNotFoundError(f"ROM not found for item pocket lookup: {self.rom_path}")
            with open(self.rom_path, "rb") as f:
                self._rom_bytes = f.read()
        return self._rom_bytes

    def _sec_off(self, sid: int) -> int:
        phys = self.sector_map.get(sid)
        if phys is None:
            raise KeyError(f"Logical sector {sid} not found in active save slot")
        return phys * SECTOR_SIZE

    def _get_sec(self, sid: int) -> bytearray:
        off = self._sec_off(sid)
        return self.data[off : off + SECTOR_SIZE]

    def _write_sec(self, sid: int, buf: bytes | bytearray) -> None:
        off = self._sec_off(sid)
        self.data[off : off + SECTOR_SIZE] = buf
        self.dirty_sectors.add(sid)

    def _get_enc_key(self) -> int:
        sec0 = self._get_sec(0)
        return struct.unpack_from("<I", sec0, ENC_KEY_OFFSET)[0]

    def _read_sb1(self) -> bytearray:
        sb1 = bytearray()
        for sid in (1, 2, 3, 4):
            sb1.extend(self._get_sec(sid)[:SECTOR_DATA_SIZE])
        return sb1

    def _write_sb1(self, sb1: bytearray) -> None:
        for idx, sid in enumerate((1, 2, 3, 4)):
            chunk = sb1[idx * SECTOR_DATA_SIZE : (idx + 1) * SECTOR_DATA_SIZE]
            sec = bytearray(self._get_sec(sid))
            if sec[:SECTOR_DATA_SIZE] != chunk:
                sec[:SECTOR_DATA_SIZE] = chunk
                self._write_sec(sid, sec)

    def save(self, create_backup: bool = True) -> Dict[int, int]:
        """Recalculate checksums for all dirty sectors and atomically write .sav."""
        if create_backup:
            bak_path = self.save_path + ".bak"
            if not os.path.exists(bak_path):
                shutil.copy2(self.save_path, bak_path)

        checksums: Dict[int, int] = {}
        for sid in sorted(self.dirty_sectors):
            off = self._sec_off(sid)
            sec = bytearray(self.data[off : off + SECTOR_SIZE])
            chk = calc_sector_checksum(sec)
            struct.pack_into("<H", sec, 0xFF6, chk)
            self.data[off : off + SECTOR_SIZE] = sec
            checksums[sid] = chk

        tmp_path = self.save_path + ".tmp"
        with open(tmp_path, "wb") as f:
            f.write(self.data)
        os.replace(tmp_path, self.save_path)
        self.dirty_sectors.clear()
        return checksums

    def reload(self) -> None:
        """Reload save data from disk."""
        self.parser = QuetzalSaveParser(self.save_path, self.db_path)
        self.data = bytearray(self.parser.raw_data)
        self.sector_map = dict(self.parser.sector_map)
        self.dirty_sectors.clear()

    # ------------------------------------------------------------------
    # Bag / Inventory (22-bit packed slots)
    # ------------------------------------------------------------------
    def get_item_pocket_info(self, item_id: int) -> Tuple[int, int]:
        """Return (pocket_1based, local_idx) for an item_id from ROM."""
        rom = self._get_rom()
        pocket = rom[ROM_ITEM_STRUCT_ADDR - 0x08000000 + item_id * ROM_ITEM_STRUCT_SIZE + ROM_ITEM_POCKET_OFF]
        local_idx = rom[ROM_LOCAL_IDX_ADDR - 0x08000000 + item_id]
        return pocket, local_idx

    def _pocket_local_to_item_id(self, pocket_1based: int, local_idx: int) -> int:
        rom = self._get_rom()
        sz = struct.unpack_from("<H", rom, ROM_POCKET_SIZES_ADDR - 0x08000000 + (pocket_1based - 1) * 2)[0]
        ptr = struct.unpack_from("<I", rom, ROM_POCKET_PTRS_ADDR - 0x08000000 + (pocket_1based - 1) * 4)[0]
        if local_idx >= sz:
            return 0
        return struct.unpack_from("<H", rom, ptr - 0x08000000 + local_idx * 2)[0]

    def _read_bag_slot_raw(self, sb1: bytearray, idx: int) -> int:
        bit_off = idx * 22
        byte_off = (bit_off >> 3) + 0x300
        bit_shift = bit_off & 7
        nbytes = (bit_shift + 29) >> 3
        val = 0
        for i in range(nbytes):
            val |= sb1[_bag_byte_addr(byte_off + i)] << (i * 8)
        return (val >> bit_shift) & 0x3FFFFF

    def _write_bag_slot_raw(self, sb1: bytearray, idx: int, raw_val: int) -> None:
        bit_off = idx * 22
        byte_off = (bit_off >> 3) + 0x300
        bit_shift = bit_off & 7
        nbytes = (bit_shift + 29) >> 3
        mask = 0x3FFFFF << bit_shift
        val = 0
        for i in range(nbytes):
            val |= sb1[_bag_byte_addr(byte_off + i)] << (i * 8)
        val = (val & ~mask) | ((raw_val & 0x3FFFFF) << bit_shift)
        for i in range(nbytes):
            sb1[_bag_byte_addr(byte_off + i)] = (val >> (i * 8)) & 0xFF

    def _get_pocket_ends(self, sb1: bytearray) -> List[int]:
        ends = []
        for k in range(30):
            addr = _bag_byte_addr(0x10 + k * 2)
            ends.append(sb1[addr] | (sb1[addr + 1] << 8))
        return ends

    def _set_pocket_ends(self, sb1: bytearray, ends: List[int]) -> None:
        for k, v in enumerate(ends):
            addr = _bag_byte_addr(0x10 + k * 2)
            sb1[addr] = v & 0xFF
            sb1[addr + 1] = (v >> 8) & 0xFF

    def list_bag_items(self) -> List[Dict[str, Any]]:
        """List all items currently in the active player's bag (bag_mode)."""
        sb1 = self._read_sb1()
        enc14 = self._get_enc_key() & 0x3FFF
        bag_mode = sb1[_bag_byte_addr(5)]
        ends = self._get_pocket_ends(sb1)

        conn = sqlite3.connect(self.db_path)
        item_names = dict(conn.execute("SELECT id, name FROM items").fetchall())
        conn.close()

        items: List[Dict[str, Any]] = []
        start_sub = bag_mode * 10
        prev = ends[start_sub - 1] if start_sub > 0 else 0
        for pocket_1based in range(1, 11):
            sub = start_sub + (pocket_1based - 1)
            end = ends[sub]
            for idx in range(prev, end):
                raw = self._read_bag_slot_raw(sb1, idx)
                local_idx = raw & 0xFF
                qty = (raw >> 8) ^ enc14
                item_id = self._pocket_local_to_item_id(pocket_1based, local_idx)
                items.append({
                    "slot_idx": idx,
                    "pocket": pocket_1based,
                    "pocket_name": POCKET_NAMES.get(pocket_1based, f"Pocket {pocket_1based}"),
                    "local_idx": local_idx,
                    "item_id": item_id,
                    "name": item_names.get(item_id, f"Item #{item_id}"),
                    "qty": qty,
                })
            prev = end
        return items

    def set_bag_item(self, item_id: int, qty: int) -> None:
        """Set exact quantity of item_id in player's bag (inserts or removes as needed)."""
        qty = max(0, min(MAX_BAG_QUANTITY, int(qty)))
        pocket_1based, local_idx = self.get_item_pocket_info(item_id)
        if pocket_1based < 1 or pocket_1based > 10:
            raise ValueError(f"Item #{item_id} has invalid pocket {pocket_1based}")

        sb1 = self._read_sb1()
        enc14 = self._get_enc_key() & 0x3FFF
        bag_mode = sb1[_bag_byte_addr(5)]
        ends = self._get_pocket_ends(sb1)
        sub = bag_mode * 10 + (pocket_1based - 1)
        start_idx = ends[sub - 1] if sub > 0 else 0
        end_idx = ends[sub]
        total_slots = ends[29]

        # Find existing slot
        found_idx = None
        for idx in range(start_idx, end_idx):
            raw = self._read_bag_slot_raw(sb1, idx)
            if (raw & 0xFF) == local_idx:
                found_idx = idx
                break

        if qty == 0:
            if found_idx is None:
                return
            for idx in range(found_idx, total_slots - 1):
                self._write_bag_slot_raw(sb1, idx, self._read_bag_slot_raw(sb1, idx + 1))
            self._write_bag_slot_raw(sb1, total_slots - 1, 0)
            for k in range(sub, 30):
                ends[k] = max(0, ends[k] - 1)
            self._set_pocket_ends(sb1, ends)
            self._write_sb1(sb1)
            return

        encoded_raw = (((qty ^ enc14) & 0x3FFF) << 8) | (local_idx & 0xFF)
        if found_idx is not None:
            self._write_bag_slot_raw(sb1, found_idx, encoded_raw)
        else:
            # Shift slots [end_idx .. total_slots-1] right by 1
            for idx in range(total_slots, end_idx, -1):
                self._write_bag_slot_raw(sb1, idx, self._read_bag_slot_raw(sb1, idx - 1))
            self._write_bag_slot_raw(sb1, end_idx, encoded_raw)
            for k in range(sub, 30):
                ends[k] += 1
            self._set_pocket_ends(sb1, ends)

        self._write_sb1(sb1)

    # ------------------------------------------------------------------
    # Party Pokémon (104-byte structs at sec1[0x6A8])
    # ------------------------------------------------------------------
    def get_party_detailed(self) -> List[Dict[str, Any]]:
        """Return full editable party records including PP and stats."""
        sec1 = self._get_sec(1)
        count = min(6, sec1[PARTY_COUNT_OFFSET])
        party = self.parser.get_party_pokemon()
        for slot in range(min(count, len(party))):
            off = PARTY_OFFSET + slot * PARTY_MON_SIZE
            pdata = sec1[off : off + PARTY_MON_SIZE]
            party[slot]["pp"] = [pdata[0x3C + j] for j in range(4)]
            party[slot]["moves_raw"] = [
                int.from_bytes(pdata[0x34 + 2 * j : 0x36 + 2 * j], "little") for j in range(4)
            ]
            party[slot]["stats"] = [
                int.from_bytes(pdata[0x5A + 2 * j : 0x5C + 2 * j], "little") for j in range(6)
            ]
            party[slot]["max_hp"] = party[slot]["stats"][0]
        return party

    def update_party_pokemon(
        self,
        slot: int,
        *,
        species_id: Optional[int] = None,
        nickname: Optional[str] = None,
        level: Optional[int] = None,
        exp: Optional[int] = None,
        current_hp: Optional[int] = None,
        stats: Optional[List[int]] = None,
        ivs: Optional[List[int]] = None,
        evs: Optional[List[int]] = None,
        moves: Optional[List[int]] = None,
        pp: Optional[List[int]] = None,
        item_id: Optional[int] = None,
        ability_num: Optional[int] = None,
        shiny: Optional[bool] = None,
    ) -> None:
        """Edit fields of party slot (1-based: 1..6)."""
        sec1 = bytearray(self._get_sec(1))
        count = sec1[PARTY_COUNT_OFFSET]
        if slot < 1 or slot > count:
            raise IndexError(f"Party slot {slot} out of range (party count={count})")

        off = PARTY_OFFSET + (slot - 1) * PARTY_MON_SIZE
        pdata = bytearray(sec1[off : off + PARTY_MON_SIZE])

        if species_id is not None:
            struct.pack_into("<H", pdata, 0x28, int(species_id))
        if nickname is not None:
            pdata[0x08:0x12] = encode_gen3_text(nickname, 10)
        if level is not None:
            pdata[0x58] = max(1, min(100, int(level)))
        if exp is not None:
            struct.pack_into("<I", pdata, 0x2C, max(0, int(exp)))
        if current_hp is not None:
            struct.pack_into("<H", pdata, 0x23, max(0, min(65535, int(current_hp))))
        if stats is not None and len(stats) == 6:
            for j, st in enumerate(stats):
                struct.pack_into("<H", pdata, 0x5A + 2 * j, max(1, min(65535, int(st))))
        if ivs is not None and len(ivs) == 6:
            iv_w = int.from_bytes(pdata[0x50:0x54], "little")
            iv_w &= ~0x3FFFFFFF
            for i, iv in enumerate(ivs):
                iv_w |= (max(0, min(31, int(iv))) & 31) << (5 * i)
            struct.pack_into("<I", pdata, 0x50, iv_w)
        if evs is not None and len(evs) == 6:
            for i, ev in enumerate(evs):
                pdata[0x40 + i] = max(0, min(252, int(ev)))
        if moves is not None and len(moves) == 4:
            for j, mv in enumerate(moves):
                struct.pack_into("<H", pdata, 0x34 + 2 * j, max(0, int(mv)))
        if pp is not None and len(pp) == 4:
            for j, pval in enumerate(pp):
                pdata[0x3C + j] = max(0, min(255, int(pval)))
        if item_id is not None:
            struct.pack_into("<H", pdata, 0x2A, max(0, int(item_id)))
        if ability_num is not None:
            ab = max(0, min(2, int(ability_num)))
            pdata[0x57] = (pdata[0x57] & ~0x30) | (ab << 4)
            iv_w = int.from_bytes(pdata[0x50:0x54], "little")
            iv_w = (iv_w & ~(1 << 31)) | ((ab & 1) << 31)
            struct.pack_into("<I", pdata, 0x50, iv_w)
        if shiny is not None:
            pid = int.from_bytes(pdata[0x00:0x04], "little")
            ot_id = int.from_bytes(pdata[0x04:0x08], "little")
            tid = ot_id & 0xFFFF
            sid = (ot_id >> 16) & 0xFFFF
            pid_lo = pid & 0xFFFF
            pid_hi = (pid >> 16) & 0xFFFF
            is_currently_shiny = ((tid ^ sid ^ pid_hi ^ pid_lo) < 8)
            if shiny and not is_currently_shiny:
                # Preserve nature (pid % 25) while forcing shiny xor < 8?
                # Adjust upper 16 bits or brute-force nearby pid_hi keeping pid % 25
                nature = pid % 25
                target_hi = pid_lo ^ tid ^ sid
                new_pid = (target_hi << 16) | pid_lo
                # Adjust by small delta so % 25 matches nature while xor < 8
                for delta in range(25):
                    cand = ((target_hi ^ (delta & 7)) << 16) | pid_lo
                    if cand % 25 == nature:
                        new_pid = cand
                        break
                struct.pack_into("<I", pdata, 0x00, new_pid)
            elif not shiny and is_currently_shiny:
                nature = pid % 25
                for delta in range(8, 256):
                    cand = (((pid_hi ^ delta) & 0xFFFF) << 16) | pid_lo
                    if cand % 25 == nature and ((tid ^ sid ^ (cand >> 16) ^ pid_lo) >= 8):
                        struct.pack_into("<I", pdata, 0x00, cand)
                        break

        sec1[off : off + PARTY_MON_SIZE] = pdata
        self._write_sec(1, sec1)

    def max_party_pp(self, pp_val: int = 255) -> int:
        """Set PP of all non-empty moves across the entire party to pp_val."""
        sec1 = bytearray(self._get_sec(1))
        count = min(6, sec1[PARTY_COUNT_OFFSET])
        updated = 0
        for s in range(count):
            off = PARTY_OFFSET + s * PARTY_MON_SIZE
            for j in range(4):
                mv = int.from_bytes(sec1[off + 0x34 + 2 * j : off + 0x36 + 2 * j], "little")
                if mv != 0:
                    sec1[off + 0x3C + j] = max(0, min(255, pp_val))
                    updated += 1
        self._write_sec(1, sec1)
        return updated

    def heal_party(self) -> int:
        """Restore Current HP = Max HP and clear status condition (0x20) for all party Pokémon."""
        sec1 = bytearray(self._get_sec(1))
        count = min(6, sec1[PARTY_COUNT_OFFSET])
        for s in range(count):
            off = PARTY_OFFSET + s * PARTY_MON_SIZE
            max_hp = int.from_bytes(sec1[off + 0x5A : off + 0x5C], "little")
            struct.pack_into("<H", sec1, off + 0x23, max_hp)
            struct.pack_into("<I", sec1, off + 0x20, 0)
        self._write_sec(1, sec1)
        return count

    # ------------------------------------------------------------------
    # PC Box Pokémon (31-byte packed structs across sectors 5..15)
    # ------------------------------------------------------------------
    def _read_pc_storage(self) -> bytearray:
        storage = bytearray()
        for sid in range(5, 16):
            storage.extend(self._get_sec(sid)[:SECTOR_DATA_SIZE])
        return storage

    def _write_pc_storage(self, storage: bytearray) -> None:
        for idx, sid in enumerate(range(5, 16)):
            chunk = storage[idx * SECTOR_DATA_SIZE : (idx + 1) * SECTOR_DATA_SIZE]
            sec = bytearray(self._get_sec(sid))
            if sec[:SECTOR_DATA_SIZE] != chunk:
                sec[:SECTOR_DATA_SIZE] = chunk
                self._write_sec(sid, sec)

    def update_box_pokemon(
        self,
        box: int,
        slot: int,
        *,
        species_id: Optional[int] = None,
        nickname: Optional[str] = None,
        exp: Optional[int] = None,
        item_id: Optional[int] = None,
        shiny: Optional[bool] = None,
        nature_id: Optional[int] = None,
        ability_num: Optional[int] = None,
        ivs: Optional[List[int]] = None,
        evs: Optional[List[int]] = None,
        moves: Optional[List[int]] = None,
    ) -> None:
        """Update or create a Pokémon in 31-byte packed PC box (box 1..45, slot 1..30)."""
        mon_start = 0x461
        size = 31
        db = 21
        flat_slot = (box - 1) * 30 + (slot - 1)
        off = mon_start + flat_slot * size

        storage = self._read_pc_storage()
        if off + size > len(storage):
            raise IndexError(f"Box {box} Slot {slot} out of storage bounds")

        rec = bytearray(storage[off : off + size])
        is_new = not any(rec)
        bits = read_bits(rec[:db], db)
        if is_new:
            bits = set_bitfield(bits, 45, 3, 1)  # default marker bits

        if species_id is not None:
            bits = set_bitfield(bits, 0, 11, int(species_id))
        if item_id is not None:
            bits = set_bitfield(bits, 11, 10, int(item_id))
        if exp is not None:
            bits = set_bitfield(bits, 21, 17, max(0, int(exp) // 10))
        if shiny is not None:
            bits = set_bitfield(bits, 44, 1, 1 if shiny else 0)
        if moves is not None and len(moves) == 4:
            for j, mv in enumerate(moves):
                bits = set_bitfield(bits, 48 + 10 * j, 10, max(0, int(mv)))
        if evs is not None and len(evs) == 6:
            for j, ev in enumerate(evs):
                bits = set_bitfield(bits, 88 + 6 * j, 6, max(0, min(252, int(ev))) // 4)
        if ivs is not None and len(ivs) == 6:
            for j, iv in enumerate(ivs):
                bits = set_bitfield(bits, 124 + 5 * j, 5, max(0, min(31, int(iv))))
        if nature_id is not None:
            bits = set_bitfield(bits, 161, 5, max(0, min(24, int(nature_id))))
        if ability_num is not None:
            bits = set_bitfield(bits, 166, 2, max(0, min(2, int(ability_num))))

        rec[:db] = write_bits(bits, db)
        if nickname is not None:
            rec[db : db + 10] = encode_gen3_text(nickname, 10)
        elif is_new and species_id is not None:
            conn = sqlite3.connect(self.db_path)
            row = conn.execute("SELECT name FROM pokemon WHERE id=?", (species_id,)).fetchone()
            conn.close()
            rec[db : db + 10] = encode_gen3_text((row[0] if row else "Pokemon")[:10], 10)

        storage[off : off + size] = rec
        self._write_pc_storage(storage)

    def delete_box_pokemon(self, box: int, slot: int) -> None:
        """Clear a PC box slot."""
        mon_start = 0x461
        size = 31
        off = mon_start + ((box - 1) * 30 + (slot - 1)) * size
        storage = self._read_pc_storage()
        storage[off : off + size] = b"\x00" * size
        self._write_pc_storage(storage)

    # ------------------------------------------------------------------
    # Trainer, Money, Flags, Permanent Megas, NatDex
    # ------------------------------------------------------------------
    def get_trainer_state(self) -> Dict[str, Any]:
        """Read editable trainer state (name, money, unlocked megas count, dex counts)."""
        info = self.parser.get_player_info()
        sec1 = self._get_sec(1)
        enc_key = self._get_enc_key()
        money = struct.unpack_from("<I", sec1, MONEY_OFFSET)[0] ^ enc_key
        flags = self.parser.get_set_flags()
        megas_unlocked = sum(1 for fid in range(0xCA7, 0xCA7 + 99) if fid in flags)
        owned = self.parser.get_pokedex_bitfield_natdex()
        seen = self.parser.get_pokedex_bitfield_seen_natdex()
        return {
            "name": info["name"],
            "tid": info["tid"],
            "sid": info["sid"],
            "money": money,
            "megas_unlocked": megas_unlocked,
            "dex_owned": len(owned),
            "dex_seen": len(seen),
        }

    def set_trainer_name(self, name: str) -> None:
        sec0 = bytearray(self._get_sec(0))
        sec0[0x00:0x08] = encode_gen3_text(name[:7], 8)
        self._write_sec(0, sec0)

    def set_money(self, amount: int) -> None:
        amount = max(0, min(MAX_MONEY, int(amount)))
        enc_key = self._get_enc_key()
        sec1 = bytearray(self._get_sec(1))
        struct.pack_into("<I", sec1, MONEY_OFFSET, (amount ^ enc_key) & 0xFFFFFFFF)
        self._write_sec(1, sec1)

    def set_flag(self, flag_id: int, value: bool = True) -> None:
        """Set or clear a SaveBlock1 event flag."""
        sb1 = self._read_sb1()
        if 0 <= flag_id < 0xE98:
            byte_off = flag_id // 8
        elif 0x1000 <= flag_id < 0x1E98:
            byte_off = 0x2F2C + (flag_id - 0x1000) // 8
        elif 0x2000 <= flag_id < 0x2E98:
            byte_off = 0x312C + (flag_id - 0x2000) // 8
        else:
            raise ValueError(f"Unsupported flag_id 0x{flag_id:X}")
        bit = flag_id & 7
        if value:
            sb1[byte_off] |= (1 << bit)
        else:
            sb1[byte_off] &= ~(1 << bit)
        self._write_sb1(sb1)

    def unlock_all_megas(self) -> int:
        """Unlock all 99 Permanent Mega Evolution flags (0xCA7..0xD09)."""
        sb1 = self._read_sb1()
        for fid in range(0xCA7, 0xCA7 + 99):
            sb1[fid // 8] |= (1 << (fid & 7))
        self._write_sb1(sb1)
        return 99

    def complete_natdex(self, max_dex_num: int = 1025) -> None:
        """Mark all NatDex species 1..max_dex_num as Seen & Owned in Sector 4."""
        sec4 = bytearray(self._get_sec(4))
        for dex in range(1, max_dex_num + 1):
            idx = dex - 1
            b_idx = idx // 8
            bit = 1 << (idx & 7)
            if b_idx < NATDEX_BYTES:
                sec4[NATDEX_OWNED_OFFSET + b_idx] |= bit
                sec4[NATDEX_SEEN_OFFSET + b_idx] |= bit
        self._write_sec(4, sec4)

    def get_db_catalogs(self) -> Dict[str, List[Tuple[int, str]]]:
        """Return sorted (id, name) catalogs for pokemon, moves, and items."""
        conn = sqlite3.connect(self.db_path)
        pokemon = conn.execute("SELECT id, name FROM pokemon ORDER BY id").fetchall()
        moves = conn.execute("SELECT id, name FROM moves ORDER BY id").fetchall()
        items = conn.execute("SELECT id, name FROM items ORDER BY id").fetchall()
        conn.close()
        return {"pokemon": pokemon, "moves": moves, "items": items}

    def get_respawnable_statics(self) -> List[Dict[str, Any]]:
        """Return static/legendary encounters with object_flag_id and whether flag is currently set (hidden)."""
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute(
            "SELECT DISTINCT species_id, species_name, level, kind, map_name, object_flag_id "
            "FROM boss_pokemon WHERE object_flag_id IS NOT NULL AND object_flag_id > 0 "
            "AND uncatchable = 0 ORDER BY species_name"
        ).fetchall()
        conn.close()
        flags = self.parser.get_set_flags()
        res = []
        for sp_id, sp_name, lvl, kind, mname, fid in rows:
            res.append({
                "species_id": sp_id,
                "species_name": sp_name,
                "level": lvl,
                "kind": kind,
                "map_name": mname,
                "flag_id": fid,
                "is_hidden": fid in flags,
            })
        return res

    def get_all_valid_bag_items(self) -> List[Tuple[int, str, int]]:
        """Return [(item_id, name, pocket_1based)] for all items valid in Quetzal pockets 1..10."""
        conn = sqlite3.connect(self.db_path)
        items = conn.execute("SELECT id, name FROM items ORDER BY id").fetchall()
        conn.close()
        rom = self._get_rom()
        valid = []
        for iid, name in items:
            if iid <= 0 or not name:
                continue
            off = ROM_ITEM_STRUCT_ADDR - 0x08000000 + iid * ROM_ITEM_STRUCT_SIZE + ROM_ITEM_POCKET_OFF
            if off < len(rom):
                pocket = rom[off]
                if 1 <= pocket <= 10:
                    valid.append((iid, name, pocket))
        return valid
