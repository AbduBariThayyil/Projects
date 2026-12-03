"""
Button Assignment & Remapping Tab for Ant Esports GM320.
Supports:
- All standard mouse, DPI, LED, media, and profile actions
- Dedicated LED On/Off Toggle (Hardware EEPROM 2-state loop or Live Daemon toggle)
  with 1-click quick remap for Buttons 4 & 5 directly below the scroll wheel
- Custom Single Keys & Combos (including raw USB HID hex scancodes e.g. 0x68 / F13-F24) burned into EEPROM
- Macro bindings (from MacroTab / OEM PUBG & shortcut packs)
- Linux/X11 custom shell commands & WM shortcuts (executed via background daemon)
"""

from typing import Any, Dict, List, Optional, Tuple
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QComboBox,
    QGroupBox, QFrame, QSlider, QPushButton, QDialog,
    QLineEdit, QRadioButton, QButtonGroup, QScrollArea
)
from PySide6.QtCore import Qt, Signal

from ant_gm320.core.protocol import BUTTON_FUNCTIONS
from ant_gm320.core.usb_hid_keys import (
    HID_KEY_MAP,
    format_hid_label,
    parse_hid_keycode,
    parse_key_combo,
)
from ant_gm320.ui.widgets.mouse_preview import MousePreviewWidget

BUTTON_LABELS: List[Tuple[int, str]] = [
    (1, "1. Left Click"),
    (2, "2. Right Click"),
    (3, "3. Middle Click"),
    (4, "4. DPI Button (Top Below Wheel)"),
    (5, "5. Mode Button (Bottom Below Wheel)"),
    (6, "6. Thumb Sniper / Rapid Fire"),
    (7, "7. Side Forward"),
    (8, "8. Side Backward"),
]

# Quick presets for common custom key codes & hex examples
QUICK_CUSTOM_KEYS = [
    ("F13 (0x68)", "f13"),
    ("F14 (0x69)", "f14"),
    ("F15 (0x6A)", "f15"),
    ("F16 (0x6B)", "f16"),
    ("F17 (0x6C)", "f17"),
    ("F18 (0x6D)", "f18"),
    ("Copy (Ctrl+C)", "lctrl+c"),
    ("Paste (Ctrl+V)", "lctrl+v"),
    ("Screenshot (PrtSc)", "printscreen"),
    ("Super+Tab", "lwin+tab"),
    ("Esc", "esc"),
    ("Enter", "enter"),
]


