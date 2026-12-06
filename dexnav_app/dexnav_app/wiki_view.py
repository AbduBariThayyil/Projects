"""DexNav — Modern Card-Based Quetzal Wiki (Pokédex-style menus & PanelCards)."""

import glob
import html
import json
import os
import re
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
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

from ..dexnav_theme import PROJECT_DIR

WIKI_RAW_DIR = os.path.join(PROJECT_DIR, "discord_wiki_raw")

CATEGORY_ORDER = [
    "All",
    "Mechanics",
    "Game Modes",
    "Cheat Menu",
    "Extra Info",
    "Guides",
    "Legendaries",
    "Megas",
    "Trainers",
    "Wild Pokémon",
]

CATEGORY_COLORS = {
    "Mechanics": "#8B5CF6",
    "Game Modes": "#3B82F6",
    "Cheat Menu": "#EF4444",
    "Extra Info": "#06B6D4",
    "Guides": "#10B981",
    "Legendaries": "#F59E0B",
    "Megas": "#EC4899",
    "Trainers": "#6366F1",
    "Wild Pokémon": "#22C55E",
    "Updates": "#64748B",
}

_TITLE_TRANSLATIONS = {
    "mega evolución": "Mega Evolution",
    "mega evolucion": "Mega Evolution",
    "movimientos z": "Z-Moves",
    "dinamax/g-max": "Dynamax / Gigantamax",
    "teracristalizacion": "Terastallization",
    "teracristalización": "Terastallization",
    "mecanicas de quetzal": "Quetzal Mechanics",
    "mecánicas de quetzal": "Quetzal Mechanics",
    "modo random": "Randomizer Mode",
    "modo normal": "Normal Mode",
    "nuzlocke": "Nuzlocke Mode",
    "modo trucos": "Cheat Mode",
    "modo variedad": "Variety Mode",
    "modo espejo": "Mirror Mode",
    "randomlocke": "Randomlocke Mode",
    "monotype": "Monotype Mode",
    "randomtype": "Randomtype Mode",
    "shinylocke": "Shinylocke Mode",
    "radiantlocke": "Radiantlocke Mode",
    "glasslocke": "Glasslocke Mode",
}

_SPANISH_PREFIXES = (
    "en este apartado",
    "en este canal",
    "en esta sección",
    "nesta secção",
    "neste canal",
    "a continuación",
    "aqui podras",
    "aquí podrás",
)


def _strip_emojis_and_md(text: str) -> str:
    text = re.sub(r"<a?:([a-zA-Z0-9_]+):\d+>", "", text)
    text = re.sub(r":[a-zA-Z0-9_]+:", "", text)
    text = re.sub(r"[#*`_~]+", "", text)
    # Remove decorative leading/trailing symbols
    text = re.sub(r"^[\W_]+|[\W_]+$", "", text.strip())
    return re.sub(r"\s+", " ", text).strip()


def _translate_title(raw: str) -> str:
    cleaned = _strip_emojis_and_md(raw)
    if not cleaned:
        return raw.strip()
    low = cleaned.lower()
    for es, en in _TITLE_TRANSLATIONS.items():
        if es in low:
            return en
    return cleaned


def _classify_category(cat_name: str, ch_name: str) -> str:
    low_cat = (cat_name or "").lower()
    low_ch = (ch_name or "").lower()
    if "entrenadores" in low_cat or "entrenadores" in low_ch:
        return "Trainers"
    if "legends-" in low_cat or "legends-" in low_ch:
        return "Legendaries"
    if "megas-" in low_cat or "megas-" in low_ch:
        return "Megas"
    if "mecanicas" in low_ch:
        return "Mechanics"
    if "game-modes" in low_ch:
        return "Game Modes"
    if "menú-cheat" in low_ch or "menu-cheat" in low_ch:
        return "Cheat Menu"
    if "wild-pokemon" in low_ch:
        return "Wild Pokémon"
    if "info-extra" in low_ch:
        return "Extra Info"
    if "guia-" in low_ch:
        return "Guides"
    if "update" in low_ch or "regalos" in low_ch:
        return "Updates"
    return "Extra Info"


