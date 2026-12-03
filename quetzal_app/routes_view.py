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

# Optimal Hoenn-focused multi-catch Legendaries sweeps tailored for Slot 6 empty
# (unless fixed-slot events require 6) and preserving Lv.100 / Box 45 movesets.
SWEEP_PLANS: List[Dict[str, Any]] = [
    {
        "id": "sweep_1_psychic_utility",
        "title": "Sweep 1 · Psychic, Moonlight, Sing & Tera",
        "subtitle": "Catches 6 Legendaries using Psychic + Moonlight + Sing + Tera Blast on 5 safe slots (Slot 6 empty).",
        "slot_rule": "5 Pokémon + Slot 6 Empty (zero Lv.100/Box 45 move edits)",
        "team_plan": [
            "Slot 1–5 Core: Pick 5 Psychic/Normal/Water safe PC mons (e.g. Slowpoke [Box 16 S2], Exeggcute [Box 9 S25], Natu [Box 9 S12], Meditite [Box 12 S10], Munna [Box 15 S19]) OR re-catch Mew / Celebi / Deoxys / Lugia via Altering Cave.",
            "Wild Move Shortcut (Moonlight): Wild Lunatone (Meteor Falls Lv.19–37 / Rusturf Tunnel Lv.5) already knows Moonlight at Lv.1!",
            "Wild Move Shortcut (Sing): Wild Jigglypuff / Igglybuff (Meteor Falls / Rusturf Tunnel) already know Sing at Lv.1!",
            "Tera Blast / Missing Moves: Teach via Summary Screen -> Moves on low-level PC picks only.",
        ],
        "wild_moves": ["Moonlight", "Sing", "Tera Blast"],
        "pc_types": ["Psychic"],
        "recatch_helps": ["Mew", "Celebi", "Deoxys", "Lugia", "Tapu Lele"],
        "steps": [
            {"name": "Uxie", "map": "ROUTE 120", "note": "Northern bridge lake · 5 Psychic-types (Slot 6 empty)."},
            {"name": "Mesprit", "map": "ROUTE 120", "note": "Southern lake · Same 5 Psychic-types."},
            {"name": "Azelf", "map": "ROUTE 120", "note": "Western lake · Same 5 Psychic-types."},
            {"name": "Cresselia", "map": "METEOR FALLS", "note": "Deepest room past waterfall · Moonlight on active party (Lunatone/Clefairy/Summary)."},
            {"name": "Meloetta", "map": "RUSTBORO CITY", "note": "BF unlocked (Scott) · Sing on active 5 (Igglybuff/Jigglypuff/Summary)."},
            {"name": "Terapagos", "map": "CAVE OF ORIGIN", "note": "Sootopolis · Tera Blast on 5 active party Pokémon."},
        ],
    },
    {
        "id": "sweep_2_poison_pecha",
        "title": "Sweep 2 · Poison, Toxic, Grass & Pecha Chain",
        "subtitle": "Single Poison-core clears Poipole (+Naganadel), Loyal Three, Ogerpon, and Pecharunt right in Hoenn.",
        "slot_rule": "5 Pokémon + Slot 6 Empty (Pecharunt uses slots 1–3 + 2 Poison)",
        "team_plan": [
            "Core 5 Poison-types: Use safe PC picks (Oddish, Ivysaur, Skorupi, Venipede, Shroodle [Box 11 S15], Nidoking/Nidoqueen) + Eternatus re-catch if needed.",
            "Wild Move Shortcut (Toxic): Wild Oddish (Route 118 Lv.26) & Hidden Rare Nidoqueen / Nidoking / Breloom already know Toxic!",
            "Re-Catch Legend Shortcut (Ogerpon): After catching Okidogi/Munkidori/Fezandipiti (Slots 1–3), fill Slots 4–5 with re-caught Shaymin + Tapu Bulu (or Oddish/Ivysaur Grass-types).",
            "Pecharunt Prep: Give Pecha Berries to Okidogi (1), Munkidori (2), Fezandipiti (3) + 2 Poison-types in Mt. Pyre.",
        ],
        "wild_moves": ["Toxic"],
        "pc_types": ["Poison", "Grass"],
        "recatch_helps": ["Shaymin", "Tapu Bulu", "Eternatus"],
        "steps": [
            {"name": "Poipole", "map": "METEOR FALLS", "note": "Entrance chamber (24,0) · 5–6 different Poison-types."},
            {"name": "Naganadel", "map": "METEOR FALLS", "note": "Evolve Poipole using Odd Incense."},
            {"name": "Munkidori", "map": "ROUTE 104", "note": "Near Petalburg Woods · 5 Poison-types knowing Toxic."},
            {"name": "Okidogi", "map": "SAFARI ZONE", "note": "Safari Zone entrance · Same 5 Poison+Toxic team."},
            {"name": "Fezandipiti", "map": "METEOR FALLS", "note": "Meteor Falls entrance · Same 5 Poison+Toxic team."},
            {"name": "Ogerpon", "map": "ROUTE 103", "note": "Okidogi (1), Munkidori (2), Fezandipiti (3) + 2 Grass (re-caught Shaymin/Tapu Bulu or Oddish/Ivysaur)."},
            {"name": "Pecharunt", "map": "MT. PYRE", "note": "Mt. Pyre interior (24,21) · Okidogi/Munkidori/Fezandipiti holding Pecha Berries + Poison-types."},
        ],
    },
    {
        "id": "sweep_3_regi_chain",
        "title": "Sweep 3 · Sealed Chamber & Full Regi Titan Chain",
        "subtitle": "Unlocks all 6 Regis in one progression chain using re-caught Electric & Dragon Legendaries.",
        "slot_rule": "6 slots for Sealed Chamber (Wailord 1 + Relicanth 6); 5 slots for Regieleki/Regidrago & Regigigas",
        "team_plan": [
            "Sealed Chamber Opener: Wailord (Slot 1) + Relicanth (Slot 6) + Dig + Surf + Dive -> Route 134 Trench.",
            "Chamber Utility: Bring Rock Smash (Regirock), Surf (Regice clockwise walk), and Flash (Registeel center room).",
            "Re-Catch Legend Shortcut (No PC Hunting!): For Regieleki, put Regirock(1), Regice(2), Registeel(3) + re-caught Zapdos + Raikou/Tapu Koko.",
            "Re-Catch Legend Shortcut (Dragon): For Regidrago, swap slots 4–5 to re-caught Rayquaza + Latios/Latias/Eternatus.",
        ],
        "wild_moves": [],
        "pc_types": ["Electric", "Dragon"],
        "recatch_helps": ["Zapdos", "Raikou", "Tapu Koko", "Rayquaza", "Latios", "Latias", "Eternatus"],
        "steps": [
            {"name": "Regirock", "map": "ROUTE 111", "note": "Desert Ruins · 2 left, 2 down, Rock Smash."},
            {"name": "Regice", "map": "ROUTE 105", "note": "Island Cave · Read inscription, walk flush clockwise, read again."},
            {"name": "Registeel", "map": "ROUTE 120", "note": "Ancient Tomb · Stand center of chamber, use Flash."},
            {"name": "Regieleki", "map": "ROUTE 111", "note": "Desert Ruins · Regis Trio (1–3) + Zapdos + Raikou/Tapu Koko."},
            {"name": "Regidrago", "map": "ROUTE 111", "note": "Desert Ruins · Regis Trio (1–3) + Rayquaza + Latios/Eternatus."},
            {"name": "Regigigas", "map": "ROUTE 133", "note": "Deep trench (Dive) · All 5 Regis at Lv.100 in Slots 1–5."},
        ],
    },
    {
        "id": "sweep_4_fire_water_fossil_theft",
        "title": "Sweep 4 · Fire/Water Utility, Victini, Thief & Ghosts",
        "subtitle": "Zero-waste utility route clearing Fire/Water/Ghost/Fossil checks & wild Bombirdier Thief shortcut.",
        "slot_rule": "5 Pokémon + Slot 6 Empty",
        "team_plan": [
            "Re-Catch Legend Shortcut (Victini 5 Fire): Use 4 Fire Legendaries you already unlocked (Moltres, Ho-Oh, Entei, Heatran) + 1 Fire PC mon (keep >1M Poké Dollars!).",
            "Water Dual Team (Manaphy -> Volcanion): Hatch 30 Eggs -> 5 Water-types (e.g. Tapu Fini/Kyogre + Tentacruel/Pelipper) -> teach Scald for Volcanion.",
            "Wild Move Shortcut (Hoopa Thief): Catch wild Bombirdier (Route 120 Lv.34 / Jagged Pass Lv.22) — already knows Thief at Lv.7!",
            "Fossils & Carbink: 5 Fossil Pokémon -> Devon Corp (Genesect); 5 Carbink -> Granite Cave (Diancie).",
        ],
        "wild_moves": ["Thief", "Scald"],
        "pc_types": ["Fire", "Water", "Ghost"],
        "recatch_helps": ["Moltres", "Ho-Oh", "Entei", "Heatran", "Kyogre", "Tapu Fini"],
        "steps": [
            {"name": "Victini", "map": "SLATEPORT CITY", "note": "Lighthouse · 1,000,000 Money + Moltres/Ho-Oh/Entei/Heatran + 1 Fire."},
            {"name": "Manaphy", "map": "SOOTOPOLIS CITY", "note": "Underwater chamber · 30 Eggs hatched + 5 Water-types."},
            {"name": "Phione", "map": "ROUTE 117", "note": "Day Care · Breed Manaphy + Ditto."},
            {"name": "Volcanion", "map": "LAVARIDGE TOWN", "note": "Hot springs · Teach Scald to 5 Water-types."},
            {"name": "Hoopa", "map": "ABANDONED SHIP", "note": "Storage Room · 5 mons knowing Thief (wild Bombirdier Lv.7+ learns Thief)."},
            {"name": "Genesect", "map": "RUSTBORO CITY", "note": "Devon Corp HQ · 5 Fossil Pokémon."},
            {"name": "Diancie", "map": "GRANITE CAVE", "note": "Steven's room · 5 Carbink."},
            {"name": "Marshadow", "map": "MT. PYRE", "note": "Top interior gravestone · 5 Ghost-types (reuse for Spectrier!)."},
        ],
    },
    {
        "id": "sweep_5_regional_generations",
        "title": "Sweep 5 · Sinnoh, Unova, Kalos & Galar Regional Trios",
        "subtitle": "Uses your unlocked Gen 4 Legendaries + Avatar swaps (Lucas, N, Calem/Serena) for rapid trio chains.",
        "slot_rule": "5–6 Regional Pokémon per Avatar check",
        "team_plan": [
            "ZERO Grinding Gen 4 Shortcut: You ALREADY unlocked Heatran & Shaymin, plus Sweep 1 gives Uxie, Mesprit, Azelf = 5 Gen 4 Legendaries! Switch avatar to Lucas/Dawn/Cynthia for Dialga -> Palkia -> Giratina.",
            "Enamorus (Ever Grande City): Put Tornadus (1), Thundurus (2), Landorus (3) + re-caught Tapu Lele / Tapu Fini / Zacian (Fairy-types).",
            "Unova & Kalos Avatars: Avatar = N (Reshiram, Zekrom, Kyurem); Avatar = Calem/Serena (Xerneas, Yveltal, Zygarde).",
            "Galar Steeds -> Calyrex: 5 Gen 8 Ice -> Glastrier; 5 Gen 8 Ghost -> Spectrier; Glastrier(1) + Spectrier(2) + 3 Gen 8 Psychic -> Calyrex.",
        ],
        "wild_moves": [],
        "pc_types": ["Ice", "Ghost", "Steel", "Rock"],
        "recatch_helps": ["Heatran", "Shaymin", "Tapu Lele", "Tapu Fini", "Zacian"],
        "steps": [
            {"name": "Dialga", "map": "MT. PYRE", "note": "Summit · Avatar Lucas/Dawn/Cynthia + Heatran, Shaymin, Uxie, Mesprit, Azelf."},
            {"name": "Palkia", "map": "MT. PYRE", "note": "Summit · Same 5 Gen 4 Legendaries."},
            {"name": "Giratina", "map": "MT. PYRE", "note": "Top floor · Dialga/Palkia + Sinnoh avatar + Gen 4 team."},
            {"name": "Cobalion", "map": "ROUTE 115", "note": "Mach Bike slope · 5 Gen 5 Steel-types."},
            {"name": "Terrakion", "map": "ROUTE 111", "note": "Desert Mach Bike · Gen 5 Rock-types."},
            {"name": "Virizion", "map": "ROUTE 123", "note": "Route 123 · Gen 5 Grass-types."},
            {"name": "Keldeo", "map": "SAFARI ZONE", "note": "Cobalion(1), Terrakion(2), Virizion(3) + Gen 5 Water-types."},
            {"name": "Tornadus", "map": "ROUTE 119", "note": "Riverbank · 5 Gen 5 Flying-types."},
            {"name": "Thundurus", "map": "ROUTE 119", "note": "Acro Bike rails · 5 Gen 5 Electric-types."},
            {"name": "Landorus", "map": "ROUTE 123", "note": "Berry Master garden · 100 Berries + 5 Gen 5 Ground-types."},
            {"name": "Enamorus", "map": "EVER GRANDE CITY", "note": "Ever Grande lobby (16,10) · Tornadus(1), Thundurus(2), Landorus(3) + Tapu Lele/Fini/Zacian."},
            {"name": "Reshiram", "map": "SKY PILLAR", "note": "Summit · Avatar N + 5 Gen 5 Pokémon."},
            {"name": "Zekrom", "map": "SKY PILLAR", "note": "Summit · Avatar N + 5 Gen 5 Pokémon."},
            {"name": "Kyurem", "map": "SHOAL CAVE", "note": "After Reshiram/Zekrom · 5 Gen 5 Pokémon."},
            {"name": "Xerneas", "map": "SAFARI ZONE", "note": "Avatar Calem/Serena + 5 Gen 6 Pokémon."},
            {"name": "Yveltal", "map": "MT. PYRE", "note": "Summit · Avatar Calem/Serena + 5 Gen 6 Pokémon."},
            {"name": "Zygarde", "map": "BATTLE FRONTIER", "note": "Z-Crystal Cave · Avatar Calem/Serena + 6 Gen 6 Pokémon."},
            {"name": "Glastrier", "map": "SHOAL CAVE", "note": "5 Gen 8 Ice-types (e.g. Cetoddle, Arctovish, Eiscue, Frosmoth, Mr. Rime)."},
            {"name": "Spectrier", "map": "MT. PYRE", "note": "Summit hole · 5 Gen 8 Ghost-types (Dreepy line, Sinistea, Corsola-G)."},
            {"name": "Calyrex", "map": "ROUTE 116", "note": "Glastrier(1), Spectrier(2) + 3 Gen 8 Psychic-types."},
        ],
    },
    {
        "id": "sweep_6_alola_ub_necrozma",
        "title": "Sweep 6 · Cosmog, Ultra Beasts, Blacephalon & Necrozma",
        "subtitle": "Uses Tapu re-catches + wild Pineco/Metagross Explosion shortcut for Blacephalon & full UB clear.",
        "slot_rule": "Cosmog/Evo lead + Alolan dual-types (5 mons + Slot 6 empty)",
        "team_plan": [
            "Cosmog Shortcut: Avatar Elio/Selene + Alolan Decidueye (1), Incineroar (2), Primarina (3) + re-caught Tapu Koko & Tapu Lele (Gen 7!).",
            "Re-Catch Electric Shortcut (Xurkitree & Zeraora): Re-caught Tapu Koko is Alolan Electric-type!",
            "Wild Move Shortcut (Blacephalon @ Fiery Path): Wild Pineco (Altering Cave/Rt 118 Lv.22+ knows Self-Destruct at Lv.6) or Sky Pillar Hidden Rare Metagross (knows Explosion Lv.1) + Cosmog Slot 1!",
            "Opposite Evolution Trick: Evolve Cosmoem with Sun/Shiny Stone (Solgaleo) or Moon/Dusk Stone (Lunala), then Altering Cave for the other.",
        ],
        "wild_moves": ["Self-Destruct", "Explosion"],
        "pc_types": ["Electric", "Bug", "Steel", "Dark", "Dragon"],
        "recatch_helps": ["Tapu Koko", "Tapu Lele", "Tapu Bulu", "Tapu Fini"],
        "steps": [
            {"name": "Cosmog", "map": "FARAWAY ISLAND", "note": "Old Sea Map · Elio/Selene + Alolan Trio (1–3) + Tapu Koko & Tapu Lele."},
            {"name": "Cosmoem", "map": "FARAWAY ISLAND", "note": "Level Cosmog to Lv.43 (catch a 2nd Cosmog in Altering Cave after clearing UBs!)."},
            {"name": "Solgaleo", "map": "ALTERING CAVE", "note": "Sun/Shiny Stone on Cosmoem."},
            {"name": "Lunala", "map": "ALTERING CAVE", "note": "Moon/Dusk Stone on 2nd Cosmoem."},
            {"name": "Nihilego", "map": "ROUTE 134", "note": "Cosmog lead + Alolan Rock/Poison."},
            {"name": "Buzzwole", "map": "ROUTE 120", "note": "Cut tree w/ 3 Berry trees · Cosmog lead + Alolan Bug/Fighting."},
            {"name": "Pheromosa", "map": "ROUTE 111", "note": "Desert · Cosmog lead + Alolan Bug/Fighting."},
            {"name": "Xurkitree", "map": "NEW MAUVILLE", "note": "Generator · Cosmog lead + Alolan Electric (Tapu Koko + Alolan Raichu/Golem)."},
            {"name": "Celesteela", "map": "MOSSDEEP CITY", "note": "Space Center front · Cosmog lead + Alolan Steel/Flying."},
            {"name": "Kartana", "map": "ROUTE 102", "note": "Cosmog lead + Alolan Grass/Steel (Tapu Bulu / Kartana)."},
            {"name": "Guzzlord", "map": "ABANDONED SHIP", "note": "Cosmog lead + Alolan Dark/Dragon."},
            {"name": "Stakataka", "map": "CAVE OF ORIGIN", "note": "Hoenn Cave of Origin (24,37 @ 9,8) · Cosmog/UB check."},
            {"name": "Blacephalon", "map": "FIERY PATH", "note": "Hoenn Fiery Path (24,14 @ 7,30) · Cosmog lead + Pineco/Metagross (Self-Destruct/Explosion)."},
            {"name": "Zeraora", "map": "ROUTE 103", "note": "Cut tree past Snorlax · Alolan Electric-types (Tapu Koko + Alolan Electrics)."},
            {"name": "Necrozma", "map": "BIRTH ISLAND", "note": "Aurora Ticket · 6 Ultra Beasts in party."},
        ],
    },
    {
        "id": "sweep_7_paldea_paradox",
        "title": "Sweep 7 · Paldea Ruins & Past/Future Paradox Engines",
        "subtitle": "Clears all 4 Treasures of Ruin + all 8 Paradox Legendaries by rotating ONLY Slot 1.",
        "slot_rule": "Fixed Paradox Core in Slots 2–5; rotate ONLY Slot 1 (+ Slot 6 empty!)",
        "team_plan": [
            "Past Paradox Engine (Slots 2–5): Great Tusk, Scream Tail, Flutter Mane, Brute Bonnet (you already have Box 13 Cyclizar + PC Raikou/Entei/Suicune!).",
            "Zero Hunting Slot 1: Use Cyclizar [Box 13 S9] -> Koraidon, then your already-caught Entei -> Gouging Fire, Raikou -> Raging Bolt, Suicune -> Walking Wake.",
            "Future Paradox Engine (Slots 2–5): Iron Treads, Iron Bundle, Iron Hands, Iron Jugulis.",
            "Future Slot 1: Cyclizar -> Miraidon, Virizion -> Iron Leaves, Terrakion -> Iron Boulder, Cobalion -> Iron Crown.",
        ],
        "wild_moves": [],
        "pc_types": ["Grass", "Ice", "Ground", "Fire"],
        "recatch_helps": ["Entei", "Raikou", "Suicune"],
        "steps": [
            {"name": "Wo-Chien", "map": "PETALBURG WOODS", "note": "Avatar Florian/Juliana + 5 Paldean Grass-types (Smoliv/Capsakid/Sprigatito/etc.)."},
            {"name": "Chien-Pao", "map": "SHOAL CAVE", "note": "Bridge · 5 Paldean Ice-types (Cetoddle/Frigibax line)."},
            {"name": "Ting-Lu", "map": "ROUTE 111", "note": "North of Regi cave · 5 Paldean Ground-types (Wiglett/Toedscool/Clodsire)."},
            {"name": "Chi-Yu", "map": "MAGMA HIDEOUT", "note": "Groudon chamber · 5 Paldean Fire-types."},
            {"name": "Koraidon", "map": "ROUTE 110", "note": "Cycling Road · Cyclizar (1) + 4 Past Paradoxes."},
            {"name": "Gouging Fire", "map": "FIERY PATH", "note": "Swap ONLY Slot 1 -> Entei."},
            {"name": "Raging Bolt", "map": "SAFARI ZONE", "note": "Swap ONLY Slot 1 -> Raikou."},
            {"name": "Walking Wake", "map": "SAFARI ZONE", "note": "Swap ONLY Slot 1 -> Suicune."},
            {"name": "Miraidon", "map": "ROUTE 110", "note": "Cycling Road · Cyclizar (1) + 4 Future Paradoxes."},
            {"name": "Iron Leaves", "map": "SAFARI ZONE", "note": "Swap ONLY Slot 1 -> Virizion."},
            {"name": "Iron Boulder", "map": "SAFARI ZONE", "note": "Swap ONLY Slot 1 -> Terrakion."},
            {"name": "Iron Crown", "map": "ROUTE 114", "note": "Waterfall · Swap ONLY Slot 1 -> Cobalion."},
        ],
    },
    {
        "id": "sweep_8_final_arceus_vaults",
        "title": "Sweep 8 · Zarude, Kubfu, Darkrai, Vaults & Arceus Climax",
        "subtitle": "Finishes remaining solos/vaults (Aqua Hideout Type: Null & Desert Underpass Meltan) -> Arceus Lv.100.",
        "slot_rule": "Zarude re-uses Celebi/Shaymin/Tapu Bulu; Arceus requires specific 6 Lv.100 then 1 Lv.100 Bidoof",
        "team_plan": [
            "Zarude Re-Catch Shortcut: Celebi (Slot 1) + Shaymin + Tapu Bulu (all unlocked!) + 2 Grass.",
            "Wild Rest Shortcut (Darkrai): Use 5 Dark-types knowing Rest + battle/use Rest (don't heal before speaking to Grandma on Rt 113!).",
            "Hoenn Hidden Vaults: Type: Null in Aqua Hideout (24,24 -> Lv.36 Silvally), Meltan in Desert Underpass (24,98 -> Lv.42 Melmetal), 5 Klink -> Magearna (Rt 114).",
            "Arceus Mythical Slots: Re-catch 3 Mythicals you ALREADY unlocked (Shaymin, Jirachi, Celebi/Mew/Deoxys) + Origin Dialga/Palkia/Giratina at Lv.100!",
        ],
        "wild_moves": ["Rest"],
        "pc_types": ["Fighting", "Dark", "Grass"],
        "recatch_helps": ["Celebi", "Shaymin", "Tapu Bulu", "Jirachi", "Mew", "Deoxys"],
        "steps": [
            {"name": "Zarude", "map": "PETALBURG WOODS", "note": "Celebi (1) + Shaymin/Tapu Bulu/Grass-types."},
            {"name": "Kubfu", "map": "FIERY PATH", "note": "Side tunnel · 5–6 Fighting-types (Altering Cave for 2nd Kubfu)."},
            {"name": "Urshifu", "map": "FIERY PATH", "note": "Use Scroll of Waters or Scroll of Darkness on Kubfu."},
            {"name": "Darkrai", "map": "ROUTE 113", "note": "Grandma's Rest House · Dark-types ALL Asleep via Rest."},
            {"name": "Magearna", "map": "ROUTE 114", "note": "Fallarbor PC girl -> Rt 114 house -> return with 5 Klink."},
            {"name": "Type: Null", "map": "AQUA HIDEOUT", "note": "Hoenn Aqua Hideout (24,24 @ 27,10)."},
            {"name": "Silvally", "map": "AQUA HIDEOUT", "note": "Level Type: Null to Lv.36."},
            {"name": "Meltan", "map": "DESERT UNDERPASS", "note": "Hoenn Desert Underpass (24,98 @ 132,10)."},
            {"name": "Melmetal", "map": "DESERT UNDERPASS", "note": "Level Meltan to Lv.42."},
            {"name": "Arceus", "map": "ALTERING CAVE", "note": "1) NatDex complete + Leaf Poké Flute -> Mt. Pyre w/ Lucas/Dawn + Lv.100 Origin Dialga/Palkia/Giratina + 3 Mythicals. 2) Altering Cave as single Lv.100 Bidoof."},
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
    """Route & Sweep Planner combining Legendaries multi-catches and Pokédex cleanup."""

    open_in_pokedex = Signal(int)
    show_on_map = Signal(str)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self.snapshot = SaveSnapshot()
        self.plan_mode = "legendaries"  # "legendaries" | "pokedex"

        self.legendary_by_name: Dict[str, Dict[str, Any]] = {}
        self.pokemon_lookup: Dict[int, Dict[str, Any]] = {}
        self.wild_move_cache: Dict[str, List[str]] = {}
        self.hoenn_route_encounters: Dict[str, List[Dict[str, Any]]] = {}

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
            }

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

        for mv in ("Moonlight", "Sing", "Toxic", "Thief", "Rest", "Self-Destruct", "Explosion", "Sweet Scent", "Wish"):
            rows = cur.execute(
                """
                SELECT DISTINCT e.species_name, e.location_name, e.min_level, e.max_level, l.level
                FROM encounters e
                JOIN learnsets l ON e.species_id = l.pokemon_id
                WHERE e.region = 'Hoenn' AND LOWER(l.move_name) = LOWER(?) AND l.level <= e.max_level
                ORDER BY l.level ASC, e.chance DESC
                LIMIT 3
                """,
                (mv,),
            ).fetchall()
            self.wild_move_cache[mv] = [
                f"{r[0]} ({r[1]} Lv.{r[2]}–{r[3]}, knows @ Lv.{r[4]})" for r in rows
            ]

        for loc, method, chance, min_l, max_l, sid, sname in cur.execute(
            """
            SELECT e.location_name, e.method, MAX(e.chance), MIN(e.min_level), MAX(e.max_level),
                   e.species_id, e.species_name
            FROM encounters e
            JOIN pokemon p ON e.species_id = p.id
            WHERE e.region = 'Hoenn' AND p.national_dex_num > 0
            GROUP BY e.location_name, e.method, e.species_id
            ORDER BY e.location_name ASC, MAX(e.chance) DESC
            """
        ).fetchall():
            nat = self.pokemon_lookup.get(sid, {}).get("nat", sid)
            self.hoenn_route_encounters.setdefault(loc, []).append({
                "species_id": sid,
                "species_name": sname,
                "nat": nat,
                "method": method,
                "chance": chance,
                "min_lv": min_l,
                "max_lv": max_l,
            })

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
        self.search_input.setPlaceholderText("Filter sweeps, Pokémon, moves, or Hoenn route...")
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

        # Optimal Team & Live PC / Wild Shortcuts Card
        self.prep_card = QFrame()
        self.prep_card.setObjectName("PanelCard")
        prep_lay = QVBoxLayout(self.prep_card)
        prep_lay.setContentsMargins(16, 14, 16, 14)
        prep_lay.setSpacing(8)
        prep_hdr = QLabel("Optimal Party & Shortcuts (Wild Moves · Re-Catch Legends · Safe PC)")
        prep_hdr.setStyleSheet("font-size: 15px; font-weight: 700; color: #f7b277;")
        self.prep_body_lbl = QLabel("")
        self.prep_body_lbl.setWordWrap(True)
        self.prep_body_lbl.setStyleSheet("color: #f3e6dc; font-size: 12px; line-height: 1.45;")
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
            self.list_summary_lbl.setText(f"{len(entries)} optimal sweeps · Slot 6 kept open")
        else:
            entries = self._compute_dex_route_entries(q)
            total_routes = len(entries)
            self.list_summary_lbl.setText(f"{total_routes} Hoenn routes with missing Pokédex species")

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
            self.plan_rule_lbl.setText(f"Rule: {it['slot_rule']}  ·  Zero edits to Lv.100 / Box 45 Pokémon")
            self.steps_hdr.setText(f"Sweep Catch Order ({it['total_cnt']} Legendaries)")

            lines = [f"• {txt}" for txt in it["team_plan"]]

            # Live wild move sources from ROM DB
            for mv in it.get("wild_moves", []):
                w_hits = self.wild_move_cache.get(mv, [])
                if w_hits:
                    lines.append(f"• Wild {mv} Sources: {', '.join(w_hits[:2])}")

            # Live safe PC matches for required types
            safe_picks = []
            req_types = set(it.get("pc_types", []))
            if req_types:
                for sid, locs in sorted(self.snapshot.held_locations.items()):
                    info = self.pokemon_lookup.get(sid)
                    if not info:
                        continue
                    if info["type1"] not in req_types and info["type2"] not in req_types:
                        continue
                    for loc in locs:
                        if loc not in self.snapshot.protected_species_locs:
                            safe_picks.append(f"{info['name']} [{loc}]")
                if safe_picks:
                    shown = ", ".join(safe_picks[:8])
                    extra = f" (+{len(safe_picks) - 8} more)" if len(safe_picks) > 8 else ""
                    lines.append(f"• Safe PC Box Matches ({'/'.join(sorted(req_types))}): {shown}{extra}")

            # Already-caught re-catchable legendaries available via Altering Cave
            recatch_ready = []
            for rname in it.get("recatch_helps", []):
                nat = self.legendary_by_name.get(rname, {}).get("nat", 0)
                if nat and nat in self.snapshot.nat_caught:
                    recatch_ready.append(rname)
            if recatch_ready:
                lines.append(f"• Already Unlocked for Re-Catch (Altering Cave): {', '.join(recatch_ready)}")

            self.prep_body_lbl.setText("\n".join(lines))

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
            self.prep_card.hide()
            self.plan_title_lbl.setText(f"{loc}  —  {it['missing_count']} Missing Pokédex Species")
            self.plan_sub_lbl.setText("Wild encounters on this Hoenn map you have not caught yet (sorted by encounter %).")
            self.plan_rule_lbl.setText("Tip: Check each entry in Pokédex to see if evolving it unlocks 1–2 extra Dex numbers too.")
            self.steps_hdr.setText("Missing Wild Species Here")

            for idx, mon in enumerate(it["missing_list"], 1):
                lvl = str(mon["min_lv"]) if mon["min_lv"] == mon["max_lv"] else f"{mon['min_lv']}–{mon['max_lv']}"
                self.steps_rows_layout.addWidget(
                    self._make_step_row(
                        index=idx,
                        title=f"#{mon['nat']:04d} {mon['species_name']}",
                        subtitle=f"{mon['method']} · Lv.{lvl} · {mon['chance']}% encounter chance",
                        is_done=False,
                        species_id=mon["species_id"],
                        map_query=loc,
                    )
                )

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
