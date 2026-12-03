"""Interactive 1-to-1 ROM world/dungeon map showing all trainers (special & normal) and Boss Pokémon."""

import json
import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QAbstractListModel, QModelIndex, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QMouseEvent, QPainter, QPen, QPixmap, QWheelEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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

from .theme import DB_PATH, get_sprite_pixmap

VIEW_MODES = [
    ("Hoenn Overworld (1:1)", "hoenn"),
    ("Safari Zone (1:1)", "safari"),
    ("Single Map / Hoenn Dungeons", "single"),
]

# True Hoenn map groups (0..33; groups 34..37 are added Kanto/Johto/Sevii maps whose
# header mapsec IDs occasionally collide with Hoenn names like Meteor Falls / Rusturf Tunnel).
MAX_HOENN_MAP_GROUP = 33


class DirectoryListModel(QAbstractListModel):
    """Virtual list model for searchable Trainers, Boss Pokémon, and Maps."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._items: List[Dict[str, Any]] = []

    def set_items(self, items: List[Dict[str, Any]]) -> None:
        self.beginResetModel()
        self._items = items
        self.endResetModel()

    def item_at(self, row: int) -> Optional[Dict[str, Any]]:
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        it = self._items[index.row()]
        kind = it["entry_kind"]

        if role == Qt.DisplayRole:
            if kind == "boss":
                tag = "☠" if it["uncatchable"] else "◆"
                aura = " [+6 Boss]" if (it["uncatchable"] and it["totem_boost"] and "Boss" not in it["species_name"]) else ""
                return f"{tag} {it['species_name']}{aura} (Lv.{it['level']}) · {it['map_name']}"
            if kind == "special_trainer":
                return f"★ {it['name']} ({it['class_name']}) · {it['map_name']}"
            if kind == "trainer":
                return f"● {it['name']} ({it['class_name']}) · {it['map_name']}"
            return f"▢ {it['name']} ({it['width']}×{it['height']}) · {it['region']}"

        if role == Qt.ForegroundRole:
            if kind == "boss":
                return QColor("#eb6f7c") if it["uncatchable"] else QColor("#8dd39e")
            if kind == "special_trainer":
                return QColor("#f7b277")
            if kind == "trainer":
                return QColor("#8ecae6")
            return QColor("#a69eb8")

        return None


class OneToOneMapCanvas(QWidget):
    """Zoomable/pannable 1:1 ROM tile canvas rendering terrain, trainers, and boss pins."""

    pin_selected = Signal(dict)
    map_clicked = Signal(tuple, int, int)  # (map_group, map_num), local_x, local_y

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(520, 460)

        self._placed_maps: List[Dict[str, Any]] = []
        self._pins: List[Dict[str, Any]] = []
        self._terrain_pixmap: Optional[QPixmap] = None
        self._world_bounds = QRectF(0, 0, 100, 100)

        self._zoom = 6.0  # pixels per ROM tile
        self._pan = QPointF(24.0, 24.0)
        self._dragging = False
        self._drag_moved = False
        self._last_mouse = QPointF()
        self._hover_pin: Optional[Dict[str, Any]] = None
        self._selected_pin_key: Optional[Tuple[Any, ...]] = None
        self._hover_tile_info: str = "Scroll to zoom · Drag to pan · Click any marker or tile"
        self._auto_fit_pending = True

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._auto_fit_pending:
            QTimer.singleShot(0, self._apply_pending_fit)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._auto_fit_pending and self.isVisible() and self.width() > 100 and self.height() > 100:
            self._apply_pending_fit()

    def _apply_pending_fit(self) -> None:
        if self._auto_fit_pending and self.width() > 100 and self.height() > 100:
            self._auto_fit_pending = False
            self.fit_to_view()

    def set_scene(
        self,
        placed_maps: List[Dict[str, Any]],
        pins: List[Dict[str, Any]],
        fit: bool = True,
    ) -> None:
        self._placed_maps = placed_maps
        self._pins = pins
        self._hover_pin = None
        self._rebuild_terrain_pixmap()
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

    def center_on_world_tile(self, wx: float, wy: float, min_zoom: float = 10.0) -> None:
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
        self._zoom = max(1.2, min(18.0, z))
        self._pan = QPointF(
            (self.width() - b.width() * self._zoom) * 0.5 - b.left() * self._zoom,
            (self.height() - b.height() * self._zoom) * 0.5 - b.top() * self._zoom,
        )
        self.update()

    def _rebuild_terrain_pixmap(self) -> None:
        if not self._placed_maps:
            self._world_bounds = QRectF(0, 0, 20, 20)
            self._terrain_pixmap = None
            return

        min_x = min(pm["ox"] for pm in self._placed_maps)
        min_y = min(pm["oy"] for pm in self._placed_maps)
        max_x = max(pm["ox"] + pm["width"] for pm in self._placed_maps)
        max_y = max(pm["oy"] + pm["height"] for pm in self._placed_maps)
        self._world_bounds = QRectF(min_x, min_y, max_x - min_x, max_y - min_y)

        img_w = max(1, int(max_x - min_x))
        img_h = max(1, int(max_y - min_y))
        img = QImage(img_w, img_h, QImage.Format_ARGB32)
        img.fill(QColor("#1e3557").rgba())

        clr_land = QColor("#4e7c5b").rgba()
        clr_elev = QColor("#8f7c5c").rgba()
        clr_water = QColor("#2f6ea8").rgba()
        clr_wall = QColor("#2a2c44").rgba()

        for pm in self._placed_maps:
            ox = int(pm["ox"] - min_x)
            oy = int(pm["oy"] - min_y)
            w = pm["width"]
            h = pm["height"]
            grid = pm["terrain_grid"]
            if not grid or len(grid) < w * h:
                for ly in range(h):
                    for lx in range(w):
                        img.setPixel(ox + lx, oy + ly, clr_land)
                continue
            for idx, ch in enumerate(grid[: w * h]):
                lx = idx % w
                ly = idx // w
                if ch == "#":
                    c = clr_wall
                elif ch == "~":
                    c = clr_water
                elif ch == "^":
                    c = clr_elev
                else:
                    c = clr_land
                img.setPixel(ox + lx, oy + ly, c)

        self._terrain_pixmap = QPixmap.fromImage(img)

    def _world_to_screen(self, wx: float, wy: float) -> QPointF:
        return QPointF(wx * self._zoom + self._pan.x(), wy * self._zoom + self._pan.y())

    def _screen_to_world(self, sx: float, sy: float) -> Tuple[float, float]:
        return (sx - self._pan.x()) / self._zoom, (sy - self._pan.y()) / self._zoom

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#182842"))

        b = self._world_bounds
        if self._terrain_pixmap is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            dest = QRectF(
                b.left() * self._zoom + self._pan.x(),
                b.top() * self._zoom + self._pan.y(),
                b.width() * self._zoom,
                b.height() * self._zoom,
            )
            p.drawPixmap(dest.toRect(), self._terrain_pixmap)

        # Draw subtle map borders + titles when zoomed sufficiently
        border_pen = QPen(QColor("#575272"), 1.0)
        label_font = QFont("Inter", 8, QFont.Bold)
        p.setFont(label_font)
        for pm in self._placed_maps:
            tl = self._world_to_screen(pm["ox"], pm["oy"])
            rect = QRectF(tl.x(), tl.y(), pm["width"] * self._zoom, pm["height"] * self._zoom)
            if not rect.intersects(QRectF(self.rect())):
                continue
            p.setPen(border_pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(rect)
            if rect.width() >= 58 and rect.height() >= 22:
                p.setPen(QColor(243, 230, 220, 155))
                p.drawText(rect.adjusted(4, 2, -4, -2), Qt.AlignTop | Qt.AlignLeft, pm["name"])

        # Subtle tile grid when deeply zoomed in
        if self._zoom >= 11.0:
            p.setPen(QPen(QColor(255, 255, 255, 18), 1.0))
            for pm in self._placed_maps:
                tl = self._world_to_screen(pm["ox"], pm["oy"])
                rect = QRectF(tl.x(), tl.y(), pm["width"] * self._zoom, pm["height"] * self._zoom)
                if not rect.intersects(QRectF(self.rect())):
                    continue
                for gx in range(1, pm["width"]):
                    x_s = tl.x() + gx * self._zoom
                    p.drawLine(QPointF(x_s, rect.top()), QPointF(x_s, rect.bottom()))
                for gy in range(1, pm["height"]):
                    y_s = tl.y() + gy * self._zoom
                    p.drawLine(QPointF(rect.left(), y_s), QPointF(rect.right(), y_s))

        # Draw Trainer & Boss pins
        for pin in self._pins:
            pt = self._world_to_screen(pin["wx"] + 0.5, pin["wy"] + 0.5)
            if not self.rect().adjusted(-20, -20, 20, 20).contains(pt.toPoint()):
                continue

            is_sel = pin.get("pin_key") == self._selected_pin_key
            is_hov = pin is self._hover_pin
            kind = pin["pin_kind"]

            if kind == "boss_uncatchable":
                fill = QColor("#eb6f7c")
                r = 7.5
            elif kind == "boss_static":
                fill = QColor("#8dd39e")
                r = 6.5
            elif kind == "special_trainer":
                fill = QColor("#f7b277")
                r = 7.0
            else:
                fill = QColor("#7b9be0")
                r = 4.6

            if is_sel or is_hov:
                r += 2.5
                p.setPen(QPen(QColor("#fcf4eb"), 2.0))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(pt, r + 3.5, r + 3.5)

            p.setPen(QPen(QColor("#131523"), 1.4))
            p.setBrush(QBrush(fill))
            if kind.startswith("boss"):
                poly = [
                    QPointF(pt.x(), pt.y() - r),
                    QPointF(pt.x() + r, pt.y()),
                    QPointF(pt.x(), pt.y() + r),
                    QPointF(pt.x() - r, pt.y()),
                ]
                p.drawPolygon(poly)
            else:
                p.drawEllipse(pt, r, r)

        # HUD Pill at top-left + Legend at bottom-left
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(19, 21, 35, 220))
        hud_rect = QRectF(10, 10, min(self.width() - 20, 560), 28)
        p.drawRoundedRect(hud_rect, 5, 5)
        p.setPen(QColor("#f3e6dc"))
        p.setFont(QFont("Inter", 9, QFont.Bold))
        p.drawText(hud_rect.adjusted(10, 0, -10, 0), Qt.AlignVCenter | Qt.AlignLeft, self._hover_tile_info)

        legend_rect = QRectF(10, self.height() - 34, min(self.width() - 20, 560), 24)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(19, 21, 35, 220))
        p.drawRoundedRect(legend_rect, 5, 5)
        p.setFont(QFont("Inter", 8, QFont.Bold))
        lx = legend_rect.left() + 10
        ly = legend_rect.center().y()
        for clr, txt in [
            ("#f7b277", "★ Special Trainer"),
            ("#7b9be0", "● Normal Trainer"),
            ("#eb6f7c", "◆ Uncatchable Boss"),
            ("#8dd39e", "◆ Static / Legend"),
        ]:
            p.setBrush(QColor(clr))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(lx + 4, ly), 4, 4)
            p.setPen(QColor("#f3e6dc"))
            p.drawText(QRectF(lx + 12, legend_rect.top(), 125, legend_rect.height()), Qt.AlignVCenter, txt)
            lx += 135

    def wheelEvent(self, event: QWheelEvent) -> None:
        self._auto_fit_pending = False
        delta = event.angleDelta().y()
        factor = 1.18 if delta > 0 else (1.0 / 1.18)
        new_z = max(1.0, min(28.0, self._zoom * factor))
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
        best_d = 12.0
        for pin in self._pins:
            pt = self._world_to_screen(pin["wx"] + 0.5, pin["wy"] + 0.5)
            d = (pt - pos).manhattanLength()
            if d < best_d:
                best_d = d
                best_pin = pin

        self._hover_pin = best_pin
        wx, wy = self._screen_to_world(pos.x(), pos.y())
        map_hit = self._find_map_at(wx, wy)
        if best_pin:
            self._hover_tile_info = best_pin["summary"]
        elif map_hit:
            lx = int(wx - map_hit["ox"])
            ly = int(wy - map_hit["oy"])
            self._hover_tile_info = f"{map_hit['name']} ({map_hit['map_group']},{map_hit['map_num']})  ·  Tile ({lx}, {ly})"
        else:
            self._hover_tile_info = "Scroll to zoom · Drag to pan · Click any marker or tile"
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
    """Full 1-to-1 World Map workspace with All Trainers and Boss Pokémon."""

    open_in_pokedex = Signal(int)

    def __init__(self, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db_path = db_path
        self.maps_by_id: Dict[Tuple[int, int], Dict[str, Any]] = {}
        self.all_trainers: List[Dict[str, Any]] = []
        self.all_bosses: List[Dict[str, Any]] = []
        self.placed_offsets: Dict[Tuple[int, int], Tuple[float, float]] = {}

        self.current_mode = "hoenn"
        self.current_single_map: Tuple[int, int] = (24, 85)  # Sky Pillar default when switching to Single Map
        self.selected_species_for_dex: Optional[int] = None

        self._load_world_data()
        self._build_ui()
        self._rebuild_directory()
        self._load_scene_for_mode(fit=True)

    def _load_world_data(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        cur = conn.cursor()

        for row in cur.execute(
            """
            SELECT map_group, map_num, name, region, mapsec, width, height, connections_json, terrain_grid
            FROM maps
            ORDER BY map_group ASC, map_num ASC
            """
        ).fetchall():
            mg, mn, reg = row[0], row[1], row[3]
            if mg > MAX_HOENN_MAP_GROUP:
                continue
            if reg != "Hoenn" and mg != 24:
                continue
            self.maps_by_id[(mg, mn)] = {
                "map_group": mg,
                "map_num": mn,
                "name": row[2],
                "region": "Hoenn",
                "mapsec": row[4],
                "width": row[5],
                "height": row[6],
                "connections": json.loads(row[7] or "[]"),
                "terrain_grid": row[8] or "",
            }

        for row in cur.execute(
            """
            SELECT trainer_id, name, trainer_class, class_name, is_special, party_size,
                   party_json, map_group, map_num, map_name, region, x, y
            FROM trainers_full
            ORDER BY is_special DESC, map_group ASC, map_num ASC, trainer_id ASC
            """
        ).fetchall():
            mg, mn, reg = row[7], row[8], row[10]
            if mg >= 0 and (mg, mn) not in self.maps_by_id:
                continue
            if mg < 0 and reg in ("Kanto", "Johto", "Sevii Islands"):
                continue
            self.all_trainers.append({
                "trainer_id": row[0],
                "name": row[1],
                "trainer_class": row[2],
                "class_name": row[3],
                "is_special": bool(row[4]),
                "party_size": row[5],
                "party": json.loads(row[6] or "[]"),
                "map_group": mg,
                "map_num": mn,
                "map_name": row[9],
                "region": "Hoenn" if mg >= 0 else reg,
                "x": row[11],
                "y": row[12],
            })

        for row in cur.execute(
            """
            SELECT species_id, species_name, level, kind, uncatchable, totem_boost,
                   map_group, map_num, map_name, region, x, y, script_offset
            FROM boss_pokemon
            ORDER BY uncatchable DESC, totem_boost DESC, level DESC, species_name ASC
            """
        ).fetchall():
            mg, mn = row[6], row[7]
            if (mg, mn) not in self.maps_by_id:
                continue
            self.all_bosses.append({
                "species_id": row[0],
                "species_name": row[1],
                "level": row[2],
                "kind": row[3],
                "uncatchable": bool(row[4]),
                "totem_boost": bool(row[5]),
                "map_group": mg,
                "map_num": mn,
                "map_name": row[8],
                "region": "Hoenn",
                "x": row[10],
                "y": row[11],
                "script_offset": row[12],
            })
        conn.close()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter)

        # ---- Left Sidebar: Controls & Directory ----
        left_panel = QFrame()
        left_panel.setObjectName("PanelCard")
        left_panel.setMinimumWidth(320)
        left_panel.setMaximumWidth(400)
        l_lay = QVBoxLayout(left_panel)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(8)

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
        self.search_input.setPlaceholderText("Find Trainer, Boss (Mega Rayquaza), or Map...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._rebuild_directory)
        l_lay.addWidget(self.search_input)

        chk_row1 = QHBoxLayout()
        self.chk_special = QCheckBox("★ Special")
        self.chk_special.setChecked(True)
        self.chk_normal = QCheckBox("● Normal")
        self.chk_normal.setChecked(True)
        chk_row1.addWidget(self.chk_special)
        chk_row1.addWidget(self.chk_normal)
        l_lay.addLayout(chk_row1)

        chk_row2 = QHBoxLayout()
        self.chk_uncatchable = QCheckBox("☠ Uncatchable Bosses")
        self.chk_uncatchable.setChecked(True)
        self.chk_static = QCheckBox("◆ Static Legends")
        self.chk_static.setChecked(True)
        chk_row2.addWidget(self.chk_uncatchable)
        chk_row2.addWidget(self.chk_static)
        l_lay.addLayout(chk_row2)

        for chk in (self.chk_special, self.chk_normal, self.chk_uncatchable, self.chk_static):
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

        # ---- Center Canvas ----
        canvas_card = QFrame()
        canvas_card.setObjectName("PanelCard")
        c_lay = QVBoxLayout(canvas_card)
        c_lay.setContentsMargins(6, 6, 6, 6)
        self.canvas = OneToOneMapCanvas()
        self.canvas.pin_selected.connect(self._on_pin_clicked)
        self.canvas.map_clicked.connect(self._on_map_tile_clicked)
        c_lay.addWidget(self.canvas, 1)
        splitter.addWidget(canvas_card)

        # ---- Right Inspector Drawer ----
        right_panel = QFrame()
        right_panel.setObjectName("PanelCard")
        right_panel.setMinimumWidth(290)
        right_panel.setMaximumWidth(370)
        r_scroll = QScrollArea(right_panel)
        r_scroll.setWidgetResizable(True)
        r_scroll.setFrameShape(QFrame.NoFrame)

        right_box = QVBoxLayout(right_panel)
        right_box.setContentsMargins(0, 0, 0, 0)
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

        self.insp_subtitle = QLabel("Select any trainer or boss marker on the map or sidebar.")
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

        self.insp_details = QLabel("")
        self.insp_details.setWordWrap(True)
        self.insp_details.setStyleSheet("color: #f3e6dc; font-size: 12px; line-height: 1.4;")
        self.insp_layout.addWidget(self.insp_details)
        self.insp_layout.addStretch()

        r_scroll.setWidget(insp_inner)
        splitter.addWidget(right_panel)
        splitter.setSizes([330, 680, 310])

    def _stitch_component(self, seeds: List[Tuple[int, int]], gap_tiles: int = 12) -> List[Dict[str, Any]]:
        """Stitch connected ROM maps at exact 1:1 tile offsets from connections_json."""
        placed: List[Dict[str, Any]] = []
        global_visited: Set[Tuple[int, int]] = set()
        cursor_x = 0.0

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
                    dst = self.maps_by_id[nxt]
                    dw, dh = dst["width"], dst["height"]
                    d = conn["dir"]
                    off = conn["offset"]
                    if d == 1:  # South
                        nx, ny = sx + off, sy + sh
                    elif d == 2:  # North
                        nx, ny = sx + off, sy - dh
                    elif d == 3:  # West
                        nx, ny = sx - dw, sy + off
                    elif d == 4:  # East
                        nx, ny = sx + sw, sy + off
                    else:
                        continue
                    comp_coords[nxt] = (nx, ny)
                    queue.append(nxt)

            min_cx = min(v[0] for v in comp_coords.values())
            max_cx = max(v[0] + self.maps_by_id[k]["width"] for k, v in comp_coords.items())
            min_cy = min(v[1] for v in comp_coords.values())

            for mid, (rx, ry) in comp_coords.items():
                global_visited.add(mid)
                mdata = dict(self.maps_by_id[mid])
                mdata["ox"] = rx - min_cx + cursor_x
                mdata["oy"] = ry - min_cy
                placed.append(mdata)

            cursor_x += (max_cx - min_cx) + gap_tiles

        return placed

    def _get_placed_maps_for_mode(self) -> List[Dict[str, Any]]:
        if self.current_mode == "hoenn":
            return self._stitch_component([(0, 0)])
        if self.current_mode == "safari":
            return self._stitch_component([(26, 0)])
        m = self.maps_by_id.get(self.current_single_map)
        if not m:
            return []
        solo = dict(m)
        solo["ox"] = 0.0
        solo["oy"] = 0.0
        return [solo]

    def focus_location(self, query_name: str, mg: Optional[int] = None, mn: Optional[int] = None) -> None:
        """Jump map viewport to a target (map_group, map_num) or search term."""
        self.search_input.setText(query_name)
        if mg is not None and mn is not None and (mg, mn) in self.maps_by_id:
            self._switch_to_map_containing(mg, mn)
            ox, oy = self.placed_offsets.get((mg, mn), (0.0, 0.0))
            m = self.maps_by_id[(mg, mn)]
            self.canvas.center_on_world_tile(ox + m["width"] * 0.5, oy + m["height"] * 0.5, min_zoom=6.0)
            self._on_map_tile_clicked((mg, mn), m["width"] // 2, m["height"] // 2)
        elif self.dir_model.rowCount() > 0:
            self.dir_list.setCurrentIndex(self.dir_model.index(0, 0))

    def _load_scene_for_mode(self, fit: bool = True) -> None:
        placed = self._get_placed_maps_for_mode()
        self.placed_offsets = {(pm["map_group"], pm["map_num"]): (pm["ox"], pm["oy"]) for pm in placed}

        pins: List[Dict[str, Any]] = []
        show_sp = self.chk_special.isChecked()
        show_nm = self.chk_normal.isChecked()
        show_unc = self.chk_uncatchable.isChecked()
        show_st = self.chk_static.isChecked()

        for tr in self.all_trainers:
            key = (tr["map_group"], tr["map_num"])
            if key not in self.placed_offsets:
                continue
            if tr["is_special"] and not show_sp:
                continue
            if not tr["is_special"] and not show_nm:
                continue
            ox, oy = self.placed_offsets[key]
            pkind = "special_trainer" if tr["is_special"] else "trainer"
            pins.append({
                "pin_kind": pkind,
                "pin_key": ("trainer", tr["trainer_id"], key[0], key[1], tr["x"], tr["y"]),
                "wx": ox + tr["x"],
                "wy": oy + tr["y"],
                "summary": f"{'★ Special' if tr['is_special'] else '● Trainer'}: {tr['name']} ({tr['class_name']}) · {tr['map_name']} ({tr['x']},{tr['y']})",
                "data": tr,
            })

        for b in self.all_bosses:
            key = (b["map_group"], b["map_num"])
            if key not in self.placed_offsets:
                continue
            if b["uncatchable"] and not show_unc:
                continue
            if not b["uncatchable"] and not show_st:
                continue
            ox, oy = self.placed_offsets[key]
            pkind = "boss_uncatchable" if b["uncatchable"] else "boss_static"
            pins.append({
                "pin_kind": pkind,
                "pin_key": ("boss", b["species_id"], b["species_name"], key[0], key[1], b["x"], b["y"]),
                "wx": ox + b["x"],
                "wy": oy + b["y"],
                "summary": f"{'☠ BOSS (Uncatchable)' if b['uncatchable'] else '◆ Static/Legend'}: {b['species_name']} Lv.{b['level']} · {b['map_name']} ({b['x']},{b['y']})",
                "data": b,
            })

        self.canvas.set_scene(placed, pins, fit=fit)

    def _on_mode_changed(self, _idx: int) -> None:
        self.current_mode = self.mode_combo.currentData()
        self._load_scene_for_mode(fit=True)

    def _on_filter_toggled(self) -> None:
        self._rebuild_directory()
        self._load_scene_for_mode(fit=False)

    def _rebuild_directory(self) -> None:
        q = self.search_input.text().strip().lower()
        show_sp = self.chk_special.isChecked()
        show_nm = self.chk_normal.isChecked()
        show_unc = self.chk_uncatchable.isChecked()
        show_st = self.chk_static.isChecked()

        items: List[Dict[str, Any]] = []
        for b in self.all_bosses:
            if b["uncatchable"] and not show_unc:
                continue
            if not b["uncatchable"] and not show_st:
                continue
            blob = f"{b['species_name']} {b['map_name']} {b['region']} {b['kind']} boss uncatchable".lower()
            if q and q not in blob:
                continue
            items.append({**b, "entry_kind": "boss"})

        for tr in self.all_trainers:
            if tr["is_special"] and not show_sp:
                continue
            if not tr["is_special"] and not show_nm:
                continue
            party_names = " ".join(p["species_name"] for p in tr["party"])
            blob = f"{tr['name']} {tr['class_name']} {tr['map_name']} {tr['region']} {party_names}".lower()
            if q and q not in blob:
                continue
            items.append({**tr, "entry_kind": "special_trainer" if tr["is_special"] else "trainer"})

        if q or len(items) < 80:
            for (mg, mn), m in self.maps_by_id.items():
                if m["width"] <= 0:
                    continue
                blob = f"{m['name']} {m['region']} {mg},{mn}".lower()
                if q and q not in blob:
                    continue
                if not q and len(items) > 300:
                    break
                items.append({**m, "entry_kind": "map"})

        self.dir_model.set_items(items)
        self.dir_summary_lbl.setText(
            f"{len(items)} matches · {len(self.all_bosses)} Bosses · {len(self.all_trainers)} Trainers"
        )

    def _switch_to_map_containing(self, mg: int, mn: int) -> None:
        if (mg, mn) in self.placed_offsets:
            return
        # Check which stitched mode holds (mg, mn); otherwise use single-map dungeon view.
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

        if kind == "boss":
            self._show_boss_details(it)
            self.canvas.set_selected_pin({"pin_key": ("boss", it["species_id"], it["species_name"], mg, mn, it["x"], it["y"])})
            self.canvas.center_on_world_tile(ox + it["x"], oy + it["y"])
        elif kind in ("trainer", "special_trainer"):
            self._show_trainer_details(it)
            self.canvas.set_selected_pin({"pin_key": ("trainer", it["trainer_id"], mg, mn, it["x"], it["y"])})
            self.canvas.center_on_world_tile(ox + it["x"], oy + it["y"])
        else:
            self._on_map_tile_clicked((mg, mn), it["width"] // 2, it["height"] // 2)
            self.canvas.center_on_world_tile(ox + it["width"] * 0.5, oy + it["height"] * 0.5, min_zoom=6.0)

    def _on_pin_clicked(self, pin: Dict[str, Any]) -> None:
        if pin["pin_kind"].startswith("boss"):
            self._show_boss_details(pin["data"])
        else:
            self._show_trainer_details(pin["data"])

    def _on_map_tile_clicked(self, map_id: Tuple[int, int], lx: int, ly: int) -> None:
        m = self.maps_by_id.get(map_id)
        if not m:
            return
        self.selected_species_for_dex = None
        self.current_single_map = map_id
        self.insp_action_btn.hide()
        self.insp_solo_btn.setVisible(self.current_mode != "single")
        self.insp_sprite.clear()
        self.insp_sprite.setText(f"{m['width']}×{m['height']}")

        self.insp_badge.setText(f"{m['region'].upper()}  ·  MAP ({map_id[0]},{map_id[1]})")
        self.insp_title.setText(m["name"])
        self.insp_subtitle.setText(f"Clicked Tile: ({lx}, {ly})  •  Size: {m['width']} × {m['height']} tiles")

        map_bosses = [b for b in self.all_bosses if (b["map_group"], b["map_num"]) == map_id]
        map_trainers = [t for t in self.all_trainers if (t["map_group"], t["map_num"]) == map_id]

        lines = []
        if map_bosses:
            lines.append(f"Boss / Static Encounters ({len(map_bosses)}):")
            for b in map_bosses:
                tag = "UNCATCHABLE" if b["uncatchable"] else "Static"
                lines.append(f"  • {b['species_name']} (Lv.{b['level']}, {tag}) @ ({b['x']},{b['y']})")
            lines.append("")
        if map_trainers:
            lines.append(f"Trainers on This Map ({len(map_trainers)}):")
            for t in map_trainers[:18]:
                st = "★ " if t["is_special"] else ""
                lines.append(f"  • {st}{t['class_name']} {t['name']} @ ({t['x']},{t['y']})")
        if not lines:
            lines.append("No scripted trainers or boss markers directly on this tilemap layer (check indoor entrances or routes).")
        self.insp_details.setText("\n".join(lines))

    def _show_trainer_details(self, tr: Dict[str, Any]) -> None:
        self.selected_species_for_dex = None
        self.insp_action_btn.hide()
        self.insp_solo_btn.setVisible(tr["map_group"] >= 0 and self.current_mode != "single")
        if tr["map_group"] >= 0:
            self.current_single_map = (tr["map_group"], tr["map_num"])

        first_sp = tr["party"][0]["species_id"] if tr["party"] else 0
        pm = get_sprite_pixmap(first_sp, 0, 64) if first_sp else None
        if pm:
            self.insp_sprite.setPixmap(pm)
        else:
            self.insp_sprite.setText("★" if tr["is_special"] else "●")

        if tr["is_special"]:
            self.insp_badge.setText(f"★ SPECIAL TRAINER  ·  {tr['class_name']}")
            self.insp_badge.setStyleSheet("background-color: #f7b277; color: #131523; border-radius: 4px; padding: 3px 8px; font-weight: 800; font-size: 11px;")
        else:
            self.insp_badge.setText(f"TRAINER #{tr['trainer_id']}  ·  {tr['class_name']}")
            self.insp_badge.setStyleSheet("background-color: #2b2d49; color: #8ecae6; border-radius: 4px; padding: 3px 8px; font-weight: 700; font-size: 11px;")

        self.insp_title.setText(tr["name"])
        if tr["map_group"] >= 0:
            self.insp_subtitle.setText(
                f"{tr['map_name']} ({tr['region']})  •  Tile ({tr['x']}, {tr['y']})"
            )
        else:
            self.insp_subtitle.setText("Special / Rematch Event (not bound to static overworld tile)")

        lines = [f"Team ({len(tr['party'])} Pokémon):"]
        for idx, mon in enumerate(tr["party"], 1):
            item_str = f" @ {mon['item']}" if mon.get("item") else ""
            moves_str = ", ".join(mon["moves"]) if mon.get("moves") else "Default Moveset"
            lines.append(f"\n{idx}. {mon['species_name']} (Lv.{mon['level']}{item_str})\n    Moves: {moves_str}")
        self.insp_details.setText("\n".join(lines))

    def _show_boss_details(self, b: Dict[str, Any]) -> None:
        sp_id = b["species_id"]
        self.selected_species_for_dex = sp_id if sp_id > 0 else None
        self.insp_action_btn.setVisible(sp_id > 0)
        self.insp_solo_btn.setVisible(b["map_group"] >= 0 and self.current_mode != "single")
        self.current_single_map = (b["map_group"], b["map_num"])

        pm = get_sprite_pixmap(sp_id, 0, 64) if sp_id > 0 else None
        if pm:
            self.insp_sprite.setPixmap(pm)
        else:
            self.insp_sprite.setText("☠" if b["uncatchable"] else "◆")

        if b["uncatchable"]:
            self.insp_badge.setText("☠ UNCATCHABLE BOSS (DEFEAT ONLY)")
            self.insp_badge.setStyleSheet("background-color: #eb6f7c; color: #131523; border-radius: 4px; padding: 3px 8px; font-weight: 800; font-size: 11px;")
        else:
            self.insp_badge.setText("◆ CATCHABLE STATIC / LEGENDARY")
            self.insp_badge.setStyleSheet("background-color: #8dd39e; color: #131523; border-radius: 4px; padding: 3px 8px; font-weight: 800; font-size: 11px;")

        self.insp_title.setText(f"{b['species_name']}  (Lv.{b['level']})")
        self.insp_subtitle.setText(
            f"{b['map_name']} ({b['region']})  •  Map ({b['map_group']},{b['map_num']}) Tile ({b['x']}, {b['y']})"
        )

        notes = [
            f"Encounter Handler: {b['kind']}",
            f"Script Offset: {b['script_offset']}",
            f"Totem / Boss Stat Boosts (+6): {'Yes' if b['totem_boost'] else 'Standard'}",
            f"Catchable: {'NO — Defeat Only (No-Catch Flag Active)' if b['uncatchable'] else 'Yes'}",
        ]
        if b["kind"].startswith("boss_special_"):
            notes.append(
                "\nNote: Overworld Boss / Raid Dens spawn high-tier/Mega bosses (such as Wild Mega Rayquaza) that must be defeated rather than caught."
            )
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
