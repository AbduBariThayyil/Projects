"""DexNav Save Reader — Extended from Quetzal's reverse-engineered format."""

import os
import struct
import sqlite3
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

SECTOR_SIZE = 0x1000
SECTOR_DATA_SIZE = 0xF80  # 3968 bytes

# ─── Gen 3 Text Decoding ───────────────────────────────────────────────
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


def decode_gen3(data: bytes) -> str:
    out: List[str] = []
    for b in data:
        if b == 0xFF:
            break
        out.append(CHARMAP.get(b, ""))
    return "".join(out).strip()


def calc_sector_checksum(data: bytes) -> int:
    total = 0
    for i in range(0, len(data), 4):
        if i + 3 < len(data):
            total += struct.unpack_from("<I", data, i)[0]
    total = (total >> 16) + (total & 0xFFFF)
    return total & 0xFFFF


# ─── NATURES ───────────────────────────────────────────────────────────
NATURES = [
    "Hardy", "Lonely", "Brave", "Adamant", "Naughty",
    "Bold", "Docile", "Relaxed", "Impish", "Lax",
    "Timid", "Hasty", "Serious", "Jolly", "Naive",
    "Modest", "Mild", "Quiet", "Bashful", "Rash",
    "Calm", "Gentle", "Sassy", "Careful", "Quirky",
]


