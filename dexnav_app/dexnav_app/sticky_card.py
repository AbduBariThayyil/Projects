"""Sticky always-on-top floating card windows for Legendaries and Permanent Megas."""

import re
from typing import Any, Dict, Optional

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..dexnav_theme import APP_STYLESHEET, get_sprite_pixmap


def _extract_legendary_party(leg: Dict[str, Any]) -> str:
    """Return concise party requirement text for a Legendary encounter, or 'Any party'."""
    req = (leg.get("requirements") or "").strip()
    syn = (leg.get("synergy") or "").strip()
    m_party = re.search(r"Party:\s*([^.]+)", req, re.IGNORECASE)
    if m_party:
        return m_party.group(1).strip()
    m = re.search(r"Requires?\s+([^.]+)", req, re.IGNORECASE)
    if m and any(k in m.group(1).lower() for k in ("type", "pokémon", "pokemon", "slot", "male", "female", "wish", "gen ")):
        return m.group(1).strip()
    m2 = re.search(r"Put\s+([^.]+)", req, re.IGNORECASE)
    if m2:
        return m2.group(1).strip()
    if any(k in syn.lower() for k in ("pokémon", "pokemon", "team", "user", "slot", "male", "female", "wish")):
        return syn
    return "Any party"


class StickyCardWindow(QWidget):
    """Compact always-on-top floating card showing Name, Location, Party & Requirements."""

    open_map_requested = Signal()

    def __init__(
        self,
        card_key: str,
        kind: str,
        title: str,
        species_id: int,
        location_text: str,
        party_text: str,
        requirements_text: str,
        is_completed: bool,
        nat_dex: Optional[int] = None,
        flag_id: Optional[int] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.card_key = card_key
        self.kind = kind  # "legendary" or "mega"
        self.nat_dex = nat_dex
        self.flag_id = flag_id
        self._drag_offset: Optional[QPoint] = None

        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setWindowTitle(f"DexNav · {title}")
        self.setStyleSheet(APP_STYLESHEET)
        self.setFixedWidth(440)
        self.setCursor(Qt.OpenHandCursor)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        card = QFrame()
        card.setObjectName("PanelCard")
        card.setStyleSheet(
            "QFrame#PanelCard { background-color: #12151E; border: 1px solid #F7B277; border-radius: 8px; }"
        )
        outer = QHBoxLayout(card)
        outer.setContentsMargins(8, 6, 8, 6)
        outer.setSpacing(8)

        sprite_lbl = QLabel()
        sprite_lbl.setFixedSize(38, 38)
        sprite_lbl.setAlignment(Qt.AlignCenter)
        sprite_lbl.setStyleSheet(
            "background-color: #0D1017; border: 1px solid #262C3E; border-radius: 6px;"
        )
        pm = get_sprite_pixmap(species_id, size=34)
        if pm is not None:
            sprite_lbl.setPixmap(pm)
        outer.addWidget(sprite_lbl, 0, Qt.AlignTop)

        body = QVBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(3)

        # Compact top bar: Title + Status + Map / Pin / Close
        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #F7B277;")
        hdr.addWidget(title_lbl)

        self.status_lbl = QLabel()
        self.status_lbl.setFixedHeight(18)
        hdr.addWidget(self.status_lbl)
        hdr.addStretch(1)

        btn_ss = "padding: 2px 6px; font-size: 10px; border-radius: 4px;"
        map_btn = QPushButton("Map ↗")
        map_btn.setCursor(Qt.PointingHandCursor)
        map_btn.setStyleSheet(btn_ss)
        map_btn.clicked.connect(self.open_map_requested.emit)
        hdr.addWidget(map_btn)

        self.pin_btn = QPushButton("📌")
        self.pin_btn.setToolTip("Keep on top")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setChecked(True)
        self.pin_btn.setCursor(Qt.PointingHandCursor)
        self.pin_btn.setStyleSheet(btn_ss)
        self.pin_btn.toggled.connect(self._toggle_on_top)
        hdr.addWidget(self.pin_btn)

        close_btn = QPushButton("✕")
        close_btn.setToolTip("Close")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet(btn_ss)
        close_btn.clicked.connect(self.close)
        hdr.addWidget(close_btn)
        body.addLayout(hdr)

        # Compact Location + Party line (floating card shows only Location & Party)
        loc_lbl = QLabel(f"<span style='color:#38BDF8;'><b>Loc:</b> {location_text}</span>")
        loc_lbl.setWordWrap(True)
        loc_lbl.setStyleSheet("font-size: 11px;")
        body.addWidget(loc_lbl)

        party_lbl = QLabel(f"<span style='color:#FCD34D;'><b>Party:</b> {party_text}</span>")
        party_lbl.setWordWrap(True)
        party_lbl.setStyleSheet("font-size: 11px;")
        body.addWidget(party_lbl)

        outer.addLayout(body, 1)
        root.addWidget(card)

        self.update_status(is_completed)
        self.adjustSize()

    def update_status(self, is_completed: bool) -> None:
        if self.kind == "mega":
            txt = "UNLOCKED" if is_completed else "LOCKED"
        else:
            txt = "CAUGHT" if is_completed else "MISSING"
        self.status_lbl.setText(txt)
        if is_completed:
            self.status_lbl.setStyleSheet(
                "background-color: #064E3B; color: #34D399; border-radius: 4px; "
                "padding: 2px 8px; font-size: 10px; font-weight: 700;"
            )
        else:
            self.status_lbl.setStyleSheet(
                "background-color: #78350F; color: #FCD34D; border-radius: 4px; "
                "padding: 2px 8px; font-size: 10px; font-weight: 700;"
            )

    def _toggle_on_top(self, checked: bool) -> None:
        self.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
        self.show()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_offset = None
            self.setCursor(Qt.OpenHandCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)
