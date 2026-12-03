"""
Macro Management, OEM Preset Loader, & Recording Tab for Ant Esports GM320.
Features:
- Dual-pane layout: Macro list (with OEM shortcuts, PUBG recoil & FPS presets) + Event timeline
- Live recording of keyboard and mouse events with millisecond deltas
- Event insertion dialog supporting keyboard, mouse clicks, relative XY recoil deltas, raw HID hex, and delays
- Import/Export `.dat` OEM macro packs
- Execution cycle options (until released, until clicked again, repeat N times)
"""

import copy
from typing import List, Optional
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QGroupBox, QRadioButton,
    QButtonGroup, QSpinBox, QInputDialog, QMessageBox,
    QDialog, QComboBox, QLineEdit, QFileDialog
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent

from ant_gm320.core.macro_engine import Macro, MacroEvent, MacroRecorder
from ant_gm320.core.oem_presets import decode_oem_dat_file, load_builtin_oem_macros


class InsertEventDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Insert Macro Event")
        self.setFixedSize(340, 290)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        layout.addWidget(QLabel("Event Type:"))
        self.type_combo = QComboBox()
        self.type_combo.addItem("Key Press (Down + Up)", "key_press")
        self.type_combo.addItem("Key Down", "key_down")
        self.type_combo.addItem("Key Up", "key_up")
        self.type_combo.addItem("Mouse Click (Left/Right/Middle)", "mouse_click")
        self.type_combo.addItem("Mouse XY Offset (Recoil / Aim)", "xy_move")
        self.type_combo.addItem("Delay (ms)", "delay")
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        layout.addWidget(self.type_combo)

        self.param_label = QLabel("Key name or raw HID hex (e.g. a, space, f13, 0x68):")
        layout.addWidget(self.param_label)

        self.key_input = QLineEdit("a")
        layout.addWidget(self.key_input)

        self.mouse_combo = QComboBox()
        self.mouse_combo.addItem("Left Click", "left")
        self.mouse_combo.addItem("Right Click", "right")
        self.mouse_combo.addItem("Middle Click", "middle")
        self.mouse_combo.setVisible(False)
        layout.addWidget(self.mouse_combo)

        self.xy_row = QWidget()
        xy_h = QHBoxLayout(self.xy_row)
        xy_h.setContentsMargins(0, 0, 0, 0)
        xy_h.addWidget(QLabel("dX:"))
        self.dx_spin = QSpinBox()
        self.dx_spin.setRange(-500, 500)
        xy_h.addWidget(self.dx_spin)
        xy_h.addWidget(QLabel("dY:"))
        self.dy_spin = QSpinBox()
        self.dy_spin.setRange(-500, 500)
        self.dy_spin.setValue(6)
        xy_h.addWidget(self.dy_spin)
        self.xy_row.setVisible(False)
        layout.addWidget(self.xy_row)

        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(1, 10000)
        self.delay_spin.setValue(50)
        self.delay_spin.setSuffix(" ms")
        self.delay_spin.setVisible(False)
        layout.addWidget(self.delay_spin)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        confirm_btn = QPushButton("Insert")
        confirm_btn.setObjectName("primaryBtn")
        confirm_btn.clicked.connect(self.accept)
        btn_layout.addWidget(confirm_btn)
        layout.addLayout(btn_layout)

    def _on_type_changed(self) -> None:
        t = self.type_combo.currentData()
        self.key_input.setVisible(t in ("key_press", "key_down", "key_up"))
        self.mouse_combo.setVisible(t == "mouse_click")
        self.xy_row.setVisible(t == "xy_move")
        self.delay_spin.setVisible(t == "delay")

        if t in ("key_press", "key_down", "key_up"):
            self.param_label.setText("Key name or raw HID hex (e.g. a, space, f13, 0x68):")
        elif t == "mouse_click":
            self.param_label.setText("Mouse Button:")
        elif t == "xy_move":
            self.param_label.setText("Relative Cursor Movement (signed pixels):")
        elif t == "delay":
            self.param_label.setText("Delay Duration:")

    def get_events(self) -> List[MacroEvent]:
        t = self.type_combo.currentData()
        if t == "key_press":
            k = self.key_input.text().strip().lower() or "a"
            return [
                MacroEvent("key_down", key=k),
                MacroEvent("delay", delay_ms=25),
                MacroEvent("key_up", key=k),
            ]
        if t == "key_down":
            return [MacroEvent("key_down", key=self.key_input.text().strip().lower() or "a")]
        if t == "key_up":
            return [MacroEvent("key_up", key=self.key_input.text().strip().lower() or "a")]
        if t == "mouse_click":
            return [MacroEvent("mouse_click", button=self.mouse_combo.currentData())]
        if t == "xy_move":
            return [MacroEvent("xy_move", dx=self.dx_spin.value(), dy=self.dy_spin.value(), delay_ms=10)]
        if t == "delay":
            return [MacroEvent("delay", delay_ms=self.delay_spin.value())]
        return []


