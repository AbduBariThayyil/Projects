"""
Comprehensive test suite for Ant Esports GM320 Native Linux Controller.
Verifies reverse-engineered EEPROM memory map, active-low RGB nibbles, KEYMAP
hardware slot permutation, LED On/Off toggle remap, custom HID hex keycodes,
OEM .dat/.ini presets, custom lighting math, event daemon, CLI & desktop entry.
"""

import os
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ant_gm320.core.config import ConfigManager, get_default_profiles
from ant_gm320.core.daemon import GM320EventDaemon
from ant_gm320.core.driver import GM320Driver, _parse_usage_page_from_rdesc, _parse_usage_pages_from_rdesc
from ant_gm320.core.lighting_engine import sample_custom_lighting_rgb
from ant_gm320.core.macro_engine import Macro, MacroEvent
from ant_gm320.core.oem_presets import load_builtin_oem_macros
from ant_gm320.core.protocol import (
    EEPROM_SIZE,
    LED_MODES,
    REACTION_TYPES,
    build_eeprom_image,
    format_audio_mode_packet,
    format_eeprom_write_packets,
    format_live_led_packet,
    format_live_lighting_packet,
    format_restore_mode_packet,
    nibble_to_rgb,
    rgb_to_nibble,
    snap_dpi_to_hw,
)
from ant_gm320.core.usb_hid_keys import parse_hid_keycode, parse_key_combo
from ant_gm320.main import UDEV_RULE, main


def test_color_and_dpi_tables():
    assert rgb_to_nibble(255) == 0
    assert rgb_to_nibble(0) == 15
    assert nibble_to_rgb(0) == 255
    assert nibble_to_rgb(15) == 0

    assert snap_dpi_to_hw(2000) == (2000, 10)
    assert snap_dpi_to_hw(2400) == (2400, 12)
    assert snap_dpi_to_hw(12800) == (12800, 24)


def test_eeprom_keymap_and_led_toggle():
    profiles = get_default_profiles()
    office = profiles["Office"]
    # Verify default [KEYMAP] hardware slot mapping & reaction bits (((r_type*2 + r_en) << 5) | fw_opcode):
    # slot 0 (0x0008): Left Click (0x01) + react_en=1 => 0x21
    # Office defaults: Button 4 (slot 7, 0x000F) = LED Toggle (0x2A -> 0x15 + 2-state mask)
    #                  Button 5 (slot 5, 0x000D) = Profile Loop (0x45 -> 0x00 in FW, handled by daemon)
    buf = build_eeprom_image(office)
    assert len(buf) == EEPROM_SIZE
    assert buf[0x0001] == 0x03
    assert buf[0x0008] == 0x21, f"Slot 0 (0x0008) must be 0x21, got 0x{buf[0x0008]:02x}"
    assert buf[0x0009] == 0x22, "Slot 1 (0x0009) must be 0x22 (Middle Click)"
    assert buf[0x000A] == 0x23, "Slot 2 (0x000A) must be 0x23 (Right Click)"
    assert buf[0x000B] == 0xE4, f"Slot 3 (0x000B) / Button 8 must be 0xE4 (react_type=3,Backward), got 0x{buf[0x000B]:02x}"
    assert buf[0x000C] == 0x25, "Slot 4 (0x000C) must be 0x25 (Forward)"
    assert buf[0x000D] == 0x20, f"Slot 5 (0x000D) / Button 5 must be 0x20 (Profile Loop FW=0x00), got 0x{buf[0x000D]:02x}"
    assert buf[0x000F] == 0x35, f"Slot 7 (0x000F) / Button 4 must be 0x35 (LED Toggle -> 0x15), got 0x{buf[0x000F]:02x}"
    assert buf[0x0010] == 0x29, f"Slot 8 (0x0010) / Button 6 must be 0x29 (Rapid Fire), got 0x{buf[0x0010]:02x}"
    assert buf[0x0019] == 0x3F
    assert buf[0x0043] == 0x6E

    led_mask = struct.unpack_from("<H", buf, 0x0032)[0] & 0x3FFF
    assert led_mask == ((1 << 7) | (1 << 13)), f"Expected 2-bit LED mask (mode 7 + off 13), got {bin(led_mask)}"

    packets = format_eeprom_write_packets(buf)
    assert len(packets) > 100
    assert all(len(p) == 8 and p[0] == 0x07 for p in packets)
    assert packets[-2][2] == 0x10
    assert packets[-1][2] == 0x00


