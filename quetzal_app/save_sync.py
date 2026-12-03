"""Event-driven save file watcher and Pokédex synchronization controller."""

from dataclasses import dataclass, field
import os
import sqlite3
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

import quetzal_save_reader
from .theme import DB_PATH, DEFAULT_SAV_PATH


@dataclass
class SaveSnapshot:
    """Immutable view of parsed save state and storage presence."""

    player_name: str = "Unknown"
    play_time: str = "0:00"
    money: int = 0
    nat_caught: Set[int] = field(default_factory=set)
    nat_seen: Set[int] = field(default_factory=set)
    caught_species: Set[int] = field(default_factory=set)
    seen_species: Set[int] = field(default_factory=set)
    held_locations: Dict[int, List[str]] = field(default_factory=dict)
    protected_species_locs: Set[str] = field(default_factory=set)
    party_count: int = 0
    box_count: int = 0
    synced_at: str = ""
    player_pos: Tuple[int, int, int, int] = (0, 9, 10, 10)
    defeated_trainers: Set[int] = field(default_factory=set)
    set_flags: Set[int] = field(default_factory=set)
    held_instances: Dict[int, List[Dict[str, Any]]] = field(default_factory=dict)


class SaveSyncController(QObject):
    """Watches the .sav file with QFileSystemWatcher (zero polling) and emits snapshots."""

    snapshot_updated = Signal(object)

    def __init__(
        self,
        save_path: str = DEFAULT_SAV_PATH,
        db_path: str = DB_PATH,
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

        parser = quetzal_save_reader.QuetzalSaveParser(self.save_path, db_path=self.db_path)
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

        conn = sqlite3.connect(self.db_path, timeout=15.0)
        try:
            quetzal_save_reader.update_database_user_pokedex(
                self.save_path, self.db_path, existing_conn=conn
            )
            cur = conn.cursor()
            move_names = dict(cur.execute("SELECT id, name FROM moves").fetchall())
            item_names = dict(cur.execute("SELECT id, name FROM items").fetchall())
            sp_abilities = {
                pid: (ab or "", hab or "")
                for pid, ab, hab in cur.execute("SELECT id, abilities, hidden_ability FROM pokemon").fetchall()
            }
        finally:
            conn.close()

        def _resolve_ability(sp_id: int, ab_num: int) -> str:
            ab_str, hab = sp_abilities.get(sp_id, ("", ""))
            parts = [a.strip() for a in ab_str.split("/") if a.strip()]
            if not parts:
                parts = [a.strip() for a in ab_str.split(",") if a.strip()]
            if ab_num == 2 and hab and hab not in ("None", "-", ""):
                return f"{hab} (HA)"
            if 0 <= ab_num < len(parts):
                return parts[ab_num]
            if hab and ab_num >= len(parts) and hab not in ("None", "-", ""):
                return f"{hab} (HA)"
            return parts[0] if parts else f"Slot {ab_num}"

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
                    "nature": mon.get("nature_name") or "Hardy",
                    "ability": _resolve_ability(sid, int(mon.get("ability_num", 0))),
                    "item": item_names.get(iid, "") if iid else "None",
                    "ivs": list(mon.get("ivs") or [0] * 6),
                    "evs": list(mon.get("evs") or [0] * 6),
                    "moves": [move_names.get(m, f"Move #{m}") for m in (mon.get("moves") or []) if m],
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
                    "nature": mon.get("nature_name") or "Hardy",
                    "ability": _resolve_ability(sid, int(mon.get("ability_num", 0))),
                    "item": item_names.get(iid, "") if iid else "None",
                    "ivs": list(mon.get("ivs") or [0] * 6),
                    "evs": list(mon.get("evs") or [0] * 6),
                    "moves": [move_names.get(m, f"Move #{m}") for m in (mon.get("moves") or []) if m],
                    "is_protected": is_prot,
                    "is_party": False,
                })

        snap = SaveSnapshot(
            player_name=player.get("name", "Player"),
            play_time=player.get("short_time_str", "0:00"),
            money=player.get("money", 0),
            nat_caught=nat_caught,
            nat_seen=nat_seen,
            caught_species=caught_sp,
            seen_species=seen_sp,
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
        self.snapshot_updated.emit(snap)
        return snap
