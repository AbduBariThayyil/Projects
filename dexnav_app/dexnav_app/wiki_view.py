"""DexNav — Professional Pokédex-Style Quetzal Wiki (compiled English wiki_data.json)."""

import html
import json
import os
import re
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QSize, Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPen, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from ..dexnav_theme import PROJECT_DIR, get_sprite_pixmap, style_type_pill

WIKI_DATA_PATH = os.path.join(PROJECT_DIR, "wiki_data.json")

CATEGORY_ORDER = [
    "All",
    "Mechanics",
    "Game Modes",
    "Items",
    "Trainers",
    "Legendaries",
    "Megas",
]

CATEGORY_COLORS = {
    "Mechanics": "#8B5CF6",
    "Game Modes": "#3B82F6",
    "Items": "#14B8A6",
    "Trainers": "#6366F1",
    "Legendaries": "#F59E0B",
    "Megas": "#EC4899",
}


def _body_to_html(text: str) -> str:
    """Format clean English Wiki text into styled HTML."""
    out_lines: List[str] = []
    for raw in text.splitlines():
        s = raw.strip()
        esc = html.escape(s)
        if esc.startswith("- ") or esc.startswith("• ") or esc.startswith("* "):
            out_lines.append(f"<div style='margin-left:10px;margin-top:3px;'>• {esc[2:]}</div>")
        elif not esc:
            out_lines.append("<div style='height:5px;'></div>")
        else:
            out_lines.append(f"<div style='margin-top:3px;'>{esc}</div>")
    joined = "\n".join(out_lines)
    joined = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", joined)
    joined = re.sub(
        r"`([^`]+)`",
        r"<code style='background:#1F2433;padding:1px 4px;border-radius:3px;color:#34D399;'>\1</code>",
        joined,
    )
    return joined


class WikiListModel(QAbstractListModel):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._cards: List[Dict[str, Any]] = []

    def set_cards(self, cards: List[Dict[str, Any]]) -> None:
        self.beginResetModel()
        self._cards = cards
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._cards)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._cards)):
            return None
        if role == Qt.UserRole:
            return self._cards[index.row()]
        return None


