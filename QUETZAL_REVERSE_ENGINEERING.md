# Pokémon Quetzal (Moemon Quetzal) — Complete Reverse-Engineered Save & ROM Specification

> **Handoff Document for Claude Code**
> All offsets, bitfields, encryption keys, and ROM addresses below were directly reverse-engineered from `Moemon Quetzal.gba` and verified against `Moemon Quetzal.sav`.

---

## 1. Save File Container & Checksums

- **Total size**: `131072` bytes (128 KB) = 2 save slots (`slot 0`: sectors `0..15`, `slot 1`: sectors `16..31`).
- **Sector size**: `SECTOR_SIZE = 4096` bytes (`0x1000`).
- **Usable payload**: `SECTOR_DATA_SIZE = 3968` bytes (`0xF80`) per sector.
- **Sector footer** (at end of each 4096-byte sector):
  - `0xFF4..0xFF6` (`u16`): Logical Sector ID (`0..15`)
  - `0xFF6..0xFF8` (`u16`): Checksum (computed over `0x000..0xFF4`)
  - `0xFF8..0xFFC` (`u32`): Signature = `0x08012025`
  - `0xFFC..0x1000` (`u32`): Save Counter (higher counter = active slot)
- **Checksum formula** (`calc_sector_checksum`):
  ```python
  s = sum(int.from_bytes(sector_bytes[i:i+4], "little") for i in range(0, 0xFF4, 4)) & 0xFFFFFFFF
  checksum = ((s >> 16) + (s & 0xFFFF)) & 0xFFFF
  ```
- **Safe write protocol**:
  1. Always back up `<save>.sav` -> `<save>.sav.bak` before mutating.
  2. Recalculate `0xFF6` checksum for every modified sector in the active slot.
  3. Write atomically via `.tmp` + `os.replace()`.
  4. **Emulator note**: Users must **Reset ROM → Continue** from the title screen (never load a `.ss0` Save State, which overwrites `.sav` with old RAM).

---

## 2. Key ROM Symbols (`Moemon Quetzal.gba`)

| Symbol / Function | ROM / WRAM Address | Notes |
|---|---|---|
| `gSaveBlock1Ptr` | `0x0300559C` | Sectors `1..4` (`4 × 3968 = 15872` bytes) |
| `gSaveBlock2Ptr` | `0x030055A0` | Sector `0` |
| `gPokemonStoragePtr` | `0x030055A4` | Sectors `5..15` |
| `ItemStruct gItems[]` | `0x091E8B90` | `0x1C` bytes/item; `pocket_1based` at `+0x12` |
| `gItemToLocalIdx[]` | `0x09200966` | `u8` local index inside pocket (`item_id` indexed) |
| `gPocketItemTables[]` | `0x09200924` | `u16*` arrays per pocket (`pocket - 1`) |
| `gPocketSizes[]` | `0x09200950` | `u16` length per pocket (`pocket - 1`) |
| `GetBagBytePtr(u16 idx)` | `0x08142A74` | Maps virtual bag byte index into `SaveBlock1` |
| `ReadBagSlot(u16 idx)` | `0x08142CB0` | Reads 22-bit packed bag slot |
| `WriteBagSlot(u16 idx, u32 v)` | `0x08142D40` | Writes 22-bit packed bag slot |
| `DecryptBagQty(u32 raw, u32 key)` | `0x08142F08` | `(raw >> 8) ^ (key & 0x3FFF)` |
| `GetMoney` / `SetMoney` | `0x0815A4AC` / `0x0815A4BC` | `SaveBlock1 + 0x918` XOR `enc_key` |
| `GetBoxMonData` / `SetBoxMonData` | `0x0809EBD8` / `0x0809F340` | Jump tables `0x0809EC1C` and `0x0809F38C` (`0..0x62`) |
| `Unpack31ByteBoxMon` | `0x08132DE8` | Converts 31-byte PC save mon -> RAM `BoxPokemon` |
| `PackBoxMon` / `UnpackBoxMon` | `0x081384E8` / `0x08138840` | Packs/unpacks `CompressedBoxPokemon` |
| `ApplyShinyRadiantToMon` | `0x080A1820` | Sets `pid` bits `0x100` (Shiny) & `0x200` (Radiant) |
| `GetShinyOdds` / `GetRadiantOdds` | `0x08263FA4` / `0x08264070` | Difficulty/setting-based odds |

---

## 3. SaveBlock2 (Sector 0) & SaveBlock1 (Sectors 1..4)

### SaveBlock2 (`Sector 0`)
- `0x00..0x08`: Player Name (Gen 3 encoded, `0xFF`-terminated, max 7 chars + terminator)
- `0x0A..0x0C` (`u16`): Trainer ID (`TID`)
- `0x0C..0x0E` (`u16`): Secret ID (`SID`)
- `0x0E..0x13`: Play Time (`hours:u16`, `minutes:u8`, `seconds:u8`, `frames:u8`)
- `0x2C..0x30` (`u32`): **Quetzal Encryption Key (`enc_key`)**
  - *(Note: Vanilla Emerald uses `0xAF8`; Quetzal moved `enc_key` to `gSaveBlock2Ptr + 0x2C`!)*

