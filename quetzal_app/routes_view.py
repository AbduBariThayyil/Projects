"""Optimal Multi-Catch Legendaries Sweep Plans and National Pokédex Route Cleanup Planner."""

import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .save_sync import SaveSnapshot
from .theme import DB_PATH

FOSSIL_NAMES = {
    "Omanyte", "Omastar", "Kabuto", "Kabutops", "Aerodactyl", "Lileep", "Cradily",
    "Anorith", "Armaldo", "Cranidos", "Rampardos", "Shieldon", "Bastiodon",
    "Tirtouga", "Carracosta", "Archen", "Archeops", "Tyrunt", "Tyrantrum",
    "Amaura", "Aurorus", "Dracozolt", "Arctozolt", "Dracovish", "Arctovish",
}


def _gen_of(nat: int, name: str) -> int:
    if "-Alola" in name or "Alolan" in name:
        return 7
    if "-Galar" in name or "Galarian" in name or "-Hisui" in name or "Hisuian" in name:
        return 8
    if "-Paldea" in name or "Paldean" in name:
        return 9
    if nat <= 151:
        return 1
    if nat <= 251:
        return 2
    if nat <= 386:
        return 3
    if nat <= 493:
        return 4
    if nat <= 649:
        return 5
    if nat <= 721:
        return 6
    if nat <= 809:
        return 7
    if nat <= 905:
        return 8
    return 9