# ─── Main Parser ───────────────────────────────────────────────────────
class DexNavSaveParser:
    """Parses Moemon Quetzal save with full reverse-engineered knowledge."""

    def __init__(self, save_path: str = None, db_path: str = None):
        self.save_path = save_path or "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.sav"
        self.db_path = db_path or "/home/vibecoder/Projects/dexnav_app/dexnav_database.db"
        self.raw_data = b""
        self.sector_map: Dict[int, int] = {}  # logical_id -> physical_index
        self.active_slot = 0
        self.nat_to_species: Dict[int, List[int]] = {}
        self.species_to_nat: Dict[int, int] = {}

    def load(self) -> None:
        """Load save file and build sector map."""
        with open(self.save_path, "rb") as f:
            self.raw_data = f.read()

        slot_maps: Dict[int, Dict[int, int]] = {0: {}, 1: {}}
        slot_counters: Dict[int, int] = {0: -1, 1: -1}

        for slot_idx in (0, 1):
            base_sec = slot_idx * 16
            for i in range(16):
                phys = base_sec + i
                off = phys * SECTOR_SIZE
                if off + SECTOR_SIZE > len(self.raw_data):
                    continue
                sig = struct.unpack_from("<I", self.raw_data, off + 0xFF8)[0]
                if sig != 0x08012025:
                    continue
                sector_id = struct.unpack_from("<H", self.raw_data, off + 0xFF4)[0]
                counter = struct.unpack_from("<I", self.raw_data, off + 0xFFC)[0]
                if 0 <= sector_id < 16:
                    slot_maps[slot_idx][sector_id] = phys
                    if counter > slot_counters[slot_idx]:
                        slot_counters[slot_idx] = counter

        self.active_slot = 0 if slot_counters[0] >= slot_counters[1] else 1
        self.sector_map = slot_maps[self.active_slot]

        # Load species mappings from DB
        self._load_species_mappings()

    def _load_species_mappings(self) -> None:
        if not os.path.exists(self.db_path):
            return
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()
        for pid, nat in cur.execute("SELECT id, national_dex_num FROM pokemon WHERE national_dex_num > 0").fetchall():
            self.nat_to_species.setdefault(nat, []).append(pid)
            self.species_to_nat[pid] = nat
        conn.close()

    # ─── Sector Access ──────────────────────────────────────────────────
    def get_sector(self, logical_id: int) -> Optional[bytes]:
        phys = self.sector_map.get(logical_id)
        if phys is None:
            return None
        return self.raw_data[phys * SECTOR_SIZE : phys * SECTOR_SIZE + SECTOR_DATA_SIZE]

    def get_mutable_sector(self, logical_id: int) -> Optional[bytearray]:
        phys = self.sector_map.get(logical_id)
        if phys is None:
            return None
        start = phys * SECTOR_SIZE
        return bytearray(self.raw_data[start : start + SECTOR_DATA_SIZE])

    # ─── SaveBlock2 (Sector 0) ──────────────────────────────────────────
    def get_player_info(self) -> Dict[str, Any]:
        sec0 = self.get_sector(0)
        if sec0 is None:
            return {"name": "Unknown", "tid": 0, "sid": 0, "play_time_str": "0:00", "enc_key": 0}

        name = decode_gen3(sec0[0x00:0x08])
        tid = struct.unpack_from("<H", sec0, 0x0A)[0]
        sid = struct.unpack_from("<H", sec0, 0x0C)[0]
        hours = struct.unpack_from("<H", sec0, 0x0E)[0]
        minutes = sec0[0x10]
        enc_key = struct.unpack_from("<I", sec0, 0x2C)[0]

        return {
            "name": name,
            "tid": tid,
            "sid": sid,
            "play_time_str": f"{hours}:{minutes:02d}",
            "enc_key": enc_key,
        }

    # ─── SaveBlock1 (Sectors 1-4) ───────────────────────────────────────
    def get_save_block1(self) -> bytearray:
        """Concatenate sectors 1,2,3,4 into single SaveBlock1 bytearray."""
        sb1 = bytearray()
        for sid in (1, 2, 3, 4):
            phys = self.sector_map.get(sid)
            if phys is not None:
                sb1.extend(self.raw_data[phys * SECTOR_SIZE : phys * SECTOR_SIZE + SECTOR_DATA_SIZE])
            else:
                sb1.extend(b"\x00" * SECTOR_DATA_SIZE)
        return sb1

    def get_party_pokemon(self) -> List[Dict[str, Any]]:
        sb1 = self.get_save_block1()
        party_count = min(sb1[0x6A4], 6)
        party = []
        for slot in range(party_count):
            r = 0x6A8 + slot * 104
            pdata = sb1[r : r + 104]
            pid = int.from_bytes(pdata[0x00:0x04], "little")
            ot_id = int.from_bytes(pdata[0x04:0x08], "little")
            nick = decode_gen3(pdata[0x08:0x12])
            ot_name = decode_gen3(pdata[0x14:0x1B])
            species = int.from_bytes(pdata[0x28:0x2A], "little")
            item = int.from_bytes(pdata[0x2A:0x2C], "little")
            exp = int.from_bytes(pdata[0x2C:0x30], "little")
            level = pdata[0x58]
            current_hp = int.from_bytes(pdata[0x23:0x25], "little")
            max_hp = int.from_bytes(pdata[0x5A:0x5C], "little")
            moves = [int.from_bytes(pdata[0x34 + 2 * j : 0x36 + 2 * j], "little") for j in range(4)]
            moves = [m for m in moves if m != 0]

            # Quetzal Shiny/Radiant bits
            shiny = bool((pid & 0x100) or (pdata[0x13] & 0x08))
            radiant = bool((pid & 0x200) or (pdata[0x13] & 0x10))

            iv_w = int.from_bytes(pdata[0x50:0x54], "little")
            ivs = [(iv_w >> (5 * i)) & 31 for i in range(6)]
            evs = list(pdata[0x40:0x46])
            nature_id = pid % 25
            ability_num = (pdata[0x57] >> 4) & 3

            party.append({
                "slot": slot + 1,
                "species_id": species,
                "nickname": nick,
                "ot_name": ot_name,
                "level": level,
                "current_hp": current_hp,
                "max_hp": max_hp,
                "item_id": item,
                "exp": exp,
                "moves": moves,
                "ivs": ivs,
                "evs": evs,
                "nature_id": nature_id,
                "nature_name": NATURES[nature_id] if nature_id < len(NATURES) else "Unknown",
                "ability_num": ability_num,
                "shiny": shiny,
                "radiant": radiant,
                "pid": pid,
                "ot_id": ot_id,
            })
        return party

    def get_box_pokemon(self) -> List[Dict[str, Any]]:
        """Extract PC box Pokémon from sectors 5-15."""
        storage = bytearray()
        for sid in range(5, 16):
            phys = self.sector_map.get(sid)
            if phys is not None:
                storage.extend(self.raw_data[phys * SECTOR_SIZE : phys * SECTOR_SIZE + SECTOR_DATA_SIZE])

        # Detect format (31 bytes is standard for Quetzal)
        mon_start = 0x461
        boxed = []

        for slot in range(45 * 30):
            off = mon_start + slot * 31
            if off + 31 > len(storage):
                break
            rec = storage[off : off + 31]
            if not any(rec):
                continue

            # Unpack 31-byte bitfield (168 bits = 21 bytes) + 10 bytes nickname
            bits = int.from_bytes(rec[:21], "little")
            species = (bits >> 0) & 0x7FF
            if not species or species > 1528:
                continue

            item = (bits >> 11) & 0x3FF
            exp = ((bits >> 21) & 0x1FFFF) * 10
            shiny = bool((bits >> 44) & 1)
            radiant = bool((bits >> 45) & 1)
            moves = [(bits >> (48 + 10 * j)) & 0x3FF for j in range(4)]
            moves = [m for m in moves if m != 0]
            evs = [((bits >> (88 + 6 * i)) & 0x3F) * 4 for i in range(6)]
            ivs = [(bits >> (124 + 5 * i)) & 0x1F for i in range(6)]
            nature_id = (bits >> 161) & 0x1F
            ability_num = (bits >> 166) & 3

            nick = decode_gen3(rec[21:31])

            b_idx = slot // 30 + 1
            s_idx = slot % 30 + 1

            boxed.append({
                "box": b_idx,
                "slot": s_idx,
                "species_id": species,
                "nickname": nick,
                "item_id": item,
                "exp": exp,
                "shiny": shiny,
                "radiant": radiant,
                "moves": moves,
                "ivs": ivs,
                "evs": evs,
                "nature_id": nature_id,
                "nature_name": NATURES[nature_id] if nature_id < len(NATURES) else "Unknown",
                "ability_num": ability_num,
            })
        return boxed

    # ─── Pokédex Bitfields ─────────────────────────────────────────────
    def get_pokedex_bitfield_natdex(self) -> Set[int]:
        sec4 = self.get_sector(4)
        if sec4 is None:
            return set()
        caught = set()
        if len(sec4) >= 0x9D0 + 130:
            dex_slice = sec4[0x9D0 : 0x9D0 + 130]
            for n in range(1, 1041):
                byte_idx = (n - 1) >> 3
                bit_idx = (n - 1) & 7
                if (dex_slice[byte_idx] >> bit_idx) & 1:
                    caught.add(n)
        return caught

    def get_pokedex_bitfield_seen_natdex(self) -> Set[int]:
        sec4 = self.get_sector(4)
        if sec4 is None:
            return set()
        seen = set()
        if len(sec4) >= 0xAE0 + 130:
            dex_slice = sec4[0xAE0 : 0xAE0 + 130]
            for n in range(1, 1041):
                byte_idx = (n - 1) >> 3
                bit_idx = (n - 1) & 7
                if (dex_slice[byte_idx] >> bit_idx) & 1:
                    seen.add(n)
        return seen

    def get_all_caught_species(self) -> Set[int]:
        caught_nats = self.get_pokedex_bitfield_natdex()
        caught = set()
        for nat in caught_nats:
            caught.update(self.nat_to_species.get(nat, [nat]))
        return caught

    def get_all_seen_species(self) -> Set[int]:
        seen_nats = self.get_pokedex_bitfield_seen_natdex()
        seen = set()
        for nat in seen_nats:
            seen.update(self.nat_to_species.get(nat, [nat]))
        return seen

    # ─── Flags ──────────────────────────────────────────────────────────
    def get_set_flags(self) -> Set[int]:
        sb1 = self.get_save_block1()
        flags = set()
        # Flags 0x0000..0x0E97
        for b_idx in range(min(0x1D4, len(sb1))):
            val = sb1[b_idx]
            if val:
                base = b_idx * 8
                for bit in range(8):
                    if (val >> bit) & 1:
                        flags.add(base + bit)
        # Flags 0x1000..0x1E97
        if 0x2F2C + 0x200 <= len(sb1):
            for rel in range(0x200):
                val = sb1[0x2F2C + rel]
                if val:
                    base = 0x1000 + rel * 8
                    for bit in range(8):
                        if (val >> bit) & 1:
                            flags.add(base + bit)
        # Flags 0x2000..0x2E97
        if 0x312C + 0x200 <= len(sb1):
            for rel in range(0x200):
                val = sb1[0x312C + rel]
                if val:
                    base = 0x2000 + rel * 8
                    for bit in range(8):
                        if (val >> bit) & 1:
                            flags.add(base + bit)
        return flags

    def get_defeated_trainers(self) -> Set[int]:
        flags = self.get_set_flags()
        return {f - 0x500 for f in flags if 0x500 <= f < 0x500 + 1024}

    # ─── Player Location ───────────────────────────────────────────────
    def get_player_location(self) -> Tuple[int, int, int, int]:
        sb1 = self.get_save_block1()
        if len(sb1) >= 0x476:
            x, y = struct.unpack_from("<hh", sb1, 0x470)
            mg, mn = sb1[0x474], sb1[0x475]
            return (int(mg), int(mn), int(x), int(y))
        return (0, 9, 10, 10)

    # ─── Money ─────────────────────────────────────────────────────────
    def get_money(self) -> int:
        sec0 = self.get_sector(0)
        if sec0 is None:
            return 0
        enc_key = struct.unpack_from("<I", sec0, 0x2C)[0]
        sec1_phys = self.sector_map.get(1)
        if sec1_phys is None:
            return 0
        sec1 = self.raw_data[sec1_phys * SECTOR_SIZE : sec1_phys * SECTOR_SIZE + SECTOR_DATA_SIZE]
        money_enc = struct.unpack_from("<I", sec1, 0x918)[0]
        return money_enc ^ enc_key


