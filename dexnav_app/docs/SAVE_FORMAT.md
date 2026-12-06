# Moemon Quetzal / Pokémon Quetzal `.sav` Binary Format Reference

> **Verified against:**
> - ROM: `/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba` (`33,554,432` bytes / 32 MiB)
> - Save: `/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.sav` (`131,088` bytes / `0x20010`: 128 KiB Flash + 16-byte mGBA RTC footer)
> - Codebase: `dexnav_save_reader.py`, `quetzal_save_editor.py`, `quetzal_save_reader.py`

---

## 1. Flash & Sector Structure

Unlike vanilla Pokémon Emerald (14 active sectors per slot + 2 special sectors 30–31), **Moemon Quetzal uses all 16 sectors per save slot** (`NUM_SECTORS_PER_SLOT = 16`).

- **Total Save Size:** `32` physical sectors × `0x1000` (4,096) bytes = `0x20000` (131,072 bytes), plus an optional 16-byte emulator RTC footer (`0x20010` bytes in mGBA).
- **Dual-Slot Rotation:**
  - **Slot 0:** physical sectors `0..15` (`0x00000..0x0FFFF`)
  - **Slot 1:** physical sectors `16..31` (`0x10000..0x1FFFF`)
  - On each save, the game writes to the inactive slot with an incremented save counter and rotates the starting physical sector index (e.g., in `Moemon Quetzal.sav`: Slot 0 has `counter = 82` starting at `id = 14`, Slot 1 is active with `counter = 97` starting at `id = 15`).
- **Sector Layout (`0x1000` bytes):**
  - `0x000..0xF7F` (`0xF80` = 3,968 bytes): Sector payload data.
  - `0xF80..0xFF3`: Unused padding (zeroed).
  - **Sector Footer (`0xFF4..0xFFF`):** Verified in ROM `save.c` (`0x081D9B60..0x081D9BD0`).

| Offset | Size | Type | Field | Notes |
|---|---|---|---|---|
| `0xFF4` | 2 | `u16` | `sector_id` | Logical sector ID (`0..15`) |
| `0xFF6` | 2 | `u16` | `checksum` | 16-bit folded sum of `u32` words (`0x000..0xF7F` / `0x000..0xFF3`) |
| `0xFF8` | 4 | `u32` | `signature` | Magic constant `0x08012025` |
| `0xFFC` | 4 | `u32` | `counter` | Monotonically increasing save counter |

### Checksum Algorithm (`CalculateChecksum @ 0x081DA4A8`)
Sum all `u32` little-endian words across the sector data (`0xF80` bytes; `0xF80..0xFF3` is zero so summing `0x000..0xFF3` gives the identical result), then fold 32→16 bits:
```python
total = sum(struct.unpack_from("<992I", sector, 0))
checksum = ((total >> 16) + (total & 0xFFFF)) & 0xFFFF
```

### Logical Sector Map (`UpdateSaveAddresses @ 0x081DA4D4`, Table @ `0x09264654`)
| Logical Sector(s) | Pointer in IWRAM | Struct | Chunk Offsets | Total Size |
|---|---|---|---|---|
| `0` | `0x030055A0` (`gSaveBlock2Ptr`) | `SaveBlock2` | `0x0000` (size `0x0618`) | `0x0618` (1,560 B) |
| `1..4` | `0x0300559C` (`gSaveBlock1Ptr`) | `SaveBlock1` | `0x0000`, `0x0F80`, `0x1F00`, `0x2E80` | `0x3E00` (15,872 B) |
| `5..15` | `0x030055B0` (`gPokemonStoragePtr`) | `PokemonStorage` | `0x0000..0x9B00` (`0x0F80` × 10 + `0x0E44`) | `0xA944` (43,332 B) |

> **Important ROM Pointer Note:** In `Moemon Quetzal.gba`, `gSaveBlock1Ptr` is **`0x0300559C`** and `gSaveBlock2Ptr` is **`0x030055A0`** (verified at `0x081DA4D8`–`0x081DA544`, `0x080E4548`, `0x080E470C`, `0x080C0A64`, and `0x0815A4B8`). Consequently, the 20-bit stat block (`0x3D4..0x421`) and National Pokédex bitfields (`0x3850`, `0x3960`) reside in **`SaveBlock1`**, not `SaveBlock2`.

---

## 2. `SaveBlock2` (`gSaveBlock2Ptr = 0x030055A0`, Sector 0, `0x0618` bytes)

