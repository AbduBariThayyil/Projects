#!/usr/bin/env python3
"""Automated ROM Reverse-Engineering Auditor for Moemon Quetzal.gba."""

import os
import sqlite3
import struct
from typing import Any, Dict, List, Optional, Tuple

import capstone

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(PROJECT_DIR, "dexnav_database.db")
ROM_PATH = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.gba"
OUT_MD = os.path.join(PROJECT_DIR, "REVERSE_ENGINEERING.md")

G_SPECIALS_OFF = 0x2BEE04

TYPE_NAMES = [
    "Normal", "Fighting", "Flying", "Poison", "Ground", "Rock", "Bug", "Ghost",
    "Steel", "Mystery", "Fire", "Water", "Grass", "Electric", "Psychic", "Ice",
    "Dragon", "Dark", "Fairy",
]

FUNC_NAMES = {
    0x80E4800: "FlagGet",
    0x80E4788: "FlagSet",
    0x80E47D8: "FlagClear",
    0x80E4610: "VarGet",
    0x809FBCC: "CalculatePlayerPartyCount",
    0x809EAE8: "GetMonData",
    0x80A27B0: "SpeciesToNatDex",
    0x80A4F8C: "SpeciesToNatDex2",
    0x80A5E00: "GetSpeciesType",
    0x81BAB98: "IsSpeciesLegendaryOrMythical",
    0x81BAC84: "IsUltraBeast_Range",
    0x82624FC: "IsSpecialModeActive",
    0x8238F38: "HasBadgeOrProgress",
    0x82A0BB4: "GetSaveBlockFlag",
}


def analyze_special(rom: bytes, md: capstone.Cs, fn_addr: int) -> Dict[str, Any]:
    addr = fn_addr & ~1
    off = addr - 0x08000000
    insns = list(md.disasm(rom[off : off + 360], addr))

    flags_set: List[int] = []
    flags_get: List[int] = []
    flags_clr: List[int] = []
    calls: List[str] = []
    consts: List[int] = []
    party_cmp: List[str] = []
    type_checks: List[int] = []
    mon_fields: List[int] = []

    regs: Dict[str, int] = {}
    for i, ins in enumerate(insns):
        op = ins.mnemonic
        arg = ins.op_str

        # Track simple register constants for r0, r1, r2
        if op == "movs" and ", #" in arg:
            r, val_s = [x.strip() for x in arg.split(",", 1)]
            try:
                regs[r] = int(val_s[1:], 16) if val_s.startswith("#0x") else int(val_s[1:])
            except ValueError:
                pass
        elif op == "lsls" and ", #" in arg:
            parts = [x.strip() for x in arg.split(",")]
            if len(parts) == 3 and parts[1] in regs:
                sh = int(parts[2][1:], 0)
                regs[parts[0]] = regs[parts[1]] << sh
        elif op == "adds" and ", #" in arg:
            parts = [x.strip() for x in arg.split(",")]
            if len(parts) == 2 and parts[0] in regs:
                regs[parts[0]] += int(parts[1][1:], 0)
        elif op == "subs" and ", #" in arg:
            parts = [x.strip() for x in arg.split(",")]
            if len(parts) == 2 and parts[0] in regs:
                regs[parts[0]] -= int(parts[1][1:], 0)
        elif op == "ldr" and "[pc," in arg:
            r = arg.split(",")[0].strip()
            imm = int(arg.split("#")[-1].rstrip("]"), 0)
            pool_addr = ((ins.address + 4) & ~3) + imm
            if 0x08000000 <= pool_addr < 0x08000000 + len(rom) - 4:
                val = struct.unpack_from("<I", rom, pool_addr - 0x08000000)[0]
                regs[r] = val
                consts.append(val)
        elif op == "cmp" and ", #" in arg:
            r, val_s = [x.strip() for x in arg.split(",", 1)]
            v = int(val_s[1:], 0)
            if r == "r5" and "CalculatePlayerPartyCount" in calls:
                party_cmp.append(f"party_cmp({v})")
            elif v < 20 and "GetSpeciesType" in calls:
                type_checks.append(v)

        if op == "bl" and arg.startswith("#0x"):
            t = int(arg[1:], 16)
            cname = FUNC_NAMES.get(t, hex(t))
            calls.append(cname)
            r0 = regs.get("r0")
            r1 = regs.get("r1")
            if cname == "FlagSet" and r0 is not None:
                flags_set.append(r0)
            elif cname == "FlagGet" and r0 is not None:
                flags_get.append(r0)
            elif cname == "FlagClear" and r0 is not None:
                flags_clr.append(r0)
            elif cname == "GetMonData" and r1 is not None:
                mon_fields.append(r1)

        if op == "pop" and "pc" in arg:
            break

    return {
        "addr": fn_addr,
        "flags_set": flags_set,
        "flags_get": flags_get,
        "flags_clr": flags_clr,
        "calls": calls,
        "party_cmp": party_cmp,
        "type_checks": type_checks,
        "mon_fields": mon_fields,
        "consts": consts,
    }


