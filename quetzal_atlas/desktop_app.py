"""Quetzal Atlas — Native PySide6 Desktop Companion & Save Editor (Zero Browser)."""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, QModelIndex, QRectF, QSize
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

PROJECTS_DIR = "/home/vibecoder/Projects"
if PROJECTS_DIR not in sys.path:
    sys.path.insert(0, PROJECTS_DIR)

from dexnav_app.dexnav_theme import DB_PATH, DEFAULT_ROM_PATH, DEFAULT_SAV_PATH, TYPE_COLORS
from quetzal_save_editor import QuetzalSaveEditor
from quetzal_atlas.data_loader import (
    ITEM_SPRITES_DIR,
    MAP_TILES_DIR,
    NPC_SPRITES_DIR,
    SPRITES_DIR,
    AtlasRepository,
    resolve_pokemon_sprite_id,
)

NEON_QSS = """
QMainWindow, QWidget {
  background-color: #0b0f19;
  color: #e6edf7;
  font-family: "Inter", "Segoe UI", sans-serif;
  font-size: 13px;
}
QLabel, QCheckBox {
  background: transparent;
}
QTabWidget::pane {
  border: 1px solid #26314d;
  border-radius: 10px;
  background-color: #0f1524;
  padding: 6px;
}
QTabBar::tab {
  background: #141c2f;
  color: #9fb0cc;
  padding: 9px 18px;
  margin-right: 4px;
  border-top-left-radius: 8px;
  border-top-right-radius: 8px;
  font-weight: 600;
}
QTabBar::tab:selected {
  background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6d28d9, stop:1 #06b6d4);
  color: #ffffff;
}
QTabBar::tab:hover:!selected {
  background: #1c2742;
  color: #ffffff;
}
QLineEdit, QComboBox, QSpinBox {
  background-color: #141c2f;
  border: 1px solid #2a3759;
  border-radius: 8px;
  padding: 6px 10px;
  color: #f1f5f9;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
  border: 1px solid #38bdf8;
}
QPushButton {
  background-color: #19243d;
  border: 1px solid #2f4068;
  border-radius: 8px;
  padding: 6px 14px;
  color: #e2e8f0;
  font-weight: 600;
}
QPushButton:hover {
  background-color: #243356;
  border-color: #38bdf8;
}
QPushButton[active="true"] {
  background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c3aed, stop:1 #0ea5e9);
  border-color: #38bdf8;
  color: #ffffff;
}
QPushButton[accent="true"] {
  background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #06b6d4);
  border-color: #34d399;
  color: #ffffff;
}
QListWidget {
  background-color: #0e1422;
  border: 1px solid #24304c;
  border-radius: 10px;
  padding: 4px;
  outline: none;
}
QListWidget::item {
  background-color: #131b2e;
  border: 1px solid #1f2b45;
  border-radius: 8px;
  margin: 3px;
  padding: 6px;
}
QListWidget::item:selected {
  background-color: #1e2b4a;
  border: 1px solid #38bdf8;
}
QFrame[card="true"] {
  background-color: #131b2e;
  border: 1px solid #263352;
  border-radius: 10px;
}
QScrollArea {
  border: none;
  background: transparent;
}
"""


class PixmapBank:
    """Fast in-memory pixmap cache for ROM sprites (Pokemon, Item, NPC, Map)."""

    def __init__(self) -> None:
        self._cache: Dict[str, QPixmap] = {}

    def _load(self, path: str, size: Optional[int] = None) -> QPixmap:
        key = f"{path}:{size}"
        pm = self._cache.get(key)
        if pm is not None:
            return pm
        raw = QPixmap(path) if os.path.exists(path) else QPixmap()
        if not raw.isNull() and size is not None:
            raw = raw.scaled(size, size, Qt.KeepAspectRatio, Qt.FastTransformation)
        self._cache[key] = raw
        return raw

    def pokemon(self, sprite_id: int, size: int = 48) -> QPixmap:
        return self._load(os.path.join(SPRITES_DIR, f"{sprite_id}.png"), size)

    def item(self, sprite_id: int, size: int = 32) -> QPixmap:
        return self._load(os.path.join(ITEM_SPRITES_DIR, f"{sprite_id}.png"), size)

    def npc(self, filename: str, size: int = 48) -> QPixmap:
        if not filename:
            return QPixmap()
        return self._load(os.path.join(NPC_SPRITES_DIR, filename), size)

    def map_tile(self, mg: int, mn: int) -> QPixmap:
        return self._load(os.path.join(MAP_TILES_DIR, f"{mg}_{mn}.png"), None)


def make_badge(text: str, bg: str, fg: str = "#ffffff") -> QLabel:
    lbl = QLabel(text)
    lbl.setStyleSheet(
        f"background-color:{bg}; color:{fg}; border-radius:6px; padding:2px 8px; "
        "font-size:11px; font-weight:700;"
    )
    return lbl


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


class PokedexCardDelegate(QStyledItemDelegate):
    """DexNav-grade custom QPainter card delegate for Pokédex rows."""

    def __init__(self, pix: PixmapBank, parent=None) -> None:
        super().__init__(parent)
        self.pix = pix

    def sizeHint(self, _option: QStyleOptionViewItem, _index: QModelIndex) -> QSize:
        return QSize(420, 74)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        data = index.data(Qt.UserRole + 1)
        if not data:
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        r = option.rect.adjusted(4, 3, -4, -3)
        selected = bool(option.state & QStyle.State_Selected)

        bg = QColor("#f6b272") if selected else QColor("#131b2e")
        border = QColor("#ffd8a8") if selected else QColor("#253352")
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, 1.5 if selected else 1.0))
        painter.drawRoundedRect(r, 10, 10)

        # Sprite
        pm = self.pix.pokemon(data["sprite_id"], 52)
        if not pm.isNull():
            sx = r.left() + 10
            sy = r.top() + (r.height() - pm.height()) // 2
            painter.drawPixmap(sx, sy, pm)

        # Title: #0001 Name
        title_col = QColor("#111827") if selected else QColor("#f1f5f9")
        painter.setPen(title_col)
        title_font = QFont("Inter", 11, QFont.Bold)
        painter.setFont(title_font)
        tx = r.left() + 72
        painter.drawText(tx, r.top() + 26, f"#{data['nat']:04d}  {data['name']}")

        # Type pills
        pill_x = tx
        pill_y = r.top() + 36
        pill_font = QFont("Inter", 8, QFont.Bold)
        painter.setFont(pill_font)
        fm = QFontMetrics(pill_font)
        types = [data["type1"]]
        if data["type2"] and data["type2"] != data["type1"]:
            types.append(data["type2"])
        for tp in types:
            t_col = QColor(TYPE_COLORS.get(tp, "#475569"))
            tw = fm.horizontalAdvance(tp.upper()) + 16
            tr_rect = QRectF(pill_x, pill_y, tw, 20)
            painter.setBrush(QBrush(t_col))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(tr_rect, 5, 5)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(tr_rect, Qt.AlignCenter, tp.upper())
            pill_x += tw + 6

        # Right-side status badge pill (IN PARTY / IN BOX / CAUGHT / SEEN / MISSING)
        st_text, st_hex = data["status"], data["status_color"]
        sw = max(76, fm.horizontalAdvance(st_text) + 20)
        st_rect = QRectF(r.right() - sw - 12, r.top() + 12, sw, 22)
        painter.setBrush(QBrush(QColor(st_hex)))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(st_rect, 6, 6)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(st_rect, Qt.AlignCenter, st_text)

        # Location hint under status pill
        loc_hint = data.get("loc_hint", "")
        if loc_hint:
            loc_font = QFont("Inter", 8)
            painter.setFont(loc_font)
            painter.setPen(QColor("#1f2937") if selected else QColor("#94a3b8"))
            loc_rect = QRectF(pill_x + 8, pill_y, r.right() - pill_x - 20, 20)
            elided = QFontMetrics(loc_font).elidedText(loc_hint, Qt.ElideRight, int(loc_rect.width()))
            painter.drawText(loc_rect, Qt.AlignRight | Qt.AlignVCenter, elided)

        painter.restore()


