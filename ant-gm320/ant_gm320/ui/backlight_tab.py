"""
Backlight & Custom RGB Lighting Tab for Ant Esports GM320.
Features:
- All 14 OEM hardware lighting modes (DPI Breathing, Cycle Breathing, Light On,
  Flowing Water, Mono Water, Comet Streak, Neon, Ambilight, Flicker, Star Trek,
  Ripple, Enraptured, Button Response, LED Off)
- Speed (0..6), Brightness (1..5), Symmetry, CW/CCW, Two-Way, Single Color, Overwrite
- 7-color palette editor + one-click themes
- Full 8-button Button Response reaction trigger matrix
- Custom Lighting Studio (Keyframe Wave, Gradient Flow, DPI-Reactive, Click Burst, Thermal)
  driven via live USB Opcode 0x13/0x14
"""

from typing import Any, Dict, List
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QLabel,
    QComboBox, QSlider, QCheckBox, QRadioButton, QButtonGroup,
    QGroupBox, QPushButton, QFrame, QScrollArea, QListWidget,
    QListWidgetItem, QSpinBox
)
from PySide6.QtCore import Qt, Signal

from ant_gm320.core.protocol import LED_MODE_DISPLAY, REACTION_TYPES
from ant_gm320.ui.widgets.color_picker import ColorPickerDialog
from ant_gm320.ui.widgets.mouse_preview import MousePreviewWidget

THEME_PRESETS = [
    ("Cyberpunk", [[0, 229, 255], [255, 0, 128]], [True, True, False, False, False, False, False]),
    ("Firestorm", [[255, 0, 50], [255, 100, 0], [255, 220, 0]], [True, True, True, False, False, False, False]),
    ("Vaporwave", [[121, 40, 202], [255, 0, 128], [0, 229, 255]], [True, True, True, False, False, False, False]),
    ("Oceanic", [[0, 68, 255], [0, 229, 255], [0, 255, 170]], [True, True, True, False, False, False, False]),
    ("Matrix", [[0, 255, 100], [0, 150, 50]], [True, True, False, False, False, False, False]),
    ("Esports Gold", [[255, 215, 0], [255, 255, 255]], [True, True, False, False, False, False, False]),
    ("Full Rainbow", [
        [0, 240, 255], [255, 255, 0], [255, 0, 0],
        [255, 0, 180], [0, 0, 255], [0, 150, 50], [0, 255, 0],
    ], [True] * 7),
]

BUTTON_NAMES = [
    "K1 Left",
    "K2 Right",
    "K3 Middle",
    "K4 DPI",
    "K5 LED",
    "K6 Rapid",
    "K7 Fwd",
    "K8 Back",
]

CUSTOM_EFFECTS = [
    ("keyframe_wave", "Keyframe Wave (Multi-Stop Timeline)"),
    ("gradient_flow", "Continuous Gradient Spectrum Flow"),
    ("dpi_reactive", "DPI Stage Color Sync (+ Click Flash)"),
    ("click_burst", "Click Burst Reactive Aura"),
    ("system_temp", "CPU Thermal Reactive Color"),
]


