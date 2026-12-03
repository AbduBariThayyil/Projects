"""
Main Window for Ant Esports GM320 Linux Native Application.
Orchestrates tab navigation, profile switching, multi-profile EEPROM flashing,
live custom lighting & audio sync, zero-polling kernel uevent monitoring,
and background event daemon + system tray controls.
"""

import os
import socket
from typing import Dict, List
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QStackedWidget, QFileDialog, QMessageBox,
    QFrame, QButtonGroup, QInputDialog, QDialog, QCheckBox,
    QListWidget, QLineEdit, QComboBox, QSystemTrayIcon, QMenu
)
from PySide6.QtCore import Qt, QSocketNotifier, QTimer
from PySide6.QtGui import QIcon, QAction

from ant_gm320.core.driver import GM320Driver
from ant_gm320.core.config import ConfigManager
from ant_gm320.core.audio_sync import AudioSyncWorker
from ant_gm320.core.lighting_engine import CustomLightingWorker
from ant_gm320.core.daemon import GM320EventDaemon
from ant_gm320.core.macro_engine import Macro
from ant_gm320.ui.theme import STYLE_SHEET
from ant_gm320.ui.button_tab import ButtonTab
from ant_gm320.ui.macro_tab import MacroTab
from ant_gm320.ui.performance_tab import PerformanceTab
from ant_gm320.ui.backlight_tab import BacklightTab
from ant_gm320.ui.music_tab import MusicTab

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")
APP_ICON_PATH = os.path.join(ASSETS_DIR, "app_icon.png")


