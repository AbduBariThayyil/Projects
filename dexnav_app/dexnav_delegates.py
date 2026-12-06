"""DexNav — Shared custom delegates for rich list items."""

from typing import Any, Dict, List, Optional, Set

from PySide6.QtCore import QModelIndex, Qt, QRect, QSize
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap, QBrush, QPen, QFontMetrics
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem, QStyle, QWidget

from .dexnav_theme import get_sprite_pixmap, TYPE_COLORS


class BaseEntryDelegate(QStyledItemDelegate):
    """Base delegate with common painting utilities."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._caught_nat: Set[int] = set()
        self._seen_nat: Set[int] = set()
        self._held_locs: Dict[int, List[str]] = {}
        self._unlocked_flags: Set[int] = set()
        self._radiant_nat: Set[int] = set()

        # Pre-cached fonts, metrics, and colors to eliminate per-frame paint() allocations
        self._font_name = QFont("Inter", 12, QFont.DemiBold)
        self._font_name.setLetterSpacing(QFont.AbsoluteSpacing, 0.3)
        self._font_sub = QFont("Inter", 9)
        self._fm_sub = QFontMetrics(self._font_sub)
        self._font_badge_bold = QFont("Inter", 8, QFont.Bold)
        self._fm_badge_bold = QFontMetrics(self._font_badge_bold)
        self._font_badge_norm = QFont("Inter", 8, QFont.Normal)
        self._font_fallback = QFont("Inter", 9, QFont.Bold)
        self._type_qcolors = {k: QColor(v) for k, v in TYPE_COLORS.items()}
        self._default_type_qcolor = QColor("#475569")
        self._white_pen = QPen(QColor("#ffffff"))
        self._colors_selected = (
            QColor("#F7B277"), QColor("#F7B277"), QColor("#0B0D12"),
            QColor("#374151"), QColor("#4B5563"), True,
        )
        self._colors_hover = (
            QColor("#181C28"), QColor("#2D344A"), QColor("#F9FAFB"),
            QColor("#9CA3AF"), QColor("#6B7280"), False,
        )
        self._colors_normal = (
            QColor("#12151E"), QColor("#1F2433"), QColor("#F3F4F6"),
            QColor("#9CA3AF"), QColor("#6B7280"), False,
        )
        self._status_colors = {
            "CAUGHT": (QColor("#065f46"), QColor("#6ee7b7")),
            "SEEN": (QColor("#1e3a8a"), QColor("#93c5fd")),
            "IN BOX": (QColor("#1e3d32"), QColor("#6fd69e")),
            "MISSING": (QColor("#78350f"), QColor("#fcd34d")),
            "SELECTED": (QColor("#0f131e"), QColor("#f7b277")),
        }

    def update_data(self, caught_nat: Set[int] = None, seen_nat: Set[int] = None,
                    held_locs: Dict[int, List[str]] = None, nat_radiant: Set[int] = None,
                    unlocked_flags: Set[int] = None) -> None:
        if caught_nat is not None:
            self._caught_nat = caught_nat
        if seen_nat is not None:
            self._seen_nat = seen_nat
        if held_locs is not None:
            self._held_locs = held_locs
        if nat_radiant is not None:
            self._radiant_nat = nat_radiant
        if unlocked_flags is not None:
            self._unlocked_flags = unlocked_flags

    def _get_colors(self, option: QStyleOptionViewItem):
        if option.state & QStyle.State_Selected:
            return self._colors_selected
        if option.state & QStyle.State_MouseOver:
            return self._colors_hover
        return self._colors_normal

    def _draw_card_bg(self, painter: QPainter, rect: QRect, bg_color: QColor, border_color: QColor):
        card_rect = rect.adjusted(4, 2, -4, -2)
        painter.setPen(QPen(border_color, 1))
        painter.setBrush(QBrush(bg_color))
        painter.drawRoundedRect(card_rect, 6, 6)

    def _draw_sprite(self, painter: QPainter, x: int, y: int, size: int, species_id: int, nat: int, fallback_text: str = None):
        pm = get_sprite_pixmap(species_id, nat, size=size)
        if pm and not pm.isNull():
            painter.drawPixmap(x, y, pm)
        else:
            painter.setPen(QPen(QColor("#575272"), 1))
            painter.setFont(QFont("Inter", 9, QFont.Bold))
            painter.drawText(QRect(x, y, size, size), Qt.AlignCenter, fallback_text or f"#{nat:04d}")

    def _draw_badge(self, painter: QPainter, rect: QRect, text: str, bg_color: QColor, fg_color: QColor,
                    font_size: int = 8, bold: bool = True, radius: int = 4):
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(bg_color))
        painter.drawRoundedRect(rect, radius, radius)
        if font_size == 8:
            painter.setFont(self._font_badge_bold if bold else self._font_badge_norm)
        else:
            painter.setFont(QFont("Inter", font_size, QFont.Bold if bold else QFont.Normal))
        painter.setPen(QPen(fg_color))
        painter.drawText(rect, Qt.AlignCenter, text)

    def _draw_type_pill(self, painter: QPainter, x: int, y: int, type_name: str, font: QFont, is_selected: bool):
        """Draw a type pill badge."""
        fm = self._fm_sub if font is self._font_sub else QFontMetrics(font)
        text = type_name.upper()
        pill_w = fm.horizontalAdvance(f"  {text}  ") + 6
        pill_rect = QRect(x, y, pill_w, 20)

        color = self._type_qcolors.get(type_name, self._default_type_qcolor)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawRoundedRect(pill_rect, 5, 5)
        painter.setFont(font)
        painter.setPen(self._white_pen)
        painter.drawText(pill_rect, Qt.AlignCenter, text)
        return pill_rect.right() + 6


class DexNavEntryDelegate(BaseEntryDelegate):
    """Main DexNav list delegate: sprite + name + types + status + shiny/radiant badges."""

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(option.rect.width(), 56)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        rect = option.rect
        d = index.data(Qt.UserRole)
        if not d:
            painter.restore()
            return

        name = d.get("name", "")
        sp_id = d.get("id", 0)
        nat = d.get("national_dex_num", sp_id)
        type1 = d.get("type1", "Normal")
        type2 = d.get("type2", "")

        bg_color, border_color, text_color, sub_text_color, loc_text_color, is_selected = self._get_colors(option)
        self._draw_card_bg(painter, rect, bg_color, border_color)

        card_rect = rect.adjusted(4, 2, -4, -2)

        # Sprite (left)
        sprite_size = 40
        sprite_x = card_rect.left() + 8
        sprite_y = card_rect.top() + (card_rect.height() - sprite_size) // 2
        self._draw_sprite(painter, sprite_x, sprite_y, sprite_size, sp_id, nat)

        # Text area
        text_x = sprite_x + sprite_size + 10
        text_w = card_rect.right() - text_x - 10

        # Name + Dex number
        painter.setFont(self._font_name)
        painter.setPen(QPen(text_color))
        painter.drawText(QRect(text_x, card_rect.top() + 4, text_w, 22), Qt.AlignLeft | Qt.AlignVCenter, f"#{nat:04d}  {name}")

        # Type pills row
        sub_font = self._font_sub
        painter.setFont(sub_font)
        sub_y = card_rect.top() + 26

        cur_x = text_x
        # Type 1
        cur_x = self._draw_type_pill(painter, cur_x, sub_y, type1, sub_font, is_selected)
        # Type 2
        if type2 and type2 != type1 and type2 != "None":
            cur_x = self._draw_type_pill(painter, cur_x, sub_y, type2, sub_font, is_selected)

        # Status badges (right side)
        is_caught = nat in self._caught_nat
        is_seen = nat in self._seen_nat
        held = sp_id in self._held_locs

        if is_caught:
            status_text = "CAUGHT"
        elif is_seen:
            status_text = "SEEN"
        elif held:
            status_text = "IN BOX"
        else:
            status_text = "MISSING"

        status_bg, status_fg = self._status_colors["SELECTED" if is_selected else status_text]
        status_w = self._fm_badge_bold.horizontalAdvance(f"  {status_text}  ") + 8
        status_rect = QRect(card_rect.right() - status_w - 8, card_rect.top() + (card_rect.height() - 20) // 2, status_w, 20)
        self._draw_badge(painter, status_rect, status_text, status_bg, status_fg, font_size=8, radius=5)

        painter.restore()


class LegendaryEntryDelegate(BaseEntryDelegate):
    """Legendaries list delegate: sprite + name + gen badge + location + status."""

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(option.rect.width(), 64)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        rect = option.rect
        d = index.data(Qt.UserRole)
        if not d:
            painter.restore()
            return

        name = d.get("name", "")
        sp_id = d.get("species_id", 0)
        nat = d.get("national_dex_num", sp_id)
        gen = d.get("generation", "")
        loc = d.get("location", "")
        type1 = d.get("type1", "Normal")

        bg_color, border_color, text_color, sub_text_color, loc_text_color, is_selected = self._get_colors(option)
        self._draw_card_bg(painter, rect, bg_color, border_color)

        card_rect = rect.adjusted(4, 2, -4, -2)

        # Sprite (left)
        sprite_size = 48
        sprite_x = card_rect.left() + 10
        sprite_y = card_rect.top() + (card_rect.height() - sprite_size) // 2
        self._draw_sprite(painter, sprite_x, sprite_y, sprite_size, sp_id, nat)

        # Text area
        text_x = sprite_x + sprite_size + 10
        text_w = card_rect.right() - text_x - 10

        # Name
        name_font = QFont("Inter", 12, QFont.DemiBold)
        name_font.setLetterSpacing(QFont.AbsoluteSpacing, 0.3)
        painter.setFont(name_font)
        painter.setPen(QPen(text_color))
        painter.drawText(QRect(text_x, card_rect.top() + 6, text_w, 22), Qt.AlignLeft | Qt.AlignVCenter, name)

        # Sub-row: Gen badge + Location
        sub_font = QFont("Inter", 9)
        painter.setFont(sub_font)
        sub_y = card_rect.top() + 28
        fm = QFontMetrics(sub_font)

        # Gen badge
        gen_short = gen.replace("Gen ", "G").replace(" · ", " ").replace(" & ", "/")
        gen_text = f"  {gen_short}  "
        gen_color = QColor("#0f131e") if is_selected else QColor("#f7b277")
        gen_bg = QColor("#f7b277") if not is_selected else QColor("#0f131e")
        gen_w = fm.horizontalAdvance(gen_text) + 10
        gen_rect = QRect(text_x, sub_y, gen_w, 18)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(gen_bg))
        painter.drawRoundedRect(gen_rect, 4, 4)
        painter.setPen(QPen(gen_color))
        painter.drawText(gen_rect, Qt.AlignCenter, gen_text)

        # Location (truncated)
        loc_x = gen_rect.right() + 8
        loc_w = card_rect.right() - loc_x - 8
        loc_text = loc
        if fm.horizontalAdvance(loc_text) > loc_w:
            loc_text = fm.elidedText(loc_text, Qt.ElideRight, loc_w)
        painter.setPen(QPen(loc_text_color))
        painter.drawText(QRect(loc_x, sub_y, loc_w, 18), Qt.AlignLeft | Qt.AlignVCenter, loc_text)

        # Status pill (right side)
        is_caught = nat in self._caught_nat
        is_radiant = nat in self._radiant_nat
        held = sp_id in self._held_locs

        if is_caught:
            status_text = "CAUGHT"
            status_bg = QColor("#065f46")
            status_fg = QColor("#6ee7b7")
        elif is_radiant:
            status_text = "RADIANT"
            status_bg = QColor("#7c3aed")
            status_fg = QColor("#e9d5ff")
        elif held:
            status_text = "IN BOX"
            status_bg = QColor("#1e3d32")
            status_fg = QColor("#6fd69e")
        else:
            status_text = "MISSING"
            status_bg = QColor("#78350f")
            status_fg = QColor("#fcd34d")

        if is_selected:
            status_bg = QColor("#0f131e")
            status_fg = QColor("#f7b277")

        status_w = fm.horizontalAdvance(f"  {status_text}  ") + 8
        status_rect = QRect(card_rect.right() - status_w - 8, card_rect.top() + (card_rect.height() - 20) // 2, status_w, 20)
        self._draw_badge(painter, status_rect, status_text, status_bg, status_fg, font_size=8, radius=5)

        painter.restore()


class MegaEntryDelegate(BaseEntryDelegate):
    """Permanent Megas list delegate: mega sprite + base sprite + map + era + unlocked."""

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(option.rect.width(), 56)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        rect = option.rect
        d = index.data(Qt.UserRole)
        if not d:
            painter.restore()
            return

        display_name = d.get("display_name", "")
        name = d.get("name", "")
        sp_id = d.get("species_id", 0)
        base_sp_id = d.get("base_species_id", 0)
        map_name = d.get("map_name", "")
        is_za = d.get("is_za", False)
        flag_id = d.get("flag_id", 0)
        type1 = d.get("type1", "Normal")
        type2 = d.get("type2", "")

        bg_color, border_color, text_color, sub_text_color, loc_text_color, is_selected = self._get_colors(option)
        self._draw_card_bg(painter, rect, bg_color, border_color)

        card_rect = rect.adjusted(4, 2, -4, -2)

        # Mega sprite (left)
        sprite_size = 40
        sprite_x = card_rect.left() + 8
        sprite_y = card_rect.top() + (card_rect.height() - sprite_size) // 2
        self._draw_sprite(painter, sprite_x, sprite_y, sprite_size, sp_id, sp_id)

        # Base sprite (small)
        base_sprite_size = 24
        base_sprite_x = sprite_x + sprite_size + 4
        base_sprite_y = sprite_y + (sprite_size - base_sprite_size) // 2
        self._draw_sprite(painter, base_sprite_x, base_sprite_y, base_sprite_size, base_sp_id, base_sp_id,
                          fallback_text=name[:3].upper())

        # Text area
        text_x = base_sprite_x + base_sprite_size + 8
        text_w = card_rect.right() - text_x - 10

        # Display name
        name_font = QFont("Inter", 11, QFont.DemiBold)
        painter.setFont(name_font)
        painter.setPen(QPen(text_color))
        painter.drawText(QRect(text_x, card_rect.top() + 4, text_w, 22), Qt.AlignLeft | Qt.AlignVCenter, display_name)

        # Sub-row: Map + Era + Unlocked
        sub_font = QFont("Inter", 8)
        painter.setFont(sub_font)
        sub_y = card_rect.top() + 26
        fm = QFontMetrics(sub_font)

        # Map name
        map_text = map_name
        map_w = min(fm.horizontalAdvance(map_text) + 6, 140)
        map_rect = QRect(text_x, sub_y, map_w, 16)
        map_bg = QColor("#0b1220")
        map_fg = QColor("#94a3b8")
        if is_selected:
            map_bg = QColor("#0f131e")
            map_fg = QColor("#f7b277")
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(map_bg))
        painter.drawRoundedRect(map_rect, 3, 3)
        painter.setPen(QPen(map_fg))
        painter.drawText(map_rect, Qt.AlignCenter, map_text)

        # Era badge
        era_text = "Z-A" if is_za else "Classic"
        era_x = map_rect.right() + 6
        era_w = fm.horizontalAdvance(f"  {era_text}  ") + 6
        era_rect = QRect(era_x, sub_y, era_w, 16)
        era_bg = QColor("#3b82f6") if is_za else QColor("#f59e0b")
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(era_bg))
        painter.drawRoundedRect(era_rect, 3, 3)
        painter.setPen(QPen(QColor("#ffffff")))
        painter.drawText(era_rect, Qt.AlignCenter, era_text)

        # Unlocked badge
        unlocked = flag_id in self._unlocked_flags
        if unlocked:
            unlock_text = "★ UNLOCKED"
            unlock_x = era_rect.right() + 6
            unlock_w = fm.horizontalAdvance(f"  {unlock_text}  ") + 6
            unlock_rect = QRect(unlock_x, sub_y, unlock_w, 16)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor("#1e3d32")))
            painter.drawRoundedRect(unlock_rect, 3, 3)
            painter.setPen(QPen(QColor("#6fd69e")))
            painter.drawText(unlock_rect, Qt.AlignCenter, unlock_text)

        painter.restore()