### SaveBlock1 (`Sectors 1..4` contiguous, `3968` bytes/sector)
- `0x470..0x476` (Sector 1): Player location `(x:s16, y:s16, map_group:u8, map_num:u8)`
- `0x6A4` (Sector 1, `u8`): Party count (`0..6`)
- `0x6A8` (Sector 1): Party Pokémon array (`6 × 104` bytes)
- `0x918..0x91C` (Sector 1, `u32`): **Money** (`raw ^ enc_key`, `MAX_MONEY = 9,999,999`)
- **Event Flags** (`sb1` offsets):
  - Flags `0x0000..0x0E97`: `sb1[flag_id // 8]`, bit `flag_id & 7`
  - Flags `0x1000..0x1E97`: `sb1[0x2F2C + (flag_id - 0x1000) // 8]`
  - Flags `0x2000..0x2E97`: `sb1[0x312C + (flag_id - 0x2000) // 8]`
  - **99 Permanent Mega Unlocks**: Flags `0xCA7 .. 0xD09` (`0xCA7 + 98`)
- **National Pokédex Bitfields** (Sector 4):
  - `sec4[0x9D0 .. 0xA52]` (`130` bytes): NatDex Owned (`dex - 1` bit index)
  - `sec4[0xAE0 .. 0xB62]` (`130` bytes): NatDex Seen (`dex - 1` bit index)

---

## 4. 22-Bit Packed Bag / Inventory Format

Quetzal stores the bag across fragmented `SaveBlock1` regions addressed by a virtual `byte_idx`:
```python
def _bag_byte_addr(byte_idx: int) -> int:
    if byte_idx <= 0x0C07:
        return 0x0940 + byte_idx
    rel = (byte_idx - 0x0C08) & 0xFFFF
    if rel <= 0x04D7:
        return 0x29D8 + rel
    return 0x3535 + rel
```
- **Active bag mode**: `bag_mode = sb1[_bag_byte_addr(5)]` (`0` for main player).
- **Cumulative pocket end indices**: `ends[0..29]` (`u16` at `_bag_byte_addr(0x10 + k * 2)`).
  - For pocket `p` (`1..10`), `sub = bag_mode * 10 + (p - 1)`.
  - Slots belonging to `sub` are `[ends[sub - 1] .. ends[sub])` (or `[0 .. ends[0])` if `sub == 0`).
  - Total active slots across all subpockets = `ends[29]`.
- **22-bit slot layout** starting at virtual byte `0x300`:
  - `bit_off = slot_idx * 22`, `byte_off = (bit_off >> 3) + 0x300`, `bit_shift = bit_off & 7`
  - Bits `0..7`: `local_idx` (maps via ROM `0x09200924[p-1][local_idx]` <-> `item_id`)
  - Bits `8..21` (`14` bits): `(qty ^ (enc_key & 0x3FFF)) & 0x3FFF`, capped at `9999` (`0x270F`).
- **Inserting / Deleting**: Shift slots `[end_idx .. total_slots]` right/left by 1 and increment/decrement `ends[sub .. 29]` by 1.

---

## 5. 104-Byte Party `Pokemon` Struct (`sec1[0x6A8 + slot * 104]`)

| Offset | Size | Field |
|---|---|---|
| `0x00` | `u32` | `personality` (`pid`). **Quetzal bits**: `pid & 0x100` (**Shiny**), `pid & 0x200` (**Radiant**); `pid % 25` = Nature |
| `0x04` | `u32` | `otId` (`TID` low 16, `SID` high 16) |
| `0x08` | `10B` | `nickname` (Gen 3 encoded) |
| `0x12` | `u8` | `language` |
| `0x13` | `u8` | **Flags byte** (`BoxPokemon[0x13]`): |
|        |      | - `0x02` (`bit 1`): `hasSpecies` |
|        |      | - `0x08` (`bit 3`, `MON_DATA 0x59`): **Shiny flag** |
|        |      | - `0x10` (`bit 4`, `MON_DATA 0x5B`): **Radiant flag** |
|        |      | - `0x40` (`bit 6`, `MON_DATA 0x60`): `gigantamaxFactor` (G-Max) |
|        |      | - `0x80` (`bit 7`, `MON_DATA 0x5F`): custom flag |
| `0x14` | `7B` | `otName` (Gen 3 encoded) |
| `0x20` | `u16` | `MON_DATA 0x5A` (Shiny roll, must be `<= GetShinyOdds()`, e.g. `1`) |
| `0x23` | `u16` | `current_hp` |
| `0x26` | `u16` | `MON_DATA 0x5C` (Radiant roll, must be `<= GetRadiantOdds()`, e.g. `1`) |
| `0x28` | `u16` | `species` |
| `0x2A` | `u16` | `heldItem` |
| `0x2C` | `u32` | `experience` |
| `0x34` | `4×u16` | `moves[4]` |
| `0x3C` | `4×u8` | `pp[4]` (`0..255` supported!) |
| `0x40` | `6×u8` | `evs[6]` (`HP, Atk, Def, Spe, SpA, SpD`, `0..252`) |
| `0x50` | `u32` | `iv_w`: `ivs[6]` (`6 × 5b`), `bit 30` = `isEgg`, `bit 31` = `altAbility` |
| `0x57` | `u8` | `(byte >> 4) & 3` = `ability_num` (`0, 1, 2`) |
| `0x58` | `u8` | `level` (`1..100`) |
| `0x5A` | `6×u16` | `max_hp, atk, def, spe, spa, spd` |

