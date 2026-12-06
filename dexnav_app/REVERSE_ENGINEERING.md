# Pokémon Quetzal / Moemon Quetzal — Full ROM Reverse Engineering Reference

ROM: `/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba` (`33,554,432` bytes)

## Core Engine Tables
- **`gScriptCmdTable`**: `0x082be9d0` (`0x25` = `ScrCmd_special @ 0x080de621`, `0x26` = `ScrCmd_specialvar @ 0x080de641`)
- **`gSpecials`**: `0x082bee04`
- **`gMonFrontPicTable` candidates**: `0x084e6ed4`, `0x084ffd80`
- **`gMonPaletteTable` candidates**: `0x084eb38c`, `0x084f51f8`, `0x084f70c8`
- **Key Engine Functions**:
  - `FlagGet`: `0x080e4800` | `FlagSet`: `0x080e4788` | `FlagClear`: `0x080e47d8`
  - `CalculatePlayerPartyCount`: `0x0809fbcc` | `GetMonData`: `0x0809eae8`
  - `GetSpeciesType`: `0x080a5e00` | `SpeciesToNatDex`: `0x080a27b0` / `0x080a4f8c`
  - `IsSpeciesLegendaryOrMythical`: `0x081bab98`
  - `CreateEventLegalEnemyMon` (`special 0x01EE`): `0x0809d619`
  - `IsSpecialModeActive`: `0x082624fc`

---

## Legendary & Static Spawn Specials (`gSpecials[0x021D..0x02A0]`)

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

---

## All Static / Legendary Map Objects (`boss_pokemon` DB)