class BacklightTab(QWidget):
    changed = Signal()
    custom_stream_toggled = Signal(bool)
    live_lighting_requested = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._palette_colors = [
            [0, 229, 255], [255, 255, 0], [255, 0, 0],
            [255, 0, 180], [0, 0, 255], [0, 150, 50], [0, 255, 0],
        ]
        self._palette_enables = [True] * 7
        self._color_buttons: List[QPushButton] = []
        self._color_checkboxes: List[QCheckBox] = []
        self._btn_react_enables: List[QCheckBox] = []
        self._btn_react_types: List[QComboBox] = []
        self._keyframes: List[Dict[str, Any]] = [
            {"color": [0, 229, 255], "duration_ms": 800, "transition": "smooth"},
            {"color": [121, 40, 202], "duration_ms": 800, "transition": "smooth"},
            {"color": [255, 0, 127], "duration_ms": 800, "transition": "smooth"},
        ]
        self._block_signals = False
        self._setup_ui()

    def _setup_ui(self) -> None:
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(20)

        # Left Column: Lighting Zone Visualizer
        left_col = QVBoxLayout()
        left_col.setSpacing(10)

        preview_card = QGroupBox("Lighting Zone Visualizer")
        prev_layout = QVBoxLayout(preview_card)
        prev_layout.setContentsMargins(10, 14, 10, 14)
        self.mouse_preview = MousePreviewWidget()
        self.mouse_preview.set_show_badges(False)
        prev_layout.addWidget(self.mouse_preview)

        hint_lbl = QLabel("Live RGB Aura Preview")
        hint_lbl.setAlignment(Qt.AlignCenter)
        hint_lbl.setStyleSheet("color: #8b949e; font-size: 11px;")
        prev_layout.addWidget(hint_lbl)

        self.btn_live_preview = QPushButton("Send Live Hardware Preview (0x13)")
        self.btn_live_preview.setCursor(Qt.PointingHandCursor)
        self.btn_live_preview.setToolTip("Test this lighting mode on the mouse instantly without flashing EEPROM")
        self.btn_live_preview.clicked.connect(self._emit_live_preview)
        prev_layout.addWidget(self.btn_live_preview)

        left_col.addWidget(preview_card)
        main_layout.addLayout(left_col, 4)

        # Right Column: Scrollable Settings
        right_col = QVBoxLayout()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setContentsMargins(0, 0, 6, 0)
        scroll_layout.setSpacing(12)

        # Hardware Lighting Group
        unified_card = QGroupBox("OEM Hardware Backlight Modes (EEPROM)")
        card_layout = QVBoxLayout(unified_card)
        card_layout.setContentsMargins(16, 18, 16, 14)
        card_layout.setSpacing(10)

        # 1. Mode Selector
        mode_h = QHBoxLayout()
        mode_lbl = QLabel("Hardware Backlight Mode:")
        mode_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #f0f6fc;")
        mode_h.addWidget(mode_lbl)

        self.mode_combo = QComboBox()
        self.mode_combo.setMinimumWidth(240)
        for code, name in LED_MODE_DISPLAY.items():
            self.mode_combo.addItem(name, code)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        mode_h.addWidget(self.mode_combo, 0, Qt.AlignRight)
        card_layout.addLayout(mode_h)

        # 2. Sliders & Hardware Flags
        sliders_box = QFrame()
        sliders_box.setStyleSheet("QFrame { background-color: #0f1520; border: 1px solid #1c2738; border-radius: 6px; } QLabel { border: none; background: transparent; }")
        sliders_layout = QVBoxLayout(sliders_box)
        sliders_layout.setContentsMargins(12, 10, 12, 10)
        sliders_layout.setSpacing(8)

        # Effect Speed (0=Fastest .. 6=Slowest)
        speed_h = QHBoxLayout()
        speed_h.addWidget(QLabel("Effect Speed (1 Slowest - 6 Fastest):"))
        self.speed_val = QLabel("4 / 6")
        self.speed_val.setStyleSheet("color: #00e5ff; font-weight: 700;")
        speed_h.addWidget(self.speed_val, 0, Qt.AlignRight)
        sliders_layout.addLayout(speed_h)

        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(1, 6)
        self.speed_slider.setValue(4)
        self.speed_slider.valueChanged.connect(lambda v: (self.speed_val.setText(f"{v} / 6"), self._emit_changed()))
        sliders_layout.addWidget(self.speed_slider)

        # Brightness (1..5)
        bright_h = QHBoxLayout()
        bright_h.addWidget(QLabel("LED Brightness (1 - 5):"))
        self.bright_val = QLabel("4 / 5")
        self.bright_val.setStyleSheet("color: #00e5ff; font-weight: 700;")
        bright_h.addWidget(self.bright_val, 0, Qt.AlignRight)
        sliders_layout.addLayout(bright_h)

        self.bright_slider = QSlider(Qt.Horizontal)
        self.bright_slider.setRange(1, 5)
        self.bright_slider.setValue(4)
        self.bright_slider.valueChanged.connect(lambda v: (self.bright_val.setText(f"{v} / 5"), self._emit_changed()))
        sliders_layout.addWidget(self.bright_slider)

        # Symmetry, Single Color, Two-Way, Overwrite, Direction
        flags_row1 = QHBoxLayout()
        self.chk_symmetry = QCheckBox("Symmetry")
        self.chk_single = QCheckBox("Single Color")
        self.chk_two_way = QCheckBox("Two-Way")
        self.chk_overwrite = QCheckBox("Overwrite")
        for chk in (self.chk_symmetry, self.chk_single, self.chk_two_way, self.chk_overwrite):
            chk.setStyleSheet("color: #c9d1d9; font-size: 11px; border: none; background: transparent;")
            chk.toggled.connect(lambda _: self._emit_changed())
            flags_row1.addWidget(chk)
        sliders_layout.addLayout(flags_row1)

        flags_row2 = QHBoxLayout()
        flags_row2.addWidget(QLabel("Flow Direction:"))
        self.dir_group = QButtonGroup(self)
        self.radio_cw = QRadioButton("Clockwise (CW)")
        self.radio_ccw = QRadioButton("Anti-Clockwise (CCW)")
        self.radio_cw.setChecked(True)
        for rad in (self.radio_cw, self.radio_ccw):
            rad.setStyleSheet("color: #c9d1d9; font-size: 11px; border: none; background: transparent;")
        self.dir_group.addButton(self.radio_cw, 0)
        self.dir_group.addButton(self.radio_ccw, 1)
        self.dir_group.idClicked.connect(lambda _: self._emit_changed())
        flags_row2.addWidget(self.radio_cw)
        flags_row2.addWidget(self.radio_ccw)
        flags_row2.addStretch()
        sliders_layout.addLayout(flags_row2)

        card_layout.addWidget(sliders_box)

        # 3. 7-Color Hardware Palette + Themes
        colors_frame = QFrame()
        colors_frame.setStyleSheet("QFrame { background-color: #0f1520; border: 1px solid #1c2738; border-radius: 6px; } QLabel { border: none; background: transparent; }")
        colors_v = QVBoxLayout(colors_frame)
        colors_v.setContentsMargins(12, 10, 12, 10)
        colors_v.setSpacing(8)

        themes_grid = QGridLayout()
        themes_grid.setSpacing(6)
        for i, (t_name, t_colors, t_ens) in enumerate(THEME_PRESETS):
            btn = QPushButton(t_name)
            btn.setFixedHeight(24)
            btn.clicked.connect(lambda _, c=t_colors, e=t_ens: self._apply_theme(c, e))
            themes_grid.addWidget(btn, i // 4, i % 4)
        colors_v.addLayout(themes_grid)

        palette_row = QHBoxLayout()
        palette_row.setSpacing(10)
        palette_row.setAlignment(Qt.AlignCenter)
        for i in range(7):
            slot_v = QVBoxLayout()
            slot_v.setSpacing(4)
            slot_v.setAlignment(Qt.AlignCenter)

            btn = QPushButton()
            btn.setFixedSize(30, 30)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(f"Palette Color {i + 1}")
            btn.clicked.connect(lambda _, idx=i: self._edit_palette_color(idx))
            self._color_buttons.append(btn)
            slot_v.addWidget(btn)

            chk = QCheckBox()
            chk.setChecked(True)
            chk.toggled.connect(lambda checked, idx=i: self._on_color_toggled(idx, checked))
            self._color_checkboxes.append(chk)
            slot_v.addWidget(chk, 0, Qt.AlignCenter)
            palette_row.addLayout(slot_v)

        colors_v.addLayout(palette_row)
        self._update_palette_buttons()
        card_layout.addWidget(colors_frame)

        # 4. Button Response Matrix (visible on Mode 12)
        self.react_container = QFrame()
        self.react_container.setStyleSheet("QFrame { background-color: #0f1520; border: 1px solid #1c2738; border-radius: 6px; } QLabel { border: none; background: transparent; }")
        react_v = QVBoxLayout(self.react_container)
        react_v.setContentsMargins(12, 10, 12, 10)
        react_v.setSpacing(8)

        react_title = QLabel("Button Response Per-Button Trigger Matrix:")
        react_title.setStyleSheet("color: #00e5ff; font-size: 11px; font-weight: 700;")
        react_v.addWidget(react_title)

        btn_grid = QGridLayout()
        btn_grid.setSpacing(6)
        for i in range(8):
            row = i % 4
            col_base = (i // 4) * 2
            chk = QCheckBox(BUTTON_NAMES[i])
            chk.setChecked(True)
            chk.toggled.connect(lambda _: self._emit_changed())
            self._btn_react_enables.append(chk)
            btn_grid.addWidget(chk, row, col_base)

            combo = QComboBox()
            for r_code, r_name in REACTION_TYPES.items():
                combo.addItem(r_name, r_code)
            combo.currentIndexChanged.connect(lambda _: self._emit_changed())
            self._btn_react_types.append(combo)
            btn_grid.addWidget(combo, row, col_base + 1)
        react_v.addLayout(btn_grid)
        card_layout.addWidget(self.react_container)

        scroll_layout.addWidget(unified_card)

        # 5. Custom Lighting Studio (Live Software Animations / Keyframes / Reactive)
        custom_card = QGroupBox("Custom Lighting Studio (Live Keyframes, Gradient & Reactive)")
        cust_v = QVBoxLayout(custom_card)
        cust_v.setContentsMargins(14, 18, 14, 14)
        cust_v.setSpacing(10)

        top_cust = QHBoxLayout()
        self.chk_custom_enable = QCheckBox("Enable Custom Live Lighting Stream")
        self.chk_custom_enable.setStyleSheet("color: #00e5ff; font-weight: 700;")
        self.chk_custom_enable.toggled.connect(self._on_custom_toggled)
        top_cust.addWidget(self.chk_custom_enable)

        self.custom_effect_combo = QComboBox()
        for eff_id, eff_name in CUSTOM_EFFECTS:
            self.custom_effect_combo.addItem(eff_name, eff_id)
        self.custom_effect_combo.currentIndexChanged.connect(lambda _: self._emit_changed())
        top_cust.addWidget(self.custom_effect_combo, 1)
        cust_v.addLayout(top_cust)

        # Custom speed
        cs_row = QHBoxLayout()
        cs_row.addWidget(QLabel("Animation Speed:"))
        self.cust_speed_slider = QSlider(Qt.Horizontal)
        self.cust_speed_slider.setRange(2, 30)
        self.cust_speed_slider.setValue(10)
        self.cust_speed_lbl = QLabel("1.0x")
        self.cust_speed_slider.valueChanged.connect(lambda v: (self.cust_speed_lbl.setText(f"{v / 10:.1f}x"), self._emit_changed()))
        cs_row.addWidget(self.cust_speed_slider, 1)
        cs_row.addWidget(self.cust_speed_lbl)
        cust_v.addLayout(cs_row)

        # Keyframes list + builder controls
        cust_v.addWidget(QLabel("Color Stops / Keyframe Timeline:"))
        self.kf_list = QListWidget()
        self.kf_list.setMaximumHeight(115)
        cust_v.addWidget(self.kf_list)

        kf_tools = QHBoxLayout()
        btn_kf_add = QPushButton("+ Add Color Stop")
        btn_kf_add.clicked.connect(self._add_keyframe)
        btn_kf_edit = QPushButton("Edit Color")
        btn_kf_edit.clicked.connect(self._edit_keyframe_color)
        btn_kf_del = QPushButton("Remove")
        btn_kf_del.clicked.connect(self._remove_keyframe)
        self.kf_dur_spin = QSpinBox()
        self.kf_dur_spin.setRange(100, 10000)
        self.kf_dur_spin.setValue(800)
        self.kf_dur_spin.setSuffix(" ms")
        self.kf_trans_combo = QComboBox()
        self.kf_trans_combo.addItem("Smooth", "smooth")
        self.kf_trans_combo.addItem("Step", "step")

        kf_tools.addWidget(btn_kf_add)
        kf_tools.addWidget(btn_kf_edit)
        kf_tools.addWidget(btn_kf_del)
        kf_tools.addWidget(self.kf_dur_spin)
        kf_tools.addWidget(self.kf_trans_combo)
        cust_v.addLayout(kf_tools)

        scroll_layout.addWidget(custom_card)
        scroll_layout.addStretch()

        scroll.setWidget(scroll_widget)
        right_col.addWidget(scroll)
        main_layout.addLayout(right_col, 6)

        self._refresh_keyframe_list()
        self._on_mode_changed()

    def _emit_changed(self) -> None:
        if not self._block_signals:
            self.changed.emit()

    def _emit_live_preview(self) -> None:
        cfg: Dict[str, Any] = {}
        self.save_config(cfg)
        self.live_lighting_requested.emit(cfg.get("lighting", {}))

    def _on_custom_toggled(self, checked: bool) -> None:
        self._emit_changed()
        if not self._block_signals:
            self.custom_stream_toggled.emit(checked)

    def _refresh_keyframe_list(self) -> None:
        self.kf_list.clear()
        for idx, kf in enumerate(self._keyframes):
            c = kf.get("color", [0, 229, 255])
            dur = kf.get("duration_ms", 800)
            tr = kf.get("transition", "smooth")
            self.kf_list.addItem(f"Stop {idx + 1}: #{c[0]:02x}{c[1]:02x}{c[2]:02x} — {dur} ms ({tr})")

    def _add_keyframe(self) -> None:
        dlg = ColorPickerDialog((0, 229, 255), self)
        picked = []
        dlg.color_selected.connect(lambda r, g, b: picked.append([r, g, b]))
        dlg.exec()
        if picked:
            self._keyframes.append({
                "color": picked[-1],
                "duration_ms": self.kf_dur_spin.value(),
                "transition": self.kf_trans_combo.currentData(),
            })
            self._refresh_keyframe_list()
            self._emit_changed()

    def _edit_keyframe_color(self) -> None:
        row = self.kf_list.currentRow()
        if not (0 <= row < len(self._keyframes)):
            return
        c = self._keyframes[row].get("color", [0, 229, 255])
        dlg = ColorPickerDialog((c[0], c[1], c[2]), self)
        picked = []
        dlg.color_selected.connect(lambda r, g, b: picked.append([r, g, b]))
        dlg.exec()
        if picked:
            self._keyframes[row]["color"] = picked[-1]
            self._keyframes[row]["duration_ms"] = self.kf_dur_spin.value()
            self._keyframes[row]["transition"] = self.kf_trans_combo.currentData()
            self._refresh_keyframe_list()
            self._emit_changed()

    def _remove_keyframe(self) -> None:
        row = self.kf_list.currentRow()
        if len(self._keyframes) > 1 and 0 <= row < len(self._keyframes):
            self._keyframes.pop(row)
            self._refresh_keyframe_list()
            self._emit_changed()

    def _apply_theme(self, colors: List[List[int]], enables: List[bool]) -> None:
        for i in range(min(len(colors), 7)):
            self._palette_colors[i] = list(colors[i])
        for i in range(min(len(enables), 7)):
            self._palette_enables[i] = enables[i]
            self._color_checkboxes[i].setChecked(enables[i])
        self._update_palette_buttons()
        for i, en in enumerate(self._palette_enables):
            if en:
                c = self._palette_colors[i]
                self.mouse_preview.set_glow_color(c[0], c[1], c[2])
                break
        self._emit_changed()

    def _on_color_toggled(self, idx: int, checked: bool) -> None:
        if not checked and sum(self._palette_enables) <= 1:
            self._color_checkboxes[idx].setChecked(True)
            return
        self._palette_enables[idx] = checked
        self._update_palette_buttons()
        self._emit_changed()

    def _update_palette_buttons(self) -> None:
        for i, btn in enumerate(self._color_buttons):
            c = self._palette_colors[i]
            hex_c = f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}"
            enabled = self._palette_enables[i]
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {hex_c};
                    border: {'2px solid #00e5ff' if enabled else '1px solid #273142'};
                    border-radius: 15px;
                    opacity: {'1.0' if enabled else '0.35'};
                }}
            """)

    def _edit_palette_color(self, idx: int) -> None:
        c = self._palette_colors[idx]
        dlg = ColorPickerDialog((c[0], c[1], c[2]), self)
        dlg.color_selected.connect(lambda r, g, b: self._set_palette_color(idx, r, g, b))
        dlg.exec()

    def _set_palette_color(self, idx: int, r: int, g: int, b: int) -> None:
        self._palette_colors[idx] = [r, g, b]
        self._update_palette_buttons()
        self.mouse_preview.set_glow_color(r, g, b)
        self._emit_changed()

    def _on_mode_changed(self) -> None:
        code = self.mode_combo.currentData()
        self.react_container.setVisible(code == 12)
        if code in (6, 7):
            self.mouse_preview.set_glow_color(0, 229, 255)
        elif code in (13, 14):
            self.mouse_preview.set_glow_color(18, 20, 26)
        else:
            c = self._palette_colors[0]
            self.mouse_preview.set_glow_color(c[0], c[1], c[2])
        self._emit_changed()

    def load_config(self, config: Dict[str, Any]) -> None:
        self._block_signals = True
        led = config.get("lighting", {})
        mode = int(led.get("mode", 7))
        if mode == 14:  # Map legacy off ID 14 -> 13
            mode = 13
        idx = self.mode_combo.findData(mode)
        self.mode_combo.setCurrentIndex(idx if idx >= 0 else 0)

        speed = max(1, min(6, int(led.get("speed", 4))))
        self.speed_slider.setValue(speed)
        self.speed_val.setText(f"{speed} / 6")

        bright = max(1, min(5, int(led.get("brightness", 4))))
        self.bright_slider.setValue(bright)
        self.bright_val.setText(f"{bright} / 5")

        self.chk_symmetry.setChecked(bool(led.get("symmetry", False)))
        self.chk_single.setChecked(bool(led.get("single_color", False)))
        self.chk_two_way.setChecked(bool(led.get("two_way", False)))
        self.chk_overwrite.setChecked(bool(led.get("overwrite", False)))
        self.radio_ccw.setChecked(led.get("direction", "cw") == "ccw")
        self.radio_cw.setChecked(led.get("direction", "cw") != "ccw")

        colors = led.get("colors", [])
        if len(colors) >= 7:
            self._palette_colors = [list(c) for c in colors[:7]]
        enables = led.get("color_enables", [])
        if len(enables) >= 7:
            self._palette_enables = list(enables[:7])
            for i in range(7):
                self._color_checkboxes[i].setChecked(self._palette_enables[i])

        btn_react = led.get("button_response", {})
        r_ens = btn_react.get("enables", [True] * 8)
        r_types = btn_react.get("types", [0] * 8)
        for i in range(8):
            if i < len(r_ens):
                self._btn_react_enables[i].setChecked(bool(r_ens[i]))
            if i < len(r_types):
                c_idx = self._btn_react_types[i].findData(r_types[i])
                if c_idx >= 0:
                    self._btn_react_types[i].setCurrentIndex(c_idx)

        cust = led.get("custom", {})
        self.chk_custom_enable.setChecked(bool(cust.get("enabled", False)))
        e_idx = self.custom_effect_combo.findData(cust.get("effect", "keyframe_wave"))
        if e_idx >= 0:
            self.custom_effect_combo.setCurrentIndex(e_idx)
        c_spd = int(float(cust.get("speed", 1.0)) * 10)
        self.cust_speed_slider.setValue(max(2, min(30, c_spd)))
        kfs = cust.get("keyframes")
        if kfs:
            self._keyframes = [dict(k) for k in kfs]
        self._refresh_keyframe_list()

        self._update_palette_buttons()
        self._on_mode_changed()
        self._block_signals = False

    def save_config(self, config: Dict[str, Any]) -> None:
        config["lighting"] = {
            "mode": self.mode_combo.currentData(),
            "speed": self.speed_slider.value(),
            "brightness": self.bright_slider.value(),
            "symmetry": self.chk_symmetry.isChecked(),
            "single_color": self.chk_single.isChecked(),
            "two_way": self.chk_two_way.isChecked(),
            "overwrite": self.chk_overwrite.isChecked(),
            "direction": "ccw" if self.radio_ccw.isChecked() else "cw",
            "colors": [list(c) for c in self._palette_colors],
            "color_enables": list(self._palette_enables),
            "button_response": {
                "enables": [chk.isChecked() for chk in self._btn_react_enables],
                "types": [combo.currentData() for combo in self._btn_react_types],
            },
            "custom": {
                "enabled": self.chk_custom_enable.isChecked(),
                "effect": self.custom_effect_combo.currentData(),
                "speed": self.cust_speed_slider.value() / 10.0,
                "brightness": 100,
                "fps": 25,
                "keyframes": [dict(k) for k in self._keyframes],
            },
        }