class DaemonSettingsDialog(QDialog):
    """Dialog for configuring background daemon, tray behavior, and X11 auto-profile rules."""

    def __init__(self, config_mgr: ConfigManager, daemon: GM320EventDaemon, parent=None):
        super().__init__(parent)
        self.config_mgr = config_mgr
        self.daemon = daemon
        self.setWindowTitle("Background Daemon, Tray & Auto-Profiles")
        self.setFixedSize(480, 380)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        self.chk_daemon = QCheckBox("Enable Zero-Polling Background Daemon (FF00 events, Live LED Toggle, Linux cmds)")
        self.chk_daemon.setChecked(bool(config_mgr.daemon.get("enabled", False)))
        layout.addWidget(self.chk_daemon)

        self.chk_tray = QCheckBox("Minimize to System Tray instead of quitting when closing window")
        self.chk_tray.setChecked(bool(config_mgr.daemon.get("start_minimized", False)))
        layout.addWidget(self.chk_tray)

        layout.addWidget(QLabel("Window-Focus Auto-Profile Rules (X11 _NET_ACTIVE_WINDOW):"))
        self.rules_list = QListWidget()
        layout.addWidget(self.rules_list, 1)

        add_row = QHBoxLayout()
        self.match_input = QLineEdit()
        self.match_input.setPlaceholderText("App / WM_CLASS / Title substring (e.g. cs2, firefox)")
        add_row.addWidget(self.match_input, 1)

        self.prof_combo = QComboBox()
        for pname in config_mgr.profiles.keys():
            self.prof_combo.addItem(pname, pname)
        add_row.addWidget(self.prof_combo)

        btn_add = QPushButton("+ Add Rule")
        btn_add.clicked.connect(self._add_rule)
        add_row.addWidget(btn_add)

        btn_del = QPushButton("Remove")
        btn_del.clicked.connect(self._remove_rule)
        add_row.addWidget(btn_del)
        layout.addLayout(add_row)

        btn_row = QHBoxLayout()
        btn_test_led = QPushButton("Toggle LED Live Now")
        btn_test_led.clicked.connect(lambda: self.daemon.toggle_led_live())
        btn_row.addWidget(btn_test_led)
        btn_row.addStretch()
        btn_save = QPushButton("Save & Close")
        btn_save.setObjectName("primaryBtn")
        btn_save.clicked.connect(self._save_and_close)
        btn_row.addWidget(btn_save)
        layout.addLayout(btn_row)

        self._rules = list(config_mgr.daemon.get("auto_profile_rules", []))
        self._refresh_rules()

    def _refresh_rules(self) -> None:
        self.rules_list.clear()
        for r in self._rules:
            self.rules_list.addItem(f"When window matches '{r.get('match')}' -> {r.get('profile')}")

    def _add_rule(self) -> None:
        m = self.match_input.text().strip()
        p = self.prof_combo.currentData()
        if m and p:
            self._rules.append({"match": m, "profile": p})
            self.match_input.clear()
            self._refresh_rules()

    def _remove_rule(self) -> None:
        row = self.rules_list.currentRow()
        if 0 <= row < len(self._rules):
            self._rules.pop(row)
            self._refresh_rules()

    def _save_and_close(self) -> None:
        self.config_mgr.daemon["enabled"] = self.chk_daemon.isChecked()
        self.config_mgr.daemon["start_minimized"] = self.chk_tray.isChecked()
        self.config_mgr.daemon["auto_profile_rules"] = list(self._rules)
        self.config_mgr.save()
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self, start_minimized: bool = False):
        super().__init__()
        self.setWindowTitle("Ant Esports GM320 RGB - Gaming Mouse Master Control")
        if os.path.exists(APP_ICON_PATH):
            self.setWindowIcon(QIcon(APP_ICON_PATH))
        self.resize(1040, 770)
        self.setMinimumSize(940, 680)
        self.setStyleSheet(STYLE_SHEET)

        self.driver = GM320Driver()
        self.config_mgr = ConfigManager()
        self.audio_worker = AudioSyncWorker(self.driver, self)
        self.lighting_worker = CustomLightingWorker(self.driver, self)
        self.daemon = GM320EventDaemon(self.driver, self.config_mgr, self.lighting_worker, self)

        self._uevent_sock = None
        self._uevent_notifier = None
        self._tray_icon = None
        self._force_quit = False
        self._has_unapplied_changes = False

        self._setup_ui()
        self._setup_worker_connections()
        self._setup_uevent_monitor()
        self._setup_tray_icon()

        self._load_active_profile()

        if self.config_mgr.daemon.get("enabled") or start_minimized:
            self.daemon.start()
            self._update_daemon_pill()

    def _setup_ui(self) -> None:
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Header Bar
        header = QFrame()
        header.setObjectName("app_header")
        header.setFixedHeight(64)
        header.setStyleSheet("QFrame#app_header { background-color: #0b0e14; border-bottom: 1px solid #1c2432; }")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 0, 20, 0)
        h_layout.setSpacing(14)

        brand_v = QVBoxLayout()
        brand_v.setSpacing(1)
        brand_title = QLabel("ANT ESPORTS")
        brand_title.setStyleSheet("font-size: 17px; font-weight: 900; letter-spacing: 2px; color: #ffffff;")
        brand_sub = QLabel("GM320 RGB  |  NATIVE LINUX CONTROLLER")
        brand_sub.setStyleSheet("font-size: 11px; font-weight: 700; letter-spacing: 1.2px; color: #00e5ff;")
        brand_v.addWidget(brand_title)
        brand_v.addWidget(brand_sub)
        h_layout.addLayout(brand_v)
        h_layout.addSpacing(12)

        self.nav_group = QButtonGroup(self)
        nav_items = [
            ("Button", 0),
            ("Macro", 1),
            ("Performance", 2),
            ("Backlight", 3),
            ("♫ Music Sync", 4),
        ]
        nav_h = QHBoxLayout()
        nav_h.setSpacing(4)
        for label, idx in nav_items:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setFixedHeight(38)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    color: #8b949e;
                    border: none;
                    border-bottom: 3px solid transparent;
                    border-radius: 0;
                    padding: 0 14px;
                    font-size: 13px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    color: #ffffff;
                    background-color: rgba(255, 255, 255, 0.04);
                }
                QPushButton:checked {
                    color: #00e5ff;
                    border-bottom: 3px solid #00e5ff;
                    background-color: rgba(0, 229, 255, 0.08);
                }
            """)
            self.nav_group.addButton(btn, idx)
            nav_h.addWidget(btn)
        self.nav_group.idClicked.connect(lambda idx: self.stack.setCurrentIndex(idx))
        h_layout.addLayout(nav_h)
        h_layout.addStretch(1)

        # Daemon & Tray Settings Button
        self.btn_daemon = QPushButton("Daemon: Off")
        self.btn_daemon.setFixedHeight(28)
        self.btn_daemon.setCursor(Qt.PointingHandCursor)
        self.btn_daemon.setToolTip("Configure background daemon, live LED toggle, Linux commands & auto-profiles")
        self.btn_daemon.clicked.connect(self._open_daemon_dialog)
        h_layout.addWidget(self.btn_daemon)

        # USB Status Pill (Clickable to manually rescan if needed)
        self.status_pill = QPushButton("○ Mouse Disconnected")
        self.status_pill.setFixedHeight(28)
        self.status_pill.setCursor(Qt.PointingHandCursor)
        self.status_pill.clicked.connect(self._check_device_status)
        h_layout.addWidget(self.status_pill)
        root_layout.addWidget(header)

        # 2. Content Stack
        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background-color: #0d1117;")

        self.button_tab = ButtonTab()
        self.macro_tab = MacroTab()
        self.perf_tab = PerformanceTab()
        self.backlight_tab = BacklightTab()
        self.music_tab = MusicTab()

        self.stack.addWidget(self.button_tab)
        self.stack.addWidget(self.macro_tab)
        self.stack.addWidget(self.perf_tab)
        self.stack.addWidget(self.backlight_tab)
        self.stack.addWidget(self.music_tab)

        self.button_tab.changed.connect(self._mark_changed)
        self.perf_tab.changed.connect(self._mark_changed)
        self.backlight_tab.changed.connect(self._mark_changed)
        self.macro_tab.changed.connect(self._on_macros_changed)
        root_layout.addWidget(self.stack, 1)

        # 3. Footer Profile & Apply Bar
        footer = QFrame()
        footer.setObjectName("app_footer")
        footer.setFixedHeight(72)
        footer.setStyleSheet("QFrame#app_footer { background-color: #0b0e14; border-top: 1px solid #1c2432; }")
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(20, 0, 20, 0)
        f_layout.setSpacing(12)

        prof_label = QLabel("Profiles:")
        prof_label.setStyleSheet("color: #8b949e; font-weight: 700; font-size: 11px; text-transform: uppercase;")
        f_layout.addWidget(prof_label)

        self.profile_buttons_layout = QHBoxLayout()
        self.profile_buttons_layout.setSpacing(6)
        self.profile_group = QButtonGroup(self)
        self.profile_group.idClicked.connect(self._on_profile_button_clicked)
        f_layout.addLayout(self.profile_buttons_layout)

        btn_new_prof = QPushButton("+")
        btn_new_prof.setFixedSize(28, 28)
        btn_new_prof.setToolTip("Add new profile")
        btn_new_prof.clicked.connect(self._create_profile)
        f_layout.addWidget(btn_new_prof)

        f_layout.addSpacing(8)
        btn_import = QPushButton("Import")
        btn_import.clicked.connect(self._import_profile)
        btn_export = QPushButton("Export")
        btn_export.clicked.connect(self._export_profile)
        btn_reset = QPushButton("Reset")
        btn_reset.clicked.connect(self._reset_defaults)
        f_layout.addWidget(btn_import)
        f_layout.addWidget(btn_export)
        f_layout.addWidget(btn_reset)

        f_layout.addStretch(1)
        self.feedback_lbl = QLabel("")
        self.feedback_lbl.setStyleSheet("color: #00f59b; font-weight: 600; font-size: 12px;")
        f_layout.addWidget(self.feedback_lbl)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setFixedSize(84, 36)
        self.btn_cancel.clicked.connect(self._load_active_profile)
        f_layout.addWidget(self.btn_cancel)

        self.btn_apply = QPushButton("Apply Changes")
        self.btn_apply.setObjectName("primaryBtn")
        self.btn_apply.setFixedSize(140, 36)
        self.btn_apply.clicked.connect(self._apply_to_mouse)
        f_layout.addWidget(self.btn_apply)

        root_layout.addWidget(footer)
        self._select_tab(0)
        self._rebuild_profile_buttons()
        self._update_daemon_pill()

    def _select_tab(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        btn = self.nav_group.button(idx)
        if btn:
            btn.setChecked(True)

    def _mark_changed(self) -> None:
        self._has_unapplied_changes = True
        self.btn_apply.setText("Apply Changes *")

    def _on_macros_changed(self) -> None:
        self.button_tab.set_available_macros(self.macro_tab.get_macro_names())
        self._mark_changed()

    def _rebuild_profile_buttons(self) -> None:
        for btn in self.profile_group.buttons():
            self.profile_group.removeButton(btn)
            btn.deleteLater()

        for idx, name in enumerate(self.config_mgr.profiles.keys()):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setFixedHeight(30)
            btn.setMinimumWidth(72)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #161b24;
                    border: 1px solid #273142;
                    border-radius: 6px;
                    color: #8b949e;
                    padding: 0 10px;
                    font-weight: 600;
                    font-size: 11px;
                }
                QPushButton:checked {
                    border: 1px solid #00e5ff;
                    color: #00e5ff;
                    background-color: rgba(0, 229, 255, 0.12);
                }
            """)
            if name == self.config_mgr.active_profile_name:
                btn.setChecked(True)
            self.profile_group.addButton(btn, idx)
            self.profile_buttons_layout.addWidget(btn)

    def _on_profile_button_clicked(self, idx: int) -> None:
        btn = self.profile_group.button(idx)
        if btn:
            name = btn.text()
            self.config_mgr.set_active_profile(name)
            self._load_active_profile()
            self._show_feedback(f"Switched to '{name}'")

    def _load_active_profile(self) -> None:
        prof = self.config_mgr.current_profile
        self.macro_tab.load_config(self.config_mgr.macros)
        self.button_tab.set_available_macros(self.macro_tab.get_macro_names())
        self.button_tab.load_config(prof)
        self.perf_tab.load_config(prof)
        self.backlight_tab.load_config(prof)
        self._has_unapplied_changes = False
        self.btn_apply.setText("Apply Changes")

    def _create_profile(self) -> None:
        name, ok = QInputDialog.getText(self, "New Profile", "Enter new profile name:")
        if ok and name.strip():
            self.config_mgr.add_profile(name.strip(), clone_from=self.config_mgr.active_profile_name)
            self._rebuild_profile_buttons()
            self._load_active_profile()
            self._show_feedback(f"Created profile '{name.strip()}'")

    def _import_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Profile or Config", "",
            "All Supported (*.json *.ini *.dat);;OEM INI (*.ini);;OEM Macro Pack (*.dat);;JSON (*.json)"
        )
        if path:
            ok, msg = self.config_mgr.import_profile(path)
            if ok:
                self._rebuild_profile_buttons()
                self._load_active_profile()
                self._show_feedback(msg)
            else:
                QMessageBox.warning(self, "Import Failed", msg)

    def _export_profile(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Profile", f"{self.config_mgr.active_profile_name}.json",
            "JSON Profiles (*.json);;OEM INI Files (*.ini);;All Files (*)"
        )
        if path:
            self.config_mgr.export_profile(path)
            self._show_feedback(f"Saved {os.path.basename(path)}")

    def _reset_defaults(self) -> None:
        ret = QMessageBox.question(
            self, "Reset Defaults",
            "Reset all mouse profiles & settings to OEM factory defaults?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ret == QMessageBox.Yes:
            self.config_mgr.reset_to_defaults(reset_macros=True)
            self._rebuild_profile_buttons()
            self._load_active_profile()
            self._show_feedback("OEM factory defaults restored")

    def _apply_to_mouse(self) -> None:
        prof = self.config_mgr.current_profile
        self.button_tab.save_config(prof)
        self.perf_tab.save_config(prof)
        self.backlight_tab.save_config(prof)
        self.config_mgr.macros = self.macro_tab.get_macros()
        self.config_mgr.save()

        self.btn_apply.setEnabled(False)
        self.btn_apply.setText("Writing EEPROM...")
        self.feedback_lbl.setText("Flashing firmware blocks...")
        QTimer.singleShot(25, self._do_hardware_flash)

    def _do_hardware_flash(self) -> None:
        prof_names = list(self.config_mgr.profiles.keys())
        all_profs = [self.config_mgr.profiles[k] for k in prof_names]
        active_idx = prof_names.index(self.config_mgr.active_profile_name) if self.config_mgr.active_profile_name in prof_names else 0
        macro_objs = [Macro.from_dict(m) for m in self.config_mgr.macros]

        ok, msg = self.driver.apply_configuration(
            self.config_mgr.current_profile,
            all_profiles=all_profs,
            active_profile_idx=active_idx,
            macros=macro_objs,
        )
        self.btn_apply.setEnabled(True)
        self.btn_apply.setText("Apply Changes")

        if ok:
            self._has_unapplied_changes = False
            self._show_feedback("✓ Settings burned to mouse EEPROM!")
        else:
            self.feedback_lbl.setText("")
            QMessageBox.warning(self, "Mouse Flash Error", msg)

    def _show_feedback(self, text: str) -> None:
        self.feedback_lbl.setText(text)
        QTimer.singleShot(3500, lambda: self.feedback_lbl.setText(""))

    def _setup_worker_connections(self) -> None:
        self.music_tab.sync_toggled.connect(self._handle_audio_sync_toggled)
        self.music_tab.mode_changed.connect(self.audio_worker.set_mode)
        self.music_tab.gain_changed.connect(self.audio_worker.set_gain)
        self.music_tab.colors_changed.connect(self.audio_worker.set_colors)
        self.audio_worker.metrics_updated.connect(self.music_tab.handle_audio_metrics)
        self.audio_worker.beat_detected.connect(self.music_tab.handle_beat_detected)

        self.backlight_tab.custom_stream_toggled.connect(self._handle_custom_lighting_toggled)
        self.backlight_tab.live_lighting_requested.connect(self._send_live_lighting)
        self.lighting_worker.frame_emitted.connect(
            lambda r, g, b: self.backlight_tab.mouse_preview.set_glow_color(r, g, b)
        )

        self.daemon.profile_auto_switched.connect(self._on_daemon_profile_switched)
        self.daemon.led_toggled.connect(
            lambda is_off: self._show_feedback("LEDs Toggled OFF" if is_off else "LEDs Restored ON")
        )

    def _handle_audio_sync_toggled(self, active: bool) -> None:
        if active:
            if self.lighting_worker.isRunning():
                self.lighting_worker.stop()
            if not self.audio_worker.isRunning():
                self.audio_worker.start()
        elif self.audio_worker.isRunning():
            self.audio_worker.stop()

    def _handle_custom_lighting_toggled(self, active: bool) -> None:
        prof = self.config_mgr.current_profile
        self.backlight_tab.save_config(prof)
        if active:
            if self.audio_worker.isRunning():
                self.music_tab.set_sync_active(False)
                self.audio_worker.stop()
            self.lighting_worker.configure(
                prof.get("lighting", {}).get("custom", {}),
                prof.get("dpi", {}),
            )
            if not self.lighting_worker.isRunning():
                self.lighting_worker.start()
        elif self.lighting_worker.isRunning():
            self.lighting_worker.stop()

    def _send_live_lighting(self, led_cfg: Dict) -> None:
        ok = self.driver.send_live_lighting(
            mode=int(led_cfg.get("mode", 7)),
            speed=int(led_cfg.get("speed", 4)),
            brightness=int(led_cfg.get("brightness", 4)),
            symmetry=bool(led_cfg.get("symmetry", False)),
            direction_ccw=led_cfg.get("direction", "cw") == "ccw",
            single_color=bool(led_cfg.get("single_color", False)),
        )
        self._show_feedback("Sent live preview (0x13)" if ok else "Mouse not connected for live preview")

    def _on_daemon_profile_switched(self, pname: str) -> None:
        self._rebuild_profile_buttons()
        self._load_active_profile()
        self._show_feedback(f"Auto-switched -> {pname}")

    def _open_daemon_dialog(self) -> None:
        dlg = DaemonSettingsDialog(self.config_mgr, self.daemon, self)
        if dlg.exec() == QDialog.Accepted:
            if self.config_mgr.daemon.get("enabled"):
                self.daemon.start()
            else:
                self.daemon.stop()
            self._update_daemon_pill()

    def _update_daemon_pill(self) -> None:
        active = self.daemon.is_active
        self.btn_daemon.setText("Daemon: Active" if active else "Daemon: Off")
        self.btn_daemon.setStyleSheet(
            "background-color: rgba(0, 229, 255, 0.14); color: #00e5ff; border: 1px solid #00e5ff; border-radius: 14px; padding: 0 10px; font-size: 11px; font-weight: 700;"
            if active
            else "background-color: #161b24; color: #8b949e; border: 1px solid #273142; border-radius: 14px; padding: 0 10px; font-size: 11px; font-weight: 700;"
        )

    def _setup_uevent_monitor(self) -> None:
        """Listen on Linux kernel NETLINK_KOBJECT_UEVENT socket (zero CPU polling!)."""
        self._check_device_status()
        try:
            sock = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK, 15)
            sock.bind((os.getpid(), 1))
            self._uevent_sock = sock
            self._uevent_notifier = QSocketNotifier(sock.fileno(), QSocketNotifier.Type.Read, self)
            self._uevent_notifier.activated.connect(self._on_kernel_uevent)
        except OSError:
            self._uevent_sock = None

    def _on_kernel_uevent(self, _fd: int) -> None:
        if not self._uevent_sock:
            return
        usb_or_hid = False
        try:
            while True:
                pkt = self._uevent_sock.recv(4096)
                if not pkt:
                    break
                if b"hidraw" in pkt or b"30fa" in pkt.lower() or b"usb" in pkt:
                    usb_or_hid = True
        except BlockingIOError:
            pass
        except OSError:
            return
        if usb_or_hid:
            QTimer.singleShot(150, self._handle_hotplug_refresh)

    def _handle_hotplug_refresh(self) -> None:
        self._check_device_status()
        if self.daemon.is_active:
            self.daemon.reattach_hid()

    def _check_device_status(self) -> None:
        self.driver.find_device()
        status, path = self.driver.get_status()
        if status == "ok":
            self.status_pill.setText(f"● Connected ({path})")
            self.status_pill.setToolTip(f"Ready on {path} (Click to rescan)")
            self.status_pill.setStyleSheet("background-color: rgba(0, 245, 155, 0.12); color: #00f59b; border: 1px solid rgba(0, 245, 155, 0.3); border-radius: 14px; padding: 0 12px; font-size: 11px; font-weight: 700;")
        elif status == "permission_denied":
            self.status_pill.setText(f"⚠ Permission Denied ({path})")
            self.status_pill.setToolTip("Install udev rule via: ant-gm320 --install-udev")
            self.status_pill.setStyleSheet("background-color: rgba(255, 179, 0, 0.15); color: #ffb300; border: 1px solid rgba(255, 179, 0, 0.4); border-radius: 14px; padding: 0 12px; font-size: 11px; font-weight: 700;")
        else:
            self.status_pill.setText("○ Mouse Disconnected")
            self.status_pill.setToolTip("Connect GM320 USB mouse (Click to rescan)")
            self.status_pill.setStyleSheet("background-color: rgba(255, 51, 102, 0.12); color: #ff3366; border: 1px solid rgba(255, 51, 102, 0.3); border-radius: 14px; padding: 0 12px; font-size: 11px; font-weight: 700;")

    def _setup_tray_icon(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon(APP_ICON_PATH) if os.path.exists(APP_ICON_PATH) else self.windowIcon()
        tray = QSystemTrayIcon(icon, self)
        tray.setToolTip("Ant Esports GM320 RGB")

        menu = QMenu(self)
        act_show = QAction("Show Window", self)
        act_show.triggered.connect(lambda: (self.showNormal(), self.raise_(), self.activateWindow()))
        menu.addAction(act_show)

        act_led = QAction("Toggle LEDs On/Off", self)
        act_led.triggered.connect(lambda: self.daemon.toggle_led_live())
        menu.addAction(act_led)

        menu.addSeparator()
        act_quit = QAction("Exit Controller", self)
        act_quit.triggered.connect(self._quit_completely)
        menu.addAction(act_quit)

        tray.setContextMenu(menu)
        tray.activated.connect(
            lambda reason: self.showNormal() if reason == QSystemTrayIcon.ActivationReason.Trigger else None
        )
        tray.show()
        self._tray_icon = tray

    def _quit_completely(self) -> None:
        self._force_quit = True
        self.close()

    def closeEvent(self, event) -> None:
        if (
            not self._force_quit
            and self.config_mgr.daemon.get("start_minimized")
            and self._tray_icon is not None
            and self._tray_icon.isVisible()
        ):
            self.hide()
            event.ignore()
            return

        if self.audio_worker.isRunning():
            self.audio_worker.stop()
        if self.lighting_worker.isRunning():
            self.lighting_worker.stop()
        self.daemon.stop()
        if self._uevent_notifier:
            self._uevent_notifier.setEnabled(False)
        if self._uevent_sock:
            try:
                self._uevent_sock.close()
            except OSError:
                pass
        try:
            self.driver.restore_hardware_mode()
        except Exception:
            pass
        super().closeEvent(event)
