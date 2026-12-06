# Moemon Quetzal — Game Mechanics, Modes, Battle Gimmicks, Shiny/Radiant Systems & Special Evolutions

> Sources: Reverse-engineered from `/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba` (`33,554,432` bytes), `/home/vibecoder/Projects/dexnav_app/dexnav_database.db`, `/home/vibecoder/Projects/dexnav_app/dexnav_save_reader.py`, and `/home/vibecoder/Projects/dexnav_app/wiki_data.json`.

---

## 1. Game Modes & ROM Architecture

### 1.1 ROM Mode & Multi-Adventure Functions

| Symbol / Role | ROM Address | Details |
|---|---|---|
| `IsSpecialModeActive(u8 region)` | `0x082624fc` | Validates `region ∈ {0, 1, 2}` and delegates to `0x082b49d4`. |
| `IsSpecialModeActive_CurrentRegion()` | `0x08262534` | Calls `GetCurrentRegion()` (`0x082a0bb4`) and passes it to `0x082624fc`. |
| `GetCurrentRegion()` | `0x082a0bb4` | Reads current map group from `gSaveBlock1Ptr`: returns `1` for Kanto/Sevii (`0x22..0x23`), `2` for Johto (`0x24..0x27`), `0` for Hoenn. |
| `IsSpecialModeActive_inner(u8 region)` | `0x082b49d4` | Calls `0x082b4788()` to sync adventure flags, then reads `*(u8*)(gSaveBlock1Ptr + 0x3762)` (`0x0300559c` + `0x3762`) and returns `(val >> region) & 1`. Has 71 callers via `0x082624fc` (including all Legendary Spawn Specials `0x021D..0x0295`) and 24 direct callers via `0x082b49d4`. |
| `GetGameMode()` | `0x08263dfc` | Reads `*(u32*)(gSaveBlock2Ptr + 0x28)` (`0x030055a0` + `0x28`) XORed with key from `0x0826256c()`: `0` = `"NORMAL"`, `1` = `"RANDOM"`, `2` = Custom/Normal, `0xFF` = `"???"`. |
| `GetCheats()` | `0x08263e6c` | Checks bit 5 (`0x20`) in `gSaveBlock2Ptr` and `*(u32*)(gSaveBlock2Ptr + 0x2C8)` (plus flag `0x23` in callers like `0x082626ea`). Returns `0` (`"NO"`) or `1` (`"YES"`). |
| `GetDifficulty()` | `0x08263d94` | Maps `0..4` to `"VERY EASY"`, `"EASY"`, `"NORMAL"`, `"HARD"`, `"VERY HARD"`. |
| Trainer Card / Stats Printer | `0x08121950..0x08121c12` | Renders `Game mode`, `Cheats`, `Game difficulty`, `Shiny odds`, `Max shiny odds`, `Radiant odds`, and `Max radiant odds` using strings at `0x091cbc99..0x091cbce1`. |

### 1.2 All 12 Game Modes (`wiki_data.json` Cards 5–16)

1. **Normal Mode** — Classic Pokémon Quetzal experience with Gen 1–10 Pokémon, expanded starters, Mega Evolution, Z-Moves, Dynamax, Terastallization, full Hoenn/Kanto/Johto story, and configurable difficulty.
2. **Randomizer Mode** — 100% randomized starters, wild encounters (1,034+ species), trainer teams, abilities, and/or items depending on New Game setup.
3. **Nuzlocke Mode** — Built-in permadeath on faint (sent to graveyard/boxed; ROM string at `0x0920b7b8` enforces dead-in-Nuzlocke party checks and blocks Bug-Catching Contest at `0x083c36d6`), first-encounter-per-route catching limit, and blackout = run over.
4. **Cheat Mode** — Unlocks the in-game Quetzal Cheat Menu (Start/Bag) for spawning items, editing levels/IVs/EVs, and forcing Shiny/Radiant spawns. Excluded from official Discord speedrun/event rankings.
5. **Shinylocke Mode** — Nuzlocke permadeath combined with Shiny-only catching/usage rules (ROM enforces `"That POKéMON is not Shiny."` at `0x092830b4`).
6. **Radiantlocke Mode** — Nuzlocke variant where only **Radiant** Pokémon may be caught and used (ROM enforces `"That POKéMON is not Radiant."` at `0x092830d4`).
7. **Monotype Mode** — Restricts the entire playthrough to Pokémon sharing a single chosen Type (primary or secondary; ROM enforces `"POKéMON's type is incompatible with your Monotype."` at `0x09283098`).
8. **Randomtype Mode** — Assigns a random Monotype restriction at the start of the run.
9. **Randomlocke Mode** — Combines full Randomizer (encounters/trainers) with strict Nuzlocke permadeath and per-route catching limits.
10. **Variety Mode** — Expanded encounter variety with balanced mixed-generation pools across every area.
11. **Mirror Mode** — Applies mirrored team/battle modifiers for tactical runs.
12. **Glasslocke Mode** — High-risk Nuzlocke variant with strict survival and resource limits for experienced players.