def test_custom_keycodes_and_macros():
    assert parse_hid_keycode("f13") == 0x68
    assert parse_hid_keycode("0x68") == 0x68
    mod, keys = parse_key_combo("lctrl+lshift+s")
    assert mod == 0x03 and keys == [0x16]

    # Single raw HID hex key on Button 5 (hw slot 5 -> descriptor at 0x00A0 + 5*10 = 0x00D2)
    profiles = get_default_profiles()
    prof = profiles["Office"]
    prof["buttons"]["button5"] = {"type": "custom_key", "key": "0x68"}
    buf = build_eeprom_image(prof)
    assert (buf[0x000D] & 0x1F) == 0x1E, "Custom single key must compile to fw opcode 0x1E"
    assert buf[0x00D4] == 0x68, "Slot 5 descriptor byte 2 (0x00D2+2) must store HID scancode 0x68"
    macro_addr = ((buf[0x00D8] & 0x3F) << 8) | buf[0x00D7]
    assert macro_addr == 0x0400
    assert (buf[0x0402] & 0x80) == 0x80 and buf[0x0403] == 0x68, "First frame must press 0x68 (MSB 0x80)"
    assert (buf[0x0404] & 0x80) == 0x00 and buf[0x0405] == 0x68, "Second frame must release 0x68"

    # Macro with XY recoil + key events
    m = Macro(
        name="Test Recoil",
        events=[
            MacroEvent("key_down", key="a", delay_ms=10),
            MacroEvent("xy_move", dx=0, dy=6, delay_ms=10),
            MacroEvent("key_up", key="a", delay_ms=10),
        ],
        cycle_mode="until_released",
    )
    compiled, rep_mode = m.compile_oem_bytecode(tick_divisor=2)
    assert rep_mode == 2
    assert (compiled[2] & 0x80) == 0x80 and compiled[3] == 0x04
    assert compiled[5] == 0xF6
    assert struct.unpack_from("<hh", compiled, 6) == (0, 6)


def test_live_packets_and_descriptors():
    live_pkt = format_live_led_packet(0, 255, 0, 255)
    assert len(live_pkt) == 8 and live_pkt[0] == 0x07 and live_pkt[1] == 0x14
    # Active-low nibbles: R=255->0, G=0->15, B=255->0 => b2=(0<<5)|15=0x0F, b3=(0<<4)|0=0x00
    assert live_pkt[2] == 0x0F and live_pkt[3] == 0x00

    audio_pkt = format_audio_mode_packet()
    assert len(audio_pkt) == 8 and audio_pkt[1] == 0x13

    off_pkt = format_live_lighting_packet(mode=13)
    assert len(off_pkt) == 8 and off_pkt[1] == 0x13 and off_pkt[5] == 0

    rst_pkt = format_restore_mode_packet()
    assert len(rst_pkt) == 8 and rst_pkt[1] == 0x20

    assert LED_MODES["reaction"] == 12
    assert LED_MODES["off"] == 13
    assert len(REACTION_TYPES) == 4

    # UsagePage parser (0x06 0x01 0xFF = UsagePage 0xFF01, and combined GM320 descriptor)
    assert _parse_usage_page_from_rdesc(bytes([0x06, 0x01, 0xFF, 0x09, 0x01])) == 0xFF01
    assert _parse_usage_page_from_rdesc(bytes([0x06, 0x00, 0xFF, 0x09, 0x01])) == 0xFF00
    combined = bytes.fromhex(
        "05010906a1018503050719e029e71500250195087501810295067508150026ff000507190029e78100c0"
        "050c0901a101850219002a9c021500269c02950175108100c0"
        "0600ff0901a1018506150026ff00092f950275088102c0"
        "0601ff0901a1018507150026ff00092095077508b102c0"
    )
    pages = _parse_usage_pages_from_rdesc(combined)
    assert 0xFF00 in pages and 0xFF01 in pages


