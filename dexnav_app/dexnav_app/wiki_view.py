"""DexNav — Professional Pokédex-Style Quetzal Wiki (Mechanics, Items, Trainers, Legendaries, Megas)."""

import glob
import html
import json
import os
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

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

from ..dexnav_theme import DB_PATH, PROJECT_DIR, get_sprite_pixmap, style_type_pill

WIKI_RAW_DIR = os.path.join(PROJECT_DIR, "discord_wiki_raw")

CATEGORY_ORDER = [
    "All",
    "Mechanics",
    "Game Modes",
    "Items",
    "Trainers",
    "Legendaries",
    "Megas",
    "Cheat Menu",
    "Extra Info",
    "Guides",
    "Wild Pokémon",
    "Updates",
]

CATEGORY_COLORS = {
    "Mechanics": "#8B5CF6",
    "Game Modes": "#3B82F6",
    "Items": "#14B8A6",
    "Trainers": "#6366F1",
    "Legendaries": "#F59E0B",
    "Megas": "#EC4899",
    "Cheat Menu": "#EF4444",
    "Extra Info": "#06B6D4",
    "Guides": "#10B981",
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

_ES_TO_EN_PHRASES = [
    (r"\bRecompensa\s*:", "Reward:"),
    (r"\bLocalizaci[oó]n\s*:", "Location:"),
    (r"\bUbicaci[oó]n\s*:", "Location:"),
    (r"\bEquipo\s*:", "Team:"),
    (r"\bRequisitos\s*:", "Requirements:"),
    (r"\bTeselia\b", "Unova"),
    (r"\bEn\s+([A-Z])", r"In \1"),
    (r"\bCambio su recompensa en la\b", "Reward updated in"),
    (r"\bCambió su recompensa en la\b", "Reward updated in"),
    (r"\bActualizaci[oó]n\b", "Update"),
]

_SPANISH_PREFIXES = (
    "en este apartado",
    "en este canal",
    "en esta sección",
    "en esta seccion",
    "nesta secção",
    "nesta seção",
    "nesta secao",
    "neste canal",
    "neste apartado",
    "a continuación",
    "a continuacion",
    "aqui podras",
    "aquí podrás",
    "nesse canal",
    "nessa seção",
    "nessa secao",
)


def _strip_emojis_and_md(text: str) -> str:
    text = re.sub(r"<a?:([a-zA-Z0-9_]+):\d+>", "", text)
    text = re.sub(r":[a-zA-Z0-9_]+:", "", text)
    text = re.sub(r"[#*`_~]+", "", text)
    # Strip decorative leading/trailing symbols but preserve parentheses like "(Hisui)"
    text = re.sub(r"^[^\w(]+|[^\w)]+$", "", text.strip())
    return re.sub(r"\s+", " ", text).strip()


def _translate_title(raw: str) -> str:
    cleaned = _strip_emojis_and_md(raw)
    if not cleaned:
        return raw.strip()
    low = cleaned.lower()
    for es, en in _TITLE_TRANSLATIONS.items():
        if es in low:
            return en
    for pat, repl in _ES_TO_EN_PHRASES:
        cleaned = re.sub(pat, repl, cleaned, flags=re.IGNORECASE)
    return cleaned


def _translate_text(text: str) -> str:
    for pat, repl in _ES_TO_EN_PHRASES:
        text = re.sub(pat, repl, text)
    return text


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
    text = re.sub(r"<a?:([a-zA-Z0-9_]+):\d+>", "", text)
    text = re.sub(r":[a-zA-Z0-9_]+:", "", text)
    text = _translate_text(text)
    raw_lines = [ln.strip() for ln in text.splitlines()]
    has_english = any(
        w in text.lower() for w in ("in this section", "on this channel", "requirements", "location", "catch", "mode", "reward:")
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


def _parse_trainer_structured(msgs: List[Dict[str, Any]], sp_by_name: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Extract Reward, Location, Team species, and Notes from a Trainer thread."""
    reward = ""
    location = ""
    team: List[Dict[str, Any]] = []
    notes: List[str] = []

    for idx, m in enumerate(msgs):
        txt = _translate_text((m.get("content") or "").strip())
        if not txt:
            continue
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        mode = None
        found_structured = False
        for ln in lines:
            low = ln.lower()
            if low.startswith("reward:"):
                found_structured = True
                mode = "reward"
                val = ln.split(":", 1)[1].strip()
                if val:
                    reward = val
            elif low.startswith("location:"):
                found_structured = True
                mode = "location"
                val = ln.split(":", 1)[1].strip()
                if val:
                    location = val
            elif low.startswith("team:"):
                found_structured = True
                mode = "team"
                val = ln.split(":", 1)[1].strip()
                if val:
                    for part in re.split(r"[,/]", val):
                        cand = part.strip(" :-.").lower()
                        if cand in sp_by_name:
                            team.append(sp_by_name[cand])
            elif mode == "reward" and not reward:
                reward = ln.rstrip(".")
                mode = None
            elif mode == "location" and not location:
                location = ln.rstrip(".")
                mode = None
            elif mode == "team":
                cand = ln.rstrip(":.").strip().lower()
                if cand in sp_by_name:
                    team.append(sp_by_name[cand])
                else:
                    # Try prefix match if e.g. "Tyranitar (Mega)"
                    first_tok = cand.split("(")[0].strip()
                    if first_tok in sp_by_name:
                        team.append(sp_by_name[first_tok])
        if not found_structured or idx > 0:
            if idx > 0 or not team:
                notes.append(txt)

    return {"reward": reward, "location": location, "team": team, "notes": notes}


def _load_db_lookups(db_path: str) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
    sp_by_name: Dict[str, Dict[str, Any]] = {}
    items_list: List[Dict[str, Any]] = []
    if not os.path.exists(db_path):
        return sp_by_name, items_list
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    for r in conn.execute("SELECT id, national_dex_num, name, type1, type2 FROM pokemon ORDER BY id ASC").fetchall():
        nm = r["name"].lower()
        if nm not in sp_by_name:
            sp_by_name[nm] = dict(r)
    for r in conn.execute("SELECT * FROM items ORDER BY id ASC").fetchall():
        items_list.append(dict(r))
    conn.close()
    return sp_by_name, items_list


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
    """Pokédex-style card delegate with 40x40 sprite, title, category pill, and preview."""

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

        # Sprite thumbnail on left (if available)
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

        # Title
        title_w = pill_rect.left() - text_x - 8
        painter.setFont(self._font_title)
        painter.setPen(QPen(fg_title))
        elided_title = self._fm_title.elidedText(d["title"], Qt.ElideRight, max(40, title_w))
        painter.drawText(QRect(text_x, card_rect.top() + 5, title_w, 22), Qt.AlignLeft | Qt.AlignVCenter, elided_title)

        # Preview
        sub_w = card_rect.right() - text_x - 10
        painter.setFont(self._font_sub)
        painter.setPen(QPen(fg_sub))
        elided_sub = self._fm_sub.elidedText(d["preview"], Qt.ElideRight, max(40, sub_w))
        painter.drawText(QRect(text_x, card_rect.top() + 29, sub_w, 18), Qt.AlignLeft | Qt.AlignVCenter, elided_sub)

        painter.restore()


class WikiView(QWidget):
    """Professional Pokédex-style Wiki browser with sprites, Items, Mechanics, Trainers & Guides."""

    def __init__(self, raw_dir: str = WIKI_RAW_DIR, db_path: str = DB_PATH, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.raw_dir = raw_dir
        self.db_path = db_path
        self.sp_by_name, self.db_items = _load_db_lookups(db_path)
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

        # ---- Left Pane: Search + Category Dropdown (never clipped!) + Card List ----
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
        self.search_input.setPlaceholderText("Search Items, Mechanics, Trainers, Legends...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filter)
        top_row.addWidget(self.search_input, 1)

        refresh_btn = QPushButton("↻")
        refresh_btn.setToolTip("Reload exported Discord guides")
        refresh_btn.setFixedWidth(34)
        refresh_btn.clicked.connect(self.reload_wiki)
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

        # ---- Right Pane: Header Card (with Sprite) + Structured Section Cards ----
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

    def _guess_sprite_for_title(self, title: str) -> Tuple[Optional[int], int]:
        low = title.lower()
        _TOPIC_SPRITES = {
            "mega evolution": (900, 6),
            "z-moves": (1185, 800),
            "dynamax": (1435, 6),
            "terastallization": (1024, 1024),
            "quetzal mechanics": (384, 384),
            "randomizer": (151, 151),
            "normal mode": (25, 25),
            "nuzlocke": (292, 292),
            "cheat": (493, 493),
            "variety": (132, 132),
            "mirror": (202, 202),
            "randomlocke": (175, 175),
            "monotype": (133, 133),
            "randomtype": (352, 352),
            "shinylocke": (130, 130),
            "radiantlocke": (250, 250),
            "glasslocke": (718, 718),
            "wild": (263, 263),
            "competitive": (445, 445),
            "gameplay": (254, 254),
        }
        for key, pair in _TOPIC_SPRITES.items():
            if key in low:
                return pair
        for word in re.split(r"[\s|\-—/()]+", low):
            if word in self.sp_by_name:
                sp = self.sp_by_name[word]
                return sp["id"], sp["national_dex_num"]
        return None, 0

    def _build_all_cards(self) -> List[Dict[str, Any]]:
        cards: List[Dict[str, Any]] = []
        item_sources: Dict[str, List[str]] = {}

        if os.path.isdir(self.raw_dir):
            for path in sorted(glob.glob(os.path.join(self.raw_dir, "*.json"))):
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

                if section in ("Mechanics", "Game Modes", "Cheat Menu", "Extra Info") and not ch_name.startswith("『📖』entrenadores"):
                    cur_card: Optional[Dict[str, Any]] = None
                    for m in msgs:
                        content = (m.get("content") or "").strip()
                        first_line = content.splitlines()[0].strip() if content else ""
                        is_heading = first_line.startswith("# ")
                        low_first = first_line.lower()
                        if is_heading and any(skip in low_first for skip in ("mecanicas🔴", "modos de juego🔴", "información", "informacion")):
                            continue
                        if is_heading:
                            if cur_card is not None:
                                cards.append(cur_card)
                            title = _translate_title(first_line)
                            sp_id, sp_nat = self._guess_sprite_for_title(title)
                            cur_card = {
                                "title": title,
                                "section": section,
                                "subtitle": section,
                                "messages": [m],
                                "sprite_id": sp_id,
                                "sprite_nat": sp_nat,
                            }
                        elif cur_card is not None:
                            cur_card["messages"].append(m)
                    if cur_card is not None:
                        cards.append(cur_card)
                    if not any(c["subtitle"] == ch_name for c in cards):
                        cards.append({
                            "title": _translate_title(ch_name),
                            "section": section,
                            "subtitle": f"{len(msgs)} entries",
                            "messages": msgs,
                            "sprite_id": None,
                            "sprite_nat": 0,
                        })
                elif section == "Trainers":
                    title = _translate_title(ch_name)
                    tr_data = _parse_trainer_structured(msgs, self.sp_by_name)
                    ace = tr_data["team"][0] if tr_data["team"] else None
                    sp_id = ace["id"] if ace else None
                    sp_nat = ace["national_dex_num"] if ace else 0
                    preview_parts = []
                    if tr_data["reward"]:
                        preview_parts.append(f"Reward: {tr_data['reward']}")
                    if tr_data["location"]:
                        preview_parts.append(tr_data["location"])
                    cards.append({
                        "title": title,
                        "section": "Trainers",
                        "subtitle": f"{len(tr_data['team'])} Pokémon",
                        "preview": " · ".join(preview_parts) or f"{len(msgs)} posts",
                        "messages": msgs,
                        "trainer_data": tr_data,
                        "sprite_id": sp_id,
                        "sprite_nat": sp_nat,
                    })
                    if tr_data["reward"]:
                        loc_txt = f" ({tr_data['location']})" if tr_data["location"] else ""
                        item_sources.setdefault(tr_data["reward"], []).append(f"Defeat {title}{loc_txt}")
                else:
                    title = _translate_title(ch_name)
                    sp_id, sp_nat = self._guess_sprite_for_title(title)
                    cards.append({
                        "title": title,
                        "section": section,
                        "subtitle": f"{len(msgs)} post{'s' if len(msgs) != 1 else ''}",
                        "messages": msgs,
                        "sprite_id": sp_id,
                        "sprite_nat": sp_nat,
                    })

        # Add Items cards (Trainer rewards + DB items)
        for item_name, sources in sorted(item_sources.items()):
            cards.append({
                "title": item_name,
                "section": "Items",
                "subtitle": "Trainer Reward",
                "preview": "; ".join(sources),
                "messages": [{"content": f"**How to Obtain:**\n" + "\n".join(f"- {s}" for s in sources)}],
                "sprite_id": None,
                "sprite_nat": 0,
            })

        # Finalize preview & search blob
        for c in cards:
            parts = [c["title"], c["section"]]
            if not c.get("preview"):
                preview = ""
                for m in c["messages"]:
                    txt = _translate_text((m.get("content") or "").strip())
                    if txt:
                        parts.append(txt)
                        if not preview:
                            for ln in txt.splitlines():
                                if ln.strip().startswith("# "):
                                    continue
                                clean_ln = _strip_emojis_and_md(ln)
                                low_ln = clean_ln.lower()
                                if any(low_ln.startswith(p) for p in _SPANISH_PREFIXES):
                                    continue
                                if clean_ln and low_ln != c["title"].lower():
                                    preview = clean_ln[:90]
                                    break
                c["preview"] = preview or c["subtitle"]
            else:
                parts.append(c["preview"])
                for m in c["messages"]:
                    if m.get("content"):
                        parts.append(_translate_text(m["content"]))
            c["search_blob"] = "\n".join(parts).lower()

        prio = {cat: idx for idx, cat in enumerate(CATEGORY_ORDER)}
        cards.sort(key=lambda c: (prio.get(c["section"], 99), c["title"].lower()))
        return cards

    def reload_wiki(self) -> None:
        self.articles = self._build_all_cards()
        counts: Dict[str, int] = {}
        for a in self.articles:
            counts[a["section"]] = counts.get(a["section"], 0) + 1

        prev = self.cat_combo.currentData()
        self.cat_combo.blockSignals(True)
        self.cat_combo.clear()
        self.cat_combo.addItem(f"All Categories ({len(self.articles)})", "All")
        for cat in CATEGORY_ORDER[1:]:
            if counts.get(cat, 0) > 0 or cat in ("Mechanics", "Items", "Trainers", "Legendaries", "Megas"):
                self.cat_combo.addItem(f"{cat} ({counts.get(cat, 0)})", cat)
        if prev is not None:
            idx = self.cat_combo.findData(prev)
            if idx >= 0:
                self.cat_combo.setCurrentIndex(idx)
        self.cat_combo.blockSignals(False)
        self._apply_filter()

    def _apply_filter(self) -> None:
        q = self.search_input.text().strip().lower()
        sec = self.cat_combo.currentData() or "All"
        filtered = []
        for a in self.articles:
            if sec != "All" and a["section"] != sec:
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
        self.hdr_sprite.hide()
        self.title_lbl.setText("No matching Wiki cards")
        self.cat_pill.setText("EMPTY")
        self.cat_pill.setStyleSheet(
            "background-color: #1F2433; color: #9CA3AF; border-radius: 4px; padding: 2px 8px; font-size: 10px; font-weight: 700;"
        )
        self.meta_lbl.setText("Try another category or click ↻ once more Discord channels finish exporting.")
        self._clear_cards()

    def _add_panel_card(
        self,
        title: str,
        html_body: str,
        title_color: str = "#F7B277",
        accent_color: str = "#1F2433",
        attachments: Optional[List[Dict[str, Any]]] = None,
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
        for att in (attachments or []):
            url = att.get("url") or ""
            fname = att.get("fileName") or "image"
            if not url:
                continue
            if any(fname.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif")):
                img_lbl = QLabel("Loading image...")
                img_lbl.setStyleSheet("color: #64748B; font-size: 11px; border: none;")
                c_lay.addWidget(img_lbl)
                self._load_remote_image(url, img_lbl)
            else:
                link_lbl = QLabel(f"📎 <a href='{html.escape(url)}' style='color:#38BDF8;'>{html.escape(fname)}</a>")
                link_lbl.setOpenExternalLinks(True)
                c_lay.addWidget(link_lbl)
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
                    scaled = raw.scaledToWidth(min(560, raw.width()), Qt.SmoothTransformation)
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
        self.meta_lbl.setText(f"{sec}  ·  {art['subtitle']}")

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

        # Structured Trainer View (Reward + Location + Visual Sprite Team Grid!)
        tr_data = art.get("trainer_data")
        if tr_data:
            if tr_data["reward"] or tr_data["location"]:
                info_parts = []
                if tr_data["location"]:
                    info_parts.append(f"<span style='color:#38BDF8;'><b>Location:</b> {html.escape(tr_data['location'])}</span>")
                if tr_data["reward"]:
                    info_parts.append(f"<span style='color:#34D399;'><b>Reward:</b> {html.escape(tr_data['reward'])}</span>")
                self._add_panel_card("Battle Info", "<br>".join(info_parts), title_color="#38BDF8", accent_color="#38BDF8")

            if tr_data["team"]:
                team_card = QFrame()
                team_card.setObjectName("PanelCard")
                tc_lay = QVBoxLayout(team_card)
                tc_lay.setContentsMargins(14, 12, 14, 12)
                tc_lay.setSpacing(8)
                t_hdr = QLabel(f"Team ({len(tr_data['team'])} Pokémon)")
                t_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #F7B277;")
                tc_lay.addWidget(t_hdr)

                grid = QGridLayout()
                grid.setSpacing(8)
                for idx, mon in enumerate(tr_data["team"]):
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

            for m in art["messages"]:
                atts = m.get("attachments") or []
                if atts:
                    self._add_panel_card("Battle Preview", "", title_color="#38BDF8", accent_color="#38BDF8", attachments=atts)
            for note in tr_data["notes"]:
                self._add_panel_card("Notes", _clean_block_html(note), title_color="#94A3B8", accent_color="#64748B")
            return

        # Standard Wiki Cards (Mechanics, Game Modes, Items, Legendaries, Guides)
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
            atts = m.get("attachments") or []
            if parts or atts:
                self._add_panel_card("", "".join(parts), accent_color=color, attachments=atts)
