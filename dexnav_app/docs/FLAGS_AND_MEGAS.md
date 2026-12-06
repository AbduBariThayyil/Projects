# Moemon Quetzal — Flags, Vars & Permanent Megas Reference

Complete reverse-engineered reference from `/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba` (`33,554,432` bytes) and `/home/vibecoder/Projects/dexnav_app/dexnav_database.db`.

---

## 1. SaveBlock Layout & Flag/Var Engine

### Core Engine Functions
- **`gSaveBlock1Ptr`**: `0x0300559C` | **`gSaveBlock2Ptr`**: `0x030055A0` | **`gPlayerParty`**: `0x020235CC`
- **`GetFlagPointer`**: `0x080E46BC` | **`FlagSet`**: `0x080E4788` | **`FlagClear`**: `0x080E47D8` | **`FlagGet`**: `0x080E4800`
- **`GetVarPointer`**: `0x080E451C` | **`VarGet`**: `0x080E45D4` / `0x080E4610`
- **`GetCurrentRegion`**: `0x082A0BB4` — reads `SaveBlock1 + 0x474` (`mapGroup`):
  - `0` = **Hoenn** (all other mapGroups)
  - `1` = **Johto** (`mapGroup` `0x22..0x23` / `34..35`)
  - `2` = **Kanto** (`mapGroup` `0x24..0x27` / `36..39`)
- **`IsSpecialModeActive(u8 region)`**: `0x082624FC` (dispatches to `0x082B49D4`; `0x08262534` calls it for `GetCurrentRegion()`)

### Flag Storage Ranges (`GetFlagPointer @ 0x080E46BC`)
| Flag ID Range | SaveBlock1 Offset | Byte Size | Purpose |
|---|---|---|---|
| `0x0001..0x0E97` | `0x0000..0x01D3` | `0x1D4` (468 B) | Standard Hoenn / System / Trainer / Hoenn Perm Mega flags |
| `0x1000..0x1FFF` | `0x2F2C..0x312B` | `0x200` (512 B) | Expanded Region 1 (Johto) flags, badges, Permanent Megas |
| `0x2000..0x2FFF` | `0x312C..0x332B` | `0x200` (512 B) | Expanded Region 2 (Kanto) flags, badges, Permanent Megas |

### Var Storage Ranges (`GetVarPointer @ 0x080E451C`)
| Var ID Range | SaveBlock1 Offset | Byte Size | Purpose |
|---|---|---|---|
| `0x4000..0x40FF` | `0x01D4..0x03D3` | `0x200` (256 u16s) | Standard Hoenn / System / Script Vars |
| `0x5000..0x50FF` | `0x332C..0x352B` | `0x200` (256 u16s) | Expanded Region 1 (Johto) Vars |
| `0x6000..0x60FF` | `0x352C..0x372B` | `0x200` (256 u16s) | Expanded Region 2 (Kanto) Vars |
| `0x8000..0x8015` | `gSpecialVars` ptr table | 22 ptrs | Temporary script special variables (`VAR_RESULT`, `VAR_0x8000..0x8015`) |

---

## 2. System, Badge, Mode, Cheat & Pokédex Flags

### Badges & Game Clear
- **Vanilla Emerald Badge Flags**: `0x0867..0x086E` (Stone, Knuckle, Dynamo, Heat, Balance, Feather, Mind, Rain Badges).
- **Quetzal Regional Badge Tables** (`GetRegionBadgeFlag @ 0x082A0D38/0x082A0D40`, `CountRegionBadges @ 0x082A0DEC`):
  - **Hoenn** (`0x095A4C24`): `0x0A7F`, `0x0A80`, `0x0A81`, `0x0A82`, `0x0A83`, `0x0A84`, `0x0A85`, `0x0A86` (when all 8 are set, `0x082A0E74` also sets flag `0x007B`).
  - **Johto** (`0x095A4C34`): `0x11B2`, `0x11B3`, `0x11B4`, `0x11B5`, `0x11B6`, `0x11B7`, `0x11B8`, `0x11B9`.
  - **Kanto** (`0x095A4C44`): `0x2100`, `0x2101`, `0x2102`, `0x2103`, `0x2104`, `0x2105`, `0x2106`, `0x2107`.
- **`SYS_GAME_CLEAR`**: `0x08C4` — Hoenn Hall of Fame / League cleared (referenced at `0x08243CE4` and 8 script/map locations; checked by `dexnav_app/requirements_eval.py`).
- **Regional Special / Post-League Mode (`IsSpecialModeActive @ 0x082624FC` -> `0x082B49D4`)**:
  - `0x082B4788` initializes `SaveBlock1 + 0x375C` (24-bit magic `0x4E4752` = `"RGN"`) and sets bits in `SaveBlock1 + 0x3762`:
    - Bit 0 (`region == 0`, Hoenn): set when `0x082624DC()` is non-zero (`*(u32*)(SB2 + 0x18) != 0 || *(u16*)(SB2 + 0x1C) != 0`, i.e., HoF / Dex / progress initialized).
    - Bit 1 (`region == 1`, Johto): set when `FlagGet(0x11B1)` or `FlagGet(0x11CA)` is true.
    - Bit 2 (`region == 2`, Kanto): set when `FlagGet(0x2108)` is true.
  - `SaveBlock1 + 0x3763` stores additional mode bits (bit 0 checked by `0x082B7BCC`, bit 1 by `0x082B7BEC`).
  - `0x082B4A04` gates special features against `FlagGet(0x1318)`, `0x082AF6DC()`, `FlagGet(0x14AA)`, `FlagGet(0x292B)`, `SaveBlock1 + 0x3763 & 1`, and `IsSpecialModeActive(1/2)`.

### Game Mode, Cheats, Randomizer & Difficulty (`SaveBlock2` Offsets)
Verified from the Game Stats screen (`0x0812194C..0x08121FB4`) and `0x082634AC..0x08263F00`:
| Feature | ROM Getter | SaveBlock2 / Flag Source | Values / Meaning |
|---|---|---|---|
| **Game Mode** | `0x082634AC` / `0x08263DFC` | `(*(u32*)(SB2 + 0x28)) ^ key` (`0x0826256C`) | `0` or `2` = `NORMAL`, `1` = `RANDOM` (overridden to `RANDOM` if Randomizer bit is set), else `???` |
| **Randomizer Active** | `0x082912EC` | `(*(u8*)(SB2 + 0x2D8)) >> 7` | `1` = Randomizer active; sub-options in `SB2 + 0x2D7`, `0x2D8`, `0x2E6` (`0x08291300`) |
| **Cheats Enabled** | `0x082634E4` / `0x08263E6C` | `(*(u8*)(SB2 + 0x2C7) & 0x20)` or `*(u32*)(SB2 + 0x2C8) != 0` or `((*(u32*)(SB2 + 0x28)) ^ key) == 2` | `1` = `YES`, `0` = `NO` |
| **Game Difficulty** | `0x08263514` / `0x08263D94` | `*(u8*)(SB2 + 0x2BF)` (or `0x08263D60()` if `0x08261208()` active) | `0`=Very Easy, `1`=Easy, `2`=Normal, `3`=Hard, `4`=Very Hard |
| **Shiny Odds** | `0x082635DC` / `0x08263FA4` | `0x08263FA4()` | Returns denominator/tier (`8`, `32`, `256`, `4096`, etc.) |

### Pokédex & Key Progression Flags
- **Caught / Seen Pokédex Bitfields** (in Save Sector 4 / `SaveBlock2` expanded dex): `nat_caught` at Sector 4 `+0x9D0` (130 bytes, NatDex `1..1040`), `nat_seen` at Sector 4 `+0xAE0` (130 bytes).
- **National Pokédex Count (`0x082A12C8`)**: `CountDex(kind, region, isNational)` — `isNational=1` counts up to `0x040A` (1034), `isNational=0` counts Hoenn dex (`0xD4` = 212).
- **Perm Mega Trial Temp Flag**: `0x002C` — set before a Permanent Mega trial battle (`0x0810E338`), checked & cleared after battle to unlock the Permanent Mega's flag.
- **Other Key / Progression Flags**:
  - `0x01AC`, `0x01AD`: Birth Island / Deoxys & Necrozma progression (`special 0x0272`)
  - `0x01BB..0x01BD`: Regi trio (`Regirock`, `Regice`, `Registeel`) caught/defeated (`special 0x027F/0x0280`)
  - `0x01C0`: Reshiram / Zekrom / Thundurus progression
  - `0x01C7`, `0x01CA`: Mewtwo / Suicune progression
  - `0x04E0`, `0x04E8`, `0x04ED`: Regional/Post-League & Legendary unlock gates checked across `gSpecials[0x021D..0x0295]`

---

## 3. Permanent Megas System & All 99 Flags (`0xCA7..0xD09`)

### How Permanent Mega Trials Work (ROM-Verified)
All Permanent Mega logic resides in `0x0810D5FC..0x0810E40E` and wild encounter generation `0x08110540..0x081105B2`:
1. **Regional Tables (`GetPermMegaTable @ 0x0810D5FC`)**: Each region has a 99-entry (`0x63`) table of 6-byte structs `(u16 species_id, u16 flag_id, u16 map_id)` where `map_id = (map_group << 8) | map_num`:
   - **Hoenn** (`0x0918DCC2`): Flags **`0x0CA7..0x0D09`** (decimal `3239..3337`)
   - **Johto** (`0x0918DF14`): Flags **`0x1428..0x148A`** (decimal `5160..5258`)
   - **Kanto** (`0x0918E166`): Flags **`0x2E40..0x2EA2`** (decimal `11840..11938`)
2. **5% Lv.100 Trial Encounter (`0x08110574..0x081105B2`, `0x0810DFC0`, `0x0810E140`)**:
   - **5% Roll**: `Random() % 20 == 0` (`0x080A6A74` + `0x084C6378` with `r1 = 20`).
   - **Special Mode Active**: `IsSpecialModeActive(GetCurrentRegion()) != 0` (`0x08262534`).
   - **Full Party of 6**: `CalculatePlayerPartyCount() == 6` (`0x0809FBCC`).
   - **Designated Map & Locked Flag**: Current `(map_group, map_num)` must match the Mega's entry in the table, and `FlagGet(flag_id) == 0`.
   - **Lead Pokémon**: Party slot 0 (`gPlayerParty[0]` @ `0x020235CC`) must be the Mega's base species (resolved via `0x0810D6BC` / `SpeciesToNatDex2`).
   - **Shared-Type Party**: `0x0810E060` builds a bitmask of types across all 6 party slots; `0x0810E104` verifies `(typeMasks[mega.type1] | typeMasks[mega.type2]) & partyMask == partyMask` — i.e., **all 6 party Pokémon must share at least one type with the Mega**.
   - **Spawn**: Spawns the Mega Pokémon at **Level 100** (`movs r1, #0x64`), setting temp flag `0x002C` before battle (`0x0810E338`). Upon victory/capture, `0x0810E3A8` clears `0x002C` and calls `FlagSet(entry.flag_id)`.