class MapGraphicsView(QGraphicsView):
    """Smooth pan/zoom QGraphicsView for the 1:1 ROM World Map."""

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        self.setRenderHints(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QBrush(QColor("#0a0f1c")))
        self.scale(0.22, 0.22)

    def wheelEvent(self, event) -> None:
        factor = 1.18 if event.angleDelta().y() > 0 else 1 / 1.18
        self.scale(factor, factor)


class ClickableRect(QGraphicsRectItem):
    def __init__(self, rect: QRectF, map_meta: Dict[str, Any], on_click) -> None:
        super().__init__(rect)
        self.map_meta = map_meta
        self._on_click = on_click
        self.setAcceptHoverEvents(True)

    def mousePressEvent(self, event) -> None:
        self._on_click(self.map_meta)
        super().mousePressEvent(event)


class QuetzalAtlasWindow(QMainWindow):
    """Main Midnight Neon Prism native desktop window with 6 tabs."""

    def __init__(self, save_path: str = DEFAULT_SAV_PATH) -> None:
        super().__init__()
        self.save_path = save_path
        self.repo = AtlasRepository()
        self.pix = PixmapBank()
        self.save_state: Dict[str, Any] = {}

        self.setWindowTitle("Quetzal Atlas — Moemon Quetzal ROM Companion & Save Editor")
        self.resize(1420, 880)
        icon_pm = self.pix.item(4, 48)
        if not icon_pm.isNull():
            self.setWindowIcon(QIcon(icon_pm))

        self._dex_entries: List[Dict[str, Any]] = []
        self._dex_by_nat: Dict[int, Dict[str, Any]] = {}
        self._build_pokedex_index()

        root = QWidget()
        self.setCentralWidget(root)
        main_lay = QVBoxLayout(root)
        main_lay.setContentsMargins(12, 10, 12, 10)
        main_lay.setSpacing(8)

        main_lay.addWidget(self._build_header())

        self.tabs = QTabWidget()
        main_lay.addWidget(self.tabs, 1)

        self.tabs.addTab(self._build_pokedex_tab(), "Pokédex")
        self.tabs.addTab(self._build_trainers_tab(), "Trainers")
        self.tabs.addTab(self._build_items_tab(), "Items")
        self.tabs.addTab(self._build_mechanics_tab(), "Mechanics")
        self.tabs.addTab(self._build_map_tab(), "Map")
        self.tabs.addTab(self._build_save_tab(), "Save Editor")

        self.reload_save()

    def _build_pokedex_index(self) -> None:
        for base in self.repo.base_nat_entries:
            nat = base["national_dex_num"]
            forms = self.repo.nat_to_forms.get(nat, [base])
            leg = self.repo.leg_by_nat.get(nat)
            megas_for = self.repo.mega_by_base.get(base["id"], [])
            locs: List[str] = []
            if leg and leg.get("obtain_method"):
                locs.append(leg["obtain_method"])
            for f in forms:
                for e in self.repo.enc_by_sp.get(f["id"], [])[:5]:
                    lbl = f"{e['region']}: {e['location_name']} ({e['method']} Lv.{e['min_lv']}-{e['max_lv']})"
                    if lbl not in locs:
                        locs.append(lbl)
            for mg in megas_for:
                locs.append(f"Mega Trial: {mg['map_name']} → Artisan Cave")
            entry = {
                "id": base["id"],
                "nat": nat,
                "name": base["name"],
                "type1": base["type1"],
                "type2": base["type2"],
                "sprite_id": base.get("sprite_id", nat),
                "is_legendary": leg is not None,
                "is_mega": len(megas_for) > 0 or any(f["id"] in self.repo.mega_by_sp for f in forms),
                "legendary": leg,
                "megas": megas_for,
                "locations": locs[:8],
                "forms": forms,
            }
            self._dex_entries.append(entry)
            self._dex_by_nat[nat] = entry

    def _build_header(self) -> QFrame:
        bar = QFrame()
        bar.setProperty("card", True)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 8, 14, 8)

        logo = QLabel()
        logo.setPixmap(self.pix.item(4, 30))
        lay.addWidget(logo)

        title = QLabel("QUETZAL ATLAS")
        title.setStyleSheet("font-size:18px; font-weight:800; color:#38bdf8; letter-spacing:1px;")
        lay.addWidget(title)

        sub = QLabel("ROM-Verified Encyclopedia & Save Companion")
        sub.setStyleSheet("color:#94a3b8; font-size:12px; margin-left:6px;")
        lay.addWidget(sub)
        lay.addStretch(1)

        self.lbl_player = make_badge("Player: —", "#1e293b", "#f8fafc")
        self.lbl_dex = make_badge("Dex: 0/0", "#0f766e", "#99f6e4")
        self.lbl_money = make_badge("₽0", "#14532d", "#86efac")
        self.lbl_eggs = make_badge("Eggs: 0", "#78350f", "#fde68a")
        self.lbl_megas = make_badge("Megas: 0/99", "#4c1d95", "#ddd6fe")
        for w in (self.lbl_player, self.lbl_dex, self.lbl_money, self.lbl_eggs, self.lbl_megas):
            lay.addWidget(w)

        btn_reload = QPushButton("Reload .sav")
        btn_reload.setProperty("accent", True)
        btn_reload.clicked.connect(self.reload_save)
        lay.addWidget(btn_reload)
        return bar

    def reload_save(self) -> None:
        self.save_state = self.repo.read_save_state(self.save_path)
        sv = self.save_state
        total_dex = len(self._dex_entries)
        caught_n = len(sv.get("nat_caught", []))
        pct = int((caught_n / total_dex) * 100) if total_dex else 0
        self.lbl_player.setText(f"Trainer: {sv.get('player_name', '—')}")
        self.lbl_dex.setText(f"Dex: {caught_n}/{total_dex} ({pct}%)")
        self.lbl_money.setText(f"₽{sv.get('money', 0):,}")
        self.lbl_eggs.setText(f"Eggs: {sv.get('eggs_hatched', 0)}")
        self.lbl_megas.setText(f"Megas: {sv.get('megas_unlocked', 0)}/99")

        self._refresh_pokedex_list()
        self._refresh_trainers_grid()
        self._refresh_save_views()

    def _dex_status(self, nat: int) -> tuple[str, str]:
        sv = self.save_state
        if nat in sv.get("party_nats", []):
            return "IN PARTY", "#0284c7"
        if nat in sv.get("box_nats", []):
            return "IN BOX", "#7c3aed"
        if nat in sv.get("nat_caught", []):
            return "CAUGHT", "#059669"
        if nat in sv.get("nat_seen", []):
            return "SEEN", "#d97706"
        return "MISSING", "#334155"

    # ------------------------------------------------------------------
    # TAB 1: POKÉDEX (Icon Grid Left + Inspector Right)
    # ------------------------------------------------------------------
    def _build_pokedex_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        ctrl = QHBoxLayout()
        self.dex_search = QLineEdit()
        self.dex_search.setPlaceholderText("Search Pokémon by name, #dex, or location...")
        self.dex_search.textChanged.connect(self._refresh_pokedex_list)
        ctrl.addWidget(self.dex_search, 1)

        self._dex_filter = "all"
        self._dex_pills: Dict[str, QPushButton] = {}
        for key, label in (
            ("all", "All"),
            ("normal", "Normals"),
            ("legendary", "Legendaries"),
            ("mega", "Megas"),
            ("held", "In Party / Box"),
        ):
            b = QPushButton(label)
            b.setProperty("active", key == "all")
            b.clicked.connect(lambda _=False, k=key: self._set_dex_filter(k))
            self._dex_pills[key] = b
            ctrl.addWidget(b)
        lay.addLayout(ctrl)

        split = QSplitter(Qt.Horizontal)
        self.dex_list = QListWidget()
        self.dex_list.setItemDelegate(PokedexCardDelegate(self.pix, self.dex_list))
        self.dex_list.setUniformItemSizes(True)
        self.dex_list.setSpacing(2)
        self.dex_list.currentItemChanged.connect(self._on_dex_selected)
        split.addWidget(self.dex_list)

        self.dex_detail = QScrollArea()
        self.dex_detail.setWidgetResizable(True)
        self.dex_detail_inner = QWidget()
        self.dex_detail_lay = QVBoxLayout(self.dex_detail_inner)
        self.dex_detail_lay.setAlignment(Qt.AlignTop)
        self.dex_detail.setWidget(self.dex_detail_inner)
        split.addWidget(self.dex_detail)
        split.setSizes([580, 780])

        lay.addWidget(split, 1)
        return w

    def _set_dex_filter(self, key: str) -> None:
        self._dex_filter = key
        for k, b in self._dex_pills.items():
            b.setProperty("active", k == key)
            b.style().unpolish(b)
            b.style().polish(b)
        self._refresh_pokedex_list()

    def _refresh_pokedex_list(self) -> None:
        q = self.dex_search.text().strip().lower()
        flt = self._dex_filter
        self.dex_list.clear()
        for e in self._dex_entries:
            if flt == "normal" and (e["is_legendary"] or e["is_mega"]):
                continue
            if flt == "legendary" and not e["is_legendary"]:
                continue
            if flt == "mega" and not e["is_mega"]:
                continue
            status, st_col = self._dex_status(e["nat"])
            if flt == "held" and status not in ("IN PARTY", "IN BOX"):
                continue
            if q:
                loc_blob = " ".join(e["locations"]).lower()
                if q not in e["name"].lower() and q != str(e["nat"]) and q not in loc_blob:
                    continue
            it = QListWidgetItem()
            it.setData(Qt.UserRole, e["nat"])
            it.setData(Qt.UserRole + 1, {
                "nat": e["nat"],
                "name": e["name"],
                "type1": e["type1"],
                "type2": e["type2"],
                "sprite_id": e["sprite_id"],
                "status": status,
                "status_color": st_col,
                "loc_hint": e["locations"][0] if e["locations"] else "Evolution / Gift / Event",
            })
            self.dex_list.addItem(it)
        if self.dex_list.count() > 0:
            self.dex_list.setCurrentRow(0)

    def _on_dex_selected(self, cur: Optional[QListWidgetItem], _prev) -> None:
        if not cur:
            return
        nat = cur.data(Qt.UserRole)
        e = self._dex_by_nat.get(nat)
        if e:
            self._render_dex_detail(e, form_idx=0)

    def _render_dex_detail(self, e: Dict[str, Any], form_idx: int = 0) -> None:
        clear_layout(self.dex_detail_lay)
        forms = e["forms"]
        f = forms[min(form_idx, len(forms) - 1)]
        status, st_color = self._dex_status(e["nat"])

        head = QHBoxLayout()
        pic = QLabel()
        pic.setPixmap(self.pix.pokemon(f["sprite_id"], 96))
        head.addWidget(pic)

        meta = QVBoxLayout()
        nm = QLabel(f"#{e['nat']:03d} {e['name']} ({f['form_label']})")
        nm.setStyleSheet("font-size:20px; font-weight:800; color:#f8fafc;")
        meta.addWidget(nm)

        badges = QHBoxLayout()
        badges.addWidget(make_badge(status, st_color))
        badges.addWidget(make_badge(f["type1"], TYPE_COLORS.get(f["type1"], "#475569")))
        if f["type2"] and f["type2"] != f["type1"]:
            badges.addWidget(make_badge(f["type2"], TYPE_COLORS.get(f["type2"], "#475569")))
        held = self.save_state.get("held_locs", {}).get(str(e["nat"]), [])
        if held:
            badges.addWidget(make_badge(", ".join(held[:3]), "#0f766e"))
        badges.addStretch(1)
        meta.addLayout(badges)
        head.addLayout(meta, 1)
        self.dex_detail_lay.addLayout(head)

        if len(forms) > 1:
            frow = QHBoxLayout()
            frow.addWidget(QLabel("Forms:"))
            for idx, fm in enumerate(forms):
                fb = QPushButton(fm["form_label"])
                fb.setProperty("active", idx == form_idx)
                fb.clicked.connect(lambda _=False, ix=idx: self._render_dex_detail(e, ix))
                frow.addWidget(fb)
            frow.addStretch(1)
            self.dex_detail_lay.addLayout(frow)

        stats_card = QFrame()
        stats_card.setProperty("card", True)
        sl = QGridLayout(stats_card)
        for row, (lbl, val, col) in enumerate([
            ("HP", f["hp"], "#22c55e"),
            ("ATK", f["atk"], "#ef4444"),
            ("DEF", f["def"], "#f59e0b"),
            ("SPA", f["spa"], "#38bdf8"),
            ("SPD", f["spd"], "#a855f7"),
            ("SPE", f["spe"], "#ec4899"),
            ("BST", f["bst"], "#facc15"),
        ]):
            sl.addWidget(QLabel(f"<b>{lbl}</b>"), row, 0)
            sl.addWidget(QLabel(str(val)), row, 1)
            bar = QFrame()
            bar.setFixedHeight(10)
            w_px = max(8, min(260, int(val * (0.35 if lbl == "BST" else 1.2))))
            bar.setFixedWidth(w_px)
            bar.setStyleSheet(f"background:{col}; border-radius:5px;")
            sl.addWidget(bar, row, 2)
        self.dex_detail_lay.addWidget(stats_card)

        loc_card = QFrame()
        loc_card.setProperty("card", True)
        ll = QVBoxLayout(loc_card)
        ll.addWidget(QLabel("<b>Locations & Obtainment (ROM)</b>"))
        for loc in e["locations"] or ["Evolution / Trade / Special Event"]:
            lbl = QLabel(f"• {loc}")
            lbl.setWordWrap(True)
            ll.addWidget(lbl)
        related = {fm["id"] for fm in forms}
        evos = [ev for ev in self.repo.evolutions if ev["pokemon_id"] in related or ev["target_id"] in related]
        if evos:
            ll.addWidget(QLabel("<b>Evolution Lines</b>"))
            for ev in evos[:12]:
                sp_a = self.repo.by_species_id.get(ev["pokemon_id"], {}).get("name", f"#{ev['pokemon_id']}")
                sp_b = self.repo.by_species_id.get(ev["target_id"], {}).get("name", f"#{ev['target_id']}")
                ll.addWidget(QLabel(f"• {sp_a} → {sp_b} ({ev['method_desc']})"))
        self.dex_detail_lay.addWidget(loc_card)

    # ------------------------------------------------------------------
    # TAB 2: TRAINERS (3-Column Rich Cards with Team Sprites)
    # ------------------------------------------------------------------
    def _build_trainers_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        ctrl = QHBoxLayout()
        self.tr_search = QLineEdit()
        self.tr_search.setPlaceholderText("Search ROM special trainers, drops, Pokémon, or locations...")
        self.tr_search.textChanged.connect(self._refresh_trainers_grid)
        ctrl.addWidget(self.tr_search, 1)

        self.tr_filter = QComboBox()
        self.tr_filter.addItems(["All Special Trainers", "Undefeated Only", "Defeated Only"])
        self.tr_filter.currentIndexChanged.connect(self._refresh_trainers_grid)
        ctrl.addWidget(self.tr_filter)
        lay.addLayout(ctrl)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.tr_grid_host = QWidget()
        self.tr_grid = QGridLayout(self.tr_grid_host)
        self.tr_grid.setSpacing(10)
        scroll.setWidget(self.tr_grid_host)
        lay.addWidget(scroll, 1)
        return w

    def _refresh_trainers_grid(self) -> None:
        clear_layout(self.tr_grid)
        q = self.tr_search.text().strip().lower()
        mode = self.tr_filter.currentIndex()
        defeated_set = set(self.save_state.get("defeated_trainers", []))

        shown = 0
        for tr in self.repo.special_trainers:
            tid = tr.get("trainer_id")
            is_def = tid in defeated_set if tid is not None else False
            if mode == 1 and is_def:
                continue
            if mode == 2 and not is_def:
                continue
            team_names = " ".join(m["name"] for m in tr.get("team", []))
            blob = f"{tr.get('name', '')} {tr.get('reward', '')} {tr.get('location', '')} {team_names}".lower()
            if q and q not in blob:
                continue
            if shown >= 90 and not q:
                break

            card = QFrame()
            card.setProperty("card", True)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(10, 10, 10, 10)
            cl.setSpacing(6)

            top = QHBoxLayout()
            npc_lbl = QLabel()
            pm_npc = self.pix.npc(tr.get("sprite", ""), 44)
            if pm_npc.isNull() and tr.get("team"):
                pm_npc = self.pix.pokemon(tr["team"][0]["sprite_id"], 44)
            npc_lbl.setPixmap(pm_npc)
            top.addWidget(npc_lbl)

            info = QVBoxLayout()
            nm = QLabel(f"<b>{tr.get('name', '?')}</b>")
            nm.setStyleSheet("font-size:14px; color:#f8fafc;")
            loc = QLabel(tr.get("location", "Unknown"))
            loc.setStyleSheet("color:#38bdf8; font-size:11px;")
            info.addWidget(nm)
            info.addWidget(loc)
            top.addLayout(info, 1)

            top.addWidget(make_badge("DEFEATED" if is_def else "UNDEFEATED", "#059669" if is_def else "#b45309"))
            cl.addLayout(top)

            rw = QLabel(f"<b>Reward:</b> {tr.get('reward', '—')}")
            rw.setWordWrap(True)
            rw.setStyleSheet("color:#34d399; font-size:12px;")
            cl.addWidget(rw)

            team_grid = QGridLayout()
            team_grid.setSpacing(4)
            for idx, mon in enumerate(tr.get("team", [])[:6]):
                slot = QHBoxLayout()
                sp_img = QLabel()
                sp_img.setPixmap(self.pix.pokemon(mon["sprite_id"], 30))
                slot.addWidget(sp_img)
                mlbl = QLabel(f"{mon['name']} <span style='color:#94a3b8'>Lv.{mon.get('level', '?')}</span>")
                mlbl.setStyleSheet("font-size:11px;")
                slot.addWidget(mlbl, 1)
                wrap = QWidget()
                wrap.setLayout(slot)
                wrap.setStyleSheet("background:#0d1322; border-radius:6px; padding:2px;")
                team_grid.addWidget(wrap, idx // 2, idx % 2)
            cl.addLayout(team_grid)

            self.tr_grid.addWidget(card, shown // 3, shown % 3)
            shown += 1

    # ------------------------------------------------------------------
    # TAB 3: ITEMS (4-Column Flashy Cards + Has Obtain Info Filter)
    # ------------------------------------------------------------------
    def _build_items_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        ctrl = QHBoxLayout()
        self.item_search = QLineEdit()
        self.item_search.setPlaceholderText("Search item name or Poké Mart / Overworld location...")
        self.item_search.textChanged.connect(self._refresh_items_grid)
        ctrl.addWidget(self.item_search, 1)

        self.item_cat = QComboBox()
        cats = sorted({it["category"] for it in self.repo.items_catalog})
        self.item_cat.addItems(["All Categories"] + cats)
        self.item_cat.currentIndexChanged.connect(self._refresh_items_grid)
        ctrl.addWidget(self.item_cat)

        self.chk_has_obtain = QCheckBox("Has Obtain Info")
        self.chk_has_obtain.stateChanged.connect(self._refresh_items_grid)
        ctrl.addWidget(self.chk_has_obtain)

        self.lbl_item_count = QLabel("0 items")
        self.lbl_item_count.setStyleSheet("color:#94a3b8;")
        ctrl.addWidget(self.lbl_item_count)
        lay.addLayout(ctrl)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.item_grid_host = QWidget()
        self.item_grid = QGridLayout(self.item_grid_host)
        self.item_grid.setSpacing(10)
        scroll.setWidget(self.item_grid_host)
        lay.addWidget(scroll, 1)

        self._refresh_items_grid()
        return w

    def _refresh_items_grid(self) -> None:
        clear_layout(self.item_grid)
        q = self.item_search.text().strip().lower()
        cat = self.item_cat.currentText()
        only_obtain = self.chk_has_obtain.isChecked()

        matched = []
        for item in self.repo.items_catalog:
            if cat != "All Categories" and item["category"] != cat:
                continue
            if only_obtain and not item["obtain"]:
                continue
            obtain_blob = " ".join(item["obtain"]).lower()
            if q and q not in item["name"].lower() and q not in obtain_blob:
                continue
            matched.append(item)

        self.lbl_item_count.setText(f"{len(matched)} items")
        for idx, item in enumerate(matched[:160]):
            card = QFrame()
            card.setProperty("card", True)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(10, 10, 10, 10)
            cl.setSpacing(6)

            top = QHBoxLayout()
            pic = QLabel()
            pic.setPixmap(self.pix.item(item["sprite_id"], 32))
            top.addWidget(pic)
            meta = QVBoxLayout()
            meta.addWidget(QLabel(f"<b>{item['name']}</b>"))
            sub = QLabel(f"#{item['id']} · {item['category']}")
            sub.setStyleSheet("color:#94a3b8; font-size:11px;")
            meta.addWidget(sub)
            top.addLayout(meta, 1)
            cl.addLayout(top)

            if item["obtain"]:
                for src in item["obtain"][:4]:
                    sl = QLabel(f"• {src}")
                    sl.setWordWrap(True)
                    sl.setStyleSheet("color:#38bdf8; font-size:11px;")
                    cl.addWidget(sl)
            else:
                sl = QLabel("Standard Bag / Cheat Menu / Mart item")
                sl.setStyleSheet("color:#64748b; font-size:11px;")
                cl.addWidget(sl)
            cl.addStretch(1)

            self.item_grid.addWidget(card, idx // 4, idx % 4)

    # ------------------------------------------------------------------
    # TAB 4: MECHANICS (ROM-Decoded Cards & 3-Col Megas/Evos)
    # ------------------------------------------------------------------
    def _build_mechanics_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        sub_bar = QHBoxLayout()
        self.mech_stack = QStackedWidget()
        self._mech_btns: List[QPushButton] = []

        # Sub 0: Permanent Megas (99) 3-col Grid
        mega_scroll = QScrollArea()
        mega_scroll.setWidgetResizable(True)
        mg_host = QWidget()
        mg_grid = QGridLayout(mg_host)
        mg_grid.setSpacing(8)
        for idx, m in enumerate(self.repo.megas):
            nat = self.repo.by_species_id.get(m["base_species_id"], {}).get("national_dex_num", m["base_species_id"])
            sp_id = resolve_pokemon_sprite_id(m["species_id"], nat)
            card = QFrame()
            card.setProperty("card", True)
            hl = QHBoxLayout(card)
            pic = QLabel()
            pic.setPixmap(self.pix.pokemon(sp_id, 44))
            hl.addWidget(pic)
            vl = QVBoxLayout()
            vl.addWidget(QLabel(f"<b>{m['display_name']}</b>"))
            info = QLabel(f"Trial: {m['map_name']} ({m.get('region', 'Hoenn')})\nFlag 0x{m['flag_id']:X} · Base: {m['base_name']}")
            info.setStyleSheet("color:#94a3b8; font-size:11px;")
            vl.addWidget(info)
            hl.addLayout(vl, 1)
            mg_grid.addWidget(card, idx // 3, idx % 3)
        mega_scroll.setWidget(mg_host)
        self.mech_stack.addWidget(mega_scroll)

        # Sub 1: Concise ROM-Verified Mechanics (no Discord copy-paste)
        guide_scroll = QScrollArea()
        guide_scroll.setWidgetResizable(True)
        gw = QWidget()
        gl = QGridLayout(gw)
        gl.setSpacing(10)
        rom_mechanics = [
            ("Permanent Megas (ROM)", "99 Mega Evolutions stored in flags 0xCA7–0xD09. Defeating a Mega Trial trainer in the overworld unlocks permanent Mega Evolution in Artisan Cave without holding a Mega Stone."),
            ("Z-Moves & Dynamax (ROM)", "Z-Power Ring & Dynamax Band enable 1/battle Z-Moves (matching Z-Crystal) and 3-turn Dynamax / G-Max (Max Moves)."),
            ("Terastallization (ROM)", "Tera Orb + Tera Shards shift a Pokémon's battle type to its Tera Type with 1.5x/2.0x STAB boost."),
            ("Shiny & Radiant Odds (ROM)", "Very High: 1/128 (Radiant 1/256) · High: 1/512 (1/1024) · Normal: 1/2048 (1/4096) · Low: 1/8192 (1/16384) · Always: 1/1."),
            ("Save Structure (ROM)", "SaveBlock1 + 0x3EA (20-bit Eggs Hatched) · Flag 0x8C4 (League Cleared) · 45 PC Boxes × 30 slots (31-byte packed format)."),
            ("Legendary & Boss Flags (ROM)", "128 static/boss spawns tracked via SaveBlock1 object event flags; respawning/uncaught status read live from .sav."),
        ]
        for idx_m, (m_title, m_body) in enumerate(rom_mechanics):
            card = QFrame()
            card.setProperty("card", True)
            cl = QVBoxLayout(card)
            t_lbl = QLabel(f"<b>{m_title}</b>")
            t_lbl.setStyleSheet("color:#38bdf8; font-size:14px;")
            b_lbl = QLabel(m_body)
            b_lbl.setWordWrap(True)
            b_lbl.setStyleSheet("color:#cbd5e1;")
            cl.addWidget(t_lbl)
            cl.addWidget(b_lbl)
            gl.addWidget(card, idx_m // 2, idx_m % 2)
        gl.setRowStretch(3, 1)
        guide_scroll.setWidget(gw)
        self.mech_stack.addWidget(guide_scroll)

        # Sub 2: Special Evolutions (3-col Grid)
        evo_scroll = QScrollArea()
        evo_scroll.setWidgetResizable(True)
        ev_host = QWidget()
        ev_grid = QGridLayout(ev_host)
        ev_grid.setSpacing(8)
        ev_idx = 0
        for e in self.repo.evolutions:
            desc = e.get("method_desc", "")
            if desc.lower().startswith("level ") and desc[6:].strip().isdigit():
                continue
            sp_a = self.repo.by_species_id.get(e["pokemon_id"], {})
            sp_b = self.repo.by_species_id.get(e["target_id"], {})
            card = QFrame()
            card.setProperty("card", True)
            hl = QHBoxLayout(card)
            pic = QLabel()
            pic.setPixmap(self.pix.pokemon(resolve_pokemon_sprite_id(e["target_id"], sp_b.get("national_dex_num", 0)), 38))
            hl.addWidget(pic)
            vl = QVBoxLayout()
            vl.addWidget(QLabel(f"<b>{e.get('pokemon_name', sp_a.get('name', e['pokemon_id']))} → {e.get('target_name', sp_b.get('name', e['target_id']))}</b>"))
            dl = QLabel(desc)
            dl.setStyleSheet("color:#38bdf8; font-size:11px;")
            vl.addWidget(dl)
            hl.addLayout(vl, 1)
            ev_grid.addWidget(card, ev_idx // 3, ev_idx % 3)
            ev_idx += 1
        evo_scroll.setWidget(ev_host)
        self.mech_stack.addWidget(evo_scroll)

        for idx, title in enumerate(("Permanent Megas (99)", "ROM Mechanics & Modes", "Special Evolutions")):
            b = QPushButton(title)
            b.setProperty("active", idx == 0)
            b.clicked.connect(lambda _=False, i=idx: self._switch_mech(i))
            self._mech_btns.append(b)
            sub_bar.addWidget(b)
        sub_bar.addStretch(1)

        lay.addLayout(sub_bar)
        lay.addWidget(self.mech_stack, 1)
        return w

    def _switch_mech(self, idx: int) -> None:
        self.mech_stack.setCurrentIndex(idx)
        for i, b in enumerate(self._mech_btns):
            b.setProperty("active", i == idx)
            b.style().unpolish(b)
            b.style().polish(b)

    # ------------------------------------------------------------------
    # TAB 5: WORLD MAP (1:1 Stitched + Actual Sprite Pins)
    # ------------------------------------------------------------------
    def _build_map_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        ctrl = QHBoxLayout()
        self.map_search = QLineEdit()
        self.map_search.setPlaceholderText("Search map, legendary boss, or trainer...")
        self.map_search.textChanged.connect(self._rebuild_map_scene)
        ctrl.addWidget(self.map_search, 1)

        self.map_region = QComboBox()
        self.map_region.addItems(["Hoenn", "Kanto", "Johto", "Sevii Islands", "Dungeons", "All"])
        self.map_region.currentIndexChanged.connect(self._rebuild_map_scene)
        ctrl.addWidget(self.map_region)

        self.chk_bosses = QCheckBox("Boss / Legendary Sprites")
        self.chk_bosses.setChecked(True)
        self.chk_bosses.stateChanged.connect(self._rebuild_map_scene)
        ctrl.addWidget(self.chk_bosses)

        self.chk_trainers = QCheckBox("Trainer & Special Trainer Sprites")
        self.chk_trainers.setChecked(True)
        self.chk_trainers.stateChanged.connect(self._rebuild_map_scene)
        ctrl.addWidget(self.chk_trainers)
        lay.addLayout(ctrl)

        split = QSplitter(Qt.Horizontal)
        self.map_scene = QGraphicsScene()
        self.map_view = MapGraphicsView(self.map_scene)
        split.addWidget(self.map_view)

        self.map_info = QListWidget()
        self.map_info.addItem("Click any map tile to inspect Bosses & Trainers.")
        split.addWidget(self.map_info)
        split.setSizes([1020, 360])
        lay.addWidget(split, 1)

        self._rebuild_map_scene()
        return w

    def _stitch_maps(self, maps_subset: List[Dict[str, Any]], seeds: List[tuple[int, int]], skip_edges: Optional[set] = None) -> List[Dict[str, Any]]:
        """Stitch connected ROM maps at exact 1:1 tile offsets from connections_json."""
        by_id = {(m["map_group"], m["map_num"]): m for m in maps_subset}
        placed: List[Dict[str, Any]] = []
        visited: set = set()
        cursor_x = 0.0
        skipped = skip_edges or set()

        for seed in seeds:
            if seed in visited or seed not in by_id:
                continue
            comp_coords: Dict[tuple[int, int], tuple[float, float]] = {seed: (0.0, 0.0)}
            queue = [seed]
            while queue:
                cur_id = queue.pop(0)
                cur_m = by_id.get(cur_id)
                if not cur_m:
                    continue
                sx, sy = comp_coords[cur_id]
                sw, sh = cur_m["width"], cur_m["height"]
                for conn in json.loads(cur_m.get("connections_json") or "[]"):
                    nxt = (conn["group"], conn["num"])
                    if nxt in comp_coords or nxt not in by_id:
                        continue
                    if (cur_id, nxt) in skipped or (nxt, cur_id) in skipped:
                        continue
                    dst = by_id[nxt]
                    dw, dh = dst["width"], dst["height"]
                    d, off = conn["dir"], conn["offset"]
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
            max_cx = max(v[0] + by_id[k]["width"] for k, v in comp_coords.items())
            min_cy = min(v[1] for v in comp_coords.values())

            ordered_ids = sorted(comp_coords.keys(), key=lambda mid: (0 if mid == (0, 18) else 1, mid))
            for mid in ordered_ids:
                rx, ry = comp_coords[mid]
                visited.add(mid)
                mdata = dict(by_id[mid])
                mdata["ox"] = rx - min_cx + cursor_x
                mdata["oy"] = ry - min_cy
                placed.append(mdata)
            cursor_x += (max_cx - min_cx) + 12.0
        return placed

    def _rebuild_map_scene(self) -> None:
        TILE_PX = 16.0
        self.map_scene.clear()
        reg = self.map_region.currentText()
        q = self.map_search.text().strip().lower()

        subset = [
            m for m in self.repo.maps
            if (reg == "All" or (m["region"] or "Hoenn").lower() == reg.lower())
            and not self.pix.map_tile(m["map_group"], m["map_num"]).isNull()
        ]
        if reg == "Hoenn":
            stitched = self._stitch_maps(subset, [(0, 2)], skip_edges={((0, 18), (0, 10))})
        else:
            seeds = [(0, 2)] + [(m["map_group"], m["map_num"]) for m in subset]
            stitched = self._stitch_maps(subset, seeds, skip_edges={((0, 18), (0, 10))})

        placed: Dict[tuple[int, int], tuple[float, float, Dict[str, Any]]] = {}
        for m in stitched:
            pm = self.pix.map_tile(m["map_group"], m["map_num"])
            ox_px = m["ox"] * TILE_PX
            oy_px = m["oy"] * TILE_PX
            placed[(m["map_group"], m["map_num"])] = (ox_px, oy_px, m)

            pix_item = QGraphicsPixmapItem(pm)
            pix_item.setPos(ox_px, oy_px)
            self.map_scene.addItem(pix_item)

            match = bool(q and q in m["name"].lower())
            pen = QPen(QColor("#f59e0b" if match else "#334155"), 8.0 if match else 1.5)
            rect = ClickableRect(QRectF(ox_px, oy_px, pm.width(), pm.height()), m, self._on_map_clicked)
            rect.setPen(pen)
            self.map_scene.addItem(rect)

            if match or len(stitched) <= 60:
                lbl = QGraphicsSimpleTextItem(m["name"])
                lbl.setBrush(QBrush(QColor("#fde047" if match else "#f8fafc")))
                lbl.setFont(QFont("Inter", 20 if match else 14, QFont.Bold))
                lbl.setPos(ox_px + 8, oy_px + 8)
                self.map_scene.addItem(lbl)

        # Actual Pokemon ROM sprite pins for Bosses / Legendaries
        if self.chk_bosses.isChecked():
            for b in self.repo.boss_pokemon:
                hit = placed.get((b["map_group"], b["map_num"]))
                if not hit:
                    continue
                ox_px, oy_px, _m = hit
                if q and q not in b["species_name"].lower() and q not in b["map_name"].lower():
                    continue
                sp_id = resolve_pokemon_sprite_id(b["species_id"], b["species_id"])
                pm_pin = self.pix.pokemon(sp_id, 44)
                if pm_pin.isNull():
                    continue
                pin = QGraphicsPixmapItem(pm_pin)
                bx = ox_px + (b["x"] + 0.5) * TILE_PX - pm_pin.width() / 2
                by = oy_px + (b["y"] + 0.5) * TILE_PX - pm_pin.height() / 2
                pin.setPos(bx, by)
                pin.setToolTip(f"Boss: {b['species_name']} (Lv.{b['level']}) @ {b['map_name']} ({b['x']},{b['y']})")
                self.map_scene.addItem(pin)

        # Actual NPC / Lead Pokemon sprite pins for Trainers & Special Trainers
        if self.chk_trainers.isChecked():
            seen_coords: set = set()
            for tr in self.repo.special_trainers:
                mg, mn = tr.get("map_group", -1), tr.get("map_num", -1)
                hit = placed.get((mg, mn))
                if not hit:
                    continue
                tx, ty = int(tr.get("x", 0)), int(tr.get("y", 0))
                if (mg, mn, tx, ty) in seen_coords:
                    continue
                seen_coords.add((mg, mn, tx, ty))
                if q and q not in tr["name"].lower() and q not in tr["location"].lower():
                    continue
                pm_tr = self.pix.npc(tr.get("sprite", ""), 38)
                if pm_tr.isNull() and tr.get("team"):
                    pm_tr = self.pix.pokemon(tr["team"][0]["sprite_id"], 34)
                if pm_tr.isNull():
                    continue
                ox_px, oy_px, _m = hit
                pin = QGraphicsPixmapItem(pm_tr)
                px = ox_px + (tx + 0.5) * TILE_PX - pm_tr.width() / 2
                py = oy_px + (ty + 0.5) * TILE_PX - pm_tr.height() / 2
                pin.setPos(px, py)
                pin.setToolTip(f"Special Trainer: {tr['name']} · {tr['reward']} @ {tr['location']}")
                self.map_scene.addItem(pin)

            for tf in self.repo.trainers_full:
                if tf.get("is_special"):
                    continue
                mg, mn = int(tf.get("map_group") or -1), int(tf.get("map_num") or -1)
                hit = placed.get((mg, mn))
                if not hit:
                    continue
                tx, ty = int(tf.get("x") or 0), int(tf.get("y") or 0)
                if (mg, mn, tx, ty) in seen_coords or (tx == 0 and ty == 0):
                    continue
                seen_coords.add((mg, mn, tx, ty))
                nm = (tf.get("name") or "").strip()
                if q and q not in nm.lower() and q not in (tf.get("map_name") or "").lower():
                    continue
                gfx = int(tf.get("object_gfx_id") or -1)
                pm_tr = self.pix.npc(f"{gfx}.png" if gfx >= 0 else "", 28)
                if pm_tr.isNull():
                    continue
                ox_px, oy_px, _m = hit
                pin = QGraphicsPixmapItem(pm_tr)
                pin.setPos(ox_px + (tx + 0.5) * TILE_PX - pm_tr.width() / 2, oy_px + (ty + 0.5) * TILE_PX - pm_tr.height() / 2)
                pin.setToolTip(f"Trainer: {tf.get('class_name', '')} {nm} (Max Lv.{tf.get('level_max', '?')})")
                self.map_scene.addItem(pin)

    def _on_map_clicked(self, m: Dict[str, Any]) -> None:
        self.map_info.clear()
        self.map_info.addItem(f"{m['name']}  ({m['region'] or 'Hoenn'})")
        bosses = [b for b in self.repo.boss_pokemon if b["map_group"] == m["map_group"] and b["map_num"] == m["map_num"]]
        if bosses:
            self.map_info.addItem("--- Legendary / Boss Spawns ---")
            for b in bosses:
                it = QListWidgetItem(f"{b['species_name']} Lv.{b['level']} ({b['x']},{b['y']}) [{b['object_flag_id']}]")
                pm = self.pix.pokemon(resolve_pokemon_sprite_id(b["species_id"], b["species_id"]), 30)
                if not pm.isNull():
                    it.setIcon(QIcon(pm))
                self.map_info.addItem(it)
        tr_here = [t for t in self.repo.special_trainers if t.get("map_group") == m["map_group"] and t.get("map_num") == m["map_num"]]
        if tr_here:
            self.map_info.addItem("--- Special Trainers ---")
            for t in tr_here:
                it = QListWidgetItem(f"{t['name']} (Lv.{t.get('level_max', '?')}) · {t['reward']}")
                pm = self.pix.npc(t.get("sprite", ""), 30)
                if not pm.isNull():
                    it.setIcon(QIcon(pm))
                self.map_info.addItem(it)

    # ------------------------------------------------------------------
    # TAB 6: SAVE EDITOR (Party, Bag, PC Boxes, Trainer & Quick Actions)
    # ------------------------------------------------------------------
    def _build_save_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        top = QHBoxLayout()
        self.ed_name = QLineEdit()
        self.ed_name.setMaxLength(7)
        self.ed_money = QSpinBox()
        self.ed_money.setRange(0, 9999999)
        btn_tr = QPushButton("Save Trainer")
        btn_tr.setProperty("accent", True)
        btn_tr.clicked.connect(self._save_trainer)

        top.addWidget(QLabel("Player:"))
        top.addWidget(self.ed_name)
        top.addWidget(QLabel("Money:"))
        top.addWidget(self.ed_money)
        top.addWidget(btn_tr)

        for action, label in (
            ("heal_party", "Heal Party"),
            ("max_pp", "Max Party PP"),
            ("unlock_all_megas", "Unlock All 99 Megas"),
            ("complete_natdex", "Complete NatDex"),
        ):
            qb = QPushButton(label)
            qb.clicked.connect(lambda _=False, a=action, l=label: self._run_quick_action(a, l))
            top.addWidget(qb)
        lay.addLayout(top)

        self.save_sub_tabs = QTabWidget()

        # Sub 1: Party
        p_scroll = QScrollArea()
        p_scroll.setWidgetResizable(True)
        pw = QWidget()
        self.party_lay = QVBoxLayout(pw)
        self.party_lay.setAlignment(Qt.AlignTop)
        p_scroll.setWidget(pw)
        self.save_sub_tabs.addTab(p_scroll, "Party")

        # Sub 2: Bag
        bag_w = QWidget()
        bl = QVBoxLayout(bag_w)
        brow = QHBoxLayout()
        self.bag_combo = QComboBox()
        for it in self.repo.items:
            self.bag_combo.addItem(f"#{it['id']} {it['name']}", it["id"])
        self.bag_qty = QSpinBox()
        self.bag_qty.setRange(0, 9999)
        self.bag_qty.setValue(999)
        btn_bag = QPushButton("Set Item Qty")
        btn_bag.setProperty("accent", True)
        btn_bag.clicked.connect(self._save_bag_item)
        brow.addWidget(self.bag_combo, 1)
        brow.addWidget(self.bag_qty)
        brow.addWidget(btn_bag)
        bl.addLayout(brow)

        self.bag_list = QListWidget()
        self.bag_list.setViewMode(QListWidget.IconMode)
        self.bag_list.setResizeMode(QListWidget.Adjust)
        self.bag_list.setWrapping(True)
        self.bag_list.setIconSize(QSize(28, 28))
        self.bag_list.setGridSize(QSize(210, 56))
        bl.addWidget(self.bag_list, 1)
        self.save_sub_tabs.addTab(bag_w, "Bag")

        # Sub 3: PC Boxes
        box_w = QWidget()
        bxl = QVBoxLayout(box_w)
        self.box_list = QListWidget()
        self.box_list.setViewMode(QListWidget.IconMode)
        self.box_list.setResizeMode(QListWidget.Adjust)
        self.box_list.setWrapping(True)
        self.box_list.setIconSize(QSize(44, 44))
        self.box_list.setGridSize(QSize(150, 90))
        bxl.addWidget(self.box_list, 1)
        self.save_sub_tabs.addTab(box_w, "PC Boxes")

        lay.addWidget(self.save_sub_tabs, 1)
        return w

    def _refresh_save_views(self) -> None:
        sv = self.save_state
        self.ed_name.setText(sv.get("player_name", ""))
        self.ed_money.setValue(int(sv.get("money", 0)))

        clear_layout(self.party_lay)
        for m in sv.get("party", []):
            card = QFrame()
            card.setProperty("card", True)
            row = QHBoxLayout(card)
            pic = QLabel()
            pic.setPixmap(self.pix.pokemon(m["sprite_id"], 42))
            row.addWidget(pic)
            row.addWidget(QLabel(f"<b>Slot {m['slot']}: {m['name']}</b>"))
            lv = QSpinBox()
            lv.setRange(1, 100)
            lv.setValue(int(m["level"]))
            sh = QCheckBox("Shiny")
            sh.setChecked(bool(m.get("shiny")))
            rd = QCheckBox("Radiant")
            rd.setChecked(bool(m.get("radiant")))
            sb = QPushButton("Save")
            sb.setProperty("accent", True)
            sb.clicked.connect(
                lambda _=False, s=m["slot"], l=lv, c1=sh, c2=rd: self._save_party_slot(s, l.value(), c1.isChecked(), c2.isChecked())
            )
            for w in (lv, sh, rd, sb):
                row.addWidget(w)
            self.party_lay.addWidget(card)

        self.bag_list.clear()
        for b in sv.get("bag", []):
            it = QListWidgetItem(f"{b['name']} ×{b['qty']}")
            pm = self.pix.item(b.get("sprite_id", b["item_id"]), 28)
            if not pm.isNull():
                it.setIcon(QIcon(pm))
            self.bag_list.addItem(it)

        self.box_list.clear()
        for m in sv.get("boxes", []):
            lv_or_exp = f"Lv.{m['level']}" if "level" in m else f"Exp {m.get('exp', 0):,}"
            it = QListWidgetItem(f"{m['name']} ({lv_or_exp})\nBox {m['box']} · Slot {m['slot']}")
            it.setTextAlignment(Qt.AlignCenter)
            pm = self.pix.pokemon(m["sprite_id"], 42)
            if not pm.isNull():
                it.setIcon(QIcon(pm))
            self.box_list.addItem(it)

    def _save_trainer(self) -> None:
        ed = QuetzalSaveEditor(self.save_path, DB_PATH, DEFAULT_ROM_PATH)
        ed.set_trainer_name(self.ed_name.text())
        ed.set_money(self.ed_money.value())
        ed.save(create_backup=True)
        self.reload_save()
        QMessageBox.information(self, "Saved", "Trainer info saved (with .sav.bak backup).")

    def _save_party_slot(self, slot: int, level: int, shiny: bool, radiant: bool) -> None:
        ed = QuetzalSaveEditor(self.save_path, DB_PATH, DEFAULT_ROM_PATH)
        ed.update_party_pokemon(slot, level=level, shiny=shiny, radiant=radiant)
        ed.save(create_backup=True)
        self.reload_save()

    def _save_bag_item(self) -> None:
        item_id = int(self.bag_combo.currentData())
        qty = int(self.bag_qty.value())
        ed = QuetzalSaveEditor(self.save_path, DB_PATH, DEFAULT_ROM_PATH)
        ed.set_bag_item(item_id, qty)
        ed.save(create_backup=True)
        self.reload_save()

    def _run_quick_action(self, action: str, label: str) -> None:
        ed = QuetzalSaveEditor(self.save_path, DB_PATH, DEFAULT_ROM_PATH)
        getattr(ed, action)()
        ed.save(create_backup=True)
        self.reload_save()
        QMessageBox.information(self, "Action Complete", f"{label} applied (.sav.bak backup created).")


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(NEON_QSS)
    win = QuetzalAtlasWindow(DEFAULT_SAV_PATH)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