class CustomActionDialog(QDialog):
    """Dialog for binding Custom Key / Raw HID Hex, Macro, LED Toggle, or Linux Action."""

    def __init__(
        self,
        btn_title: str,
        current_action: Any,
        available_macros: List[str],
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle(f"Configure Custom Action — {btn_title}")
        self.setFixedWidth(440)
        self.setModal(True)

        self._result_action: Any = current_action
        self._available_macros = available_macros

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        intro = QLabel(
            "Choose hardware-native EEPROM actions (work with app closed) "
            "or Linux Daemon actions:"
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #8b949e; font-size: 12px;")
        layout.addWidget(intro)

        self.mode_group = QButtonGroup(self)
        self.rad_led = QRadioButton("LED On <-> Off Toggle")
        self.rad_key = QRadioButton("Custom Key / Combo / Raw USB HID Hex (EEPROM)")
        self.rad_macro = QRadioButton("Hardware Macro (EEPROM)")
        self.rad_linux = QRadioButton("Linux / X11 Shell Command (Daemon)")

        for idx, rad in enumerate([self.rad_led, self.rad_key, self.rad_macro, self.rad_linux]):
            rad.setStyleSheet("font-weight: 700; color: #f0f6fc;")
            self.mode_group.addButton(rad, idx)
            layout.addWidget(rad)

        # Panel 1: LED Toggle Options
        self.panel_led = QFrame()
        self.panel_led.setStyleSheet("background-color: #0f1520; border: 1px solid #263040; border-radius: 6px; padding: 8px;")
        led_v = QVBoxLayout(self.panel_led)
        self.led_mode_combo = QComboBox()
        self.led_mode_combo.addItem("Hardware Native (2-Mode LED Loop <-> Off in EEPROM)", "hardware")
        self.led_mode_combo.addItem("Instant Live Daemon Toggle (Opcode 0x13, keeps full LED Loop)", "live")
        led_v.addWidget(self.led_mode_combo)
        layout.addWidget(self.panel_led)

        # Panel 2: Custom Key / Raw HID Hex
        self.panel_key = QFrame()
        self.panel_key.setStyleSheet("background-color: #0f1520; border: 1px solid #263040; border-radius: 6px; padding: 8px;")
        key_v = QVBoxLayout(self.panel_key)
        key_v.setSpacing(8)
        key_v.addWidget(QLabel("Enter key name (a, space, f13), combo (ctrl+shift+s), or raw HID hex (0x68):"))
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("e.g. f13, 0x68, lctrl+c, lwin+e")
        self.key_input.textChanged.connect(self._update_key_preview)
        key_v.addWidget(self.key_input)

        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("Quick Pick:"))
        self.key_preset_combo = QComboBox()
        self.key_preset_combo.addItem("-- Select preset --", "")
        for lbl, val in QUICK_CUSTOM_KEYS:
            self.key_preset_combo.addItem(lbl, val)
        self.key_preset_combo.currentIndexChanged.connect(self._on_preset_key)
        preset_row.addWidget(self.key_preset_combo, 1)
        key_v.addLayout(preset_row)

        self.key_preview_lbl = QLabel("Parsed HID: —")
        self.key_preview_lbl.setStyleSheet("color: #00e5ff; font-size: 11px; font-weight: 600;")
        key_v.addWidget(self.key_preview_lbl)
        layout.addWidget(self.panel_key)

        # Panel 3: Macro Selection
        self.panel_macro = QFrame()
        self.panel_macro.setStyleSheet("background-color: #0f1520; border: 1px solid #263040; border-radius: 6px; padding: 8px;")
        mac_v = QVBoxLayout(self.panel_macro)
        self.macro_combo = QComboBox()
        if available_macros:
            for mname in available_macros:
                self.macro_combo.addItem(mname, mname)
        else:
            self.macro_combo.addItem("(No macros defined)", "")
        mac_v.addWidget(self.macro_combo)
        layout.addWidget(self.panel_macro)

        # Panel 4: Linux Action Command
        self.panel_linux = QFrame()
        self.panel_linux.setStyleSheet("background-color: #0f1520; border: 1px solid #263040; border-radius: 6px; padding: 8px;")
        lin_v = QVBoxLayout(self.panel_linux)
        lin_v.addWidget(QLabel("Shell command / WM shortcut (runs via daemon on press):"))
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("e.g. playerctl play-pause  OR  notify-send 'GM320' 'Pressed!'")
        lin_v.addWidget(self.cmd_input)
        lin_v.addWidget(QLabel("Optional EEPROM fallback HID key (e.g. F20 / 0x6F, leave empty for FF00 only):"))
        self.cmd_fallback_input = QLineEdit()
        self.cmd_fallback_input.setPlaceholderText("Optional: f20 or 0x6f")
        lin_v.addWidget(self.cmd_fallback_input)
        layout.addWidget(self.panel_linux)

        # Buttons
        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        ok_btn = QPushButton("Set Action")
        ok_btn.setObjectName("primaryBtn")
        ok_btn.clicked.connect(self._on_accept)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)

        self.mode_group.idClicked.connect(self._sync_panels)
        self._load_existing(current_action)

    def _on_preset_key(self) -> None:
        val = self.key_preset_combo.currentData()
        if val:
            self.key_input.setText(val)

    def _update_key_preview(self) -> None:
        txt = self.key_input.text().strip()
        if not txt:
            self.key_preview_lbl.setText("Parsed HID: —")
            return
        if "+" in txt:
            mod, keys = parse_key_combo(txt)
            labels = [format_hid_label(k) for k in keys]
            self.key_preview_lbl.setText(f"Combo ModMask=0x{mod:02X}, Keys={', '.join(labels) or 'None'}")
        else:
            code = parse_hid_keycode(txt)
            if code is not None:
                self.key_preview_lbl.setText(f"Single Key: {format_hid_label(code)}")
            else:
                self.key_preview_lbl.setText("Unrecognized key/hex (use a-z, f1-f24, space, or 0xHH)")

    def _sync_panels(self) -> None:
        idx = self.mode_group.checkedId()
        self.panel_led.setVisible(idx == 0)
        self.panel_key.setVisible(idx == 1)
        self.panel_macro.setVisible(idx == 2)
        self.panel_linux.setVisible(idx == 3)

    def _load_existing(self, action: Any) -> None:
        if isinstance(action, dict):
            atype = action.get("type")
            if atype == "led_toggle" or action == 0x2A:
                self.rad_led.setChecked(True)
                idx = self.led_mode_combo.findData(action.get("mode", "hardware"))
                if idx >= 0:
                    self.led_mode_combo.setCurrentIndex(idx)
            elif atype in ("custom_key", "shortcut"):
                self.rad_key.setChecked(True)
                self.key_input.setText(action.get("key", "f13"))
            elif atype == "macro":
                self.rad_macro.setChecked(True)
                idx = self.macro_combo.findData(action.get("name", ""))
                if idx >= 0:
                    self.macro_combo.setCurrentIndex(idx)
            elif atype == "linux_action":
                self.rad_linux.setChecked(True)
                self.cmd_input.setText(action.get("command", ""))
                self.cmd_fallback_input.setText(action.get("fallback_hid", ""))
            else:
                self.rad_key.setChecked(True)
        elif action == 0x2A:
            self.rad_led.setChecked(True)
        else:
            self.rad_key.setChecked(True)
            self.key_input.setText("f13")
        self._sync_panels()
        self._update_key_preview()

    def _on_accept(self) -> None:
        idx = self.mode_group.checkedId()
        if idx == 0:
            self._result_action = {
                "type": "led_toggle",
                "mode": self.led_mode_combo.currentData(),
            }
        elif idx == 1:
            txt = self.key_input.text().strip() or "f13"
            atype = "shortcut" if "+" in txt else "custom_key"
            self._result_action = {"type": atype, "key": txt}
        elif idx == 2:
            mname = self.macro_combo.currentData()
            self._result_action = {"type": "macro", "name": mname}
        elif idx == 3:
            self._result_action = {
                "type": "linux_action",
                "command": self.cmd_input.text().strip(),
                "fallback_hid": self.cmd_fallback_input.text().strip(),
            }
        self.accept()

    def get_action(self) -> Any:
        return self._result_action


