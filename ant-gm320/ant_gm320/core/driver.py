"""
Linux USB HIDraw hardware driver for the Ant Esports GM320 RGB Gaming Mouse.

Identifies the two vendor-defined HID interfaces from sysfs report descriptors:
- UsagePage 0xFF01 (Report ID 0x07, 8-byte Feature Report): EEPROM read/write & live LED control.
- UsagePage 0xFF00 (Input Notification Report): asynchronous hardware button & profile events.
"""

import fcntl
import glob
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from ant_gm320.core.protocol import (
    PRODUCT_ID,
    REPORT_ID,
    SUPPORTED_PIDS,
    USAGE_PAGE_FEATURE,
    USAGE_PAGE_INPUT,
    VENDOR_ID,
    build_eeprom_image,
    format_audio_mode_packet,
    format_eeprom_read_end_packet,
    format_eeprom_read_packets,
    format_eeprom_write_packets,
    format_live_led_packet,
    format_live_lighting_packet,
    format_restore_mode_packet,
)

# Linux kernel hidraw ioctls for 8-byte Feature Reports
HIDIOCSFEATURE_8 = 0xC0084806
HIDIOCGFEATURE_8 = 0xC0084807


def _parse_usage_pages_from_rdesc(rdesc: bytes) -> List[int]:
    """Scan a full HID report descriptor for all UsagePage global items."""
    pages: List[int] = []
    i = 0
    while i < len(rdesc):
        tag_byte = rdesc[i]
        if tag_byte == 0xFE:  # Long item
            if i + 1 >= len(rdesc):
                break
            i += 3 + rdesc[i + 1]
            continue
        size = tag_byte & 0x03
        if size == 3:
            size = 4
        btype = (tag_byte >> 2) & 0x03
        btag = (tag_byte >> 4) & 0x0F
        if i + 1 + size > len(rdesc):
            break
        val = int.from_bytes(rdesc[i + 1 : i + 1 + size], "little")
        # Global item Type=1, Tag=0 is UsagePage
        if btype == 1 and btag == 0:
            pages.append(val)
        i += 1 + size
    return pages


def _parse_usage_page_from_rdesc(rdesc: bytes) -> Optional[int]:
    """Return first UsagePage found in HID report descriptor (vendor page preferred if present)."""
    pages = _parse_usage_pages_from_rdesc(rdesc)
    for vp in (USAGE_PAGE_FEATURE, USAGE_PAGE_INPUT):
        if vp in pages:
            return vp
    return pages[0] if pages else None


