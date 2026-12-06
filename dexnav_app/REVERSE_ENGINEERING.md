# Pokémon Quetzal / Moemon Quetzal — ROM Reverse Engineering Notes

ROM analyzed: `/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba` (32 MiB)

---

## Core Engine Tables Discovered
- **`gScriptCmdTable`**: `0x082be9d0` (`0x25` = `ScrCmd_special @ 0x080de621`, `0x26` = `ScrCmd_specialvar @ 0x080de641`)
- **`gSpecials`**: `0x082bee04`
  - `special 0x00C1` → `0x081c1a85` (reads `u8` at `0x020233a4`)
  - `special 0x0142` → `ShakeCamera`
  - `special 0x0144` → `StartWildBattle`
  - `special 0x01EE` → `0x0809d619` (`CreateEventLegalEnemyMon` / custom wild legendary battle setup using `VAR_0x8004` = species, `VAR_0x8005` = level, `VAR_0x8006` = form/item)
  - `special 0x0265` → `0x081bdb39` (Type: Null spawn check)
- **Helper Functions**:
  - `0x080a4f8c`: `SpeciesToNationalPokedexNum(u16 species)`
  - `0x0809fbcc`: `CalculatePlayerPartyCount()`
  - `0x0809eae8`: `GetMonData(mon, MON_DATA_SPECIES)` (`0x41`)
  - `0x081bab98`: `IsSpeciesLegendaryOrMythical(u16 species)` — accepts NatDex IDs `144–146`, `150–151`, `243–245`, `249–251`, `377–386`, `480–494`, `638–649`, `716–721`, `772–773`, `785–809`, `888–898`, `1213`, `1330–1333`.

---

## Legendaries & Static Encounters

### #772 Type: Null (Hoenn — Aqua Hideout B1F)
- **Map Header**: Group `24`, Map `24` (`AQUA HIDEOUT`, `0x089336b4`)
- **Object Event**: `obj[9]` at `(x=27, y=10)`, `script = 0x0831b9f0`, `hide_flag = 0x02AD` (`685`)
- **Map Scripts (`0x0831b842`)**:
  - `ON_LOAD` (`0x0831b875`) and `ON_TRANSITION` (`0x0831b87b`) both call `0x0831b9bd` (`special 0x0265`).
- **Spawn Condition (`special 0x0265` @ `0x081bdb38`)**:
  1. Sets `0x02AD` (hidden) by default.
  2. Requires `FlagGet(0x02AF) == False` (Type: Null not yet caught/defeated) and `FlagGet(0x02AE) == False`.
  3. Requires **`CalculatePlayerPartyCount() > 4`** (**at least 5 Pokémon** in the party — 5 or 6).
  4. Loops over every Pokémon in the active party and checks **`IsSpeciesLegendaryOrMythical(species) == True`** (`0x081bab98`). **Every Pokémon in the party must be a Legendary, Mythical, or Ultra Beast.**
  5. If all checks pass, calls `FlagClear(0x02AD)` so Type: Null appears at `(27, 10)`.
- **Encounter Script (`0x0831b9f0`)**:
  - Shakes camera twice (`special 0x0142`), plays Type: Null cry (`0x0304` = `772`), starts Lv.30 wild battle (`special 0x01EE` + `special 0x0144`), and sets `0x02AE` / `0x02AF` afterward.
