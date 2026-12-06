# Quetzal Atlas — Handoff & Architecture Guide

## Overview
**Quetzal Atlas** (`/home/vibecoder/Projects/quetzal_atlas/`) is a **native PySide6 desktop companion** (Midnight Neon Prism theme, zero browser lag) built **exclusively** from our reverse-engineered ROM/DB/Save knowledge (`dexnav_app/docs/`, `dexnav_database.db`, `Moemon Quetzal.gba`) with **zero external sources**.

### Key Components
- [desktop_app.py](file:///home/vibecoder/Projects/quetzal_atlas/desktop_app.py): Native PySide6 6-tab desktop application (**Pokédex** with `IN PARTY` / `IN BOX` badges overriding `CAUGHT`, **Trainers**, **Items**, **Mechanics** with ROM-verified specs, **Map** using `QGraphicsView` pan/zoom, **Save Editor** with `.sav.bak` backups).
- [extract_rom_assets.py](file:///home/vibecoder/Projects/quetzal_atlas/extract_rom_assets.py): Extracts 826 `24x24` 4bpp LZ77 item sprites + palettes directly from `gItemIconTable` (`0x12C69E4`) in `Moemon Quetzal.gba` into `quetzal_atlas/assets/item_sprites/`.
- [data_loader.py](file:///home/vibecoder/Projects/quetzal_atlas/data_loader.py): `AtlasRepository` loads `dexnav_database.db`, ROM-parsed 74 Poké Marts + 524 Overworld Item Balls from `TRAINERS_AND_ITEMS.md`, maps special trainers to `trainers_full` NPC sprites, translates leftover Spanish phrases to English (`_to_english`), and reads `.sav` via `DexNavSaveParser`, `QuetzalSaveEditor`, and `SaveBlock1 + 0x3EA` (`eggs_hatched`).
- [test_quetzal_atlas.py](file:///home/vibecoder/Projects/quetzal_atlas/test_quetzal_atlas.py): End-to-end pytest suite covering ROM sprites, DB/doc parsing, save reading, HTTP APIs, Save Editor writes, and offscreen PySide6 UI testing.

## Launching
- CLI / Desktop Launcher: `/home/vibecoder/.local/bin/quetzal-atlas` (`exec python3 /home/vibecoder/Projects/quetzal_atlas/desktop_app.py`).
- Desktop Entry: `/home/vibecoder/.local/share/applications/quetzal-atlas.desktop`.

## Prompt to Give Another Agent (If Context Runs Out)
> Continue working on **Quetzal Atlas** in `/home/vibecoder/Projects/quetzal_atlas/` (do NOT modify `dexnav_app/`). Read `/home/vibecoder/Projects/quetzal_atlas/HANDOFF.md` and `/home/vibecoder/Projects/AGENTS.md` first. Rules: use the native PySide6 app (`desktop_app.py`, NOT a browser), use ZERO external sources or Discord copy-paste—every sprite, item, trainer, mechanic, and map coordinate must come strictly from `Moemon Quetzal.gba`, `dexnav_app/dexnav_database.db`, and reverse-engineered `dexnav_app/docs/`. Run `QT_QPA_PLATFORM=offscreen pytest -v /home/vibecoder/Projects/quetzal_atlas/test_quetzal_atlas.py` before and after any edits, auto-commit/push to `origin master`, and send `notify-send` when done.