def _clean_block_html(text: str) -> str:
    """Format Discord message text cleanly, preferring English paragraphs when multilingual."""
    text = re.sub(r"<a?:([a-zA-Z0-9_]+):\d+>", "", text)
    text = re.sub(r":[a-zA-Z0-9_]+:", "", text)
    raw_lines = [ln.strip() for ln in text.splitlines()]
    # Filter out pure Portuguese/Spanish intro duplicates if English exists
    has_english = any(
        w in text.lower() for w in ("in this section", "on this channel", "requirements", "location", "catch", "mode")
    )
    filtered_lines: List[str] = []
    for ln in raw_lines:
        low = re.sub(r"^[^a-zA-Z]+", "", ln).lower()
        if has_english and any(low.startswith(p) for p in _SPANISH_PREFIXES):
            continue
        filtered_lines.append(ln)

    out_lines: List[str] = []
    for ln in filtered_lines:
        esc = html.escape(ln)
        if esc.startswith("### "):
            out_lines.append(f"<div style='color:#38BDF8;font-weight:700;margin-top:8px;'>{esc[4:]}</div>")
        elif esc.startswith("## "):
            out_lines.append(f"<div style='color:#F7B277;font-weight:700;font-size:14px;margin-top:10px;'>{esc[3:]}</div>")
        elif esc.startswith("# "):
            # Skip redundant title line
            continue
        elif esc.startswith("- ") or esc.startswith("* "):
            out_lines.append(f"<div style='margin-left:10px;margin-top:2px;'>• {esc[2:]}</div>")
        elif not esc:
            out_lines.append("<div style='height:5px;'></div>")
        else:
            out_lines.append(f"<div style='margin-top:2px;'>{esc}</div>")

    joined = "\n".join(out_lines)
    joined = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", joined)
    joined = re.sub(
        r"`([^`]+)`",
        r"<code style='background:#1F2433;padding:1px 4px;border-radius:3px;color:#34D399;'>\1</code>",
        joined,
    )
    return joined