3. **Artisan Cave Lv.50 Unlocked Encounters (`0x08110540..0x08110572`, `0x0810DDCC`, `0x0810DE24`)**:
   - Requires `IsSpecialModeActive(GetCurrentRegion()) != 0` and at least one unlocked Permanent Mega (`0x0810DDCC`).
   - `0x0810DEE8` / `0x0810DE24` selects an unlocked Permanent Mega (`FlagGet(flag_id) != 0` and `CheckPermMegaEligible(species, region) != 0`) and spawns it in Artisan Cave at **Level 50** (`movs r1, #0x32`).

### All 99 Permanent Megas (`permanent_megas` DB + ROM Table)

| # | Species ID | Mega Name | Base Species | Types | Z-A | Hoenn Flag | Johto Flag | Kanto Flag | Trial Map (`mg,mn`) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | `899` | Mega Venusaur | #3 Venusaur | Grass/Poison | No | `0x0CA7` (3239) | `0x1428` | `0x2E40` | ROUTE 123 (`0,38`) |
| 1 | `900` | Mega Charizard X | #6 Charizard | Fire/Dragon | No | `0x0CA8` (3240) | `0x1429` | `0x2E41` | JAGGED PASS (`24,13`) |
| 2 | `901` | Mega Charizard Y | #6 Charizard | Fire/Flying | No | `0x0CA9` (3241) | `0x142A` | `0x2E42` | JAGGED PASS (`24,13`) |
| 3 | `902` | Mega Blastoise | #9 Blastoise | Water | No | `0x0CAA` (3242) | `0x142B` | `0x2E43` | ROUTE 103 (`0,18`) |
| 4 | `903` | Mega Beedrill | #15 Beedrill | Bug/Poison | No | `0x0CAB` (3243) | `0x142C` | `0x2E44` | ROUTE 101 (`0,16`) |
| 5 | `904` | Mega Pidgeot | #18 Pidgeot | Normal/Flying | No | `0x0CAC` (3244) | `0x142D` | `0x2E45` | ROUTE 101 (`0,16`) |
| 6 | `905` | Mega Alakazam | #65 Alakazam | Psychic | No | `0x0CAD` (3245) | `0x142E` | `0x2E46` | VICTORY ROAD (`24,43`) |
| 7 | `906` | Mega Slowbro | #80 Slowbro | Water/Psychic | No | `0x0CAE` (3246) | `0x142F` | `0x2E47` | ROUTE 130 (`0,45`) |
| 8 | `907` | Mega Gengar | #94 Gengar | Ghost/Poison | No | `0x0CAF` (3247) | `0x1430` | `0x2E48` | MT. PYRE (`24,15`) |
| 9 | `908` | Mega Kangaskhan | #115 Kangaskhan | Normal | No | `0x0CB0` (3248) | `0x1431` | `0x2E49` | SAFARI ZONE (`26,12`) |
| 10 | `909` | Mega Pinsir | #127 Pinsir | Bug/Flying | No | `0x0CB1` (3249) | `0x1432` | `0x2E4A` | PETALBURG WOODS (`24,11`) |
| 11 | `910` | Mega Gyarados | #130 Gyarados | Water/Dark | No | `0x0CB2` (3250) | `0x1433` | `0x2E4B` | SEAFLOOR CAVERN (`24,32`) |
| 12 | `911` | Mega Aerodactyl | #142 Aerodactyl | Rock/Flying | No | `0x0CB3` (3251) | `0x1434` | `0x2E4C` | MIRAGE TOWER (`24,97`) |
| 13 | `912` | Mega Mewtwo X | #150 Mewtwo | Psychic/Fighting | No | `0x0CB4` (3252) | `0x1435` | `0x2E4D` | DESERT UNDERPASS (`24,98`) |
| 14 | `913` | Mega Mewtwo Y | #150 Mewtwo | Psychic | No | `0x0CB5` (3253) | `0x1436` | `0x2E4E` | DESERT UNDERPASS (`24,98`) |
| 15 | `914` | Mega Ampharos | #181 Ampharos | Electric/Dragon | No | `0x0CB6` (3254) | `0x1437` | `0x2E4F` | ROUTE 110 (`0,25`) |
| 16 | `915` | Mega Steelix | #208 Steelix | Steel/Ground | No | `0x0CB7` (3255) | `0x1438` | `0x2E50` | RUSTURF TUNNEL (`24,4`) |
| 17 | `916` | Mega Scizor | #212 Scizor | Bug/Steel | No | `0x0CB8` (3256) | `0x1439` | `0x2E51` | PETALBURG WOODS (`24,11`) |
| 18 | `917` | Mega Heracross | #214 Heracross | Bug/Fighting | No | `0x0CB9` (3257) | `0x143A` | `0x2E52` | PETALBURG WOODS (`24,11`) |
| 19 | `918` | Mega Houndoom | #229 Houndoom | Dark/Fire | No | `0x0CBA` (3258) | `0x143B` | `0x2E53` | ROUTE 112 (`0,27`) |
| 20 | `919` | Mega Tyranitar | #248 Tyranitar | Rock/Dark | No | `0x0CBB` (3259) | `0x143C` | `0x2E54` | ROUTE 111 (`0,26`) |
| 21 | `920` | Mega Sceptile | #254 Sceptile | Grass/Dragon | No | `0x0CBC` (3260) | `0x143D` | `0x2E55` | ROUTE 119 (`0,34`) |
| 22 | `921` | Mega Blaziken | #257 Blaziken | Fire/Fighting | No | `0x0CBD` (3261) | `0x143E` | `0x2E56` | FIERY PATH (`24,14`) |
| 23 | `922` | Mega Swampert | #260 Swampert | Water/Ground | No | `0x0CBE` (3262) | `0x143F` | `0x2E57` | ROUTE 118 (`0,33`) |
| 24 | `923` | Mega Gardevoir | #282 Gardevoir | Psychic/Fairy | No | `0x0CBF` (3263) | `0x1440` | `0x2E58` | ROUTE 102 (`0,17`) |
| 25 | `924` | Mega Sableye | #302 Sableye | Dark/Ghost | No | `0x0CC0` (3264) | `0x1441` | `0x2E59` | GRANITE CAVE (`24,9`) |
| 26 | `925` | Mega Mawile | #303 Mawile | Steel/Fairy | No | `0x0CC1` (3265) | `0x1442` | `0x2E5A` | GRANITE CAVE (`24,8`) |
| 27 | `926` | Mega Aggron | #306 Aggron | Steel | No | `0x0CC2` (3266) | `0x1443` | `0x2E5B` | GRANITE CAVE (`24,7`) |
| 28 | `927` | Mega Medicham | #308 Medicham | Fighting/Psychic | No | `0x0CC3` (3267) | `0x1444` | `0x2E5C` | VICTORY ROAD (`24,43`) |
| 29 | `928` | Mega Manectric | #310 Manectric | Electric | No | `0x0CC4` (3268) | `0x1445` | `0x2E5D` | ROUTE 110 (`0,25`) |
| 30 | `929` | Mega Sharpedo | #319 Sharpedo | Water/Dark | No | `0x0CC5` (3269) | `0x1446` | `0x2E5E` | SEAFLOOR CAVERN (`24,28`) |
| 31 | `930` | Mega Camerupt | #323 Camerupt | Fire/Ground | No | `0x0CC6` (3270) | `0x1447` | `0x2E5F` | MAGMA HIDEOUT (`24,86`) |
| 32 | `931` | Mega Altaria | #334 Altaria | Dragon/Fairy | No | `0x0CC7` (3271) | `0x1448` | `0x2E60` | ROUTE 123 (`0,38`) |
| 33 | `932` | Mega Banette | #354 Banette | Ghost | No | `0x0CC8` (3272) | `0x1449` | `0x2E61` | MT. PYRE (`24,18`) |
| 34 | `933` | Mega Absol | #359 Absol | Dark | No | `0x0CC9` (3273) | `0x144A` | `0x2E62` | ROUTE 120 (`0,35`) |
| 35 | `934` | Mega Glalie | #362 Glalie | Ice | No | `0x0CCA` (3274) | `0x144B` | `0x2E63` | SHOAL CAVE (`24,83`) |
| 36 | `935` | Mega Salamence | #373 Salamence | Dragon/Flying | No | `0x0CCB` (3275) | `0x144C` | `0x2E64` | METEOR FALLS (`24,2`) |
| 37 | `936` | Mega Metagross | #376 Metagross | Steel/Psychic | No | `0x0CCC` (3276) | `0x144D` | `0x2E65` | GRANITE CAVE (`24,10`) |
| 38 | `937` | Mega Latias | #380 Latias | Dragon/Psychic | No | `0x0CCD` (3277) | `0x144E` | `0x2E66` | ROUTE 104 (`0,19`) |
| 39 | `938` | Mega Latios | #381 Latios | Dragon/Psychic | No | `0x0CCE` (3278) | `0x144F` | `0x2E67` | ROUTE 104 (`0,19`) |
| 40 | `947` | Primal Kyogre | #382 Kyogre | Water | No | `0x0CCF` (3279) | `0x1450` | `0x2E68` | SEAFLOOR CAVERN (`24,34`) |
| 41 | `948` | Primal Groudon | #383 Groudon | Ground/Fire | No | `0x0CD0` (3280) | `0x1451` | `0x2E69` | MAGMA HIDEOUT (`24,91`) |
| 42 | `946` | Mega Rayquaza | #384 Rayquaza | Dragon/Flying | No | `0x0CD1` (3281) | `0x1452` | `0x2E6A` | SKY PILLAR (`24,84`) |
| 43 | `939` | Mega Lopunny | #428 Lopunny | Normal/Fighting | No | `0x0CD2` (3282) | `0x1453` | `0x2E6B` | ROUTE 116 (`0,31`) |
| 44 | `940` | Mega Garchomp | #445 Garchomp | Dragon/Ground | No | `0x0CD3` (3283) | `0x1454` | `0x2E6C` | ROUTE 111 (`0,26`) |
| 45 | `941` | Mega Lucario | #448 Lucario | Fighting/Steel | No | `0x0CD4` (3284) | `0x1455` | `0x2E6D` | ROUTE 114 (`0,29`) |
| 46 | `942` | Mega Abomasnow | #460 Abomasnow | Grass/Ice | No | `0x0CD5` (3285) | `0x1456` | `0x2E6E` | ROUTE 113 (`0,28`) |
| 47 | `943` | Mega Gallade | #475 Gallade | Psychic/Fighting | No | `0x0CD6` (3286) | `0x1457` | `0x2E6F` | ROUTE 102 (`0,17`) |
| 48 | `944` | Mega Audino | #531 Audino | Normal/Fairy | No | `0x0CD7` (3287) | `0x1458` | `0x2E70` | ROUTE 123 (`0,38`) |
| 49 | `945` | Mega Diancie | #719 Diancie | Rock/Fairy | No | `0x0CD8` (3288) | `0x1459` | `0x2E71` | GRANITE CAVE (`24,10`) |
| 50 | `1471` | Mega Clefable | #36 Clefable | Fairy/Flying | Yes | `0x0CD9` (3289) | `0x145A` | `0x2E72` | ROUTE 115 (`0,30`) |
| 51 | `1472` | Mega Victreebel | #71 Victreebel | Grass/Poison | Yes | `0x0CDA` (3290) | `0x145B` | `0x2E73` | ROUTE 121 (`0,36`) |
| 52 | `1473` | Mega Starmie | #121 Starmie | Water/Psychic | Yes | `0x0CDB` (3291) | `0x145C` | `0x2E74` | ROUTE 103 (`0,18`) |
| 53 | `1474` | Mega Dragonite | #149 Dragonite | Dragon/Flying | Yes | `0x0CDC` (3292) | `0x145D` | `0x2E75` | METEOR FALLS (`24,2`) |
| 54 | `1475` | Mega Meganium | #154 Meganium | Grass/Fairy | Yes | `0x0CDD` (3293) | `0x145E` | `0x2E76` | ROUTE 115 (`0,30`) |
| 55 | `1476` | Mega Feraligatr | #160 Feraligatr | Water/Dragon | Yes | `0x0CDE` (3294) | `0x145F` | `0x2E77` | METEOR FALLS (`24,1`) |
| 56 | `1477` | Mega Skarmory | #227 Skarmory | Steel/Flying | Yes | `0x0CDF` (3295) | `0x1460` | `0x2E78` | ROUTE 113 (`0,28`) |
| 57 | `1478` | Mega Froslass | #478 Froslass | Ice/Ghost | Yes | `0x0CE0` (3296) | `0x1461` | `0x2E79` | SHOAL CAVE (`24,83`) |
| 58 | `1479` | Mega Emboar | #500 Emboar | Fire/Fighting | Yes | `0x0CE1` (3297) | `0x1462` | `0x2E7A` | FIERY PATH (`24,14`) |
| 59 | `1480` | Mega Excadrill | #530 Excadrill | Ground/Steel | Yes | `0x0CE2` (3298) | `0x1463` | `0x2E7B` | RUSTURF TUNNEL (`24,4`) |
| 60 | `1481` | Mega Scolipede | #545 Scolipede | Bug/Poison | Yes | `0x0CE3` (3299) | `0x1464` | `0x2E7C` | ROUTE 121 (`0,36`) |
| 61 | `1482` | Mega Scrafty | #560 Scrafty | Dark/Fighting | Yes | `0x0CE4` (3300) | `0x1465` | `0x2E7D` | ROUTE 102 (`0,17`) |
| 62 | `1483` | Mega Eelektross | #604 Eelektross | Electric | Yes | `0x0CE5` (3301) | `0x1466` | `0x2E7E` | NEW MAUVILLE (`24,53`) |
| 63 | `1484` | Mega Chandelure | #609 Chandelure | Ghost/Fire | Yes | `0x0CE6` (3302) | `0x1467` | `0x2E7F` | MT. PYRE (`24,16`) |
| 64 | `1485` | Mega Chesnaught | #652 Chesnaught | Grass/Fighting | Yes | `0x0CE7` (3303) | `0x1468` | `0x2E80` | ROUTE 119 (`0,34`) |
| 65 | `1486` | Mega Delphox | #655 Delphox | Fire/Psychic | Yes | `0x0CE8` (3304) | `0x1469` | `0x2E81` | MT. PYRE (`24,21`) |
| 66 | `1487` | Mega Greninja | #658 Greninja | Water/Dark | Yes | `0x0CE9` (3305) | `0x146A` | `0x2E82` | ROUTE 117 (`0,32`) |
| 67 | `1488` | Mega Pyroar | #668 Pyroar | Fire/Normal | Yes | `0x0CEA` (3306) | `0x146B` | `0x2E83` | SAFARI ZONE (`26,3`) |
| 68 | `1489` | Mega Floette | #670 Floette | Fairy | Yes | `0x0CEB` (3307) | `0x146C` | `0x2E84` | ROUTE 115 (`0,30`) |
| 69 | `1490` | Mega Malamar | #687 Malamar | Dark/Psychic | Yes | `0x0CEC` (3308) | `0x146D` | `0x2E85` | ROUTE 121 (`0,36`) |
| 70 | `1491` | Mega Barbaracle | #689 Barbaracle | Rock/Fighting | Yes | `0x0CED` (3309) | `0x146E` | `0x2E86` | ROUTE 104 (`0,19`) |
| 71 | `1492` | Mega Dragalge | #691 Dragalge | Poison/Dragon | Yes | `0x0CEE` (3310) | `0x146F` | `0x2E87` | METEOR FALLS (`24,3`) |
| 72 | `1493` | Mega Hawlucha | #701 Hawlucha | Fighting/Flying | Yes | `0x0CEF` (3311) | `0x1470` | `0x2E88` | JAGGED PASS (`24,13`) |
| 73 | `1494` | Mega Zygarde | #718 Zygarde | Dragon/Ground | Yes | `0x0CF0` (3312) | `0x1471` | `0x2E89` | CAVE OF ORIGIN (`24,37`) |
| 74 | `1495` | Mega Drampa | #780 Drampa | Normal/Dragon | Yes | `0x0CF1` (3313) | `0x1472` | `0x2E8A` | METEOR FALLS (`24,0`) |
| 75 | `1496` | Mega Falinks | #870 Falinks | Fighting | Yes | `0x0CF2` (3314) | `0x1473` | `0x2E8B` | ROUTE 114 (`0,29`) |
| 76 | `1497` | Mega Raichu X | #26 Raichu | Electric | Yes | `0x0CF3` (3315) | `0x1474` | `0x2E8C` | NEW MAUVILLE (`24,53`) |
| 77 | `1498` | Mega Raichu Y | #26 Raichu | Electric | Yes | `0x0CF4` (3316) | `0x1475` | `0x2E8D` | NEW MAUVILLE (`24,53`) |
| 78 | `1499` | Mega Chimecho | #358 Chimecho | Psychic/Steel | Yes | `0x0CF5` (3317) | `0x1476` | `0x2E8E` | MT. PYRE (`24,21`) |
| 79 | `1500` | Mega Absol Z | #359 Absol | Dark/Ghost | Yes | `0x0CF6` (3318) | `0x1477` | `0x2E8F` | MT. PYRE (`24,22`) |
| 80 | `1501` | Mega Staraptor | #398 Staraptor | Fighting/Flying | Yes | `0x0CF7` (3319) | `0x1478` | `0x2E90` | ROUTE 103 (`0,18`) |
| 81 | `1502` | Mega Garchomp Z | #445 Garchomp | Dragon | Yes | `0x0CF8` (3320) | `0x1479` | `0x2E91` | ROUTE 118 (`0,33`) |
| 82 | `1503` | Mega Lucario Z | #448 Lucario | Fighting/Steel | Yes | `0x0CF9` (3321) | `0x147A` | `0x2E92` | ROUTE 114 (`0,29`) |
| 83 | `1504` | Mega Heatran | #485 Heatran | Fire/Steel | Yes | `0x0CFA` (3322) | `0x147B` | `0x2E93` | MAGMA HIDEOUT (`24,90`) |
| 84 | `1505` | Mega Darkrai | #491 Darkrai | Dark | Yes | `0x0CFB` (3323) | `0x147C` | `0x2E94` | MT. PYRE (`24,20`) |
| 85 | `1506` | Mega Golurk | #623 Golurk | Ground/Ghost | Yes | `0x0CFC` (3324) | `0x147D` | `0x2E95` | MT. PYRE (`24,17`) |
| 86 | `1507` | Mega Meowstic | #678 Meowstic | Psychic | Yes | `0x0CFD` (3325) | `0x147E` | `0x2E96` | ROUTE 116 (`0,31`) |
| 87 | `1508` | Mega Meowstic | #678 Meowstic | Psychic | Yes | `0x0CFE` (3326) | `0x147F` | `0x2E97` | ROUTE 116 (`0,31`) |
| 88 | `1509` | Mega Crabominable | #740 Crabominable | Fighting/Ice | Yes | `0x0CFF` (3327) | `0x1480` | `0x2E98` | SHOAL CAVE (`24,48`) |
| 89 | `1510` | Mega Golisopod | #768 Golisopod | Bug/Steel | Yes | `0x0D00` (3328) | `0x1481` | `0x2E99` | ROUTE 117 (`0,32`) |
| 90 | `1511` | Mega Magearna | #801 Magearna | Steel/Fairy | Yes | `0x0D01` (3329) | `0x1482` | `0x2E9A` | SKY PILLAR (`24,79`) |
| 91 | `1512` | Mega Magearna | #801 Magearna | Steel/Fairy | Yes | `0x0D02` (3330) | `0x1483` | `0x2E9B` | SKY PILLAR (`24,79`) |
| 92 | `1513` | Mega Zeraora | #807 Zeraora | Electric | Yes | `0x0D03` (3331) | `0x1484` | `0x2E9C` | ROUTE 110 (`0,25`) |
| 93 | `1514` | Mega Scovillain | #1281 Scovillain | Grass/Fire | Yes | `0x0D04` (3332) | `0x1485` | `0x2E9D` | ROUTE 112 (`0,27`) |
| 94 | `1515` | Mega Glimmora | #1299 Glimmora | Rock/Poison | Yes | `0x0D05` (3333) | `0x1486` | `0x2E9E` | VICTORY ROAD (`24,44`) |
| 95 | `1516` | Mega Tatsugiri | #1307 Tatsugiri | Dragon/Water | Yes | `0x0D06` (3334) | `0x1487` | `0x2E9F` | ROUTE 130 (`0,45`) |
| 96 | `1517` | Mega Tatsugiri | #1307 Tatsugiri | Dragon/Water | Yes | `0x0D07` (3335) | `0x1488` | `0x2EA0` | ROUTE 130 (`0,45`) |
| 97 | `1518` | Mega Tatsugiri | #1307 Tatsugiri | Dragon/Water | Yes | `0x0D08` (3336) | `0x1489` | `0x2EA1` | ROUTE 130 (`0,45`) |
| 98 | `1519` | Mega Baxcalibur | #1327 Baxcalibur | Dragon/Ice | Yes | `0x0D09` (3337) | `0x148A` | `0x2EA2` | SHOAL CAVE (`24,46`) |