| Offset | Size | Type | Field | Verification / Notes |
|---|---|---|---|---|
| `0x00` | 8 | `u8[8]` | `playerName` | Gen 3 charmap, `0xFF`-terminated |
| `0x08` | 1 | `u8` | `playerGender` / style | `0x21` in `Moemon Quetzal.sav` |
| `0x09` | 1 | `u8` | `specialSaveWarpFlags` | `0x80` in `Moemon Quetzal.sav` |
| `0x0A` | 2 | `u16` | `playerTrainerId` (TID) | Public Trainer ID |
| `0x0C` | 2 | `u16` | `playerSecretId` (SID) | Secret ID |
| `0x0E` | 2 | `u16` | `playTimeHours` | Hours played |
| `0x10` | 1 | `u8` | `playTimeMinutes` | Minutes (`0x7C` = 124 in `.sav`) |
| `0x11` | 1 | `u8` | `playTimeSeconds` | Seconds |
| `0x12` | 1 | `u8` | `playTimeVBlanks` | Frames |
| `0x13` | 3+ | `u8[]` | `options` | Text speed, battle scene, battle style, sound, button mode, frame |
| `0x2C` | 4 | `u32` | `encryptionKey` | XOR key for Money (`0x0815A4B2: ldr r1, [r1, #0x2c]`) |

---

## 3. `SaveBlock1` (`gSaveBlock1Ptr = 0x0300559C`, Sectors 1–4, `0x3E00` bytes)

### Core Fields
| SB1 Offset | Sector + Offset | Size | Field | Verification / Notes |
|---|---|---|---|---|
| `0x0000..0x01D3` | Sec 1 `+0x000` | `0x1D4` | Flags `0x0001..0x0E9F` | `GetFlagPointer @ 0x080E46BC` (flag `0` returns NULL) |
| `0x01D4..0x03D3` | Sec 1 `+0x1D4` | `0x200` | Vars `0x4000..0x40FF` | `256 × u16`, `GetVarPointer @ 0x080E451C` |
| `0x03D4..0x0421` | Sec 1 `+0x3D4` | `0x04E` | 20-bit Game Stats (`0x15..0x32`) | Read @ `0x080C09A0`, Inc @ `0x080C0540`, Name @ `0x080C0CB0` |
| `0x0470..0x0471` | Sec 1 `+0x470` | 2 | `pos.x` (`i16`) | Player X coordinate |
| `0x0472..0x0473` | Sec 1 `+0x472` | 2 | `pos.y` (`i16`) | Player Y coordinate |
| `0x0474` | Sec 1 `+0x474` | 1 | `location.mapGroup` (`u8`) | Current map group |
| `0x0475` | Sec 1 `+0x475` | 1 | `location.mapNum` (`u8`) | Current map number |
| `0x06A4` | Sec 1 `+0x6A4` | 4 | `playerPartyCount` | `0..6` |
| `0x06A8..0x0917` | Sec 1 `+0x6A8` | `6 × 104` | `playerParty[6]` | Unencrypted `0x68` (104)-byte Party Pokémon structs |
| `0x0918..0x091B` | Sec 1 `+0x918` | 4 | `money` (`u32`) | Stored XOR `SaveBlock2+0x2C` (`encryptionKey`), max `9,999,999` (`0x0098967F`) |
| `0x0940..` | Sec 1 `+0x940` | — | Bag data (chunk 1) | Virtual `byte_idx <= 0x0C07` → `SB1 + 0x0940 + byte_idx` |
| `0x29D8..` | Sec 3 `+0xAD8` | — | Bag data (chunk 2) | `0x0C08 <= byte_idx <= 0x10DF` → `SB1 + 0x29D8 + (byte_idx - 0x0C08)` |
| `0x2F2C..0x312B` | Sec 4 `+0x0AC` | `0x200` | Flags `0x1000..0x1FFF` | `GetFlagPointer @ 0x080E46DC` (`0x0FFF` max relative) |
| `0x312C..0x332B` | Sec 4 `+0x2AC` | `0x200` | Flags `0x2000..0x2FFF` | `GetFlagPointer @ 0x080E4718` (`0x0FFF` max relative) |
| `0x332C..0x352B` | Sec 4 `+0x4AC` | `0x200` | Vars `0x5000..0x50FF` | `GetVarPointer @ 0x080E4550` |
| `0x352C..0x3557` | Sec 4 `+0x6AC` | `0x02C` | Vars `0x5100..0x5115` | `GetVarPointer @ 0x080E457E` (`rel <= 0x15`) |
| `0x3535+` | Sec 4 `+0x6B5` | — | Bag data (chunk 3) | `byte_idx >= 0x10E0` → `SB1 + 0x3535 + (byte_idx - 0x0C08)` |
| `0x3850..0x38D1` | Sec 4 `+0x9D0` | 130 | `natDexOwned` | Bits `0..1039` → NatDex `#1..#1040` (`0x080E4142` clears `0x85` = 133 B) |
| `0x3960..0x39E1` | Sec 4 `+0xAE0` | 130 | `natDexSeen` | Bits `0..1039` → NatDex `#1..#1040` |

