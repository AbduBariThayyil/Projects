"""Sticky always-on-top floating card windows for Legendaries and Permanent Megas."""

import re
from typing import Any, Dict, Optional

from PySide6.QtCore import Qt, Signal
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
    """Return concise party requirement text for a Legendary encounter."""
    req = (leg.get("requirements") or "").strip()
    syn = (leg.get("synergy") or "").strip()
    m = re.search(r"Requires?\s+([^.]+)", req, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    m2 = re.search(r"Put\s+([^.]+)", req, re.IGNORECASE)
    if m2:
        return m2.group(1).strip()
    return syn or "See requirements below"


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

        self.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setWindowTitle(f"DexNav · {title}")
        self.setStyleSheet(APP_STYLESHEET)
        self.setMinimumWidth(340)
        self.setMaximumWidth(440)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        card = QFrame()
        card.setObjectName("PanelCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        # Header: Sprite + Title + Status Pill
        hdr = QHBoxLayout()
        hdr.setSpacing(10)

        sprite_lbl = QLabel()
        sprite_lbl.setFixedSize(48, 48)
        sprite_lbl.setAlignment(Qt.AlignCenter)
        sprite_lbl.setStyleSheet(
            "background-color: #0D1017; border: 1px solid #262C3E; border-radius: 8px;"
        )
        pm = get_sprite_pixmap(species_id, size=44)
        if pm is not None:
            sprite_lbl.setPixmap(pm)
        hdr.addWidget(sprite_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title_lbl = QLabel(title)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #F7B277;")
        title_col.addWidget(title_lbl)

        self.status_lbl = QLabel()
        self.status_lbl.setFixedHeight(20)
        title_col.addWidget(self.status_lbl, 0, Qt.AlignLeft)
        hdr.addLayout(title_col, 1)
        lay.addLayout(hdr)

        # Location
        loc_lbl = QLabel(f"<b>Location:</b> {location_text}")
        loc_lbl.setWordWrap(True)
        loc_lbl.setStyleSheet("color: #38BDF8; font-size: 12px;")
        lay.addWidget(loc_lbl)

        # Party
        party_lbl = QLabel(f"<b>Party:</b> {party_text}")
        party_lbl.setWordWrap(True)
        party_lbl.setStyleSheet("color: #FCD34D; font-size: 12px;")
        lay.addWidget(party_lbl)

        # Requirements
        req_lbl = QLabel(f"<b>Requirements:</b> {requirements_text}")
        req_lbl.setWordWrap(True)
        req_lbl.setStyleSheet("color: #E5E7EB; font-size: 12px;")
        lay.addWidget(req_lbl)

        # Footer actions
        foot = QHBoxLayout()
        foot.setSpacing(6)

        map_btn = QPushButton("Show on Map ↗")
        map_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        map_btn.clicked.connect(self.open_map_requested.emit)
        foot.addWidget(map_btn)

        foot.addStretch(1)

        self.pin_btn = QPushButton("On Top")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setChecked(True)
        self.pin_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        self.pin_btn.toggled.connect(self._toggle_on_top)
        foot.addWidget(self.pin_btn)

        close_btn = QPushButton("Close")
        close_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        close_btn.clicked.connect(self.close)
        foot.addWidget(close_btn)

        lay.addLayout(foot)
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
