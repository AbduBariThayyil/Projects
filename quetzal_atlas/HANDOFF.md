# Quetzal Atlas — Handoff & Resume Instructions

## Current Architecture
**Quetzal Atlas** (`/home/vibecoder/Projects/quetzal_atlas/`) is a **native PySide6 desktop companion** (Midnight Neon Prism theme, zero browser) built strictly from reverse-engineered ROM/DB/Save data (`Moemon Quetzal.gba`, `dexnav_app/dexnav_database.db`, `dexnav_app/docs/`).

### Files
- [desktop_app.py](file:///home/vibecoder/Projects/quetzal_atlas/desktop_app.py): Native PySide6 6-tab app:
  1. **Pokédex**: Icon grid (`QListWidget.IconMode`) + Inspector (`IN PARTY` / `IN BOX` / `CAUGHT` / `SEEN` / `MISSING`, Forms, Stats, ROM Locations, Evolutions).
  2. **Trainers**: 3-column grid of ROM `trainers_full` (`is_special=1`) with NPC/team ROM sprites, locations, rewards, and `DEFEATED` / `UNDEFEATED` status.
  3. **Items**: 4-column grid of all 938 items with ROM-extracted `24x24` `item_sprites/*.png`, `Has Obtain Info` filter, category filter, and Poké Mart / Overworld Item Ball sources.
  4. **Mechanics**: 3-column Permanent Megas (99), ROM-decoded Mechanics cards (zero Discord prose), and 3-column Special Evolutions.
  5. **Map**: Exact 1:1 stitched ROM World Map (`connections_json`, `16px/tile`) with **actual ROM sprite pins** (`QGraphicsPixmapItem`) for Bosses/Legendaries, Special Trainers, and Regular Trainers (no item ball clutter).
  6. **Save Editor**: Party, Bag, PC Boxes, Trainer Info, Quick Actions (`Heal Party`, `Max Party PP`, `Unlock All 99 Megas`, `Complete NatDex`) with `.sav.bak` backups.
- [data_loader.py](file:///home/vibecoder/Projects/quetzal_atlas/data_loader.py): Loads `dexnav_database.db`, `TRAINERS_AND_ITEMS.md` (74 Poké Marts + 524 Overworld Item Balls), `trainers_full` (`is_special=1`), `_to_english()` cleanup, and `.sav` state (`SaveBlock1 + 0x3EA` eggs hatched).
- [extract_rom_assets.py](file:///home/vibecoder/Projects/quetzal_atlas/extract_rom_assets.py): Extracts 826 item sprites directly from `gItemIconTable` (`0x12C69E4`) in `Moemon Quetzal.gba`.
- [test_quetzal_atlas.py](file:///home/vibecoder/Projects/quetzal_atlas/test_quetzal_atlas.py): Pytest suite covering sprites, DB/doc parsing, save reader/editor, HTTP endpoints, and offscreen PySide6 UI.

## Launching
- Command: `quetzal-atlas` (`/home/vibecoder/.local/bin/quetzal-atlas`) or `python3 /home/vibecoder/Projects/quetzal_atlas/desktop_app.py`.

## Mandatory Rules for Any Resuming AI Agent
1. **NO Browser UI**: Develop and test [desktop_app.py](file:///home/vibecoder/Projects/quetzal_atlas/desktop_app.py) (PySide6), never launch Firefox/browser.
2. **NO External Sources / NO Discord Copy-Paste**: Every sprite, trainer, item, mechanic, and map coordinate must come strictly from `Moemon Quetzal.gba`, `dexnav_app/dexnav_database.db`, and reverse-engineered `dexnav_app/docs/`. Do NOT dump `wiki_data.json` Spanish/Discord prose.
3. **Actual ROM Sprite Pins on Map**: Use `QGraphicsPixmapItem` ROM sprites for Bosses/Legendaries, Special Trainers, and Trainers on the 1:1 stitched map (`16px/tile`).
4. **English Only**: Ensure any remaining non-English strings are replaced with ROM-decoded English names.
5. **Verify, Commit & Push**: Always run `QT_QPA_PLATFORM=offscreen pytest -v /home/vibecoder/Projects/quetzal_atlas/test_quetzal_atlas.py`, auto-commit/push to `origin master`, and send `notify-send`.
6. **Keep This File Updated**: Update `HANDOFF.md` before finishing any major change.