### 20-Bit Game Stat Table (`0x080C09A0` / `0x080C0540` / `0x080C0CB0`)
All 30 cases (`0x15..0x32`) operate on `gSaveBlock1Ptr` (`0x0300559C`) at `SaveBlock1 + 0x3D4..0x421` (`0x4E` = 78 bytes). Each active stat is a **20-bit unsigned bitfield** (capped at `999,999 = 0x000F423F` in `IncrementGameStat @ 0x080C0540`).

| Stat ID | Name (`0x080C0CB0`) | SB1 Byte Offset | Bit Offset | Width | ROM Notes |
|---|---|---|---|---|---|
| `0x15` | `HOF achieved` | `0x3D4` | `0` | 20 | Ends `+0x3D6` bit 3 |
| `0x16` | `HOF: VERY HARD perfects` | `0x41C` | `4` | 20 | Ends `+0x41E` bit 7 |
| `0x17` | `HOF: VERY HARD+ perfects` | `0x41F` | `0` | 20 | Ends `+0x421` bit 3 |
| `0x18` | `' '` (unused) | — | — | — | `GetGameStat` jumps to `0x080C0CA8` (`return 0`) |
| `0x19` | `Games saved` | `0x3D6` | `4` | 20 | Ends `+0x3D8` bit 7 |
| `0x1A` | `Trainers defeated` | `0x3D9` | `0` | 20 | Ends `+0x3DB` bit 3 |
| `0x1B` | `Rematch battles` | `0x3DB` | `4` | 20 | Ends `+0x3DD` bit 7 |
| `0x1C` | `Pokémon defeated` | `0x3DE` | `0` | 20 | Ends `+0x3E0` bit 3 |
| `0x1D` | `Wild pokémon battles` | `0x3E0` | `4` | 20 | Ends `+0x3E2` bit 7 |
| `0x1E` | `Pokémon caught` | `0x3E3` | `0` | 20 | Ends `+0x3E5` bit 3 |
| `0x1F` | `Shiny pokémon caught` | `0x3E5` | `4` | 20 | Ends `+0x3E7` bit 7 |
| `0x20` | `Radiant pokémon caught` | `0x41A` | `0` | 20 | Ends `+0x41C` bit 3 |
| `0x21` | `Caught using rod` | `0x3E8` | `0` | 20 | Ends `+0x3EA` bit 3 |
| `0x22` | `Eggs hatched` (`GAME_STAT_HATCHED_EGGS`) | `0x3EA` | `4` | 20 | Checked by Manaphy (`0x081BC42C` via `0x080C09A0`); incremented by `0x080C0540` → `0x080C0718` (`SaveBlock1+0x3EA` bit 4) |
| `0x23` | `Pokémon-eggs sold` | `0x3ED` | `0` | 20 | Ends `+0x3EF` bit 3 |
| `0x24` | `Items used` | `0x3EF` | `4` | 20 | Ends `+0x3F1` bit 7 |
| `0x25` | `Items collected` | `0x3F2` | `0` | 20 | Ends `+0x3F4` bit 3 |
| `0x26` | `Berries collected` | `0x3F4` | `4` | 20 | Ends `+0x3F6` bit 7 |
| `0x27` | `Pokedex times used` | `0x3F7` | `0` | 20 | Ends `+0x3F9` bit 3 |
| `0x28` | `Dexnav times used` | `0x3F9` | `4` | 20 | Ends `+0x3FB` bit 7 |
| `0x29` | `PC times used` | `0x3FC` | `0` | 20 | Ends `+0x3FE` bit 3 |
| `0x2A` | `Teleport times used` | `0x401` | `0` | 20 | Ends `+0x403` bit 3 |
| `0x2B` | `Healed in pokémon center` | `0x403` | `4` | 20 | Ends `+0x405` bit 7 |
| `0x2C` | `Purchased in mart` | `0x406` | `0` | 20 | Ends `+0x408` bit 3 |
| `0x2D` | `Pokémon contests won` | `0x40B` | `0` | 20 | Ends `+0x40D` bit 3 |
| `0x2E` | `Safari zone visited` | `0x40D` | `4` | 20 | Ends `+0x40F` bit 7 |
| `0x2F` | `Multiplayer sesions` | `0x410` | `0` | 20 | Ends `+0x412` bit 3 |
| `0x30` | `Multiplayer battles won` | `0x412` | `4` | 20 | Ends `+0x414` bit 7 |
| `0x31` | `Coop battles` | `0x415` | `0` | 20 | Ends `+0x417` bit 3 |
| `0x32` | `Pokémon trades` | `0x417` | `4` | 20 | Ends `+0x419` bit 7 |