def main() -> None:
    rom = open(ROM_PATH, "rb").read()
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    bosses = [dict(r) for r in conn.execute("SELECT * FROM boss_pokemon ORDER BY species_id, id").fetchall()]
    flag_to_boss = {b["object_flag_id"]: b for b in bosses if b["object_flag_id"]}

    lines: List[str] = [
        "# Pokémon Quetzal / Moemon Quetzal — Full ROM Reverse Engineering Reference",
        "",
        f"ROM: `{ROM_PATH}` (`{len(rom):,}` bytes)",
        "",
        "## Core Engine Tables",
        "- **`gScriptCmdTable`**: `0x082be9d0` (`0x25` = `ScrCmd_special @ 0x080de621`, `0x26` = `ScrCmd_specialvar @ 0x080de641`)",
        "- **`gSpecials`**: `0x082bee04`",
        "- **`gMonFrontPicTable` candidates**: `0x084e6ed4`, `0x084ffd80`",
        "- **`gMonPaletteTable` candidates**: `0x084eb38c`, `0x084f51f8`, `0x084f70c8`",
        "- **Key Engine Functions**:",
        "  - `FlagGet`: `0x080e4800` | `FlagSet`: `0x080e4788` | `FlagClear`: `0x080e47d8`",
        "  - `CalculatePlayerPartyCount`: `0x0809fbcc` | `GetMonData`: `0x0809eae8`",
        "  - `GetSpeciesType`: `0x080a5e00` | `SpeciesToNatDex`: `0x080a27b0` / `0x080a4f8c`",
        "  - `IsSpeciesLegendaryOrMythical`: `0x081bab98`",
        "  - `CreateEventLegalEnemyMon` (`special 0x01EE`): `0x0809d619`",
        "  - `IsSpecialModeActive`: `0x082624fc`",
        "",
        "---",
        "",
        "## Legendary & Static Spawn Specials (`gSpecials[0x021D..0x02A0]`)",
        "",
        "| Special | Function | Target Boss | Hide Flag | Caught/Check Flags | Calls / Checks |",
        "|---|---|---|---|---|---|",
    ]

    documented = 0
    for sp_idx in range(0x021D, 0x02A5):
        fn = struct.unpack_from("<I", rom, G_SPECIALS_OFF + sp_idx * 4)[0]
        if not (0x081B0000 <= fn < 0x08200000):
            continue
        info = analyze_special(rom, md, fn)
        boss_hit = None
        for f in info["flags_set"] + info["flags_clr"] + info["flags_get"]:
            if f in flag_to_boss:
                boss_hit = flag_to_boss[f]
                break
        if not boss_hit and not info["flags_clr"]:
            continue

        boss_str = (
            f"#{boss_hit['species_id']} {boss_hit['species_name']} ({boss_hit['map_name']} {boss_hit['map_group']},{boss_hit['map_num']})"
            if boss_hit else "—"
        )
        hide_str = ", ".join(f"`0x{f:X}`" for f in info["flags_clr"]) or "—"
        chk_str = ", ".join(f"`0x{f:X}`" for f in info["flags_get"]) or "—"
        uniq_calls = list(dict.fromkeys(
            c for c in info["calls"]
            if c not in ("FlagGet", "FlagSet", "FlagClear", "IsSpecialModeActive")
        ))
        type_str = ", ".join(TYPE_NAMES[t] for t in dict.fromkeys(info["type_checks"]) if t < len(TYPE_NAMES))
        call_desc = ", ".join(uniq_calls[:5])
        if type_str:
            call_desc += f" (Types: {type_str})"
        if info["party_cmp"]:
            call_desc += f" [{', '.join(info['party_cmp'])}]"

        lines.append(
            f"| `0x{sp_idx:04X}` | `0x{fn:08x}` | {boss_str} | {hide_str} | {chk_str} | {call_desc or '—'} |"
        )
        documented += 1

    lines.extend([
        "",
        "---",
        "",
        "## All Static / Legendary Map Objects (`boss_pokemon` DB)",
        "",
        "| Species | Lv | Map | Coords | Hide Flag | Script | Kind |",
        "|---|---|---|---|---|---|---|",
    ])
    for b in bosses:
        lines.append(
            f"| #{b['species_id']} {b['species_name']} | {b['level']} | {b['map_name']} ({b['map_group']},{b['map_num']}) | ({b['x']},{b['y']}) | `0x{b['object_flag_id']:X}` | `{b['script_offset']}` | `{b['kind']}` |"
        )

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Documented {documented} ROM spawn specials + {len(bosses)} boss_pokemon objects -> {OUT_MD}")


if __name__ == "__main__":
    main()