class MacroTab(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._macros: List[Macro] = []
        self._current_macro: Optional[Macro] = None
        self._recorder = MacroRecorder(self)
        self._recorder.event_recorded.connect(self._on_live_event_recorded)
        self._setup_ui()
        self.load_config(load_builtin_oem_macros())

    def _setup_ui(self) -> None:
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(20)

        # 1. Left Column: Macro List + OEM Packs
        left_card = QGroupBox("Macro Library & OEM Presets")
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(12, 18, 12, 12)
        left_layout.setSpacing(8)

        self.macro_list_widget = QListWidget()
        self.macro_list_widget.currentRowChanged.connect(self._on_macro_selected)
        left_layout.addWidget(self.macro_list_widget, 1)

        btn_row1 = QHBoxLayout()
        btn_add = QPushButton("+ New")
        btn_add.setObjectName("primaryBtn")
        btn_add.clicked.connect(self._create_macro)
        btn_clone = QPushButton("Clone")
        btn_clone.clicked.connect(self._clone_macro)
        btn_del = QPushButton("Delete")
        btn_del.setObjectName("dangerBtn")
        btn_del.clicked.connect(self._delete_macro)
        btn_row1.addWidget(btn_add)
        btn_row1.addWidget(btn_clone)
        btn_row1.addWidget(btn_del)
        left_layout.addLayout(btn_row1)

        btn_row2 = QHBoxLayout()
        btn_import_dat = QPushButton("Import .dat")
        btn_import_dat.clicked.connect(self._import_dat_pack)
        btn_restore_oem = QPushButton("Load OEM Packs")
        btn_restore_oem.clicked.connect(self._restore_oem_macros)
        btn_row2.addWidget(btn_import_dat)
        btn_row2.addWidget(btn_restore_oem)
        left_layout.addLayout(btn_row2)

        self.btn_record = QPushButton("● Start Recording")
        self.btn_record.setFixedHeight(36)
        self.btn_record.setCursor(Qt.PointingHandCursor)
        self.btn_record.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1a2230, stop:1 #243044);
                border: 1px solid #ff3366;
                color: #ff3366;
                font-weight: 700;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(255, 51, 102, 0.2);
            }
        """)
        self.btn_record.clicked.connect(self._toggle_recording)
        left_layout.addWidget(self.btn_record)

        main_layout.addWidget(left_card, 3)

        # 2. Middle Column: Event Timeline
        mid_card = QGroupBox("Event Sequence & Timings")
        mid_layout = QVBoxLayout(mid_card)
        mid_layout.setContentsMargins(12, 18, 12, 12)
        mid_layout.setSpacing(8)

        self.event_list_widget = QListWidget()
        self.event_list_widget.itemDoubleClicked.connect(self._edit_event_delay)
        mid_layout.addWidget(self.event_list_widget, 1)

        timeline_tools = QHBoxLayout()
        btn_insert = QPushButton("+ Insert Event")
        btn_insert.clicked.connect(self._insert_event)
        btn_up = QPushButton("▲ Up")
        btn_up.clicked.connect(self._move_event_up)
        btn_down = QPushButton("▼ Down")
        btn_down.clicked.connect(self._move_event_down)
        btn_remove_ev = QPushButton("✕ Remove")
        btn_remove_ev.clicked.connect(self._remove_event)

        timeline_tools.addWidget(btn_insert)
        timeline_tools.addWidget(btn_up)
        timeline_tools.addWidget(btn_down)
        timeline_tools.addWidget(btn_remove_ev)
        mid_layout.addLayout(timeline_tools)

        main_layout.addWidget(mid_card, 4)

        # 3. Right Column: Execution Cycle & Sandbox
        right_card = QGroupBox("Cycle Mode & Testing")
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(14, 18, 14, 14)
        right_layout.setSpacing(14)

        cycle_label = QLabel("Execution Cycle Mode:")
        cycle_label.setStyleSheet("font-weight: 700; color: #00e5ff;")
        right_layout.addWidget(cycle_label)

        self.cycle_group = QButtonGroup(self)
        self.radio_until_release = QRadioButton("Cycle until the key released")
        self.radio_until_click = QRadioButton("Cycle until the key clicked again")
        self.radio_repeat_count = QRadioButton("Specified cycle times:")

        self.radio_until_release.setChecked(True)
        self.cycle_group.addButton(self.radio_until_release, 0)
        self.cycle_group.addButton(self.radio_until_click, 1)
        self.cycle_group.addButton(self.radio_repeat_count, 2)
        self.cycle_group.idClicked.connect(self._on_cycle_mode_changed)

        right_layout.addWidget(self.radio_until_release)
        right_layout.addWidget(self.radio_until_click)

        repeat_h = QHBoxLayout()
        repeat_h.addWidget(self.radio_repeat_count)
        self.repeat_spin = QSpinBox()
        self.repeat_spin.setRange(1, 1000)
        self.repeat_spin.setValue(3)
        self.repeat_spin.setFixedWidth(80)
        self.repeat_spin.valueChanged.connect(self._on_repeat_count_changed)
        repeat_h.addWidget(self.repeat_spin)
        right_layout.addLayout(repeat_h)

        test_label = QLabel("Interactive Macro Test Sandbox:")
        test_label.setStyleSheet("font-weight: 700; color: #f0f6fc;")
        right_layout.addWidget(test_label)

        self.test_box = QLineEdit()
        self.test_box.setPlaceholderText("Click here to test typing or live recording...")
        self.test_box.setFixedHeight(38)
        right_layout.addWidget(self.test_box)

        btn_run_test = QPushButton("▶ Run Macro in Sandbox")
        btn_run_test.setFixedHeight(34)
        btn_run_test.clicked.connect(self._run_macro_in_sandbox)
        right_layout.addWidget(btn_run_test)

        right_layout.addStretch(1)
        main_layout.addWidget(right_card, 3)

    def _import_dat_pack(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import OEM Macro Pack", "", "OEM Macro Pack (*.dat);;All Files (*)"
        )
        if not path:
            return
        loaded = decode_oem_dat_file(path, category="Imported .dat")
        if not loaded:
            QMessageBox.warning(self, "Import .dat", "No valid macros found in file.")
            return
        existing = {m.name for m in self._macros}
        for m in loaded:
            if m.name not in existing:
                self._macros.append(m)
                existing.add(m.name)
        self._refresh_macro_list()
        self.changed.emit()

    def _restore_oem_macros(self) -> None:
        existing = {m.name for m in self._macros}
        for d in load_builtin_oem_macros():
            m = Macro.from_dict(d)
            if m.name not in existing:
                self._macros.append(m)
                existing.add(m.name)
        self._refresh_macro_list()
        self.changed.emit()

    def _refresh_macro_list(self) -> None:
        self.macro_list_widget.clear()
        for m in self._macros:
            label = f"[{m.category}] {m.name}" if m.category and m.category != "Custom" else m.name
            self.macro_list_widget.addItem(label)
        if self._macros:
            self.macro_list_widget.setCurrentRow(0)

    def _on_macro_selected(self, row: int) -> None:
        if 0 <= row < len(self._macros):
            self._current_macro = self._macros[row]
            self._display_events(self._current_macro)
            self._update_cycle_options(self._current_macro)

    def _display_events(self, macro: Macro) -> None:
        self.event_list_widget.clear()
        for e in macro.events:
            item = QListWidgetItem(e.display_text())
            if e.event_type == "delay":
                item.setForeground(Qt.darkGray)
            elif e.event_type in ("mouse_click", "mouse_down", "mouse_up", "xy_move"):
                item.setForeground(Qt.cyan)
            else:
                item.setForeground(Qt.white)
            self.event_list_widget.addItem(item)

    def _update_cycle_options(self, macro: Macro) -> None:
        if macro.cycle_mode == "until_released":
            self.radio_until_release.setChecked(True)
        elif macro.cycle_mode == "until_clicked_again":
            self.radio_until_click.setChecked(True)
        else:
            self.radio_repeat_count.setChecked(True)
        self.repeat_spin.setValue(macro.repeat_count)

    def _on_cycle_mode_changed(self, mode_id: int) -> None:
        if not self._current_macro:
            return
        self._current_macro.cycle_mode = {
            0: "until_released",
            1: "until_clicked_again",
            2: "repeat_count",
        }.get(mode_id, "until_released")
        self.changed.emit()

    def _on_repeat_count_changed(self, val: int) -> None:
        if self._current_macro:
            self._current_macro.repeat_count = val
            self.changed.emit()

    def _create_macro(self) -> None:
        name, ok = QInputDialog.getText(self, "New Macro", "Enter macro name:")
        if ok and name.strip():
            self._macros.append(Macro(name=name.strip()))
            self._refresh_macro_list()
            self.macro_list_widget.setCurrentRow(len(self._macros) - 1)
            self.changed.emit()

    def _clone_macro(self) -> None:
        if not self._current_macro:
            return
        new_m = copy.deepcopy(self._current_macro)
        new_m.name += " (Copy)"
        new_m.category = "Custom"
        self._macros.append(new_m)
        self._refresh_macro_list()
        self.macro_list_widget.setCurrentRow(len(self._macros) - 1)
        self.changed.emit()

    def _delete_macro(self) -> None:
        if not self._current_macro:
            return
        if len(self._macros) <= 1:
            QMessageBox.information(self, "Macro", "At least one macro must remain.")
            return
        self._macros.remove(self._current_macro)
        self._refresh_macro_list()
        self.changed.emit()

    def _toggle_recording(self) -> None:
        if not self._current_macro:
            return
        if not self._recorder.is_recording:
            self._current_macro.events.clear()
            self.event_list_widget.clear()
            self._recorder.start_recording()
            self.btn_record.setText("■ Stop Recording")
            self.test_box.setFocus()
        else:
            self._current_macro.events = self._recorder.stop_recording()
            self._display_events(self._current_macro)
            self.btn_record.setText("● Start Recording")
            self.changed.emit()

    def _on_live_event_recorded(self, ev: MacroEvent) -> None:
        if self._current_macro:
            self._current_macro.events.append(ev)
            self._display_events(self._current_macro)
            self.event_list_widget.scrollToBottom()

    def keyPressEvent(self, event: QKeyEvent):
        if self._recorder.is_recording:
            k = event.text().strip() or event.keyCombination().key().name
            self._recorder.record_key_event("key_down", k)
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent):
        if self._recorder.is_recording:
            k = event.text().strip() or event.keyCombination().key().name
            self._recorder.record_key_event("key_up", k)
        super().keyReleaseEvent(event)

    def _insert_event(self) -> None:
        if not self._current_macro:
            return
        dlg = InsertEventDialog(self)
        if dlg.exec() == QDialog.Accepted:
            new_events = dlg.get_events()
            row = self.event_list_widget.currentRow()
            if row < 0:
                self._current_macro.events.extend(new_events)
            else:
                for idx, ev in enumerate(new_events):
                    self._current_macro.events.insert(row + 1 + idx, ev)
            self._display_events(self._current_macro)
            self.changed.emit()

    def _move_event_up(self) -> None:
        if not self._current_macro:
            return
        row = self.event_list_widget.currentRow()
        if row > 0:
            e = self._current_macro.events.pop(row)
            self._current_macro.events.insert(row - 1, e)
            self._display_events(self._current_macro)
            self.event_list_widget.setCurrentRow(row - 1)
            self.changed.emit()

    def _move_event_down(self) -> None:
        if not self._current_macro:
            return
        row = self.event_list_widget.currentRow()
        if 0 <= row < len(self._current_macro.events) - 1:
            e = self._current_macro.events.pop(row)
            self._current_macro.events.insert(row + 1, e)
            self._display_events(self._current_macro)
            self.event_list_widget.setCurrentRow(row + 1)
            self.changed.emit()

    def _remove_event(self) -> None:
        if not self._current_macro:
            return
        row = self.event_list_widget.currentRow()
        if 0 <= row < len(self._current_macro.events):
            self._current_macro.events.pop(row)
            self._display_events(self._current_macro)
            self.changed.emit()

    def _edit_event_delay(self, item: QListWidgetItem) -> None:
        row = self.event_list_widget.row(item)
        if self._current_macro and 0 <= row < len(self._current_macro.events):
            ev = self._current_macro.events[row]
            if ev.event_type == "delay":
                val, ok = QInputDialog.getInt(self, "Edit Delay", "Delay in ms:", ev.delay_ms, 1, 10000)
                if ok:
                    ev.delay_ms = val
                    item.setText(ev.display_text())
                    self.changed.emit()

    def _run_macro_in_sandbox(self) -> None:
        if not self._current_macro:
            return
        parts = []
        for e in self._current_macro.events:
            if e.event_type == "key_down":
                parts.append(e.key.upper())
            elif e.event_type in ("mouse_click", "mouse_down"):
                parts.append(f"[{e.button.upper()}]")
            elif e.event_type == "xy_move":
                parts.append(f"[XY {e.dx:+d},{e.dy:+d}]")
        self.test_box.setText(" ".join(parts))

    def load_config(self, config_macros: List[dict]) -> None:
        if config_macros:
            self._macros = [Macro.from_dict(m) for m in config_macros]
            self._refresh_macro_list()

    def get_macros(self) -> List[dict]:
        return [m.to_dict() for m in self._macros]

    def get_macro_names(self) -> List[str]:
        return [m.name for m in self._macros]
