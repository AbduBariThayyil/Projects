"""
Main entry point for Ant Esports GM320 Gaming Mouse Master Control.
Supports standard GUI launch, background --daemon tray mode, --toggle-led live toggle,
and --udev / --install-udev rules management.
"""

import argparse
import os
import shlex
import signal
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QSocketNotifier
from PySide6.QtGui import QIcon

from ant_gm320.core.config import ConfigManager
from ant_gm320.core.daemon import GM320EventDaemon
from ant_gm320.core.driver import GM320Driver
from ant_gm320.ui.main_window import MainWindow

ASSET_ICON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "mouse_transparent.png")
UDEV_RULE = 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="30fa", MODE="0666", TAG+="uaccess"'
UDEV_RULE_PATH = "/etc/udev/rules.d/99-ant-gm320.rules"


def print_udev_rule() -> None:
    """Print the standard udev rule for Ant Esports GM320."""
    print(UDEV_RULE)


def install_udev_rule() -> int:
    """Install the udev rule to /etc/udev/rules.d/99-ant-gm320.rules."""
    print(f"Installing udev rule to {UDEV_RULE_PATH}...")
    try:
        with open(UDEV_RULE_PATH, "w", encoding="utf-8") as f:
            f.write(UDEV_RULE + "\n")
        subprocess.run(["udevadm", "control", "--reload-rules"], check=False)
        subprocess.run(["udevadm", "trigger"], check=False)
        print(f"✓ Successfully installed {UDEV_RULE_PATH} and reloaded udev rules.")
        return 0
    except PermissionError:
        print("Root permissions required to write to /etc/udev/rules.d/. Attempting with sudo...")
        try:
            cmd = (
                f"echo {shlex.quote(UDEV_RULE)} | sudo tee {UDEV_RULE_PATH} > /dev/null "
                f"&& sudo udevadm control --reload-rules && sudo udevadm trigger"
            )
            res = subprocess.run(cmd, shell=True)
            if res.returncode == 0:
                print(f"✓ Successfully installed {UDEV_RULE_PATH} with sudo.")
                return 0
            return 1
        except Exception as exc:
            print(f"Error during sudo install: {exc}")
            return 1
    except Exception as exc:
        print(f"Error writing udev rule: {exc}")
        return 1


def _install_signal_wakeup(app: QApplication, on_quit) -> None:
    """Zero-polling Unix signal pipe so SIGINT/SIGTERM wakes Qt cleanly without timers."""
    r_fd, w_fd = os.pipe()
    os.set_blocking(r_fd, False)
    os.set_blocking(w_fd, False)
    signal.set_wakeup_fd(w_fd)
    notifier = QSocketNotifier(r_fd, QSocketNotifier.Type.Read, app)

    def _on_sig(_fd):
        try:
            os.read(r_fd, 64)
        except OSError:
            pass
        on_quit()
        app.quit()

    notifier.activated.connect(_on_sig)
    signal.signal(signal.SIGINT, lambda *_: None)
    signal.signal(signal.SIGTERM, lambda *_: None)


def main(argv=None) -> int:
    """Application main entrypoint."""
    if argv is None:
        argv = sys.argv[1:]

    parser = argparse.ArgumentParser(description="Ant Esports GM320 Gaming Mouse Master Control")
    parser.add_argument("--udev", action="store_true", help="Print the udev rule for Ant Esports GM320")
    parser.add_argument("--install-udev", action="store_true", help="Install udev rule to /etc/udev/rules.d/")
    parser.add_argument("--daemon", action="store_true", help="Run background event daemon & tray icon only")
    parser.add_argument("--toggle-led", action="store_true", help="Send live LED On/Off toggle packet (0x13) and exit")
    args, qt_args = parser.parse_known_args(argv)

    if args.udev:
        print_udev_rule()
        return 0

    if args.install_udev:
        return install_udev_rule()

    if args.toggle_led:
        driver = GM320Driver()
        cfg = ConfigManager()
        d = GM320EventDaemon(driver, cfg)
        d.toggle_led_live()
        return 0

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication([sys.argv[0]] + qt_args)
    app.setApplicationName("Ant Esports GM320 Master Control")
    app.setOrganizationName("AntEsportsLinux")

    if os.path.exists(ASSET_ICON_PATH):
        app.setWindowIcon(QIcon(ASSET_ICON_PATH))

    window = MainWindow(start_minimized=args.daemon)
    _install_signal_wakeup(app, window._quit_completely)
    app.aboutToQuit.connect(window.close)

    if not args.daemon:
        window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