---

## 4. Legendary & Static Spawn Flags

### Legendary / Mythical / Ultra Beast Specials (`gSpecials[0x021D..0x0296]`)
Summary from `REVERSE_ENGINEERING.md` (`gSpecials @ 0x082BEE04`):

| Special | Function | Target Boss | Hide Flag | Caught/Check Flags | Calls / Checks |
|---|---|---|---|---|---|
| `0x021D` | `0x081bb265` | #144 Articuno (SHOAL CAVE 24,83) | `0x264` | `0x266`, `0x265`, `0x269`, `0x268` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Ice, Normal, Ground, Electric) |
| `0x021E` | `0x081bb325` | #145 Zapdos (NEW MAUVILLE 24,53) | `0x267` | `0x269`, `0x268`, `0x26C`, `0x26B` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Electric, Normal, Ground, Fire) |
| `0x021F` | `0x081bb3e5` | #146 Moltres (MT. CHIMNEY 24,12) | `0x26A` | `0x26C`, `0x26B`, `0x275`, `0x274`, `0x269`, `0x268` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Fire, Normal, Ground, Electric) |
| `0x0220` | `0x081bb4a5` | #243 Raikou (ROUTE 119 0,34) | `0x273` | `0x275`, `0x274`, `0x269`, `0x268`, `0x272`, `0x271`, `0x26C`, `0x26B` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Electric, Normal, Ground) |
| `0x0221` | `0x081bb57d` | #244 Entei (JAGGED PASS 24,13) | `0x270` | `0x272`, `0x271`, `0x26C`, `0x26B`, `0x278`, `0x277`, `0x275`, `0x274`, `0x272`, `0x271` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Fire, Normal, Ground) |
| `0x0222` | `0x081bb659` | #245 Suicune (ROUTE 130 0,45) | `0x276` | `0x278`, `0x277`, `0x275`, `0x274`, `0x272`, `0x271`, `0x26F`, `0x26E`, `0x1C7`, `0x1CA` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Water, Normal, Ground) |
| `0x0225` | `0x081bb765` | #150 Mewtwo (VICTORY ROAD 24,44) | `0x26D` | `0x26F`, `0x26E`, `0x1C7`, `0x1CA`, `0x27B`, `0x27A`, `0x278`, `0x277` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, 0x8265648 (Types: Psychic, Normal, Ground, Flying, Poison) |
| `0x0226` | `0x081bbb39` | #480 Uxie (ROUTE 120 0,35) | `0x27C`, `0x283` | `0x27E`, `0x27D`, `0x285`, `0x284` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress, GetSpeciesType (Types: Psychic, Normal) |
| `0x0227` | `0x081ba4ed` | — | `0x1491` | `0x11CA`, `0x1318`, `0x14AA`, `0x1425`, `0x1318`, `0x11CA`, `0x1425` | GetSaveBlockFlag, 0x80e45d8, 0x80a6a74, 0x84c6378, VarGet |
| `0x023E` | `0x081bbbdd` | #480 Uxie (ROUTE 120 0,35) | `0x283` | `0x285`, `0x284`, `0x288`, `0x287` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Psychic, Normal, Ground) |
| `0x023F` | `0x081bbc9d` | #481 Mesprit (ROUTE 120 0,35) | `0x286` | `0x288`, `0x287`, `0x28B`, `0x28A` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Psychic, Normal, Ground) |
| `0x0240` | `0x081bbd5d` | #482 Azelf (ROUTE 120 0,35) | `0x289` | `0x28B`, `0x28A`, `0x28E`, `0x28D`, `0x285`, `0x284`, `0x288`, `0x287`, `0x28B`, `0x28A`, `0x4ED` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, SpeciesToNatDex (Types: Psychic, Normal) |
| `0x0241` | `0x081bbe1d` | #483 Dialga (MT. PYRE 24,22) | `0x28C` | `0x28E`, `0x28D`, `0x285`, `0x284`, `0x288`, `0x287`, `0x28B`, `0x28A`, `0x4ED`, `0x291`, `0x290`, `0x285`, `0x284`, `0x288` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81baa84, GetMonData [party_cmp(4)] |
| `0x0242` | `0x081bbf41` | #484 Palkia (MT. PYRE 24,22) | `0x28F` | `0x291`, `0x290`, `0x285`, `0x284`, `0x288`, `0x287`, `0x28B`, `0x28A`, `0x4ED`, `0x294`, `0x293` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81baa84, GetMonData [party_cmp(4)] |
| `0x0243` | `0x081bc065` | #485 Heatran (MAGMA HIDEOUT 24,90) | `0x292` | `0x294`, `0x293`, `0x297`, `0x296`, `0xC14`, `0xC13`, `0xC17`, `0xC16` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Fire, Steel, Normal, Rock) |
| `0x0244` | `0x081bc115` | #486 Regigigas (SEALED CHAMBER 24,72) | `0x295` | `0x297`, `0x296`, `0xC14`, `0xC13`, `0xC17`, `0xC16`, `0x29A`, `0x299`, `0x28E` | CalculatePlayerPartyCount, GetMonData |
| `0x0245` | `0x081bc251` | #487 Giratina (MT. PYRE 24,20) | `0x298` | `0x29A`, `0x299`, `0x28E`, `0x28D`, `0x291`, `0x290`, `0x29D`, `0x29C` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81baa84, GetMonData, HasBadgeOrProgress [party_cmp(4)] |
| `0x0246` | `0x081bc349` | #488 Cresselia (METEOR FALLS 24,0) | `0x29B`, `0x29E` | `0x29D`, `0x29C`, `0x2A0`, `0x29F` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress, 0x80c09a0, GetSpeciesType (Types: Water, Normal) |
| `0x0247` | `0x081bc3e9` | #490 Manaphy (UNDERWATER 0,51) | `0x29E` | `0x2A0`, `0x29F`, `0x2A3`, `0x2A2`, `0x29D`, `0x29C` | CalculatePlayerPartyCount, 0x80c09a0, GetMonData, GetSpeciesType, GetSaveBlockFlag (Types: Water, Normal, Ground) |
| `0x0248` | `0x081bc4a5` | #492 Shaymin (ROUTE 104 0,19) | `0x2A4` | `0x2A3`, `0x2A2`, `0x29D`, `0x29C`, `0x2A6`, `0x2A5` | GetSaveBlockFlag, CalculatePlayerPartyCount, GetMonData, 0x80de3c0, GetSpeciesType (Types: Grass, Normal) |
| `0x024C` | `0x081bc559` | #492 Shaymin (ROUTE 104 0,19) | `0x2A4` | `0x2A6`, `0x2A5`, `0x2A9`, `0x2A8`, `0x4E8`, `0x68` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, 0x810d1cc (Types: Grass, Normal, Fighting) |
| `0x024D` | `0x081bc609` | #494 Victini (SLATEPORT CITY 0,1) | `0x2A7` | `0x2A9`, `0x2A8`, `0x4E8`, `0x68`, `0xB7E`, `0xB7D` | 0x810d1cc, CalculatePlayerPartyCount, GetMonData, 0x815a4ac, GetSpeciesType (Types: Fire) |
| `0x024E` | `0x081bc6e9` | #494 Victini (SLATEPORT CITY 0,1) | `0xB7C` | `0xB7E`, `0xB7D`, `0xB81`, `0xB80` | CalculatePlayerPartyCount, 0x815a4ac, GetMonData, GetSpeciesType, SpeciesToNatDex (Types: Fire, Normal, Ground) |
| `0x024F` | `0x081bc7b9` | #638 Cobalion (ROUTE 115 0,30) | `0xB7F` | `0xB81`, `0xB80`, `0xB84`, `0xB83` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Steel, Normal, Ground) |
| `0x0250` | `0x081bc8b9` | #639 Terrakion (ROUTE 111 0,26) | `0xB82` | `0xB84`, `0xB83`, `0xB87`, `0xB86` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Rock, Normal, Ground) |
| `0x0251` | `0x081bc9b9` | #640 Virizion (ROUTE 123 0,38) | `0xB85` | `0xB87`, `0xB86`, `0xB8A`, `0xB89` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Grass, Normal, Ground) |
| `0x0252` | `0x081bcab9` | #641 Tornadus (ROUTE 119 0,34) | `0xB88` | `0xB8A`, `0xB89`, `0xB8D`, `0xB8C` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Flying, Normal, Ground) |
| `0x0253` | `0x081bcbb9` | #642 Thundurus (ROUTE 119 0,34) | `0xB8B` | `0xB8D`, `0xB8C`, `0xB90`, `0xB8F`, `0x1C0`, `0x4E8` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Electric, Normal) |
| `0x0254` | `0x081bccb9` | #643 Reshiram (SKY PILLAR 24,85) | `0xB8E` | `0xB90`, `0xB8F`, `0x1C0`, `0x4E8`, `0xB93`, `0xB92`, `0x1C0`, `0x4E8` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81baacc, GetMonData |
| `0x0255` | `0x081bcda1` | #644 Zekrom (SKY PILLAR 24,85) | `0xB91` | `0xB93`, `0xB92`, `0x1C0`, `0x4E8`, `0xB96`, `0xB95` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81baacc, GetMonData, 0x80c09a0 |
| `0x0256` | `0x081bce8d` | #645 Landorus (ROUTE 123 0,38) | `0xB94` | `0xB96`, `0xB95`, `0xB99`, `0xB98`, `0xB90`, `0xB8F`, `0xB93`, `0xB92` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x80c09a0, GetMonData, GetSpeciesType (Types: Ground, Normal) |
| `0x0257` | `0x081bcf99` | #646 Kyurem (SHOAL CAVE 24,47) | `0xB97` | `0xB99`, `0xB98`, `0xB90`, `0xB8F`, `0xB93`, `0xB92`, `0xB9C`, `0xB9B`, `0xB81`, `0xB80`, `0xB84`, `0xB83`, `0xB87` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData |
| `0x0258` | `0x081bd099` | #647 Keldeo (SAFARI ZONE 26,2) | `0xB9A` | `0xB9C`, `0xB9B`, `0xB81`, `0xB80`, `0xB84`, `0xB83`, `0xB87`, `0xB86` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Water) |
| `0x0259` | `0x081bd229` | #648 Meloetta (RUSTBORO CITY 0,3) | `0xB9D`, `0xBA0` | `0xB9F`, `0xB9E`, `0x4E8`, `0xBA2`, `0xBA1`, `0x2B5`, `0x2B4`, `0x266` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress, 0x81bab28 [party_cmp(4)] |
| `0x025A` | `0x081bd2c9` | #649 Genesect (RUSTBORO CITY 11,1) | `0xBA0`, `0x2B3` | `0xBA2`, `0xBA1`, `0x2B5`, `0x2B4`, `0x266`, `0x265` | CalculatePlayerPartyCount, GetMonData, 0x81bab28, GetSpeciesType (Types: Psychic) [party_cmp(4)] |
| `0x025B` | `0x081bd365` | #975 Articuno (ROUTE 113 0,28) | `0x2B3` | `0x2B5`, `0x2B4`, `0x266`, `0x265`, `0x2B8`, `0x2B7`, `0x269`, `0x268` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Psychic, Normal, Ground) |
| `0x025C` | `0x081bd441` | #976 Zapdos (ROUTE 110 0,25) | `0x2B6` | `0x2B8`, `0x2B7`, `0x269`, `0x268`, `0x2BB`, `0x2BA`, `0x26C`, `0x26B` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Fighting, Normal, Ground) |
| `0x025D` | `0x081bd519` | #977 Moltres (ROUTE 113 0,28) | `0x2B9`, `0xC21` | `0x2BB`, `0x2BA`, `0x26C`, `0x26B`, `0xC23`, `0xC22`, `0x4E8` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, HasBadgeOrProgress (Types: Dark, Normal, Ground) |
| `0x025E` | `0x081bd5f5` | #1213 Enamorus (EVER GRANDE CITY 16,10) | `0xC21`, `0xBA3` | `0xC23`, `0xC22`, `0x4E8`, `0xBA5`, `0xBA4`, `0x4E8` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress, SpeciesToNatDex, 0x81baae0 |
| `0x025F` | `0x081bd695` | #716 Xerneas (SAFARI ZONE 26,3) | `0xBA3` | `0xBA5`, `0xBA4`, `0x4E8`, `0xBA8`, `0xBA7`, `0x4E8` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81baae0, GetMonData |
| `0x0260` | `0x081bd775` | #717 Yveltal (MT. PYRE 24,22) | `0xBA6` | `0xBA8`, `0xBA7`, `0x4E8`, `0xBAB`, `0xBAA`, `0xBA5`, `0xBA4`, `0xBA8`, `0xBA7` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81baae0, GetMonData |
| `0x0261` | `0x081bd855` | #1139 Zygarde (ARTISAN CAVE 24,99) | `0xBA9` | `0xBAB`, `0xBAA`, `0xBA5`, `0xBA4`, `0xBA8`, `0xBA7`, `0xBAE`, `0xBAD` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData [party_cmp(4)] |
| `0x0262` | `0x081bd959` | #719 Diancie (GRANITE CAVE 24,10) | `0xBAC`, `0xBAF` | `0xBAE`, `0xBAD`, `0xBB1`, `0xBB0`, `0xBB4`, `0xBB3` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress [party_cmp(4)] |
| `0x0263` | `0x081bd9f1` | #720 Hoopa (ABANDONED SHIP 24,61) | `0xBAF`, `0xBB2` | `0xBB1`, `0xBB0`, `0xBB4`, `0xBB3`, `0x2AF`, `0x2AE` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress |
| `0x0264` | `0x081bda91` | #721 Volcanion (LAVARIDGE TOWN 0,12) | `0xBB2`, `0x2AD` | `0xBB4`, `0xBB3`, `0x2AF`, `0x2AE`, `0xBB7`, `0xBB6` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress, IsSpeciesLegendaryOrMythical [party_cmp(4)] |
| `0x0265` | `0x081bdb39` | #772 Type: Null (AQUA HIDEOUT 24,24) | `0x2AD`, `0xBB5` | `0x2AF`, `0x2AE`, `0xBB7`, `0xBB6`, `0x4E0`, `0xBBA`, `0xBB9`, `0x4E0` | CalculatePlayerPartyCount, GetMonData, IsSpeciesLegendaryOrMythical, HasBadgeOrProgress [party_cmp(4)] |
| `0x0266` | `0x081bdbd5` | #785 Tapu Koko (MAUVILLE CITY 0,2) | `0xBB5`, `0xBB8` | `0xBB7`, `0xBB6`, `0x4E0`, `0xBBA`, `0xBB9`, `0x4E0`, `0xBBD`, `0xBBC` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress |
| `0x0267` | `0x081bdc75` | #786 Tapu Lele (MOSSDEEP CITY 0,6) | `0xBB8`, `0xBBB` | `0xBBA`, `0xBB9`, `0x4E0`, `0xBBD`, `0xBBC`, `0x4E0`, `0xBC0`, `0xBBF` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress |
| `0x0268` | `0x081bdd19` | #787 Tapu Bulu (VERDANTURF TOWN 0,14) | `0xBBB`, `0xBBE` | `0xBBD`, `0xBBC`, `0x4E0`, `0xBC0`, `0xBBF`, `0x4E0`, `0xBC3`, `0xBC2` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress |
| `0x0269` | `0x081bddb9` | #788 Tapu Fini (SOOTOPOLIS CITY 0,7) | `0xBBE` | `0xBC0`, `0xBBF`, `0x4E0`, `0xBC3`, `0xBC2` | CalculatePlayerPartyCount, GetMonData, HasBadgeOrProgress, SpeciesToNatDex, 0x81baaf8 |
| `0x026A` | `0x081bde59` | #793 Nihilego (UNDERWATER 24,70) | `0xBC1` | `0xBC3`, `0xBC2`, `0xBCF`, `0xBCE`, `0xBC3`, `0xBC2` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81baaf8, GetMonData |
| `0x026B` | `0x081bdf7d` | #793 Nihilego (UNDERWATER 24,70) | `0xBCD` | `0xBCF`, `0xBCE`, `0xBC3`, `0xBC2`, `0xBD2` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Rock, Poison, Normal) |
| `0x026C` | `0x081be0c5` | #794 Buzzwole (ROUTE 120 0,35) | `0xBD0` | `0xBD2`, `0xBD1`, `0xBC3`, `0xBC2`, `0xBD5`, `0xBD4` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Bug, Fighting, Normal) |
| `0x026D` | `0x081be20d` | #795 Pheromosa (ROUTE 111 0,26) | `0xBD3` | `0xBD5`, `0xBD4`, `0xBC3`, `0xBC2`, `0xBD8`, `0xBD7` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Bug, Fighting, Normal) |
| `0x026E` | `0x081be355` | #797 Celesteela (MOSSDEEP CITY 0,6) | `0xBD6` | `0xBD8`, `0xBD7`, `0xBC3`, `0xBC2`, `0xBDB`, `0xBDA`, `0xBC3`, `0xBC2` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Electric, Normal) |
| `0x026F` | `0x081be47d` | #797 Celesteela (MOSSDEEP CITY 0,6) | `0xBD9` | `0xBDB`, `0xBDA`, `0xBC3`, `0xBC2`, `0xBDE`, `0xBDD` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Steel, Flying, Normal) |
| `0x0270` | `0x081be5c5` | #798 Kartana (ROUTE 102 0,17) | `0xBDC` | `0xBDE`, `0xBDD`, `0xBC3`, `0xBC2`, `0xBE1` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Grass, Steel, Normal) |
| `0x0271` | `0x081be70d` | #799 Guzzlord (ABANDONED SHIP 24,54) | `0xBDF` | `0xBE1`, `0xBE0`, `0xBC3`, `0xBC2`, `0xBE4`, `0xBE3` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Dark, Dragon, Normal) |
| `0x0272` | `0x081be851` | #800 Necrozma (BIRTH ISLAND 26,58) | `0xBE2`, `0xBE5` | `0xBE4`, `0xBE3`, `0x1AC`, `0x1AD`, `0xBE7`, `0xBE6`, `0x4E8`, `0xAC3` | 0x81baca4, CalculatePlayerPartyCount, GetMonData, 0x81badd4, 0x81bae18 [party_cmp(4), party_cmp(4)] |
| `0x0273` | `0x081be905` | #1183 Magearna (ROUTE 114 20,2) | `0xBE5`, `0xBE8` | `0xBE7`, `0xBE6`, `0x4E8`, `0xAC3`, `0xBEA`, `0xBE9` | CalculatePlayerPartyCount, GetMonData, 0x81bae18, GetSpeciesType (Types: Ghost, Normal) [party_cmp(4)] |
| `0x0274` | `0x081be9ad` | #803 Poipole (METEOR FALLS 24,0) | `0xBE8` | `0xBEA`, `0xBE9`, `0xBED`, `0xBEC` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, SpeciesToNatDex (Types: Ghost, Normal, Ground, Poison) |
| `0x0275` | `0x081bea6d` | #803 Poipole (METEOR FALLS 24,0) | `0xBEB` | `0xBED`, `0xBEC`, `0xBF3`, `0xBF2`, `0xBC3`, `0xBC2` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Poison, Normal) |
| `0x0276` | `0x081beb71` | #805 Stakataka (CAVE OF ORIGIN 24,37) | `0xBF1` | `0xBF3`, `0xBF2`, `0xBC3`, `0xBC2`, `0xBF6`, `0xBF5` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Rock, Steel, Normal) |
| `0x0277` | `0x081becb9` | #806 Blacephalon (FIERY PATH 24,14) | `0xBF4` | `0xBF6`, `0xBF5`, `0xBC3`, `0xBC2`, `0xBF9`, `0xBF8` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, IsUltraBeast_Range, GetSpeciesType (Types: Fire, Ghost, Normal) |
| `0x0278` | `0x081bee01` | #807 Zeraora (ROUTE 103 0,18) | `0xBF7` | `0xBF9`, `0xBF8`, `0x4E8`, `0xBFC`, `0xBFB` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Electric, Normal, Ground, Steel) |
| `0x0279` | `0x081beefd` | #808 Meltan (DESERT UNDERPASS 24,98) | `0xBFA` | `0xBFC`, `0xBFB`, `0xC02`, `0xC01` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, SpeciesToNatDex, 0x81bab10 (Types: Steel, Normal, Ground) |
| `0x027A` | `0x081befbd` | #888 Zacian (BATTLE FRONTIER 26,18) | `0xC00` | `0xC02`, `0xC01`, `0xC05`, `0xC04` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81bab10, GetMonData |
| `0x027B` | `0x081bf09d` | #889 Zamazenta (BATTLE FRONTIER 26,22) | `0xC03` | `0xC05`, `0xC04`, `0xC08`, `0xC07`, `0xC02`, `0xC01`, `0xC05`, `0xC04` | CalculatePlayerPartyCount, SpeciesToNatDex, 0x81bab10, GetMonData |
| `0x027C` | `0x081bf181` | #890 Eternatus (ARTISAN CAVE 24,99) | `0xC06` | `0xC08`, `0xC07`, `0xC02`, `0xC01`, `0xC05`, `0xC04`, `0xC0B`, `0xC0A` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType |
| `0x027D` | `0x081bf285` | #891 Kubfu (ROUTE 116 0,31) | `0xC09` | `0xC0B`, `0xC0A`, `0xC11`, `0xC10`, `0x27B`, `0x27A` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Fighting, Normal, Ground, Grass) |
| `0x027E` | `0x081bf345` | #1204 Zarude (PETALBURG WOODS 24,11) | `0xC0F` | `0xC11`, `0xC10`, `0x27B`, `0x27A`, `0xC14`, `0xC13`, `0x1BB`, `0x1BC`, `0x1BD` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Grass, Normal, Ground) |
| `0x027F` | `0x081bf421` | #894 Regieleki (ANCIENT TOMB 24,68) | `0xC12` | `0xC14`, `0xC13`, `0x1BB`, `0x1BC`, `0x1BD`, `0xC14`, `0xC13`, `0xC17`, `0xC16` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Electric, Normal) |
| `0x0280` | `0x081bf53d` | #895 Regidrago (ANCIENT TOMB 24,68) | `0xC15` | `0xC14`, `0xC13`, `0xC17`, `0xC16`, `0x1BB`, `0x1BC`, `0x1BD`, `0xC1A` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Dragon, Normal) |
| `0x0281` | `0x081bf68d` | #896 Glastrier (SHOAL CAVE 24,48) | `0xC18` | `0xC1A`, `0xC19`, `0xC1D`, `0xC1C` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Ice, Normal, Ground) |
| `0x0282` | `0x081bf791` | #897 Spectrier (MT. PYRE 24,19) | `0xC1B` | `0xC1D`, `0xC1C`, `0xC20`, `0xC1F`, `0xC1A`, `0xC19`, `0xC1D`, `0xC1C` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Ghost, Normal) |
| `0x0283` | `0x081bf895` | #898 Calyrex (ROUTE 116 0,31) | `0xC1E` | `0xC20`, `0xC1F`, `0xC1A`, `0xC19`, `0xC1D`, `0xC1C` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Psychic) |
| `0x0284` | `0x081bf9ed` | #1330 Wo-Chien (PETALBURG WOODS 24,11) | `0xC24` | `0xC26`, `0xC25`, `0x4E8`, `0xC29`, `0xC28`, `0x4E8` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Grass, Normal, Ground) |
| `0x0285` | `0x081bfae9` | #1331 Chien-Pao (SHOAL CAVE 24,47) | `0xC27` | `0xC29`, `0xC28`, `0x4E8`, `0xC2C`, `0xC2B`, `0x4E8` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Ice, Normal, Ground) |
| `0x0286` | `0x081bfbe5` | #1332 Ting-Lu (ROUTE 111 0,26) | `0xC2A` | `0xC2C`, `0xC2B`, `0x4E8`, `0xC2F`, `0xC2E`, `0x4E8` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Ground, Normal) |
| `0x0287` | `0x081bfce1` | #1333 Chi-Yu (MAGMA HIDEOUT 24,91) | `0xC2D` | `0xC2F`, `0xC2E`, `0x4E8`, `0xC32`, `0xC31`, `0x4E8` | CalculatePlayerPartyCount, SpeciesToNatDex, GetMonData, GetSpeciesType (Types: Fire, Normal) [party_cmp(4)] |
| `0x0288` | `0x081bfddd` | #1336 Koraidon (ROUTE 110 0,25) | `0xC30` | `0xC32`, `0xC31`, `0x4E8`, `0xC35`, `0xC34`, `0x4E8`, `0xC32`, `0xC31` | CalculatePlayerPartyCount, GetMonData, 0x81bae3c, 0x81baf64 [party_cmp(4), party_cmp(4)] |
| `0x0289` | `0x081bfe89` | #1337 Miraidon (ROUTE 110 0,25) | `0xC33`, `0xC36` | `0xC35`, `0xC34`, `0x4E8`, `0xC32`, `0xC31`, `0xC38`, `0xC37`, `0x278`, `0x277` | CalculatePlayerPartyCount, GetMonData, 0x81baf64, 0x81bae3c [party_cmp(4), party_cmp(4)] |
| `0x028A` | `0x081bff59` | #1338 Walking Wake (SAFARI ZONE 26,0) | `0xC36`, `0xC39` | `0xC38`, `0xC37`, `0x278`, `0x277`, `0xC3B`, `0xC3A`, `0xB87`, `0xB86` | CalculatePlayerPartyCount, GetMonData, 0x81bae3c, 0x81baf64 [party_cmp(4), party_cmp(4)] |
| `0x028B` | `0x081c0011` | #1339 Iron Leaves (SAFARI ZONE 26,13) | `0xC39`, `0xC3F` | `0xC3B`, `0xC3A`, `0xB87`, `0xB86`, `0xC41`, `0xC40`, `0x4E8` | CalculatePlayerPartyCount, GetMonData, 0x81baf64, GetSpeciesType, HasBadgeOrProgress (Types: Poison, Normal) [party_cmp(4)] |
| `0x028C` | `0x081c00cd` | #1357 Okidogi (ROUTE 121 0,36) | `0xC3F`, `0xC3C` | `0xC41`, `0xC40`, `0x4E8`, `0xC3E`, `0xC3D`, `0x4E8` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, HasBadgeOrProgress (Types: Poison, Normal, Ground) |
| `0x028D` | `0x081c018d` | #1358 Munkidori (ROUTE 104 0,19) | `0xC3C`, `0xC42` | `0xC3E`, `0xC3D`, `0x4E8`, `0xC44`, `0xC43`, `0x4E8` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, HasBadgeOrProgress (Types: Poison, Normal, Ground) |
| `0x028E` | `0x081c024d` | #1359 Fezandipiti (ROUTE 114 0,29) | `0xC42` | `0xC44`, `0xC43`, `0x4E8`, `0xC47`, `0xC46`, `0xC41`, `0xC40`, `0xC3E`, `0xC3D`, `0xC44`, `0xC43` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType, HasBadgeOrProgress (Types: Poison, Normal, Ground) |
| `0x028F` | `0x081c030d` | #1360 Ogerpon (ROUTE 103 0,18) | `0xC45` | `0xC47`, `0xC46`, `0xC41`, `0xC40`, `0xC3E`, `0xC3D`, `0xC44`, `0xC43`, `0xC73`, `0xC72`, `0x272` | CalculatePlayerPartyCount, GetMonData, GetSpeciesType (Types: Grass, Normal) |
| `0x0290` | `0x081c044d` | #1373 Gouging Fire (FIERY PATH 24,14) | `0xC71`, `0xC74` | `0xC73`, `0xC72`, `0x272`, `0x271`, `0xC76`, `0xC75`, `0x275`, `0x274` | CalculatePlayerPartyCount, GetMonData, 0x81bae3c [party_cmp(4), party_cmp(4)] |
| `0x0291` | `0x081c0505` | #1374 Raging Bolt (SAFARI ZONE 26,1) | `0xC74`, `0xC77` | `0xC76`, `0xC75`, `0x275`, `0x274`, `0xC79`, `0xC78`, `0xB84`, `0xB83` | CalculatePlayerPartyCount, GetMonData, 0x81bae3c, 0x81baf64 [party_cmp(4), party_cmp(4)] |
| `0x0292` | `0x081c05bd` | #1375 Iron Boulder (SAFARI ZONE 26,12) | `0xC77`, `0xC7A` | `0xC79`, `0xC78`, `0xB84`, `0xB83`, `0xC7C`, `0xC7B`, `0xB81`, `0xB80` | CalculatePlayerPartyCount, GetMonData, 0x81baf64 [party_cmp(4), party_cmp(4)] |
| `0x0293` | `0x081c067d` | #1376 Iron Crown (ROUTE 114 0,29) | `0xC7A`, `0xC48` | `0xC7C`, `0xC7B`, `0xB81`, `0xB80`, `0xC4A`, `0xC49`, `0x4E8`, `0xC7F` | CalculatePlayerPartyCount, GetMonData, 0x81baf64, HasBadgeOrProgress [party_cmp(4), party_cmp(4)] |
| `0x0294` | `0x081c0739` | #1377 Terapagos (CAVE OF ORIGIN 24,42) | `0xC48`, `0xC7D` | `0xC4A`, `0xC49`, `0x4E8`, `0xC7F`, `0xC7E`, `0xC41`, `0xC40`, `0xC3E`, `0xC3D`, `0xC44`, `0xC43` | CalculatePlayerPartyCount, HasBadgeOrProgress, 0x809ff98, GetMonData, 0x81bb10c [party_cmp(4)] |
| `0x0295` | `0x081c07cd` | #1378 Pecharunt (MT. PYRE 24,21) | `0xC7D` | `0xC7F`, `0xC7E`, `0xC41`, `0xC40`, `0xC3E`, `0xC3D`, `0xC44`, `0xC43` | CalculatePlayerPartyCount, 0x809ff98, GetMonData, 0x81bb10c, 0x80ff4d4 |
| `0x0296` | `0x081ba7fd` | — | `0x40DB0000` | `0xC68` | 0x80e45d8 |