### Bag Pockets (`0x08142A74`, `0x091E8B90`, `0x09200924`, `0x09200950`, `0x09200966`)
- Each bag slot is **22 bits** (`10`-bit local item index / `12`-bit quantity or packed slot; see `quetzal_save_editor.py`).
- ROM tables:
  - `gItems` struct array: `0x091E8B90` (stride `0x1C`, pocket byte at `+0x12`)
  - Item ID → local pocket index: `0x09200966` (`u8[]`)
  - Pocket pointer table: `0x09200924`
  - Pocket capacities (`0x09200950`): Pocket 1 Items (`128`), 2 Medicine (`44`), 3 Poké Balls (`27`), 4 TMs & HMs (`68`), 5 Berries (`61`), 6 Key Items (`101`), 7 Mega Stones (`116`), 8 Treasures (`94`), 9 Mint / Candy (`35`), 10 Extra (`20`), 11 (`87`).

---

## 4. Party (`0x68` = 104 bytes) & PC Box (`PokemonStorage`) Structs

### Party Pokémon (`SaveBlock1 + 0x6A8 + slot * 104`, unencrypted)
| Offset | Size | Type | Field | Notes |
|---|---|---|---|---|
| `0x00` | 4 | `u32` | `personality` (PID) | `nature_id = pid % 25`; bit 8 (`0x100`) = Shiny, bit 9 (`0x200`) = Radiant |
| `0x04` | 4 | `u32` | `otId` | Low 16 bits = TID, High 16 bits = SID |
| `0x08` | 10 | `u8[10]` | `nickname` | Gen 3 charmap |
| `0x12` | 1 | `u8` | `language` | `0x02` = English |
| `0x13` | 1 | `u8` | `flags` | Bit 3 (`0x08`) = **Shiny**, Bit 4 (`0x10`) = **Radiant** |
| `0x14` | 7 | `u8[7]` | `otName` | Gen 3 charmap |
| `0x1B` | 1 | `u8` | `markings` / ball | — |
| `0x20` | 2 | `u16` | `shinyFlagExt` | Set to `1` when Shiny (`quetzal_save_editor.py` / `dexnav_save_reader.py`) |
| `0x23` | 2 | `u16` | `currentHP` | Current HP |
| `0x26` | 2 | `u16` | `radiantFlagExt` | Set to `1` when Radiant |
| `0x28` | 2 | `u16` | `species` | Internal species ID |
| `0x2A` | 2 | `u16` | `heldItem` | Item ID |
| `0x2C` | 4 | `u32` | `experience` | Total EXP |
| `0x30` | 1 | `u8` | `ppBonuses` | 2 bits per move |
| `0x31` | 1 | `u8` | `friendship` | — |
| `0x34` | 8 | `u16[4]` | `moves` | Move IDs |
| `0x3C` | 4 | `u8[4]` | `pp` | Current PP |
| `0x40` | 6 | `u8[6]` | `evs` | HP, Atk, Def, Spe, SpA, SpD |
| `0x50` | 4 | `u32` | `ivWord` | 6 × 5-bit IVs (`bits 0..29`: HP, Atk, Def, Spe, SpA, SpD) |
| `0x57` | 1 | `u8` | `abilityByte` | `ability_num = (byte >> 4) & 3` |
| `0x58` | 1 | `u8` | `level` | Level (`1..100`) |
| `0x5A` | 2 | `u16` | `maxHP` | Max HP |
| `0x5C` | 10 | `u16[5]` | `stats` | Atk (`0x5C`), Def (`0x5E`), Spe (`0x60`), SpA (`0x62`), SpD (`0x64`) |

### PC Box (`PokemonStorage`, Sectors `5..15`, `0xA944` bytes)
- `0x000`: `currentBox` (`u8`, `0..44`)
- `0x001..`: `boxNames` (`9` bytes per box, Gen 3 charmap)
- `0x461..`: `boxes[45][30]` — **31 bytes per boxed Pokémon** (`45 × 30 × 31 = 41,850` bytes):
  - Bytes `0..20` (168-bit little-endian integer `bits`):
    - `bits[0..10]` (11 bits): `species`
    - `bits[11..20]` (10 bits): `heldItem`
    - `bits[21..37]` (17 bits): `exp // 10`
    - `bits[44]` (1 bit): **`shiny`**
    - `bits[45]` (1 bit): **`radiant`**
    - `bits[48..87]` (4 × 10 bits): `moves[0..3]`
    - `bits[88..123]` (6 × 6 bits): `evs[0..5] // 4`
    - `bits[124..153]` (6 × 5 bits): `ivs[0..5]`
    - `bits[161..165]` (5 bits): `nature_id`
    - `bits[166..167]` (2 bits): `ability_num`
  - Bytes `21..30` (10 bytes): `nickname` (Gen 3 charmap)