def format_action_summary(action: Any) -> str:
    """Human-readable label for a rich button action."""
    if isinstance(action, int):
        return BUTTON_FUNCTIONS.get(action, (f"Code 0x{action:02X}", ""))[0]
    if isinstance(action, dict):
        t = action.get("type")
        if t == "led_toggle":
            m = "Live" if action.get("mode") == "live" else "HW"
            return f"LED Toggle ({m})"
        if t in ("custom_key", "shortcut"):
            return f"Key: {action.get('key', '?')}"
        if t == "macro":
            return f"Macro: {action.get('name', '?')}"
        if t == "linux_action":
            cmd = action.get("command", "")
            short = (cmd[:18] + "...") if len(cmd) > 18 else cmd
            return f"Linux: {short or 'Cmd'}"
    if isinstance(action, str):
        return action
    return "Custom"


class ButtonTab(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._combos: Dict[int, QComboBox] = {}
        self._custom_actions: Dict[int, Any] = {}
        self._available_macros: List[str] = []
        self._block_signals = False
        self._setup_ui()

    def set_available_macros(self, macro_names: List[str]) -> None:
        self._available_macros = list(macro_names)

    def _setup_ui(self) -> None:
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(24)

        # Left Column: Interactive Mouse Preview
        left_col = QVBoxLayout()
        left_col.setAlignment(Qt.AlignCenter)

        preview_card = QGroupBox("Mouse Hardware Map")
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(16, 20, 16, 14)

        self.mouse_preview = MousePreviewWidget()
        self.mouse_preview.button_clicked.connect(self._on_preview_button_clicked)
        preview_layout.addWidget(self.mouse_preview, 0, Qt.AlignCenter)

        hint = QLabel("Tip: Buttons 4 & 5 sit right below the scroll wheel.\nClick any badge to inspect or remap.")
        hint.setStyleSheet("color: #8b949e; font-size: 11px;")
        hint.setAlignment(Qt.AlignCenter)
        preview_layout.addWidget(hint)

        left_col.addWidget(preview_card)
        main_layout.addLayout(left_col, 4)

        # Right Column: Remap Controls
        right_col = QVBoxLayout()
        right_col.setSpacing(12)

        # One-Click Quick LED-Off Remap Banner
        quick_card = QFrame()
        quick_card.setStyleSheet("""
            QFrame {
                background-color: rgba(0, 229, 255, 0.06);
                border: 1px solid rgba(0, 229, 255, 0.3);
                border-radius: 8px;
            }
        """)
        quick_h = QHBoxLayout(quick_card)
        quick_h.setContentsMargins(12, 8, 12, 8)
        quick_lbl = QLabel("Quick Remap Below-Wheel Buttons:")
        quick_lbl.setStyleSheet("color: #00e5ff; font-weight: 700; border: none; background: transparent;")
        quick_h.addWidget(quick_lbl)

        btn_remap_4 = QPushButton("Btn 4 (DPI) -> LED Toggle")
        btn_remap_4.setCursor(Qt.PointingHandCursor)
        btn_remap_4.clicked.connect(lambda: self._quick_set_led_toggle(4))
        quick_h.addWidget(btn_remap_4)

        btn_remap_5 = QPushButton("Btn 5 (Mode) -> Switch Configs")
        btn_remap_5.setCursor(Qt.PointingHandCursor)
        btn_remap_5.clicked.connect(lambda: self._quick_set_action(5, 0x45))
        quick_h.addWidget(btn_remap_5)
        right_col.addWidget(quick_card)

        # Button Assignments List
        btn_card = QGroupBox("Button Assignments (EEPROM + Custom Keycodes)")
        btn_scroll = QScrollArea()
        btn_scroll.setWidgetResizable(True)
        btn_scroll.setFrameShape(QFrame.NoFrame)
        btn_scroll.setStyleSheet("background: transparent;")

        btn_container = QWidget()
        btn_layout = QVBoxLayout(btn_container)
        btn_layout.setContentsMargins(12, 16, 12, 10)
        btn_layout.setSpacing(8)

        for btn_num, btn_name in BUTTON_LABELS:
            row = QHBoxLayout()
            row.setSpacing(10)

            lbl = QLabel(btn_name)
            lbl.setMinimumWidth(215)
            lbl.setStyleSheet("font-weight: 600; color: #f0f6fc;")
            row.addWidget(lbl)

            combo = QComboBox()
            combo.setMinimumHeight(32)
            for code, (func_title, _) in BUTTON_FUNCTIONS.items():
                combo.addItem(func_title, code)
            combo.addItem("Custom Key / HID Hex / Macro / Linux...", "__custom__")
            combo.currentIndexChanged.connect(lambda _, b=btn_num: self._on_combo_changed(b))
            self._combos[btn_num] = combo
            row.addWidget(combo, 1)

            cfg_btn = QPushButton("Custom...")
            cfg_btn.setFixedHeight(32)
            cfg_btn.setFixedWidth(78)
            cfg_btn.setToolTip("Set raw USB HID hex keycode (e.g. 0x68), key combo, macro, or Linux action")
            cfg_btn.clicked.connect(lambda _, b=btn_num: self._open_custom_dialog(b))
            row.addWidget(cfg_btn)

            btn_layout.addLayout(row)

        btn_scroll.setWidget(btn_container)
        outer_btn_layout = QVBoxLayout(btn_card)
        outer_btn_layout.setContentsMargins(4, 16, 4, 6)
        outer_btn_layout.addWidget(btn_scroll)
        right_col.addWidget(btn_card, 1)

        # Rapid Fire Timing Control Card (1-300 ms matching OEM skin_advance.ini)
        fire_card = QGroupBox("Rapid Fire Timing & Key Guard")
        fire_layout = QVBoxLayout(fire_card)
        fire_layout.setContentsMargins(16, 16, 16, 12)
        fire_layout.setSpacing(6)

        fire_header = QHBoxLayout()
        fire_lbl = QLabel("Burst Delay Interval:")
        fire_lbl.setStyleSheet("font-weight: 600; color: #c9d1d9;")
        fire_header.addWidget(fire_lbl)

        self.fire_val_lbl = QLabel("50 ms")
        self.fire_val_lbl.setStyleSheet("color: #00e5ff; font-weight: 700;")
        fire_header.addWidget(self.fire_val_lbl, 0, Qt.AlignRight)
        fire_layout.addLayout(fire_header)

        self.fire_slider = QSlider(Qt.Horizontal)
        self.fire_slider.setRange(10, 300)
        self.fire_slider.setValue(50)
        self.fire_slider.valueChanged.connect(self._on_fire_changed)
        fire_layout.addWidget(self.fire_slider)

        right_col.addWidget(fire_card)
        main_layout.addLayout(right_col, 6)

    def _quick_set_led_toggle(self, btn_num: int) -> None:
        self._quick_set_action(btn_num, 0x2A)

    def _quick_set_action(self, btn_num: int, action: Any) -> None:
        self._set_button_value(btn_num, action)
        self.mouse_preview.set_selected_button(btn_num)
        self.changed.emit()

    def _on_preview_button_clicked(self, btn_num: int) -> None:
        self.mouse_preview.set_selected_button(btn_num)
        if btn_num in self._combos:
            self._combos[btn_num].setFocus()

    def _on_combo_changed(self, btn_num: int) -> None:
        if self._block_signals:
            return
        combo = self._combos[btn_num]
        data = combo.currentData()
        if data == "__custom__":
            self._open_custom_dialog(btn_num)
            return
        self._custom_actions.pop(btn_num, None)
        self.mouse_preview.set_selected_button(btn_num)
        self.changed.emit()

    def _open_custom_dialog(self, btn_num: int) -> None:
        btn_title = next((name for num, name in BUTTON_LABELS if num == btn_num), f"Button {btn_num}")
        existing = self._custom_actions.get(btn_num, self._combos[btn_num].currentData())
        dlg = CustomActionDialog(btn_title, existing, self._available_macros, self)
        if dlg.exec() == QDialog.Accepted:
            act = dlg.get_action()
            self._set_button_value(btn_num, act)
            self.changed.emit()
        else:
            # Restore combo if user cancelled after selecting "__custom__"
            if btn_num not in self._custom_actions and self._combos[btn_num].currentData() == "__custom__":
                self._block_signals = True
                self._combos[btn_num].setCurrentIndex(0)
                self._block_signals = False

    def _set_button_value(self, btn_num: int, val: Any) -> None:
        combo = self._combos.get(btn_num)
        if not combo:
            return
        self._block_signals = True
        try:
            if isinstance(val, int):
                self._custom_actions.pop(btn_num, None)
                idx = combo.findData(val)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
                else:
                    combo.setCurrentIndex(0)
            else:
                self._custom_actions[btn_num] = val
                custom_idx = combo.findData("__custom__")
                if custom_idx >= 0:
                    combo.setItemText(custom_idx, f"Custom: {format_action_summary(val)}")
                    combo.setCurrentIndex(custom_idx)
        finally:
            self._block_signals = False

    def _on_fire_changed(self, val: int) -> None:
        self.fire_val_lbl.setText(f"{val} ms")
        if not self._block_signals:
            self.changed.emit()

    def load_config(self, config: Dict[str, Any]) -> None:
        buttons = config.get("buttons", {})
        self._block_signals = True
        for btn_num, _ in BUTTON_LABELS:
            custom_idx = self._combos[btn_num].findData("__custom__")
            if custom_idx >= 0:
                self._combos[btn_num].setItemText(custom_idx, "Custom Key / HID Hex / Macro / Linux...")
            val = buttons.get(f"button{btn_num}", 0x21 if btn_num == 1 else 0x00)
            self._set_button_value(btn_num, val)

        perf = config.get("performance", {})
        fire_ms = max(10, min(300, int(perf.get("fire_delay", 50))))
        self.fire_slider.setValue(fire_ms)
        self.fire_val_lbl.setText(f"{fire_ms} ms")
        self._block_signals = False

    def save_config(self, config: Dict[str, Any]) -> None:
        if "buttons" not in config:
            config["buttons"] = {}
        for btn_num, combo in self._combos.items():
            data = combo.currentData()
            if data == "__custom__" and btn_num in self._custom_actions:
                config["buttons"][f"button{btn_num}"] = self._custom_actions[btn_num]
            elif isinstance(data, int):
                config["buttons"][f"button{btn_num}"] = data

        if "performance" not in config:
            config["performance"] = {}
        config["performance"]["fire_delay"] = self.fire_slider.value()