def _read_hidraw_ids(hidraw_name: str) -> Tuple[Optional[int], Optional[int], List[int]]:
    """Return (vid, pid, usage_pages) for a hidraw sysfs entry."""
    sys_base = f"/sys/class/hidraw/{hidraw_name}/device"
    uevent_path = os.path.join(sys_base, "uevent")
    rdesc_path = os.path.join(sys_base, "report_descriptor")

    vid = pid = None
    try:
        with open(uevent_path, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        m = re.search(r"HID_ID=[0-9A-Fa-f]+:([0-9A-Fa-f]+):([0-9A-Fa-f]+)", txt)
        if m:
            vid = int(m.group(1), 16)
            pid = int(m.group(2), 16)
    except OSError:
        return None, None, []

    usage_pages: List[int] = []
    try:
        with open(rdesc_path, "rb") as f:
            usage_pages = _parse_usage_pages_from_rdesc(f.read(512))
    except OSError:
        pass

    return vid, pid, usage_pages


class GM320Driver:
    """HIDraw hardware interface for Ant Esports GM320."""

    def __init__(self, device_path: Optional[str] = None):
        self.device_path: Optional[str] = device_path
        self.input_device_path: Optional[str] = None
        if not self.device_path:
            self.find_device()

    @staticmethod
    def scan_devices() -> Tuple[Optional[str], Optional[str]]:
        """
        Locate GM320 hidraw nodes returning (feature_dev_path, input_dev_path).
        On GM320 (0x30FA:0x1440), a single interface often exposes BOTH 0xFF01 (Report 0x07 Feature)
        and 0xFF00 (Report 0x06 Input).
        """
        candidates: List[Tuple[str, List[int], int]] = []
        for path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
            name = os.path.basename(path)
            vid, pid, usage_pages = _read_hidraw_ids(name)
            if vid == VENDOR_ID and (pid in SUPPORTED_PIDS or pid == PRODUCT_ID):
                dev_node = f"/dev/{name}"
                candidates.append((dev_node, usage_pages, pid or 0))

        if not candidates:
            return None, None

        feature_dev: Optional[str] = None
        input_dev: Optional[str] = None
        for dev_node, pages, _ in candidates:
            if USAGE_PAGE_FEATURE in pages and feature_dev is None:
                feature_dev = dev_node
            if USAGE_PAGE_INPUT in pages and input_dev is None:
                input_dev = dev_node

        if feature_dev is None:
            feature_dev = input_dev or candidates[-1][0]
        if input_dev is None and len(candidates) > 1:
            input_dev = feature_dev

        return feature_dev, input_dev

    def find_device(self) -> Optional[str]:
        """Refresh and return the feature hidraw node path."""
        feature_dev, input_dev = self.scan_devices()
        self.device_path = feature_dev
        self.input_device_path = input_dev
        return self.device_path

    def get_status(self) -> Tuple[str, Optional[str]]:
        """Return ('ok'|'permission_denied'|'disconnected', path)."""
        if not self.device_path or not os.path.exists(self.device_path):
            self.find_device()
        if not self.device_path or not os.path.exists(self.device_path):
            return "disconnected", None
        try:
            fd = os.open(self.device_path, os.O_RDWR | os.O_NONBLOCK)
            os.close(fd)
            return "ok", self.device_path
        except PermissionError:
            return "permission_denied", self.device_path
        except OSError:
            return "disconnected", None

    def is_connected(self) -> bool:
        status, _ = self.get_status()
        return status == "ok"

    def write_report(self, packet: bytes) -> bool:
        """Send an 8-byte HID Feature Report via HIDIOCSFEATURE_8."""
        if len(packet) != 8:
            raise ValueError(f"Expected 8-byte HID feature report, got {len(packet)}")
        if not self.device_path or not os.path.exists(self.device_path):
            self.find_device()
        if not self.device_path:
            return False
        try:
            fd = os.open(self.device_path, os.O_RDWR)
            try:
                buf = bytearray(packet)
                fcntl.ioctl(fd, HIDIOCSFEATURE_8, buf)
                return True
            finally:
                os.close(fd)
        except OSError:
            return False

    def read_feature_report(self, report_id: int = REPORT_ID) -> Optional[bytes]:
        """Read an 8-byte HID Feature Report via HIDIOCGFEATURE_8."""
        if not self.device_path or not os.path.exists(self.device_path):
            self.find_device()
        if not self.device_path:
            return None
        try:
            fd = os.open(self.device_path, os.O_RDWR)
            try:
                buf = bytearray([report_id & 0xFF, 0, 0, 0, 0, 0, 0, 0])
                fcntl.ioctl(fd, HIDIOCGFEATURE_8, buf)
                return bytes(buf)
            finally:
                os.close(fd)
        except OSError:
            return None

    def read_eeprom_block(self, addr: int, count: int = 8) -> Optional[bytes]:
        """Read `count` (1..8) bytes from onboard EEPROM using OEM 0x05 sequence."""
        if not self.device_path:
            self.find_device()
        if not self.device_path:
            return None
        try:
            fd = os.open(self.device_path, os.O_RDWR)
            out = bytearray()
            try:
                for pkt in format_eeprom_read_packets(addr, count):
                    buf = bytearray(pkt)
                    fcntl.ioctl(fd, HIDIOCSFEATURE_8, buf)
                    time.sleep(0.002)
                    rbuf = bytearray([REPORT_ID, 0, 0, 0, 0, 0, 0, 0])
                    fcntl.ioctl(fd, HIDIOCGFEATURE_8, rbuf)
                    out.append(rbuf[1])
                end_buf = bytearray(format_eeprom_read_end_packet())
                fcntl.ioctl(fd, HIDIOCSFEATURE_8, end_buf)
                return bytes(out)
            finally:
                os.close(fd)
        except OSError:
            return None

    def send_live_led(self, stage: int, r: int, g: int, b: int) -> bool:
        """Send live Opcode 0x14 RGB color update without EEPROM write."""
        return self.write_report(format_live_led_packet(stage, r, g, b))

    def send_live_lighting(
        self,
        mode: int,
        speed: int = 4,
        brightness: int = 4,
        symmetry: bool = False,
        direction_ccw: bool = False,
        single_color: bool = False,
        led_switch_mask: int = 0x3FFF,
    ) -> bool:
        """Send live Opcode 0x13 lighting mode/brightness/speed update without EEPROM wear."""
        return self.write_report(
            format_live_lighting_packet(
                mode=mode,
                speed=speed,
                brightness=brightness,
                symmetry=symmetry,
                direction_ccw=direction_ccw,
                single_color=single_color,
                led_switch_mask=led_switch_mask,
            )
        )

    def set_audio_mode(self) -> bool:
        """Switch LED controller into live software sync mode."""
        return self.write_report(format_audio_mode_packet())

    def restore_hardware_mode(self) -> bool:
        """Exit live override and restore autonomous onboard EEPROM state (Opcode 0x20)."""
        return self.write_report(format_restore_mode_packet())

    def apply_configuration(
        self,
        config: Dict[str, Any],
        progress_callback: Optional[Callable[[int, str], None]] = None,
        all_profiles: Optional[List[Dict[str, Any]]] = None,
        active_profile_idx: int = 0,
        macros: Optional[List[Any]] = None,
    ) -> Tuple[bool, str]:
        """Flash full EEPROM configuration image using a single hidraw handle."""
        status, path = self.get_status()
        if status == "disconnected":
            return False, "Mouse not connected. Plug in your Ant Esports GM320 via USB."
        if status == "permission_denied":
            return False, f"Permission denied accessing {path}. Install udev rule via --install-udev."

        # Preserve bytes 0x0076..0x0077 per OEM 0x415041 before building image
        preserve_76_77 = None
        try:
            blk_76 = self.read_eeprom_block(0x0076, 2)
            if blk_76 and len(blk_76) == 2:
                preserve_76_77 = (blk_76[0], blk_76[1])
        except OSError:
            pass

        eeprom_buf = build_eeprom_image(
            config,
            all_profiles=all_profiles,
            active_profile_idx=active_profile_idx,
            macros=macros,
            preserve_76_77=preserve_76_77,
        )
        packets = format_eeprom_write_packets(eeprom_buf)
        total = len(packets)

        try:
            fd = os.open(self.device_path, os.O_RDWR)
            try:
                # OEM pre-write GetFeature handshake
                probe = bytearray([REPORT_ID, 0, 0, 0, 0, 0, 0, 0])
                try:
                    fcntl.ioctl(fd, HIDIOCGFEATURE_8, probe)
                except OSError:
                    pass

                for i, pkt in enumerate(packets):
                    buf = bytearray(pkt)
                    fcntl.ioctl(fd, HIDIOCSFEATURE_8, buf)
                    subcmd = pkt[2]
                    if subcmd == 0x09:      # Latch
                        time.sleep(0.004)
                    elif subcmd == 0x00:    # Block end
                        time.sleep(0.002)
                    elif subcmd == 0x10:    # Flash commit
                        time.sleep(0.150)
                    else:
                        time.sleep(0.0005)

                    if progress_callback and (i % 15 == 0 or i == total - 1):
                        pct = int(((i + 1) / total) * 100)
                        progress_callback(pct, f"Writing firmware ({i + 1}/{total})...")

                # Exit flash programming mode and activate new EEPROM settings cleanly (OEM 0x4175ae)
                time.sleep(0.150)
                restore_buf = bytearray(format_restore_mode_packet())
                fcntl.ioctl(fd, HIDIOCSFEATURE_8, restore_buf)
                time.sleep(0.050)
            finally:
                os.close(fd)
            return True, f"Configuration written cleanly ({total} HID packets)!"
        except OSError as exc:
            return False, f"USB HID write failed: {exc}"