### All Static & Legendary Map Objects (`boss_pokemon` DB — 128 Objects)

| Species | Lv | Kind | Map (`mg,mn`) | Coords | Hide Flag (`object_flag_id`) | Script |
|---|---|---|---|---|---|---|
| #100 Voltorb | 25 | `static_wild` | NEW MAUVILLE (`24,53`) | (25,18) | `0x03CE` | `0x31fec8` |
| #100 Voltorb | 25 | `static_wild` | NEW MAUVILLE (`24,53`) | (6,11) | `0x03CF` | `0x31ff1a` |
| #100 Voltorb | 25 | `static_wild` | NEW MAUVILLE (`24,53`) | (13,10) | `0x03D0` | `0x31ff6c` |
| #100 Voltorb | 25 | `static_wild` | NEW MAUVILLE (`24,53`) | (16,22) | `0x01E1` | `0x31ffbe` |
| #100 Voltorb | 25 | `static_wild` | NEW MAUVILLE (`24,53`) | (17,10) | `0x01E2` | `0x320010` |
| #100 Voltorb | 25 | `static_wild` | NEW MAUVILLE (`24,53`) | (2,11) | `0x01E3` | `0x320062` |
| #101 Electrode | 30 | `static_wild` | AQUA HIDEOUT (`24,24`) | (16,9) | `0x03D1` | `0x31b89b` |
| #101 Electrode | 30 | `static_wild` | AQUA HIDEOUT (`24,24`) | (16,10) | `0x03D2` | `0x31b8ed` |
| #101 Electrode | 30 | `static_wild` | ROCKET HIDEOUT (`35,22`) | (11,9) | `0x10C3` | `0x3ea111` |
| #101 Electrode | 30 | `static_wild` | ROCKET HIDEOUT (`35,22`) | (11,12) | `0x10C4` | `0x3ea111` |
| #101 Electrode | 30 | `static_wild` | ROCKET HIDEOUT (`35,22`) | (11,15) | `0x10C5` | `0x3ea111` |
| #144 Articuno | 30 | `special_01ee` | SHOAL CAVE (`24,83`) | (8,7) | `0x0264` | `0x32274c` |
| #145 Zapdos | 30 | `special_01ee` | NEW MAUVILLE (`24,53`) | (34,5) | `0x0267` | `0x3200e7` |
| #146 Moltres | 30 | `special_01ee` | MT. CHIMNEY (`24,12`) | (31,5) | `0x026A` | `0x31673a` |
| #150 Mewtwo | 70 | `special_01ee` | VICTORY ROAD (`24,44`) | (42,6) | `0x026D` | `0x31e7ae` |
| #243 Raikou | 30 | `special_01ee` | ROUTE 119 (`0,34`) | (7,4) | `0x0273` | `0x2d9b43` |
| #244 Entei | 30 | `special_01ee` | JAGGED PASS (`24,13`) | (18,21) | `0x0270` | `0x317e13` |
| #245 Suicune | 30 | `special_01ee` | ROUTE 130 (`0,45`) | (38,3) | `0x0276` | `0x2dcd58` |
| #249 Lugia | 70 | `special_01ee` | NAVEL ROCK (`26,87`) | (11,13) | `0x0320` | `0x356c5a` |
| #249 Lugia | 50 | `static_wild` | ROUTE 128 (`35,115`) | (29,7) | `0x105F` | `0x40118a` |
| #250 Ho-Oh | 70 | `special_01ee` | NAVEL ROCK (`26,75`) | (12,10) | `0x0000` | `0x356b27` |
| #250 Ho-Oh | 50 | `static_wild` | UNDERWATER (`35,91`) | (10,1) | `0x1060` | `0x3fb8be` |
| #250 Ho-Oh | 50 | `static_wild` | UNDERWATER (`35,92`) | (10,1) | `0x1060` | `0x3fb8be` |
| #251 Celebi | 30 | `special_01ee` | PETALBURG WOODS (`24,11`) | (16,26) | `0x0279` | `0x31558a` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 119 (`0,34`) | (31,6) | `0x03DD` | `0x360578` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 119 (`0,34`) | (25,15) | `0x03DE` | `0x360585` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 120 (`0,35`) | (14,92) | `0x0000` | `0x2da974` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 120 (`0,35`) | (13,15) | `0x03CC` | `0x2daa8e` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 120 (`0,35`) | (20,11) | `0x03D6` | `0x360537` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 120 (`0,35`) | (27,2) | `0x03D9` | `0x360544` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 120 (`0,35`) | (4,77) | `0x03DA` | `0x360551` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 120 (`0,35`) | (7,51) | `0x03DC` | `0x36056b` |
| #352 Kecleon | 30 | `static_wild` | ROUTE 120 (`0,35`) | (19,48) | `0x03DB` | `0x36055e` |
| #377 Regirock | 40 | `static_wild` | DESERT RUINS (`24,6`) | (8,7) | `0x03A7` | `0x314962` |
| #378 Regice | 40 | `static_wild` | ISLAND CAVE (`24,67`) | (8,7) | `0x03A8` | `0x321a1b` |
| #379 Registeel | 40 | `static_wild` | ANCIENT TOMB (`24,68`) | (8,7) | `0x03A9` | `0x321cfb` |
| #382 Kyogre | 70 | `static_wild` | MARINE CAVE (`24,103`) | (9,26) | `0x0000` | `0x3247dd` |
| #383 Groudon | 70 | `static_wild` | TERRA CAVE (`24,105`) | (17,26) | `0x0000` | `0x3248b3` |
| #384 Rayquaza | 50 | `static_wild` | SKY PILLAR (`24,85`) | (14,6) | `0x0050` | `0x322893` |
| #386 Deoxys | 50 | `special_01ee` | BIRTH ISLAND (`26,58`) | (15,12) | `0x02FC` | `0x35585a` |
| #473 Mamoswine | 45 | `static_wild` | ROUTE 132 (`34,92`) | (22,21) | `0x1493` | `0x3dbab8` |
| #480 Uxie | 30 | `special_01ee` | ROUTE 120 (`0,35`) | (15,20) | `0x0283` | `0x2dade8` |
| #481 Mesprit | 30 | `special_01ee` | ROUTE 120 (`0,35`) | (27,74) | `0x0286` | `0x2daed2` |
| #482 Azelf | 30 | `special_01ee` | ROUTE 120 (`0,35`) | (4,83) | `0x0289` | `0x2dafbc` |
| #483 Dialga | 70 | `special_01ee` | METEOR FALLS (`24,1`) | (21,20) | `0x028C` | `0x3133a6` |
| #483 Dialga | 70 | `special_01ee` | MT. PYRE (`24,22`) | (20,4) | `0x028C` | `0x31a082` |
| #484 Palkia | 70 | `special_01ee` | METEOR FALLS (`24,2`) | (13,22) | `0x028F` | `0x313cc5` |
| #484 Palkia | 70 | `special_01ee` | MT. PYRE (`24,22`) | (26,4) | `0x028F` | `0x31a167` |
| #485 Heatran | 30 | `special_01ee` | MAGMA HIDEOUT (`24,90`) | (13,3) | `0x0292` | `0x323769` |
| #486 Regigigas | 100 | `special_01ee` | SEALED CHAMBER (`24,72`) | (10,12) | `0x0295` | `0x322251` |
| #487 Giratina | 70 | `special_01ee` | MT. PYRE (`24,20`) | (11,10) | `0x0298` | `0x3196ec` |
| #488 Cresselia | 50 | `special_01ee` | METEOR FALLS (`24,0`) | (2,6) | `0x029B` | `0x312b4f` |
| #490 Manaphy | 30 | `special_01ee` | UNDERWATER (`0,51`) | (45,69) | `0x029E` | `0x2dd179` |
| #492 Shaymin | 15 | `special_01ee` | ROUTE 104 (`0,19`) | (9,21) | `0x02A4` | `0x2d19ee` |
| #494 Victini | 20 | `special_01ee` | SLATEPORT CITY (`0,1`) | (33,55) | `0x0B7C` | `0x2c1037` |
| #638 Cobalion | 30 | `special_01ee` | ROUTE 115 (`0,30`) | (28,22) | `0x0B7F` | `0x2d7b26` |
| #639 Terrakion | 30 | `special_01ee` | ROUTE 111 (`0,26`) | (25,30) | `0x0B82` | `0x2d5ebc` |
| #640 Virizion | 30 | `special_01ee` | ROUTE 123 (`0,38`) | (80,4) | `0x0B85` | `0x2dbc84` |
| #641 Tornadus | 30 | `special_01ee` | ROUTE 119 (`0,34`) | (11,101) | `0x0B88` | `0x2d9c28` |
| #642 Thundurus | 30 | `special_01ee` | ROUTE 119 (`0,34`) | (13,90) | `0x0B8B` | `0x2d9d08` |
| #643 Reshiram | 70 | `special_01ee` | SKY PILLAR (`24,85`) | (12,6) | `0x0B8E` | `0x3229e8` |
| #644 Zekrom | 70 | `special_01ee` | SKY PILLAR (`24,85`) | (16,6) | `0x0B91` | `0x322ac8` |
| #645 Landorus | 30 | `special_01ee` | ROUTE 123 (`0,38`) | (14,7) | `0x0B94` | `0x2dbd64` |
| #646 Kyurem | 70 | `special_01ee` | SHOAL CAVE (`24,47`) | (22,20) | `0x0B97` | `0x31f4ad` |
| #647 Keldeo | 30 | `special_01ee` | SAFARI ZONE (`26,2`) | (20,17) | `0x0B9A` | `0x3275a3` |
| #648 Meloetta | 30 | `special_01ee` | RUSTBORO CITY (`0,3`) | (26,50) | `0x0B9D` | `0x2c4f5c` |
| #649 Genesect | 15 | `special_01ee` | RUSTBORO CITY (`11,1`) | (10,2) | `0x0BA0` | `0x2f79a1` |
| #716 Xerneas | 70 | `special_01ee` | SAFARI ZONE (`26,3`) | (18,16) | `0x0BA3` | `0x327788` |
| #717 Yveltal | 70 | `special_01ee` | MT. PYRE (`24,22`) | (36,23) | `0x0BA6` | `0x31a247` |
| #719 Diancie | 20 | `special_01ee` | GRANITE CAVE (`24,10`) | (5,7) | `0x0BAC` | `0x314ec8` |
| #720 Hoopa | 30 | `special_01ee` | ABANDONED SHIP (`24,61`) | (5,4) | `0x0BAF` | `0x320ad6` |
| #721 Volcanion | 30 | `special_01ee` | LAVARIDGE TOWN (`0,12`) | (4,3) | `0x0BB2` | `0x2cea5c` |
| #772 Type: Null | 30 | `special_01ee` | AQUA HIDEOUT (`24,24`) | (27,10) | `0x02AD` | `0x31b9f0` |
| #785 Tapu Koko | 70 | `special_01ee` | MAUVILLE CITY (`0,2`) | (16,7) | `0x0BB5` | `0x2c3467` |
| #786 Tapu Lele | 70 | `special_01ee` | MOSSDEEP CITY (`0,6`) | (33,17) | `0x0BB8` | `0x2c8c31` |
| #787 Tapu Bulu | 70 | `special_01ee` | VERDANTURF TOWN (`0,14`) | (13,8) | `0x0BBB` | `0x2cf9af` |
| #788 Tapu Fini | 70 | `special_01ee` | SOOTOPOLIS CITY (`0,7`) | (28,44) | `0x0BBE` | `0x2ca683` |
| #789 Cosmog | 70 | `special_01ee` | FARAWAY ISLAND (`26,56`) | (2,37) | `0x0000` | `0x355502` |
| #793 Nihilego | 70 | `special_01ee` | UNDERWATER (`24,70`) | (12,45) | `0x0BCD` | `0x321fc5` |
| #794 Buzzwole | 70 | `special_01ee` | ROUTE 120 (`0,35`) | (34,27) | `0x0BD0` | `0x2db0a1` |
| #795 Pheromosa | 70 | `special_01ee` | ROUTE 111 (`0,26`) | (34,61) | `0x0BD3` | `0x2d5fa1` |
| #797 Celesteela | 70 | `special_01ee` | MOSSDEEP CITY (`0,6`) | (64,17) | `0x0BD9` | `0x2c8d11` |
| #798 Kartana | 70 | `special_01ee` | ROUTE 102 (`0,17`) | (27,4) | `0x0BDC` | `0x2d06ae` |
| #799 Guzzlord | 70 | `special_01ee` | ABANDONED SHIP (`24,54`) | (10,6) | `0x0BDF` | `0x3202f0` |
| #800 Necrozma | 70 | `special_01ee` | BIRTH ISLAND (`26,58`) | (15,12) | `0x0BE2` | `0x355966` |
| #803 Poipole | 25 | `special_01ee` | METEOR FALLS (`24,0`) | (27,8) | `0x0BEB` | `0x312c2f` |
| #805 Stakataka | 70 | `special_01ee` | CAVE OF ORIGIN (`24,37`) | (9,8) | `0x0BF1` | `0x31d768` |
| #806 Blacephalon | 70 | `special_01ee` | FIERY PATH (`24,14`) | (7,30) | `0x0BF4` | `0x3185ce` |
| #807 Zeraora | 70 | `special_01ee` | ROUTE 103 (`0,18`) | (59,7) | `0x0BF7` | `0x2d0d0d` |
| #808 Meltan | 25 | `special_01ee` | DESERT UNDERPASS (`24,98`) | (132,10) | `0x0BFA` | `0x3244a9` |
| #888 Zacian | 70 | `special_01ee` | BATTLE FRONTIER (`26,18`) | (11,12) | `0x0C00` | `0x335480` |
| #889 Zamazenta | 70 | `special_01ee` | BATTLE FRONTIER (`26,22`) | (14,8) | `0x0C03` | `0x339ba6` |
| #890 Eternatus | 70 | `special_01ee` | ARTISAN CAVE (`24,99`) | (16,46) | `0x0C06` | `0x3245ec` |
| #891 Kubfu | 20 | `special_01ee` | ROUTE 116 (`0,31`) | (72,6) | `0x0C09` | `0x2d8105` |
| #894 Regieleki | 40 | `special_01ee` | DESERT RUINS (`24,6`) | (8,7) | `0x0C12` | `0x3149fa` |
| #894 Regieleki | 40 | `special_01ee` | ISLAND CAVE (`24,67`) | (8,7) | `0x0C12` | `0x321ab3` |
| #894 Regieleki | 40 | `special_01ee` | ANCIENT TOMB (`24,68`) | (8,7) | `0x0C12` | `0x321d93` |
| #895 Regidrago | 40 | `special_01ee` | DESERT RUINS (`24,6`) | (8,7) | `0x0C15` | `0x314ada` |
| #895 Regidrago | 40 | `special_01ee` | ISLAND CAVE (`24,67`) | (8,7) | `0x0C15` | `0x321b93` |
| #895 Regidrago | 40 | `special_01ee` | ANCIENT TOMB (`24,68`) | (8,7) | `0x0C15` | `0x321e73` |
| #896 Glastrier | 30 | `special_01ee` | SHOAL CAVE (`24,48`) | (10,12) | `0x0C18` | `0x31f6e4` |
| #897 Spectrier | 30 | `special_01ee` | MT. PYRE (`24,19`) | (6,11) | `0x0C1B` | `0x3194d9` |
| #898 Calyrex | 30 | `special_01ee` | ROUTE 116 (`0,31`) | (19,4) | `0x0C1E` | `0x2d81e5` |
| #975 Articuno | 30 | `special_01ee` | ROUTE 113 (`0,28`) | (31,8) | `0x02B3` | `0x2d7009` |
| #976 Zapdos | 30 | `special_01ee` | ROUTE 110 (`0,25`) | (34,47) | `0x02B6` | `0x2d4394` |
| #977 Moltres | 30 | `special_01ee` | ROUTE 113 (`0,28`) | (76,5) | `0x02B9` | `0x2d70e9` |
| #1139 Zygarde | 70 | `special_01ee` | ARTISAN CAVE (`24,99`) | (36,8) | `0x0BA9` | `0x3246cc` |
| #1183 Magearna | 70 | `special_01ee` | ROUTE 114 (`20,2`) | (3,4) | `0x0BE5` | `0x311e69` |
| #1204 Zarude | 50 | `special_01ee` | PETALBURG WOODS (`24,11`) | (42,11) | `0x0C0F` | `0x315672` |
| #1213 Enamorus | 70 | `special_01ee` | EVER GRANDE CITY (`16,10`) | (15,6) | `0x0C21` | `0x31010b` |
| #1330 Wo-Chien | 70 | `special_01ee` | PETALBURG WOODS (`24,11`) | (13,18) | `0x0C24` | `0x315752` |
| #1331 Chien-Pao | 70 | `special_01ee` | SHOAL CAVE (`24,47`) | (3,5) | `0x0C27` | `0x31f58d` |
| #1332 Ting-Lu | 70 | `special_01ee` | ROUTE 111 (`0,26`) | (28,80) | `0x0C2A` | `0x2d6081` |
| #1333 Chi-Yu | 70 | `special_01ee` | MAGMA HIDEOUT (`24,91`) | (17,20) | `0x0C2D` | `0x323b75` |
| #1336 Koraidon | 70 | `special_01ee` | ROUTE 110 (`0,25`) | (14,53) | `0x0C30` | `0x2d4479` |
| #1337 Miraidon | 70 | `special_01ee` | ROUTE 110 (`0,25`) | (14,53) | `0x0C33` | `0x2d4559` |
| #1338 Walking Wake | 30 | `special_01ee` | SAFARI ZONE (`26,0`) | (28,10) | `0x0C36` | `0x32737b` |
| #1339 Iron Leaves | 30 | `special_01ee` | SAFARI ZONE (`26,13`) | (16,9) | `0x0C39` | `0x32d20d` |
| #1357 Okidogi | 70 | `special_01ee` | ROUTE 121 (`0,36`) | (29,5) | `0x0C3F` | `0x2db812` |
| #1358 Munkidori | 70 | `special_01ee` | ROUTE 104 (`0,19`) | (32,47) | `0x0C3C` | `0x2d1ace` |
| #1359 Fezandipiti | 70 | `special_01ee` | ROUTE 114 (`0,29`) | (6,47) | `0x0C42` | `0x2d765c` |
| #1360 Ogerpon | 70 | `special_01ee` | ROUTE 103 (`0,18`) | (5,3) | `0x0C45` | `0x2d0ded` |
| #1373 Gouging Fire | 30 | `special_01ee` | FIERY PATH (`24,14`) | (26,21) | `0x0C71` | `0x3186ae` |
| #1374 Raging Bolt | 30 | `special_01ee` | SAFARI ZONE (`26,1`) | (16,28) | `0x0C74` | `0x32748f` |
| #1375 Iron Boulder | 30 | `special_01ee` | SAFARI ZONE (`26,12`) | (10,9) | `0x0C77` | `0x32d10b` |
| #1376 Iron Crown | 30 | `special_01ee` | ROUTE 114 (`0,29`) | (7,7) | `0x0C7A` | `0x2d773c` |
| #1377 Terapagos | 70 | `special_01ee` | CAVE OF ORIGIN (`24,42`) | (4,5) | `0x0C48` | `0x31d97a` |
| #1378 Pecharunt | 70 | `special_01ee` | MT. PYRE (`24,21`) | (9,9) | `0x0C7D` | `0x319b0c` |

