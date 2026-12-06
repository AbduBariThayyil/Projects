"""DexNav — Built-in Quetzal Wiki Reader (powered by exported Discord server guides)."""

import glob
import html
import json
import os
import re
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ..dexnav_theme import PROJECT_DIR

WIKI_RAW_DIR = os.path.join(PROJECT_DIR, "discord_wiki_raw")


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
    return "General"


def _clean_discord_md(text: str) -> str:
    """Convert basic Discord markdown to clean HTML."""
    # Strip custom Discord emojis like <:name:123456> or :mega:
    text = re.sub(r"<a?:([a-zA-Z0-9_]+):\d+>", r"[\1]", text)
    escaped = html.escape(text)
    lines: List[str] = []
    for raw in escaped.splitlines():
        s = raw.strip()
        if s.startswith("### "):
            lines.append(f"<h4 style='color:#38BDF8;margin:10px 0 4px 0;'>{s[4:]}</h4>")
        elif s.startswith("## "):
            lines.append(f"<h3 style='color:#F7B277;margin:12px 0 4px 0;'>{s[3:]}</h3>")
        elif s.startswith("# "):
            lines.append(f"<h2 style='color:#F7B277;margin:14px 0 6px 0;'>{s[2:]}</h2>")
        elif s.startswith("- ") or s.startswith("* "):
            lines.append(f"<div style='margin-left:12px;'>• {s[2:]}</div>")
        elif not s:
            lines.append("<div style='height:6px;'></div>")
        else:
            lines.append(f"<div>{s}</div>")
    out = "\n".join(lines)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`([^`]+)`", r"<code style='background:#1F2433;padding:1px 4px;border-radius:3px;color:#34D399;'>\1</code>", out)
    out = re.sub(
        r"(https?://[^\s<]+)",
        r"<a href='\1' style='color:#38BDF8;'>\1</a>",
        out,
    )
    return out


class WikiView(QWidget):
    """Searchable Quetzal Wiki built from exported Discord channels & forum threads."""

    def __init__(self, raw_dir: str = WIKI_RAW_DIR, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.raw_dir = raw_dir
        self.articles: List[Dict[str, Any]] = []
        self.filtered_articles: List[Dict[str, Any]] = []
        self._build_ui()
        self.reload_wiki()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)

        # Left pane: search, category filter, refresh, article list
        left = QFrame()
        left.setObjectName("PanelCard")
        left.setMinimumWidth(300)
        left.setMaximumWidth(420)
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search Wiki (mechanics, cheats, bosses, legends)...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filter)
        top_row.addWidget(self.search_input, 1)

        refresh_btn = QPushButton("↻")
        refresh_btn.setToolTip("Reload exported Discord JSON files")
        refresh_btn.setFixedWidth(34)
        refresh_btn.clicked.connect(self.reload_wiki)
        top_row.addWidget(refresh_btn)
        l_lay.addLayout(top_row)

        self.cat_combo = QComboBox()
        self.cat_combo.currentIndexChanged.connect(self._apply_filter)
        l_lay.addWidget(self.cat_combo)

        self.count_lbl = QLabel("0 articles")
        self.count_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        l_lay.addWidget(self.count_lbl)

        self.article_list = QListWidget()
        self.article_list.currentRowChanged.connect(self._on_article_selected)
        l_lay.addWidget(self.article_list, 1)

        splitter.addWidget(left)

        # Right pane: article reader
        right = QFrame()
        right.setObjectName("PanelCard")
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(16, 14, 16, 14)
        r_lay.setSpacing(8)

        self.article_title = QLabel("Quetzal Wiki")
        self.article_title.setStyleSheet("font-size: 18px; font-weight: 800; color: #F7B277;")
        self.article_meta = QLabel("")
        self.article_meta.setStyleSheet("font-size: 12px; color: #94a3b8;")
        r_lay.addWidget(self.article_title)
        r_lay.addWidget(self.article_meta)

        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setStyleSheet(
            "QTextBrowser { background-color: #0D1017; border: 1px solid #1F2433; "
            "border-radius: 8px; padding: 12px; color: #E5E7EB; font-size: 13px; }"
        )
        r_lay.addWidget(self.browser, 1)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

    def reload_wiki(self) -> None:
        """Scan discord_wiki_raw/*.json (skipping incomplete files) and populate categories."""
        articles: List[Dict[str, Any]] = []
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
                # Build searchable plain text
                text_parts: List[str] = [ch_name, section]
                for m in msgs:
                    if m.get("content"):
                        text_parts.append(m["content"])
                    for emb in m.get("embeds") or []:
                        if emb.get("title"):
                            text_parts.append(emb["title"])
                        if emb.get("description"):
                            text_parts.append(emb["description"])
                articles.append({
                    "title": ch_name,
                    "section": section,
                    "category_raw": cat_name,
                    "messages": msgs,
                    "search_blob": "\n".join(text_parts).lower(),
                })

        # Sort general guides first, then alphabetically
        priority = {"Mechanics": 0, "Game Modes": 1, "Cheat Menu": 2, "Extra Info": 3, "Guides": 4, "Wild Pokémon": 5, "Legendaries": 6, "Megas": 7, "Trainers": 8, "Updates": 9}
        articles.sort(key=lambda a: (priority.get(a["section"], 99), a["title"].lower()))
        self.articles = articles

        prev_cat = self.cat_combo.currentData()
        self.cat_combo.blockSignals(True)
        self.cat_combo.clear()
        self.cat_combo.addItem(f"All Categories ({len(articles)})", None)
        counts: Dict[str, int] = {}
        for a in articles:
            counts[a["section"]] = counts.get(a["section"], 0) + 1
        for sec in sorted(counts.keys(), key=lambda s: (priority.get(s, 99), s)):
            self.cat_combo.addItem(f"{sec} ({counts[sec]})", sec)
        if prev_cat is not None:
            idx = self.cat_combo.findData(prev_cat)
            if idx >= 0:
                self.cat_combo.setCurrentIndex(idx)
        self.cat_combo.blockSignals(False)
        self._apply_filter()

    def _apply_filter(self) -> None:
        q = self.search_input.text().strip().lower()
        sec = self.cat_combo.currentData()
        filtered = []
        for a in self.articles:
            if sec is not None and a["section"] != sec:
                continue
            if q and q not in a["search_blob"]:
                continue
            filtered.append(a)

        self.filtered_articles = filtered
        self.count_lbl.setText(f"Showing {len(filtered)} of {len(self.articles)} Wiki pages")
        self.article_list.clear()
        for a in filtered:
            item = QListWidgetItem(f"[{a['section']}]  {a['title']}  ({len(a['messages'])})")
            self.article_list.addItem(item)
        if filtered:
            self.article_list.setCurrentRow(0)
        else:
            self.article_title.setText("No matching Wiki pages")
            self.article_meta.setText("")
            self.browser.setHtml("<p style='color:#94a3b8;'>No exported channels matched. Click ↻ once more channels finish exporting.</p>")

    def _on_article_selected(self, row: int) -> None:
        if not (0 <= row < len(self.filtered_articles)):
            return
        art = self.filtered_articles[row]
        self.article_title.setText(art["title"])
        self.article_meta.setText(f"{art['section']}  ·  {len(art['messages'])} posts")

        blocks: List[str] = []
        for m in art["messages"]:
            parts: List[str] = []
            content = (m.get("content") or "").strip()
            if content:
                parts.append(_clean_discord_md(content))
            for emb in m.get("embeds") or []:
                etitle = emb.get("title") or ""
                edesc = emb.get("description") or ""
                if etitle or edesc:
                    parts.append(
                        f"<div style='border-left:3px solid #F7B277;padding-left:10px;margin:6px 0;'>"
                        f"<b style='color:#F7B277;'>{html.escape(etitle)}</b>"
                        f"{_clean_discord_md(edesc)}"
                        f"</div>"
                    )
            for att in m.get("attachments") or []:
                url = att.get("url") or ""
                fname = att.get("fileName") or "attachment"
                if url:
                    parts.append(
                        f"<div style='margin-top:4px;font-size:11px;'>"
                        f"📎 <a href='{html.escape(url)}' style='color:#38BDF8;'>{html.escape(fname)}</a>"
                        f"</div>"
                    )
            if parts:
                blocks.append(
                    "<div style='background:#12151E;border:1px solid #1F2433;border-radius:8px;"
                    "padding:10px 12px;margin-bottom:10px;'>"
                    + "".join(parts)
                    + "</div>"
                )
        self.browser.setHtml("".join(blocks) or "<p style='color:#94a3b8;'>Empty channel.</p>")