> **Critical Quetzal Shiny/Radiant Note**:
> Unlike vanilla Emerald (`(tid ^ sid ^ pid_hi ^ pid_lo) < 8`), Quetzal determines Shiny and Radiant via **`pid` bits `0x100` / `0x200`** AND **`BoxPokemon[0x13]` bits `0x08` / `0x10`** (plus `0x20`/`0x26` `<= odds`)!

---

## 6. 31-Byte Packed PC Box Struct (`Sectors 5..15`, `mon_start = 0x461`, `45 × 30` slots)

Each slot is `31` bytes: `21` bytes (`168` bits) little-endian bitfield + `10` bytes Gen 3 nickname (`+21..+31`).

| Bit Offset | Width | Field |
|---|---|---|
| `0` | `11` | `species_id` |
| `11` | `10` | `item_id` |
| `21` | `17` | `exp // 10` |
| `38` | `6` | `pokeball` |
| **`44`** | **`1`** | **`is_shiny`** (`1` -> unpacks to `pid |= 0x100` & `0x13 |= 0x08`) |
| **`45`** | **`1`** | **`is_radiant`** (`1` -> unpacks to `pid |= 0x200` & `0x13 |= 0x10`) |
| `46..47` | `2` | extra flags |
| `48` | `4 × 10` | `moves[0..3]` (`10` bits each) |
| `88` | `6 × 6` | `evs[0..5] // 4` (`6` bits each) |
| `124` | `6 × 5` | `ivs[0..5]` (`5` bits each, `0..31`) |
| `154` | `7` | metadata / tera / markings |
| `161` | `5` | `nature_id` (`0..24`) |
| `166` | `2` | `ability_num` (`0..2`) |

---

## 7. Ready-to-Use Code for Claude Code: Shiny + Radiant Support

### A. Update `quetzal_save_reader.py` (Reading Shiny & Radiant Accurately)

1. In `get_party_pokemon()` (around line 242):
```python
# Replace vanilla Emerald XOR shiny check with Quetzal's native Shiny + Radiant bits:
shiny = bool((pid & 0x100) or (pdata[0x13] & 0x08))
radiant = bool((pid & 0x200) or (pdata[0x13] & 0x10))
# Include "radiant": radiant in the returned dict!
```

2. In `get_box_pokemon()` (around line 325):
```python
shiny = bool(get_bitfield(bits, 44, 1))
radiant = bool(get_bitfield(bits, 45, 1))
# Include "radiant": radiant in the returned dict!
```

### B. Update `quetzal_save_editor.py` (Writing Shiny + Radiant Safely)

1. In `update_party_pokemon(..., shiny: Optional[bool] = None, radiant: Optional[bool] = None)`:
```python
        if shiny is not None:
            pid = int.from_bytes(pdata[0x00:0x04], "little")
            if shiny:
                pid |= 0x100
                pdata[0x13] |= 0x08
                struct.pack_into("<H", pdata, 0x20, 1)  # guaranteed <= GetShinyOdds()
            else:
                pid &= ~0x100
                pdata[0x13] &= ~0x08
            struct.pack_into("<I", pdata, 0x00, pid)

        if radiant is not None:
            pid = int.from_bytes(pdata[0x00:0x04], "little")
            if radiant:
                pid |= 0x200
                pdata[0x13] |= 0x10
                struct.pack_into("<H", pdata, 0x26, 1)  # guaranteed <= GetRadiantOdds()
            else:
                pid &= ~0x200
                pdata[0x13] &= ~0x10
            struct.pack_into("<I", pdata, 0x00, pid)
```

2. In `update_box_pokemon(..., shiny: Optional[bool] = None, radiant: Optional[bool] = None)`:
```python
        if shiny is not None:
            bits = set_bitfield(bits, 44, 1, 1 if shiny else 0)
        if radiant is not None:
            bits = set_bitfield(bits, 45, 1, 1 if radiant else 0)
```
*(Note: remove the `if is_new: bits = set_bitfield(bits, 45, 3, 1)` default in `update_box_pokemon` so newly created PC Pokémon don't accidentally default to Radiant unless `radiant=True`!)*

### C. Update `quetzal_app/save_editor_view.py` (UI Checkboxes)

1. Add `self.p_radiant = QCheckBox("Radiant")` next to `self.p_shiny` in `_build_party_tab()`, populate it in `_on_party_slot_changed()`, and pass `radiant=self.p_radiant.isChecked()` in `_on_apply_party()`.
2. Add `self.b_radiant = QCheckBox("Radiant")` next to `self.b_shiny` in `_build_box_tab()`, populate it in `_on_box_coord_changed()`, and pass `radiant=self.b_radiant.isChecked()` in `_on_apply_box()`.