---

## 2. Battle Gimmicks & Quetzal-Exclusive Mechanics

### 2.1 Mega Evolution
- **Mega Ring**: Automatically placed in your backpack when starting a new game.
- **Mega Stones**:
  1. Obtained via **DexNav search chains** on the Pokémon's first evolutionary stage.
  2. Purchased in **Slateport City** (some unlocked after defeating Legendary Trainers; Legendary Mega Stones require capturing the Legendary first).
- **In-Battle Activation**: Equip the matching Mega Stone, then in battle press **`START` + select a move**.
- **Permanent Mega Evolution** (`permanent_megas` table: **99 total** — 50 classic Megas + 49 Legends: Z-A Megas):
  - Enable `"Mega"` under `Options → Options+ → Miscellaneous` and save.
  - Use the Mega Stone directly on the Pokémon from the Bag (use again to revert).
  - **Mega Rayquaza**: Must know **Dragon Ascent** (`Ascent Draco`) and select `"Mega"` from the party menu.
  - **Artisan Cave / Overworld Mega Encounters**: Lead with the base Pokémon holding its Mega Stone and fill the rest of the party with its evolutionary line or matching-type Pokémon to unlock/catch wild Megas in their designated maps (e.g., Mega Venusaur on Route 123, Mega Charizard X/Y on Jagged Pass, Mega Blastoise on Route 103, Mega Alakazam in Victory Road, etc.).

### 2.2 Z-Moves
- **Z-Power Ring**: Automatically in your backpack at game start.
- **Z-Crystals**: Type Z-Crystals are sold in **Slateport City**. Signature Z-Crystals:
  - **Pikashunium Z**: Given by **Red** upon defeat.
  - **Mewnium Z**: Given by **Selene** upon defeat.
  - **Tapunium Z**: Given by **Elio** upon defeat.
  - **Solganium Z / Lunalium Z / Ultranecrozium Z / Marshadium Z**: Unlocked for purchase after capturing and registering Solgaleo / Lunala / Solgaleo+Lunala+Necrozma / Marshadow.
- **In-Battle Activation**: Equip the matching Z-Crystal, select a move of the matching type (or signature move), press **`START`**, then **`A`**.

### 2.3 Dynamax / Gigantamax
- **Dynamax Band**:
  1. Chosen at New Game startup (option to start with it in Key Items), **or**
  2. Post-Game: Defeat **Leon**.
- **Giga Candy**: Sold in **Slateport City**. Using it on a Pokémon toggles its **G-Max factor** (for species with G-Max forms like Charizard, Pikachu, Eevee, Snorlax, Cinderace, etc.; any Pokémon can Dynamax). Use Giga Candy again to remove the G-Max factor.
- **In-Battle Activation**: Press **`START` + select a move**.

### 2.4 Terastallization
- **Tera Orb**:
  1. Chosen at New Game startup, **or**
  2. Post-Game: Defeat **Liko**.
- **Tera Shards**: Obtained from the chef in **Slateport City** (`Port City`).
  - Use a Tera Shard from the Bag on a Pokémon to assign its Tera Type.
  - Use a **ResetTeraShard** to remove a Pokémon's Tera Type (e.g., if you want to give it G-Max instead).
- **In-Battle Activation**: Press **`START` + select a move**.

### 2.5 Automatic Fishing & Overworld Mechanics
- **Rods**:
  - **Old Rod**: Fisherman next to Dewford Town Gym.
  - **Good Rod**: Fisherman reached by Surfing next to Route 118.
  - **Super Rod**: House near the Space Center in Mossdeep City.