| Species | Lv | Map | Coords | Hide Flag | Script | Kind |
|---|---|---|---|---|---|---|
| #100 Voltorb | 25 | NEW MAUVILLE (24,53) | (25,18) | `0x3CE` | `0x31fec8` | `static_wild` |
| #100 Voltorb | 25 | NEW MAUVILLE (24,53) | (6,11) | `0x3CF` | `0x31ff1a` | `static_wild` |
| #100 Voltorb | 25 | NEW MAUVILLE (24,53) | (13,10) | `0x3D0` | `0x31ff6c` | `static_wild` |
| #100 Voltorb | 25 | NEW MAUVILLE (24,53) | (16,22) | `0x1E1` | `0x31ffbe` | `static_wild` |
| #100 Voltorb | 25 | NEW MAUVILLE (24,53) | (17,10) | `0x1E2` | `0x320010` | `static_wild` |
| #100 Voltorb | 25 | NEW MAUVILLE (24,53) | (2,11) | `0x1E3` | `0x320062` | `static_wild` |
| #101 Electrode | 30 | AQUA HIDEOUT (24,24) | (16,9) | `0x3D1` | `0x31b89b` | `static_wild` |
| #101 Electrode | 30 | AQUA HIDEOUT (24,24) | (16,10) | `0x3D2` | `0x31b8ed` | `static_wild` |
| #101 Electrode | 30 | ROCKET HIDEOUT (35,22) | (11,9) | `0x10C3` | `0x3ea111` | `static_wild` |
| #101 Electrode | 30 | ROCKET HIDEOUT (35,22) | (11,12) | `0x10C4` | `0x3ea111` | `static_wild` |
| #101 Electrode | 30 | ROCKET HIDEOUT (35,22) | (11,15) | `0x10C5` | `0x3ea111` | `static_wild` |
| #144 Articuno | 30 | SHOAL CAVE (24,83) | (8,7) | `0x264` | `0x32274c` | `special_01ee` |
| #145 Zapdos | 30 | NEW MAUVILLE (24,53) | (34,5) | `0x267` | `0x3200e7` | `special_01ee` |
| #146 Moltres | 30 | MT. CHIMNEY (24,12) | (31,5) | `0x26A` | `0x31673a` | `special_01ee` |
| #150 Mewtwo | 70 | VICTORY ROAD (24,44) | (42,6) | `0x26D` | `0x31e7ae` | `special_01ee` |
| #243 Raikou | 30 | ROUTE 119 (0,34) | (7,4) | `0x273` | `0x2d9b43` | `special_01ee` |
| #244 Entei | 30 | JAGGED PASS (24,13) | (18,21) | `0x270` | `0x317e13` | `special_01ee` |
| #245 Suicune | 30 | ROUTE 130 (0,45) | (38,3) | `0x276` | `0x2dcd58` | `special_01ee` |
| #249 Lugia | 70 | NAVEL ROCK (26,87) | (11,13) | `0x320` | `0x356c5a` | `special_01ee` |
| #249 Lugia | 50 | ROUTE 128 (35,115) | (29,7) | `0x105F` | `0x40118a` | `static_wild` |
| #250 Ho-Oh | 70 | NAVEL ROCK (26,75) | (12,10) | `0x0` | `0x356b27` | `special_01ee` |
| #250 Ho-Oh | 50 | UNDERWATER (35,91) | (10,1) | `0x1060` | `0x3fb8be` | `static_wild` |
| #250 Ho-Oh | 50 | UNDERWATER (35,92) | (10,1) | `0x1060` | `0x3fb8be` | `static_wild` |
| #251 Celebi | 30 | PETALBURG WOODS (24,11) | (16,26) | `0x279` | `0x31558a` | `special_01ee` |
| #352 Kecleon | 30 | ROUTE 119 (0,34) | (31,6) | `0x3DD` | `0x360578` | `static_wild` |
| #352 Kecleon | 30 | ROUTE 119 (0,34) | (25,15) | `0x3DE` | `0x360585` | `static_wild` |
| #352 Kecleon | 30 | ROUTE 120 (0,35) | (14,92) | `0x0` | `0x2da974` | `static_wild` |
| #352 Kecleon | 30 | ROUTE 120 (0,35) | (13,15) | `0x3CC` | `0x2daa8e` | `static_wild` |
| #352 Kecleon | 30 | ROUTE 120 (0,35) | (20,11) | `0x3D6` | `0x360537` | `static_wild` |
| #352 Kecleon | 30 | ROUTE 120 (0,35) | (27,2) | `0x3D9` | `0x360544` | `static_wild` |
| #352 Kecleon | 30 | ROUTE 120 (0,35) | (4,77) | `0x3DA` | `0x360551` | `static_wild` |
| #352 Kecleon | 30 | ROUTE 120 (0,35) | (7,51) | `0x3DC` | `0x36056b` | `static_wild` |
| #352 Kecleon | 30 | ROUTE 120 (0,35) | (19,48) | `0x3DB` | `0x36055e` | `static_wild` |
| #377 Regirock | 40 | DESERT RUINS (24,6) | (8,7) | `0x3A7` | `0x314962` | `static_wild` |
| #378 Regice | 40 | ISLAND CAVE (24,67) | (8,7) | `0x3A8` | `0x321a1b` | `static_wild` |
| #379 Registeel | 40 | ANCIENT TOMB (24,68) | (8,7) | `0x3A9` | `0x321cfb` | `static_wild` |
| #382 Kyogre | 70 | MARINE CAVE (24,103) | (9,26) | `0x0` | `0x3247dd` | `static_wild` |
| #383 Groudon | 70 | TERRA CAVE (24,105) | (17,26) | `0x0` | `0x3248b3` | `static_wild` |
| #384 Rayquaza | 50 | SKY PILLAR (24,85) | (14,6) | `0x50` | `0x322893` | `static_wild` |
| #386 Deoxys | 50 | BIRTH ISLAND (26,58) | (15,12) | `0x2FC` | `0x35585a` | `special_01ee` |
| #473 Mamoswine | 45 | ROUTE 132 (34,92) | (22,21) | `0x1493` | `0x3dbab8` | `static_wild` |
| #480 Uxie | 30 | ROUTE 120 (0,35) | (15,20) | `0x283` | `0x2dade8` | `special_01ee` |
| #481 Mesprit | 30 | ROUTE 120 (0,35) | (27,74) | `0x286` | `0x2daed2` | `special_01ee` |
| #482 Azelf | 30 | ROUTE 120 (0,35) | (4,83) | `0x289` | `0x2dafbc` | `special_01ee` |
| #483 Dialga | 70 | METEOR FALLS (24,1) | (21,20) | `0x28C` | `0x3133a6` | `special_01ee` |
| #483 Dialga | 70 | MT. PYRE (24,22) | (20,4) | `0x28C` | `0x31a082` | `special_01ee` |
| #484 Palkia | 70 | METEOR FALLS (24,2) | (13,22) | `0x28F` | `0x313cc5` | `special_01ee` |
| #484 Palkia | 70 | MT. PYRE (24,22) | (26,4) | `0x28F` | `0x31a167` | `special_01ee` |
| #485 Heatran | 30 | MAGMA HIDEOUT (24,90) | (13,3) | `0x292` | `0x323769` | `special_01ee` |
| #486 Regigigas | 100 | SEALED CHAMBER (24,72) | (10,12) | `0x295` | `0x322251` | `special_01ee` |
| #487 Giratina | 70 | MT. PYRE (24,20) | (11,10) | `0x298` | `0x3196ec` | `special_01ee` |
| #488 Cresselia | 50 | METEOR FALLS (24,0) | (2,6) | `0x29B` | `0x312b4f` | `special_01ee` |
| #490 Manaphy | 30 | UNDERWATER (0,51) | (45,69) | `0x29E` | `0x2dd179` | `special_01ee` |
| #492 Shaymin | 15 | ROUTE 104 (0,19) | (9,21) | `0x2A4` | `0x2d19ee` | `special_01ee` |
| #494 Victini | 20 | SLATEPORT CITY (0,1) | (33,55) | `0xB7C` | `0x2c1037` | `special_01ee` |
| #638 Cobalion | 30 | ROUTE 115 (0,30) | (28,22) | `0xB7F` | `0x2d7b26` | `special_01ee` |
| #639 Terrakion | 30 | ROUTE 111 (0,26) | (25,30) | `0xB82` | `0x2d5ebc` | `special_01ee` |
| #640 Virizion | 30 | ROUTE 123 (0,38) | (80,4) | `0xB85` | `0x2dbc84` | `special_01ee` |
| #641 Tornadus | 30 | ROUTE 119 (0,34) | (11,101) | `0xB88` | `0x2d9c28` | `special_01ee` |
| #642 Thundurus | 30 | ROUTE 119 (0,34) | (13,90) | `0xB8B` | `0x2d9d08` | `special_01ee` |
| #643 Reshiram | 70 | SKY PILLAR (24,85) | (12,6) | `0xB8E` | `0x3229e8` | `special_01ee` |
| #644 Zekrom | 70 | SKY PILLAR (24,85) | (16,6) | `0xB91` | `0x322ac8` | `special_01ee` |
| #645 Landorus | 30 | ROUTE 123 (0,38) | (14,7) | `0xB94` | `0x2dbd64` | `special_01ee` |
| #646 Kyurem | 70 | SHOAL CAVE (24,47) | (22,20) | `0xB97` | `0x31f4ad` | `special_01ee` |
| #647 Keldeo | 30 | SAFARI ZONE (26,2) | (20,17) | `0xB9A` | `0x3275a3` | `special_01ee` |
| #648 Meloetta | 30 | RUSTBORO CITY (0,3) | (26,50) | `0xB9D` | `0x2c4f5c` | `special_01ee` |
| #649 Genesect | 15 | RUSTBORO CITY (11,1) | (10,2) | `0xBA0` | `0x2f79a1` | `special_01ee` |
| #716 Xerneas | 70 | SAFARI ZONE (26,3) | (18,16) | `0xBA3` | `0x327788` | `special_01ee` |
| #717 Yveltal | 70 | MT. PYRE (24,22) | (36,23) | `0xBA6` | `0x31a247` | `special_01ee` |
| #719 Diancie | 20 | GRANITE CAVE (24,10) | (5,7) | `0xBAC` | `0x314ec8` | `special_01ee` |
| #720 Hoopa | 30 | ABANDONED SHIP (24,61) | (5,4) | `0xBAF` | `0x320ad6` | `special_01ee` |
| #721 Volcanion | 30 | LAVARIDGE TOWN (0,12) | (4,3) | `0xBB2` | `0x2cea5c` | `special_01ee` |
| #772 Type: Null | 30 | AQUA HIDEOUT (24,24) | (27,10) | `0x2AD` | `0x31b9f0` | `special_01ee` |
| #785 Tapu Koko | 70 | MAUVILLE CITY (0,2) | (16,7) | `0xBB5` | `0x2c3467` | `special_01ee` |
| #786 Tapu Lele | 70 | MOSSDEEP CITY (0,6) | (33,17) | `0xBB8` | `0x2c8c31` | `special_01ee` |
| #787 Tapu Bulu | 70 | VERDANTURF TOWN (0,14) | (13,8) | `0xBBB` | `0x2cf9af` | `special_01ee` |
| #788 Tapu Fini | 70 | SOOTOPOLIS CITY (0,7) | (28,44) | `0xBBE` | `0x2ca683` | `special_01ee` |
| #789 Cosmog | 70 | FARAWAY ISLAND (26,56) | (2,37) | `0x0` | `0x355502` | `special_01ee` |
| #793 Nihilego | 70 | UNDERWATER (24,70) | (12,45) | `0xBCD` | `0x321fc5` | `special_01ee` |
| #794 Buzzwole | 70 | ROUTE 120 (0,35) | (34,27) | `0xBD0` | `0x2db0a1` | `special_01ee` |
| #795 Pheromosa | 70 | ROUTE 111 (0,26) | (34,61) | `0xBD3` | `0x2d5fa1` | `special_01ee` |
| #797 Celesteela | 70 | MOSSDEEP CITY (0,6) | (64,17) | `0xBD9` | `0x2c8d11` | `special_01ee` |
| #798 Kartana | 70 | ROUTE 102 (0,17) | (27,4) | `0xBDC` | `0x2d06ae` | `special_01ee` |
| #799 Guzzlord | 70 | ABANDONED SHIP (24,54) | (10,6) | `0xBDF` | `0x3202f0` | `special_01ee` |
| #800 Necrozma | 70 | BIRTH ISLAND (26,58) | (15,12) | `0xBE2` | `0x355966` | `special_01ee` |
| #803 Poipole | 25 | METEOR FALLS (24,0) | (27,8) | `0xBEB` | `0x312c2f` | `special_01ee` |
| #805 Stakataka | 70 | CAVE OF ORIGIN (24,37) | (9,8) | `0xBF1` | `0x31d768` | `special_01ee` |
| #806 Blacephalon | 70 | FIERY PATH (24,14) | (7,30) | `0xBF4` | `0x3185ce` | `special_01ee` |
| #807 Zeraora | 70 | ROUTE 103 (0,18) | (59,7) | `0xBF7` | `0x2d0d0d` | `special_01ee` |
| #808 Meltan | 25 | DESERT UNDERPASS (24,98) | (132,10) | `0xBFA` | `0x3244a9` | `special_01ee` |
| #888 Zacian | 70 | BATTLE FRONTIER (26,18) | (11,12) | `0xC00` | `0x335480` | `special_01ee` |
| #889 Zamazenta | 70 | BATTLE FRONTIER (26,22) | (14,8) | `0xC03` | `0x339ba6` | `special_01ee` |
| #890 Eternatus | 70 | ARTISAN CAVE (24,99) | (16,46) | `0xC06` | `0x3245ec` | `special_01ee` |
| #891 Kubfu | 20 | ROUTE 116 (0,31) | (72,6) | `0xC09` | `0x2d8105` | `special_01ee` |
| #894 Regieleki | 40 | DESERT RUINS (24,6) | (8,7) | `0xC12` | `0x3149fa` | `special_01ee` |
| #894 Regieleki | 40 | ISLAND CAVE (24,67) | (8,7) | `0xC12` | `0x321ab3` | `special_01ee` |
| #894 Regieleki | 40 | ANCIENT TOMB (24,68) | (8,7) | `0xC12` | `0x321d93` | `special_01ee` |
| #895 Regidrago | 40 | DESERT RUINS (24,6) | (8,7) | `0xC15` | `0x314ada` | `special_01ee` |
| #895 Regidrago | 40 | ISLAND CAVE (24,67) | (8,7) | `0xC15` | `0x321b93` | `special_01ee` |
| #895 Regidrago | 40 | ANCIENT TOMB (24,68) | (8,7) | `0xC15` | `0x321e73` | `special_01ee` |
| #896 Glastrier | 30 | SHOAL CAVE (24,48) | (10,12) | `0xC18` | `0x31f6e4` | `special_01ee` |
| #897 Spectrier | 30 | MT. PYRE (24,19) | (6,11) | `0xC1B` | `0x3194d9` | `special_01ee` |
| #898 Calyrex | 30 | ROUTE 116 (0,31) | (19,4) | `0xC1E` | `0x2d81e5` | `special_01ee` |
| #975 Articuno | 30 | ROUTE 113 (0,28) | (31,8) | `0x2B3` | `0x2d7009` | `special_01ee` |
| #976 Zapdos | 30 | ROUTE 110 (0,25) | (34,47) | `0x2B6` | `0x2d4394` | `special_01ee` |
| #977 Moltres | 30 | ROUTE 113 (0,28) | (76,5) | `0x2B9` | `0x2d70e9` | `special_01ee` |
| #1139 Zygarde | 70 | ARTISAN CAVE (24,99) | (36,8) | `0xBA9` | `0x3246cc` | `special_01ee` |
| #1183 Magearna | 70 | ROUTE 114 (20,2) | (3,4) | `0xBE5` | `0x311e69` | `special_01ee` |
| #1204 Zarude | 50 | PETALBURG WOODS (24,11) | (42,11) | `0xC0F` | `0x315672` | `special_01ee` |
| #1213 Enamorus | 70 | EVER GRANDE CITY (16,10) | (15,6) | `0xC21` | `0x31010b` | `special_01ee` |
| #1330 Wo-Chien | 70 | PETALBURG WOODS (24,11) | (13,18) | `0xC24` | `0x315752` | `special_01ee` |
| #1331 Chien-Pao | 70 | SHOAL CAVE (24,47) | (3,5) | `0xC27` | `0x31f58d` | `special_01ee` |
| #1332 Ting-Lu | 70 | ROUTE 111 (0,26) | (28,80) | `0xC2A` | `0x2d6081` | `special_01ee` |
| #1333 Chi-Yu | 70 | MAGMA HIDEOUT (24,91) | (17,20) | `0xC2D` | `0x323b75` | `special_01ee` |
| #1336 Koraidon | 70 | ROUTE 110 (0,25) | (14,53) | `0xC30` | `0x2d4479` | `special_01ee` |
| #1337 Miraidon | 70 | ROUTE 110 (0,25) | (14,53) | `0xC33` | `0x2d4559` | `special_01ee` |
| #1338 Walking Wake | 30 | SAFARI ZONE (26,0) | (28,10) | `0xC36` | `0x32737b` | `special_01ee` |
| #1339 Iron Leaves | 30 | SAFARI ZONE (26,13) | (16,9) | `0xC39` | `0x32d20d` | `special_01ee` |
| #1357 Okidogi | 70 | ROUTE 121 (0,36) | (29,5) | `0xC3F` | `0x2db812` | `special_01ee` |
| #1358 Munkidori | 70 | ROUTE 104 (0,19) | (32,47) | `0xC3C` | `0x2d1ace` | `special_01ee` |
| #1359 Fezandipiti | 70 | ROUTE 114 (0,29) | (6,47) | `0xC42` | `0x2d765c` | `special_01ee` |
| #1360 Ogerpon | 70 | ROUTE 103 (0,18) | (5,3) | `0xC45` | `0x2d0ded` | `special_01ee` |
| #1373 Gouging Fire | 30 | FIERY PATH (24,14) | (26,21) | `0xC71` | `0x3186ae` | `special_01ee` |
| #1374 Raging Bolt | 30 | SAFARI ZONE (26,1) | (16,28) | `0xC74` | `0x32748f` | `special_01ee` |
| #1375 Iron Boulder | 30 | SAFARI ZONE (26,12) | (10,9) | `0xC77` | `0x32d10b` | `special_01ee` |
| #1376 Iron Crown | 30 | ROUTE 114 (0,29) | (7,7) | `0xC7A` | `0x2d773c` | `special_01ee` |
| #1377 Terapagos | 70 | CAVE OF ORIGIN (24,42) | (4,5) | `0xC48` | `0x31d97a` | `special_01ee` |
| #1378 Pecharunt | 70 | MT. PYRE (24,21) | (9,9) | `0xC7D` | `0x319b0c` | `special_01ee` |