def test_config_and_oem_presets(tmp_path):
    cfg_file = tmp_path / "config.json"
    mgr = ConfigManager(config_file=str(cfg_file))
    for p in ("Office", "Game I", "Game II", "Media"):
        assert p in mgr.profiles
    assert len(mgr.macros) >= 10, "Built-in OEM shortcuts/PUBG/CF macros must be populated"

    # INI roundtrip
    ini_path = tmp_path / "export_test.ini"
    mgr.export_profile(str(ini_path))
    mgr2 = ConfigManager(config_file=str(tmp_path / "config2.json"))
    ok, _ = mgr2.import_ini(str(ini_path))
    assert ok
    assert "Office" in mgr2.profiles

    # Standalone builtin macro loader
    builtin = load_builtin_oem_macros()
    assert any(m["name"] == "AKM" for m in builtin)


def test_custom_lighting_and_daemon(tmp_path):
    cfg_file = tmp_path / "cfg_daemon.json"
    mgr = ConfigManager(config_file=str(cfg_file))
    mgr.current_profile["buttons"]["button5"] = {"type": "led_toggle", "mode": "live"}

    custom_cfg = mgr.current_profile["lighting"]["custom"]
    rgb = sample_custom_lighting_rgb(custom_cfg, elapsed_ms=250.0, dpi_cfg=mgr.current_profile["dpi"])
    assert len(rgb) == 3 and all(0 <= c <= 255 for c in rgb)

    class _FakeDriver(GM320Driver):
        def __init__(self):
            self.device_path = None
            self.input_device_path = None
            self.sent_reports = []

        def find_device(self):
            return None

        def write_report(self, packet: bytes) -> bool:
            self.sent_reports.append(packet)
            return True

    fake_drv = _FakeDriver()
    daemon = GM320EventDaemon(fake_drv, mgr)
    # Simulate pressing hardware slot 5 (button5) via UsagePage 0xFF00 notification packet
    daemon.process_vendor_packet(bytes([0x04, 0xF5, 0x81, 0x00]))
    assert daemon.led_is_off is True
    assert len(fake_drv.sent_reports) == 1 and fake_drv.sent_reports[0][1] == 0x13
    # Second press restores LEDs
    daemon.process_vendor_packet(bytes([0x04, 0xF5, 0x81, 0x00]))
    assert daemon.led_is_off is False
    assert len(fake_drv.sent_reports) == 2

    # Test Button 5 Profile Loop (0x45) cycling Office -> Game I
    mgr.current_profile["buttons"]["button5"] = 0x45
    assert mgr.active_profile_name == "Office"
    daemon.process_vendor_packet(bytes([0x06, 0xF5, 0x81]))
    assert mgr.active_profile_name == "Game I"


def test_udev_rule_and_cli(capsys):
    expected_rule = 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="30fa", MODE="0666", TAG+="uaccess"'
    assert UDEV_RULE == expected_rule
    ret = main(["--udev"])
    assert ret == 0
    captured = capsys.readouterr()
    assert expected_rule in captured.out


def test_dynamic_launcher_script():
    proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    launcher_path = os.path.join(proj_root, "ant-gm320")
    assert os.path.isfile(launcher_path) and os.access(launcher_path, os.X_OK)
    res = subprocess.run([launcher_path, "--udev"], capture_output=True, text=True)
    assert res.returncode == 0
    assert 'SUBSYSTEM=="hidraw"' in res.stdout


def test_desktop_entry_validation():
    proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    desktop_repo = os.path.join(proj_root, "ant-gm320.desktop")
    assert os.path.isfile(desktop_repo)
    validator = shutil.which("desktop-file-validate")
    if validator:
        res = subprocess.run([validator, desktop_repo], capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