# ─── Write Helpers ─────────────────────────────────────────────────────
def set_bitfield(bits: int, offset: int, width: int, value: int) -> int:
    mask = ((1 << width) - 1) << offset
    return (bits & ~mask) | ((value & ((1 << width) - 1)) << offset)


def write_party_pokemon(sb1: bytearray, slot: int, **kwargs) -> None:
    """Write modified party Pokémon data back to SaveBlock1."""
    r = 0x6A8 + slot * 104
    pdata = sb1[r : r + 104]

    if "shiny" in kwargs:
        pid = int.from_bytes(pdata[0x00:0x04], "little")
        if kwargs["shiny"]:
            pid |= 0x100
            pdata[0x13] |= 0x08
            struct.pack_into("<H", pdata, 0x20, 1)
        else:
            pid &= ~0x100
            pdata[0x13] &= ~0x08
        struct.pack_into("<I", pdata, 0x00, pid)

    if "radiant" in kwargs:
        pid = int.from_bytes(pdata[0x00:0x04], "little")
        if kwargs["radiant"]:
            pid |= 0x200
            pdata[0x13] |= 0x10
            struct.pack_into("<H", pdata, 0x26, 1)
        else:
            pid &= ~0x200
            pdata[0x13] &= ~0x10
        struct.pack_into("<I", pdata, 0x00, pid)

    if "level" in kwargs:
        pdata[0x58] = kwargs["level"]

    if "ivs" in kwargs:
        ivs = kwargs["ivs"]
        iv_w = 0
        for i, v in enumerate(ivs):
            iv_w |= (v & 31) << (5 * i)
        struct.pack_into("<I", pdata, 0x50, iv_w)

    if "evs" in kwargs:
        evs = kwargs["evs"]
        for i, v in enumerate(evs):
            pdata[0x40 + i] = v & 0xFF

    if "nature_id" in kwargs:
        # PID % 25 = nature_id — adjust PID to match
        pid = int.from_bytes(pdata[0x00:0x04], "little")
        pid_high = pid >> 16
        base_mod = (pid_high << 16) % 25
        pid_low = (kwargs["nature_id"] - base_mod) % 25
        new_pid = (pid_high << 16) | pid_low
        struct.pack_into("<I", pdata, 0x00, new_pid)

    if "ability_num" in kwargs:
        pdata[0x57] = (pdata[0x57] & 0x0F) | ((kwargs["ability_num"] & 3) << 4)

    if "nickname" in kwargs:
        nick_bytes = kwargs["nickname"].encode("ascii", errors="ignore")[:10]
        pdata[0x08:0x12] = b"\x00" * 10
        for i, b in enumerate(nick_bytes):
            pdata[0x08 + i] = b

    # Write back
    sb1[r : r + 104] = pdata