- **Automatic Fishing**: Stand at any water tile, select a Rod, and wait — Quetzal fishes automatically without manual timing prompts.
- **Customize Surf / Auto-Surf**: After obtaining the Surf badge, press **`L`** while Surfing to customize your Surf mount (Normal / Shiny / Radiant / Shiny Radiant) and toggle Automatic Surf.
- **Play as a Pokémon**: `Options → Player` lets you toggle between human sprite and Pokémon overworld sprite.
- **Overworld Party/Player Effects**:
  - **Rotom (Cut / Mow)**: First in party turns tall grass into short grass.
  - **Genesect**: First in party at top floor of Mirage Tower (Route 111) spawns caught fossil Pokémon in the wild.
  - **Aerodactyl / Walking Wake / Flying-type**: Playing as one lets you cross water in Mirage Tower, Sky Pillar, and water areas (requires Surf badge).
  - **Koraidon / Miraidon**: First in party spawns caught Past Paradoxes in Desert Underpass (Route 114) / Future Paradoxes on Mirage Island (post-story).
  - **Kangaskhan**: Playing as Kangaskhan on Route 117 spawns all Baby Pokémon in grass and water.
  - **Manaphy**: First in party while Diving spawns wild Phione.
  - **Caught Legendaries**: Playing as a caught Legendary inside Route 103 cave (post-game) spawns only that Legendary in the wild.
- **Poké Ball Swapping**: Use any Poké Ball from the Bag on a party Pokémon to change its Ball (excludes Cherish Ball & Beast Ball).

---

## 3. Shiny & Radiant Systems (ROM & `dexnav_save_reader.py`)

### 3.1 How Radiant Differs from Shiny
In `CreateMon` (`0x0809c28e..0x0809c2d6`), **Shiny** and **Radiant** are **two independent 16-bit RNG rolls** against `Random()` (`0x080a6a74`):
1. **Shiny Roll**: `Random16() < GetShinyOdds()` → sets **PID bit 8 (`0x100`)**.
2. **Radiant Roll**: `Random16() < GetRadiantOdds()` → sets **PID bit 9 (`0x200`)**.