def _parse_wiki_cards(raw_dir: str) -> List[Dict[str, Any]]:
    """Parse Discord JSON exports into individual topic cards (like Pokédex entries)."""
    cards: List[Dict[str, Any]] = []
    if not os.path.isdir(raw_dir):
        return cards

    for path in sorted(glob.glob(os.path.join(raw_dir, "*.json"))):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue

        ch = data.get("channel") or {}
        msgs = data.get("messages") or []
        if not msgs:
            continue

        ch_name = ch.get("name") or os.path.basename(path)
        cat_name = ch.get("category") or ""
        section = _classify_category(cat_name, ch_name)

        # Split multi-topic channels (Mechanics, Game Modes, Cheat Menu, Extra Info) by `# ` headings
        if section in ("Mechanics", "Game Modes", "Cheat Menu", "Extra Info") and not ch_name.startswith("『📖』entrenadores"):
            current_card: Optional[Dict[str, Any]] = None
            for m in msgs:
                content = (m.get("content") or "").strip()
                first_line = content.splitlines()[0].strip() if content else ""
                is_heading = first_line.startswith("# ") and len(content.splitlines()) >= 1
                # Skip banner / intro-only messages
                low_first = first_line.lower()
                if is_heading and any(skip in low_first for skip in ("mecanicas🔴", "modos de juego🔴", "información", "informacion")):
                    continue
                if is_heading:
                    if current_card is not None:
                        cards.append(current_card)
                    title = _translate_title(first_line)
                    current_card = {
                        "title": title,
                        "section": section,
                        "subtitle": ch_name,
                        "messages": [m],
                    }
                elif current_card is not None:
                    current_card["messages"].append(m)
            if current_card is not None:
                cards.append(current_card)
            # Fallback if channel had no `# ` subheadings (e.g. Cheat Menu / Extra Info)
            if not any(c["subtitle"] == ch_name for c in cards):
                cards.append({
                    "title": _translate_title(ch_name),
                    "section": section,
                    "subtitle": f"{len(msgs)} entries",
                    "messages": msgs,
                })
        else:
            # Forum threads (Trainers, Legendaries, Megas) & Guides are 1 card per thread/channel
            cards.append({
                "title": _translate_title(ch_name),
                "section": section,
                "subtitle": f"{len(msgs)} post{'s' if len(msgs) != 1 else ''}",
                "messages": msgs,
            })

    # Build search blob & concise preview for each card
    for c in cards:
        parts = [c["title"], c["section"]]
        preview = ""
        for m in c["messages"]:
            txt = (m.get("content") or "").strip()
            if txt:
                parts.append(txt)
                if not preview:
                    for ln in txt.splitlines():
                        clean_ln = _strip_emojis_and_md(ln)
                        if clean_ln and clean_ln.lower() != c["title"].lower():
                            preview = clean_ln[:90]
                            break
            for emb in m.get("embeds") or []:
                if emb.get("title"):
                    parts.append(emb["title"])
                if emb.get("description"):
                    parts.append(emb["description"])
        c["preview"] = preview or c["subtitle"]
        c["search_blob"] = "\n".join(parts).lower()

    prio = {cat: idx for idx, cat in enumerate(CATEGORY_ORDER)}
    cards.sort(key=lambda c: (prio.get(c["section"], 99), c["title"].lower()))
    return cards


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
    """Pokédex-style card delegate for Wiki topics."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._font_title = QFont("Inter", 11, QFont.Bold)
        self._font_sub = QFont("Inter", 9)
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

        # Category pill (top-right)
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

        # Title (top-left)
        text_x = card_rect.left() + 10
        title_w = pill_rect.left() - text_x - 8
        painter.setFont(self._font_title)
        painter.setPen(QPen(fg_title))
        elided_title = QFontMetrics(self._font_title).elidedText(d["title"], Qt.ElideRight, max(40, title_w))
        painter.drawText(QRect(text_x, card_rect.top() + 5, title_w, 22), Qt.AlignLeft | Qt.AlignVCenter, elided_title)

        # Subtitle / preview (bottom)
        sub_w = card_rect.width() - 20
        painter.setFont(self._font_sub)
        painter.setPen(QPen(fg_sub))
        elided_sub = QFontMetrics(self._font_sub).elidedText(d["preview"], Qt.ElideRight, max(40, sub_w))
        painter.drawText(QRect(text_x, card_rect.top() + 29, sub_w, 18), Qt.AlignLeft | Qt.AlignVCenter, elided_sub)

        painter.restore()


class WikiView(QWidget):
    """Pokédex-style Wiki browser with category menus, topic cards, and structured detail cards."""

    def __init__(self, raw_dir: str = WIKI_RAW_DIR, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.raw_dir = raw_dir
        self.articles: List[Dict[str, Any]] = []
        self.filtered_articles: List[Dict[str, Any]] = []
        self.active_category: str = "All"
        self.cat_buttons: Dict[str, QPushButton] = {}
        self._build_ui()
        self.reload_wiki()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)

        # ---- Left Pane: Search + Category Menu Pills + Card List ----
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
        self.search_input.setPlaceholderText("Search Mechanics, Modes, Cheats, Legends...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filter)
        top_row.addWidget(self.search_input, 1)

        refresh_btn = QPushButton("↻")
        refresh_btn.setToolTip("Reload newly exported Discord data")
        refresh_btn.setFixedWidth(34)
        refresh_btn.clicked.connect(self.reload_wiki)
        top_row.addWidget(refresh_btn)
        l_lay.addLayout(top_row)

        # Category Menu Buttons (2 rows of clean pills, just like Pokédex filters)
        for row_cats in (
            ["All", "Mechanics", "Game Modes", "Cheat Menu", "Extra Info"],
            ["Guides", "Legendaries", "Megas", "Trainers", "Wild Pokémon"],
        ):
            r_lay = QHBoxLayout()
            r_lay.setSpacing(4)
            for cat in row_cats:
                btn = QPushButton(cat)
                btn.setCheckable(True)
                btn.setChecked(cat == self.active_category)
                btn.setStyleSheet("padding: 4px 6px; font-size: 10px;")
                btn.clicked.connect(lambda _c, k=cat: self.set_category(k))
                self.cat_buttons[cat] = btn
                r_lay.addWidget(btn)
            l_lay.addLayout(r_lay)

        self.count_lbl = QLabel("0 topics")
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

        # ---- Right Pane: Header Card + Structured Section Cards ----
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.NoFrame)

        right_container = QWidget()
        self.detail_lay = QVBoxLayout(right_container)
        self.detail_lay.setContentsMargins(6, 0, 6, 12)
        self.detail_lay.setSpacing(10)

        self.header_card = QFrame()
        self.header_card.setObjectName("PanelCard")
        h_lay = QVBoxLayout(self.header_card)
        h_lay.setContentsMargins(16, 14, 16, 14)
        h_lay.setSpacing(6)
        hdr_top = QHBoxLayout()
        self.title_lbl = QLabel("Quetzal Wiki")
        self.title_lbl.setStyleSheet("font-size: 20px; font-weight: 800; color: #F9FAFB;")
        self.cat_pill = QLabel("WIKI")
        self.cat_pill.setFixedHeight(22)
        hdr_top.addWidget(self.title_lbl, 1)
        hdr_top.addWidget(self.cat_pill)
        h_lay.addLayout(hdr_top)
        self.meta_lbl = QLabel("")
        self.meta_lbl.setStyleSheet("font-size: 12px; color: #94a3b8;")
        h_lay.addWidget(self.meta_lbl)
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

    def set_category(self, category: str) -> None:
        self.active_category = category
        for cat, btn in self.cat_buttons.items():
            btn.setChecked(cat == category)
        self._apply_filter()

    def reload_wiki(self) -> None:
        self.articles = _parse_wiki_cards(self.raw_dir)
        counts: Dict[str, int] = {}
        for a in self.articles:
            counts[a["section"]] = counts.get(a["section"], 0) + 1
        for cat, btn in self.cat_buttons.items():
            n = len(self.articles) if cat == "All" else counts.get(cat, 0)
            short = "Wild" if cat == "Wild Pokémon" else cat
            btn.setText(f"{short} ({n})")
        self._apply_filter()

    def _apply_filter(self) -> None:
        q = self.search_input.text().strip().lower()
        filtered = []
        for a in self.articles:
            if self.active_category != "All" and a["section"] != self.active_category:
                continue
            if q and q not in a["search_blob"]:
                continue
            filtered.append(a)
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
        self.title_lbl.setText("No matching Wiki cards")
        self.cat_pill.setText("EMPTY")
        self.cat_pill.setStyleSheet(
            "background-color: #1F2433; color: #9CA3AF; border-radius: 4px; padding: 2px 8px; font-size: 10px; font-weight: 700;"
        )
        self.meta_lbl.setText("Try another category or click ↻ once more Discord channels finish exporting.")
        self._clear_cards()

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
        self.meta_lbl.setText(f"{sec}  ·  {len(art['messages'])} section{'s' if len(art['messages']) != 1 else ''}")

        self._clear_cards()
        for m in art["messages"]:
            parts: List[str] = []
            content = (m.get("content") or "").strip()
            if content:
                cleaned_html = _clean_block_html(content)
                if cleaned_html.strip():
                    parts.append(cleaned_html)
            for emb in m.get("embeds") or []:
                etitle = emb.get("title") or ""
                edesc = emb.get("description") or ""
                if etitle or edesc:
                    parts.append(
                        f"<div style='border-left:3px solid #F7B277;padding-left:10px;margin:4px 0;'>"
                        f"<b style='color:#F7B277;'>{html.escape(etitle)}</b>"
                        f"{_clean_block_html(edesc)}"
                        f"</div>"
                    )
            for att in m.get("attachments") or []:
                url = att.get("url") or ""
                fname = att.get("fileName") or "image"
                if url:
                    parts.append(
                        f"<div style='margin-top:4px;font-size:11px;'>"
                        f"📎 <a href='{html.escape(url)}' style='color:#38BDF8;'>{html.escape(fname)}</a>"
                        f"</div>"
                    )
            if not parts:
                continue
            card = QFrame()
            card.setObjectName("PanelCard")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(14, 12, 14, 12)
            lbl = QLabel("".join(parts))
            lbl.setWordWrap(True)
            lbl.setOpenExternalLinks(True)
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
            lbl.setStyleSheet("color: #E5E7EB; font-size: 12px;")
            c_lay.addWidget(lbl)
            self.cards_container.addWidget(card)