---

## 5. Trainer Defeat Flags (`0x500 + trainer_id`)

- **Formula**: `flag_id = 0x0500 + trainer_id` (checked in `dexnav_save_reader.py:get_defeated_trainers()` for `0x500 <= flag < 0x900`, supporting up to 1,024 trainer IDs).
- **Database Coverage (`trainers_full`)**: **1199** total trainer placements covering `trainer_id` **`1..973`** (`252` special trainer entries, `33` with Mega Evolution; plus `35` curated entries in `trainers` table).

### Notable Special Trainers (`is_special = 1`, Top 25 by Max Level)

| Trainer ID | Defeat Flag | Name | Class | Max Lv | Mega | Map |
|---|---|---|---|---|---|---|
| `521` | `0x0709` | BRENDAN | TRAINER | 100 | No | Special / Unplaced Event |
| `524` | `0x070C` | BRENDAN | TRAINER | 100 | No | Special / Unplaced Event |
| `527` | `0x070F` | BRENDAN | TRAINER | 100 | No | Special / Unplaced Event |
| `530` | `0x0712` | MAY | TRAINER | 100 | No | Special / Unplaced Event |
| `536` | `0x0718` | MAY | TRAINER | 100 | No | Special / Unplaced Event |
| `952` | `0x08B8` | SADA | TRAINER | 100 | Yes | DESERT UNDERPASS |
| `801` | `0x0821` | JUAN | LEADER | 98 | No | Special / Unplaced Event |
| `285` | `0x061D` | KAREN | SCHOOL KID | 94 | No | Special / Unplaced Event |
| `772` | `0x0804` | ROXANNE | LEADER | 90 | No | Special / Unplaced Event |
| `776` | `0x0808` | BRAWLY | LEADER | 90 | No | Special / Unplaced Event |
| `780` | `0x080C` | WATTSON | LEADER | 90 | No | Special / Unplaced Event |
| `784` | `0x0810` | FLANNERY | LEADER | 90 | No | Special / Unplaced Event |
| `788` | `0x0814` | NORMAN | LEADER | 90 | No | Special / Unplaced Event |
| `792` | `0x0818` | WINONA | LEADER | 90 | No | Special / Unplaced Event |
| `796` | `0x081C` | TATELIZA | LEADER | 90 | Yes | Special / Unplaced Event |
| `800` | `0x0820` | JUAN | LEADER | 90 | No | Special / Unplaced Event |
| `659` | `0x0793` | WALLY | TRAINER | 85 | No | Special / Unplaced Event |
| `771` | `0x0803` | ROXANNE | LEADER | 80 | No | Special / Unplaced Event |
| `775` | `0x0807` | BRAWLY | LEADER | 80 | No | Special / Unplaced Event |
| `779` | `0x080B` | WATTSON | LEADER | 80 | No | Special / Unplaced Event |
| `783` | `0x080F` | FLANNERY | LEADER | 80 | No | Special / Unplaced Event |
| `787` | `0x0813` | NORMAN | LEADER | 80 | No | Special / Unplaced Event |
| `791` | `0x0817` | WINONA | LEADER | 80 | No | Special / Unplaced Event |
| `795` | `0x081B` | TATELIZA | LEADER | 80 | Yes | Special / Unplaced Event |
| `799` | `0x081F` | JUAN | LEADER | 80 | No | Special / Unplaced Event |