Because the rolls are independent, a Pokémon can be **Normal**, **Shiny**, **Radiant** (Quetzal's custom prismatic/alternate-palette tier), or **Shiny Radiant** (both bits set simultaneously).

In `dexnav_save_reader.py`:
- **Party Pokémon** (`104`-byte struct in SaveBlock1 at `0x6A8 + slot * 104`):
  - **Shiny**: `(pid & 0x100) != 0` or `(pdata[0x13] & 0x08) != 0` (offset `0x20` also stores shiny flag `1`).
  - **Radiant**: `(pid & 0x200) != 0` or `(pdata[0x13] & 0x10) != 0` (offset `0x26` also stores radiant flag `1`).
- **PC Box Pokémon** (`31`-byte compressed struct in Sectors 5–15 at `0x461 + slot * 31`, `168`-bit bitfield + `10`-byte nickname):
  - **Shiny**: bit `44` (`(bits >> 44) & 1`).
  - **Radiant**: bit `45` (`(bits >> 45) & 1`).
- **Radiant Ball Customization**: Buy **Radiant Ball** ($500 at any Poké Mart), use it on a Radiant or Shiny Radiant Pokémon, then view its summary and press **`L` / `R`** to cycle custom Radiant color palettes.

### 3.2 Exact Shiny & Radiant Odds Tables (`0x08263fa4` & `0x08264070`)

`GetShinyOdds` (`0x08263fa4`, reads `gSaveBlock2Ptr + 0x2C0`) and `GetRadiantOdds` (`0x08264070`, reads `gSaveBlock2Ptr + 0x2BE`) return a 16-bit threshold out of `65536`:

| Setting Index | Label | Shiny Threshold (`0x08263fa4`) | Shiny Odds | Radiant Threshold (`0x08264070`) | Radiant Odds |
|---|---|---|---|---|---|
| `0` | `VERY LOW` | `8` | `1 / 8192` | `4` | `1 / 16384` |
| `1` | `LOW` | `32` | `1 / 2048` | `16` | `1 / 4096` |
| `2` | `NORMAL` | `256` | `1 / 256` | `128` | `1 / 512` |
| `3` | `HIGH` | `2048` | `1 / 32` | `1024` | `1 / 64` |
| `4` | `VERY HIGH` | `8192` | `1 / 8` | `4096` | `1 / 16` |
| `5` | `ALWAYS` | `65536` | `1 / 1` (100%) | `65536` | `1 / 1` (100%) |
| `6` / other | `NEVER` | `0` | `0` (Disabled) | `0` | `0` (Disabled) |

*(Radiant odds are exactly **half** of Shiny odds at every tier except `ALWAYS` and `NEVER`.)*

---

## 4. Special / Non-Standard Evolutions (`dexnav_database.db`)

Out of **605** total rows in `evolutions`, **232 rows** across **79 distinct methods** are non-standard (not plain `Level X`).

### 4.1 Evolution Stones & Standard Items
- **Shiny Stone** (`15`): Eevee → Espeon, Togetic → Togekiss, Roselia → Roserade, Minccino → Cinccino, Floette → Florges, etc.
- **Dusk Stone** (`11`): Cubone → Alolan Marowak, Eevee → Umbreon, Hisuian Quilava → Hisuian Typhlosion, Murkrow → Honchkrow, Misdreavus → Mismagius, Lampent → Chandelure, Doublade → Aegislash, etc.
- **Moon Stone** (`9`): Nidorina → Nidoqueen, Nidorino → Nidoking, Clefairy → Clefable, Jigglypuff → Wigglytuff, Skitty → Delcatty, Munna → Musharna, etc.
- **Thunder Stone** (`7`): Pikachu → Raichu, Magneton → Magnezone, Eevee → Jolteon, Eelektrik → Eelektross, Charjabug → Vikavolt, Tadbulb → Bellibolt, etc.
- **Sun Stone** (`7`): Gloom → Bellossom, Eevee → Espeon, Sunkern → Sunflora, Cottonee → Whimsicott, Petilil → Lilligant, Helioptile → Heliolisk, etc.
- **Leaf Stone** (`7`): Gloom → Vileplume, Weepinbell → Victreebel, Exeggcute → Exeggutor, Eevee → Leafeon, Nuzleaf → Shiftry, Pansage → Simisage, Hisuian Voltorb → Hisuian Electrode.
- **Ice Stone** (`7`): Eevee → Glaceon, Galarian Mime Jr. → Galarian Mr. Mime, Crabrawler → Crabominable, Alolan Sandshrew → Alolan Sandslash, Alolan Vulpix → Alolan Ninetales, Galarian Darumaka → Galarian Darmanitan, Cetoddle → Cetitan.
- **Water Stone** (`6`): Poliwhirl → Poliwrath, Shellder → Cloyster, Staryu → Starmie, Eevee → Vaporeon, Lombre → Ludicolo, Panpour → Simipour.
- **Fire Stone** (`6`): Vulpix → Ninetales, Growlithe → Arcanine, Eevee → Flareon, Pansear → Simisear, Capsakid → Scovillain, etc.
- **Dawn Stone** (`3`): Eevee → Sylveon, Rockruff → Dusk Lycanroc (also `Method 26`/`27` for Male Kirlia → Gallade and Female Snorunt → Froslass).

### 4.2 Trade & Linking Cord Evolutions
- **Use Linking Cord** (`12`) & **Trade** (`12`): Kadabra → Alakazam, Machoke → Machamp, Graveler → Golem, Alolan Graveler → Alolan Golem, Haunter → Gengar, Boldore → Gigalith, Gurdurr → Conkeldurr, Phantump → Trevenant, Pumpkaboo → Gourgeist, etc.
- **Trade holding Item** (`17` total):
  - **Metal Coat** (`3`): Onix → Steelix, Scyther → Scizor, Goomy → Hisuian Sliggoo.
  - **King's Rock** (`2`): Poliwhirl → Politoed, Slowpoke → Slowking.
  - **Deep Sea Scale** (`1`): Clamperl → Gorebyss | **Deep Sea Tooth** (`1`): Clamperl → Huntail.
  - **Dragon Scale** (`1`): Seadra → Kingdra | **Prism Scale** (`1`): Feebas → Milotic.
  - **Upgrade** (`1`): Porygon → Porygon2 | **Dubious Disc** (`1`): Porygon2 → Porygon-Z.
  - **Electirizer** (`1`): Electabuzz → Electivire | **Magmarizer** (`1`): Magmar → Magmortar.
  - **Protector** (`1`): Rhydon → Rhyperior | **Reaper Cloth** (`1`): Dusclops → Dusknoir.
  - **Sachet** (`1`): Spritzee → Aromatisse | **Whipped Dream** (`1`): Swirlix → Slurpuff.

### 4.3 Quetzal Custom Item Evolutions (Replacing Move / Gimmick / Regional Evolutions)
| Item Used | Evolutions | Replaces Standard Mechanic |
|---|---|---|
| **Red Nectar** (`3`) | Tangela → Tangrowth, Yanma → Yanmega, Piloswine → Mamoswine | Ancient Power level-up |
| **Black Augurite** (`2`) | Scyther → Kleavor, Bergmite → Hisuian Avalugg | Hisui item / regional |
| **Cracked Pot / Chipped Pot** (`4`) | Koffing → Galarian Weezing, Sinistea → Polteageist | Regional / form item |
| **Rare Candy** (`2`) | Bonsly → Sudowoodo, Mime Jr. → Mr. Mime | Mimic level-up |
| **Bead Mail** (`1`) | Lickitung → Lickilicky | Rollout level-up |
| **Snowball** (`1`) | Aipom → Ambipom | Double Hit level-up |
| **Burn Drive** (`1`) | Clobbopus → Grapploct | Taunt level-up |
| **Odd Incense** (`1`) | Poipole → Naganadel | Dragon Pulse level-up |
| **Safari Ball** (`1`) | Steenee → Tsareena | Stomp level-up |
| **Custap Berry** (`1`) | Inkay → Malamar | Upside-down console |
| **Clever Mochi** (`1`) | Primeape → Annihilape | Rage Fist x20 |
| **Genius Mochi** (`1`) | Girafarig → Farigiraf | Twin Beam level-up |
| **Resist Mochi** (`1`) | Dunsparce → Dudunsparce | Hyper Drill level-up |
| **Magnet** (`1`) | Stantler → Wyrdeer | Psyshield Bash |
| **Big Bamboo Shoot** (`1`) | Hisuian Qwilfish → Overqwil | Barb Barrage |
| **Emboarite** (`1`) | Dipplin → Hydrapple | Dragon Cheer level-up |
| **Pewter Crunchies** (`1`) | Pikachu → Alolan Raichu | Alola regional evolution |
| **Peat Block** (`1`) | Ursaring → Ursaluna | Full Moon + Peat Block |
| **Metal Alloy** (`1`) | Duraludon → Archaludon | Gen 9 item |
| **Auspicious / Malicious Armor** (`2`) | Charcadet → Armarouge / Ceruledge | Gen 9 armor items |
| **Tart / Sweet / Syrupy Apple** (`3`) | Applin → Flapple / Appletun / Dipplin | Gen 8/9 apple items |
| **Galarica Cuff / Wreath** (`2`) | Galarian Slowpoke → Galarian Slowbro / Slowking | Galar items |
| **Scroll of Darkness / Waters** (`2`) | Kubfu → Single/Rapid Strike Urshifu | Isle of Armor scrolls |
| **Unremarkable / Masterpiece Teacup** (`2`) | Poltchageist → Sinistcha | Kitakami teacups |

### 4.4 Time-of-Day, Stat, Party, Beauty & Internal `Method XX` Evolutions
- **Level Up (Hold Item, Day)** (`9`) / **Level Up (Hold Item, Night)** (`7`): Time-of-day / gender-split evolutions (e.g., Wurmple → Silcoon/Cascoon, Burmy → Wormadam/Mothim, Combee → Vespiquen, Espurr → Meowstic, etc.).
- **Stat-Based**: Tyrogue → Hitmonlee (`Atk > Def`), Hitmonchan (`Atk < Def`), Hitmontop (`Atk = Def`).
- **Split Spawn**: Nincada → Ninjask (`Create Ninjask`) + Shedinja (`Create Shedinja`, empty party slot + Poké Ball).
- **Beauty**: Feebas → Milotic (`High Beauty`, or `Method 41` / Prism Scale).
- **Internal `Method XX` Rows in `dexnav_database.db`**:
  - `Method 26` (`1`): Kirlia → Gallade (Male + Dawn Stone)
  - `Method 27` (`1`): Snorunt → Froslass (Female + Dawn Stone)
  - `Method 28` / `42` (`4`): Sliggoo / Hisuian Sliggoo → Goodra / Hisuian Goodra (Level Up in Rain)
  - `Method 29` (`3`): Mantyke → Mantine (with Remoraid in party), Karrablast ↔ Shelmet
  - `Method 30` (`1`): Pancham → Pangoro (Level 32+ with Dark-type in party)
  - `Method 31` (`2`): Karrablast → Escavalier, Shelmet → Accelgor (Trade/Linking Cord with counterpart)
  - `Method 33` / `34` (`2`): Toxel → Toxtricity (Amped / Low Key by Nature)
  - `Method 41` (`32`): Item-use / Linking Cord equivalents for held-item trade evolutions (Politoed, Slowking, Steelix, Scizor, Electivire, Magmortar, Porygon2/Z, Milotic, Dusknoir, Huntail/Gorebyss, Chansey, Kingambit, Aromatisse, Slurpuff, Alcremie, Sneasler, Gholdengo)
  - `Method 43` (`1`): Tandemaus → Maushold
  - `Method 44` (`1`): Dunsparce → Dudunsparce
  - `Method 45` (`1`): Frogadier → Greninja (Battle Bond)
  - `Method 46` (`5`): Flabébé → Floette (Eternal Flower)