class WikiCardDelegate(QStyledItemDelegate):
    """Pokédex-style card delegate with sprite, title, category pill, and preview."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._font_title = QFont("Inter", 11, QFont.Bold)
        self._fm_title = QFontMetrics(self._font_title)
        self._font_sub = QFont("Inter", 9)
        self._fm_sub = QFontMetrics(self._font_sub)
        self._font_pill = QFont("Inter", 8, QFont.Bold)
        self._fm_pill = QFontMetrics(self._font_pill)
        self._cat_colors = {k: QColor(v) for k, v in CATEGORY_COLORS.items()}
        self._default_cat = QColor("#64748B")

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(option.rect.width(), 58)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        d = index.data(Qt.UserRole)
        if not d:
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)

        is_sel = bool(option.state & QStyle.State_Selected)
        is_hov = bool(option.state & QStyle.State_MouseOver)
        bg = QColor("#F7B277") if is_sel else (QColor("#181C28") if is_hov else QColor("#12151E"))
        border = QColor("#F7B277") if is_sel else (QColor("#2D344A") if is_hov else QColor("#1F2433"))
        fg_title = QColor("#0B0D12") if is_sel else QColor("#F3F4F6")
        fg_sub = QColor("#374151") if is_sel else QColor("#9CA3AF")

        card_rect = option.rect.adjusted(4, 2, -4, -2)
        painter.setPen(QPen(border, 1))
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(card_rect, 7, 7)

        sp_id = d.get("sprite_id")
        nat = d.get("sprite_nat", 0)
        text_x = card_rect.left() + 10
        if sp_id:
            pm = get_sprite_pixmap(sp_id, nat, size=38)
            if pm is not None:
                sx = card_rect.left() + 8
                sy = card_rect.top() + (card_rect.height() - 38) // 2
                painter.drawPixmap(sx, sy, pm)
                text_x = sx + 44

        sec = d["section"]
        pill_txt = sec.upper()
        pill_w = self._fm_pill.horizontalAdvance(f"  {pill_txt}  ") + 6
        pill_rect = QRect(card_rect.right() - pill_w - 8, card_rect.top() + 7, pill_w, 18)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor("#0F131E") if is_sel else self._cat_colors.get(sec, self._default_cat)))
        painter.drawRoundedRect(pill_rect, 4, 4)
        painter.setFont(self._font_pill)
        painter.setPen(QPen(QColor("#F7B277") if is_sel else QColor("#FFFFFF")))
        painter.drawText(pill_rect, Qt.AlignCenter, pill_txt)

        title_w = pill_rect.left() - text_x - 8
        painter.setFont(self._font_title)
        painter.setPen(QPen(fg_title))
        elided_title = self._fm_title.elidedText(d["title"], Qt.ElideRight, max(40, title_w))
        painter.drawText(QRect(text_x, card_rect.top() + 5, title_w, 22), Qt.AlignLeft | Qt.AlignVCenter, elided_title)

        sub_w = card_rect.right() - text_x - 10
        painter.setFont(self._font_sub)
        painter.setPen(QPen(fg_sub))
        elided_sub = self._fm_sub.elidedText(d.get("preview", ""), Qt.ElideRight, max(40, sub_w))
        painter.drawText(QRect(text_x, card_rect.top() + 29, sub_w, 18), Qt.AlignLeft | Qt.AlignVCenter, elided_sub)

        painter.restore()


class WikiView(QWidget):
    """Professional Pokédex-style Quetzal Wiki."""

    def __init__(self, data_path: str = WIKI_DATA_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.data_path = data_path
        self.articles: List[Dict[str, Any]] = []
        self.filtered_articles: List[Dict[str, Any]] = []
        self._net = QNetworkAccessManager(self)
        self._img_cache: Dict[str, QPixmap] = {}
        self._build_ui()
        self.reload_wiki()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)

        # ---- Left Pane ----
        left = QFrame()
        left.setObjectName("PanelCard")
        left.setMinimumWidth(340)
        left.setMaximumWidth(460)
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search Mechanics, Modes, Items, Trainers, Legends...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filter)
        top_row.addWidget(self.search_input, 1)

        refresh_btn = QPushButton("↻")
        refresh_btn.setToolTip("Rebuild & reload Wiki data")
        refresh_btn.setFixedWidth(34)
        refresh_btn.clicked.connect(self._rebuild_and_reload)
        top_row.addWidget(refresh_btn)
        l_lay.addLayout(top_row)

        self.cat_combo = QComboBox()
        self.cat_combo.currentIndexChanged.connect(self._apply_filter)
        l_lay.addWidget(self.cat_combo)

        self.count_lbl = QLabel("0 Wiki cards")
        self.count_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        l_lay.addWidget(self.count_lbl)

        self.list_model = WikiListModel(self)
        self.list_view = QListView()
        self.list_view.setModel(self.list_model)
        self.list_view.setItemDelegate(WikiCardDelegate(self.list_view))
        self.list_view.setUniformItemSizes(True)
        self.list_view.setSpacing(2)
        self.list_view.selectionModel().currentChanged.connect(self._on_selected)
        l_lay.addWidget(self.list_view, 1)

        splitter.addWidget(left)

        # ---- Right Pane ----
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.NoFrame)

        right_container = QWidget()
        self.detail_lay = QVBoxLayout(right_container)
        self.detail_lay.setContentsMargins(6, 0, 6, 12)
        self.detail_lay.setSpacing(10)

        self.header_card = QFrame()
        self.header_card.setObjectName("PanelCard")
        h_outer = QHBoxLayout(self.header_card)
        h_outer.setContentsMargins(16, 14, 16, 14)
        h_outer.setSpacing(14)

        self.hdr_sprite = QLabel()
        self.hdr_sprite.setFixedSize(64, 64)
        self.hdr_sprite.setAlignment(Qt.AlignCenter)
        self.hdr_sprite.setStyleSheet("background-color: #0D1017; border: 1px solid #262C3E; border-radius: 10px;")
        self.hdr_sprite.hide()
        h_outer.addWidget(self.hdr_sprite)

        h_col = QVBoxLayout()
        h_col.setSpacing(5)
        hdr_top = QHBoxLayout()
        self.title_lbl = QLabel("Quetzal Wiki")
        self.title_lbl.setStyleSheet("font-size: 20px; font-weight: 800; color: #F9FAFB;")
        self.cat_pill = QLabel("WIKI")
        self.cat_pill.setFixedHeight(22)
        hdr_top.addWidget(self.title_lbl, 1)
        hdr_top.addWidget(self.cat_pill)
        h_col.addLayout(hdr_top)

        self.meta_lbl = QLabel("")
        self.meta_lbl.setStyleSheet("font-size: 12px; color: #94a3b8;")
        h_col.addWidget(self.meta_lbl)
        h_outer.addLayout(h_col, 1)
        self.detail_lay.addWidget(self.header_card)

        self.cards_container = QVBoxLayout()
        self.cards_container.setSpacing(8)
        self.detail_lay.addLayout(self.cards_container)
        self.detail_lay.addStretch(1)

        right_scroll.setWidget(right_container)
        splitter.addWidget(right_scroll)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

    def _rebuild_and_reload(self) -> None:
        try:
            from ..build_wiki_data import build
            build()
        except Exception:
            pass
        self.reload_wiki()

    def reload_wiki(self) -> None:
        if not os.path.exists(self.data_path):
            self._rebuild_and_reload()
            return
        with open(self.data_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.articles = data.get("cards", [])

        counts: Dict[str, int] = {}
        for a in self.articles:
            counts[a["section"]] = counts.get(a["section"], 0) + 1

        prev = self.cat_combo.currentData()
        self.cat_combo.blockSignals(True)
        self.cat_combo.clear()
        self.cat_combo.addItem(f"All Categories ({len(self.articles)})", "All")
        for cat in CATEGORY_ORDER[1:]:
            if counts.get(cat, 0) > 0:
                self.cat_combo.addItem(f"{cat} ({counts[cat]})", cat)
        if prev is not None:
            idx = self.cat_combo.findData(prev)
            if idx >= 0:
                self.cat_combo.setCurrentIndex(idx)
        self.cat_combo.blockSignals(False)
        self._apply_filter()

    def _apply_filter(self) -> None:
        q = self.search_input.text().strip().lower()
        sec = self.cat_combo.currentData() or "All"
        filtered = [
            a for a in self.articles
            if (sec == "All" or a["section"] == sec) and (not q or q in a.get("search_blob", ""))
        ]
        self.filtered_articles = filtered
        self.count_lbl.setText(f"Showing {len(filtered)} of {len(self.articles)} Wiki cards")
        self.list_model.set_cards(filtered)
        if filtered:
            self.list_view.setCurrentIndex(self.list_model.index(0, 0))
        else:
            self._show_empty()

    def _clear_cards(self) -> None:
        while self.cards_container.count():
            it = self.cards_container.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _show_empty(self) -> None:
        self.hdr_sprite.hide()
        self.title_lbl.setText("No matching Wiki cards")
        self.cat_pill.setText("EMPTY")
        self.cat_pill.setStyleSheet(
            "background-color: #1F2433; color: #9CA3AF; border-radius: 4px; padding: 2px 8px; font-size: 10px; font-weight: 700;"
        )
        self.meta_lbl.setText("Try another category or search term.")
        self._clear_cards()

    def _add_panel_card(
        self,
        title: str,
        html_body: str,
        title_color: str = "#F7B277",
        accent_color: str = "#1F2433",
        images: Optional[List[str]] = None,
    ) -> None:
        card = QFrame()
        card.setObjectName("PanelCard")
        card.setStyleSheet(
            f"QFrame#PanelCard {{ background-color: #12151E; border: 1px solid #1F2433; "
            f"border-left: 3px solid {accent_color}; border-radius: 9px; }}"
        )
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(14, 12, 14, 12)
        c_lay.setSpacing(8)
        if title:
            t_lbl = QLabel(title)
            t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {title_color}; border: none;")
            c_lay.addWidget(t_lbl)
        if html_body.strip():
            lbl = QLabel(html_body)
            lbl.setWordWrap(True)
            lbl.setOpenExternalLinks(True)
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
            lbl.setStyleSheet("color: #E5E7EB; font-size: 12px; border: none;")
            c_lay.addWidget(lbl)
        for url in (images or []):
            img_lbl = QLabel("Loading preview...")
            img_lbl.setStyleSheet("color: #64748B; font-size: 11px; border: none;")
            c_lay.addWidget(img_lbl)
            self._load_remote_image(url, img_lbl)
        self.cards_container.addWidget(card)

    def _load_remote_image(self, url: str, target_lbl: QLabel) -> None:
        if url in self._img_cache:
            pm = self._img_cache[url]
            if not pm.isNull():
                target_lbl.setPixmap(pm)
            return
        reply = self._net.get(QNetworkRequest(QUrl(url)))

        def _done():
            if reply.error() == QNetworkReply.NoError:
                raw = QPixmap()
                raw.loadFromData(reply.readAll())
                if not raw.isNull():
                    scaled = raw.scaledToWidth(min(540, raw.width()), Qt.SmoothTransformation)
                    self._img_cache[url] = scaled
                    try:
                        target_lbl.setPixmap(scaled)
                    except RuntimeError:
                        pass
            reply.deleteLater()

        reply.finished.connect(_done)

    def _on_selected(self, current: QModelIndex, _prev: QModelIndex) -> None:
        if not current.isValid() or not (0 <= current.row() < len(self.filtered_articles)):
            return
        art = self.filtered_articles[current.row()]
        self.title_lbl.setText(art["title"])
        sec = art["section"]
        color = CATEGORY_COLORS.get(sec, "#64748B")
        self.cat_pill.setText(sec.upper())
        self.cat_pill.setStyleSheet(
            f"background-color: {color}; color: #FFFFFF; border-radius: 4px; padding: 2px 9px; font-size: 10px; font-weight: 700;"
        )
        self.header_card.setStyleSheet(
            f"QFrame#PanelCard {{ background-color: #131722; border: 1px solid #262C3E; border-left: 4px solid {color}; border-radius: 10px; }}"
        )
        self.meta_lbl.setText(f"{sec}  ·  {art.get('subtitle', '')}")

        sp_id = art.get("sprite_id")
        if sp_id:
            pm = get_sprite_pixmap(sp_id, art.get("sprite_nat", 0), size=56)
            if pm is not None:
                self.hdr_sprite.setPixmap(pm)
                self.hdr_sprite.show()
            else:
                self.hdr_sprite.hide()
        else:
            self.hdr_sprite.hide()

        self._clear_cards()

        # Structured Trainer View
        tr = art.get("trainer")
        if tr:
            if tr.get("location") or tr.get("reward"):
                parts = []
                if tr.get("location"):
                    parts.append(f"<span style='color:#38BDF8;'><b>Location:</b> {html.escape(tr['location'])}</span>")
                if tr.get("reward"):
                    parts.append(f"<span style='color:#34D399;'><b>Reward:</b> {html.escape(tr['reward'])}</span>")
                self._add_panel_card("Battle Info", "<br>".join(parts), title_color="#38BDF8", accent_color="#38BDF8")

            team = tr.get("team") or []
            if team:
                team_card = QFrame()
                team_card.setObjectName("PanelCard")
                team_card.setStyleSheet(
                    "QFrame#PanelCard { background-color: #12151E; border: 1px solid #1F2433; border-left: 3px solid #6366F1; border-radius: 9px; }"
                )
                tc_lay = QVBoxLayout(team_card)
                tc_lay.setContentsMargins(14, 12, 14, 12)
                tc_lay.setSpacing(8)
                t_hdr = QLabel(f"Team ({len(team)} Pokémon)")
                t_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #F7B277; border: none;")
                tc_lay.addWidget(t_hdr)

                grid = QGridLayout()
                grid.setSpacing(8)
                for idx, mon in enumerate(team):
                    cell = QFrame()
                    cell.setStyleSheet("background-color: #0D1017; border: 1px solid #1F2433; border-radius: 8px;")
                    cl = QHBoxLayout(cell)
                    cl.setContentsMargins(8, 6, 8, 6)
                    cl.setSpacing(8)
                    sp_lbl = QLabel()
                    sp_lbl.setFixedSize(40, 40)
                    sp_lbl.setAlignment(Qt.AlignCenter)
                    pm = get_sprite_pixmap(mon["id"], mon["national_dex_num"], size=38)
                    if pm is not None:
                        sp_lbl.setPixmap(pm)
                    cl.addWidget(sp_lbl)

                    col = QVBoxLayout()
                    col.setSpacing(3)
                    nm_lbl = QLabel(mon["name"])
                    nm_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #F9FAFB; border: none;")
                    col.addWidget(nm_lbl)
                    t_row = QHBoxLayout()
                    t_row.setSpacing(4)
                    p1 = QLabel()
                    style_type_pill(p1, mon["type1"])
                    t_row.addWidget(p1)
                    if mon["type2"] and mon["type2"] != mon["type1"] and mon["type2"] != "None":
                        p2 = QLabel()
                        style_type_pill(p2, mon["type2"])
                        t_row.addWidget(p2)
                    t_row.addStretch(1)
                    col.addLayout(t_row)
                    cl.addLayout(col, 1)
                    grid.addWidget(cell, idx // 2, idx % 2)
                tc_lay.addLayout(grid)
                self.cards_container.addWidget(team_card)

            if tr.get("images"):
                self._add_panel_card("Battle Preview", "", title_color="#38BDF8", accent_color="#38BDF8", images=tr["images"])
            for note in tr.get("notes", []):
                self._add_panel_card("Notes", _body_to_html(note), title_color="#94A3B8", accent_color="#64748B")
            return

        # Structured Sections (Mechanics, Game Modes, Items, Legendaries, Megas)
        for sec_item in art.get("sections", []):
            accent = sec_item.get("accent") or color
            self._add_panel_card(
                sec_item.get("heading", ""),
                _body_to_html(sec_item.get("body", "")),
                title_color=accent if accent != "#1F2433" else "#F7B277",
                accent_color=accent,
                images=sec_item.get("images"),
            )
