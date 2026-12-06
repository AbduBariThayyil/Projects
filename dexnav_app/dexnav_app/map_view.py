"""Interactive 1-to-1 ROM world/interior map with authentic 16x16 tilesets, clickable warps, Auto-LOD sprites, and live save sync."""

import json
import os
import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QAbstractListModel, QModelIndex, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QMouseEvent, QPainter, QPen, QPixmap, QWheelEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..dexnav_save_sync import SaveSnapshot
from ..dexnav_theme import (
    ASSETS_MAP_TILES_DIR,
    DB_PATH,
    format_species_display_name,
    get_map_tile_pixmap,
    get_npc_sprite_pixmap,
    get_sprite_pixmap,
)

VIEW_MODES = [
    ("Hoenn Overworld (1:1)", "hoenn"),
    ("Safari Zone (1:1)", "safari"),
    ("Single Map / Interior Cave & House", "single"),
]

# Classes considered Gym / League / Boss Rematch milestones
GYM_LEAGUE_CLASSES = frozenset({
    "LEADER",
    "ELITE FOUR",
    "CHAMPION",
    "FRONTIER BRAIN",
    "MAGMA LEADER",
    "AQUA LEADER",
    "RIVAL",
    "PKMN TRAINER",
})


class DirectoryListModel(QAbstractListModel):
    """Virtual list model for searchable Trainers, Static Encounters, and Maps."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._items: List[Dict[str, Any]] = []
        self._defeated_trainers: Set[int] = set()
        self._caught_species: Set[int] = set()
        self._set_flags: Set[int] = set()

    def set_items(self, items: List[Dict[str, Any]]) -> None:
        self.beginResetModel()
        self._items = items
        self.endResetModel()

    def set_save_state(
        self,
        defeated_trainers: Set[int],
        caught_species: Set[int],
        set_flags: Set[int],
    ) -> None:
        self._defeated_trainers = set(defeated_trainers)
        self._caught_species = set(caught_species)
        self._set_flags = set(set_flags)
        if self._items:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._items) - 1, 0))

    def item_at(self, row: int) -> Optional[Dict[str, Any]]:
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    def _is_done(self, it: Dict[str, Any]) -> bool:
        k = it["entry_kind"]
        if k in ("trainer", "special_trainer"):
            return it["trainer_id"] in self._defeated_trainers
        if k == "static":
            # object_flag_id is FLAG_HIDE_* (1 while hidden); only caught_species reflects real capture.
            return int(it.get("species_id") or 0) in self._caught_species
        return False

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        it = self._items[index.row()]
        kind = it["entry_kind"]
        done = self._is_done(it)

        if role == Qt.DisplayRole:
            suffix = " ✓" if done else ""
            if kind == "static":
                return f"◆ {it['species_name']} (Lv.{it['level']}) · {it['map_name']}{suffix}"
            if kind in ("trainer", "special_trainer"):
                star = "✦" if it.get("has_mega") else ("★" if kind == "special_trainer" else "●")
                lv = it.get("level_max") or 0
                lv_tag = f" [Lv.{lv}]" if lv > 0 else ""
                return f"{star} {it['name']} ({it['class_name']}){lv_tag} · {it['map_name']}{suffix}"
            return f"⌖ {it['name']} ({it['width']}×{it['height']}) · Map ({it['map_group']},{it['map_num']})"

        if role == Qt.ForegroundRole:
            if done:
                return QColor("#64748b")
            if kind == "static":
                return QColor("#8dd39e")
            if kind in ("trainer", "special_trainer") and it.get("has_mega"):
                return QColor("#d8b4fe")
            if kind == "special_trainer":
                return QColor("#f7b277")
            if kind == "trainer":
                return QColor("#7b9be0")
            return QColor("#c9bfcf")

        if role == Qt.UserRole:
            return it
        return None


class OneToOneMapCanvas(QWidget):
    """High-speed pannable/zoomable 1:1 ROM canvas with real 16x16 tilesets, clickable warps, and Auto-LOD sprites."""

    pin_selected = Signal(dict)
    map_clicked = Signal(tuple, int, int)
    warp_clicked = Signal(int, int)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(280, 320)
        self._placed_maps: List[Dict[str, Any]] = []
        self._map_lookup: Dict[Tuple[int, int], Dict[str, Any]] = {}
        self._pins: List[Dict[str, Any]] = []
        self._warps_world: List[Dict[str, Any]] = []
        self._fallback_pixmap: Optional[QPixmap] = None
        self._world_bounds = QRectF(0, 0, 100, 100)
        self._zoom: float = 2.6
        self._pan = QPointF(24.0, 24.0)
        self._dragging = False
        self._drag_moved = False
        self._last_mouse = QPointF()
        self._hover_pin: Optional[Dict[str, Any]] = None
        self._hover_warp: Optional[Dict[str, Any]] = None
        self._selected_pin_key: Any = None
        self._hover_tile_info = "Scroll to zoom · Drag to pan · Click doorways/caves to enter interiors"
        self._auto_fit_pending = True
        self._player_marker: Optional[Tuple[int, int, int, int]] = None  # (mg, mn, x, y)
        self._is_single_view: bool = False

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._auto_fit_pending:
            QTimer.singleShot(0, self._apply_pending_fit)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._auto_fit_pending and self.width() > 50 and self.height() > 50:
            self._apply_pending_fit()

    def _apply_pending_fit(self) -> None:
        if self._auto_fit_pending and self.width() > 50 and self.height() > 50:
            self._auto_fit_pending = False
            self.fit_to_view()

    def set_player_marker(self, pos: Optional[Tuple[int, int, int, int]]) -> None:
        self._player_marker = pos
        self.update()

    def get_view_state(self) -> Tuple[float, float, float]:
        return self._zoom, self._pan.x(), self._pan.y()

    def restore_view_state(self, zoom: float, pan_x: float, pan_y: float) -> None:
        self._auto_fit_pending = False
        self._zoom = zoom
        self._pan = QPointF(pan_x, pan_y)
        self.update()

    def set_scene(
        self,
        placed_maps: List[Dict[str, Any]],
        pins: List[Dict[str, Any]],
        all_maps_meta: Dict[Tuple[int, int], Dict[str, Any]],
        fit: bool = True,
        is_single_view: bool = False,
    ) -> None:
        self._placed_maps = placed_maps
        self._map_lookup = all_maps_meta
        self._pins = pins
        self._is_single_view = is_single_view
        self._hover_pin = None
        self._hover_warp = None

        self._warps_world = []
        for pm in placed_maps:
            for w in pm.get("warps", []):
                dk = (w["dest_group"], w["dest_num"])
                dest_meta = all_maps_meta.get(dk)
                if dest_meta is None:
                    continue
                self._warps_world.append({
                    "wx": pm["ox"] + w["x"],
                    "wy": pm["oy"] + w["y"],
                    "lx": w["x"],
                    "ly": w["y"],
                    "src_group": pm["map_group"],
                    "src_num": pm["map_num"],
                    "dest_group": w["dest_group"],
                    "dest_num": w["dest_num"],
                    "dest_name": dest_meta["name"],
                })

        self._rebuild_bounds_and_fallback()
        if fit:
            if self.width() > 50 and self.height() > 50 and self.isVisible():
                self._auto_fit_pending = False
                self.fit_to_view()
            else:
                self._auto_fit_pending = True
        self.update()

    def set_selected_pin(self, pin: Optional[Dict[str, Any]]) -> None:
        self._selected_pin_key = pin.get("pin_key") if pin else None
        self.update()

    def center_on_world_tile(self, wx: float, wy: float, min_zoom: float = 12.0) -> None:
        self._auto_fit_pending = False
        if self._zoom < min_zoom:
            self._zoom = min_zoom
        self._pan = QPointF(
            self.width() * 0.5 - wx * self._zoom,
            self.height() * 0.5 - wy * self._zoom,
        )
        self.update()

    def fit_to_view(self) -> None:
        b = self._world_bounds
        if b.width() <= 0 or b.height() <= 0:
            return
        vw = max(200, self.width() - 40)
        vh = max(200, self.height() - 40)
        z = min(vw / b.width(), vh / b.height())
        self._zoom = max(1.2, min(28.0, z))
        self._pan = QPointF(
            (self.width() - b.width() * self._zoom) * 0.5 - b.left() * self._zoom,
            (self.height() - b.height() * self._zoom) * 0.5 - b.top() * self._zoom,
        )
        self.update()

    def _rebuild_bounds_and_fallback(self) -> None:
        if not self._placed_maps:
            self._world_bounds = QRectF(0, 0, 20, 20)
            self._fallback_pixmap = None
            return

        min_x = min(pm["ox"] for pm in self._placed_maps)
        min_y = min(pm["oy"] for pm in self._placed_maps)
        max_x = max(pm["ox"] + pm["width"] for pm in self._placed_maps)
        max_y = max(pm["oy"] + pm["height"] for pm in self._placed_maps)
        self._world_bounds = QRectF(min_x, min_y, max_x - min_x, max_y - min_y)

        # Build lightweight fallback image only for maps lacking a cached 16x16 PNG
        missing = [
            pm for pm in self._placed_maps
            if not os.path.exists(os.path.join(ASSETS_MAP_TILES_DIR, f"{pm['map_group']}_{pm['map_num']}.png"))
        ]
        if not missing:
            self._fallback_pixmap = None
            return

        img = QImage(max(1, int(max_x - min_x)), max(1, int(max_y - min_y)), QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        clr_land = QColor("#4e7c5b").rgba()
        clr_elev = QColor("#8f7c5c").rgba()
        clr_water = QColor("#2f6ea8").rgba()
        clr_wall = QColor("#2a2c44").rgba()
        for pm in missing:
            ox, oy = int(pm["ox"] - min_x), int(pm["oy"] - min_y)
            w, h, grid = pm["width"], pm["height"], pm["terrain_grid"]
            if not grid or len(grid) < w * h:
                continue
            for idx, ch in enumerate(grid[: w * h]):
                img.setPixel(
                    ox + (idx % w),
                    oy + (idx // w),
                    clr_wall if ch == "#" else (clr_water if ch == "~" else (clr_elev if ch == "^" else clr_land)),
                )
        self._fallback_pixmap = QPixmap.fromImage(img)

    def _world_to_screen(self, wx: float, wy: float) -> QPointF:
        return QPointF(wx * self._zoom + self._pan.x(), wy * self._zoom + self._pan.y())

    def _screen_to_world(self, sx: float, sy: float) -> Tuple[float, float]:
        return (sx - self._pan.x()) / self._zoom, (sy - self._pan.y()) / self._zoom

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#141926"))
        view_rect = QRectF(self.rect())

        # Draw cached 16x16 real in-game map tiles per visible map chunk (exact shared-edge integer snapping)
        p.setRenderHint(QPainter.SmoothPixmapTransform, self._zoom < 3.0)
        z = self._zoom
        px, py = self._pan.x(), self._pan.y()
        for pm in self._placed_maps:
            x1 = round(pm["ox"] * z + px)
            y1 = round(pm["oy"] * z + py)
            x2 = round((pm["ox"] + pm["width"]) * z + px)
            y2 = round((pm["oy"] + pm["height"]) * z + py)
            rect = QRect(x1, y1, max(1, x2 - x1), max(1, y2 - y1))
            if not QRectF(rect).intersects(view_rect):
                continue
            tile_pm = get_map_tile_pixmap(pm["map_group"], pm["map_num"])
            if tile_pm is not None:
                p.drawPixmap(rect, tile_pm)

        if self._fallback_pixmap is not None:
            b = self._world_bounds
            dest = QRectF(
                b.left() * self._zoom + self._pan.x(),
                b.top() * self._zoom + self._pan.y(),
                b.width() * self._zoom,
                b.height() * self._zoom,
            )
            p.drawPixmap(dest.toRect(), self._fallback_pixmap)

        # Draw map borders & titles
        border_pen = QPen(QColor(240, 225, 200, 75), 1.0)
        p.setFont(QFont("Inter", 8, QFont.Bold))
        for pm in self._placed_maps:
            x1 = round(pm["ox"] * z + px)
            y1 = round(pm["oy"] * z + py)
            x2 = round((pm["ox"] + pm["width"]) * z + px)
            y2 = round((pm["oy"] + pm["height"]) * z + py)
            rect = QRectF(x1, y1, max(1, x2 - x1), max(1, y2 - y1))
            if not rect.intersects(view_rect):
                continue
            p.setPen(border_pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(rect)
            if not self._is_single_view and rect.width() >= 68 and rect.height() >= 22:
                # Semi-opaque label pill for legibility over real textures
                txt_rect = QRectF(rect.left() + 4, rect.top() + 4, min(rect.width() - 8, 175), 18)
                p.fillRect(txt_rect, QColor(15, 19, 32, 165))
                p.setPen(QColor(248, 240, 224, 230))
                p.drawText(txt_rect.adjusted(4, 0, -4, 0), Qt.AlignVCenter | Qt.AlignLeft, pm["name"])

        # Subtle tile grid at high zoom
        if self._zoom >= 13.0:
            p.setPen(QPen(QColor(255, 255, 255, 22), 1.0))
            for pm in self._placed_maps:
                tl = self._world_to_screen(pm["ox"], pm["oy"])
                rect = QRectF(tl.x(), tl.y(), pm["width"] * self._zoom, pm["height"] * self._zoom)
                if not rect.intersects(view_rect):
                    continue
                for gx in range(1, pm["width"]):
                    xs = tl.x() + gx * self._zoom
                    p.drawLine(QPointF(xs, rect.top()), QPointF(xs, rect.bottom()))
                for gy in range(1, pm["height"]):
                    ys = tl.y() + gy * self._zoom
                    p.drawLine(QPointF(rect.left(), ys), QPointF(rect.right(), ys))

        # Draw clickable Warp Portals (caves, doors, stairs)
        if self._zoom >= 4.0 or self._is_single_view:
            for w in self._warps_world:
                tl = self._world_to_screen(w["wx"], w["wy"])
                wrect = QRectF(tl.x(), tl.y(), self._zoom, self._zoom)
                if not wrect.intersects(view_rect):
                    continue
                is_whov = w is self._hover_warp
                p.setPen(QPen(QColor("#38bdf8" if not is_whov else "#fde047"), 2.0 if is_whov else 1.5))
                p.setBrush(QColor(56, 189, 248, 65 if not is_whov else 115))
                p.drawRoundedRect(wrect.adjusted(1, 1, -1, -1), 2.5, 2.5)
                if self._zoom >= 10.0:
                    p.setPen(QColor("#ffffff"))
                    p.setFont(QFont("Inter", max(6, int(self._zoom * 0.42)), QFont.Bold))
                    p.drawText(wrect, Qt.AlignCenter, "⬈")

        # Draw Trainer & Static Pins with Auto-LOD (Dots when far -> Overworld/Pokemon sprites when zoomed or inside)
        use_sprites = self._is_single_view or self._zoom >= 10.0
        for pin in self._pins:
            pt = self._world_to_screen(pin["wx"] + 0.5, pin["wy"] + 0.5)
            if not view_rect.adjusted(-32, -32, 32, 32).contains(pt):
                continue

            is_sel = pin.get("pin_key") == self._selected_pin_key
            is_hov = pin is self._hover_pin
            done = bool(pin.get("completed"))
            kind = pin["pin_kind"]

            if kind == "static":
                fill = QColor("#8dd39e")
            elif kind == "mega_trainer":
                fill = QColor("#c084fc")
            elif kind == "special_trainer":
                fill = QColor("#f7b277")
            else:
                fill = QColor("#7b9be0")

            p.save()
            if done and not is_sel and not is_hov:
                p.setOpacity(0.32)

            if use_sprites:
                tile_bottom = self._world_to_screen(pin["wx"] + 0.5, pin["wy"] + 1.0)
                pm_spr: Optional[QPixmap] = None
                if kind == "static":
                    pm_spr = get_sprite_pixmap(int(pin.get("species_id") or 0), size=max(20, int(self._zoom * 1.9)))
                else:
                    gfx_id = int(pin.get("gfx_id", -1))
                    raw_npc = get_npc_sprite_pixmap(gfx_id)
                    if raw_npc is not None:
                        scale = max(1.0, self._zoom / 16.0)
                        pm_spr = raw_npc.scaled(
                            int(raw_npc.width() * scale),
                            int(raw_npc.height() * scale),
                            Qt.KeepAspectRatio,
                            Qt.FastTransformation,
                        )
                    elif pin.get("lead_species_id"):
                        pm_spr = get_sprite_pixmap(int(pin["lead_species_id"]), size=max(18, int(self._zoom * 1.5)))

                # Ground ring highlight
                ring_r = max(6.0, self._zoom * 0.45)
                if is_sel or is_hov:
                    p.setPen(QPen(QColor("#ffffff"), 2.2))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(pt, ring_r + 3.0, ring_r + 3.0)
                p.setPen(QPen(QColor("#0f172a"), 1.3))
                p.setBrush(QBrush(QColor(fill.red(), fill.green(), fill.blue(), 170)))
                p.drawEllipse(pt, ring_r, ring_r)

                if pm_spr is not None and not pm_spr.isNull():
                    p.drawPixmap(
                        int(tile_bottom.x() - pm_spr.width() * 0.5),
                        int(tile_bottom.y() - pm_spr.height()),
                        pm_spr,
                    )
                if done:
                    p.setOpacity(0.95)
                    p.setPen(QColor("#4ade80"))
                    p.setFont(QFont("Inter", max(7, int(self._zoom * 0.48)), QFont.Bold))
                    p.drawText(QRectF(pt.x() - 8, pt.y() - 8, 16, 16), Qt.AlignCenter, "✓")
            else:
                r = 6.8 if kind in ("static", "mega_trainer", "special_trainer") else 4.6
                if is_sel or is_hov:
                    r += 2.4
                    p.setPen(QPen(QColor("#fcf4eb"), 2.0))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(pt, r + 3.2, r + 3.2)
                p.setPen(QPen(QColor("#0f172a"), 1.3))
                p.setBrush(QBrush(fill))
                if kind == "static":
                    poly = [
                        QPointF(pt.x(), pt.y() - r),
                        QPointF(pt.x() + r, pt.y()),
                        QPointF(pt.x(), pt.y() + r),
                        QPointF(pt.x() - r, pt.y()),
                    ]
                    p.drawPolygon(poly)
                else:
                    p.drawEllipse(pt, r, r)
            p.restore()

        # Draw active Player GPS Position ("Where am I?")
        if self._player_marker is not None:
            pm_g, pm_n, px_t, py_t = self._player_marker
            for pm in self._placed_maps:
                if pm["map_group"] == pm_g and pm["map_num"] == pm_n:
                    ppt = self._world_to_screen(pm["ox"] + px_t + 0.5, pm["oy"] + py_t + 0.5)
                    p.setPen(QPen(QColor("#22d3ee"), 2.5))
                    p.setBrush(QColor(34, 211, 238, 80))
                    pr = max(8.0, self._zoom * 0.6)
                    p.drawEllipse(ppt, pr, pr)
                    p.setBrush(QColor("#06b6d4"))
                    p.drawEllipse(ppt, 4.5, 4.5)
                    p.setFont(QFont("Inter", 8, QFont.Bold))
                    p.fillRect(QRectF(ppt.x() - 16, ppt.y() - pr - 18, 32, 15), QColor(15, 23, 42, 220))
                    p.setPen(QColor("#67e8f9"))
                    p.drawText(QRectF(ppt.x() - 16, ppt.y() - pr - 18, 32, 15), Qt.AlignCenter, "YOU")
                    break

        # HUD Pill at top-left
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 19, 32, 225))
        hud_rect = QRectF(10, 10, min(self.width() - 20, 620), 28)
        p.drawRoundedRect(hud_rect, 5, 5)
        p.setPen(QColor("#f3e6dc"))
        p.setFont(QFont("Inter", 9, QFont.Bold))
        p.drawText(hud_rect.adjusted(10, 0, -10, 0), Qt.AlignVCenter | Qt.AlignLeft, self._hover_tile_info)

        # Clean Bottom Legend (no Boss entries; auto-wrap onto 2 rows when narrow)
        lx_avail = max(220, self.width() - 20)
        two_row = lx_avail < 520
        leg_h = 40 if two_row else 24
        legend_rect = QRectF(10, self.height() - leg_h - 8, lx_avail, leg_h)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 19, 32, 225))
        p.drawRoundedRect(legend_rect, 5, 5)
        p.setFont(QFont("Inter", 8, QFont.Bold))
        items_leg = [
            ("#f7b277", "★ Special"),
            ("#c084fc", "✦ Mega Trn"),
            ("#7b9be0", "● Trainer"),
            ("#8dd39e", "◆ Static"),
            ("#38bdf8", "⬈ Warp"),
        ]
        if two_row:
            cols = 3
            cw = (lx_avail - 16) / cols
            for i_l, (clr, txt) in enumerate(items_leg):
                col_i, row_i = i_l % cols, i_l // cols
                lx = legend_rect.left() + 8 + col_i * cw
                ly = legend_rect.top() + 10 + row_i * 18
                p.setBrush(QColor(clr))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(lx + 4, ly), 3.5, 3.5)
                p.setPen(QColor("#f3e6dc"))
                p.drawText(QRectF(lx + 10, ly - 8, cw - 10, 16), Qt.AlignVCenter, txt)
        else:
            step_x = min(120.0, (lx_avail - 16) / len(items_leg))
            lx = legend_rect.left() + 8
            ly = legend_rect.center().y()
            for clr, txt in items_leg:
                p.setBrush(QColor(clr))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(lx + 4, ly), 3.5, 3.5)
                p.setPen(QColor("#f3e6dc"))
                p.drawText(QRectF(lx + 10, legend_rect.top(), step_x - 10, legend_rect.height()), Qt.AlignVCenter, txt)
                lx += step_x

    def wheelEvent(self, event: QWheelEvent) -> None:
        self._auto_fit_pending = False
        delta = event.angleDelta().y()
        factor = 1.18 if delta > 0 else (1.0 / 1.18)
        new_z = max(1.0, min(32.0, self._zoom * factor))
        pos = event.position()
        wx, wy = self._screen_to_world(pos.x(), pos.y())
        self._zoom = new_z
        self._pan = QPointF(pos.x() - wx * self._zoom, pos.y() - wy * self._zoom)
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_moved = False
            self._last_mouse = event.position()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        if self._dragging:
            diff = pos - self._last_mouse
            if diff.manhattanLength() > 2:
                self._drag_moved = True
            self._pan += diff
            self._last_mouse = pos
            self.update()
            return

        # Hit test pins first
        best_pin = None
        best_d = 14.0 if self._zoom >= 10.0 else 12.0
        for pin in self._pins:
            pt = self._world_to_screen(pin["wx"] + 0.5, pin["wy"] + 0.5)
            d = (pt - pos).manhattanLength()
            if d < best_d:
                best_d = d
                best_pin = pin

        self._hover_pin = best_pin
        wx, wy = self._screen_to_world(pos.x(), pos.y())
        tx, ty = int(wx), int(wy)

        hover_warp = None
        if best_pin is None and (self._zoom >= 4.0 or self._is_single_view):
            for w in self._warps_world:
                if int(w["wx"]) == tx and int(w["wy"]) == ty:
                    hover_warp = w
                    break
        self._hover_warp = hover_warp

        map_hit = self._find_map_at(wx, wy)
        if best_pin:
            self._hover_tile_info = best_pin["summary"]
        elif hover_warp:
            self._hover_tile_info = (
                f"🚪 Enter {hover_warp['dest_name']} ({hover_warp['dest_group']},{hover_warp['dest_num']})  ·  Click to open interior"
            )
        elif map_hit:
            lx = int(wx - map_hit["ox"])
            ly = int(wy - map_hit["oy"])
            self._hover_tile_info = f"{map_hit['name']} ({map_hit['map_group']},{map_hit['map_num']})  ·  Tile ({lx}, {ly})"
        else:
            self._hover_tile_info = "Scroll to zoom · Drag to pan · Click doorways/caves to enter interiors"
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            was_drag = self._drag_moved
            self._dragging = False
            if not was_drag:
                if self._hover_pin is not None:
                    self._selected_pin_key = self._hover_pin.get("pin_key")
                    self.pin_selected.emit(self._hover_pin)
                    self.update()
                elif self._hover_warp is not None:
                    self.warp_clicked.emit(self._hover_warp["dest_group"], self._hover_warp["dest_num"])
                else:
                    wx, wy = self._screen_to_world(event.position().x(), event.position().y())
                    mhit = self._find_map_at(wx, wy)
                    if mhit:
                        self.map_clicked.emit(
                            (mhit["map_group"], mhit["map_num"]),
                            int(wx - mhit["ox"]),
                            int(wy - mhit["oy"]),
                        )

    def _find_map_at(self, wx: float, wy: float) -> Optional[Dict[str, Any]]:
        for pm in self._placed_maps:
            if pm["ox"] <= wx < pm["ox"] + pm["width"] and pm["oy"] <= wy < pm["oy"] + pm["height"]:
                return pm
        return None


class MapTrainersBossesView(QWidget):
    """Full 1-to-1 Hoenn World & Interior Map with Trainers, Static Legends, Clickable Warps, and Live Save Sync."""

    open_in_pokedex = Signal(int)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self.maps_by_id: Dict[Tuple[int, int], Dict[str, Any]] = {}
        self.all_trainers: List[Dict[str, Any]] = []
        self.all_statics: List[Dict[str, Any]] = []
        self.encounters_by_map: Dict[Tuple[int, int], List[Dict[str, Any]]] = {}
        self.legendary_reqs: Dict[int, Dict[str, str]] = {}
        self.placed_offsets: Dict[Tuple[int, int], Tuple[float, float]] = {}
        self.current_mode = "hoenn"
        self.current_single_map: Tuple[int, int] = (24, 84)
        self.selected_species_for_dex: Optional[int] = None
        self._snapshot: Optional[SaveSnapshot] = None
        self._nav_stack: List[Tuple[str, Tuple[int, int], float, float, float, str]] = []

        self._load_world_data()
        self._overworld_ids: Set[Tuple[int, int]] = {
            (pm["map_group"], pm["map_num"]) for pm in self._stitch_component([(0, 2)], skip_edges={((0, 18), (0, 10))})
        }
        self._safari_ids: Set[Tuple[int, int]] = {
            (pm["map_group"], pm["map_num"]) for pm in self._stitch_component([(26, 0)])
        }
        self._build_ui()
        self._load_scene_for_mode(fit=True)
        self._rebuild_directory()

    def _load_world_data(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        cur = conn.cursor()

        for row in cur.execute(
            """
            SELECT map_group, map_num, name, region, mapsec, mapsec_x, mapsec_y,
                   mapsec_w, mapsec_h, width, height, connections_json, warps_json, terrain_grid
            FROM maps
            WHERE region = 'Hoenn' OR map_group <= 33
            """
        ).fetchall():
            mg, mn = row[0], row[1]
            self.maps_by_id[(mg, mn)] = {
                "map_group": mg,
                "map_num": mn,
                "name": row[2],
                "region": "Hoenn",
                "mapsec": row[4],
                "mapsec_x": row[5],
                "mapsec_y": row[6],
                "mapsec_w": row[7],
                "mapsec_h": row[8],
                "width": row[9],
                "height": row[10],
                "connections": json.loads(row[11] or "[]"),
                "warps": json.loads(row[12] or "[]"),
                "terrain_grid": row[13] or "",
            }

        for row in cur.execute(
            """
            SELECT trainer_id, name, trainer_class, class_name, is_special, party_size,
                   level_max, has_mega, object_gfx_id, object_flag_id,
                   party_json, map_group, map_num, map_name, region, x, y
            FROM trainers_full
            ORDER BY is_special DESC, has_mega DESC, map_group ASC, map_num ASC, trainer_id ASC
            """
        ).fetchall():
            mg, mn, reg = row[11], row[12], row[14]
            if mg >= 0 and (mg, mn) not in self.maps_by_id:
                continue
            if mg < 0 and reg in ("Kanto", "Johto", "Sevii Islands"):
                continue
            party = json.loads(row[10] or "[]")
            cls_u = (row[3] or "").upper()
            is_gym_league = bool(row[4]) or any(k in cls_u for k in GYM_LEAGUE_CLASSES)
            self.all_trainers.append({
                "trainer_id": row[0],
                "name": row[1],
                "trainer_class": row[2],
                "class_name": row[3],
                "is_special": bool(row[4]),
                "is_gym_league": is_gym_league,
                "party_size": row[5],
                "level_max": int(row[6] or 0),
                "has_mega": bool(row[7]),
                "object_gfx_id": int(row[8] if row[8] is not None else -1),
                "object_flag_id": int(row[9] or 0),
                "party": party,
                "lead_species_id": party[0]["species_id"] if party else 0,
                "map_group": mg,
                "map_num": mn,
                "map_name": row[13],
                "region": "Hoenn" if mg >= 0 else reg,
                "x": row[15],
                "y": row[16],
            })

        for row in cur.execute(
            """
            SELECT species_id, species_name, level, kind, uncatchable, totem_boost,
                   object_gfx_id, object_flag_id, map_group, map_num, map_name, region, x, y, script_offset
            FROM boss_pokemon
            WHERE uncatchable = 0
            ORDER BY level DESC, species_name ASC
            """
        ).fetchall():
            mg, mn = row[8], row[9]
            if (mg, mn) not in self.maps_by_id:
                continue
            self.all_statics.append({
                "species_id": row[0],
                "species_name": row[1],
                "level": row[2],
                "kind": row[3],
                "object_gfx_id": int(row[6] if row[6] is not None else -1),
                "object_flag_id": int(row[7] or 0),
                "map_group": mg,
                "map_num": mn,
                "map_name": row[10],
                "region": "Hoenn",
                "x": row[12],
                "y": row[13],
                "script_offset": row[14],
            })

        # Wild Encounters Radar lookup grouped by (map_group, map_num) -> aggregated per (method, species_id)
        raw_enc: Dict[Tuple[int, int], Dict[Tuple[str, int], Dict[str, Any]]] = {}
        for row in cur.execute(
            """
            SELECT map_group, map_num, method, species_id, species_name, min_level, max_level, chance
            FROM encounters
            WHERE map_group IS NOT NULL AND map_num IS NOT NULL
            """
        ).fetchall():
            mk = (row[0], row[1])
            if mk not in self.maps_by_id:
                continue
            ek = (row[2] or "Grass", int(row[3]))
            bucket = raw_enc.setdefault(mk, {})
            if ek not in bucket:
                bucket[ek] = {
                    "method": ek[0],
                    "species_id": ek[1],
                    "species_name": row[4],
                    "min_lv": int(row[5] or 1),
                    "max_lv": int(row[6] or 1),
                    "chance": int(row[7] or 0),
                }
            else:
                b = bucket[ek]
                b["min_lv"] = min(b["min_lv"], int(row[5] or 1))
                b["max_lv"] = max(b["max_lv"], int(row[6] or 1))
                b["chance"] += int(row[7] or 0)
        for mk, bdict in raw_enc.items():
            self.encounters_by_map[mk] = sorted(
                bdict.values(),
                key=lambda e: (-e["chance"], e["method"], e["species_name"]),
            )

        for sp_id, req, syn in cur.execute(
            "SELECT species_id, requirements, synergy FROM legendaries WHERE species_id IS NOT NULL"
        ).fetchall():
            self.legendary_reqs[int(sp_id)] = {
                "requirements": req or "",
                "synergy": syn or "",
            }
        conn.close()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter)

        # ---- Left Sidebar: Controls, Trainer Finder & Directory ----
        left_panel = QFrame()
        left_panel.setObjectName("PanelCard")
        left_panel.setMinimumWidth(190)
        left_panel.setMaximumWidth(360)
        l_lay = QVBoxLayout(left_panel)
        l_lay.setContentsMargins(8, 8, 8, 8)
        l_lay.setSpacing(6)

        mode_row = QHBoxLayout()
        self.mode_combo = QComboBox()
        for label, key in VIEW_MODES:
            self.mode_combo.addItem(label, key)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        mode_row.addWidget(self.mode_combo, 1)

        self.fit_btn = QPushButton("Fit")
        self.fit_btn.setFixedWidth(48)
        self.fit_btn.clicked.connect(lambda: self.canvas.fit_to_view())
        mode_row.addWidget(self.fit_btn)
        l_lay.addLayout(mode_row)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Find Trainer, Mega Party, Static, or Cave...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._rebuild_directory)
        l_lay.addWidget(self.search_input)

        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(6)
        self.quick_filter_combo = QComboBox()
        self.quick_filter_combo.addItem("All Markers", "all")
        self.quick_filter_combo.addItem("◆ Uncaught Statics", "uncaught_statics")
        self.quick_filter_combo.addItem("★ Special Trainers", "special")
        self.quick_filter_combo.addItem("✦ Mega Trainers", "mega")
        self.quick_filter_combo.addItem("🏆 Gym / League", "gym")
        self.quick_filter_combo.addItem("● Normal Trainers", "normal")
        self.quick_filter_combo.currentIndexChanged.connect(self._on_quick_filter_changed)
        filter_bar.addWidget(self.quick_filter_combo, 1)

        self.btn_adv_filters = QPushButton("⚙ Filters")
        self.btn_adv_filters.setCheckable(True)
        self.btn_adv_filters.setChecked(False)
        self.btn_adv_filters.setStyleSheet("padding: 4px 8px; font-size: 11px;")
        self.btn_adv_filters.toggled.connect(lambda on: self.adv_filter_box.setVisible(on))
        filter_bar.addWidget(self.btn_adv_filters, 0)
        l_lay.addLayout(filter_bar)

        self.adv_filter_box = QWidget()
        adv_lay = QVBoxLayout(self.adv_filter_box)
        adv_lay.setContentsMargins(0, 2, 0, 2)
        adv_lay.setSpacing(6)

        chk_grid = QGridLayout()
        chk_grid.setSpacing(4)
        self.chk_special = QCheckBox("★ Special")
        self.chk_special.setChecked(False)
        self.chk_normal = QCheckBox("● Normal")
        self.chk_normal.setChecked(False)
        self.chk_static = QCheckBox("◆ Statics")
        self.chk_static.setChecked(False)
        self.chk_mega_only = QCheckBox("✦ Megas")
        self.chk_mega_only.setChecked(False)
        self.chk_gym_only = QCheckBox("🏆 Gym/E4")
        self.chk_gym_only.setChecked(False)
        self.chk_show_done = QCheckBox("Show Done")
        self.chk_show_done.setChecked(True)
        chk_grid.addWidget(self.chk_special, 0, 0)
        chk_grid.addWidget(self.chk_normal, 0, 1)
        chk_grid.addWidget(self.chk_static, 1, 0)
        chk_grid.addWidget(self.chk_mega_only, 1, 1)
        chk_grid.addWidget(self.chk_gym_only, 2, 0)
        chk_grid.addWidget(self.chk_show_done, 2, 1)
        adv_lay.addLayout(chk_grid)

        lv_row = QHBoxLayout()
        lv_lbl = QLabel("Trainer Lv:")
        lv_lbl.setStyleSheet("color: #9ea6c2; font-size: 11px;")
        self.min_lv_spin = QSpinBox()
        self.min_lv_spin.setRange(1, 100)
        self.min_lv_spin.setValue(1)
        self.min_lv_spin.valueChanged.connect(self._on_filter_toggled)
        dash_lbl = QLabel("to")
        dash_lbl.setStyleSheet("color: #9ea6c2; font-size: 11px;")
        self.max_lv_spin = QSpinBox()
        self.max_lv_spin.setRange(1, 100)
        self.max_lv_spin.setValue(100)
        self.max_lv_spin.valueChanged.connect(self._on_filter_toggled)
        lv_row.addWidget(lv_lbl)
        lv_row.addWidget(self.min_lv_spin)
        lv_row.addWidget(dash_lbl)
        lv_row.addWidget(self.max_lv_spin)
        lv_row.addStretch()
        adv_lay.addLayout(lv_row)
        self.adv_filter_box.setVisible(False)
        l_lay.addWidget(self.adv_filter_box)

        for chk in (
            self.chk_special,
            self.chk_normal,
            self.chk_static,
            self.chk_mega_only,
            self.chk_gym_only,
            self.chk_show_done,
        ):
            chk.toggled.connect(self._on_filter_toggled)

        self.dir_summary_lbl = QLabel("0 markers")
        self.dir_summary_lbl.setStyleSheet("color: #a69eb8; font-size: 12px;")
        l_lay.addWidget(self.dir_summary_lbl)

        self.dir_model = DirectoryListModel(self)
        self.dir_list = QListView()
        self.dir_list.setModel(self.dir_model)
        self.dir_list.selectionModel().currentChanged.connect(self._on_directory_selected)
        l_lay.addWidget(self.dir_list, 1)

        splitter.addWidget(left_panel)

        # ---- Center Canvas + Breadcrumb Navigation Header ----
        canvas_card = QFrame()
        canvas_card.setObjectName("PanelCard")
        c_lay = QVBoxLayout(canvas_card)
        c_lay.setContentsMargins(6, 6, 6, 6)
        c_lay.setSpacing(6)

        nav_bar = QHBoxLayout()
        nav_bar.setContentsMargins(4, 2, 4, 2)
        nav_bar.setSpacing(6)
        self.btn_back = QPushButton("← Back")
        self.btn_back.setEnabled(False)
        self.btn_back.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.btn_back.setStyleSheet("padding: 4px 8px; font-size: 11px;")
        self.btn_back.clicked.connect(self._go_back)

        self.btn_home_overworld = QPushButton("Hoenn")
        self.btn_home_overworld.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.btn_home_overworld.setStyleSheet("padding: 4px 8px; font-size: 11px;")
        self.btn_home_overworld.clicked.connect(self._reset_to_overworld)

        self.breadcrumb_lbl = QLabel("Hoenn Overworld (1:1)")
        self.breadcrumb_lbl.setMinimumWidth(20)
        self.breadcrumb_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.breadcrumb_lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #f7b277;")

        self.btn_where_am_i = QPushButton("📍 Locate")
        self.btn_where_am_i.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.btn_where_am_i.setStyleSheet(
            "QPushButton { background: #1e3a4c; border: 1px solid #38bdf8; color: #e0f7ff; "
            "padding: 4px 8px; font-weight: 700; border-radius: 5px; font-size: 11px; }"
            "QPushButton:hover { background: #264d63; }"
        )
        self.btn_where_am_i.clicked.connect(self.locate_player)

        self.btn_toggle_dir = QPushButton("☰ Directory")
        self.btn_toggle_dir.setCheckable(True)
        self.btn_toggle_dir.setChecked(False)
        self.btn_toggle_dir.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.btn_toggle_dir.setStyleSheet("padding: 4px 8px; font-size: 11px;")
        self.btn_toggle_dir.toggled.connect(lambda on: self.left_drawer.setVisible(on))

        self.btn_toggle_pins = QPushButton("◈ Pins")
        self.btn_toggle_pins.setCheckable(True)
        self.btn_toggle_pins.setChecked(False)
        self.btn_toggle_pins.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.btn_toggle_pins.setStyleSheet("padding: 4px 8px; font-size: 11px;")
        self.btn_toggle_pins.toggled.connect(self._on_toggle_all_pins)

        nav_bar.addWidget(self.btn_toggle_dir)
        nav_bar.addWidget(self.btn_back)
        nav_bar.addWidget(self.btn_home_overworld)
        nav_bar.addWidget(self.btn_toggle_pins)
        nav_bar.addWidget(self.breadcrumb_lbl, 1)
        nav_bar.addWidget(self.btn_where_am_i)
        c_lay.addLayout(nav_bar)

        self.canvas = OneToOneMapCanvas()
        self.canvas.pin_selected.connect(self._on_pin_clicked)
        self.canvas.map_clicked.connect(self._on_map_tile_clicked)
        self.canvas.warp_clicked.connect(self.enter_warp_destination)
        c_lay.addWidget(self.canvas, 1)
        splitter.addWidget(canvas_card)

        # ---- Right Inspector Drawer ----
        right_panel = QFrame()
        self.left_drawer = left_panel
        self.right_drawer = right_panel
        right_panel.setObjectName("PanelCard")
        right_panel.setMinimumWidth(190)
        right_panel.setMaximumWidth(340)
        r_scroll = QScrollArea(right_panel)
        r_scroll.setWidgetResizable(True)
        r_scroll.setFrameShape(QFrame.NoFrame)

        right_box = QVBoxLayout(right_panel)
        right_box.setContentsMargins(0, 0, 0, 0)
        close_row = QHBoxLayout()
        close_row.setContentsMargins(8, 6, 8, 0)
        close_row.addStretch()
        btn_close_insp = QPushButton("×")
        btn_close_insp.setFixedSize(22, 22)
        btn_close_insp.setStyleSheet("padding: 0px; font-size: 14px;")
        btn_close_insp.clicked.connect(right_panel.hide)
        close_row.addWidget(btn_close_insp)
        right_box.addLayout(close_row)
        right_box.addWidget(r_scroll)

        insp_inner = QWidget()
        self.insp_layout = QVBoxLayout(insp_inner)
        self.insp_layout.setContentsMargins(14, 14, 14, 14)
        self.insp_layout.setSpacing(10)

        self.insp_sprite = QLabel()
        self.insp_sprite.setFixedSize(72, 72)
        self.insp_sprite.setAlignment(Qt.AlignCenter)
        self.insp_sprite.setStyleSheet("background-color: #131523; border: 1px solid #2f2e4a; border-radius: 8px;")
        self.insp_layout.addWidget(self.insp_sprite)

        self.insp_badge = QLabel("MAP EXPLORER")
        self.insp_badge.setStyleSheet(
            "background-color: #2b2d49; color: #f7b277; border-radius: 4px; "
            "padding: 3px 8px; font-weight: 700; font-size: 11px;"
        )
        self.insp_badge.setFixedHeight(24)
        self.insp_layout.addWidget(self.insp_badge)

        self.insp_title = QLabel("Hoenn Overworld (1:1)")
        self.insp_title.setWordWrap(True)
        self.insp_title.setStyleSheet("font-size: 17px; font-weight: 800; color: #f3e6dc;")
        self.insp_layout.addWidget(self.insp_title)

        self.insp_subtitle = QLabel("Click any doorway/cave tile on the map to look inside, or pick a Trainer / Static.")
        self.insp_subtitle.setWordWrap(True)
        self.insp_subtitle.setStyleSheet("color: #a69eb8; font-size: 12px;")
        self.insp_layout.addWidget(self.insp_subtitle)

        self.insp_action_btn = QPushButton("Open in Pokédex ↗")
        self.insp_action_btn.hide()
        self.insp_action_btn.clicked.connect(self._open_selected_species)
        self.insp_layout.addWidget(self.insp_action_btn)

        self.insp_solo_btn = QPushButton("Inspect This Map Alone (1:1)")
        self.insp_solo_btn.hide()
        self.insp_solo_btn.clicked.connect(self._inspect_clicked_map_solo)
        self.insp_layout.addWidget(self.insp_solo_btn)

        # Quick warp exit/entrance buttons for clicked map
        self.warps_box = QWidget()
        self.warps_layout = QVBoxLayout(self.warps_box)
        self.warps_layout.setContentsMargins(0, 0, 0, 0)
        self.warps_layout.setSpacing(4)
        self.warps_box.hide()
        self.insp_layout.addWidget(self.warps_box)

        # Wild Encounters Radar for clicked map
        self.wild_box = QWidget()
        self.wild_layout = QVBoxLayout(self.wild_box)
        self.wild_layout.setContentsMargins(0, 0, 0, 0)
        self.wild_layout.setSpacing(4)
        self.wild_box.hide()
        self.insp_layout.addWidget(self.wild_box)

        self.insp_details = QLabel("")
        self.insp_details.setWordWrap(True)
        self.insp_details.setStyleSheet("color: #f3e6dc; font-size: 12px; line-height: 1.4;")
        self.insp_layout.addWidget(self.insp_details)
        self.insp_layout.addStretch()

        r_scroll.setWidget(insp_inner)
        splitter.addWidget(right_panel)
        self.left_drawer.hide()
        self.right_drawer.hide()
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 1)
        splitter.setSizes([230, 560, 230])

    def set_snapshot(self, snapshot: SaveSnapshot) -> None:
        """Update defeated/caught flags & active player coordinates cleanly from save."""
        self._snapshot = snapshot
        self.canvas.set_player_marker(snapshot.player_pos)
        self.dir_model.set_save_state(
            snapshot.defeated_trainers,
            snapshot.caught_species,
            snapshot.set_flags,
        )
        self._rebuild_directory()
        self._load_scene_for_mode(fit=False)

    def _is_trainer_done(self, tr: Dict[str, Any]) -> bool:
        if not self._snapshot:
            return False
        return tr["trainer_id"] in self._snapshot.defeated_trainers

    def _is_static_done(self, st: Dict[str, Any]) -> bool:
        if not self._snapshot:
            return False
        # object_flag_id is FLAG_HIDE_* (1 while hidden); only caught_species reflects real capture.
        return int(st.get("species_id") or 0) in self._snapshot.caught_species

    def _on_quick_filter_changed(self, _idx: int) -> None:
        key = self.quick_filter_combo.currentData()
        chks = (self.chk_special, self.chk_normal, self.chk_static, self.chk_mega_only, self.chk_gym_only, self.chk_show_done)
        for c in chks:
            c.blockSignals(True)
        if key == "all":
            self.chk_special.setChecked(True)
            self.chk_normal.setChecked(True)
            self.chk_static.setChecked(True)
            self.chk_mega_only.setChecked(False)
            self.chk_gym_only.setChecked(False)
            self.chk_show_done.setChecked(True)
        elif key == "uncaught_statics":
            self.chk_special.setChecked(False)
            self.chk_normal.setChecked(False)
            self.chk_static.setChecked(True)
            self.chk_mega_only.setChecked(False)
            self.chk_gym_only.setChecked(False)
            self.chk_show_done.setChecked(False)
        elif key == "special":
            self.chk_special.setChecked(True)
            self.chk_normal.setChecked(False)
            self.chk_static.setChecked(False)
            self.chk_mega_only.setChecked(False)
            self.chk_gym_only.setChecked(False)
            self.chk_show_done.setChecked(True)
        elif key == "mega":
            self.chk_special.setChecked(True)
            self.chk_normal.setChecked(True)
            self.chk_static.setChecked(False)
            self.chk_mega_only.setChecked(True)
            self.chk_gym_only.setChecked(False)
            self.chk_show_done.setChecked(True)
        elif key == "gym":
            self.chk_special.setChecked(True)
            self.chk_normal.setChecked(True)
            self.chk_static.setChecked(False)
            self.chk_mega_only.setChecked(False)
            self.chk_gym_only.setChecked(True)
            self.chk_show_done.setChecked(True)
        elif key == "normal":
            self.chk_special.setChecked(False)
            self.chk_normal.setChecked(True)
            self.chk_static.setChecked(False)
            self.chk_mega_only.setChecked(False)
            self.chk_gym_only.setChecked(False)
            self.chk_show_done.setChecked(True)
        for c in chks:
            c.blockSignals(False)
        self._on_filter_toggled()

    def _stitch_component(
        self,
        seeds: List[Tuple[int, int]],
        gap_tiles: int = 12,
        skip_edges: Optional[Set[Tuple[Tuple[int, int], Tuple[int, int]]]] = None,
    ) -> List[Dict[str, Any]]:
        """Stitch connected ROM maps at exact 1:1 tile offsets from connections_json."""
        placed: List[Dict[str, Any]] = []
        global_visited: Set[Tuple[int, int]] = set()
        cursor_x = 0.0
        skipped = skip_edges or set()

        for seed in seeds:
            if seed in global_visited or seed not in self.maps_by_id:
                continue
            comp_coords: Dict[Tuple[int, int], Tuple[float, float]] = {seed: (0.0, 0.0)}
            queue = [seed]
            while queue:
                cur_id = queue.pop(0)
                cur_m = self.maps_by_id.get(cur_id)
                if not cur_m:
                    continue
                sx, sy = comp_coords[cur_id]
                sw, sh = cur_m["width"], cur_m["height"]
                for conn in cur_m["connections"]:
                    nxt = (conn["group"], conn["num"])
                    if nxt in comp_coords or nxt not in self.maps_by_id:
                        continue
                    if (cur_id, nxt) in skipped or (nxt, cur_id) in skipped:
                        continue
                    dst = self.maps_by_id[nxt]
                    dw, dh = dst["width"], dst["height"]
                    d = conn["dir"]
                    off = conn["offset"]
                    if d == 1:
                        nx, ny = sx + off, sy + sh
                    elif d == 2:
                        nx, ny = sx + off, sy - dh
                    elif d == 3:
                        nx, ny = sx - dw, sy + off
                    elif d == 4:
                        nx, ny = sx + sw, sy + off
                    else:
                        continue
                    comp_coords[nxt] = (nx, ny)
                    queue.append(nxt)

            min_cx = min(v[0] for v in comp_coords.values())
            max_cx = max(v[0] + self.maps_by_id[k]["width"] for k, v in comp_coords.items())
            min_cy = min(v[1] for v in comp_coords.values())

            # Draw Route 103 (height=22) before Oldale (0,10) so Oldale's north edge renders cleanly on top
            ordered_ids = sorted(comp_coords.keys(), key=lambda mid: (0 if mid == (0, 18) else 1, mid))
            for mid in ordered_ids:
                rx, ry = comp_coords[mid]
                global_visited.add(mid)
                mdata = dict(self.maps_by_id[mid])
                mdata["ox"] = rx - min_cx + cursor_x
                mdata["oy"] = ry - min_cy
                placed.append(mdata)

            cursor_x += (max_cx - min_cx) + gap_tiles

        return placed

    def _get_placed_maps_for_mode(self) -> List[Dict[str, Any]]:
        if self.current_mode == "hoenn":
            return self._stitch_component([(0, 2)], skip_edges={((0, 18), (0, 10))})
        if self.current_mode == "safari":
            return self._stitch_component([(26, 0)])
        m = self.maps_by_id.get(self.current_single_map)
        if not m:
            return []
        solo = dict(m)
        solo["ox"] = 0.0
        solo["oy"] = 0.0
        return [solo]

    def _update_breadcrumb(self) -> None:
        if self.current_mode == "hoenn":
            self.breadcrumb_lbl.setText("Hoenn Overworld (1:1)")
        elif self.current_mode == "safari":
            self.breadcrumb_lbl.setText("Hoenn → Safari Zone (1:1)")
        else:
            m = self.maps_by_id.get(self.current_single_map)
            mname = f"{m['name']} ({self.current_single_map[0]},{self.current_single_map[1]})" if m else str(self.current_single_map)
            trail = [item[5] for item in self._nav_stack[-2:]] + [mname]
            self.breadcrumb_lbl.setText(" → ".join(trail))
        self.btn_back.setEnabled(len(self._nav_stack) > 0)

    def _reset_to_overworld(self) -> None:
        self._nav_stack.clear()
        self.current_mode = "hoenn"
        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(0)
        self.mode_combo.blockSignals(False)
        self._load_scene_for_mode(fit=True)

    def _go_back(self) -> None:
        if not self._nav_stack:
            return
        mode, single_id, zoom, px, py, _lbl = self._nav_stack.pop()
        self.current_mode = mode
        self.current_single_map = single_id
        mode_idx = next((i for i, (_, k) in enumerate(VIEW_MODES) if k == mode), 0)
        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(mode_idx)
        self.mode_combo.blockSignals(False)
        self._load_scene_for_mode(fit=False)
        self.canvas.restore_view_state(zoom, px, py)
        if mode == "single":
            m = self.maps_by_id.get(single_id)
            if m:
                self._on_map_tile_clicked(single_id, m["width"] // 2, m["height"] // 2)

    def enter_warp_destination(self, dest_group: int, dest_num: int) -> None:
        """Push current view to history and open destination cave/house, or full outside world if outdoor warp."""
        dest_id = (dest_group, dest_num)
        if dest_id not in self.maps_by_id:
            return
        zoom, px, py = self.canvas.get_view_state()
        prev_single = self.current_single_map
        cur_label = "Hoenn Overworld" if self.current_mode == "hoenn" else (
            "Safari Zone" if self.current_mode == "safari" else (
                self.maps_by_id.get(prev_single, {}).get("name", "Interior")
            )
        )
        self._nav_stack.append((self.current_mode, prev_single, zoom, px, py, cur_label))

        if dest_id in self._overworld_ids or dest_id in self._safari_ids:
            target_mode = "hoenn" if dest_id in self._overworld_ids else "safari"
            self.current_mode = target_mode
            mode_idx = 0 if target_mode == "hoenn" else 1
            self.mode_combo.blockSignals(True)
            self.mode_combo.setCurrentIndex(mode_idx)
            self.mode_combo.blockSignals(False)
            self._load_scene_for_mode(fit=False)

            m = self.maps_by_id[dest_id]
            ox, oy = self.placed_offsets.get(dest_id, (0.0, 0.0))
            # Center on the matching return doorway on the destination map when available
            lx, ly = m["width"] // 2, m["height"] // 2
            for w in m.get("warps", []):
                if (w["dest_group"], w["dest_num"]) == prev_single:
                    lx, ly = w["x"], w["y"]
                    break
            self.canvas.center_on_world_tile(ox + lx + 0.5, oy + ly + 0.5, min_zoom=10.0)
            self._on_map_tile_clicked(dest_id, lx, ly)
            return

        self.current_single_map = dest_id
        self.current_mode = "single"
        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(len(VIEW_MODES) - 1)
        self.mode_combo.blockSignals(False)
        self._load_scene_for_mode(fit=True)
        m = self.maps_by_id[dest_id]
        self._on_map_tile_clicked(dest_id, m["width"] // 2, m["height"] // 2)

    def locate_player(self) -> None:
        """Jump map viewport directly to player's live .sav coordinates."""
        if not self._snapshot:
            return
        mg, mn, px_t, py_t = self._snapshot.player_pos
        if (mg, mn) not in self.maps_by_id:
            return
        self._switch_to_map_containing(mg, mn)
        ox, oy = self.placed_offsets.get((mg, mn), (0.0, 0.0))
        self.canvas.center_on_world_tile(ox + px_t + 0.5, oy + py_t + 0.5, min_zoom=16.0)
        self._on_map_tile_clicked((mg, mn), px_t, py_t)

    def focus_location(self, query_name: str, mg: Optional[int] = None, mn: Optional[int] = None) -> None:
        """Jump map viewport to a target (map_group, map_num) or search term."""
        self.search_input.setText(query_name)
        if mg is not None and mn is not None and (mg, mn) in self.maps_by_id:
            self._switch_to_map_containing(mg, mn)
            ox, oy = self.placed_offsets.get((mg, mn), (0.0, 0.0))
            m = self.maps_by_id[(mg, mn)]
            self.canvas.center_on_world_tile(ox + m["width"] * 0.5, oy + m["height"] * 0.5, min_zoom=8.0)
            self._on_map_tile_clicked((mg, mn), m["width"] // 2, m["height"] // 2)
        elif self.dir_model.rowCount() > 0:
            self.dir_list.setCurrentIndex(self.dir_model.index(0, 0))
            idx = self.dir_model.index(0, 0)
            d = idx.data(Qt.UserRole)
            if d:
                self._on_dir_clicked(idx)
        elif query_name:
            # Match longest known map name contained in descriptive location text
            q_low = query_name.lower()
            best = None
            best_len = 0
            for (cmg, cmn), m in self.maps_by_id.items():
                mname = (m.get("name") or "").strip()
                if len(mname) >= 4 and mname.lower() in q_low and len(mname) > best_len:
                    best = (cmg, cmn, mname)
                    best_len = len(mname)
            if best is not None:
                cmg, cmn, mname = best
                self.search_input.setText(mname)
                self._switch_to_map_containing(cmg, cmn)
                ox, oy = self.placed_offsets.get((cmg, cmn), (0.0, 0.0))
                m = self.maps_by_id[(cmg, cmn)]
                self.canvas.center_on_world_tile(ox + m["width"] * 0.5, oy + m["height"] * 0.5, min_zoom=8.0)
                self._on_map_tile_clicked((cmg, cmn), m["width"] // 2, m["height"] // 2)

    def _trainer_matches_filters(self, tr: Dict[str, Any]) -> bool:
        if tr["is_special"] and not self.chk_special.isChecked():
            return False
        if not tr["is_special"] and not self.chk_normal.isChecked():
            return False
        if self.chk_mega_only.isChecked() and not tr["has_mega"]:
            return False
        if self.chk_gym_only.isChecked() and not tr["is_gym_league"]:
            return False
        min_lv, max_lv = int(self.min_lv_spin.value()), int(self.max_lv_spin.value())
        if tr["level_max"] > 0 and (tr["level_max"] < min_lv or tr["level_max"] > max_lv):
            return False
        if not self.chk_show_done.isChecked() and self._is_trainer_done(tr):
            return False
        return True

    def _static_matches_filters(self, st: Dict[str, Any]) -> bool:
        if not self.chk_static.isChecked():
            return False
        if not self.chk_show_done.isChecked() and self._is_static_done(st):
            return False
        return True

    def _load_scene_for_mode(self, fit: bool = True) -> None:
        placed = self._get_placed_maps_for_mode()
        self.placed_offsets = {(pm["map_group"], pm["map_num"]): (pm["ox"], pm["oy"]) for pm in placed}

        pins: List[Dict[str, Any]] = []
        for tr in self.all_trainers:
            key = (tr["map_group"], tr["map_num"])
            if key not in self.placed_offsets or not self._trainer_matches_filters(tr):
                continue
            ox, oy = self.placed_offsets[key]
            done = self._is_trainer_done(tr)
            if tr["has_mega"]:
                pkind = "mega_trainer"
                tag = "✦ Mega"
            elif tr["is_special"]:
                pkind = "special_trainer"
                tag = "★ Special"
            else:
                pkind = "trainer"
                tag = "● Trainer"
            pins.append({
                "pin_kind": pkind,
                "pin_key": ("trainer", tr["trainer_id"], key[0], key[1], tr["x"], tr["y"]),
                "wx": ox + tr["x"],
                "wy": oy + tr["y"],
                "gfx_id": tr.get("object_gfx_id", -1),
                "lead_species_id": tr.get("lead_species_id", 0),
                "completed": done,
                "summary": f"{tag}: {tr['name']} ({tr['class_name']}) Lv.{tr['level_max']} · {tr['map_name']} ({tr['x']},{tr['y']}){' ✓' if done else ''}",
                "data": tr,
            })

        for st in self.all_statics:
            key = (st["map_group"], st["map_num"])
            if key not in self.placed_offsets or not self._static_matches_filters(st):
                continue
            ox, oy = self.placed_offsets[key]
            done = self._is_static_done(st)
            pins.append({
                "pin_kind": "static",
                "pin_key": ("static", st["species_id"], st["species_name"], key[0], key[1], st["x"], st["y"]),
                "wx": ox + st["x"],
                "wy": oy + st["y"],
                "species_id": st["species_id"],
                "gfx_id": st.get("object_gfx_id", -1),
                "completed": done,
                "summary": f"◆ Static: {st['species_name']} Lv.{st['level']} · {st['map_name']} ({st['x']},{st['y']}){' ✓' if done else ''}",
                "data": st,
            })

        self.canvas.set_scene(
            placed,
            pins,
            self.maps_by_id,
            fit=fit,
            is_single_view=(self.current_mode == "single"),
        )
        self._update_breadcrumb()

    def _on_mode_changed(self, _idx: int) -> None:
        self.current_mode = self.mode_combo.currentData()
        self._load_scene_for_mode(fit=True)

    def _on_toggle_all_pins(self, on: bool) -> None:
        for chk in (self.chk_special, self.chk_normal, self.chk_static):
            chk.blockSignals(True)
            chk.setChecked(on)
            chk.blockSignals(False)
        self._on_filter_toggled()

    def _on_filter_toggled(self) -> None:
        self._rebuild_directory()
        self._load_scene_for_mode(fit=False)

    def _rebuild_directory(self) -> None:
        q = self.search_input.text().strip().lower()
        items: List[Dict[str, Any]] = []

        for st in self.all_statics:
            if not self._static_matches_filters(st):
                continue
            blob = f"{st['species_name']} {st['map_name']} {st['kind']} static legend".lower()
            if q and q not in blob:
                continue
            items.append({**st, "entry_kind": "static"})

        for tr in self.all_trainers:
            if not self._trainer_matches_filters(tr):
                continue
            party_names = " ".join(
                f"{format_species_display_name(p['species_id'], p['species_name'])} {p.get('item', '')}"
                for p in tr["party"]
            )
            blob = f"{tr['name']} {tr['class_name']} {tr['map_name']} {party_names}".lower()
            if q and q not in blob:
                continue
            items.append({**tr, "entry_kind": "special_trainer" if tr["is_special"] else "trainer"})

        if q or len(items) < 80:
            for (mg, mn), m in self.maps_by_id.items():
                if m["width"] <= 0:
                    continue
                blob = f"{m['name']} {mg},{mn}".lower()
                if q and q not in blob:
                    continue
                if not q and len(items) > 300:
                    break
                items.append({**m, "entry_kind": "map"})

        self.dir_model.set_items(items)
        def_cnt = len(self._snapshot.defeated_trainers) if self._snapshot else 0
        self.dir_summary_lbl.setText(
            f"{len(items)} matches · {len(self.all_statics)} Statics · {len(self.all_trainers)} Trainers ({def_cnt} defeated)"
        )

    def _switch_to_map_containing(self, mg: int, mn: int) -> None:
        if (mg, mn) in self.placed_offsets:
            return
        for mode_idx, (_, mode_key) in enumerate(VIEW_MODES[:-1]):
            prev = self.current_mode
            self.current_mode = mode_key
            candidates = {(pm["map_group"], pm["map_num"]) for pm in self._get_placed_maps_for_mode()}
            if (mg, mn) in candidates:
                self.mode_combo.blockSignals(True)
                self.mode_combo.setCurrentIndex(mode_idx)
                self.mode_combo.blockSignals(False)
                self._load_scene_for_mode(fit=True)
                return
            self.current_mode = prev

        self.current_single_map = (mg, mn)
        self.current_mode = "single"
        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(len(VIEW_MODES) - 1)
        self.mode_combo.blockSignals(False)
        self._load_scene_for_mode(fit=True)

    def _on_directory_selected(self, current: QModelIndex, _prev: QModelIndex) -> None:
        if not current.isValid():
            return
        it = self.dir_model.item_at(current.row())
        if not it:
            return
        kind = it["entry_kind"]
        mg, mn = it["map_group"], it["map_num"]
        if mg < 0:
            if kind in ("trainer", "special_trainer"):
                self._show_trainer_details(it)
            return

        self._switch_to_map_containing(mg, mn)
        ox, oy = self.placed_offsets.get((mg, mn), (0.0, 0.0))

        if kind == "static":
            self._show_static_details(it)
            self.canvas.set_selected_pin({"pin_key": ("static", it["species_id"], it["species_name"], mg, mn, it["x"], it["y"])})
            self.canvas.center_on_world_tile(ox + it["x"], oy + it["y"])
        elif kind in ("trainer", "special_trainer"):
            self._show_trainer_details(it)
            self.canvas.set_selected_pin({"pin_key": ("trainer", it["trainer_id"], mg, mn, it["x"], it["y"])})
            self.canvas.center_on_world_tile(ox + it["x"], oy + it["y"])
        else:
            self._on_map_tile_clicked((mg, mn), it["width"] // 2, it["height"] // 2)
            self.canvas.center_on_world_tile(ox + it["width"] * 0.5, oy + it["height"] * 0.5, min_zoom=8.0)

    def _on_pin_clicked(self, pin: Dict[str, Any]) -> None:
        self.right_drawer.show()
        if pin["pin_kind"] == "static":
            self._show_static_details(pin["data"])
        else:
            self._show_trainer_details(pin["data"])

    def _clear_warps_box(self) -> None:
        while self.warps_layout.count():
            it = self.warps_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.warps_box.hide()

    def _clear_wild_box(self) -> None:
        while self.wild_layout.count():
            it = self.wild_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.wild_box.hide()

    def _on_map_tile_clicked(self, map_id: Tuple[int, int], lx: int, ly: int) -> None:
        m = self.maps_by_id.get(map_id)
        if not m:
            return
        self.right_drawer.show()
        self.selected_species_for_dex = None
        self.current_single_map = map_id
        self.insp_action_btn.hide()
        self.insp_solo_btn.setVisible(self.current_mode != "single")
        self.insp_sprite.clear()
        self.insp_sprite.setText(f"{m['width']}×{m['height']}")

        self.insp_badge.setText(f"HOENN  ·  MAP ({map_id[0]},{map_id[1]})")
        self.insp_badge.setStyleSheet(
            "background-color: #2b2d49; color: #f7b277; border-radius: 4px; padding: 3px 8px; font-weight: 700; font-size: 11px;"
        )
        self.insp_title.setText(m["name"])
        self.insp_subtitle.setText(f"Tile: ({lx}, {ly})  •  Size: {m['width']} × {m['height']} tiles")

        # Populate clickable doorway/cave warps on this map
        self._clear_warps_box()
        seen_dests: Set[Tuple[int, int]] = set()
        warp_buttons: List[Tuple[int, int, str, int, int]] = []
        for w in m.get("warps", []):
            dk = (w["dest_group"], w["dest_num"])
            if dk in seen_dests or dk not in self.maps_by_id:
                continue
            seen_dests.add(dk)
            warp_buttons.append((w["dest_group"], w["dest_num"], self.maps_by_id[dk]["name"], w["x"], w["y"]))

        if warp_buttons:
            w_hdr = QLabel(f"Entrances / Warps ({len(warp_buttons)} destinations):")
            w_hdr.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: 700;")
            self.warps_layout.addWidget(w_hdr)
            for dg, dm, dname, wx, wy in warp_buttons[:14]:
                wb = QPushButton(f"🚪 {dname} ({dg},{dm}) @ ({wx},{wy})")
                wb.setStyleSheet(
                    "QPushButton { text-align: left; padding: 4px 8px; font-size: 11px; background: #172336; "
                    "border: 1px solid #2b4568; color: #bfe6ff; border-radius: 4px; }"
                    "QPushButton:hover { background: #213450; }"
                )
                wb.clicked.connect(lambda _c, g=dg, n=dm: self.enter_warp_destination(g, n))
                self.warps_layout.addWidget(wb)
            self.warps_box.show()

        # Wild Encounters Radar on this map
        self._clear_wild_box()
        encs = self.encounters_by_map.get(map_id, [])
        if encs:
            caught_set = self._snapshot.caught_species if self._snapshot else set()
            uncaught_cnt = sum(1 for e in encs if e["species_id"] not in caught_set)
            wh = QLabel(f"Wild Encounters Radar ({len(encs)} · {uncaught_cnt} uncaught):")
            wh.setStyleSheet("color: #6ee7b7; font-size: 11px; font-weight: 700;")
            self.wild_layout.addWidget(wh)
            for e in encs[:16]:
                is_c = e["species_id"] in caught_set
                lv_str = f"Lv.{e['min_lv']}" if e["min_lv"] == e["max_lv"] else f"Lv.{e['min_lv']}-{e['max_lv']}"
                tag = "✓" if is_c else "NEW"
                btn_w = QPushButton(f"{tag} {e['species_name']} · {e['method']} {lv_str} ({e['chance']}%)")
                btn_w.setStyleSheet(
                    "QPushButton { text-align: left; padding: 3px 8px; font-size: 11px; "
                    + (
                        "background: #141c24; border: 1px solid #253647; color: #94a3b8;"
                        if is_c
                        else "background: #142b23; border: 1px solid #2e6b52; color: #a7f3d0; font-weight: 700;"
                    )
                    + " border-radius: 4px; }"
                    "QPushButton:hover { border-color: #6ee7b7; }"
                )
                btn_w.clicked.connect(lambda _c, sid=e["species_id"]: self.open_in_pokedex.emit(sid))
                self.wild_layout.addWidget(btn_w)
            self.wild_box.show()

        map_statics = [s for s in self.all_statics if (s["map_group"], s["map_num"]) == map_id]
        map_trainers = [t for t in self.all_trainers if (t["map_group"], t["map_num"]) == map_id]

        lines = []
        if map_statics:
            lines.append(f"Static / Legend Encounters ({len(map_statics)}):")
            for s in map_statics:
                done = " ✓" if self._is_static_done(s) else ""
                lines.append(f"  • {s['species_name']} (Lv.{s['level']}) @ ({s['x']},{s['y']}){done}")
            lines.append("")
        if map_trainers:
            lines.append(f"Trainers on This Map ({len(map_trainers)}):")
            for t in map_trainers[:18]:
                st = "✦ " if t["has_mega"] else ("★ " if t["is_special"] else "")
                done = " ✓" if self._is_trainer_done(t) else ""
                lines.append(f"  • {st}{t['class_name']} {t['name']} (Lv.{t['level_max']}) @ ({t['x']},{t['y']}){done}")
        if not lines:
            lines.append("No scripted trainers or static Pokémon directly on this floor (click any glowing doorway above/on map to inspect interiors).")
        self.insp_details.setText("\n".join(lines))

    def _show_trainer_details(self, tr: Dict[str, Any]) -> None:
        self._clear_warps_box()
        self._clear_wild_box()
        self.selected_species_for_dex = None
        self.insp_action_btn.hide()
        self.insp_solo_btn.setVisible(tr["map_group"] >= 0 and self.current_mode != "single")
        if tr["map_group"] >= 0:
            self.current_single_map = (tr["map_group"], tr["map_num"])

        first_sp = tr["party"][0]["species_id"] if tr["party"] else 0
        npc_pm = get_npc_sprite_pixmap(tr.get("object_gfx_id", -1))
        if npc_pm is not None:
            self.insp_sprite.setPixmap(npc_pm.scaled(56, 56, Qt.KeepAspectRatio, Qt.FastTransformation))
        else:
            pm = get_sprite_pixmap(first_sp, 0, 64) if first_sp else None
            if pm:
                self.insp_sprite.setPixmap(pm)
            else:
                self.insp_sprite.setText("★" if tr["is_special"] else "●")

        done = self._is_trainer_done(tr)
        done_str = "  ·  ✓ DEFEATED" if done else ""
        if tr["has_mega"]:
            self.insp_badge.setText(f"✦ MEGA TRAINER  ·  {tr['class_name']}{done_str}")
            self.insp_badge.setStyleSheet("background-color: #c084fc; color: #131523; border-radius: 4px; padding: 3px 8px; font-weight: 800; font-size: 11px;")
        elif tr["is_special"]:
            self.insp_badge.setText(f"★ SPECIAL TRAINER  ·  {tr['class_name']}{done_str}")
            self.insp_badge.setStyleSheet("background-color: #f7b277; color: #131523; border-radius: 4px; padding: 3px 8px; font-weight: 800; font-size: 11px;")
        else:
            self.insp_badge.setText(f"TRAINER #{tr['trainer_id']}  ·  {tr['class_name']}{done_str}")
            self.insp_badge.setStyleSheet("background-color: #2b2d49; color: #8ecae6; border-radius: 4px; padding: 3px 8px; font-weight: 700; font-size: 11px;")

        self.insp_title.setText(tr["name"])
        if tr["map_group"] >= 0:
            self.insp_subtitle.setText(f"{tr['map_name']} ({tr['region']})  •  Tile ({tr['x']}, {tr['y']})")
        else:
            self.insp_subtitle.setText("Special / Rematch Event (not bound to static overworld tile)")

        lines = [f"Team ({len(tr['party'])} Pokémon):"]
        for idx, mon in enumerate(tr["party"], 1):
            sp_disp = format_species_display_name(mon["species_id"], mon["species_name"])
            item_str = f" @ {mon['item']}" if mon.get("item") else ""
            moves_str = ", ".join(mon["moves"]) if mon.get("moves") else "Default Moveset"
            lines.append(f"\n{idx}. {sp_disp} (Lv.{mon['level']}{item_str})\n    Moves: {moves_str}")
        self.insp_details.setText("\n".join(lines))

    def _show_static_details(self, st: Dict[str, Any]) -> None:
        self._clear_warps_box()
        self._clear_wild_box()
        sp_id = st["species_id"]
        self.selected_species_for_dex = sp_id if sp_id > 0 else None
        self.insp_action_btn.setVisible(sp_id > 0)
        self.insp_solo_btn.setVisible(st["map_group"] >= 0 and self.current_mode != "single")
        self.current_single_map = (st["map_group"], st["map_num"])

        pm = get_sprite_pixmap(sp_id, 0, 64) if sp_id > 0 else None
        if pm:
            self.insp_sprite.setPixmap(pm)
        else:
            self.insp_sprite.setText("◆")

        done = self._is_static_done(st)
        self.insp_badge.setText(f"◆ STATIC / LEGENDARY{' · ✓ CAUGHT' if done else ''}")
        self.insp_badge.setStyleSheet("background-color: #8dd39e; color: #131523; border-radius: 4px; padding: 3px 8px; font-weight: 800; font-size: 11px;")
        self.insp_title.setText(f"{st['species_name']}  (Lv.{st['level']})")
        self.insp_subtitle.setText(
            f"{st['map_name']} ({st['region']})  •  Map ({st['map_group']},{st['map_num']}) Tile ({st['x']}, {st['y']})"
        )
        flg = int(st.get("object_flag_id") or 0)
        if flg == 0:
            spawn_txt = "Always Visible"
        elif self._snapshot and flg not in self._snapshot.set_flags:
            spawn_txt = "★ Spawned in Overworld right now!"
        else:
            spawn_txt = "Hidden in Overworld (unlock req needed)"
        notes = [
            f"Capture Status: {'Caught in Save ✓' if done else 'Uncaught'}",
            f"Overworld State: {spawn_txt}",
            f"Encounter Handler: {st['kind']}",
        ]
        req_info = self.legendary_reqs.get(sp_id)
        if req_info and req_info.get("requirements"):
            notes.append(f"\nUnlock Requirement:\n{req_info['requirements']}")
        self.insp_details.setText("\n".join(notes))

    def _open_selected_species(self) -> None:
        if self.selected_species_for_dex:
            self.open_in_pokedex.emit(self.selected_species_for_dex)

    def _inspect_clicked_map_solo(self) -> None:
        self.current_mode = "single"
        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(len(VIEW_MODES) - 1)
        self.mode_combo.blockSignals(False)
        self._load_scene_for_mode(fit=True)
