# Quetzal Atlas — Handoff & Architecture Guide

## Overview
**Quetzal Atlas** (`/home/vibecoder/Projects/quetzal_atlas/`) is a Midnight Neon Prism web companion built **exclusively** from our reverse-engineered ROM/DB/Save knowledge (`dexnav_app/docs/`, `dexnav_database.db`, `Moemon Quetzal.gba`) with **zero external sources**.

### Key Components
- [extract_rom_assets.py](file:///home/vibecoder/Projects/quetzal_atlas/extract_rom_assets.py): Extracts 826 `24x24` 4bpp LZ77 item sprites + palettes directly from `gItemIconTable` (`0x12C69E4`) in `Moemon Quetzal.gba` into `quetzal_atlas/assets/item_sprites/`.
- [data_loader.py](file:///home/vibecoder/Projects/quetzal_atlas/data_loader.py): `AtlasRepository` loads `dexnav_database.db`, `wiki_data.json`, 74 Poké Marts + 524 Overworld Item Balls from `TRAINERS_AND_ITEMS.md`, maps special trainers to `trainers_full` NPC sprites, and reads `.sav` via `DexNavSaveParser`, `QuetzalSaveEditor`, and `SaveBlock1 + 0x3EA` (`eggs_hatched`).
- [server.py](file:///home/vibecoder/Projects/quetzal_atlas/server.py): `aiohttp.web` server (`127.0.0.1:8765` by default) serving `/`, `/api/save`, `/api/pokedex`, `/api/species/{species_id}`, `/api/trainers`, `/api/items`, `/api/mechanics`, `/api/map`, `/api/catalogs`, and Save Editor endpoints (`POST /api/save/{trainer,bag,party,box,action}`).
- [static/index.html](file:///home/vibecoder/Projects/quetzal_atlas/static/index.html), [static/styles.css](file:///home/vibecoder/Projects/quetzal_atlas/static/styles.css), [static/app.js](file:///home/vibecoder/Projects/quetzal_atlas/static/app.js): 6-tab UI (**Pokédex** with `IN PARTY` / `IN BOX` badges overriding `CAUGHT`, **Trainers**, **Items**, **Mechanics**, **Map**, **Save Editor**).
- [test_quetzal_atlas.py](file:///home/vibecoder/Projects/quetzal_atlas/test_quetzal_atlas.py): End-to-end pytest suite covering ROM sprites, DB/doc parsing, save reading, HTTP APIs, and Save Editor writes with `.sav.bak` backups.

## Launching
- CLI / Desktop Launcher: `/home/vibecoder/.local/bin/quetzal-atlas` (desktop entry at `/home/vibecoder/.local/share/applications/quetzal-atlas.desktop`).
- Direct server: `python3 /home/vibecoder/Projects/quetzal_atlas/server.py` → `http://127.0.0.1:8765`.

## Prompt to Give Another Agent (If Context Runs Out)
> Continue working on **Quetzal Atlas** in `/home/vibecoder/Projects/quetzal_atlas/` (do NOT modify `dexnav_app/`). Read `/home/vibecoder/Projects/quetzal_atlas/HANDOFF.md` and `/home/vibecoder/Projects/AGENTS.md` first. Rules: use ZERO external sources—every sprite, item, trainer, mechanic, and map coordinate must come strictly from `Moemon Quetzal.gba`, `dexnav_app/dexnav_database.db`, `dexnav_app/wiki_data.json`, and `dexnav_app/docs/`. Run `pytest -v /home/vibecoder/Projects/quetzal_atlas/test_quetzal_atlas.py` before and after any edits, auto-commit/push to `origin master`, and send `notify-send` when done.