# Optimal Hoenn-focused multi-catch sweeps with concrete slot specs (Slot 6 stays empty unless
# strictly forced by an event rule; zero moves edited on Lv.100 / Box 45 Pokémon).
SWEEP_PLANS: List[Dict[str, Any]] = [
    {
        "id": "sweep_1_psychic_utility",
        "title": "Sweep 1 · Psychic, Moonlight, Sing & Tera",
        "subtitle": "Clears Uxie, Mesprit, Azelf, Cresselia, Meloetta, and Terapagos with one core team.",
        "slot_rule": "5 Pokémon + Slot 6 Empty (zero edits to Lv.100 / Box 45)",
        "squad_legs": [
            {
                "label": "Core 5 (Uxie → Mesprit → Azelf → Cresselia → Terapagos)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"wild_move": "Moonlight", "type": "Psychic", "action": "Knows Moonlight natively @ Lv.1 · Summary → Moves: Tera Blast"},
                    {"type": "Psychic", "action": "Summary → Moves: Tera Blast"},
                    {"type": "Psychic", "action": "Summary → Moves: Tera Blast"},
                    {"type": "Psychic", "action": "Summary → Moves: Tera Blast"},
                    {"type": "Psychic", "action": "Summary → Moves: Tera Blast"},
                ],
            },
            {
                "label": "Quick Swap for Step 5 (Meloetta @ Rustboro City — BF Unlocked)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"wild_move": "Sing", "action": "Already knows Sing natively @ Lv.1 (keep any 4 safe picks from Core 5 in Slots 2–5)"},
                ],
            },
        ],
        "steps": [
            {"name": "Uxie", "map": "ROUTE 120", "note": "Northern bridge lake · Bring Core 5 (Slot 6 empty)."},
            {"name": "Mesprit", "map": "ROUTE 120", "note": "Southern lake · Same Core 5."},
            {"name": "Azelf", "map": "ROUTE 120", "note": "Western lake · Same Core 5."},
            {"name": "Cresselia", "map": "METEOR FALLS", "note": "Deepest room past waterfall · Same Core 5 (Lunatone has Moonlight)."},
            {"name": "Meloetta", "map": "RUSTBORO CITY", "note": "Scott BF check · Put Jigglypuff (Sing Lv.1) in Slot 1."},
            {"name": "Terapagos", "map": "CAVE OF ORIGIN", "note": "Sootopolis · Same Core 5 (all 5 know Tera Blast)."},
        ],
    },
    {
        "id": "sweep_2_poison_pecha",
        "title": "Sweep 2 · Poison, Toxic, Grass & Pecha Chain",
        "subtitle": "Clears Poipole, Naganadel, Loyal Three, Ogerpon, and Pecharunt right in Hoenn.",
        "slot_rule": "5 Pokémon + Slot 6 Empty (zero edits to Lv.100 / Box 45)",
        "squad_legs": [
            {
                "label": "Leg A: Poison + Toxic Squad (Poipole → Naganadel → Loyal Three)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"wild_move": "Toxic", "type": "Poison", "action": "Knows Toxic natively @ Lv.26"},
                    {"type": "Poison", "action": "Summary → Moves: Toxic"},
                    {"type": "Poison", "action": "Summary → Moves: Toxic"},
                    {"type": "Poison", "action": "Summary → Moves: Toxic"},
                    {"type": "Poison", "action": "Summary → Moves: Toxic"},
                ],
            },
            {
                "label": "Leg B: Ogerpon & Pecharunt Finishers",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"fixed": "Okidogi", "action": "Caught in Leg A · Give Pecha Berry for Pecharunt"},
                    {"fixed": "Munkidori", "action": "Caught in Leg A · Give Pecha Berry for Pecharunt"},
                    {"fixed": "Fezandipiti", "action": "Caught in Leg A · Give Pecha Berry for Pecharunt"},
                    {"recatch_or_type": ("Shaymin", "Grass"), "action": "Swap to any Poison for Pecharunt"},
                    {"recatch_or_type": ("Tapu Bulu", "Grass"), "action": "Swap to any Poison for Pecharunt"},
                ],
            },
        ],
        "steps": [
            {"name": "Poipole", "map": "METEOR FALLS", "note": "Entrance chamber · Bring Leg A (5 Poison)."},
            {"name": "Naganadel", "map": "METEOR FALLS", "note": "Give Poipole Odd Incense and level up."},
            {"name": "Munkidori", "map": "ROUTE 104", "note": "Near Petalburg Woods · Leg A (all 5 know Toxic)."},
            {"name": "Okidogi", "map": "SAFARI ZONE", "note": "Safari Zone entrance · Leg A (all 5 know Toxic)."},
            {"name": "Fezandipiti", "map": "METEOR FALLS", "note": "Meteor Falls entrance · Leg A (all 5 know Toxic)."},
            {"name": "Ogerpon", "map": "ROUTE 103", "note": "Leg B: Okidogi, Munkidori, Fezandipiti + Shaymin & Tapu Bulu (or Grass PC)."},
            {"name": "Pecharunt", "map": "MT. PYRE", "note": "Interior (24,21) · Hold Pecha Berries on Okidogi/Munkidori/Fezandipiti + 2 Poison."},
        ],
    },
    {
        "id": "sweep_3_regi_chain",
        "title": "Sweep 3 · Sealed Chamber & Full Regi Titan Chain",
        "subtitle": "Unlocks all 6 Regis in one straight progression using exact Altering Cave / PC slots.",
        "slot_rule": "Sealed Chamber uses Wailord (1) + Relicanth (6); Regieleki/Regidrago/Regigigas use 5 slots",
        "squad_legs": [
            {
                "label": "Leg A: Sealed Chamber + Regirock / Regice / Registeel",
                "slot6": "Relicanth (Strictly Required by Sealed Chamber)",
                "slots": [
                    {"species": "Wailord", "action": "Put strictly in Slot 1 (evolve Wailmer Lv.40 if needed)"},
                    {"type": "Ground", "action": "Teach Dig + Rock Smash"},
                    {"type": "Water", "action": "Teach Surf + Dive"},
                    {"type": "Electric", "action": "Teach Flash"},
                    {"species": "Relicanth", "action": "Move to Slot 6 inside Sealed Chamber"},
                ],
            },
            {
                "label": "Leg B: Regieleki (Slots 1–5)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"fixed": "Regirock", "action": "Caught in Leg A"},
                    {"fixed": "Regice", "action": "Caught in Leg A"},
                    {"fixed": "Registeel", "action": "Caught in Leg A"},
                    {"recatch_or_type": ("Zapdos", "Electric"), "action": "Electric unlock slot 4"},
                    {"recatch_or_type": ("Raikou", "Electric"), "action": "Electric unlock slot 5"},
                ],
            },
            {
                "label": "Leg C: Regidrago → Regigigas",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"fixed": "Regirock", "action": "Level to 100 for Regigigas"},
                    {"fixed": "Regice", "action": "Level to 100 for Regigigas"},
                    {"fixed": "Registeel", "action": "Level to 100 for Regigigas"},
                    {"recatch_or_type": ("Rayquaza", "Dragon"), "action": "Swap to Lv.100 Regieleki after catching it"},
                    {"recatch_or_type": ("Latios", "Dragon"), "action": "Swap to Lv.100 Regidrago after catching it"},
                ],
            },
        ],
        "steps": [
            {"name": "Regirock", "map": "ROUTE 111", "note": "Desert Ruins · 2 left, 2 down, Rock Smash."},
            {"name": "Regice", "map": "ROUTE 105", "note": "Island Cave · Read inscription, walk flush clockwise, read again."},
            {"name": "Registeel", "map": "ROUTE 120", "note": "Ancient Tomb · Center room, use Flash."},
            {"name": "Regieleki", "map": "ROUTE 111", "note": "Desert Ruins · Bring Leg B."},
            {"name": "Regidrago", "map": "ROUTE 111", "note": "Desert Ruins · Bring Leg C."},
            {"name": "Regigigas", "map": "ROUTE 133", "note": "Deep trench (Dive) · All 5 Regis Lv.100 in Slots 1–5."},
        ],
    },
    {
        "id": "sweep_4_fire_water_fossil_theft",
        "title": "Sweep 4 · Fire/Water/Thief/Fossil/Ghost Utility",
        "subtitle": "Exact 5-mon squads for Victini, Manaphy, Volcanion, Hoopa, Genesect, Diancie & Marshadow.",
        "slot_rule": "5 Pokémon + Slot 6 Empty (zero edits to Lv.100 / Box 45)",
        "squad_legs": [
            {
                "label": "Victini (Slateport Lighthouse · Keep 1,000,000+ Money)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"recatch_or_type": ("Moltres", "Fire"), "action": "Fire Slot 1"},
                    {"recatch_or_type": ("Ho-Oh", "Fire"), "action": "Fire Slot 2"},
                    {"recatch_or_type": ("Entei", "Fire"), "action": "Fire Slot 3"},
                    {"recatch_or_type": ("Heatran", "Fire"), "action": "Fire Slot 4"},
                    {"type": "Fire", "action": "Fire Slot 5"},
                ],
            },
            {
                "label": "Manaphy → Volcanion (Water + Scald; hatch 30 Eggs first)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"type": "Water", "action": "Summary → Moves: Scald"},
                    {"type": "Water", "action": "Summary → Moves: Scald"},
                    {"type": "Water", "action": "Summary → Moves: Scald"},
                    {"type": "Water", "action": "Summary → Moves: Scald"},
                    {"type": "Water", "action": "Summary → Moves: Scald"},
                ],
            },
            {
                "label": "Hoopa (Thief Squad @ Abandoned Ship)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"species": "Bombirdier", "action": "Catch 5× Bombirdier @ ROUTE 120 (all know Thief natively @ Lv.7!)"},
                ],
            },
            {
                "label": "Genesect / Diancie / Marshadow",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"fossil": 5, "action": "Genesect @ Devon Corp HQ (5 Fossils from PC/Mirage Tower)"},
                    {"species": "Carbink", "action": "Diancie @ Granite Cave: Catch 5× Carbink"},
                    {"type": "Ghost", "action": "Marshadow @ Mt. Pyre: 5 Ghost picks"},
                ],
            },
        ],
        "steps": [
            {"name": "Victini", "map": "SLATEPORT CITY", "note": "Lighthouse · 1M Money + Victini 5-Fire squad."},
            {"name": "Manaphy", "map": "SOOTOPOLIS CITY", "note": "Underwater chamber · 30 Eggs hatched + 5 Water."},
            {"name": "Phione", "map": "ROUTE 117", "note": "Day Care · Breed Manaphy + Ditto (Desert Underpass)."},
            {"name": "Volcanion", "map": "LAVARIDGE TOWN", "note": "Hot springs · Same 5 Water knowing Scald."},
            {"name": "Hoopa", "map": "ABANDONED SHIP", "note": "Storage Room · 5× Bombirdier (Thief Lv.7)."},
            {"name": "Genesect", "map": "RUSTBORO CITY", "note": "Devon Corp HQ · 5 Fossil Pokémon."},
            {"name": "Diancie", "map": "GRANITE CAVE", "note": "Steven's room · 5× Carbink."},
            {"name": "Marshadow", "map": "MT. PYRE", "note": "Top interior gravestone · 5 Ghost Pokémon."},
        ],
    },
    {
        "id": "sweep_5_regional_generations",
        "title": "Sweep 5 · Sinnoh, Unova, Kalos & Galar Trios",
        "subtitle": "Exact Gen 4–8 teams paired with required Trainer Avatars (Lucas, N, Calem).",
        "slot_rule": "5 Pokémon + Slot 6 Empty (Zygarde forces 6 Gen 6 Pokémon)",
        "squad_legs": [
            {
                "label": "Sinnoh Trio (Dialga/Palkia/Giratina) · Set Avatar: Lucas / Dawn / Cynthia",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"recatch_or_type": ("Heatran", "Fire", 4), "action": "Already unlocked"},
                    {"recatch_or_type": ("Shaymin", "Grass", 4), "action": "Already unlocked"},
                    {"fixed": "Uxie", "action": "From Sweep 1"},
                    {"fixed": "Mesprit", "action": "From Sweep 1"},
                    {"fixed": "Azelf", "action": "From Sweep 1"},
                ],
            },
            {
                "label": "Unova Swords (Cobalion / Terrakion / Virizion) + Keldeo + Weather Trio",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"gen": 5, "type": "Steel", "action": "5× Gen 5 Steel → Cobalion (@ Route 115)"},
                    {"gen": 5, "type": "Rock", "action": "5× Gen 5 Rock → Terrakion (@ Route 111)"},
                    {"gen": 5, "type": "Grass", "action": "5× Gen 5 Grass → Virizion (@ Route 123)"},
                    {"gen": 5, "type": "Flying", "action": "5× Gen 5 Flying → Tornadus (@ Route 119)"},
                    {"gen": 5, "type": "Electric", "action": "5× Gen 5 Electric → Thundurus (@ Route 119)"},
                ],
            },
            {
                "label": "Enamorus (@ Ever Grande City)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"fixed": "Tornadus", "action": "Caught above"},
                    {"fixed": "Thundurus", "action": "Caught above"},
                    {"fixed": "Landorus", "action": "5× Gen 5 Ground + 100 Berries (@ Route 123)"},
                    {"recatch_or_type": ("Tapu Lele", "Fairy"), "action": "Fairy Slot 4"},
                    {"recatch_or_type": ("Tapu Fini", "Fairy"), "action": "Fairy Slot 5"},
                ],
            },
            {
                "label": "Galar Steeds (Glastrier → Spectrier → Calyrex)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"gen": 8, "type": "Ice", "action": "5× Gen 8 Ice → Glastrier (@ Shoal Cave)"},
                    {"gen": 8, "type": "Ghost", "action": "5× Gen 8 Ghost → Spectrier (@ Mt. Pyre)"},
                    {"gen": 8, "type": "Psychic", "action": "Glastrier(1)+Spectrier(2) + 3× Gen 8 Psychic → Calyrex"},
                ],
            },
        ],
        "steps": [
            {"name": "Dialga", "map": "MT. PYRE", "note": "Summit · Avatar Lucas/Dawn/Cynthia + 5 Gen 4 Legends."},
            {"name": "Palkia", "map": "MT. PYRE", "note": "Summit · Same Sinnoh 5."},
            {"name": "Giratina", "map": "MT. PYRE", "note": "Top floor · Dialga/Palkia + Sinnoh Avatar."},
            {"name": "Cobalion", "map": "ROUTE 115", "note": "Mach Bike slope · 5× Gen 5 Steel."},
            {"name": "Terrakion", "map": "ROUTE 111", "note": "Desert Mach Bike · 5× Gen 5 Rock."},
            {"name": "Virizion", "map": "ROUTE 123", "note": "Route 123 · 5× Gen 5 Grass."},
            {"name": "Keldeo", "map": "SAFARI ZONE", "note": "Cobalion, Terrakion, Virizion + 2× Gen 5 Water."},
            {"name": "Tornadus", "map": "ROUTE 119", "note": "Riverbank · 5× Gen 5 Flying."},
            {"name": "Thundurus", "map": "ROUTE 119", "note": "Acro Bike rails · 5× Gen 5 Electric."},
            {"name": "Landorus", "map": "ROUTE 123", "note": "Berry Master garden · 100 Berries + 5× Gen 5 Ground."},
            {"name": "Enamorus", "map": "EVER GRANDE CITY", "note": "Lobby (16,10) · Tornadus, Thundurus, Landorus + Tapu Lele & Tapu Fini."},
            {"name": "Reshiram", "map": "SKY PILLAR", "note": "Summit · Avatar N + 5 Gen 5 Pokémon."},
            {"name": "Zekrom", "map": "SKY PILLAR", "note": "Summit · Avatar N + 5 Gen 5 Pokémon."},
            {"name": "Kyurem", "map": "SHOAL CAVE", "note": "After Reshiram/Zekrom · 5 Gen 5 Pokémon."},
            {"name": "Xerneas", "map": "SAFARI ZONE", "note": "Avatar Calem/Serena + 5 Gen 6 Pokémon."},
            {"name": "Yveltal", "map": "MT. PYRE", "note": "Summit · Avatar Calem/Serena + 5 Gen 6 Pokémon."},
            {"name": "Zygarde", "map": "BATTLE FRONTIER", "note": "Z-Crystal Cave · Avatar Calem/Serena + 6 Gen 6 Pokémon."},
            {"name": "Glastrier", "map": "SHOAL CAVE", "note": "5× Gen 8 Ice Pokémon."},
            {"name": "Spectrier", "map": "MT. PYRE", "note": "Summit hole · 5× Gen 8 Ghost Pokémon."},
            {"name": "Calyrex", "map": "ROUTE 116", "note": "Glastrier(1) + Spectrier(2) + 3× Gen 8 Psychic."},
        ],
    },
    {
        "id": "sweep_6_alola_ub_necrozma",
        "title": "Sweep 6 · Cosmog, Ultra Beasts & Necrozma",
        "subtitle": "Exact Gen 7 squad using Tapu re-catches + Pineco Self-Destruct for Blacephalon.",
        "slot_rule": "Cosmog lead in Slot 1 + Slot 6 Empty (Necrozma uses 6 Ultra Beasts)",
        "squad_legs": [
            {
                "label": "Step 1: Cosmog Unlock Squad (Faraway Island · Avatar Elio/Selene)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"recatch_or_type": ("Tapu Koko", "Electric", 7), "action": "Alolan/Gen 7 Slot 1 (also clears Xurkitree/Zeraora)"},
                    {"recatch_or_type": ("Tapu Lele", "Psychic", 7), "action": "Alolan/Gen 7 Slot 2"},
                    {"gen": 7, "action": "Gen 7 Slot 3"},
                    {"gen": 7, "action": "Gen 7 Slot 4"},
                    {"gen": 7, "action": "Gen 7 Slot 5"},
                ],
            },
            {
                "label": "Blacephalon Finisher (Fiery Path @ 24,14)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"fixed": "Cosmog", "action": "Put Cosmog in Slot 1"},
                    {"wild_move": "Self-Destruct", "action": "Already knows Self-Destruct natively @ Lv.6"},
                ],
            },
        ],
        "steps": [
            {"name": "Cosmog", "map": "FARAWAY ISLAND", "note": "Old Sea Map · Avatar Elio/Selene + Step 1 squad."},
            {"name": "Cosmoem", "map": "FARAWAY ISLAND", "note": "Level Cosmog to Lv.43 (re-catch 2nd Cosmog in Altering Cave after UBs)."},
            {"name": "Solgaleo", "map": "ALTERING CAVE", "note": "Use Sun/Shiny Stone on Cosmoem."},
            {"name": "Lunala", "map": "ALTERING CAVE", "note": "Use Moon/Dusk Stone on 2nd Cosmoem."},
            {"name": "Nihilego", "map": "ROUTE 134", "note": "Cosmog lead + Alolan Rock/Poison."},
            {"name": "Buzzwole", "map": "ROUTE 120", "note": "Cut tree near 3 berries · Cosmog lead + Alolan Bug/Fighting."},
            {"name": "Pheromosa", "map": "ROUTE 111", "note": "Desert · Cosmog lead + Alolan Bug/Fighting."},
            {"name": "Xurkitree", "map": "NEW MAUVILLE", "note": "Generator · Cosmog lead + Tapu Koko + Alolan Electric."},
            {"name": "Celesteela", "map": "MOSSDEEP CITY", "note": "Space Center · Cosmog lead + Alolan Steel/Flying."},
            {"name": "Kartana", "map": "ROUTE 102", "note": "Cosmog lead + Tapu Bulu + Alolan Grass/Steel."},
            {"name": "Guzzlord", "map": "ABANDONED SHIP", "note": "Cosmog lead + Alolan Dark/Dragon."},
            {"name": "Stakataka", "map": "CAVE OF ORIGIN", "note": "Hoenn Cave of Origin (24,37 @ 9,8) · Cosmog/UB lead."},
            {"name": "Blacephalon", "map": "FIERY PATH", "note": "Hoenn Fiery Path (24,14 @ 7,30) · Cosmog lead + Pineco (Self-Destruct)."},
            {"name": "Zeraora", "map": "ROUTE 103", "note": "Cut tree past Snorlax · Tapu Koko + Alolan Electric."},
            {"name": "Necrozma", "map": "BIRTH ISLAND", "note": "Aurora Ticket · Any 6 Ultra Beasts."},
        ],
    },
    {
        "id": "sweep_7_paldea_paradox",
        "title": "Sweep 7 · Paldea Ruins & Paradox Engines",
        "subtitle": "Clears all 4 Ruins + 8 Paradox Legends by keeping fixed Slots 2–5 and swapping ONLY Slot 1.",
        "slot_rule": "Rotate ONLY Slot 1 across Paradox Legends (Slot 6 stays empty)",
        "squad_legs": [
            {
                "label": "Ruins Trio Check Squads (Avatar: Florian / Juliana)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"gen": 9, "type": "Grass", "action": "5× Paldean Grass → Wo-Chien (@ Petalburg Woods)"},
                    {"gen": 9, "type": "Ice", "action": "5× Paldean Ice → Chien-Pao (@ Shoal Cave)"},
                    {"gen": 9, "type": "Ground", "action": "5× Paldean Ground → Ting-Lu (@ Route 111)"},
                    {"gen": 9, "type": "Fire", "action": "5× Paldean Fire → Chi-Yu (@ Magma Hideout)"},
                ],
            },
            {
                "label": "Past & Future Paradox Slot-1 Rotation (Hold Cyclizar in Slot 1 first)",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"species": "Cyclizar", "action": "Slot 1 for Koraidon/Miraidon → swap to Entei, Raikou, Suicune, Virizion, Terrakion, Cobalion"},
                ],
            },
        ],
        "steps": [
            {"name": "Wo-Chien", "map": "PETALBURG WOODS", "note": "Avatar Florian/Juliana + 5× Paldean Grass."},
            {"name": "Chien-Pao", "map": "SHOAL CAVE", "note": "Bridge · 5× Paldean Ice."},
            {"name": "Ting-Lu", "map": "ROUTE 111", "note": "North of Regi cave · 5× Paldean Ground."},
            {"name": "Chi-Yu", "map": "MAGMA HIDEOUT", "note": "Groudon chamber · 5× Paldean Fire."},
            {"name": "Koraidon", "map": "ROUTE 110", "note": "Cycling Road · Cyclizar (1) + 4 Past Paradoxes."},
            {"name": "Gouging Fire", "map": "FIERY PATH", "note": "Swap Slot 1 → Entei (Altering Cave/PC)."},
            {"name": "Raging Bolt", "map": "SAFARI ZONE", "note": "Swap Slot 1 → Raikou (Altering Cave/PC)."},
            {"name": "Walking Wake", "map": "SAFARI ZONE", "note": "Swap Slot 1 → Suicune (Altering Cave/PC)."},
            {"name": "Miraidon", "map": "ROUTE 110", "note": "Cycling Road · Cyclizar (1) + 4 Future Paradoxes."},
            {"name": "Iron Leaves", "map": "SAFARI ZONE", "note": "Swap Slot 1 → Virizion (from Sweep 5)."},
            {"name": "Iron Boulder", "map": "SAFARI ZONE", "note": "Swap Slot 1 → Terrakion (from Sweep 5)."},
            {"name": "Iron Crown", "map": "ROUTE 114", "note": "Waterfall · Swap Slot 1 → Cobalion (from Sweep 5)."},
        ],
    },
    {
        "id": "sweep_8_final_arceus_vaults",
        "title": "Sweep 8 · Zarude, Kubfu, Darkrai, Vaults & Arceus",
        "subtitle": "Finishes every remaining Vault, Mythical, and Arceus Lv.100 finale.",
        "slot_rule": "Zarude/Kubfu/Darkrai keep Slot 6 Empty; Arceus uses Origin Trio + 3 Mythicals then Solo Bidoof",
        "squad_legs": [
            {
                "label": "Zarude / Kubfu / Darkrai / Magearna Exact Catches",
                "slot6": "LEAVE EMPTY",
                "slots": [
                    {"recatch_or_type": ("Celebi", "Grass"), "action": "Zarude Slot 1 (re-catch @ Altering Cave)"},
                    {"recatch_or_type": ("Shaymin", "Grass"), "action": "Zarude Slot 2"},
                    {"type": "Fighting", "action": "Kubfu (@ Fiery Path): 5 Fighting picks"},
                    {"type": "Dark", "action": "Darkrai (@ Rt 113): Teach Rest, battle until ALL Asleep"},
                    {"species": "Klink", "action": "Magearna (@ Rt 114): Catch 5× Klink"},
                ],
            },
            {
                "label": "Arceus Climax (Step 1: Mt. Pyre → Step 2: Altering Cave)",
                "slot6": "Mythical Slot 6 (Strictly 6 Lv.100 for Step 1, then Solo Bidoof Lv.100)",
                "slots": [
                    {"fixed": "Dialga", "action": "Lv.100 Origin Form (Adamant Crystal)"},
                    {"fixed": "Palkia", "action": "Lv.100 Origin Form (Lustrous Globe)"},
                    {"fixed": "Giratina", "action": "Lv.100 Origin Form (Griseous Core)"},
                    {"recatch_or_type": ("Shaymin", "Grass"), "action": "Level to Lv.100 (Mythical 1)"},
                    {"recatch_or_type": ("Jirachi", "Psychic"), "action": "Level to Lv.100 (Mythical 2) + Celebi (Slot 6)"},
                    {"species": "Bidoof", "action": "After Step 1: bring ONLY 1 Lv.100 Bidoof into Altering Cave"},
                ],
            },
        ],
        "steps": [
            {"name": "Zarude", "map": "PETALBURG WOODS", "note": "Celebi (1), Shaymin (2) + 3 Grass picks."},
            {"name": "Kubfu", "map": "FIERY PATH", "note": "Side tunnel · 5 Fighting picks (Altering Cave for 2nd Kubfu)."},
            {"name": "Urshifu", "map": "FIERY PATH", "note": "Use Scroll of Waters or Darkness on Kubfu."},
            {"name": "Darkrai", "map": "ROUTE 113", "note": "Grandma's Rest House · 5 Dark picks ALL Asleep via Rest."},
            {"name": "Magearna", "map": "ROUTE 114", "note": "Fallarbor PC girl → Rt 114 house → 5× Klink."},
            {"name": "Type: Null", "map": "AQUA HIDEOUT", "note": "Hoenn Aqua Hideout (24,24 @ 27,10)."},
            {"name": "Silvally", "map": "AQUA HIDEOUT", "note": "Level Type: Null to Lv.36."},
            {"name": "Meltan", "map": "DESERT UNDERPASS", "note": "Hoenn Desert Underpass (24,98 @ 132,10)."},
            {"name": "Melmetal", "map": "DESERT UNDERPASS", "note": "Level Meltan to Lv.42."},
            {"name": "Arceus", "map": "ALTERING CAVE", "note": "NatDex complete + Leaf Poké Flute → Mt. Pyre w/ Lucas/Dawn, then solo Lv.100 Bidoof in Altering Cave."},
        ],
    },
]


