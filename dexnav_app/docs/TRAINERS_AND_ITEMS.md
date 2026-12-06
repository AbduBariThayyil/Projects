# Moemon Quetzal — Special Trainers, Bosses, Items, Poké Marts & Overworld Item Balls

Comprehensive reference extracted from:
- ROM: `/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba`
- Database: `/home/vibecoder/Projects/dexnav_app/dexnav_database.db`
- Wiki Data: `/home/vibecoder/Projects/dexnav_app/wiki_data.json`

## Table of Contents
1. [Special Trainers & Major Bosses](#1-special-trainers--major-bosses)
   - [1.1 Curated Major Bosses & Frontier Brains (`trainers` table — 35 entries)](#11-curated-major-bosses--frontier-brains-trainers-table--35-entries)
   - [1.2 All 105 Special Trainers (`wiki_data.json` — `Trainers`)](#12-all-105-special-trainers-wiki_datajson--trainers)
   - [1.3 `trainers_full` Summary, Gym Leaders, Elite Four & Champions (`dexnav_database.db`)](#13-trainers_full-summary-gym-leaders-elite-four--champions-dexnav_databasedb)
   - [1.4 Static & Boss Pokémon Summary (`boss_pokemon` — 128 entries)](#14-static--boss-pokémon-summary-boss_pokemon--128-entries)
2. [All Items & How to Obtain Them](#2-all-items--how-to-obtain-them)
   - [2.1 Mechanic Key Items & Core Unlockables](#21-mechanic-key-items--core-unlockables)
   - [2.2 All 111 Trainer Reward & Special Items (`wiki_data.json` — `Items`)](#22-all-111-trainer-reward--special-items-wiki_datajson--items)
   - [2.3 Poké Marts Extracted from ROM (`Moemon Quetzal.gba`)](#23-poké-marts-extracted-from-rom-moemon-quetzalgba)
   - [2.4 Overworld Item Balls Extracted from ROM (`Moemon Quetzal.gba`)](#24-overworld-item-balls-extracted-from-rom-moemon-quetzalgba)

---

## 1. Special Trainers & Major Bosses

### 1.1 Curated Major Bosses & Frontier Brains (`trainers` table — 35 entries)

#### Battle Frontier Brain (7)

| Name | Title | Region | Location | Unlock Condition | Team Preview | Reward |
|---|---|---|---|---|---|---|
| Noland | Factory Head | Battle Frontier | Battle Factory | Post-HoF: Win 20 consecutive battles for Silver, 41 for Gold. | Silver: Random Rental Pool (Lv. 50/100, 31 IVs) Gold: Random Rental Pool (Lv. 50/100, 31 IVs) | Knowledge Symbol (Silver / Gold), 30 Battle Points, Ability Patch |
| Greta | Arena Tycoon | Battle Frontier | Battle Arena | Post-HoF: Win 27 consecutive battles for Silver, 55 for Gold. | Silver: Heracross (Lv. 100), Umbreon (Lv. 100), Shedinja (Lv. 100) Gold: Umbreon (Lv. 100), Gengar (Lv. 100), Breloom (Lv. 100) | Guts Symbol (Silver / Gold), 30 Battle Points, Focus Sash |
| Tucker | Dome Ace | Battle Frontier | Battle Dome | Post-HoF: Win 4 consecutive tournaments (19 battles) for Silver, 9 tournaments for Gold. | Silver: Swampert (Lv. 100), Salamence (Lv. 100), Charizard (Lv. 100) Gold: Swampert (Lv. 100), Salamence (Lv. 100), Metagross (Lv. 100) | Tactics Symbol (Silver / Gold), 30 Battle Points, Choice Band |
| Lucy | Pike Queen | Battle Frontier | Battle Pike | Post-HoF: Complete 28 rooms (2 runs) for Silver, 140 rooms (10 runs) for Gold. | Silver: Seviper (Lv. 100), Milotic (Lv. 100), Shuckle (Lv. 100) Gold: Seviper (Lv. 100), Milotic (Lv. 100), Steelix (Lv. 100) | Luck Symbol (Silver / Gold), 30 Battle Points, Leftovers |
| Spenser | Palace Maven | Battle Frontier | Battle Palace | Post-HoF: Win 20 consecutive battles for Silver, 41 for Gold. | Silver: Crobat (Lv. 100), Slaking (Lv. 100), Lapras (Lv. 100) Gold: Arcanine (Lv. 100), Slaking (Lv. 100), Suicune (Lv. 100) | Spirits Symbol (Silver / Gold), 30 Battle Points, Life Orb |
| Anabel | Salon Maiden | Battle Frontier | Battle Tower | Post-HoF: Win 34 consecutive battles for Silver, 69 for Gold. | Silver: Alakazam (Lv. 100), Entei (Lv. 100), Snorlax (Lv. 100) Gold: Raikou (Lv. 100), Latios (Lv. 100), Snorlax (Lv. 100) | Ability Symbol (Silver / Gold), 30 Battle Points, Master Ball |
| Brandon | Pyramid King | Battle Frontier | Battle Pyramid | Post-HoF: Clear 21 floors (3 rounds) for Silver, 70 floors (10 rounds) for Gold. | Silver: Regirock (Lv. 100), Regice (Lv. 100), Registeel (Lv. 100) Gold: Articuno (Lv. 100), Zapdos (Lv. 100), Moltres (Lv. 100) | Brave Symbol (Silver / Gold), 30 Battle Points, Gold Bottle Cap |

#### Gym Leader Rematch (16)

| Name | Title | Region | Location | Unlock Condition | Team Preview | Reward |
|---|---|---|---|---|---|---|
| Roxanne | Rustboro Gym Leader | Hoenn | Rustboro Gym | Post-HoF: Talk to Roxanne in Rustboro Gym after registering in PokéNav. | Golem (Lv. 67), Probopass (Lv. 68), Armaldo (Lv. 67), Cradily (Lv. 67), Gigalith (Lv. 68), Diancie (Lv. 70) | $10,800, Hard Stone, Rock Gem |
| Brawly | Dewford Gym Leader | Hoenn | Dewford Gym | Post-HoF: Talk to Brawly in Dewford Gym. | Hariyama (Lv. 67), Hitmonlee (Lv. 68), Hitmonchan (Lv. 68), Breloom (Lv. 68), Machamp (Lv. 69), Lucario (Lv. 70) | $11,200, Black Belt, Muscle Band |
| Wattson | Mauville Gym Leader | Hoenn | Mauville Gym | Post-HoF: Talk to Wattson in Mauville Gym. | Manectric (Lv. 68), Magnezone (Lv. 69), Electivire (Lv. 69), Ampharos (Lv. 68), Raichu (Lv. 68), Zapdos (Lv. 72) | $11,520, Magnet, Cell Battery |
| Flannery | Lavaridge Gym Leader | Hoenn | Lavaridge Gym | Post-HoF: Talk to Flannery in Lavaridge Gym. | Torkoal (Lv. 68), Magcargo (Lv. 68), Houndoom (Lv. 69), Arcanine (Lv. 69), Blaziken (Lv. 70), Heatran (Lv. 72) | $11,520, Charcoal, Flame Orb |
| Norman | Petalburg Gym Leader | Hoenn | Petalburg Gym | Post-HoF: Talk to your father Norman in Petalburg Gym. | Slaking (Lv. 70), Snorlax (Lv. 69), Kangaskhan (Lv. 69), Bouffalant (Lv. 68), Ursaluna (Lv. 71), Regigigas (Lv. 72) | $12,000, Silk Scarf, Normal Gem |
| Winona | Fortree Gym Leader | Hoenn | Fortree Gym | Post-HoF: Talk to Winona in Fortree Gym. | Altaria (Lv. 70), Skarmory (Lv. 69), Corviknight (Lv. 69), Swellow (Lv. 68), Dragonite (Lv. 71), Tornadus (Lv. 72) | $12,000, Sharp Beak, Flying Gem |
| Tate & Liza | Mossdeep Gym Leaders | Hoenn | Mossdeep Gym | Post-HoF: Talk to Tate & Liza in Mossdeep Gym. | Lunatone (Lv. 70), Solrock (Lv. 70), Claydol (Lv. 70), Xatu (Lv. 70), Gardevoir (Lv. 71), Gallade (Lv. 71) | $13,000, Twisted Spoon, Light Clay |
| Juan | Sootopolis Gym Leader | Hoenn | Sootopolis Gym | Post-HoF: Talk to Juan in Sootopolis Gym. | Kingdra (Lv. 71), Milotic (Lv. 70), Walrein (Lv. 70), Gyarados (Lv. 70), Crawdaunt (Lv. 70), Kyogre (Lv. 73) | $13,500, Mystic Water, Damp Rock |
| Falkner | Violet Gym Leader | Johto | Violet Gym | Post-HoF: Talk to Falkner in Violet Gym. | Pidgeot (Lv. 66), Noctowl (Lv. 67), Swellow (Lv. 67), Staraptor (Lv. 68), Corviknight (Lv. 69), Lugia (Lv. 72) | $10,800, Sharp Beak, Flying Gem |
| Bugsy | Azalea Gym Leader | Johto | Azalea Gym | Post-HoF: Talk to Bugsy in Azalea Gym. | Scizor (Lv. 68), Heracross (Lv. 68), Pinsir (Lv. 67), Forretress (Lv. 67), Volcarona (Lv. 70), Genesect (Lv. 72) | $11,000, Silver Powder, Bug Gem |
| Whitney | Goldenrod Gym Leader | Johto | Goldenrod Gym | Post-HoF: Talk to Whitney in Goldenrod Gym. | Miltank (Lv. 69), Blissey (Lv. 68), Clefable (Lv. 68), Wigglytuff (Lv. 67), Ursaring (Lv. 69), Slaking (Lv. 71) | $11,500, Silk Scarf, Lucky Egg |
| Morty | Ecruteak Gym Leader | Johto | Ecruteak Gym | Post-HoF: Talk to Morty in Ecruteak Gym. | Gengar (Lv. 70), Mismagius (Lv. 69), Drifblim (Lv. 68), Chandelure (Lv. 69), Dragapult (Lv. 71), Marshadow (Lv. 72) | $12,000, Spell Tag, Dusk Stone |
| Chuck | Cianwood Gym Leader | Johto | Cianwood Gym | Post-HoF: Talk to Chuck in Cianwood Gym. | Poliwrath (Lv. 69), Primeape (Lv. 68), Machamp (Lv. 69), Annihilape (Lv. 71), Conkeldurr (Lv. 70), Urshifu (Lv. 72) | $12,000, Black Belt, Focus Band |
| Jasmine | Olivine Gym Leader | Johto | Olivine Gym | Post-HoF: Talk to Jasmine in Olivine Gym. | Steelix (Lv. 71), Skarmory (Lv. 69), Magnezone (Lv. 69), Metagross (Lv. 70), Lucario (Lv. 70), Dialga (Lv. 73) | $12,500, Metal Coat, Heavy-Duty Boots |
| Pryce | Mahogany Gym Leader | Johto | Mahogany Gym | Post-HoF: Talk to Pryce in Mahogany Gym. | Mamoswine (Lv. 71), Weavile (Lv. 70), Dewgong (Lv. 69), Glaceon (Lv. 69), Baxcalibur (Lv. 72), Articuno (Lv. 72) | $12,800, Never-Melt Ice, Icy Rock |
| Clair | Blackthorn Gym Leader | Johto | Blackthorn Gym | Post-HoF: Talk to Clair in Blackthorn Gym. | Kingdra (Lv. 72), Dragonite (Lv. 72), Garchomp (Lv. 71), Salamence (Lv. 71), Dragapult (Lv. 72), Rayquaza (Lv. 74) | $13,500, Dragon Fang, Dragon Gem |

#### Champion (7)

| Name | Title | Region | Location | Unlock Condition | Team Preview | Reward |
|---|---|---|---|---|---|---|
| Red | Living Legend | Kanto | Mt. Silver Peak | Post-HoF & 16 Badges: Climb to the highest snow-covered peak of Mt. Silver. | Pikachu (Lv. 88), Charizard (Lv. 84), Blastoise (Lv. 84), Venusaur (Lv. 84), Snorlax (Lv. 82), Lapras (Lv. 80) | $17,600, Master Ball, Legend Ribbon |
| Cynthia | Sinnoh Champion | Hoenn | Meteor Falls Inner Sanctum | Post-HoF: Defeat Steven Stone, then find Cynthia in the Waterfall Chamber. | Spiritomb (Lv. 78), Garchomp (Lv. 82), Lucario (Lv. 78), Togekiss (Lv. 78), Milotic (Lv. 79), Roserade (Lv. 78) | $16,400, Garchompite, Ability Patch |
| Steven Stone | Former Hoenn Champion | Hoenn | Meteor Falls Deep Cave | Post-HoF: Surf and Waterfall to the deepest cavern of Meteor Falls. | Skarmory (Lv. 77), Claydol (Lv. 75), Aggron (Lv. 76), Cradily (Lv. 76), Armaldo (Lv. 76), Metagross (Lv. 78) | $15,600, Metagrossite, Beldum Egg |
| Wallace | Hoenn Champion | Hoenn | Ever Grande Pokémon League | Hall of Fame: Reach the Champion chamber at Ever Grande City. | Wailord (Lv. 76), Tentacruel (Lv. 76), Ludicolo (Lv. 76), Whiscash (Lv. 76), Gyarados (Lv. 77), Milotic (Lv. 79) | $15,800, Champion Ribbon, Water Memory |
| Leon | Galar Champion | Battle Frontier | Battle Tower Pinnacle | Post-HoF: Reach 50 wins in Master Class Battle Tower. | Charizard (Lv. 80), Dragapult (Lv. 78), Aegislash (Lv. 78), Haxorus (Lv. 78), Seismitoad (Lv. 78), Rillaboom (Lv. 78) | $16,000, Charizardite X, Gold Bottle Cap |
| Nemona | Paldea Champion | Johto | National Park Battle Pavilion | Post-HoF: Win 5 Bug Catching Contests and challenge the Pavilion Ace. | Meowscarada (Lv. 78), Pawmot (Lv. 76), Lycanroc (Lv. 76), Goodra (Lv. 76), Orthworm (Lv. 76), Kommo-o (Lv. 77) | $15,500, Booster Energy, Loaded Dice |
| Blue | Former Kanto Champion | Kanto | Viridian Gym | Post-HoF: Challenge the Viridian Gym Leader position. | Pidgeot (Lv. 80), Alakazam (Lv. 78), Rhydon (Lv. 78), Gyarados (Lv. 78), Exeggutor (Lv. 78), Arcanine (Lv. 80) | $16,000, Life Orb, Choice Scarf |

#### Evil Team Boss (5)

| Name | Title | Region | Location | Unlock Condition | Team Preview | Reward |
|---|---|---|---|---|---|---|
| Giovanni | Team Rocket Boss | Kanto | Rocket Hideout Basement B4F | Post-HoF: Infiltrate Rocket Hideout in Celadon / Mahogany. | Nidoking (Lv. 75), Nidoqueen (Lv. 75), Kangaskhan (Lv. 76), Rhyperior (Lv. 76), Persian (Lv. 74), Garchomp (Lv. 77) | $15,000, Kangaskhanite, Master Ball |
| Maxie | Team Magma Leader | Hoenn | Magma Hideout (Mt. Chimney) | Post-HoF: Return to Magma Hideout inside Jagged Pass. | Camerupt (Lv. 76), Crobat (Lv. 74), Mightyena (Lv. 74), Weavile (Lv. 75), Houndoom (Lv. 75), Groudon (Lv. 78) | $15,000, Cameruptite, Red Orb |
| Archie | Team Aqua Leader | Hoenn | Aqua Hideout (Lilycove City) | Post-HoF: Return to Aqua Hideout in Lilycove Cove. | Sharpedo (Lv. 76), Crobat (Lv. 74), Mightyena (Lv. 74), Muk (Lv. 75), Ludicolo (Lv. 75), Kyogre (Lv. 78) | $15,000, Sharpedonite, Blue Orb |
| Cyrus | Team Galactic Boss | Hoenn | Cave of Origin Nether Region | Post-HoF: Deepest floor of Cave of Origin after catching Rayquaza. | Weavile (Lv. 78), Honchkrow (Lv. 76), Crobat (Lv. 76), Gyarados (Lv. 77), Houndoom (Lv. 77), Dialga (Lv. 80) | $16,000, Adamant Crystal, Griseous Core |
| Ghetsis | Team Plasma Boss | Battle Frontier | Abandoned Ship Sub-Level | Post-HoF: Dive to the engine room of Abandoned Ship. | Hydreigon (Lv. 78), Cofagrigus (Lv. 76), Seismitoad (Lv. 76), Eelektross (Lv. 76), Drapion (Lv. 76), Kyurem (Lv. 80) | $16,000, DNA Splicers, Dark Memory |

### 1.2 All 105 Special Trainers (`wiki_data.json` — `Trainers`)

| # | Trainer | Location | Reward | Notes | Team |
|---|---|---|---|---|---|
| 1 | AZ (Kalos) | In Arrecípoles, fuera de la Cueva Ancestral | Floette Flor Eterna Normal | Reward update: Will come equipped with floettenite | Sigilyph (Psychic/Flying), Torkoal (Fire), Golurk (Ground/Ghost), Great Tusk (Ground/Fighting) |
| 2 | Adaman (Hisui) | In Meteor Falls | Adamant Crystal | Reward updated in 8.0. | Leafeon (Grass), Jolteon (Electric), Vaporeon (Water), Dialga (Steel/Dragon), Sylveon (Fairy), Umbreon (Dark) |
| 3 | Agatha (Kanto) | In MT.PYRE | Gastly Radiante |  | Mimikyu (Ghost/Fairy), Marowak (Ground), Dragapult (Dragon/Ghost), Annihilape (Fighting/Ghost) |
| 4 | Akari (Hisui) | En la Route 132 pasando las corrientes de agua | Typhlosion (Hisui) Radiante |  | Typhlosion (Fire), Goodra (Dragon), Basculegion (Water/Ghost), Braviary (Normal/Flying), Sneasler (Fighting/Poison), Lilligant (Grass) |
| 5 | Alan (Kalos) | In Ever Grande City, en la entrada de la Pokémon League | Dos Charmanders Radiantes equipados con Charizarita X e Y |  | Tyranitar (Rock/Dark), Metagross (Steel/Psychic), Kingambit (Dark/Steel), Weavile (Dark/Ice), Chesnaught (Grass/Fighting) |
| 6 | Albora (Paldea) | En la Route 114, dentro de la casa del Fossil Maniac | Great Tusk Radiante |  | Brute Bonnet (Grass/Dark), Scream Tail (Fairy/Psychic), Roaring Moon (Dragon/Dark), Flutter Mane (Ghost/Fairy), Slither Wing (Bug/Fighting), Koraidon (Fighting/Dragon) |
| 7 | Alder (Unova) | In Mt. Chimney | Larvesta Radiante |  | Accelgor (Bug), Bouffalant (Normal), Volcarona (Bug/Fire), Conkeldurr (Fighting), Escavalier (Bug/Steel), Braviary (Normal/Flying) |
| 8 | Alistair (Galar) | In Mt. Pyre | Corsola (Galar) Radiante |  | Chandelure (Ghost/Fire), Runerigus (Ground/Ghost), Polteageist (Ghost), Cursola (Ghost), Dusknoir (Ghost) |
| 9 | Archie (Hoenn) | En lo mas profundo de Seafloor Cavern | Blue Orb |  | Mightyena (Dark), Crobat (Poison/Flying), Muk (Poison), Drednaw (Water/Rock) |
| 10 | Ash (Kanto) | En la Liga Pokémon | Greninja con Battle Bound |  | Pikachu (Electric), Charizard (Fire/Flying), Sceptile (Grass), Krookodile (Ground/Dark) |
| 11 | Bede (Galar) | In Battle Frontier | Hattenna Radiante |  | Rapidash (Fire), Hatterene (Psychic/Fairy), Sylveon (Fairy), Alcremie (Fairy), Iron Valiant (Fairy/Fighting) |
| 12 | Bel (Unova) | En la Route 104, fuera de la Floristeria Pitiminí | Musharna Radiante |  | Serperior (Grass), Musharna (Psychic), Simipour (Water), Stoutland (Normal), Chandelure (Ghost/Fire), Mienshao (Fighting) |
| 13 | Blanca (Johto) | En el Gimnasio de Petalburg City | Miltank Radiante |  | Ambipom (Normal), Miltank (Normal), Clefable (Fairy), Blissey (Normal), Lickilicky (Normal) |
| 14 | Blue (Kanto) | Dentro del ferry | Blastoisernite | New reward: Squirtle level 5 Radiant Shiny with Blastoinite | Pidgeot (Normal/Flying), Arcanine (Fire), Exeggutor (Grass/Psychic), Alakazam (Psychic), Rhyperior (Ground/Rock) |
| 15 | Brendan (Hoenn) | En el Gimnasio de Petalburg City | Sceptalite | Sceptile nivel 50 Radiante Shiny con Sceptilenite | Slaking (Normal), Swellow (Normal/Flying), Wailord (Water), Camerupt (Fire/Ground), Aggron (Steel/Rock) |
| 16 | Brock (Kanto) | En el Gimnasio de Rustboro City | Onix Radiante |  | Tyranitar (Rock/Dark), Steelix (Steel/Ground), Omastar (Rock/Water), Rhyperior (Ground/Rock), Kabutops (Rock/Water) |
| 17 | Calem (Kalos) | En el museo de Lilicove City | Mawilite | New Reward: Chespin level 5 Radiant Shiny with chessnaughtnite | Chesnaught (Grass/Fighting), Greninja (Water/Dark), Talonflame (Fire/Flying), Aegislash (Steel/Ghost) |
| 18 | Camila (Unova) | In Lilycove City | Zebstrika Radiante |  | Galvantula (Bug/Electric), Zebstrika (Electric), Eelektross (Electric), Luxray (Electric), Emolga (Electric/Flying) |
| 19 | Cathy (Galar) | En la Route 109 | Feebas Radiante |  | Pelipper (Water/Flying), Golisopod (Bug/Water), Quagsire (Water/Ground), Milotic (Water), Toxapex (Poison/Water) |
| 20 | Chloe (Galar) | In Lilycove City | Eevee Radiante Shiny con factor Gigamax |  | Unfezant (Normal/Flying), Alcremie (Fairy), Boltund (Electric), Rapidash (Fire) |
| 21 | Chris (Alola) | Dentro de New Mauville, en la Route 110 | Geodude (Alola) Radiante |  | Magnezone (Electric/Steel), Togedemaru (Electric/Steel), Vikavolt (Bug/Electric), Golem (Rock/Ground), Electivire (Electric) |
| 22 | Cinio (Paldea) | In Rustboro City, dentro de Devon S.A | Gulpin Radiante |  | Arcanine (Fire), Farigiraf (Normal/Psychic), Swalot (Poison), Mudsdale (Ground), Slowbro (Water/Psychic), Victreebel (Grass/Poison) |
| 23 | Clavel (Paldea) | In Rustboro City, dentro de la Escuela de Entrenadores | Sprigatito, Fuecoco y Quaxly Radiante |  | Polteageist (Ghost), Oranguru (Normal/Psychic), Amoonguss (Grass/Poison) |
| 24 | Clem (Kalos) | En el Gimnacio de Mauville City | Zygarde Cube |  | Magnezone (Electric/Steel), Dedenne (Electric/Fairy), Heliolisk (Electric/Normal) |
| 25 | Colress (Unova) | Esta en Devon Corp de Rustboro City | Rotom Catalog | Nueva Reward: Rotom nivel 70 Radiante Shiny | Magnezone (Electric/Steel), Porygon-Z (Normal), Klinklang (Steel), Beheeyem (Psychic) |
| 26 | Corelia (Kalos) | Detras de Battle Dome, situado en Battle Front | Lucario Radiante |  | Mienshao (Fighting), Hawlucha (Fighting/Flying), Marshadow (Fighting/Ghost), Machamp (Fighting), Poliwrath (Water/Fighting) |
| 27 | Courtney (Hoenn) | Guarida Magma | Camerupt Radiante Shiny equipado con la Cemeruptnita |  | Swellow (Normal/Flying), Camerupt (Fire/Ground), Weezing (Poison), Magcargo (Fire/Rock), Ninetales (Fire) |
| 28 | Crystal (Jotho) | En la Route 130, Isla Espejismo | Scizorite | New Reward: Chikorita level 5 Radiant Shiny with the Meganiunit | Meganium (Grass), Kingdra (Water/Dragon), Umbreon (Dark), Donphan (Ground), Xatu (Psychic/Flying) |
| 29 | Cynthia (Sinnoh) | Dentro de una de las casas por la derecha de Pacifidlog Town | Garchompite | New Reward: Gible Level 5 Radiant Shiny with Garchompita Z | Spiritomb (Ghost/Dark), Milotic (Water), Lucario (Fighting/Steel), Roserade (Grass/Poison), Togekiss (Fairy/Flying) |
| 30 | Cyrus (Sinnoh) | In Cave of Origin | Griseus Core |  | Honchkrow (Dark/Flying), Giratina (Ghost/Dragon), Weavile (Dark/Ice), Crobat (Poison/Flying), Gyarados (Water/Flying) |
| 31 | Damian (Paldea) | En la Zona Zafari | Maschiff Radiante |  | Garganacl (Rock), Cloyster (Water/Ice), Greedent (Normal) |
| 32 | Dawn (Sinnoh) | Dentro del salon de concursos de Lilycove City | Looponite | New reward: Piplup level 5 Radiant Shiny | Empoleon (Water/Steel), Togekiss (Fairy/Flying), Mamoswine (Ice/Ground), Leafeon (Grass), Pachirisu (Electric) |
| 33 | Diantha (Kalos) | En el area de concursos de Lilycove City | Gardevorite | New reward: Carbink level 100 Radiant Shiny. | Hawlucha (Fighting/Flying), Aurorus (Rock/Ice), Tyrantrum (Rock/Dragon), Gourgeist (Ghost/Grass), Goodra (Dragon) |
| 34 | Débora (Johto) | In Meteor Falls subiendo la cascada | Horsea Radiante |  | Dragonite (Dragon/Flying), Kingdra (Water/Dragon), Garchomp (Dragon/Ground), Druddigon (Dragon) |
| 35 | Elio (Alola) | En la playa de la Route 109 | Tapunium Z y N-Solarizer |  | Incineroar (Fire/Dark), Tapu Koko (Electric/Fairy), Wishiwashi (Water), Exeggutor (Grass/Psychic), Kommo-o (Dragon/Fighting) |
| 36 | Enfermera Joy | En la Route 111, casa de una viejita que cura tus Pokémon | Audinita | New reward: Chansey level 70 Radiant Shiny with evolutionary mineral. | Chansey (Normal), Comfey (Fairy), Wigglytuff (Normal/Fairy), Blissey (Normal) |
| 37 | Florian (Paldea) | En la Route 110 por la senda de bicis | Charcadet Radiante |  | Skeledirge (Fire/Ghost), Koraidon (Fighting/Dragon), Oinkologne (Normal), Kilowattrel (Electric/Flying), Great Tusk (Ground/Fighting), Armarouge (Fire/Psychic) |
| 38 | Geeta (Paldea) | En la escuela de Rustboro City | Diancite | New reward: Glimmet level 5 Radiant Shiny with Glimmoranite. | Espathra (Psychic), Kingambit (Dark/Steel), Glimmora (Rock/Poison), Veluza (Water/Psychic), Great Tusk (Ground/Fighting) |
| 39 | Ghechis | En la Route 125, dentro de la Cueva Cardumen | Deino Radiante Shiny |  | Cofagrigus (Ghost), Hydreigon (Dark/Dragon), Eelektross (Electric), Seismitoad (Water/Ground) |
| 40 | Giovanni (Kanto) | En el Casino de Mauville City | Mewtwonite X | New reward: Persian (Kanto) level 100 Radiant Shiny with Master Ball | Persian (Normal), Nidoking (Poison/Ground), Rhyperior (Ground/Rock), Nidoqueen (Poison/Ground), Dugtrio (Ground) |
| 41 | Gladion (Alola) | En el interior de Aqua Hideout | Sneasel Radiante |  | Crobat (Poison/Flying), Silvally (Normal), Porygon-Z (Normal), Weavile (Dark/Ice), Zoroark (Dark) |
| 42 | Gloria (Galar) | In Petalburg Woods | Medichamite y Reins Of Unity | Updated reward: Now only the Rein Union gives. | Inteleon (Water), Boltund (Electric), Dragapult (Dragon/Ghost), Rapidash (Fire) |
| 43 | Gold (Johto) | Viajando en ferry a Navel rock (Mystic Ticket) | Heracronite | New Reward: Cyndaquil level 5 Radiant Shiny with Sacred Ash | Typhlosion (Fire), Quagsire (Water/Ground), Togekiss (Fairy/Flying), Espeon (Psychic), Ambipom (Normal) |
| 44 | Green (Kanto) | In Ever Grande city | Venasurite | New reward: Bulbasaur level 5 Radiant Shiny with Venasaurite | Dewgong (Water/Ice), Ninetales (Fire), Clefable (Fairy), Kangaskhan (Normal), Gengar (Ghost/Poison) |
| 45 | Guzman (Alola) | En el Abandoned Ship que esta en la Route 108 | Wimpod Radiante |  | Masquerain (Bug/Flying), Vikavolt (Bug/Electric), Golisopod (Bug/Water), Ariados (Bug/Poison) |
| 46 | Hau (Alola) | Al lado del gimnasio de Dewford City | Pikachu Radiante |  | Raichu (Electric), Primarina (Water/Fairy), Flareon (Fire), Crabominable (Fighting/Ice), Noivern (Flying/Dragon), Tauros (Normal) |
| 47 | Helena (Hoenn) | En el segundo piso de MT.PYRE | Pumpkaboo Radiante |  | Gengar (Ghost/Poison), Drifblim (Ghost/Flying), Dusknoir (Ghost), Mimikyu (Ghost/Fairy), Mismagius (Ghost) |
| 48 | Hiedra (Unova) | En la entrada de Rustboro City | Venipede Radiante |  | Weezing (Poison), Scolipede (Bug/Poison), Drapion (Poison/Dark), Muk (Poison), Garbodor (Poison) |
| 49 | Hilbert (Unova) | Al sur del desierto de la Route 111 | Un fosil de Unova |  | Samurott (Water), Reuniclus (Psychic), Gigalith (Rock), Reshiram (Dragon/Fire), Volcarona (Bug/Fire), Hydreigon (Dark/Dragon) |
| 50 | Hilda (Unova) | En la Route 124 | Relic Crown y un fosil de Unova |  | Emboar (Fire/Fighting), Chandelure (Ghost/Fire), Krookodile (Ground/Dark), Whimsicott (Grass/Fairy), Mandibuzz (Dark/Flying), Zekrom (Dragon/Electric) |
| 51 | Hugh (Unova) | En el teleférico de la Route 112 | Pansear, Pansage y Panpour Radiante |  | Flygon (Ground/Dragon), Eelektross (Electric), Emboar (Fire/Fighting), Bouffalant (Normal), Simipour (Water) |
| 52 | Iono (Paldea) | En la Route 111 | Tadbuld Radiante |  | Kilowattrel (Electric/Flying), Iron Hands (Fighting/Electric), Luxray (Electric), Electrode (Electric), Bellibolt (Electric) |
| 53 | Iris (Unova) | In Sky Pillar | Axew Radiante |  | Druddigon (Dragon), Lapras (Water/Ice), Hydreigon (Dark/Dragon), Haxorus (Dragon), Archeops (Rock/Flying) |
| 54 | Janine (Kanto) | En la Route 120 disfrazada de un arbol | Venonat Radiante |  | Ariados (Bug/Poison), Tentacruel (Water/Poison), Crobat (Poison/Flying), Drapion (Poison/Dark), Venomoth (Bug/Poison), Weezing (Poison) |
| 55 | Jessy & James (Kanto) | 🇪🇸 El team rocket aparece en un lugar de estos de forma aleatoria (despues de llegar al Frente batalla) | Pikachus con gorra | Team Rocket Locations in Johto: (not yet complete) - Brock's Gym (in original Kanto not Johto)  Johto:; Johto; Johto; Johto; Kanto; Kanto; Johto; Kanto; Kanto; Kanto; Kanto; Kanto | Wobbuffet (Psychic), Meowth (Normal), Arbok (Poison), Bewear (Normal/Fighting), Weezing (Poison) |
| 56 | Judith (Galar) | In Battle Front, dentro de Battle Arena | Machamp Radiante Shiny con factor Gigamax |  | Sirfetch'd (Fighting), Falinks (Fighting), Grapploct (Fighting), Hawlucha (Fighting/Flying), Pangoro (Fighting/Dark) |
| 57 | Juliana (Paldea) | En la Route 110 en la senda de bicis | Charcadet Radiante |  | Miraidon (Electric/Dragon), Meowscarada (Grass/Dark), Pawmot (Electric/Fighting), Ceruledge (Fire/Ghost), Oinkologne (Normal) |
| 58 | Kiawe (Alola) | In Mt. Chimney | Marowak (Alola) Radiante |  | Arcanine (Fire), Turtonator (Fire/Dragon), Marowak (Ground), Salazzle (Poison/Fire), Talonflame (Fire/Flying) |
| 59 | Klara (Galar) | En la serpiente de Battle Frontier | Slowpoke (Galar) Radiante |  | Scolipede (Bug/Poison), Slowbro (Water/Psychic), Drapion (Poison/Dark), Weezing (Poison), Clodsire (Poison/Ground), Slowking (Water/Psychic) |
| 60 | Koga (Kanto) | En la Route 120, disfrazado de arbol | Zubat Radiante |  | Forretress (Bug/Steel), Muk (Poison), Venomoth (Bug/Poison), Crobat (Poison/Flying), Weezing (Poison), Toxicroak (Poison/Fighting) |
| 61 | Kukui (Alola) | En la playa de la Route 104 junto a su esposa | Rockroff Radiante |  | Primarina (Water/Fairy), Snorlax (Normal), Magnezone (Electric/Steel), Braviary (Normal/Flying), Ninetales (Fire) |
| 62 | Lance (Johto) | In Meteor Falls | Gyaradosite | New reward: Dragonite level 70 Radiant Shiny with Dragonite | Garchomp (Dragon/Ground), Dragonite (Dragon/Flying) |
| 63 | Leaf (Kanto) | En la ruta 110 al lado de la senda de bicicletas | Pokeflauta |  | Pidgeot (Normal/Flying), Flareon (Fire), Lapras (Water/Ice), Snorlax (Normal), Venusaur (Grass/Poison), Blissey (Normal) |
| 64 | Leonel (Galar) | In Frente Batalla, fuera de la Torre Batalla | Dynamax Band | It also gives a charmander with g-max factor | Aegislash (Steel/Ghost), Haxorus (Dragon), Dragapult (Dragon/Ghost), Rillaboom (Grass), Rhyperior (Ground/Rock) |
| 65 | Liko (Paldea) | En la Route 120 | Tera Orb y StllrTeraShrd |  | Terapagos (Normal), Meowscarada (Grass/Dark), Arboliva (Grass/Normal), Cetitan (Ice) |
| 66 | Lillie (Alola) | In Faraway Island viajando en ferry | Clefairy Radiante |  | Ribombee (Bug/Fairy), Lunala (Psychic/Ghost), Solgaleo (Psychic/Steel), Clefable (Fairy), Togekiss (Fairy/Flying), Comfey (Fairy) |
| 67 | Lirio (Unova) | In Sky Pilar, por la Route 131 | Duraludon Radiante |  | Hydreigon (Dark/Dragon), Haxorus (Dragon), Flygon (Ground/Dragon), Druddigon (Dragon), Archaludon (Steel/Dragon) |
| 68 | Lucas (Sinnoh) | En la Terraza del Centro Comercial de Lilycove City | : Adamant Orb y Lustrous Orb |  | Infernape (Fire/Fighting), Roserade (Grass/Poison), Luxray (Electric), Floatzel (Water), Staraptor (Normal/Flying) |
| 69 | Lulú (Alola) | En la Route 123 | Bounsweet Radiante |  | Lurantis (Grass), Tsareena (Grass), Oranguru (Normal/Psychic), Shiinotic (Grass/Fairy), Trevenant (Ghost/Grass) |
| 70 | Lusamine (Alola) | Buceando en la Route 126 | Buneary Radiante |  | Clefable (Fairy), Milotic (Water), Nihilego (Rock/Poison), Bewear (Normal/Fighting), Lilligant (Grass) |
| 71 | Lyra (Johto) | En la Route 117 al lado de la Guardería | Ampharosite | New reward: 2 Pichu Pireja RS level 5, one with Raichunite X and the other with Raichunite Y | Meganium (Grass), Azumarill (Water/Fairy), Magcargo (Fire/Rock), Farigiraf (Normal/Psychic), Hitmontop (Fighting) |
| 72 | Lysandre (Kalos) | En la Safari Zone | Litleo Radiante |  | Mienshao (Fighting), Xerneas (Fairy), Pyroar (Fire/Normal), Honchkrow (Dark/Flying) |
| 73 | Magno (Hoenn) | En lo mas profundo de Magma Hideout | Red Orb |  | Mightyena (Dark), Weezing (Poison), Coalossal (Rock/Fire), Crobat (Poison/Flying) |
| 74 | Marnie (Galar) | En el ultimo piso de MT.PYRE | Sablelite | New reward: Morpeko level 100 Radiant Shiny. | Scrafty (Dark/Fighting), Obstagoon (Dark/Normal), Grimmsnarl (Dark/Fairy), Liepard (Dark) |
| 75 | May (Hoenn) | En la Route 103 | Blazikenite | New Reward: Blaziken level 50 Shiny Radiant with Blazikenite | Beautifly (Bug/Flying), Venusaur (Grass/Poison), Blastoise (Water), Snorlax (Normal), Glaceon (Ice) |
| 76 | Misty (Kanto) | En el Gimnacio de Sootopolis City | Staryu Radiante |  | Politoed (Water), Kingdra (Water/Dragon), Starmie (Water/Psychic), Golduck (Water), Lapras (Water/Ice) |
| 77 | Morti (Johto) | In Mt. Pyre | Misdreavus Radiante |  | Mismagius (Ghost), Dusknoir (Ghost), Drifblim (Ghost/Flying) |
| 78 | N (Unova) | En el ultimo piso de la torre de desierto (Mirage Tower) de la Route 111 | Tyranitarite | New Reward: Zorua level 5 Radiant Shiny with Ancient Crown | Tyranitar (Rock/Dark), Zekrom (Dragon/Electric), Reshiram (Dragon/Fire), Zoroark (Dark), Archeops (Rock/Flying), Carracosta (Water/Rock) |
| 79 | Nate (Unova) | En la cueva congelada de Shoal Cave | DNA Splicers |  | Samurott (Water), Braviary (Normal/Flying), Crustle (Bug/Rock), Ferrothorn (Grass/Steel), Haxorus (Dragon) |
| 80 | Nemona (Paldea) | In Rustboro City | Pawmi Radiante |  | Quaquaval (Water/Fighting), Pawmot (Electric/Fighting), Orthworm (Steel), Dudunsparce (Normal), Goodra (Dragon) |
| 81 | Nereida (Alola) | En la Route 125 | Wishiwashi Radiante |  | Cloyster (Water/Ice), Primarina (Water/Fairy), Vaporeon (Water), Lanturn (Water/Electric), Araquanid (Water/Bug) |
| 82 | Nerio (Galar) | En la entrada de Rustboro City | Zigzagoon (Galar) Radiante |  | Obstagoon (Dark/Normal), Skuntank (Poison/Dark), Malamar (Dark/Psychic), Scrafty (Dark/Fighting) |
| 83 | Nákara (Hisui) | In Meteor Falls subiendo la cascada | Lustrous Globe y Eevee Radiante |  | Flareon (Fire), Palkia (Water/Dragon), Sylveon (Fairy), Zoroark (Dark), Glaceon (Ice), Espeon (Psychic) |
| 84 | Penny (Paldea) | In Battle Frontier | Eevee Radiante |  | Umbreon (Dark), Vaporeon (Water), Sylveon (Fairy), Leafeon (Grass), Flareon (Fire), Jolteon (Electric) |
| 85 | Profesor Birch (Hoenn) | En la ruta 101 | Treecko, Torchic y Mudkip Radiantes |  | Mightyena (Dark), Deoxys (Psychic), Linoone (Normal) |
| 86 | Profesor Oak | En el Laboratorio de Littleroot City | Mewtwonite Y | New reward: Nidorino (male) Level 100 Radiant Shiny |  |
| 87 | Red (Kanto) | Fuera del Mt.Pyre | Pikachu con Gorra (Kalos) Radiante Shiny con Pikashinium Z | Reward updated in 8.0 | Pikachu (Electric), Snorlax (Normal), Venusaur (Grass/Poison), Blastoise (Water), Lapras (Water/Ice) |
| 88 | Rei (Hisui) | In Jagged Pass | Decidueye (Hisui) Radiante |  | Decidueye (Grass/Ghost), Ursaluna (Ground/Normal), Sneasler (Fighting/Poison), Wyrdeer (Normal/Psychic), Braviary (Normal/Flying) |
| 89 | Rosa (Unova) | En la tienda de Rustboro City | Reveal Glass |  | Serperior (Grass), Scolipede (Bug/Poison), Excadrill (Ground/Steel), Scrafty (Dark/Fighting) |
| 90 | Sabrina (Kanto) | En el Gimnasio de Nossdeep City | Abra Radiante |  | Espeon (Psychic), Mr. Mime (Psychic/Fairy), Slowbro (Water/Psychic), Jynx (Ice/Psychic), Hypno (Psychic) |
| 91 | Selene (Alola) | In Pacifidlog Town | Mewnium Z y N-Lunarizer |  | Decidueye (Grass/Ghost), Salazzle (Poison/Fire), Mew (Psychic), Wishiwashi (Water) |
| 92 | Sera (Hisui) | In Meteor Falls subiendo la Cascada | Lilligant (Hisui) Radiante |  | Mesprit (Psychic), Bronzong (Steel/Psychic), Basculegion (Water/Ghost), Lilligant (Grass), Wyrdeer (Normal/Psychic), Purugly (Normal) |
| 93 | Serena (Kalos) | En la Liga Pokemon | Neceser (Cosplays de Pikachu) | Reward updated in 8.0. | Delphox (Fire/Psychic), Alcremie (Fairy), Sylveon (Fairy), Cresselia (Psychic), Pangoro (Fighting/Dark) |
| 94 | Silver (Johto) | In Littleroot City, fuera del laboratorio del Profesor Birch | Gengarite | New reward: Totodile level 5 Radiant Shiny with Feraligatnite | Feraligatr (Water), Alakazam (Psychic), Weavile (Dark/Ice), Magnezone (Electric/Steel), Crobat (Poison/Flying) |
| 95 | Silvina (Hoenn) | In Seafloor Cavern, debes bucear por la Route 128 | Sharpedo Radiante |  | Walrein (Ice/Water), Muk (Poison), Ludicolo (Water/Grass), Crawdaunt (Water/Dark), Mightyena (Dark) |
| 96 | Sonia (Galar) | En la Zona Safari | Cufant Radiante |  | Tsareena (Grass), Boltund (Electric), Zapdos (Electric/Flying), Corviknight (Flying/Steel), Dubwool (Normal) |
| 97 | Steven (Hoenn) | En una de las cuevas de Meteor Falls | Steelixite | New reward: Beldum level 5 Radiant Shiny with Metagrossite | Aerodactyl (Rock/Flying), Steelix (Steel/Ground), Aggron (Steel/Rock), Tyranitar (Rock/Dark), Lucario (Fighting/Steel) |
| 98 | Tierno (Kalos) | En la costa de Lilicove City | Lotad Radiante |  | Politoed (Water), Ludicolo (Water/Grass), Quaquaval (Water/Fighting), Hitmontop (Fighting) |
| 99 | Trio Sombrio | In Shoal Cave, esta en la Route 125 | Absol Radiante con Absolita |  | Accelgor (Bug), Kingambit (Dark/Steel), Zoroark (Dark), Shedinja (Bug/Ghost) |
| 100 | Tristana (Hoenn) | En la cima de Sky Pilar, por la Route 131 | Bagon Radiante Shiny |  | Noivern (Flying/Dragon), Salamence (Dragon/Flying), Tyrantrum (Rock/Dragon), Goodra (Dragon) |
| 101 | Turo (Paldea) | In Mirage Island, por la Route 130 | Iron threads Radiante |  | Iron Bundle (Ice/Water), Iron Moth (Fire/Poison), Iron Valiant (Fairy/Fighting), Iron Hands (Fighting/Electric), Miraidon (Electric/Dragon) |
| 102 | Venus (Sinnoh) | In Cave of Origin, situado en Sootopolis City | Purugly Radiante |  | Mesprit (Psychic), Bronzong (Steel/Psychic), Electivire (Electric), Yanmega (Bug/Flying), Crobat (Poison/Flying), Purugly (Normal) |
| 103 | Victor (Galar) | Fuera del Battle Dome, en Battle Frontier | Rusted Sword y Rusted Shield |  | Cinderace (Fire), Dracovish (Water/Dragon), Grimmsnarl (Dark/Fairy), Toxtricity (Electric/Poison), Corviknight (Flying/Steel), Sirfetch'd (Fighting) |
| 104 | Wally (Hoenn) | En la salida de la cueva Victory Road | Las gracias por papearlo |  | Roserade (Grass/Poison), Azumarill (Water/Fairy), Garchomp (Dragon/Ground), Magnezone (Electric/Steel), Talonflame (Fire/Flying) |
| 105 | Zarala (Alola) | In Mt. Pyre | Mimikyu Radiante |  | Mimikyu (Ghost/Fairy), Drifblim (Ghost/Flying), Palossand (Ghost/Ground), Froslass (Ice/Ghost), Dhelmise (Ghost/Grass) |

### 1.3 `trainers_full` Summary, Gym Leaders, Elite Four & Champions (`dexnav_database.db`)

- **Total entries in `trainers_full`**: 1199 (`is_special = 1`: 252, standard trainers: 947)

#### Class Distribution (`is_special = 1`)

| Class Name | Count |
|---|---|
| TRAINER | 156 |
| LEADER | 48 |
| SCHOOL KID | 15 |
| ELITE FOUR | 10 |
| MAGMA LEADER | 4 |
| MAGMA ADMIN | 3 |
| AQUA ADMIN | 3 |
| HIKER | 2 |
| CHAMPION | 2 |
| AQUA LEADER | 2 |
| SALON MAIDEN | 1 |
| PYRAMID KING | 1 |
| PIKE QUEEN | 1 |
| PALACE MAVEN | 1 |
| FACTORY HEAD | 1 |
| DOME ACE | 1 |
| ARENA TYCOON | 1 |

#### Major Bosses in `trainers_full` (Gym Leaders, Elite Four, Champions, Evil Team Leaders/Admins & Frontier Brains)

| Trainer ID | Name | Class | Party Size | Max Lv | Mega? | Region | Location | Party |
|---|---|---|---|---|---|---|---|---|
| 30 | MATT | AQUA ADMIN | 2 | 31 | No | Johto | AQUA HIDEOUT | Croagunk Lv.31, Clobbopus Lv.28 |
| 32 | SHELLY | AQUA ADMIN | 2 | 37 | No | Hoenn | ROUTE 119 | Grapploct Lv.37, Crabominable Lv.37 |
| 33 | SHELLY | AQUA ADMIN | 2 | 41 | No | Hoenn | SEAFLOOR CAVERN | Mightyena Lv.41, Muk Lv.41 |
| 34 | ARCHIE | AQUA LEADER | 4 | 31 | No | Special | Special / Unplaced Event | Shuppet Lv.31, Cherubi Lv.14, Budew Lv.14, Bounsweet Lv.14 |
| 863 | ARCHIE | AQUA LEADER | 6 | 80 | No | Hoenn | SEAFLOOR CAVERN | Persian Lv.80, Dugtrio Lv.80, Nidoking Lv.80, Nidoqueen Lv.80, Rhyperior Lv.80, Mewtwo Lv.80 |
| 808 | GRETA | ARENA TYCOON | 1 | 5 | No | Special | Special / Unplaced Event | Beldum Lv.5 |
| 335 | WALLACE | CHAMPION | 6 | 15 | No | Special | Special / Unplaced Event | Poliwag Lv.15, Wooper Lv.15, Remoraid Lv.15, Magikarp Lv.5, Feebas Lv.6, Wishiwashi Lv.7 |
| 973 | WALLACE | CHAMPION | 6 | 0 | No | Special | Special / Unplaced Event |  |
| 806 | TUCKER | DOME ACE | 1 | 5 | No | Special | Special / Unplaced Event | Beldum Lv.5 |
| 261 | SIDNEY | ELITE FOUR | 6 | 51 | No | Special | Special / Unplaced Event | Mimikyu Lv.48, Annihilape Lv.48, Aegislash Lv.49, Zoroark Lv.50, Gengar Lv.49, Chandelure Lv.51 |
| 262 | PHOEBE | ELITE FOUR | 6 | 53 | No | Special | Special / Unplaced Event | Ninetales Lv.50, Cloyster Lv.50, Iron Bundle Lv.50, Mamoswine Lv.52, Weavile Lv.52, Froslass Lv.53 |
| 263 | GLACIA | ELITE FOUR | 6 | 55 | No | Kanto | ROCKET HIDEOUT | Dragonite Lv.52, Salamence Lv.52, Hydreigon Lv.54, Dragapult Lv.53, Baxcalibur Lv.53, Garchomp Lv.55 |
| 264 | DRAKE | ELITE FOUR | 6 | 19 | No | Special | Special / Unplaced Event | Geodude Lv.12, Glimmet Lv.12, Aerodactyl Lv.15, Scraggy Lv.16, Flamigo Lv.16, Lucario Lv.19 |
| 969 | SIDNEY | ELITE FOUR | 6 | 51 | Yes | Special | Special / Unplaced Event | Marshadow Lv.48, Giratina Lv.48, Golurk Lv.49, Chandelure Lv.50, Calyrex Lv.49, Necrozma Lv.51 |
| 970 | PHOEBE | ELITE FOUR | 6 | 53 | Yes | Special | Special / Unplaced Event | Chien-Pao Lv.50, Froslass Lv.50, Iron Bundle Lv.50, Calyrex Lv.52, Kyurem Lv.52, Kyurem Lv.53 |
| 971 | GLACIA | ELITE FOUR | 6 | 55 | Yes | Special | Special / Unplaced Event | Garchomp Lv.52, Baxcalibur Lv.52, Rayquaza Lv.54, Necrozma Lv.53, Eternatus Lv.53, Zygarde Lv.55 |
| 972 | DRAKE | ELITE FOUR | 6 | 58 | Yes | Special | Special / Unplaced Event | Kyogre Lv.57, Palkia Lv.56, Volcanion Lv.55, Starmie Lv.56, Greninja Lv.56, Arceus Lv.58 |
| 809 | NOLAND | FACTORY HEAD | 1 | 5 | No | Special | Special / Unplaced Event | Beldum Lv.5 |
| 265 | ROXANNE | LEADER | 3 | 19 | No | Hoenn | RUSTBORO CITY | Scraggy Lv.16, Flamigo Lv.16, Lucario Lv.19 |
| 266 | BRAWLY | LEADER | 3 | 22 | No | Special | Special / Unplaced Event | Manectric Lv.20, Kilowattrel Lv.20, Rotom Lv.22 |
| 267 | WATTSON | LEADER | 4 | 29 | No | Special | Special / Unplaced Event | Torkoal Lv.24, Pignite Lv.24, Houndoom Lv.26, Scovillain Lv.29 |
| 268 | FLANNERY | LEADER | 4 | 31 | No | Special | Special / Unplaced Event | Staraptor Lv.27, Maushold Lv.27, Obstagoon Lv.29, Kangaskhan Lv.31 |
| 269 | NORMAN | LEADER | 4 | 31 | No | Hoenn | PETALBURG CITY | Bombirdier Lv.29, Togekiss Lv.29, Gliscor Lv.30, Corviknight Lv.31 |
| 270 | WINONA | LEADER | 5 | 42 | No | Special | Special / Unplaced Event | Espathra Lv.41, Indeedee Lv.41, Gardevoir Lv.42, Alakazam Lv.42, Golisopod Lv.41 |
| 271 | TATELIZA | LEADER | 4 | 43 | No | Special | Special / Unplaced Event | Golisopod Lv.41, Gastrodon Lv.41, Pelipper Lv.43, Quaquaval Lv.43 |
| 272 | JUAN | LEADER | 5 | 17 | No | Special | Special / Unplaced Event | Togepi Lv.9, Snubbull Lv.17, Mime Jr. Lv.15, Cottonee Lv.15, Azurill Lv.15 |
| 770 | ROXANNE | LEADER | 6 | 70 | No | Special | Special / Unplaced Event | Tyranitar Lv.65, Cradily Lv.66, Carracosta Lv.67, Nihilego Lv.68, Terrakion Lv.69, Aerodactyl Lv.70 |
| 771 | ROXANNE | LEADER | 6 | 80 | No | Special | Special / Unplaced Event | Tyranitar Lv.75, Cradily Lv.76, Carracosta Lv.77, Nihilego Lv.78, Terrakion Lv.79, Aerodactyl Lv.80 |
| 772 | ROXANNE | LEADER | 6 | 90 | No | Special | Special / Unplaced Event | Tyranitar Lv.85, Cradily Lv.86, Carracosta Lv.87, Nihilego Lv.88, Terrakion Lv.89, Aerodactyl Lv.90 |
| 773 | ROXANNE | LEADER | 6 | 60 | No | Special | Special / Unplaced Event | Scrafty Lv.55, Hawlucha Lv.56, Infernape Lv.57, Kommo-o Lv.58, Keldeo Lv.59, Lucario Lv.60 |
| 774 | BRAWLY | LEADER | 6 | 70 | No | Special | Special / Unplaced Event | Scrafty Lv.65, Hawlucha Lv.66, Infernape Lv.67, Kommo-o Lv.68, Keldeo Lv.69, Lucario Lv.70 |
| 775 | BRAWLY | LEADER | 6 | 80 | No | Special | Special / Unplaced Event | Scrafty Lv.75, Hawlucha Lv.76, Infernape Lv.77, Kommo-o Lv.78, Keldeo Lv.79, Lucario Lv.80 |
| 776 | BRAWLY | LEADER | 6 | 90 | No | Special | Special / Unplaced Event | Scrafty Lv.85, Hawlucha Lv.86, Infernape Lv.87, Kommo-o Lv.88, Keldeo Lv.89, Lucario Lv.90 |
| 777 | BRAWLY | LEADER | 6 | 60 | No | Special | Special / Unplaced Event | Tapu Koko Lv.55, Raichu Lv.56, Magnezone Lv.57, Rotom Lv.58, Zapdos Lv.59, Manectric Lv.60 |
| 778 | WATTSON | LEADER | 6 | 70 | No | Special | Special / Unplaced Event | Tapu Koko Lv.65, Raichu Lv.66, Magnezone Lv.67, Rotom Lv.68, Zapdos Lv.69, Manectric Lv.70 |
| 779 | WATTSON | LEADER | 6 | 80 | No | Special | Special / Unplaced Event | Tapu Koko Lv.75, Raichu Lv.76, Magnezone Lv.77, Rotom Lv.78, Zapdos Lv.79, Manectric Lv.80 |
| 780 | WATTSON | LEADER | 6 | 90 | No | Special | Special / Unplaced Event | Tapu Koko Lv.85, Raichu Lv.86, Magnezone Lv.87, Rotom Lv.88, Zapdos Lv.89, Manectric Lv.90 |
| 781 | WATTSON | LEADER | 6 | 60 | No | Special | Special / Unplaced Event | Torkoal Lv.55, Darmanitan Lv.56, Blaziken Lv.57, Volcarona Lv.58, Heatran Lv.59, Charizard Lv.60 |
| 782 | FLANNERY | LEADER | 6 | 70 | No | Special | Special / Unplaced Event | Torkoal Lv.65, Darmanitan Lv.66, Blaziken Lv.67, Volcarona Lv.68, Heatran Lv.69, Charizard Lv.70 |
| 783 | FLANNERY | LEADER | 6 | 80 | No | Special | Special / Unplaced Event | Torkoal Lv.75, Darmanitan Lv.76, Blaziken Lv.77, Volcarona Lv.78, Heatran Lv.79, Charizard Lv.80 |
| 784 | FLANNERY | LEADER | 6 | 90 | No | Special | Special / Unplaced Event | Torkoal Lv.85, Darmanitan Lv.86, Blaziken Lv.87, Volcarona Lv.88, Heatran Lv.89, Charizard Lv.90 |
| 785 | FLANNERY | LEADER | 6 | 60 | No | Special | Special / Unplaced Event | Staraptor Lv.55, Obstagoon Lv.56, Diggersby Lv.57, Snorlax Lv.58, Meloetta Lv.59, Kangaskhan Lv.60 |
| 786 | NORMAN | LEADER | 6 | 70 | No | Special | Special / Unplaced Event | Staraptor Lv.65, Obstagoon Lv.66, Diggersby Lv.67, Snorlax Lv.68, Meloetta Lv.69, Kangaskhan Lv.70 |
| 787 | NORMAN | LEADER | 6 | 80 | No | Special | Special / Unplaced Event | Staraptor Lv.75, Obstagoon Lv.76, Diggersby Lv.77, Snorlax Lv.78, Meloetta Lv.79, Kangaskhan Lv.80 |
| 788 | NORMAN | LEADER | 6 | 90 | No | Special | Special / Unplaced Event | Staraptor Lv.85, Obstagoon Lv.86, Diggersby Lv.87, Snorlax Lv.88, Meloetta Lv.89, Kangaskhan Lv.90 |
| 789 | NORMAN | LEADER | 6 | 60 | No | Special | Special / Unplaced Event | Talonflame Lv.55, Togekiss Lv.56, Gliscor Lv.57, Celesteela Lv.58, Thundurus Lv.59, Pinsir Lv.60 |
| 790 | WINONA | LEADER | 6 | 70 | No | Special | Special / Unplaced Event | Talonflame Lv.65, Togekiss Lv.66, Gliscor Lv.67, Celesteela Lv.68, Thundurus Lv.69, Pinsir Lv.70 |
| 791 | WINONA | LEADER | 6 | 80 | No | Special | Special / Unplaced Event | Talonflame Lv.75, Togekiss Lv.76, Gliscor Lv.77, Celesteela Lv.78, Thundurus Lv.79, Pinsir Lv.80 |
| 792 | WINONA | LEADER | 6 | 90 | No | Special | Special / Unplaced Event | Talonflame Lv.85, Togekiss Lv.86, Gliscor Lv.87, Celesteela Lv.88, Thundurus Lv.89, Pinsir Lv.90 |
| 793 | WINONA | LEADER | 6 | 60 | Yes | Special | Special / Unplaced Event | Malamar Lv.56, Victini Lv.56, Hatterene Lv.58, Metagross Lv.58, Latias Lv.60, Latios Lv.60 |
| 794 | TATELIZA | LEADER | 6 | 70 | Yes | Special | Special / Unplaced Event | Malamar Lv.66, Victini Lv.66, Hatterene Lv.68, Metagross Lv.68, Latias Lv.70, Latios Lv.70 |
| 795 | TATELIZA | LEADER | 6 | 80 | Yes | Special | Special / Unplaced Event | Malamar Lv.76, Victini Lv.76, Hatterene Lv.78, Metagross Lv.78, Latias Lv.80, Latios Lv.80 |
| 796 | TATELIZA | LEADER | 6 | 90 | Yes | Special | Special / Unplaced Event | Malamar Lv.86, Victini Lv.86, Hatterene Lv.88, Metagross Lv.88, Latias Lv.90, Latios Lv.90 |
| 797 | TATELIZA | LEADER | 6 | 60 | No | Special | Special / Unplaced Event | Kyogre Lv.55, Qwilfish Lv.56, Seismitoad Lv.57, Kingdra Lv.58, Greninja Lv.59, Gyarados Lv.60 |
| 798 | JUAN | LEADER | 6 | 70 | No | Special | Special / Unplaced Event | Kyogre Lv.65, Qwilfish Lv.66, Seismitoad Lv.67, Kingdra Lv.68, Greninja Lv.69, Gyarados Lv.70 |
| 799 | JUAN | LEADER | 6 | 80 | No | Special | Special / Unplaced Event | Kyogre Lv.75, Qwilfish Lv.76, Seismitoad Lv.77, Kingdra Lv.78, Greninja Lv.79, Gyarados Lv.80 |
| 800 | JUAN | LEADER | 6 | 90 | No | Special | Special / Unplaced Event | Kyogre Lv.85, Qwilfish Lv.86, Seismitoad Lv.87, Kingdra Lv.88, Greninja Lv.89, Gyarados Lv.90 |
| 801 | JUAN | LEADER | 5 | 98 | No | Special | Special / Unplaced Event | Illumise Lv.17, Pineco Lv.98, Volbeat Lv.17, Koffing Lv.98, Tropius Lv.30 |
| 961 | ROXANNE | LEADER | 6 | 19 | No | Special | Special / Unplaced Event | Scraggy Lv.16, Sneasel Lv.17, Pignite Lv.17, Hawlucha Lv.18, Iron Hands Lv.18, Lucario Lv.19 |
| 962 | BRAWLY | LEADER | 6 | 24 | Yes | Special | Special / Unplaced Event | Eelektross Lv.20, Kilowattrel Lv.21, Electrode Lv.22, Rotom Lv.23, Sandy Shocks Lv.23, Manectric Lv.24 |
| 963 | WATTSON | LEADER | 6 | 29 | Yes | Special | Special / Unplaced Event | Torkoal Lv.24, Scovillain Lv.25, Blaziken Lv.26, Charizard Lv.27, Iron Moth Lv.28, Houndoom Lv.29 |
| 964 | FLANNERY | LEADER | 6 | 31 | Yes | Special | Special / Unplaced Event | Audino Lv.27, Maushold Lv.28, Ursaluna Lv.28, Slaking Lv.29, Kangaskhan Lv.29, Staraptor Lv.31 |
| 965 | NORMAN | LEADER | 6 | 33 | Yes | Special | Special / Unplaced Event | Talonflame Lv.29, Hawlucha Lv.30, Iron Jugulis Lv.30, Celesteela Lv.31, Landorus Lv.32, Altaria Lv.33 |
| 966 | WINONA | LEADER | 6 | 42 | Yes | Special | Special / Unplaced Event | Espathra Lv.41, Meowstic Lv.41, Gardevoir Lv.42, Alakazam Lv.42, Solgaleo Lv.42, Lunala Lv.42 |
| 967 | TATELIZA | LEADER | 6 | 46 | Yes | Special | Special / Unplaced Event | Kyogre Lv.41, Greninja Lv.42, Palafin Lv.43, Kingdra Lv.45, Ogerpon Lv.45, Swampert Lv.46 |
| 968 | JUAN | LEADER | 6 | 49 | Yes | Special | Special / Unplaced Event | Darkrai Lv.48, Urshifu Lv.46, Absol Lv.46, Ting-Lu Lv.48, Chi-Yu Lv.46, Yveltal Lv.49 |
| 514 | TABITHA | MAGMA ADMIN | 3 | 29 | No | Special | Special / Unplaced Event | Dunsparce Lv.26, Porygon2 Lv.26, Dunsparce Lv.29 |
| 597 | TABITHA | MAGMA ADMIN | 4 | 33 | No | Hoenn | MT. CHIMNEY | Vibrava Lv.33, Fraxure Lv.33, Slugma Lv.13, Mudkip Lv.15 |
| 732 | TABITHA | MAGMA ADMIN | 2 | 33 | No | Johto | MAGMA HIDEOUT | Pawniard Lv.33, Krokorok Lv.33 |
| 601 | MAXIE | MAGMA LEADER | 3 | 25 | No | Special | Special / Unplaced Event | Mightyena Lv.24, Golbat Lv.24, Camerupt Lv.25 |
| 602 | MAXIE | MAGMA LEADER | 3 | 6 | No | Special | Special / Unplaced Event | Wooloo Lv.4, Cherubi Lv.4, Bounsweet Lv.6 |
| 734 | MAXIE | MAGMA LEADER | 3 | 25 | No | Special | Special / Unplaced Event | Kabuto Lv.15, Omanyte Lv.15, Stonjourner Lv.25 |
| 862 | MAXIE | MAGMA LEADER | 6 | 80 | No | Johto | MAGMA HIDEOUT | Mightyena Lv.80, Crobat Lv.80, Muk Lv.80, Drednaw Lv.80, Sharpedo Lv.80, Kyogre Lv.80 |
| 807 | SPENSER | PALACE MAVEN | 1 | 5 | No | Special | Special / Unplaced Event | Beldum Lv.5 |
| 810 | LUCY | PIKE QUEEN | 1 | 10 | Yes | Special | Special / Unplaced Event | Nidoqueen Lv.10 |
| 811 | BRANDON | PYRAMID KING | 1 | 31 | No | Special | Special / Unplaced Event | Stonjourner Lv.31 |
| 805 | ANABEL | SALON MAIDEN | 1 | 5 | No | Special | Special / Unplaced Event | Beldum Lv.5 |

### 1.4 Static & Boss Pokémon Summary (`boss_pokemon` — 128 entries)

See [REVERSE_ENGINEERING.md](../REVERSE_ENGINEERING.md) for full ROM special flags and coordinates.

| Kind | Region | Count |
|---|---|---|
| special_01ee | Hoenn | 87 |
| static_wild | Hoenn | 23 |
| special_01ee | Johto | 11 |
| static_wild | Johto | 4 |
| static_wild | Kanto | 3 |

---

## 2. All Items & How to Obtain Them

- **Total items in `dexnav_database.db` (`items` table)**: 938

### 2.1 Mechanic Key Items & Core Unlockables

#### Mega Evolution — How to get the Mega Ring, Mega Stones & Mega Evolve

**How do I get the Mega Ring?**
A: When you start your game in Quetzal for the first time, the Mega Ring item will appear in your backpack.

**How do I get Mega Stones in Quetzal?**
A: There are 2 ways to get Mega Stones in Quetzal.
1. In version current they can be obtained if you do a search chain with the DexNav for the Pokémon you want its Mega Stone in its first stage.
2. This is also achieved if you defeat Legendary Trainers ( once defeated you can go to SlaterPort City to buy that Mega Stone obtained.
(They are currently also available for purchase in the main story)
(Note: To purchase the Mega Stones of legendary Pokémon, you must first capture them.)

**How do I Mega Evolve my Pokemon?**
A: To Mega Evolve your Pokemon you have to follow these steps:
1. Make sure that your Pokémon that you are going to Mega Evolve has its corresponding Mega Stone equipped.
2. Once this is done, when fighting, press start and then a movement you have so that your Pokémon can Mega Evolve.
3. Ready your pokemon will be Mega Evolved ✅ .

**📝 How to use permanent Mega Evolutions!?**
How do I get a permanent Mega Evolution?
A:
1. First, go to Options, then to Options+, and go to the Miscellaneous section. Activate the "Mega" option and save it. Once you've done this, you must have the Mega Stone of the Pokémon whose Mega Evolution you want. Select "Use" on your Pokémon, and you're done.
(Note 1: You can select "Use" again to remove its Mega Evolution.)
(Note 2: For Mega Rayquaza, it must have "Ascent Draco" and select "Mega" in its party.)

**Mega Evolution**
2. Searching for and defeating Mega Evolutions using a team composed of the Pokémon with its Mega Stone at the top, and the rest being Pokémon from its evolutionary line, and going to catch them in Artisan Cave, located below Battle Frontier.
(Note: Regional forms, etc., also count.)
(Clarification: You must have previously defeated the Pokémon League in the main story and obtained the "Wailmer Pail" which is given to you at "Pretty Petal flower shop")

**Mega Evolution**
1. Mega Venusaur: Route 123
Requirement: 1 Venusaur + its Mega Stone (first in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
2. Mega Charizard X and Y: Jagged Pass
Requirement: 1 Charizard + its Mega Stone (X or Y) (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
3. Mega Blastoise: Route 103
Requirement: 1 Blastoise + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
4. Mega Beedrill: Route 101
Requirements: 1 Beedrill + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
5. Mega Pidgeot: Route 101
Requirements: 1 Pidgeot + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
6. Mega Raichu X and Y: New Mauville
Requirement: 1 Raichu + its Mega Stone (X or Y) (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
7. Mega Clefable: Route 115 using Surf from above Rustboro City.
Requirements: 1 Clefable + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
8. Mega Alakazam: Victory Road.
Requirement: 1 Alakazam + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
9. Mega Victreebel: Route 121
Requirement: 1 Victreebel + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
10. Mega Slowbro: Mirage Island
Requirement: 1 Slowbro + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
11. Mega Gengar: Mt. Pyre (Inside Floor 1)
Requirement: 1 Gengar + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
12. Mega Kangaskhan: Safari Zone
Requirement: 1 Kangaskhan + its Mega Stone (First in the party) and the rest Kangaskhan or Pokémon of the type that the Mega in question has.

**Mega Evolution**
13. Mega Starmie: Route 103
Requirement: 1 Starmie + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
14. Mega Pinsir: Petalburg Woods
Requirement: 1 Pinsir + its Mega Stone (First in the party) and the rest Pinsir or Pokémon of the type that the Mega in question has.

**Mega Evolution**
15. Mega Gyarados: Route 128 in the Seafloor Cavern.
Requirement: 1 Gyarados + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
16. Mega Aerodactyl: Route 111, top floor of Mirage Tower.
Requirement: 1 Aerodactyl + its Mega Stone (first in the party) and the rest Aerodactyl or Pokémon of the type that the Mega in question has.

**Mega Evolution**
17. Mega Dragonite: Meteor Falls, top floor.
Requirement: 1 Dragonite + its Mega Stone (first in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
18. Mega Mewtwo X and Y: Route 114 Fossil Maniac's House/Ditto Cave
Requirement: 1 Mewtwo + its Mega Stone (X or Y) (First in the party) and the rest Mewtwo or Pokémon of the type that the Mega in question has.

**Mega Evolution**
19. Mega Meganium: Route 115 using Surf from above Rustboro City.
Requirements: 1 Meganium + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
20. Mega Feraligatr: Meteor Falls using Surf and Waterfall near the bridge.
Requirements: 1 Feraligatr + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
21. Mega Ampharos: Route 110 near the bike path.
Requirements: 1 Ampharos + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
22. Mega Steelix: Rusturf Tunnel in Verdanturf Town.
Requirements: 1 Steelix + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
23. Mega Scizor: Petalburg Woods via Route 104
Requirements: 1 Scizor + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
24. Mega Heracross: Petalburg Woods via Route 104
Requirements: 1 Heracross + its Mega Stone (First in the party) and the rest Heracross or Pokémon of the type that the Mega in question has.

**Mega Evolution**
25. Mega Skarmory: Route 113.
Requirements: 1 Skarmory + its Mega Stone (First in the party) and the rest Skarmory or Pokémon of the type that the Mega in question has.

**Mega Evolution**
26. Mega Houndoom: Route 112.
Requirements: 1 Houndoom + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
27. Mega Tyranitar: Route 111.
Requirements: 1 Tyranitar + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
28. Mega Sceptile: Routa 119.
Requisitos: 1 Sceptile + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
29. Mega Blaziken: Fire Path via Route 112.
Requirements: 1 Blaziken + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
30. Mega Swampert: Route 118.
Requirements: 1 Swampert + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
31. Mega Gardevoir: Route 102.
Requirements: 1 Gardevoir + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
32. Mega Sableye: Route 106, Granite Cave, going down and using the race bike.
Requirements: 1 Sableye + its Mega Stone (first in the party) and the rest Sableye or Pokémon of the type that the Mega in question has.

**Mega Evolution**
33. Mega Mawile: Route 106, Granite Cave, down the stairs.
Requirements: 1 Mawile + its Mega Stone (first in the party) and the rest Mawile or Pokémon of the type that the Mega in question has.

**Mega Evolution**
34. Mega Aggron: Route 106 Granite Cave.
Requirements: 1 Aggron + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
35. Mega Medicham: Victory Road.
Requirement: 1 Medicham + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
36. Mega Manectric: Route 110
Requirement: 1 Manectric + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
37. Mega Sharpedo: Route 128 Seafloor Cavern.
Requirement: 1 Sharpedo + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
38. Mega Camerupt: via Jagged Pass inside Magma Lair.
Requirement: 1 Camerupt + its Mega Stone (first in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
39. Mega Altaria: Route 123
Requirement: 1 Altaria + its Mega Stone (first in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
40. Mega Banette: Mt. Pyre (Inside Floor 3)
Requirement: 1 Banette + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
41. Mega Chimecho: Mt. Pyre (Floor 1 outside)
Requirement: 1 Chimecho + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
42. Mega Absol: Route 120
Requirement: 1 Absol + its Mega Stone (First in the party) and the rest Absol or Pokémon of the type that the Mega in question has.

**Mega Evolution**
43. Mega Absol Z: Mt. Pyre (Last floor outside)
Requirement: 1 Absol + its Mega Stone Z (First in the team) and the rest Absol or Pokémon of the type that the Mega in question has.

**Mega Evolution**
44. Mega Glalie: Route 125 in Shoal Cave.
Requirement: 1 Glalie + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
45. Mega Salamence: Route 114 at Meteor Falls.
Requirement: 1 Salamence + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
46. Mega Metagross: Route 106 Granite Cave.
Requirement: 1 Metagross + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
47. Mega Latias: Route 104.
Requirement: 1 Latias + its Mega Stone (First in the party) and the rest Latias or Pokémon of the type that the Mega in question has.

**Mega Evolution**
48. Mega Latios: Route 104.
Requirement: 1 Latios + its Mega Stone (First in the party) and the rest Latios or Pokémon of the type that the Mega in question has.

**Mega Evolution**
49. Primal Kyogre: Route 128 Seafloor Cavern.
Requirement: 1 Kyogre + Blue Orb (First in the party) and the rest Kyogre or Pokémon of the type that has the form in question.

**Mega Evolution**
50. Primal Groudon: via Jagged Pass inside Magma Lair.
Requirement: 1 Groudon + Red Orb (first in the party) and the rest Groudon or Pokémon of the type that has the form in question.

**Mega Evolution**
51. Mega Rayquaza: Sky Pillar (second to last floor from the top).
Requirement: 1 Rayquaza + Ascent Draco (first in the party) and the rest Rayquaza or Pokémon of the type that the Mega in question has.

**Mega Evolution**
52. Mega Staraptor: Route 103.
Requirement: 1 Staraptor + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
53. Mega Lopunny: Route 116.
Requirement: 1 Lopunny + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
54. Mega Garchomp: Route 111.
Requirement: 1 Garchomp + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
55. Mega Garchomp Z: Route 118.
Requirements: 1 Garchomp + its Mega Stone Z (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
56. Mega Lucario: Route 114.
Requirement: 1 Lucario + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
57. Mega Lucario Z: Route 114.
Requirement: 1 Lucario + its Mega Stone Z (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
58. Mega Abomasnow: Route 113.
Requirement: 1 Abomasnow + its Mega Stone (First in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
59. Mega Gallade: Route 102
Requirement: 1 Gallade + its a Mega stone (first in the party) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
60. Mega Froslass: Route 125 in Shoal Cave.
Requirement: 1 Froslass + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
61. Mega Heatran: via Jagged Pass inside Magma Lair.
Requirement: 1 Heatran + its a Mega stone (first in the party) and the rest Heatran or Pokémon of the type that the Mega in question has.

**Mega Evolution**
62. Mega Darkrai: Mt. Pyre (Top floor inside)
Requirement: 1 Darkrai + its Mega Stone (First in the team) and the rest Darkrai or Pokémon of the type that the Mega in question has.

**Mega Evolution**
63. Mega Emboar: Fire Path via Route 112.
Requirements: 1 Emboar + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
64. Mega Excadrill: Rusturf Tunnel in Verdanturf Town.
Requirements: 1 Excadrill + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
65. Mega Audino: Route 123
Requirement: 1 Audino + its Mega Stone (first in the party) and the rest Audino or Pokémon of the type that the Mega in question has.

**Mega Evolution**
66. Mega Scolipede: Route 121.
Requirement: 1 Scolipede + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
67. Mega Scrafty: Route 102.
Requirements: 1 Scrafty + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
68. Mega Eelektross: Route 110 New Mauville.
Requirement: 1 Eelektross + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
69. Mega Chandelure: Mt. Pyre (Inside Floor 1)
Requirement: 1 Chandelure + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
70. Mega Golurk: Mt. Pyre (Inside Floor 3)
Requirement: 1 Golurk + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
71. Mega Chesnaught: Rota 119.
Requisitos: 1 Chesnaught + sua Mega Stone (primeiro da equipe) e o restante de sua linha evolutiva or Pokémon of the type that the Mega in question has.

**Mega Evolution**
72. Mega Delphox: Mt. Pyre (Floor 1 outside)
Requirement: 1 Delphox + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
73. Mega Greninja: Route 117.
Requirement: 1 Greninja + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
74. Mega Pyroar: Safari Zone
Requirement: 1 Pyroar + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
75. Mega Floette: Route 115 using Surf from above Rustboro City.
Requirements: 1 Floette + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
76. Mega Meowstic (Male and Female): Route 116.
Requirement: 1 Meowstic (Male or Female) + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
77. Mega Malamar: Route 121.
Requirement: 1 Malamar + its Mega Stone (First in the team) and the rest any of its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
78. Mega Barbaracle: Route 104.
Requirement: 1 Barbaracle + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
79. Mega Dragalge: Route 114 at Meteor Falls.
Requirement: 1 Dragalge + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
80. Mega Hawlucha: Jagged Pass
Requirement: 1 Hawlucha + its Mega Stone  (First in the team) and the rest Hawlucha or Pokémon of the type that the Mega in question has.

**Mega Evolution**
81. Mega Zygarde: Sotopolis City in the Cave of Origin.
Requirement: 1 Zygarde + its Power Construct ability + its Mega Stone (First in the party) and the rest Zygarde or Pokémon of the type that the Mega in question has.

**Mega Evolution**
82. Mega Diance: Route 106 Granite Cave.
Requirement: 1 Diance + its Mega Stone (First in the party) and the rest Diance or Pokémon of the type that the Mega in question has.

**Mega Evolution**
83. Mega Crabominable: Route 125 in Shoal Cave.
Requirement: 1 Crabominable + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
84. Mega Golisopod: Route 117.
Requirement: 1 Golisopod + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
85. Mega Drampa: Route 114 at Meteor Falls.
Requirement: 1 Drampa + its Mega Stone (First in the party) and the rest Drampa or Pokémon of the type that the Mega in question has.

**Mega Evolution**
86. Mega Magearna (Normal and Ancient): Sky Pillar.
Requirement: 1 Magearna (Normal or Ancient) + its Mega Stone (First in the party) and the rest Magearna or Pokémon of the type that the Mega in question has.

**Mega Evolution**
87. Mega Zeraora: Route 110 near the bike path.
Requirements: 1 Zeraora + its Mega Stone (First in the party) and the rest Zeraora or Pokémon of the type that the Mega in question has.

**Mega Evolution**
88. Mega Falinks: Route 114.
Requirement: 1 Falinks + its Mega Stone (First in the party) and the rest Falinks or Pokémon of the type that the Mega in question has.

**Mega Evolution**
89. Mega Scovillain: Route 112.
Requirements: 1 Scovillain + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
90. Mega Glimmora: Victory Road.
Requirement: 1 Glimmora + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

**Mega Evolution**
91. Mega Tatsugiri: Mirage Island (Route 130).
Requirement: 1 Tatsugiri (any form) + its Mega Stone (First in the party) and the rest Tatsugiri or Pokémon of the type that the Mega in question has.

**Mega Evolution**
92. Mega Baxcalibur: Route 125 in Shoal Cave.
Requirement: 1 Baxcalibur + its Mega Stone (First in the party) and the rest from its evolutionary line or Pokémon of the type that the Mega in question has.

#### Z-Moves — Z-Power Ring & where to buy Z-Crystals in Slateport City

**How do I get the Z-Power Ring?**
A: When you start your game in Quetzal for the first time, the Z-Power Ring item will appear in your backpack.

**How do I get Z Crystals?**
A: To get Z Crystals you have to go and buy them in Slateport City.

**How do I use Z-Moves?**
A: To use them you need to follow these steps:
1. Equip the Z-Crystal of the Type or movements that your pokemon has. (Recommendation: Some pokemon like Pikachu, Incineroar, Eevee etc require their signature Z-Crystals and a specific movement to perform their signature Z-Moves, an example of this is in the images.)
2. Once this is done when battling a pokemon select the movement of the Type of your Z-Crystal to activate the Z-Move and press Start then press A and voila you will have done a Z-Move!

**List of Characters that Give Out Z-Crystals:**
Pikashunium Z: Given to you by Red upon defeat.
Mewnium Z: Given to you by Selene upon defeat.
Tapunium Z: Given to you by Elio upon defeat.
Solganium Z: Can be purchased once you have captured Solgaleo and registered it in your Pokedex.
Lunalium Z: Can be purchased once you have captured Lunala and registered it in your Pokedex.
Ultranecrozium Z: Can be purchased once you have captured Solgaleo, Lunala, and Necrozma and registered it in your Pokedex.
Marshadium Z: Can be purchased once you have captured Marshadow and registered it in your Pokedex.

#### Dynamax / Gigantamax — How to unlock the Dynamax Band (Post-Game Leon & Cheat Mode)

**How do I get the Dynamax Band?**
How do I get the Dynamax Band?
A: To obtain this object there are 2 ways:
1. (Post Game) Defeating Leon (
2. When you start your game for the first time, it gives you the option of whether or not to have this object in your Key Items.

**How do I get my Pokemon to Dynamax/G-max?**
A: In SlatePort City they sell the "Giga Candy" item. Once purchased, you can use it on your Pokémon and you will get a notice that it can now make G-max (G-max: Charizard, Pikachu, Eevee, Snorlax, Cinderace, etc Dynamax: any), when fighting a pokemon you must press Start and then a movement you have so that your pokemon can Dynamax/G-max!.
(The Giga Candy can remove the G-max factor if you use it again.)

#### Terastallization — Tera Orb, Tera Shards in Slateport/Port City & changing Tera Types

**How do I get the Tera Orb?**
A: There are 2 ways to have the Tera Orb:
1. (Post Game) Defeating Liko (
2. When starting your game for the first time it gives you the option of whether to have the Tera Orb at the beginning of your game.

**How do I get the TeraShard?**
A: To get the TeraShard you have to go to Port City and talk to the chef there.
A2: To remove the TeraType from a Pokémon in Quetzal there is the ResetTeraShard which, as it says, leaves the Pokémon without TeraType in case you want to put G-max on your Pokémon.

**How do I use Teracrystallization on my pokemon?**
A: To make your Pokémon use Teracrystallization you must follow these steps:
1. Go to the backpack and go to the TeraShard section, once there you click on it and choose the Pokémon you want to have "X" TeraType (Example: Orgerpon Water Mask TeraType Water) and that's it.
2. Now to activate the Teracrystallization we must press Start plus a move that our Pokémon has and that's it, our Pokémon will have used the Teracrystallization!

#### Quetzal Mechanics — Automatic Fishing, Rods (Old/Good/Super) & Quetzal-exclusive features

**📝 Automatic Fishing 🎣**
Where do I get the Old Rod, Good Rod and Super Rod?
- Old Rod: Going to Dewford Town, the fisherman next to the gym gives it to you.
- Good Rod: Obtained by surfing next to Route 118 and talking to the fisherman there.
- Super Rod: Obtained in Mossdeep City by going to the house near the Space Center.

**How do I fish automatically?**
A: By following these simple steps:
1. Go to a Water Area that is in the game.
2. Once we have the reeds, we select the one we want to use.
3. Wait and voila you will have fished automatically!

**📝Being able to be a Pokemon!**
How do I become a pokemon in Quetzal?
A: In order to be a Pokemon in Quetzal, follow these steps:
1. Go to Options.
2. Then go to Player.
3. Then here you can select whether to be a human or a pokemon and that's it!

**📝 Radiant Ball and Personalization of Radiants and Shiny Radiants!.**
How do I get the Radiant Ball?
A: To get the Radiant Ball you can go to any store and buy it for 500 pokedollars.
How do I customize my Shiny Radiants and Radiants?
A: To customize your Radiant/Shiny Radiant pokemon you have to follow these steps:
1. Buy the Radiant Ball in the store.
2. Go to the bag, go to the Radiant Ball and click "Use" and select your Radiant/Shiny Radiant Pokémon so that its Pokeball transforms into the Radiant Ball. (Clarification: This does not work with normal or shiny Pokémon. )
3. Go to the data of your Radiant/Radiant Shiny pokemon in which you used the Radiant Ball and Press R or L to go forward and backward and select the color you want and that's it you will have your personalized Radiant!

**📝 Pokemon with functions in Ow!**
What pokemon have a function in Ow?
A: Here is a list of which Pokemon have a function in Ow:
1. Rotom Cut Form: If you take it first in your team, all the tall grass will turn into short grass. (There's also one on Route 119 that cuts through everything)
2. Genesect: If you take it first in the team and go to Route 111 and get into The Mirage Tower and go to the last floor above you can make all the fossils that you have caught in the game appear wild.

**Quetzal Mechanics**
3. Aerodactyl/Walking Wake/Flying Pokémon: If you play as a Pokémon and use Aerodactyl or any other Flying-type Pokémon in the Mirage Tower, the Sky Pillar, or any water area, you can cross the water with ease. (Note: To cross the water, you must first earn the corresponding badge (this is to avoid bugs).)
4. Koraidon and Miraidon: If you have Miraidon first in the team and go to Mirage Island, all the future paradoxes that you have trapped will come out and if you have Koraidon first in the team and go to the Desert Underpass that is on Route 114, they will come out all the past paradoxes that you have trapped.(This is after defeating the final leader through the main storyline.)

**Quetzal Mechanics**
5. Kangaskhan: On Route 117, if you play as Kangaskhan, all baby Pokémon will appear in the wild in the grass and water.

**Quetzal Mechanics**
6. Legendaries: Inside the cave on route 103 (Post Game) if you play as X legendary that you already have caught, only the legendary that you are wearing will appear wild.
6.1 Manaphy: In the diving area, if you have Manaphy first in the team, wild Phione will appear.

**📝 How to change my Pokémon's Poké Ball!**
How do I change my Pokémon's Poké Ball?
A: To change a Poké Ball, go to your bag, then to the Poké Ball section, tap "Use," select your Pokémon, and that's it! The Poké Ball will have changed. (Note: This doesn't work with Cherish Balls or Beast Balls.)

**📝 Customize Surf/Automatic Surf**
How do I change my Surf mount/Do I surf automatically?
A: To change Surf's mount, we must obtain the medal that unlocks the ability to use Surf. After that, in a water area while using Surf, we press L and some options will appear to customize the mount and choose whether it is shiny, radiant, or radiant shiny, and also whether we want automatic Surf.

### 2.2 All 111 Trainer Reward & Special Items (`wiki_data.json` — `Items`)

| # | Item | How to Obtain |
|---|---|---|
| 1 | Adamant Orb y Lustrous Orb | • Defeat Lucas (Sinnoh) (On the Terrace of the Lilycove City Shopping Center) |
| 2 | Abra Radiante | • Defeat Sabrina (Kanto) (En el Gimnasio de Nossdeep City) |
| 3 | Absol Radiante con Absolita | • Defeat Trio Sombrio (In Shoal Cave, is on Route 125) |
| 4 | Adamant Crystal | • Defeat Adaman (Hisui) (In Meteor Falls) |
| 5 | Ampharosite | • Defeat Lyra (Johto) (En la Route 117 al lado de la Guardería) |
| 6 | Audinita | • Defeat Nurse Joy (On Route 111, home of an old lady who heals your Pokémon) |
| 7 | Axew Radiante | • Defeat Iris (Unova) (In Sky Pillar) |
| 8 | Bagon Radiante Shiny | • Defeat Tristana (Hoenn) (On top of Sky Pilar, along Route 131) |
| 9 | Blastoisernite | • Defeat Blue (Kanto) (Inside the ferry) |
| 10 | Blazikenite | • Defeat May (Hoenn) (En la Route 103) |
| 11 | Blue Orb | • Defeat Archie (Hoenn) (En lo mas profundo de Seafloor Cavern) |
| 12 | Bounsweet Radiante | • Defeat Lulú (Alola) (En la Route 123) |
| 13 | Buneary Radiante | • Defeat Lusamine (Alola) (Buceando en la Route 126) |
| 14 | Camerupt Radiante Shiny equipado con la Cemeruptnita | • Defeat Courtney (Hoenn) (Guarida Magma) |
| 15 | Charcadet Radiante | • Defeat Florian (Paldea) (On Route 110 along the bike path) • Defeat Juliana (Paldea) (On Route 110 on the bike path) |
| 16 | Clefairy Radiante | • Defeat Lillie (Alola) (In Faraway Island viajando en ferry) |
| 17 | Corsola (Galar) Radiante | • Defeat Alistair (Galar) (In Mt. Pyre) |
| 18 | Cufant Radiante | • Defeat Sonia (Galar) (En la Zona Safari) |
| 19 | DNA Splicers | • Defeat Nate (Unova) (En la cueva congelada de Shoal Cave) |
| 20 | Decidueye (Hisui) Radiante | • Defeat Rei (Hisui) (In Jagged Pass) |
| 21 | Deino Radiante Shiny | • Defeat Ghechis (En la Route 125, dentro de la Cueva Cardumen) |
| 22 | Diancite | • Defeat Geeta (Paldea) (En la escuela de Rustboro City) |
| 23 | Dos Charmanders Radiantes equipados con Charizarita X e Y | • Defeat Alan (Kalos) (In Ever Grande City, en la entrada de la Pokémon League) |
| 24 | Duraludon Radiante | • Defeat Lily (Unova) (In Sky Pillar, by Route 131) |
| 25 | Dynamax Band | • Defeat Leonel (Galar) (In Frente Batalla, fuera de la Torre Batalla) • Post-Game: Defeat Leon (or enable Cheat Mode) |
| 26 | Eevee Radiante | • Defeat Penny (Paldea) (In Battle Frontier) |
| 27 | Eevee Radiante Shiny con factor Gigamax | • Defeat Chloe (Galar) (In Lilycove City) |
| 28 | Feebas Radiante | • Defeat Cathy (Galar) (En la Route 109) |
| 29 | Floette Flor Eterna Normal | • Defeat AZ (Kalos) (In Arrecípoles, fuera de la Cueva Ancestral) |
| 30 | Garchompite | • Defeat Cynthia (Sinnoh) (Inside one of the houses on the right of Pacifidlog Town) |
| 31 | Gardevorite | • Defeat Diantha (Kalos) (En el area de concursos de Lilycove City) |
| 32 | Gastly Radiante | • Defeat Agatha (Kanto) (In MT.PYRE) |
| 33 | Gengarite | • Defeat Silver (Johto) (In Littleroot City, outside Professor Birch's laboratory) |
| 34 | Geodude (Alola) Radiante | • Defeat Chris (Alola) (Dentro de New Mauville, en la Route 110) |
| 35 | Great Tusk Radiante | • Defeat Albora (Paldea) (On Route 114, inside Fossil Maniac's house) |
| 36 | Greninja con Battle Bound | • Defeat Ash (Kanto) (En la Liga Pokémon) |
| 37 | Griseus Core | • Defeat Cyrus (Sinnoh) (In Cave of Origin) |
| 38 | Gulpin Radiante | • Defeat Cinio (Paldea) (In Rustboro City, dentro de Devon S.A) |
| 39 | Gyaradosite | • Defeat Lance (Johto) (In Meteor Falls) |
| 40 | Hattenna Radiante | • Defeat Bede (Galar) (In Battle Frontier) |
| 41 | Heracronite | • Defeat Gold (Johto) (Viajando en ferry a Navel rock (Mystic Ticket)) |
| 42 | Horsea Radiante | • Defeat Débora (Johto) (In Meteor Falls subiendo la cascada) |
| 43 | Iron threads Radiante | • Defeat Turo (Paldea) (In Mirage Island, along Route 130) |
| 44 | Larvesta Radiante | • Defeat Alder (Unova) (In Mt. Chimney) |
| 45 | Las gracias por papearlo | • Defeat Wally (Hoenn) (En la salida de la cueva Victory Road) |
| 46 | Lilligant (Hisui) Radiante | • Defeat Sera (Hisui) (In Meteor Falls subiendo la Cascada) |
| 47 | Litleo Radiante | • Defeat Lysandre (Kalos) (En la Safari Zone) |
| 48 | Looponite | • Defeat Dawn (Sinnoh) (Inside the Lilycove City contest hall) |
| 49 | Lotad Radiante | • Defeat Tierno (Kalos) (En la costa de Lilicove City) |
| 50 | Lucario Radiante | • Defeat Corelia (Kalos) (Detras de Battle Dome, situado en Battle Front) |
| 51 | Lustrous Globe y Eevee Radiante | • Defeat Nákara (Hisui) (In Meteor Falls subiendo la cascada) |
| 52 | Machamp Radiante Shiny con factor Gigamax | • Defeat Judith (Galar) (In Battle Front, dentro de Battle Arena) |
| 53 | Marowak (Alola) Radiante | • Defeat Kiawe (Alola) (In Mt. Chimney) |
| 54 | Maschiff Radiante | • Defeat Damian (Paldea) (En la Zona Zafari) |
| 55 | Mawilite | • Defeat Calem (Kalos) (En el museo de Lilicove City) |
| 56 | Medichamite y Reins Of Unity | • Defeat Gloria (Galar) (In Petalburg Woods) |
| 57 | Mega Ring | • Automatically placed in your Bag at the start of the game |
| 58 | Mega Stones | • Bought/obtained in Slateport City or unlocked via Permanent Mega trials |
| 59 | Mewnium Z y N-Lunarizer | • Defeat Selene (Alola) (In Pacifidlog Town) |
| 60 | Mewtwonite X | • Defeat Giovanni (Kanto) (En el Casino de Mauville City) |
| 61 | Mewtwonite Y | • Defeat Profesor Oak (En el Laboratorio de Littleroot City) |
| 62 | Miltank Radiante | • Defeat Blanca (Johto) (En el Gimnasio de Petalburg City) |
| 63 | Mimikyu Radiante | • Defeat Zarala (Alola) (In Mt. Pyre) |
| 64 | Misdreavus Radiante | • Defeat Morti (Johto) (In Mt. Pyre) |
| 65 | Musharna Radiante | • Defeat Bel (Unova) (En la Route 104, fuera de la Floristeria Pitiminí) |
| 66 | Neceser (Cosplays de Pikachu) | • Defeat Serena (Kalos) (En la Liga Pokemon) |
| 67 | Old Rod | • Dewford Town — Fisherman next to the Gym |
| 68 | Onix Radiante | • Defeat Brock (Kanto) (En el Gimnasio de Rustboro City) |
| 69 | Pansear, Pansage y Panpour Radiante | • Defeat Hugh (Unova) (En el teleférico de la Route 112) |
| 70 | Pawmi Radiante | • Defeat Nemona (Paldea) (In Rustboro City) |
| 71 | Pikachu Radiante | • Defeat Hau (Alola) (Next to Dewford City Gym) |
| 72 | Pikachu con Gorra (Kalos) Radiante Shiny con Pikashinium Z | • Defeat Red (Kanto) (Outside Mt.Pyre) |
| 73 | Pikachus con gorra | • Defeat Jessy & James (Kanto) (🇪🇸 The team rocket appears in one of these places randomly (after reaching the Battle Front)) |
| 74 | Pokeflauta | • Defeat Leaf (Kanto) (En la ruta 110 al lado de la senda de bicicletas) |
| 75 | Pumpkaboo Radiante | • Defeat Helena (Hoenn) (En el segundo piso de MT.PYRE) |
| 76 | Purugly Radiante | • Defeat Venus (Sinnoh) (In Cave of Origin, situado en Sootopolis City) |
| 77 | Red Orb | • Defeat Magno (Hoenn) (En lo mas profundo de Magma Hideout) |
| 78 | Relic Crown y un fosil de Unova | • Defeat Hilda (Unova) (En la Route 124) |
| 79 | Reveal Glass | • Defeat Rosa (Unova) (En la tienda de Rustboro City) |
| 80 | Rockroff Radiante | • Defeat Kukui (Alola) (En la playa de la Route 104 junto a su esposa) |
| 81 | Rotom Catalog | • Defeat Colress (Unova) (This is in Devon Corp of Rustboro City) |
| 82 | Rusted Sword y Rusted Shield | • Defeat Victor (Galar) (Outside the Battle Dome, in Battle Frontier) |
| 83 | Sablelite | • Defeat Marnie (Galar) (En el ultimo piso de MT.PYRE) |
| 84 | Sceptalite | • Defeat Brendan (Hoenn) (En el Gimnasio de Petalburg City) |
| 85 | Scizorite | • Defeat Crystal (Jotho) (En la Route 130, Isla Espejismo) |
| 86 | Sharpedo Radiante | • Defeat Silvina (Hoenn) (In Seafloor Cavern, you must dive along Route 128) |
| 87 | Slowpoke (Galar) Radiante | • Defeat Klara (Galar) (En la serpiente de Battle Frontier) |
| 88 | Sneasel Radiante | • Defeat Gladion (Alola) (En el interior de Aqua Hideout) |
| 89 | Sprigatito, Fuecoco y Quaxly Radiante | • Defeat Clavel (Paldea) (In Rustboro City, dentro de la Escuela de Entrenadores) |
| 90 | Staryu Radiante | • Defeat Misty (Kanto) (En el Gimnacio de Sootopolis City) |
| 91 | Steelixite | • Defeat Steven (Hoenn) (In one of the caves in Meteor Falls) |
| 92 | Tadbuld Radiante | • Defeat Iono (Paldea) (En la Route 111) |
| 93 | Tapunium Z y N-Solarizer | • Defeat Elio (Alola) (En la playa de la Route 109) |
| 94 | Tera Orb | • Post-Game: Defeat Liko (or enable Cheat Mode) |
| 95 | Tera Orb y StllrTeraShrd | • Defeat Liko (Paldea) (En la Route 120) |
| 96 | Tera Shards | • Talk to the Chef in Slateport / Port City |
| 97 | Treecko, Torchic y Mudkip Radiantes | • Defeat Profesor Birch (Hoenn) (En la ruta 101) |
| 98 | Typhlosion (Hisui) Radiante | • Defeat Akari (Hisui) (On Route 132 past the streams) |
| 99 | Tyranitarite | • Defeat N (Unova) (En el ultimo piso de la torre de desierto (Mirage Tower) de la Route 111) |
| 100 | Un fosil de Unova | • Defeat Hilbert (Unova) (South of the Route 111 desert) |
| 101 | Venasurite | • Defeat Green (Kanto) (In Ever Grande city) |
| 102 | Venipede Radiante | • Defeat Hiedra (Unova) (En la entrada de Rustboro City) |
| 103 | Venonat Radiante | • Defeat Janine (Kanto) (En la Route 120 disfrazada de un arbol) |
| 104 | Wimpod Radiante | • Defeat Guzman (Alola) (In the Abandoned Ship that is on Route 108) |
| 105 | Wishiwashi Radiante | • Defeat Nereida (Alola) (En la Route 125) |
| 106 | Z-Crystals | • Purchased in Slateport City |
| 107 | Z-Power Ring | • Automatically placed in your Bag at the start of the game |
| 108 | Zebstrika Radiante | • Defeat Camila (Unova) (In Lilycove City) |
| 109 | Zigzagoon (Galar) Radiante | • Defeat Nerio (Galar) (En la entrada de Rustboro City) |
| 110 | Zubat Radiante | • Defeat Koga (Kanto) (En la Route 120, disfrazado de arbol) |
| 111 | Zygarde Cube | • Defeat Clem (Kalos) (En el Gimnacio de Mauville City ) |

### 2.3 Poké Marts Extracted from ROM (74 unique mart inventories)

Extracted via `pokemart` (`0x86`) script bytecode across `gMapGroups` (`0x0893adcc`).

| Region | Map | Mart Table Ptr | Inventory |
|---|---|---|---|
| Hoenn | BATTLE FRONTIER | `0x834c8a0` | Silk Scarf, Charcoal, Mystic Water, Magnet, Miracle Seed, Never-Melt Ice, Black Belt, Poison Barb, Soft Sand, Sharp Beak, Twisted Spoon, Silver Powder, Hard Stone, Spell Tag, Dragon Fang, Black Glasses, Fairy Feather |
| Hoenn | BATTLE FRONTIER | `0x834cadc` | Flame Orb, Toxic Orb, Damp Rock, Heat Rock, Smooth Rock, Icy Rock, Electric Seed, Psychic Seed, Misty Seed, Grassy Seed, Absorb Bulb, Cell Battery, Luminous Moss, Snowball |
| Hoenn | BATTLE FRONTIER | `0x834cc2c` | Leftovers, Bright Powder, White Herb, Quick Claw, Mental Herb, Focus Band, Scope Lens, Choice Band, Choice Specs, Choice Scarf, Shell Bell, Wide Lens, Muscle Band, Wise Glasses, Expert Belt, Light Clay, Life Orb, Power Herb, Focus Sash, Zoom Lens, Metronome, Iron Ball, Lagging Tail, Destiny Knot, Black Sludge, Grip Claw, Sticky Barb, Shed Shell, Big Root |
| Hoenn | BATTLE FRONTIER | `0x834cdc8` | Eviolite, Float Stone, Rocky Helmet, Air Balloon, Red Card, Ring Target, Binding Band, Eject Button, Weakness Policy, Assault Vest, Safety Goggles, Adrenaline Orb, Terrain Extender, Protective Pads, Throat Spray, Eject Pack, Heavy-Duty Boots, Blunder Policy, Room Service, Utility Umbrella, Ability Shield, Clear Amulet, Punching Glove, Covert Cloak, Loaded Dice, Booster Energy, Mirror Herb |
| Hoenn | BATTLE FRONTIER | `0x83552e4` | Ultra Ball, Hyper Potion, Max Potion, Full Restore, Full Heal, Revive, Max Repel, Protein, Calcium, Iron, Zinc, Carbos, HP Up, Old Sea Map, Mystic Ticket, Eon Ticket, Aurora Ticket |
| Hoenn | FALLARBOR TOWN | `0x82e40e4` | Energy Powder, Remedy, Fine Remedy |
| Hoenn | FALLARBOR TOWN | `0x83d3d38` | X Speed, X Sp. Atk, X Attack, X Defense, X Sp. Def, Dire Hit, Guard Spec., X Accuracy |
| Hoenn | FALLARBOR TOWN | `0x83d3d64` | IV Up, IV Max, Exp. Candy XS, Exp. Candy S, Exp. Candy M, Exp. Candy L, Exp. Candy XL, Rare Candy, Max Candy |
| Hoenn | FALLARBOR TOWN | `0x83d3d90` | HP Up, Protein, Iron, Calcium, Zinc, Carbos, Health Mochi, Muscle Mochi, Resist Mochi, Genius Mochi, Clever Mochi, Swift Mochi, Fresh Start Mochi, Health Feather, Muscle Feather, Resist Feather, Genius Feather, Clever Feather, Swift Feather, Pomeg Berry, Kelpsy Berry, Qualot Berry, Hondew Berry, Grepa Berry, Tamato Berry |
| Hoenn | FALLARBOR TOWN | `0x83d3ddc` | Macho Brace, Power Weight, Power Bracer, Power Belt, Power Lens, Power Band, Power Anklet, Destiny Knot |
| Hoenn | FALLARBOR TOWN | `0x83d3e08` | Gender Pill, Ability Capsule, Ability Patch, Lonely Mint, Adamant Mint, Naughty Mint, Brave Mint, Bold Mint, Impish Mint, Lax Mint, Relaxed Mint, Modest Mint, Mild Mint, Rash Mint, Quiet Mint, Calm Mint, Gentle Mint, Careful Mint, Sassy Mint, Timid Mint, Hasty Mint, Jolly Mint, Naive Mint, Serious Mint |
| Hoenn | FALLARBOR TOWN | `0x83d3e54` | Water Stone, Thunder Stone, Fire Stone, Leaf Stone, Sun Stone, Moon Stone, Shiny Stone, Dusk Stone, Dawn Stone, Ice Stone, Dragon Scale, Upgrade, King's Rock, Metal Coat, Deep Sea Scale, Deep Sea Tooth, Oval Stone, Protector, Electirizer, Magmarizer, Dubious Disc, Reaper Cloth, Razor Claw, Razor Fang, Prism Scale, Whipped Dream, Sachet, Sweet Apple, Tart Apple, Syrupy Apple, Cracked Pot, Chipped Pot, Unremarkable Teacup, Masterpiece Teacup, Galarica Cuff, Galarica Wreath, Strawberry Sweet, Berry Sweet, Love Sweet, Star Sweet, Clover Sweet, Flower Sweet, Ribbon Sweet, Linking Cord, Black Augurite, Peat Block, Auspicious Armor, Malicious Armor, Leader's Crest, Gimmighoul Coin, Metal Alloy |
| Hoenn | FALLARBOR TOWN | `0x83d3ed4` | Giga Candy, Reset Tera Shard, Normal Tera Shard, Fighting Tera Shard, Flying Tera Shard, Poison Tera Shard, Ground Tera Shard, Rock Tera Shard, Bug Tera Shard, Ghost Tera Shard, Steel Tera Shard, Fire Tera Shard, Water Tera Shard, Grass Tera Shard, Electric Tera Shard, Psychic Tera Shard, Ice Tera Shard, Dragon Tera Shard, Dark Tera Shard, Fairy Tera Shard, Stellar Tera Shard |
| Hoenn | FALLARBOR TOWN | `0x83d5030` | Chilan Berry, Occa Berry, Passho Berry, Wacan Berry, Rindo Berry, Yache Berry, Chople Berry, Kebia Berry, Shuca Berry, Coba Berry, Payapa Berry, Tanga Berry, Charti Berry, Kasib Berry, Haban Berry, Colbur Berry, Babiri Berry, Roseli Berry |
| Hoenn | FALLARBOR TOWN | `0x83d50f8` | Cheri Berry, Chesto Berry, Pecha Berry, Rawst Berry, Aspear Berry, Leppa Berry, Oran Berry, Persim Berry, Lum Berry, Sitrus Berry, Figy Berry, Wiki Berry, Mago Berry, Aguav Berry, Iapapa Berry, Liechi Berry, Ganlon Berry, Salac Berry, Petaya Berry, Apicot Berry, Lansat Berry, Starf Berry, Enigma Berry, Micle Berry, Custap Berry, Jaboca Berry, Rowap Berry, Kee Berry, Maranga Berry, Gracidea |
| Hoenn | FALLARBOR TOWN | `0x83db1bc` | Normal Gem, Fire Gem, Water Gem, Electric Gem, Grass Gem, Ice Gem, Fighting Gem, Poison Gem, Ground Gem, Flying Gem, Psychic Gem, Bug Gem, Rock Gem, Ghost Gem, Dragon Gem, Dark Gem, Steel Gem, Fairy Gem |
| Hoenn | FALLARBOR TOWN | `0x83db1fc` | Blue Flute, Yellow Flute, Red Flute, Black Flute, White Flute |
| Hoenn | FALLARBOR TOWN | `0x83db278` | Meteorite, Rotom Catalog, Reveal Glass, DNA Splicers, Zygarde Cube, Prison Bottle, N-Solarizer, N-Lunarizer, Reins of Unity, Prop Case, Bond Scroll |
| Hoenn | LAVARIDGE TOWN | `0x82e40e4` | Energy Powder, Remedy, Fine Remedy |
| Hoenn | LAVARIDGE TOWN | `0x82e40f0` | Energy Powder, Energy Root, Heal Powder, Remedy, Fine Remedy, Superb Remedy |
| Hoenn | LAVARIDGE TOWN | `0x83c5bc0` | Sport Ball, Level Ball, Lure Ball, Moon Ball, Friend Ball, Love Ball, Fast Ball, Heavy Ball, Dream Ball |
| Hoenn | LILYCOVE CITY | `0x83062d8` | Poké Ball, Great Ball, Ultra Ball, Escape Rope, Full Heal, Antidote, Paralyze Heal, Burn Heal, Ice Heal, Awakening, Fluffy Tail |
| Hoenn | LILYCOVE CITY | `0x830630c` | Potion, Super Potion, Hyper Potion, Max Potion, Revive, Repel, Super Repel, Max Repel |
| Hoenn | LILYCOVE CITY | `0x83063f0` | Protein, Calcium, Iron, Zinc, Carbos, HP Up |
| Hoenn | LILYCOVE CITY | `0x8306418` | X Speed, X Sp. Atk, X Attack, X Defense, X Sp. Def, Dire Hit, Guard Spec., X Accuracy |
| Hoenn | LILYCOVE CITY | `0x8306594` | Sea Incense, Lax Incense, Odd Incense, Rock Incense, Full Incense, Wave Incense, Rose Incense, Luck Incense, Pure Incense |
| Hoenn | LILYCOVE CITY | `0x83065c4` | Gender Pill, Ability Capsule, Ability Patch, Lonely Mint, Adamant Mint, Naughty Mint, Brave Mint, Bold Mint, Impish Mint, Lax Mint, Relaxed Mint, Modest Mint, Mild Mint, Rash Mint, Quiet Mint, Calm Mint, Gentle Mint, Careful Mint, Sassy Mint, Timid Mint, Hasty Mint, Jolly Mint, Naive Mint, Serious Mint |
| Hoenn | LILYCOVE CITY | `0x8306768` | Normal Gem, Fire Gem, Water Gem, Electric Gem, Grass Gem, Ice Gem, Fighting Gem, Poison Gem, Ground Gem, Flying Gem, Psychic Gem, Bug Gem, Rock Gem, Ghost Gem, Dragon Gem, Dark Gem, Steel Gem, Fairy Gem |
| Hoenn | LILYCOVE CITY | `0x83067a8` | Sport Ball, Level Ball, Lure Ball, Moon Ball, Friend Ball, Love Ball, Fast Ball, Heavy Ball, Dream Ball |
| Hoenn | LILYCOVE CITY | `0x83067d8` | Pewter Crunchies, Rage Candy Bar, Lava Cookie, Old Gateau, Casteliacone, Lumiose Galette, Shalour Sable, Big Malasada, Jubilife Muffin, Red Nectar, Yellow Nectar, Pink Nectar, Purple Nectar, Pastry Bag |
| Hoenn | LILYCOVE CITY | `0x8306810` | Chilan Berry, Occa Berry, Passho Berry, Wacan Berry, Rindo Berry, Yache Berry, Chople Berry, Kebia Berry, Shuca Berry, Coba Berry, Payapa Berry, Tanga Berry, Charti Berry, Kasib Berry, Haban Berry, Colbur Berry, Babiri Berry, Roseli Berry |
| Hoenn | MAUVILLE CITY | `0x83df460` | Pewter Crunchies, Rage Candy Bar, Lava Cookie, Old Gateau, Casteliacone, Lumiose Galette, Shalour Sable, Big Malasada, Jubilife Muffin, Red Nectar, Yellow Nectar, Pink Nectar, Purple Nectar, Pastry Bag |
| Hoenn | ROUTE 104 | `0x8310ecc` | Cheri Berry, Chesto Berry, Pecha Berry, Rawst Berry, Aspear Berry, Leppa Berry, Oran Berry, Persim Berry, Lum Berry, Sitrus Berry, Figy Berry, Wiki Berry, Mago Berry, Aguav Berry, Iapapa Berry, Liechi Berry, Ganlon Berry, Salac Berry, Petaya Berry, Apicot Berry, Lansat Berry, Starf Berry, Enigma Berry, Micle Berry, Custap Berry, Jaboca Berry, Rowap Berry, Kee Berry, Maranga Berry, Gracidea |
| Hoenn | RUSTBORO CITY | `0x82f6f64` | Beast Ball, Douse Drive, Shock Drive, Burn Drive, Chill Drive, Fire Memory, Water Memory, Electric Memory, Grass Memory, Ice Memory, Fighting Memory, Poison Memory, Ground Memory, Flying Memory, Psychic Memory, Bug Memory, Rock Memory, Ghost Memory, Dragon Memory, Dark Memory, Steel Memory, Fairy Memory, Flame Plate, Splash Plate, Zap Plate, Meadow Plate, Icicle Plate, Fist Plate, Toxic Plate, Earth Plate, Sky Plate, Mind Plate, Insect Plate, Stone Plate, Spooky Plate, Draco Plate, Dread Plate, Iron Plate, Pixie Plate |
| Hoenn | RUSTURF TUNNEL | `0x82f6f64` | Beast Ball, Douse Drive, Shock Drive, Burn Drive, Chill Drive, Fire Memory, Water Memory, Electric Memory, Grass Memory, Ice Memory, Fighting Memory, Poison Memory, Ground Memory, Flying Memory, Psychic Memory, Bug Memory, Rock Memory, Ghost Memory, Dragon Memory, Dark Memory, Steel Memory, Fairy Memory, Flame Plate, Splash Plate, Zap Plate, Meadow Plate, Icicle Plate, Fist Plate, Toxic Plate, Earth Plate, Sky Plate, Mind Plate, Insect Plate, Stone Plate, Spooky Plate, Draco Plate, Dread Plate, Iron Plate, Pixie Plate |
| Hoenn | SEAFLOOR CAVERN | `0x9083c2c` | Full Restore, Full Restore, Grass Memory |
| Hoenn | SLATEPORT CITY | `0x82c0680` | HP Up, Protein, Iron, Calcium, Zinc, Carbos, Health Mochi, Muscle Mochi, Resist Mochi, Genius Mochi, Clever Mochi, Swift Mochi, Fresh Start Mochi, Health Feather, Muscle Feather, Resist Feather, Genius Feather, Clever Feather, Swift Feather, Pomeg Berry, Kelpsy Berry, Qualot Berry, Hondew Berry, Grepa Berry, Tamato Berry |
| Hoenn | SLATEPORT CITY | `0x82c06d0` | Macho Brace, Power Weight, Power Bracer, Power Belt, Power Lens, Power Band, Power Anklet, Destiny Knot |
| Hoenn | SLATEPORT CITY | `0x82c071c` | Giga Candy, Reset Tera Shard, Normal Tera Shard, Fighting Tera Shard, Flying Tera Shard, Poison Tera Shard, Ground Tera Shard, Rock Tera Shard, Bug Tera Shard, Ghost Tera Shard, Steel Tera Shard, Fire Tera Shard, Water Tera Shard, Grass Tera Shard, Electric Tera Shard, Psychic Tera Shard, Ice Tera Shard, Dragon Tera Shard, Dark Tera Shard, Fairy Tera Shard, Stellar Tera Shard |
| Hoenn | SLATEPORT CITY | `0x82c0798` | Gender Pill, Ability Capsule, Ability Patch, Lonely Mint, Adamant Mint, Naughty Mint, Brave Mint, Bold Mint, Impish Mint, Lax Mint, Relaxed Mint, Modest Mint, Mild Mint, Rash Mint, Quiet Mint, Calm Mint, Gentle Mint, Careful Mint, Sassy Mint, Timid Mint, Hasty Mint, Jolly Mint, Naive Mint, Serious Mint |
| Hoenn | SLATEPORT CITY | `0x82c0b18` | Water Stone, Thunder Stone, Fire Stone, Leaf Stone, Sun Stone, Moon Stone, Shiny Stone, Dusk Stone, Dawn Stone, Ice Stone, Dragon Scale, Upgrade, King's Rock, Metal Coat, Deep Sea Scale, Deep Sea Tooth, Oval Stone, Protector, Electirizer, Magmarizer, Dubious Disc, Reaper Cloth, Razor Claw, Razor Fang, Prism Scale, Whipped Dream, Sachet, Sweet Apple, Tart Apple, Syrupy Apple, Cracked Pot, Chipped Pot, Unremarkable Teacup, Masterpiece Teacup, Galarica Cuff, Galarica Wreath, Strawberry Sweet, Berry Sweet, Love Sweet, Star Sweet, Clover Sweet, Flower Sweet, Ribbon Sweet, Linking Cord, Black Augurite, Peat Block, Auspicious Armor, Malicious Armor, Leader's Crest, Gimmighoul Coin, Metal Alloy |
| Hoenn | SLATEPORT CITY | `0x82c0b9c` | IV Up, IV Max, Exp. Candy XS, Exp. Candy S, Exp. Candy M, Exp. Candy L, Exp. Candy XL, Rare Candy, Max Candy |
| Hoenn | SLATEPORT CITY | `0x834c8a0` | Silk Scarf, Charcoal, Mystic Water, Magnet, Miracle Seed, Never-Melt Ice, Black Belt, Poison Barb, Soft Sand, Sharp Beak, Twisted Spoon, Silver Powder, Hard Stone, Spell Tag, Dragon Fang, Black Glasses, Fairy Feather |
| Hoenn | SLATEPORT CITY | `0x834cadc` | Flame Orb, Toxic Orb, Damp Rock, Heat Rock, Smooth Rock, Icy Rock, Electric Seed, Psychic Seed, Misty Seed, Grassy Seed, Absorb Bulb, Cell Battery, Luminous Moss, Snowball |
| Hoenn | SLATEPORT CITY | `0x834cc2c` | Leftovers, Bright Powder, White Herb, Quick Claw, Mental Herb, Focus Band, Scope Lens, Choice Band, Choice Specs, Choice Scarf, Shell Bell, Wide Lens, Muscle Band, Wise Glasses, Expert Belt, Light Clay, Life Orb, Power Herb, Focus Sash, Zoom Lens, Metronome, Iron Ball, Lagging Tail, Destiny Knot, Black Sludge, Grip Claw, Sticky Barb, Shed Shell, Big Root |
| Hoenn | SLATEPORT CITY | `0x834cdc8` | Eviolite, Float Stone, Rocky Helmet, Air Balloon, Red Card, Ring Target, Binding Band, Eject Button, Weakness Policy, Assault Vest, Safety Goggles, Adrenaline Orb, Terrain Extender, Protective Pads, Throat Spray, Eject Pack, Heavy-Duty Boots, Blunder Policy, Room Service, Utility Umbrella, Ability Shield, Clear Amulet, Punching Glove, Covert Cloak, Loaded Dice, Booster Energy, Mirror Herb |
| Kanto | CELADON CITY | `0x841bba0` | Sport Ball, Level Ball, Lure Ball, Moon Ball, Friend Ball, Love Ball, Fast Ball, Heavy Ball, Dream Ball |
| Kanto | CELADON CITY | `0x841bbb4` | Blue Flute, Yellow Flute, Red Flute, Black Flute, White Flute |
| Kanto | CELADON CITY | `0x841bcc0` | Leftovers, Bright Powder, White Herb, Quick Claw, Mental Herb, Focus Band, Scope Lens, Choice Band, Choice Specs, Choice Scarf, Shell Bell, Wide Lens, Muscle Band, Wise Glasses, Expert Belt, Light Clay, Life Orb, Power Herb, Focus Sash, Zoom Lens, Metronome, Iron Ball, Lagging Tail, Destiny Knot, Black Sludge, Grip Claw, Sticky Barb, Shed Shell, Big Root, Eviolite, Float Stone, Rocky Helmet, Air Balloon, Red Card, Ring Target, Binding Band, Eject Button, Weakness Policy, Assault Vest, Safety Goggles, Adrenaline Orb, Terrain Extender, Protective Pads, Throat Spray, Eject Pack, Heavy-Duty Boots, Blunder Policy, Room Service, Utility Umbrella, Ability Shield, Clear Amulet, Punching Glove, Covert Cloak, Loaded Dice, Booster Energy, Mirror Herb |
| Kanto | CELADON CITY | `0x841bd34` | Silk Scarf, Charcoal, Mystic Water, Magnet, Miracle Seed, Never-Melt Ice, Black Belt, Poison Barb, Soft Sand, Sharp Beak, Twisted Spoon, Silver Powder, Hard Stone, Spell Tag, Dragon Fang, Black Glasses, Fairy Feather |
| Kanto | CELADON CITY | `0x841bd58` | Flame Orb, Toxic Orb, Damp Rock, Heat Rock, Smooth Rock, Icy Rock, Electric Seed, Psychic Seed, Misty Seed, Grassy Seed, Absorb Bulb, Cell Battery, Luminous Moss, Snowball |
| Kanto | CELADON CITY | `0x841bd78` | Normal Gem, Fire Gem, Water Gem, Electric Gem, Grass Gem, Ice Gem, Fighting Gem, Poison Gem, Ground Gem, Flying Gem, Psychic Gem, Bug Gem, Rock Gem, Ghost Gem, Dragon Gem, Dark Gem, Steel Gem, Fairy Gem |
| Kanto | CELADON CITY | `0x841bda0` | X Speed, X Sp. Atk, X Attack, X Defense, X Sp. Def, Dire Hit, Guard Spec., X Accuracy |
| Kanto | CELADON CITY | `0x841be54` | Cheri Berry, Chesto Berry, Pecha Berry, Rawst Berry, Aspear Berry, Leppa Berry, Oran Berry, Persim Berry, Lum Berry, Sitrus Berry, Figy Berry, Wiki Berry, Mago Berry, Aguav Berry, Iapapa Berry, Liechi Berry, Ganlon Berry, Salac Berry, Petaya Berry, Apicot Berry, Lansat Berry, Starf Berry, Enigma Berry, Micle Berry, Custap Berry, Jaboca Berry, Rowap Berry, Kee Berry, Maranga Berry, Gracidea |
| Kanto | CELADON CITY | `0x841be94` | Chilan Berry, Occa Berry, Passho Berry, Wacan Berry, Rindo Berry, Yache Berry, Chople Berry, Kebia Berry, Shuca Berry, Coba Berry, Payapa Berry, Tanga Berry, Charti Berry, Kasib Berry, Haban Berry, Colbur Berry, Babiri Berry, Roseli Berry |
| Kanto | CELADON CITY | `0x841bebc` | Energy Powder, Energy Root, Heal Powder, Remedy, Fine Remedy, Superb Remedy |
| Kanto | CELADON CITY | `0x841becc` | HP Up, Protein, Iron, Calcium, Zinc, Carbos |
| Kanto | CELADON CITY | `0x841bf20` | Meteorite, Rotom Catalog, Reveal Glass, DNA Splicers, Zygarde Cube, Prison Bottle, N-Solarizer, N-Lunarizer, Reins of Unity, Prop Case, Bond Scroll |
| Kanto | CELADON CITY | `0x841bf60` | Pewter Crunchies, Rage Candy Bar, Lava Cookie, Old Gateau, Casteliacone, Lumiose Galette, Shalour Sable, Big Malasada, Jubilife Muffin, Red Nectar, Yellow Nectar, Pink Nectar, Purple Nectar, Pastry Bag |
| Kanto | CINNABAR ISLAND | `0x841e574` | Flame Plate, Splash Plate, Zap Plate, Meadow Plate, Icicle Plate, Fist Plate, Toxic Plate, Earth Plate, Sky Plate, Mind Plate, Insect Plate, Stone Plate, Spooky Plate, Draco Plate, Dread Plate, Iron Plate, Pixie Plate |
| Kanto | LAVENDER TOWN | `0x82c071c` | Giga Candy, Reset Tera Shard, Normal Tera Shard, Fighting Tera Shard, Flying Tera Shard, Poison Tera Shard, Ground Tera Shard, Rock Tera Shard, Bug Tera Shard, Ghost Tera Shard, Steel Tera Shard, Fire Tera Shard, Water Tera Shard, Grass Tera Shard, Electric Tera Shard, Psychic Tera Shard, Ice Tera Shard, Dragon Tera Shard, Dark Tera Shard, Fairy Tera Shard, Stellar Tera Shard |
| Kanto | LAVENDER TOWN | `0x82c0798` | Gender Pill, Ability Capsule, Ability Patch, Lonely Mint, Adamant Mint, Naughty Mint, Brave Mint, Bold Mint, Impish Mint, Lax Mint, Relaxed Mint, Modest Mint, Mild Mint, Rash Mint, Quiet Mint, Calm Mint, Gentle Mint, Careful Mint, Sassy Mint, Timid Mint, Hasty Mint, Jolly Mint, Naive Mint, Serious Mint |
| Kanto | SILPH CO. | `0x8411364` | Beast Ball, Douse Drive, Shock Drive, Burn Drive, Chill Drive, Fire Memory, Water Memory, Electric Memory, Grass Memory, Ice Memory, Fighting Memory, Poison Memory, Ground Memory, Flying Memory, Psychic Memory, Bug Memory, Rock Memory, Ghost Memory, Dragon Memory, Dark Memory, Steel Memory, Fairy Memory |
| Kanto | VERMILION CITY | `0x82c0680` | HP Up, Protein, Iron, Calcium, Zinc, Carbos, Health Mochi, Muscle Mochi, Resist Mochi, Genius Mochi, Clever Mochi, Swift Mochi, Fresh Start Mochi, Health Feather, Muscle Feather, Resist Feather, Genius Feather, Clever Feather, Swift Feather, Pomeg Berry, Kelpsy Berry, Qualot Berry, Hondew Berry, Grepa Berry, Tamato Berry |
| Kanto | VERMILION CITY | `0x82c06d0` | Macho Brace, Power Weight, Power Bracer, Power Belt, Power Lens, Power Band, Power Anklet, Destiny Knot |
| Kanto | VERMILION CITY | `0x82c071c` | Giga Candy, Reset Tera Shard, Normal Tera Shard, Fighting Tera Shard, Flying Tera Shard, Poison Tera Shard, Ground Tera Shard, Rock Tera Shard, Bug Tera Shard, Ghost Tera Shard, Steel Tera Shard, Fire Tera Shard, Water Tera Shard, Grass Tera Shard, Electric Tera Shard, Psychic Tera Shard, Ice Tera Shard, Dragon Tera Shard, Dark Tera Shard, Fairy Tera Shard, Stellar Tera Shard |
| Kanto | VERMILION CITY | `0x82c0798` | Gender Pill, Ability Capsule, Ability Patch, Lonely Mint, Adamant Mint, Naughty Mint, Brave Mint, Bold Mint, Impish Mint, Lax Mint, Relaxed Mint, Modest Mint, Mild Mint, Rash Mint, Quiet Mint, Calm Mint, Gentle Mint, Careful Mint, Sassy Mint, Timid Mint, Hasty Mint, Jolly Mint, Naive Mint, Serious Mint |
| Kanto | VERMILION CITY | `0x82c0b18` | Water Stone, Thunder Stone, Fire Stone, Leaf Stone, Sun Stone, Moon Stone, Shiny Stone, Dusk Stone, Dawn Stone, Ice Stone, Dragon Scale, Upgrade, King's Rock, Metal Coat, Deep Sea Scale, Deep Sea Tooth, Oval Stone, Protector, Electirizer, Magmarizer, Dubious Disc, Reaper Cloth, Razor Claw, Razor Fang, Prism Scale, Whipped Dream, Sachet, Sweet Apple, Tart Apple, Syrupy Apple, Cracked Pot, Chipped Pot, Unremarkable Teacup, Masterpiece Teacup, Galarica Cuff, Galarica Wreath, Strawberry Sweet, Berry Sweet, Love Sweet, Star Sweet, Clover Sweet, Flower Sweet, Ribbon Sweet, Linking Cord, Black Augurite, Peat Block, Auspicious Armor, Malicious Armor, Leader's Crest, Gimmighoul Coin, Metal Alloy |
| Kanto | VERMILION CITY | `0x82c0b9c` | IV Up, IV Max, Exp. Candy XS, Exp. Candy S, Exp. Candy M, Exp. Candy L, Exp. Candy XL, Rare Candy, Max Candy |
| Kanto | VERMILION CITY | `0x83f0990` | Sea Incense, Lax Incense, Odd Incense, Rock Incense, Full Incense, Wave Incense, Rose Incense, Luck Incense, Pure Incense |
| Kanto | VERMILION CITY | `0x841bba0` | Sport Ball, Level Ball, Lure Ball, Moon Ball, Friend Ball, Love Ball, Fast Ball, Heavy Ball, Dream Ball |
| Kanto | VERMILION CITY | `0x841bbb4` | Blue Flute, Yellow Flute, Red Flute, Black Flute, White Flute |
| Sevii Islands | TRAINER TOWER | `0x841476c` | Ultra Ball, Great Ball, Full Restore, Max Potion, Hyper Potion, Revive, Full Heal, Escape Rope, Max Repel |
| Sevii Islands | TWO ISLAND | `0x84173d0` | Aurora Ticket, Mystic Ticket |

### 2.4 Overworld Item Balls Extracted from ROM (524 items)

Extracted from `gMapGroups` (`0x0893adcc`) object events calling `STD_FIND_ITEM`/`STD_OBTAIN_ITEM` and resolved via Quetzal's item-ball lookup tables (`0x09200f6e` and `0x092011f2`, `gSpecials[0x022A]`).

| Region | Map | Coords (x, y) | Item | Qty | Flag ID |
|---|---|---|---|---|---|
| Hoenn | ABANDONED SHIP | (13, 3) | Dive Ball | 1 | `0x449` |
| Hoenn | ABANDONED SHIP | (4, 4) | Ice Stone | 1 | `0x44A` |
| Hoenn | ABANDONED SHIP | (4, 4) | Revive | 1 | `0x44B` |
| Hoenn | ABANDONED SHIP | (41, 4) | Luxury Ball | 1 | `0x435` |
| Hoenn | ABANDONED SHIP | (4, 5) | Big Nugget | 1 | `0x447` |
| Hoenn | ABANDONED SHIP | (6, 7) | Escape Rope | 1 | `0x448` |
| Hoenn | ABANDONED SHIP | (5, 11) | Dusk Stone | 1 | `0x44E` |
| Hoenn | ABANDONED SHIP | (31, 11) | Water Stone | 1 | `0x44D` |
| Hoenn | DEWFORD TOWN | (17, 12) | Heal Powder | 1 | `0x115E` |
| Hoenn | DEWFORD TOWN | (34, 12) | Pecha Berry | 1 | `0x115C` |
| Hoenn | DEWFORD TOWN | (46, 33) | Thunder Stone | 1 | `0x115D` |
| Hoenn | FALLARBOR TOWN | (1, 2) | IV Up | 1 | `0x118A` |
| Hoenn | FALLARBOR TOWN | (7, 3) | IV Up | 1 | `0x1188` |
| Hoenn | FALLARBOR TOWN | (16, 3) | Amulet Coin | 1 | `0x1186` |
| Hoenn | FALLARBOR TOWN | (1, 8) | Rare Candy | 1 | `0x1184` |
| Hoenn | FALLARBOR TOWN | (14, 9) | Dawn Stone | 1 | `0x118B` |
| Hoenn | FALLARBOR TOWN | (19, 9) | Repel | 1 | `0x118E` |
| Hoenn | FALLARBOR TOWN | (3, 13) | Smoke Ball | 1 | `0x118F` |
| Hoenn | FALLARBOR TOWN | (20, 13) | IV Up | 1 | `0x118D` |
| Hoenn | FALLARBOR TOWN | (21, 16) | Hyper Potion | 1 | `0x118C` |
| Hoenn | FALLARBOR TOWN | (17, 19) | Thunder Stone | 1 | `0x1187` |
| Hoenn | FALLARBOR TOWN | (10, 20) | Full Heal | 1 | `0x1189` |
| Hoenn | FALLARBOR TOWN | (1, 23) | Leaf Stone | 1 | `0x1185` |
| Hoenn | FALLARBOR TOWN | (5, 26) | Great Ball | 1 | `0x1183` |
| Hoenn | FIERY PATH | (8, 3) | Fire Stone | 1 | `0x443` |
| Hoenn | FIERY PATH | (7, 32) | Magmarizer | 1 | `0x457` |
| Hoenn | GRANITE CAVE | (4, 4) | Repel | 1 | `0x41D` |
| Hoenn | GRANITE CAVE | (29, 4) | Rare Candy | 1 | `0x41E` |
| Hoenn | GRANITE CAVE | (17, 7) | Escape Rope | 1 | `0x41A` |
| Hoenn | GRANITE CAVE | (15, 21) | Poké Ball | 1 | `0x41B` |
| Hoenn | JAGGED PASS | (23, 24) | Burn Heal | 1 | `0x42E` |
| Hoenn | LILYCOVE CITY | (61, 36) | Max Repel | 1 | `0x412` |
| Hoenn | MAUVILLE CITY | (28, 19) | X Speed | 1 | `0x45C` |
| Hoenn | METEOR FALLS | (5, 3) | Dragon Scale | 1 | `0x438` |
| Hoenn | METEOR FALLS | (2, 4) | Nugget | 1 | `0x414` |
| Hoenn | METEOR FALLS | (27, 5) | Full Heal | 1 | `0x415` |
| Hoenn | METEOR FALLS | (2, 14) | Moon Stone | 1 | `0x416` |
| Hoenn | METEOR FALLS | (26, 32) | IV Up | 1 | `0x417` |
| Hoenn | MOSSDEEP CITY | (62, 35) | Net Ball | 1 | `0x413` |
| Hoenn | MT. PYRE | (0, 7) | Super Repel | 1 | `0x460` |
| Hoenn | MT. PYRE | (0, 10) | Ultra Ball | 1 | `0x469` |
| Hoenn | MT. PYRE | (0, 10) | Lax Incense | 1 | `0x41C` |
| Hoenn | MT. PYRE | (5, 10) | Sea Incense | 1 | `0x46A` |
| Hoenn | MT. PYRE | (6, 12) | Reaper Cloth | 1 | `0x441` |
| Hoenn | MT. PYRE | (27, 15) | Max Potion | 1 | `0x431` |
| Hoenn | MT. PYRE | (19, 40) | Dusk Stone | 1 | `0x432` |
| Hoenn | NEW MAUVILLE | (39, 4) | Thunder Stone | 1 | `0x456` |
| Hoenn | NEW MAUVILLE | (7, 14) | Paralyze Heal | 1 | `0x463` |
| Hoenn | NEW MAUVILLE | (12, 15) | Escape Rope | 1 | `0x434` |
| Hoenn | NEW MAUVILLE | (20, 21) | Full Heal | 1 | `0x462` |
| Hoenn | NEW MAUVILLE | (32, 25) | Ultra Ball | 1 | `0x433` |
| Hoenn | PACIFIDLOG TOWN | (53, 47) | Thunder Stone | 1 | `0x1140` |
| Hoenn | PETALBURG CITY | (19, 2) | Max Revive | 1 | `0x40F` |
| Hoenn | PETALBURG CITY | (3, 28) | Ether | 1 | `0x410` |
| Hoenn | PETALBURG WOODS | (45, 7) | Great Ball | 1 | `0x420` |
| Hoenn | PETALBURG WOODS | (4, 8) | Ether | 1 | `0x422` |
| Hoenn | PETALBURG WOODS | (35, 20) | X Attack | 1 | `0x41F` |
| Hoenn | PETALBURG WOODS | (4, 26) | Paralyze Heal | 1 | `0x45D` |
| Hoenn | PETALBURG WOODS | (54, 28) | Dragon Fang | 1 | `0x1132` |
| Hoenn | PETALBURG WOODS | (7, 35) | IV Up | 1 | `0x1133` |
| Hoenn | PETALBURG WOODS | (54, 50) | Star Piece | 1 | `0x1134` |
| Hoenn | ROUTE 102 | (11, 15) | Potion | 1 | `0x3E8` |
| Hoenn | ROUTE 103 | (50, 5) | Guard Spec. | 1 | `0x45A` |
| Hoenn | ROUTE 103 | (64, 7) | IV Up | 1 | `0x471` |
| Hoenn | ROUTE 104 | (5, 8) | Potion | 1 | `0x46F` |
| Hoenn | ROUTE 104 | (39, 15) | IV Up | 1 | `0x3EA` |
| Hoenn | ROUTE 104 | (37, 22) | X Accuracy | 1 | `0x45B` |
| Hoenn | ROUTE 104 | (29, 53) | Poké Ball | 1 | `0x421` |
| Hoenn | ROUTE 105 | (8, 73) | Iron | 1 | `0x3EB` |
| Hoenn | ROUTE 106 | (29, 14) | Protein | 1 | `0x3EC` |
| Hoenn | ROUTE 108 | (42, 4) | Star Piece | 1 | `0x473` |
| Hoenn | ROUTE 108 | (10, 7) | Spell Tag | 1 | `0x1155` |
| Hoenn | ROUTE 108 | (49, 11) | Master Ball | 1 | `0x1152` |
| Hoenn | ROUTE 108 | (9, 23) | X Sp. Atk | 1 | `0x1151` |
| Hoenn | ROUTE 108 | (9, 35) | IV Up | 1 | `0x1153` |
| Hoenn | ROUTE 108 | (42, 35) | IV Up | 1 | `0x1154` |
| Hoenn | ROUTE 108 | (10, 40) | Thunder Stone | 1 | `0x1157` |
| Hoenn | ROUTE 108 | (31, 41) | Never-Melt Ice | 1 | `0x1156` |
| Hoenn | ROUTE 109 | (25, 6) | Potion | 1 | `0x474` |
| Hoenn | ROUTE 109 | (27, 46) | IV Up | 1 | `0x3ED` |
| Hoenn | ROUTE 110 | (1, 2) | Big Nugget | 1 | `0x428` |
| Hoenn | ROUTE 110 | (2, 2) | Big Nugget | 1 | `0x42D` |
| Hoenn | ROUTE 110 | (4, 2) | Big Nugget | 1 | `0x427` |
| Hoenn | ROUTE 110 | (9, 4) | Big Nugget | 1 | `0x424` |
| Hoenn | ROUTE 110 | (2, 5) | Big Nugget | 1 | `0x429` |
| Hoenn | ROUTE 110 | (5, 12) | Big Nugget | 1 | `0x42C` |
| Hoenn | ROUTE 110 | (3, 13) | Big Nugget | 1 | `0x425` |
| Hoenn | ROUTE 110 | (8, 17) | Big Nugget | 1 | `0x426` |
| Hoenn | ROUTE 110 | (11, 21) | Big Nugget | 1 | `0x42B` |
| Hoenn | ROUTE 110 | (6, 38) | Elixir | 1 | `0x475` |
| Hoenn | ROUTE 110 | (26, 47) | Rare Candy | 1 | `0x3EE` |
| Hoenn | ROUTE 110 | (30, 69) | Dire Hit | 1 | `0x3EF` |
| Hoenn | ROUTE 111 | (12, 54) | Stardust | 1 | `0x3F1` |
| Hoenn | ROUTE 111 | (33, 104) | Soft Sand | 1 | `0x3F0` |
| Hoenn | ROUTE 111 | (3, 114) | HP Up | 1 | `0x3F2` |
| Hoenn | ROUTE 111 | (19, 118) | Elixir | 1 | `0x476` |
| Hoenn | ROUTE 112 | (14, 43) | Nugget | 1 | `0x3F3` |
| Hoenn | ROUTE 113 | (79, 5) | Super Repel | 1 | `0x3F5` |
| Hoenn | ROUTE 113 | (53, 7) | Max Ether | 1 | `0x3F4` |
| Hoenn | ROUTE 113 | (15, 15) | Hyper Potion | 1 | `0x477` |
| Hoenn | ROUTE 113 | (1, 30) | Lax Incense | 1 | `0x11A6` |
| Hoenn | ROUTE 114 | (7, 6) | Rare Candy | 1 | `0x3F6` |
| Hoenn | ROUTE 114 | (11, 13) | Black Belt | 1 | `0x11A7` |
| Hoenn | ROUTE 114 | (31, 19) | Energy Powder | 1 | `0x488` |
| Hoenn | ROUTE 114 | (16, 32) | Never-Melt Ice | 1 | `0x10DC` |
| Hoenn | ROUTE 114 | (11, 37) | Protein | 1 | `0x3F7` |
| Hoenn | ROUTE 115 | (10, 5) | Heal Powder | 1 | `0x478` |
| Hoenn | ROUTE 115 | (18, 7) | Sun Stone | 1 | `0x3F9` |
| Hoenn | ROUTE 115 | (23, 29) | Iron | 1 | `0x3FA` |
| Hoenn | ROUTE 115 | (31, 56) | Great Ball | 1 | `0x45E` |
| Hoenn | ROUTE 115 | (20, 60) | Super Potion | 1 | `0x3F8` |
| Hoenn | ROUTE 115 | (26, 67) | IV Up | 1 | `0x489` |
| Hoenn | ROUTE 116 | (19, 6) | Ether | 1 | `0x3FB` |
| Hoenn | ROUTE 116 | (34, 7) | Potion | 1 | `0x47A` |
| Hoenn | ROUTE 116 | (80, 8) | HP Up | 1 | `0x3FD` |
| Hoenn | ROUTE 116 | (60, 16) | X Sp. Atk | 1 | `0x3E9` |
| Hoenn | ROUTE 116 | (10, 17) | Repel | 1 | `0x3FC` |
| Hoenn | ROUTE 117 | (9, 1) | Revive | 1 | `0x3FF` |
| Hoenn | ROUTE 117 | (12, 6) | Great Ball | 1 | `0x10DE` |
| Hoenn | ROUTE 117 | (52, 8) | Poké Ball | 1 | `0x10DF` |
| Hoenn | ROUTE 117 | (31, 9) | IV Up | 1 | `0x10DD` |
| Hoenn | ROUTE 117 | (16, 18) | Great Ball | 1 | `0x3FE` |
| Hoenn | ROUTE 118 | (69, 7) | Hyper Potion | 1 | `0x461` |
| Hoenn | ROUTE 118 | (4, 23) | Hyper Potion | 1 | `0x1119` |
| Hoenn | ROUTE 119 | (13, 3) | IV Up | 1 | `0x111E` |
| Hoenn | ROUTE 119 | (19, 5) | Nugget | 1 | `0x46E` |
| Hoenn | ROUTE 119 | (41, 12) | Nest Ball | 1 | `0x111F` |
| Hoenn | ROUTE 119 | (8, 18) | Rare Candy | 1 | `0x404` |
| Hoenn | ROUTE 119 | (69, 18) | Calcium | 1 | `0x111D` |
| Hoenn | ROUTE 119 | (24, 42) | Elixir | 1 | `0x47B` |
| Hoenn | ROUTE 119 | (29, 53) | Elixir | 1 | `0x402` |
| Hoenn | ROUTE 119 | (3, 56) | Hyper Potion | 1 | `0x452` |
| Hoenn | ROUTE 119 | (25, 76) | Leaf Stone | 1 | `0x403` |
| Hoenn | ROUTE 119 | (4, 96) | Zinc | 1 | `0x401` |
| Hoenn | ROUTE 119 | (33, 117) | Hyper Potion | 1 | `0x405` |
| Hoenn | ROUTE 119 | (12, 121) | Super Repel | 1 | `0x400` |
| Hoenn | ROUTE 120 | (22, 13) | Nest Ball | 1 | `0x454` |
| Hoenn | ROUTE 120 | (21, 17) | Nugget | 1 | `0x1137` |
| Hoenn | ROUTE 120 | (37, 32) | Ice Stone | 1 | `0x1138` |
| Hoenn | ROUTE 120 | (24, 33) | Revive | 1 | `0x47C` |
| Hoenn | ROUTE 120 | (12, 46) | IV Up | 1 | `0x1136` |
| Hoenn | ROUTE 120 | (20, 55) | Nugget | 1 | `0x406` |
| Hoenn | ROUTE 120 | (35, 67) | Nest Ball | 1 | `0x1135` |
| Hoenn | ROUTE 120 | (23, 82) | Hyper Potion | 1 | `0x453` |
| Hoenn | ROUTE 120 | (7, 89) | Full Heal | 1 | `0x407` |
| Hoenn | ROUTE 121 | (55, 10) | Carbos | 1 | `0x44F` |
| Hoenn | ROUTE 121 | (60, 10) | Revive | 1 | `0x47D` |
| Hoenn | ROUTE 121 | (38, 13) | Zinc | 1 | `0x47E` |
| Hoenn | ROUTE 121 | (2, 21) | Ether | 1 | `0x1139` |
| Hoenn | ROUTE 122 | (32, 10) | Lucky Punch | 1 | `0x10F6` |
| Hoenn | ROUTE 122 | (31, 13) | Big Nugget | 1 | `0x1118` |
| Hoenn | ROUTE 122 | (83, 14) | Big Nugget | 1 | `0x1115` |
| Hoenn | ROUTE 122 | (59, 33) | Dusk Stone | 1 | `0x1117` |
| Hoenn | ROUTE 122 | (72, 43) | Ether | 1 | `0x1116` |
| Hoenn | ROUTE 123 | (31, 8) | Calcium | 1 | `0x408` |
| Hoenn | ROUTE 123 | (75, 9) | Elixir | 1 | `0x455` |
| Hoenn | ROUTE 123 | (43, 15) | IV Up | 1 | `0x480` |
| Hoenn | ROUTE 123 | (57, 16) | Revival Herb | 1 | `0x481` |
| Hoenn | ROUTE 123 | (27, 18) | Ultra Ball | 1 | `0x450` |
| Hoenn | ROUTE 124 | (10, 7) | Iron | 1 | `0x113B` |
| Hoenn | ROUTE 124 | (45, 8) | Ether | 1 | `0x113A` |
| Hoenn | ROUTE 124 | (58, 11) | Yellow Shard | 1 | `0x42A` |
| Hoenn | ROUTE 124 | (28, 12) | Red Shard | 1 | `0x444` |
| Hoenn | ROUTE 124 | (31, 31) | Big Nugget | 1 | `0x113F` |
| Hoenn | ROUTE 124 | (13, 33) | Water Stone | 1 | `0x113E` |
| Hoenn | ROUTE 124 | (51, 41) | Repel | 1 | `0x113D` |
| Hoenn | ROUTE 124 | (59, 47) | Nest Ball | 1 | `0x113C` |
| Hoenn | ROUTE 124 | (31, 53) | Blue Shard | 1 | `0x445` |
| Hoenn | ROUTE 125 | (23, 2) | Full Heal | 1 | `0x1172` |
| Hoenn | ROUTE 125 | (7, 3) | Iron | 1 | `0x116C` |
| Hoenn | ROUTE 125 | (14, 3) | Linking Cord | 1 | `0x1170` |
| Hoenn | ROUTE 125 | (3, 12) | Heal Powder | 1 | `0x1173` |
| Hoenn | ROUTE 125 | (46, 17) | Big Pearl | 1 | `0x482` |
| Hoenn | ROUTE 125 | (2, 18) | Sea Incense | 1 | `0x1171` |
| Hoenn | ROUTE 125 | (11, 18) | Elixir | 1 | `0x116F` |
| Hoenn | ROUTE 125 | (16, 21) | Repel | 1 | `0x1174` |
| Hoenn | ROUTE 125 | (32, 32) | IV Up | 1 | `0x116D` |
| Hoenn | ROUTE 125 | (22, 55) | Super Repel | 1 | `0x116E` |
| Hoenn | ROUTE 126 | (14, 1) | Green Shard | 1 | `0x451` |
| Hoenn | ROUTE 126 | (45, 16) | Nugget | 1 | `0x117D` |
| Hoenn | ROUTE 126 | (34, 28) | Full Heal | 1 | `0x117B` |
| Hoenn | ROUTE 126 | (71, 42) | Sun Stone | 1 | `0x117E` |
| Hoenn | ROUTE 126 | (50, 48) | Great Ball | 1 | `0x117C` |
| Hoenn | ROUTE 127 | (14, 6) | Zinc | 1 | `0x40A` |
| Hoenn | ROUTE 127 | (39, 15) | Soothe Bell | 1 | `0x1193` |
| Hoenn | ROUTE 127 | (13, 20) | Rare Candy | 1 | `0x483` |
| Hoenn | ROUTE 127 | (64, 39) | Carbos | 1 | `0x40B` |
| Hoenn | ROUTE 127 | (3, 43) | Moon Stone | 1 | `0x1194` |
| Hoenn | ROUTE 128 | (57, 9) | Ultra Ball | 1 | `0x1114` |
| Hoenn | ROUTE 128 | (27, 10) | Repel | 1 | `0x110D` |
| Hoenn | ROUTE 128 | (51, 10) | IV Up | 1 | `0x1109` |
| Hoenn | ROUTE 128 | (29, 16) | X Sp. Atk | 1 | `0x1111` |
| Hoenn | ROUTE 128 | (50, 16) | Thunder Stone | 1 | `0x110A` |
| Hoenn | ROUTE 128 | (43, 27) | Protein | 1 | `0x1112` |
| Hoenn | ROUTE 128 | (47, 29) | X Sp. Atk | 1 | `0x110E` |
| Hoenn | ROUTE 128 | (8, 41) | X Sp. Atk | 1 | `0x110B` |
| Hoenn | ROUTE 128 | (15, 51) | Nugget | 1 | `0x110C` |
| Hoenn | ROUTE 128 | (59, 55) | Star Piece | 1 | `0x110F` |
| Hoenn | ROUTE 128 | (65, 62) | Never-Melt Ice | 1 | `0x1110` |
| Hoenn | ROUTE 128 | (12, 64) | Rare Candy | 1 | `0x1113` |
| Hoenn | ROUTE 130 | (33, 4) | Heal Powder | 1 | `0x10EF` |
| Hoenn | ROUTE 130 | (16, 9) | Carbos | 1 | `0x10E9` |
| Hoenn | ROUTE 130 | (29, 9) | Repel | 1 | `0x10EA` |
| Hoenn | ROUTE 130 | (16, 10) | Calcium | 1 | `0x10E2` |
| Hoenn | ROUTE 130 | (29, 12) | Protein | 1 | `0x10F0` |
| Hoenn | ROUTE 130 | (9, 15) | Full Heal | 1 | `0x10EB` |
| Hoenn | ROUTE 130 | (4, 16) | Big Pearl | 1 | `0x10F1` |
| Hoenn | ROUTE 130 | (8, 16) | IV Up | 1 | `0x10E4` |
| Hoenn | ROUTE 130 | (16, 17) | Ice Stone | 1 | `0x10E5` |
| Hoenn | ROUTE 130 | (35, 19) | Ultra Ball | 1 | `0x10E3` |
| Hoenn | ROUTE 130 | (22, 20) | IV Up | 1 | `0x10E6` |
| Hoenn | ROUTE 130 | (19, 21) | Thunder Stone | 1 | `0x10EC` |
| Hoenn | ROUTE 130 | (34, 24) | Hyper Potion | 1 | `0x10F2` |
| Hoenn | ROUTE 130 | (21, 26) | Repel | 1 | `0x10F3` |
| Hoenn | ROUTE 130 | (28, 26) | Dragon Scale | 1 | `0x10ED` |
| Hoenn | ROUTE 130 | (11, 27) | Ether | 1 | `0x10E7` |
| Hoenn | ROUTE 130 | (24, 33) | Ether | 1 | `0x10E0` |
| Hoenn | ROUTE 130 | (41, 33) | Nest Ball | 1 | `0x10E1` |
| Hoenn | ROUTE 130 | (2, 37) | Nest Ball | 1 | `0x10EE` |
| Hoenn | ROUTE 130 | (35, 38) | King's Rock | 1 | `0x10E8` |
| Hoenn | ROUTE 131 | (69, 14) | Moon Stone | 1 | `0x1141` |
| Hoenn | ROUTE 131 | (93, 14) | Ether | 1 | `0x1144` |
| Hoenn | ROUTE 131 | (133, 17) | Shiny Stone | 1 | `0x1142` |
| Hoenn | ROUTE 131 | (76, 26) | Thunder Stone | 1 | `0x1143` |
| Hoenn | ROUTE 132 | (26, 5) | Protein | 1 | `0x1130` |
| Hoenn | ROUTE 132 | (7, 6) | Nugget | 1 | `0x112F` |
| Hoenn | ROUTE 132 | (10, 11) | Rare Candy | 1 | `0x40C` |
| Hoenn | ROUTE 132 | (16, 14) | IV Up | 1 | `0x112E` |
| Hoenn | ROUTE 132 | (48, 14) | Big Pearl | 1 | `0x112A` |
| Hoenn | ROUTE 132 | (11, 20) | Never-Melt Ice | 1 | `0x1131` |
| Hoenn | ROUTE 132 | (20, 27) | Protein | 1 | `0x484` |
| Hoenn | ROUTE 132 | (47, 29) | Zinc | 1 | `0x112B` |
| Hoenn | ROUTE 132 | (23, 32) | Carbos | 1 | `0x112C` |
| Hoenn | ROUTE 132 | (11, 42) | Ether | 1 | `0x112D` |
| Hoenn | ROUTE 133 | (8, 10) | Star Piece | 1 | `0x40E` |
| Hoenn | ROUTE 133 | (53, 12) | Big Pearl | 1 | `0x40D` |
| Hoenn | ROUTE 133 | (48, 28) | Max Revive | 1 | `0x485` |
| Hoenn | ROUTE 134 | (15, 11) | HP Up | 1 | `0x1145` |
| Hoenn | ROUTE 134 | (50, 17) | Carbos | 1 | `0x486` |
| Hoenn | ROUTE 134 | (22, 27) | Star Piece | 1 | `0x487` |
| Hoenn | RUSTBORO CITY | (37, 1) | Repel | 1 | `0x111B` |
| Hoenn | RUSTBORO CITY | (21, 3) | X Sp. Atk | 1 | `0x111A` |
| Hoenn | RUSTBORO CITY | (54, 9) | Luxury Ball | 1 | `0x111C` |
| Hoenn | RUSTBORO CITY | (36, 51) | X Defense | 1 | `0x411` |
| Hoenn | RUSTURF TUNNEL | (3, 1) | Poké Ball | 1 | `0x418` |
| Hoenn | RUSTURF TUNNEL | (30, 2) | Max Ether | 1 | `0x419` |
| Hoenn | RUSTURF TUNNEL | (21, 4) | Dome Fossil | 1 | `0x1165` |
| Hoenn | RUSTURF TUNNEL | (5, 21) | Helix Fossil | 1 | `0x1164` |
| Hoenn | RUSTURF TUNNEL | (21, 21) | Old Amber | 1 | `0x1166` |
| Hoenn | RUSTURF TUNNEL | (3, 38) | Lum Berry | 1 | `0x10F9` |
| Hoenn | RUSTURF TUNNEL | (6, 38) | Charcoal | 1 | `0x10FA` |
| Hoenn | RUSTURF TUNNEL | (19, 38) | Zinc | 1 | `0x1101` |
| Hoenn | RUSTURF TUNNEL | (22, 38) | Hyper Potion | 1 | `0x1102` |
| Hoenn | RUSTURF TUNNEL | (3, 41) | Repel | 1 | `0x10FB` |
| Hoenn | RUSTURF TUNNEL | (6, 41) | Revive | 1 | `0x10FC` |
| Hoenn | RUSTURF TUNNEL | (19, 41) | Oran Berry | 1 | `0x1103` |
| Hoenn | RUSTURF TUNNEL | (22, 41) | Pecha Berry | 1 | `0x1104` |
| Hoenn | RUSTURF TUNNEL | (3, 55) | Big Nugget | 1 | `0x1105` |
| Hoenn | RUSTURF TUNNEL | (6, 55) | Big Nugget | 1 | `0x1106` |
| Hoenn | RUSTURF TUNNEL | (19, 55) | Zinc | 1 | `0x10FD` |
| Hoenn | RUSTURF TUNNEL | (22, 55) | Super Repel | 1 | `0x10FE` |
| Hoenn | RUSTURF TUNNEL | (3, 58) | Lum Berry | 1 | `0x1107` |
| Hoenn | RUSTURF TUNNEL | (6, 58) | Water Stone | 1 | `0x1108` |
| Hoenn | RUSTURF TUNNEL | (19, 58) | Sitrus Berry | 1 | `0x10FF` |
| Hoenn | RUSTURF TUNNEL | (22, 58) | Moon Stone | 1 | `0x1100` |
| Hoenn | SAFARI ZONE | (7, 6) | Calcium | 1 | `0x45F` |
| Hoenn | SAFARI ZONE | (19, 11) | Leaf Stone | 1 | `0x446` |
| Hoenn | SAFARI ZONE | (31, 15) | Big Pearl | 1 | `0x492` |
| Hoenn | SAFARI ZONE | (5, 31) | Nugget | 1 | `0x491` |
| Hoenn | SAFARI ZONE | (0, 37) | Max Revive | 1 | `0x46B` |
| Hoenn | SCORCHED SLAB | (7, 5) | Shiny Stone | 1 | `0x437` |
| Hoenn | SEAFLOOR CAVERN | (14, 5) | IV Max | 1 | `0x442` |
| Hoenn | SHOAL CAVE | (30, 3) | Big Pearl | 1 | `0x439` |
| Hoenn | SHOAL CAVE | (12, 8) | Ice Stone | 1 | `0x458` |
| Hoenn | SHOAL CAVE | (13, 12) | Ice Heal | 1 | `0x43B` |
| Hoenn | SHOAL CAVE | (26, 14) | Rare Candy | 1 | `0x43A` |
| Hoenn | SHOAL CAVE | (12, 21) | Never-Melt Ice | 1 | `0x459` |
| Hoenn | SOUTHERN ISLAND | (10, 6) | Latiasite | 1 | `0x4AC` |
| Hoenn | SOUTHERN ISLAND | (16, 6) | Latiosite | 1 | `0x4AD` |
| Hoenn | UNDERWATER | (1, 2) | Sea Incense | 1 | `0x1161` |
| Hoenn | UNDERWATER | (16, 2) | Protein | 1 | `0x119D` |
| Hoenn | UNDERWATER | (16, 3) | Ultra Ball | 1 | `0x1163` |
| Hoenn | UNDERWATER | (66, 3) | Full Heal | 1 | `0x10F4` |
| Hoenn | UNDERWATER | (149, 3) | Zinc | 1 | `0x10F8` |
| Hoenn | UNDERWATER | (9, 4) | X Sp. Atk | 1 | `0x119F` |
| Hoenn | UNDERWATER | (14, 4) | Repel | 1 | `0x119E` |
| Hoenn | UNDERWATER | (22, 6) | Great Ball | 1 | `0x1175` |
| Hoenn | UNDERWATER | (3, 7) | Full Heal | 1 | `0x11A3` |
| Hoenn | UNDERWATER | (19, 7) | Rare Candy | 1 | `0x1160` |
| Hoenn | UNDERWATER | (6, 9) | IV Up | 1 | `0x11A5` |
| Hoenn | UNDERWATER | (10, 9) | IV Up | 1 | `0x119A` |
| Hoenn | UNDERWATER | (7, 10) | IV Up | 1 | `0x119C` |
| Hoenn | UNDERWATER | (11, 10) | Revive | 1 | `0x11A0` |
| Hoenn | UNDERWATER | (22, 10) | King's Rock | 1 | `0x1179` |
| Hoenn | UNDERWATER | (9, 11) | Thunder Stone | 1 | `0x119B` |
| Hoenn | UNDERWATER | (119, 13) | Thunder Stone | 1 | `0x10F5` |
| Hoenn | UNDERWATER | (135, 14) | Heal Powder | 1 | `0x10F7` |
| Hoenn | UNDERWATER | (1, 15) | IV Up | 1 | `0x1198` |
| Hoenn | UNDERWATER | (5, 15) | Dusk Stone | 1 | `0x11A4` |
| Hoenn | UNDERWATER | (6, 15) | Never-Melt Ice | 1 | `0x11A1` |
| Hoenn | UNDERWATER | (12, 15) | Great Ball | 1 | `0x1176` |
| Hoenn | UNDERWATER | (21, 15) | IV Up | 1 | `0x1177` |
| Hoenn | UNDERWATER | (125, 15) | Thunder Stone | 1 | `0x1140` |
| Hoenn | UNDERWATER | (4, 16) | Nugget | 1 | `0x1197` |
| Hoenn | UNDERWATER | (7, 16) | Iron | 1 | `0x1162` |
| Hoenn | UNDERWATER | (15, 17) | Ultra Ball | 1 | `0x1199` |
| Hoenn | UNDERWATER | (23, 18) | Green Shard | 1 | `0x11A2` |
| Hoenn | UNDERWATER | (23, 21) | Nugget | 1 | `0x1178` |
| Hoenn | VERDANTURF TOWN | (19, 15) | Thunder Stone | 1 | `0x1195` |
| Hoenn | VERDANTURF TOWN | (12, 55) | Big Nugget | 1 | `0x1196` |
| Hoenn | VICTORY ROAD | (20, 3) | IV Up | 1 | `0x114E` |
| Hoenn | VICTORY ROAD | (32, 3) | Full Restore | 1 | `0x43F` |
| Hoenn | VICTORY ROAD | (35, 5) | Hyper Potion | 1 | `0x114D` |
| Hoenn | VICTORY ROAD | (13, 8) | Full Heal | 1 | `0x440` |
| Hoenn | VICTORY ROAD | (42, 8) | Twisted Spoon | 1 | `0x43E` |
| Hoenn | VICTORY ROAD | (42, 8) | X Sp. Atk | 1 | `0x1149` |
| Hoenn | VICTORY ROAD | (19, 11) | Repel | 1 | `0x1146` |
| Hoenn | VICTORY ROAD | (16, 13) | Green Shard | 1 | `0x114A` |
| Hoenn | VICTORY ROAD | (23, 16) | Thunder Stone | 1 | `0x114C` |
| Hoenn | VICTORY ROAD | (31, 20) | Repel | 1 | `0x114B` |
| Hoenn | VICTORY ROAD | (22, 24) | Iron | 1 | `0x1148` |
| Hoenn | VICTORY ROAD | (40, 26) | Max Elixir | 1 | `0x43C` |
| Hoenn | VICTORY ROAD | (28, 29) | Nugget | 1 | `0x1147` |
| Hoenn | VICTORY ROAD | (43, 35) | IV Up | 1 | `0x43D` |
| Johto | AQUA HIDEOUT | (15, 9) | Master Ball | 1 | `0x464` |
| Johto | AQUA HIDEOUT | (15, 10) | Nugget | 1 | `0x46C` |
| Johto | AQUA HIDEOUT | (29, 12) | Max Elixir | 1 | `0x42F` |
| Johto | AQUA HIDEOUT | (3, 13) | Nest Ball | 1 | `0x430` |
| Johto | ARTISAN CAVE | (14, 5) | Carbos | 1 | `0x48B` |
| Johto | ARTISAN CAVE | (32, 38) | HP Up | 1 | `0x48A` |
| Johto | MAGMA HIDEOUT | (14, 6) | Full Restore | 1 | `0x48D` |
| Johto | MAGMA HIDEOUT | (3, 7) | Max Revive | 1 | `0x490` |
| Johto | MAGMA HIDEOUT | (21, 7) | Max Elixir | 1 | `0x48C` |
| Johto | MAGMA HIDEOUT | (5, 9) | IV Up | 1 | `0x48F` |
| Johto | MAGMA HIDEOUT | (9, 16) | Nugget | 1 | `0x48E` |
| Johto | MAGMA HIDEOUT | (9, 19) | Escape Rope | 1 | `0x423` |
| Johto | MAGMA HIDEOUT | (3, 20) | Rare Candy | 1 | `0x47F` |
| Kanto | CELADON CITY | (5, 3) | Full Heal | 1 | `0x226C` |
| Kanto | CELADON CITY | (11, 12) | Never-Melt Ice | 1 | `0x1192` |
| Kanto | CELADON CITY | (27, 17) | Rare Candy | 1 | `0x1191` |
| Kanto | CELADON CITY | (35, 45) | Oval Stone | 1 | `0x1190` |
| Kanto | CERULEAN CAVE | (32, 2) | Repel | 1 | `0x2273` |
| Kanto | CERULEAN CAVE | (7, 3) | Ice Stone | 1 | `0x226F` |
| Kanto | CERULEAN CAVE | (25, 5) | Revive | 1 | `0x226E` |
| Kanto | CERULEAN CAVE | (31, 9) | IV Up | 1 | `0x2274` |
| Kanto | CERULEAN CAVE | (33, 12) | X Sp. Atk | 1 | `0x2270` |
| Kanto | CERULEAN CAVE | (11, 16) | X Sp. Atk | 1 | `0x226D` |
| Kanto | CERULEAN CAVE | (29, 16) | IV Up | 1 | `0x2272` |
| Kanto | CERULEAN CAVE | (9, 18) | Big Pearl | 1 | `0x2271` |
| Kanto | CERULEAN CITY | (18, 11) | Great Ball | 1 | `0x116B` |
| Kanto | CERULEAN CITY | (10, 30) | IV Up | 1 | `0x1168` |
| Kanto | CERULEAN CITY | (16, 59) | Iron | 1 | `0x116A` |
| Kanto | CERULEAN CITY | (8, 70) | IV Up | 1 | `0x1169` |
| Kanto | FUCHSIA CITY | (11, 5) | Thunder Stone | 1 | `0x228C` |
| Kanto | MT. MOON | (3, 2) | Moon Stone | 1 | `0x2296` |
| Kanto | MT. MOON | (35, 5) | Never-Melt Ice | 1 | `0x229E` |
| Kanto | MT. MOON | (24, 6) | Ether | 1 | `0x229C` |
| Kanto | MT. MOON | (3, 11) | Leaf Stone | 1 | `0x229B` |
| Kanto | MT. MOON | (44, 21) | Ultra Ball | 1 | `0x2295` |
| Kanto | MT. MOON | (2, 22) | Rare Candy | 1 | `0x2297` |
| Kanto | MT. MOON | (30, 26) | Big Nugget | 1 | `0x229D` |
| Kanto | MT. MOON | (26, 32) | Iron | 1 | `0x2298` |
| Kanto | MT. MOON | (11, 35) | Miracle Seed | 1 | `0x229A` |
| Kanto | MT. MOON | (42, 35) | Thunder Stone | 1 | `0x2299` |
| Kanto | PALLET TOWN | (55, 6) | Iron | 1 | `0x1159` |
| Kanto | PEWTER CITY | (44, 8) | Guard Spec. | 1 | `0x115B` |
| Kanto | PEWTER CITY | (13, 17) | Leaf Stone | 1 | `0x115A` |
| Kanto | POKéMON MANSION | (23, 4) | Ice Stone | 1 | `0x22AF` |
| Kanto | POKéMON MANSION | (22, 6) | Ultra Ball | 1 | `0x22A7` |
| Kanto | POKéMON MANSION | (32, 6) | Carbos | 1 | `0x22AC` |
| Kanto | POKéMON MANSION | (36, 8) | Rare Candy | 1 | `0x22A9` |
| Kanto | POKéMON MANSION | (27, 15) | Zinc | 1 | `0x22A8` |
| Kanto | POKéMON MANSION | (35, 17) | Green Shard | 1 | `0x22AA` |
| Kanto | POKéMON MANSION | (9, 19) | IV Up | 1 | `0x22AD` |
| Kanto | POKéMON MANSION | (6, 21) | Shiny Stone | 1 | `0x22B0` |
| Kanto | POKéMON MANSION | (18, 23) | Rare Candy | 1 | `0x22AB` |
| Kanto | POKéMON MANSION | (2, 29) | X Sp. Atk | 1 | `0x22AE` |
| Kanto | POKéMON MANSION | (29, 32) | Protein | 1 | `0x22A6` |
| Kanto | POKéMON TOWER | (13, 2) | Ultra Ball | 1 | `0x22B1` |
| Kanto | POKéMON TOWER | (11, 9) | Cleanse Tag | 1 | `0x22B5` |
| Kanto | POKéMON TOWER | (8, 11) | Elixir | 1 | `0x22B2` |
| Kanto | POKéMON TOWER | (12, 11) | Nest Ball | 1 | `0x22B3` |
| Kanto | POKéMON TOWER | (5, 15) | Thunder Stone | 1 | `0x22B7` |
| Kanto | POKéMON TOWER | (15, 15) | Dusk Stone | 1 | `0x22B8` |
| Kanto | POKéMON TOWER | (6, 16) | Ice Stone | 1 | `0x22B6` |
| Kanto | POKéMON TOWER | (11, 16) | IV Up | 1 | `0x22B4` |
| Kanto | POWER PLANT | (45, 4) | Thunder Stone | 1 | `0x22BB` |
| Kanto | POWER PLANT | (26, 22) | Nest Ball | 1 | `0x22B9` |
| Kanto | POWER PLANT | (40, 22) | Silk Scarf | 1 | `0x22BC` |
| Kanto | POWER PLANT | (7, 27) | IV Up | 1 | `0x22BA` |
| Kanto | POWER PLANT | (46, 37) | Charcoal | 1 | `0x22BD` |
| Kanto | ROCK TUNNEL | (9, 2) | Hyper Potion | 1 | `0x22CE` |
| Kanto | ROCK TUNNEL | (37, 5) | Shiny Stone | 1 | `0x22CD` |
| Kanto | ROCK TUNNEL | (22, 22) | Ultra Ball | 1 | `0x22CB` |
| Kanto | ROCK TUNNEL | (33, 22) | Big Nugget | 1 | `0x22CC` |
| Kanto | ROCK TUNNEL | (2, 37) | Ether | 1 | `0x22CF` |
| Kanto | ROCKET HIDEOUT | (15, 3) | Max Potion | 1 | `0x22C4` |
| Kanto | ROCKET HIDEOUT | (22, 4) | Hyper Potion | 1 | `0x1124` |
| Kanto | ROCKET HIDEOUT | (0, 6) | Moon Stone | 1 | `0x22C1` |
| Kanto | ROCKET HIDEOUT | (1, 6) | Never-Melt Ice | 1 | `0x22CA` |
| Kanto | ROCKET HIDEOUT | (12, 12) | Thunder Stone | 1 | `0x22C6` |
| Kanto | ROCKET HIDEOUT | (50, 12) | Heal Powder | 1 | `0x1122` |
| Kanto | ROCKET HIDEOUT | (5, 13) | Mental Herb | 1 | `0x22C3` |
| Kanto | ROCKET HIDEOUT | (16, 13) | Heal Powder | 1 | `0x1128` |
| Kanto | ROCKET HIDEOUT | (21, 13) | Ether | 1 | `0x1121` |
| Kanto | ROCKET HIDEOUT | (31, 13) | Zinc | 1 | `0x1125` |
| Kanto | ROCKET HIDEOUT | (4, 14) | Hyper Potion | 1 | `0x22C9` |
| Kanto | ROCKET HIDEOUT | (19, 14) | Never-Melt Ice | 1 | `0x22C7` |
| Kanto | ROCKET HIDEOUT | (1, 16) | Nugget | 1 | `0x1126` |
| Kanto | ROCKET HIDEOUT | (3, 16) | Nugget | 1 | `0x1127` |
| Kanto | ROCKET HIDEOUT | (5, 16) | Ultra Ball | 1 | `0x22BF` |
| Kanto | ROCKET HIDEOUT | (42, 16) | Never-Melt Ice | 1 | `0x1120` |
| Kanto | ROCKET HIDEOUT | (1, 17) | Great Ball | 1 | `0x22C2` |
| Kanto | ROCKET HIDEOUT | (3, 17) | Never-Melt Ice | 1 | `0x1123` |
| Kanto | ROCKET HIDEOUT | (1, 22) | Heal Powder | 1 | `0x22C0` |
| Kanto | ROCKET HIDEOUT | (6, 23) | Rare Candy | 1 | `0x22C8` |
| Kanto | ROCKET HIDEOUT | (14, 24) | Black Glasses | 1 | `0x22C5` |
| Kanto | ROUTE 11 | (13, 3) | Elixir | 1 | `0x22D0` |
| Kanto | ROUTE 11 | (42, 12) | Sea Incense | 1 | `0x22D2` |
| Kanto | ROUTE 11 | (63, 13) | IV Up | 1 | `0x22D1` |
| Kanto | ROUTE 12 | (18, 36) | Dawn Stone | 1 | `0x22D4` |
| Kanto | ROUTE 12 | (9, 101) | Carbos | 1 | `0x22D3` |
| Kanto | ROUTE 15 | (20, 6) | Damp Rock | 1 | `0x22D5` |
| Kanto | ROUTE 2 | (17, 54) | Full Heal | 1 | `0x22D8` |
| Kanto | ROUTE 2 | (17, 64) | Rare Candy | 1 | `0x22D9` |
| Kanto | ROUTE 24 | (11, 4) | Destiny Knot | 1 | `0x22D6` |
| Kanto | ROUTE 25 | (26, 2) | Silk Scarf | 1 | `0x22D7` |
| Kanto | ROUTE 4 | (67, 5) | Throat Spray | 1 | `0x22DA` |
| Kanto | ROUTE 9 | (12, 17) | Oval Stone | 1 | `0x22DC` |
| Kanto | ROUTE 9 | (65, 17) | Hyper Potion | 1 | `0x22DB` |
| Kanto | S.S. ANNE | (2, 2) | Great Ball | 1 | `0x2311` |
| Kanto | S.S. ANNE | (3, 2) | Destiny Knot | 1 | `0x230F` |
| Kanto | S.S. ANNE | (3, 3) | Big Nugget | 1 | `0x230D` |
| Kanto | S.S. ANNE | (2, 4) | Super Repel | 1 | `0x230E` |
| Kanto | S.S. ANNE | (1, 5) | Full Heal | 1 | `0x2310` |
| Kanto | S.S. ANNE | (2, 7) | Black Belt | 1 | `0x230C` |
| Kanto | S.S. ANNE | (1, 10) | IV Up | 1 | `0x2312` |
| Kanto | SAFARI ZONE | (33, 5) | Zinc | 1 | `0x22E3` |
| Kanto | SAFARI ZONE | (28, 9) | Metal Coat | 1 | `0x22E5` |
| Kanto | SAFARI ZONE | (13, 12) | IV Up | 1 | `0x22E1` |
| Kanto | SAFARI ZONE | (17, 13) | Sharp Beak | 1 | `0x22E8` |
| Kanto | SAFARI ZONE | (24, 15) | Ice Stone | 1 | `0x22DE` |
| Kanto | SAFARI ZONE | (37, 15) | X Sp. Atk | 1 | `0x22DF` |
| Kanto | SAFARI ZONE | (29, 17) | Quick Claw | 1 | `0x22E4` |
| Kanto | SAFARI ZONE | (36, 17) | Leaf Stone | 1 | `0x22E0` |
| Kanto | SAFARI ZONE | (31, 18) | Sun Stone | 1 | `0x22E2` |
| Kanto | SAFARI ZONE | (27, 24) | Repel | 1 | `0x22E7` |
| Kanto | SAFARI ZONE | (16, 27) | IV Up | 1 | `0x22E6` |
| Kanto | SEAFOAM ISLANDS | (11, 8) | Hyper Potion | 1 | `0x22EA` |
| Kanto | SEAFOAM ISLANDS | (24, 14) | Ether | 1 | `0x22EB` |
| Kanto | SEAFOAM ISLANDS | (18, 15) | Big Nugget | 1 | `0x22ED` |
| Kanto | SEAFOAM ISLANDS | (19, 18) | Water Stone | 1 | `0x22EC` |
| Kanto | SEAFOAM ISLANDS | (22, 19) | IV Up | 1 | `0x22EE` |
| Kanto | SILPH CO. | (24, 8) | Carbos | 1 | `0x2302` |
| Kanto | SILPH CO. | (4, 9) | Zinc | 1 | `0x22FC` |
| Kanto | SILPH CO. | (8, 10) | Heal Powder | 1 | `0x22F7` |
| Kanto | SILPH CO. | (3, 11) | Repel | 1 | `0x22FA` |
| Kanto | SILPH CO. | (30, 11) | Punching Glove | 1 | `0x2301` |
| Kanto | SILPH CO. | (0, 12) | Rare Candy | 1 | `0x2300` |
| Kanto | SILPH CO. | (4, 12) | Ultra Ball | 1 | `0x22F8` |
| Kanto | SILPH CO. | (2, 13) | Nugget | 1 | `0x22F9` |
| Kanto | SILPH CO. | (2, 14) | Green Shard | 1 | `0x22FE` |
| Kanto | SILPH CO. | (2, 15) | IV Up | 1 | `0x22F5` |
| Kanto | SILPH CO. | (5, 15) | Protein | 1 | `0x22F3` |
| Kanto | SILPH CO. | (1, 17) | Lax Incense | 1 | `0x22FF` |
| Kanto | SILPH CO. | (3, 17) | Thunder Stone | 1 | `0x22F4` |
| Kanto | SILPH CO. | (1, 18) | Black Belt | 1 | `0x22FD` |
| Kanto | SILPH CO. | (16, 18) | Rare Candy | 1 | `0x22F6` |
| Kanto | SILPH CO. | (30, 18) | Mental Herb | 1 | `0x22FB` |
| Kanto | VERMILION CITY | (33, 21) | Great Ball | 1 | `0x117F` |
| Kanto | VERMILION CITY | (26, 53) | Thunder Stone | 1 | `0x1180` |
| Kanto | VERMILION CITY | (29, 84) | Soft Sand | 1 | `0x1181` |
| Kanto | VICTORY ROAD | (14, 1) | Dragon Scale | 1 | `0x231F` |
| Kanto | VICTORY ROAD | (12, 3) | Thunder Stone | 1 | `0x231E` |
| Kanto | VICTORY ROAD | (17, 6) | Nugget | 1 | `0x2321` |
| Kanto | VICTORY ROAD | (38, 7) | Repel | 1 | `0x2324` |
| Kanto | VICTORY ROAD | (40, 7) | Ice Stone | 1 | `0x2322` |
| Kanto | VICTORY ROAD | (12, 9) | X Defense | 1 | `0x2325` |
| Kanto | VICTORY ROAD | (14, 13) | Smooth Rock | 1 | `0x2323` |
| Kanto | VICTORY ROAD | (25, 13) | Nugget | 1 | `0x2320` |
| Kanto | VIRIDIAN CITY | (17, 5) | Iron | 1 | `0x2326` |
| Kanto | VIRIDIAN FOREST | (40, 21) | Leaf Stone | 1 | `0x2327` |
| Kanto | VIRIDIAN FOREST | (21, 34) | Iron | 1 | `0x2329` |
| Kanto | VIRIDIAN FOREST | (5, 41) | Guard Spec. | 1 | `0x2328` |
| Kanto | VIRIDIAN FOREST | (49, 60) | Iron | 1 | `0x232A` |
| Sevii Islands | BERRY FOREST | (12, 5) | Hyper Potion | 1 | `0x2316` |
| Sevii Islands | BERRY FOREST | (27, 11) | Nugget | 1 | `0x2314` |
| Sevii Islands | BERRY FOREST | (12, 43) | Revive | 1 | `0x2315` |
| Sevii Islands | FIVE ISLE MEADOW | (12, 11) | IV Up | 1 | `0x227F` |
| Sevii Islands | FIVE ISLE MEADOW | (3, 22) | Big Pearl | 1 | `0x2280` |
| Sevii Islands | FOUR ISLAND | (5, 6) | Big Nugget | 1 | `0x228B` |
| Sevii Islands | FOUR ISLAND | (32, 19) | Big Nugget | 1 | `0x228A` |
| Sevii Islands | ICEFALL CAVE | (11, 7) | IV Up | 1 | `0x2287` |
| Sevii Islands | ICEFALL CAVE | (21, 7) | Never-Melt Ice | 1 | `0x2289` |
| Sevii Islands | ICEFALL CAVE | (10, 14) | X Sp. Atk | 1 | `0x2288` |
| Sevii Islands | ICEFALL CAVE | (12, 16) | Dragon Scale | 1 | `0x2286` |
| Sevii Islands | KINDLE ROAD | (15, 70) | Full Heal | 1 | `0x22A2` |
| Sevii Islands | KINDLE ROAD | (17, 103) | Calcium | 1 | `0x22A3` |
| Sevii Islands | KINDLE ROAD | (18, 114) | Protein | 1 | `0x22A1` |
| Sevii Islands | LOST CAVE | (5, 2) | Silk Scarf | 1 | `0x227A` |
| Sevii Islands | LOST CAVE | (5, 5) | Lax Incense | 1 | `0x227B` |
| Sevii Islands | LOST CAVE | (5, 5) | Sea Incense | 1 | `0x227C` |
| Sevii Islands | LOST CAVE | (5, 5) | Repel | 1 | `0x227D` |
| Sevii Islands | LOST CAVE | (5, 5) | Thunder Stone | 1 | `0x227E` |
| Sevii Islands | MEMORIAL PILLAR | (4, 47) | Metal Coat | 1 | `0x2281` |
| Sevii Islands | MT. EMBER | (13, 6) | IV Up | 1 | `0x2294` |
| Sevii Islands | MT. EMBER | (38, 10) | Fire Stone | 1 | `0x2292` |
| Sevii Islands | MT. EMBER | (48, 20) | Master Ball | 1 | `0x2291` |
| Sevii Islands | OUTCAST ISLAND | (11, 16) | Big Pearl | 1 | `0x2305` |
| Sevii Islands | ROCKET WAREHOUSE | (17, 3) | Toxic Orb | 1 | `0x2284` |
| Sevii Islands | ROCKET WAREHOUSE | (4, 5) | Upgrade | 1 | `0x2285` |
| Sevii Islands | ROCKET WAREHOUSE | (1, 16) | Big Nugget | 1 | `0x2283` |
| Sevii Islands | ROCKET WAREHOUSE | (8, 25) | Big Nugget | 1 | `0x2282` |
| Sevii Islands | RUIN VALLEY | (19, 11) | X Sp. Atk | 1 | `0x2306` |
| Sevii Islands | RUIN VALLEY | (43, 32) | Sun Stone | 1 | `0x2308` |
| Sevii Islands | RUIN VALLEY | (5, 33) | Green Shard | 1 | `0x2307` |
| Sevii Islands | SEVAULT CANYON | (6, 4) | Lucky Punch | 1 | `0x22EF` |
| Sevii Islands | SEVAULT CANYON | (17, 23) | Ice Stone | 1 | `0x22F2` |
| Sevii Islands | SEVAULT CANYON | (7, 38) | Revive | 1 | `0x22F1` |
| Sevii Islands | SEVAULT CANYON | (18, 45) | King's Rock | 1 | `0x22F0` |
| Sevii Islands | THREE ISLAND | (18, 17) | Rare Candy | 1 | `0x2318` |
| Sevii Islands | TWO ISLAND | (39, 16) | Ether | 1 | `0x231D` |
| Sevii Islands | WATER PATH | (17, 19) | Nest Ball | 1 | `0x230A` |
| Sevii Islands | WATER PATH | (17, 87) | Dragon Scale | 1 | `0x2309` |