def write_box_pokemon(storage: bytearray, box: int, slot: int, **kwargs) -> bool:
    """Write modified box Pokémon data. Returns True if successful."""
    abs_slot = (box - 1) * 30 + (slot - 1)
    mon_start = 0x461
    off = mon_start + abs_slot * 31
    if off + 31 > len(storage):
        return False

    rec = bytearray(storage[off : off + 31])
    bits = int.from_bytes(rec[:21], "little")

    if "species_id" in kwargs:
        bits = set_bitfield(bits, 0, 11, kwargs["species_id"])

    if "item_id" in kwargs:
        bits = set_bitfield(bits, 11, 10, kwargs["item_id"])

    if "exp" in kwargs:
        bits = set_bitfield(bits, 21, 17, kwargs["exp"] // 10)

    if "shiny" in kwargs:
        bits = set_bitfield(bits, 44, 1, 1 if kwargs["shiny"] else 0)

    if "radiant" in kwargs:
        bits = set_bitfield(bits, 45, 1, 1 if kwargs["radiant"] else 0)

    if "moves" in kwargs:
        moves = kwargs["moves"]
        for j, m in enumerate(moves[:4]):
            bits = set_bitfield(bits, 48 + 10 * j, 10, m)

    if "evs" in kwargs:
        evs = kwargs["evs"]
        for i, v in enumerate(evs):
            bits = set_bitfield(bits, 88 + 6 * i, 6, v // 4)

    if "ivs" in kwargs:
        ivs = kwargs["ivs"]
        for i, v in enumerate(ivs):
            bits = set_bitfield(bits, 124 + 5 * i, 5, v)

    if "nature_id" in kwargs:
        bits = set_bitfield(bits, 161, 5, kwargs["nature_id"])

    if "ability_num" in kwargs:
        bits = set_bitfield(bits, 166, 2, kwargs["ability_num"])

    if "nickname" in kwargs:
        nick_bytes = kwargs["nickname"].encode("ascii", errors="ignore")[:10]
        for i, b in enumerate(nick_bytes):
            rec[21 + i] = b

    # Pack bits back
    rec[:21] = bits.to_bytes(21, "little")
    storage[off : off + 31] = rec
    return True


from dataclasses import dataclass, field


@dataclass
class SaveSnapshot:
    """In-memory snapshot of the parsed save file for all DexNav tabs."""

    player_name: str = "—"
    play_time: str = "00:00"
    money: int = 0
    nat_caught: Set[int] = field(default_factory=set)
    nat_seen: Set[int] = field(default_factory=set)
    caught_species: Set[int] = field(default_factory=set)
    seen_species: Set[int] = field(default_factory=set)
    shiny_species: Set[int] = field(default_factory=set)
    radiant_species: Set[int] = field(default_factory=set)
    held_locations: Dict[int, List[str]] = field(default_factory=dict)
    protected_species_locs: Dict[int, List[str]] = field(default_factory=dict)
    party_count: int = 0
    box_count: int = 0
    synced_at: str = ""
    player_pos: Tuple[int, int, int, int] = (0, 0, 0, 0)
    defeated_trainers: Set[int] = field(default_factory=set)
    set_flags: Set[int] = field(default_factory=set)
    held_instances: Dict[int, List[Dict[str, Any]]] = field(default_factory=dict)