class PlanListModel(QAbstractListModel):
    """List model for Sweep Plans or Missing National Dex Hotspots."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._mode = "legendaries"
        self._items: List[Dict[str, Any]] = []

    def set_entries(self, mode: str, items: List[Dict[str, Any]]) -> None:
        self.beginResetModel()
        self._mode = mode
        self._items = items
        self.endResetModel()

    def item_at(self, row: int) -> Optional[Dict[str, Any]]:
        return self._items[row] if 0 <= row < len(self._items) else None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        it = self._items[index.row()]

        if self._mode == "legendaries":
            c = it["caught_cnt"]
            t = it["total_cnt"]
            if role == Qt.DisplayRole:
                tag = "✓" if c == t else f"{c}/{t}"
                return f"[{tag}]  {it['title']}"
            if role == Qt.ForegroundRole:
                return QColor("#8dd39e") if c == t else QColor("#f3e6dc")
        else:
            if role == Qt.DisplayRole:
                return f"[{it['missing_count']} missing]  {it['location_name']}"
            if role == Qt.ForegroundRole:
                return QColor("#f7b277") if it["missing_count"] >= 5 else QColor("#8ecae6")
        return None


class PlansRoutesView(QWidget):
    """Exact shopping-list Legendaries sweeps and Hoenn NatDex cleanup routes."""

    open_in_pokedex = Signal(int)
    show_on_map = Signal(str)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self.snapshot = SaveSnapshot()
        self.plan_mode = "legendaries"  # "legendaries" | "pokedex"

        self.legendary_by_name: Dict[str, Dict[str, Any]] = {}
        self.pokemon_lookup: Dict[int, Dict[str, Any]] = {}
        self.pokemon_by_name: Dict[str, int] = {}
        self.hoenn_encounters_all: List[Dict[str, Any]] = []
        self.wild_move_best: Dict[Tuple[str, Optional[str]], Dict[str, Any]] = {}
        self.hoenn_route_encounters: Dict[str, List[Dict[str, Any]]] = {}
        self.evo_targets: Dict[int, List[str]] = {}

        self._load_planner_data()
        self._build_ui()
        self._refresh_list()

    def _load_planner_data(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()

        for pid, nm, nat, t1, t2 in cur.execute(
            "SELECT id, name, national_dex_num, type1, type2 FROM pokemon"
        ).fetchall():
            self.pokemon_lookup[pid] = {
                "id": pid,
                "name": nm,
                "nat": nat or pid,
                "type1": t1 or "Normal",
                "type2": t2 or t1 or "Normal",
                "gen": _gen_of(nat or pid, nm),
            }
            self.pokemon_by_name.setdefault(nm, pid)

        for from_id, to_name, method in cur.execute(
            "SELECT pokemon_id, target_name, method_desc FROM evolutions"
        ).fetchall():
            self.evo_targets.setdefault(from_id, []).append(f"{to_name} ({method})")

        for lname, sp_id, loc, syn, req in cur.execute(
            "SELECT name, species_id, location, synergy, requirements FROM legendaries"
        ).fetchall():
            nat = self.pokemon_lookup.get(sp_id, {}).get("nat", sp_id or 0)
            self.legendary_by_name[lname] = {
                "name": lname,
                "species_id": sp_id or 0,
                "nat": nat,
                "location": loc or "",
                "synergy": syn or "",
                "requirements": req or "",
            }

        for mv in ("Moonlight", "Sing", "Toxic", "Thief", "Rest", "Self-Destruct", "Explosion", "Scald"):
            rows = cur.execute(
                """
                SELECT e.species_id, e.species_name, e.location_name, e.method,
                       e.chance, e.min_level, e.max_level, l.level
                FROM encounters e
                JOIN learnsets l ON e.species_id = l.pokemon_id
                WHERE e.region = 'Hoenn' AND LOWER(l.move_name) = LOWER(?) AND l.level <= e.max_level
                ORDER BY l.level ASC, e.chance DESC
                """,
                (mv,),
            ).fetchall()
            for r in rows:
                info = self.pokemon_lookup.get(r[0], {})
                rec = {
                    "species_id": r[0],
                    "species_name": r[1],
                    "location": r[2],
                    "method": r[3],
                    "chance": r[4],
                    "learn_lv": r[7],
                }
                self.wild_move_best.setdefault((mv, None), rec)
                for tp in {info.get("type1"), info.get("type2")}:
                    if tp:
                        self.wild_move_best.setdefault((mv, tp), rec)

        for loc, method, chance, min_l, max_l, sid, sname in cur.execute(
            """
            SELECT e.location_name, e.method, MAX(e.chance), MIN(e.min_level), MAX(e.max_level),
                   e.species_id, e.species_name
            FROM encounters e
            JOIN pokemon p ON e.species_id = p.id
            WHERE e.region = 'Hoenn' AND p.national_dex_num > 0
            GROUP BY e.location_name, e.method, e.species_id
            ORDER BY MAX(e.chance) DESC, e.location_name ASC
            """
        ).fetchall():
            info = self.pokemon_lookup.get(sid, {})
            entry = {
                "species_id": sid,
                "species_name": sname,
                "nat": info.get("nat", sid),
                "type1": info.get("type1", "Normal"),
                "type2": info.get("type2", "Normal"),
                "gen": info.get("gen", 3),
                "location": loc,
                "method": method,
                "chance": chance,
                "min_lv": min_l,
                "max_lv": max_l,
            }
            self.hoenn_encounters_all.append(entry)
            self.hoenn_route_encounters.setdefault(loc, []).append(entry)

        conn.close()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter)

        # ---- Left pane ----
        left_panel = QFrame()
        left_panel.setObjectName("PanelCard")
        left_panel.setMinimumWidth(340)
        left_panel.setMaximumWidth(430)
        l_lay = QVBoxLayout(left_panel)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(8)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.btn_leg_mode = QPushButton("1. Legendaries Sweeps")
        self.btn_leg_mode.setCheckable(True)
        self.btn_leg_mode.setChecked(True)
        self.btn_dex_mode = QPushButton("2. Wild Dex Routes")
        self.btn_dex_mode.setCheckable(True)
        self.btn_leg_mode.clicked.connect(lambda: self.set_plan_mode("legendaries"))
        self.btn_dex_mode.clicked.connect(lambda: self.set_plan_mode("pokedex"))
        mode_row.addWidget(self.btn_leg_mode)
        mode_row.addWidget(self.btn_dex_mode)
        l_lay.addLayout(mode_row)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter sweeps, Pokémon, or Hoenn route...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._refresh_list)
        l_lay.addWidget(self.search_input)

        self.list_summary_lbl = QLabel("8 optimized Hoenn sweeps")
        self.list_summary_lbl.setStyleSheet("color: #a69eb8; font-size: 12px;")
        l_lay.addWidget(self.list_summary_lbl)

        self.plan_model = PlanListModel(self)
        self.plan_list = QListView()
        self.plan_list.setModel(self.plan_model)
        self.plan_list.selectionModel().currentChanged.connect(self._on_selected)
        l_lay.addWidget(self.plan_list, 1)

        splitter.addWidget(left_panel)

        # ---- Right pane ----
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        right_inner = QWidget()
        self.right_layout = QVBoxLayout(right_inner)
        self.right_layout.setContentsMargins(0, 0, 4, 0)
        self.right_layout.setSpacing(12)

        # Header Summary Card
        hdr_card = QFrame()
        hdr_card.setObjectName("PanelCard")
        hdr_lay = QVBoxLayout(hdr_card)
        hdr_lay.setContentsMargins(16, 14, 16, 14)
        hdr_lay.setSpacing(6)

        self.plan_title_lbl = QLabel("Select a Sweep Plan")
        self.plan_title_lbl.setStyleSheet("font-size: 18px; font-weight: 800; color: #f7b277;")
        self.plan_sub_lbl = QLabel("")
        self.plan_sub_lbl.setWordWrap(True)
        self.plan_sub_lbl.setStyleSheet("color: #f3e6dc; font-size: 13px;")
        self.plan_rule_lbl = QLabel("")
        self.plan_rule_lbl.setWordWrap(True)
        self.plan_rule_lbl.setStyleSheet("color: #8dd39e; font-size: 12px; font-weight: 600;")
        hdr_lay.addWidget(self.plan_title_lbl)
        hdr_lay.addWidget(self.plan_sub_lbl)
        hdr_lay.addWidget(self.plan_rule_lbl)
        self.right_layout.addWidget(hdr_card)

        # Exact Shopping List Card (zero vagueness — concrete Party Picks / Catches only)
        self.prep_card = QFrame()
        self.prep_card.setObjectName("PanelCard")
        prep_lay = QVBoxLayout(self.prep_card)
        prep_lay.setContentsMargins(16, 14, 16, 14)
        prep_lay.setSpacing(8)
        prep_hdr = QLabel("Exact Pokémon to Put in Your Party (Zero Guessing)")
        prep_hdr.setStyleSheet("font-size: 15px; font-weight: 700; color: #f7b277;")
        self.prep_body_lbl = QLabel("")
        self.prep_body_lbl.setWordWrap(True)
        self.prep_body_lbl.setStyleSheet("color: #f3e6dc; font-size: 12px; line-height: 1.5;")
        prep_lay.addWidget(prep_hdr)
        prep_lay.addWidget(self.prep_body_lbl)
        self.right_layout.addWidget(self.prep_card)

        # Steps / Targets List Container
        self.steps_card = QFrame()
        self.steps_card.setObjectName("PanelCard")
        steps_outer = QVBoxLayout(self.steps_card)
        steps_outer.setContentsMargins(16, 14, 16, 14)
        steps_outer.setSpacing(8)
        self.steps_hdr = QLabel("Catch Order")
        self.steps_hdr.setStyleSheet("font-size: 15px; font-weight: 700; color: #f7b277;")
        steps_outer.addWidget(self.steps_hdr)

        self.steps_rows_layout = QVBoxLayout()
        self.steps_rows_layout.setSpacing(6)
        steps_outer.addLayout(self.steps_rows_layout)
        self.right_layout.addWidget(self.steps_card)

        self.right_layout.addStretch()
        scroll.setWidget(right_inner)
        splitter.addWidget(scroll)
        splitter.setSizes([380, 820])

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        self.snapshot = snapshot
        self._refresh_list()

    def set_plan_mode(self, mode: str) -> None:
        self.plan_mode = mode
        self.btn_leg_mode.setChecked(mode == "legendaries")
        self.btn_dex_mode.setChecked(mode == "pokedex")
        self._refresh_list()

    def _safe_pc_picks(
        self,
        req_type: Optional[str] = None,
        req_gen: Optional[int] = None,
        exact_name: Optional[str] = None,
        fossils_only: bool = False,
        exclude_names: Optional[Set[str]] = None,
    ) -> List[Tuple[str, str]]:
        """Return safe (species_name, box_location) picks sorted cleanly, skipping Lv.100/Box 45."""
        used = set(exclude_names or ())
        out: List[Tuple[str, str]] = []
        for sid, locs in sorted(self.snapshot.held_locations.items()):
            info = self.pokemon_lookup.get(sid)
            if not info:
                continue
            nm = info["name"]
            if nm in used:
                continue
            if exact_name and nm != exact_name:
                continue
            if fossils_only and nm not in FOSSIL_NAMES:
                continue
            if req_type and info["type1"] != req_type and info["type2"] != req_type:
                continue
            if req_gen and info["gen"] != req_gen:
                continue
            for loc in locs:
                if loc not in self.snapshot.protected_species_locs:
                    out.append((nm, loc))
                    used.add(nm)
                    break
        return out

    def _best_wild_catch(
        self,
        req_type: Optional[str] = None,
        req_gen: Optional[int] = None,
        exact_name: Optional[str] = None,
        exclude_names: Optional[Set[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Pick the single highest-encounter-rate Hoenn wild target matching constraints."""
        used = exclude_names or set()
        for e in self.hoenn_encounters_all:
            nm = e["species_name"]
            if nm in used:
                continue
            if exact_name and nm != exact_name:
                continue
            if req_type and e["type1"] != req_type and e["type2"] != req_type:
                continue
            if req_gen and e["gen"] != req_gen:
                continue
            return e
        return None

    def _resolve_slot_instruction(
        self,
        spec: Dict[str, Any],
        used_names: Set[str],
    ) -> str:
        """Resolve one concrete party slot to an exact PC mon, Altering Cave re-catch, or Hoenn catch."""
        action = spec.get("action", "")
        act_sfx = f"  ({action})" if action else ""

        if "fixed" in spec:
            nm = spec["fixed"]
            used_names.add(nm)
            pc = self._safe_pc_picks(exact_name=nm)
            if pc:
                return f"{nm}  —  GET FROM PC [{pc[0][1]}]{act_sfx}"
            return f"{nm}  —  Caught during this Sweep{act_sfx}"

        if "wild_move" in spec:
            mv = spec["wild_move"]
            tp = spec.get("type")
            rec = self.wild_move_best.get((mv, tp)) or self.wild_move_best.get((mv, None))
            if rec:
                used_names.add(rec["species_name"])
                pc = self._safe_pc_picks(exact_name=rec["species_name"])
                if pc:
                    return f"{rec['species_name']}  —  IN PC [{pc[0][1]}]{act_sfx}"
                return (
                    f"CATCH {rec['species_name']}  @  {rec['location']} "
                    f"({rec['method']} {rec['chance']}%){act_sfx}"
                )

        if "recatch_or_type" in spec:
            tup = spec["recatch_or_type"]
            leg_nm, fb_type = tup[0], tup[1]
            fb_gen = tup[2] if len(tup) > 2 else None
            nat = self.legendary_by_name.get(leg_nm, {}).get("nat", 0)
            pc_leg = self._safe_pc_picks(exact_name=leg_nm, exclude_names=used_names)
            if pc_leg:
                used_names.add(leg_nm)
                return f"{leg_nm}  —  IN PC [{pc_leg[0][1]}]{act_sfx}"
            if nat and nat in self.snapshot.nat_caught:
                used_names.add(leg_nm)
                return f"{leg_nm}  —  RE-CATCH @ ALTERING CAVE{act_sfx}"
            spec = {"type": fb_type, **({"gen": fb_gen} if fb_gen else {}), "action": action}

        if "fossil" in spec:
            need_n = spec["fossil"]
            picks = self._safe_pc_picks(fossils_only=True)[:need_n]
            names_str = ", ".join(f"{n} [{l}]" for n, l in picks)
            short = need_n - len(picks)
            if short <= 0:
                return f"Take {need_n} Fossils from PC: {names_str}{act_sfx}"
            return f"Take {names_str} + revive/catch {short} more in MIRAGE TOWER{act_sfx}"

        # Batch Gen+Type checks (e.g. "5x Gen 5 Steel" -> list exact PC picks + exact wild catches)
        if ("gen" in spec and ("5×" in action or "6 Gen" in action)) or spec.get("species") in ("Bombirdier", "Carbink", "Klink"):
            sp_nm = spec.get("species")
            if sp_nm:
                w = self._best_wild_catch(exact_name=sp_nm)
                loc_txt = f"{w['location']} ({w['method']} {w['chance']}%)" if w else "Hoenn wild"
                return f"CATCH 5× {sp_nm}  @  {loc_txt}{act_sfx}"

            req_g = spec.get("gen")
            req_t = spec.get("type")
            need_total = 6 if "6 Gen" in action else 5
            picks = self._safe_pc_picks(req_type=req_t, req_gen=req_g)
            chosen = picks[:need_total]
            parts = [f"{n} [{l}]" for n, l in chosen]
            used_local = {n for n, _l in chosen}
            while len(parts) < need_total:
                w = self._best_wild_catch(req_type=req_t, req_gen=req_g, exclude_names=used_local)
                if not w:
                    break
                used_local.add(w["species_name"])
                parts.append(f"CATCH {w['species_name']} @ {w['location']} ({w['chance']}%)")
            return f"{';  '.join(parts)}{act_sfx}"

        # Single concrete slot pick (PC first -> Exact Hoenn wild catch)
        req_sp = spec.get("species")
        req_t = spec.get("type")
        req_g = spec.get("gen")
        picks = self._safe_pc_picks(
            req_type=req_t,
            req_gen=req_g,
            exact_name=req_sp,
            exclude_names=used_names,
        )
        if picks:
            nm, loc = picks[0]
            used_names.add(nm)
            return f"{nm}  —  IN PC [{loc}]{act_sfx}"

        w = self._best_wild_catch(
            req_type=req_t,
            req_gen=req_g,
            exact_name=req_sp,
            exclude_names=used_names,
        )
        if w:
            used_names.add(w["species_name"])
            return (
                f"CATCH {w['species_name']}  @  {w['location']} "
                f"({w['method']} {w['chance']}%){act_sfx}"
            )

        return f"Any safe {req_t or 'Gen ' + str(req_g)} pick{act_sfx}"

    def _build_shopping_list_text(self, sweep: Dict[str, Any]) -> str:
        blocks: List[str] = []
        for leg in sweep.get("squad_legs", []):
            blocks.append(f"▸ {leg['label']}")
            used: Set[str] = set()
            is_batch = any(
                ("5×" in s.get("action", "") or "6 Gen" in s.get("action", "") or "fossil" in s)
                for s in leg["slots"]
            )
            for idx, sp in enumerate(leg["slots"], 1):
                line = self._resolve_slot_instruction(sp, used)
                if is_batch:
                    blocks.append(f"   • {line}")
                else:
                    blocks.append(f"   Slot {idx}:  {line}")
            if not is_batch and len(leg["slots"]) < 6:
                blocks.append(f"   Slot 6:  {leg['slot6']}")
            elif is_batch:
                blocks.append(f"   Rule:  {leg['slot6']}")
        return "\n".join(blocks)

    def _compute_sweep_entries(self, query: str) -> List[Dict[str, Any]]:
        entries: List[Dict[str, Any]] = []
        for sw in SWEEP_PLANS:
            step_names = " ".join(s["name"] + " " + s["map"] for s in sw["steps"])
            blob = f"{sw['title']} {sw['subtitle']} {step_names}".lower()
            if query and query not in blob:
                continue
            total = len(sw["steps"])
            caught = sum(
                1 for s in sw["steps"]
                if self.legendary_by_name.get(s["name"], {}).get("nat", -1) in self.snapshot.nat_caught
            )
            entries.append({**sw, "caught_cnt": caught, "total_cnt": total})
        return entries

    def _compute_dex_route_entries(self, query: str) -> List[Dict[str, Any]]:
        routes: List[Dict[str, Any]] = []
        for loc, enc_list in self.hoenn_route_encounters.items():
            if query and query not in loc.lower():
                if not any(query in e["species_name"].lower() for e in enc_list):
                    continue
            missing_by_nat: Dict[int, Dict[str, Any]] = {}
            for e in enc_list:
                nat = e["nat"]
                if nat not in self.snapshot.nat_caught:
                    prev = missing_by_nat.get(nat)
                    if prev is None or e["chance"] > prev["chance"]:
                        missing_by_nat[nat] = e
            if missing_by_nat:
                ordered = sorted(missing_by_nat.values(), key=lambda x: -x["chance"])
                routes.append({
                    "location_name": loc,
                    "missing_count": len(ordered),
                    "missing_list": ordered,
                })
        routes.sort(key=lambda r: (-r["missing_count"], r["location_name"]))
        return routes

    def _refresh_list(self) -> None:
        q = self.search_input.text().strip().lower()
        if self.plan_mode == "legendaries":
            entries = self._compute_sweep_entries(q)
            self.list_summary_lbl.setText(f"{len(entries)} sweeps · Exact party per sweep")
        else:
            entries = self._compute_dex_route_entries(q)
            self.list_summary_lbl.setText(f"{len(entries)} Hoenn routes with missing Pokédex species")

        self.plan_model.set_entries(self.plan_mode, entries)
        if entries:
            self.plan_list.setCurrentIndex(self.plan_model.index(0, 0))
            self._display_selected(entries[0])

    def _on_selected(self, current: QModelIndex, _prev: QModelIndex) -> None:
        if not current.isValid():
            return
        it = self.plan_model.item_at(current.row())
        if it:
            self._display_selected(it)

    def _clear_steps_rows(self) -> None:
        while self.steps_rows_layout.count():
            it = self.steps_rows_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _display_selected(self, it: Dict[str, Any]) -> None:
        self._clear_steps_rows()

        if self.plan_mode == "legendaries":
            self.prep_card.show()
            self.plan_title_lbl.setText(f"{it['title']}  ({it['caught_cnt']}/{it['total_cnt']} Caught)")
            self.plan_sub_lbl.setText(it["subtitle"])
            self.plan_rule_lbl.setText(f"Rule: {it['slot_rule']}")
            self.steps_hdr.setText(f"Catch Order ({it['total_cnt']} Legendaries)")
            self.prep_body_lbl.setText(self._build_shopping_list_text(it))

            for idx, st in enumerate(it["steps"], 1):
                leg_meta = self.legendary_by_name.get(st["name"], {})
                sp_id = leg_meta.get("species_id", 0)
                nat = leg_meta.get("nat", 0)
                is_c = nat in self.snapshot.nat_caught
                self.steps_rows_layout.addWidget(
                    self._make_step_row(
                        index=idx,
                        title=st["name"],
                        subtitle=f"{st['map']}  ·  {st['note']}",
                        is_done=is_c,
                        species_id=sp_id,
                        map_query=st["map"],
                    )
                )
        else:
            loc = it["location_name"]
            self.prep_card.show()
            self.plan_title_lbl.setText(f"{loc}  —  Catch These {it['missing_count']} Missing Species")
            self.plan_sub_lbl.setText(f"Go directly to {loc} and catch each Pokémon listed below:")
            self.plan_rule_lbl.setText("Catch an extra copy whenever a species shows an evolution line below.")
            self.steps_hdr.setText("Exact Wild Shopping List")

            summary_lines = []
            for idx, mon in enumerate(it["missing_list"], 1):
                lvl = str(mon["min_lv"]) if mon["min_lv"] == mon["max_lv"] else f"{mon['min_lv']}–{mon['max_lv']}"
                evos = self.evo_targets.get(mon["species_id"], [])
                evo_txt = f"  ·  Evolves into {', '.join(evos[:2])}" if evos else ""
                summary_lines.append(f"• Catch {mon['species_name']} ({mon['method']} · {mon['chance']}%){evo_txt}")
                self.steps_rows_layout.addWidget(
                    self._make_step_row(
                        index=idx,
                        title=f"#{mon['nat']:04d} {mon['species_name']}",
                        subtitle=f"{mon['method']} · Lv.{lvl} · {mon['chance']}%{evo_txt}",
                        is_done=False,
                        species_id=mon["species_id"],
                        map_query=loc,
                    )
                )
            self.prep_body_lbl.setText("\n".join(summary_lines[:12]))

    def _make_step_row(
        self,
        index: int,
        title: str,
        subtitle: str,
        is_done: bool,
        species_id: int,
        map_query: str,
    ) -> QFrame:
        row = QFrame()
        row.setStyleSheet("background-color: #131523; border: 1px solid #2f2e4a; border-radius: 6px;")
        h = QHBoxLayout(row)
        h.setContentsMargins(10, 8, 10, 8)
        h.setSpacing(10)

        status_lbl = QLabel("CAUGHT" if is_done else f"STEP {index}")
        status_lbl.setFixedWidth(68)
        status_lbl.setAlignment(Qt.AlignCenter)
        if is_done:
            status_lbl.setStyleSheet(
                "background-color: #8dd39e; color: #131523; border-radius: 4px; padding: 3px 6px; font-weight: 800; font-size: 11px;"
            )
        else:
            status_lbl.setStyleSheet(
                "background-color: #2b2d49; color: #f7b277; border-radius: 4px; padding: 3px 6px; font-weight: 700; font-size: 11px;"
            )
        h.addWidget(status_lbl)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(
            f"font-weight: 700; font-size: 13px; color: {'#8dd39e' if is_done else '#f3e6dc'}; border: none;"
        )
        s_lbl = QLabel(subtitle)
        s_lbl.setWordWrap(True)
        s_lbl.setStyleSheet("font-size: 12px; color: #a69eb8; border: none;")
        txt_col.addWidget(t_lbl)
        txt_col.addWidget(s_lbl)
        h.addLayout(txt_col, 1)

        if species_id:
            dex_btn = QPushButton("Pokédex ↗")
            dex_btn.setStyleSheet("padding: 4px 8px; font-size: 11px;")
            dex_btn.clicked.connect(lambda _c, sid=species_id: self.open_in_pokedex.emit(sid))
            h.addWidget(dex_btn)

        map_btn = QPushButton("Map ↗")
        map_btn.setStyleSheet("padding: 4px 8px; font-size: 11px;")
        map_btn.clicked.connect(lambda _c, mq=map_query: self.show_on_map.emit(mq))
        h.addWidget(map_btn)

        return row
