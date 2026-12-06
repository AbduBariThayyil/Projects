"""DexNav — Event-driven save file watcher and Pokédex synchronization controller."""

from dataclasses import dataclass, field
import os
import sqlite3
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from .dexnav_save_reader import DexNavSaveParser, SaveSnapshot


class SaveSyncController(QObject):
    """Watches the .sav file with QFileSystemWatcher (zero polling) and emits snapshots."""

    snapshot_updated = Signal(object)

    def __init__(
        self,
        save_path: str = "/home/vibecoder/Games/Console Games/GBA/Moemon Quetzal.sav",
        db_path: str = "/home/vibecoder/Projects/dexnav_app/dexnav_database.db",
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.save_path = save_path
        self.db_path = db_path
        self._last_mtime: float = 0.0

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(150)
        self._debounce.timeout.connect(self.refresh_now)

        self._watcher = QFileSystemWatcher(self)
        self._attach_watch_paths()
        self._watcher.fileChanged.connect(self._on_fs_event)
        self._watcher.directoryChanged.connect(self._on_fs_event)

    def _attach_watch_paths(self) -> None:
        if os.path.exists(self.save_path):
            self._watcher.addPath(self.save_path)
        save_dir = os.path.dirname(self.save_path)
        if save_dir and os.path.isdir(save_dir):
            self._watcher.addPath(save_dir)

    def _on_fs_event(self, _path: str) -> None:
        if os.path.exists(self.save_path) and self.save_path not in self._watcher.files():
            self._watcher.addPath(self.save_path)
        self._debounce.start()

    def refresh_now(self, force: bool = False) -> Optional[SaveSnapshot]:
        """Parse the active save file, sync database tables, and emit updated snapshot."""
        if not os.path.exists(self.save_path):
            return None

        mtime = os.path.getmtime(self.save_path)
        if not force and mtime == self._last_mtime:
            return None
        self._last_mtime = mtime

        parser = DexNavSaveParser(self.save_path, self.db_path)
        parser.load()

        player = parser.get_player_info()
        party = parser.get_party_pokemon()
        boxes = parser.get_box_pokemon()
        nat_caught = parser.get_pokedex_bitfield_natdex()
        nat_seen = parser.get_pokedex_bitfield_seen_natdex()
        caught_sp = parser.get_all_caught_species()
        seen_sp = parser.get_all_seen_species()
        player_pos = parser.get_player_location()
        set_flags = parser.get_set_flags()
        defeated_trainers = {f - 0x500 for f in set_flags if 0x500 <= f < 0x500 + 1024}

        # Detect shiny/radiant species
        shiny_species = set()
        radiant_species = set()
        for mon in party:
            if mon.get("shiny"):
                shiny_species.add(mon["species_id"])
            if mon.get("radiant"):
                radiant_species.add(mon["species_id"])
        for mon in boxes:
            if mon.get("shiny"):
                shiny_species.add(mon["species_id"])
            if mon.get("radiant"):
                radiant_species.add(mon["species_id"])

        # Build held_locations and held_instances
        held_locations: Dict[int, List[str]] = {}
        held_instances: Dict[int, List[Dict[str, Any]]] = {}
        protected_locs: Set[str] = set()

        for mon in party:
            sid = mon.get("species_id")
            if sid:
                loc = f"Party Slot {mon['slot']} (Lv.{mon.get('level', '?')})"
                held_locations.setdefault(sid, []).append(loc)
                is_prot = mon.get("level", 0) >= 100
                if is_prot:
                    protected_locs.add(loc)
                iid = int(mon.get("item_id") or 0)
                held_instances.setdefault(sid, []).append({
                    "loc": loc,
                    "species_id": sid,
                    "nickname": mon.get("nickname") or "",
                    "level": mon.get("level", 1),
                    "exp": mon.get("exp", 0),
                    "shiny": bool(mon.get("shiny", False)),
                    "radiant": bool(mon.get("radiant", False)),
                    "nature": mon.get("nature_name") or "Hardy",
                    "ability": mon.get("ability_num", 0),
                    "item": str(iid),
                    "ivs": list(mon.get("ivs") or [0] * 6),
                    "evs": list(mon.get("evs") or [0] * 6),
                    "moves": list(mon.get("moves") or []),
                    "is_protected": is_prot,
                    "is_party": True,
                })

        for mon in boxes:
            sid = mon.get("species_id")
            if sid:
                loc = f"Box {mon['box']} Slot {mon['slot']}"
                held_locations.setdefault(sid, []).append(loc)
                is_prot = mon.get("box") == 45 or mon.get("exp", 0) >= 1059860
                if is_prot:
                    protected_locs.add(loc)
                iid = int(mon.get("item_id") or 0)
                held_instances.setdefault(sid, []).append({
                    "loc": loc,
                    "species_id": sid,
                    "nickname": mon.get("nickname") or "",
                    "level": mon.get("level", 1),
                    "exp": mon.get("exp", 0),
                    "shiny": bool(mon.get("shiny", False)),
                    "radiant": bool(mon.get("radiant", False)),
                    "nature": mon.get("nature_name") or "Hardy",
                    "ability": mon.get("ability_num", 0),
                    "item": str(iid),
                    "ivs": list(mon.get("ivs") or [0] * 6),
                    "evs": list(mon.get("evs") or [0] * 6),
                    "moves": list(mon.get("moves") or []),
                    "is_protected": is_prot,
                    "is_party": False,
                })

        snap = SaveSnapshot(
            player_name=player["name"],
            play_time=player["play_time_str"],
            money=parser.get_money(),
            nat_caught=nat_caught,
            nat_seen=nat_seen,
            caught_species=caught_sp,
            seen_species=seen_sp,
            shiny_species=shiny_species,
            radiant_species=radiant_species,
            held_locations=held_locations,
            protected_species_locs=protected_locs,
            party_count=len(party),
            box_count=len(boxes),
            synced_at=time.strftime("%H:%M:%S"),
            player_pos=player_pos,
            defeated_trainers=defeated_trainers,
            set_flags=set_flags,
            held_instances=held_instances,
        )

        # Update database
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        try:
            cur = conn.cursor()
            # Update user_pokedex from nat_caught/nat_seen
            for nat in nat_caught:
                cur.execute(
                    "INSERT OR REPLACE INTO user_pokedex (species_id, caught, seen) VALUES (?, 1, 1)",
                    (nat,)
                )
            for nat in nat_seen - nat_caught:
                cur.execute(
                    "INSERT OR REPLACE INTO user_pokedex (species_id, caught, seen) VALUES (?, 0, 1)",
                    (nat,)
                )
            conn.commit()
        finally:
            conn.close()

        self.snapshot_updated.emit(snap)
        return snap