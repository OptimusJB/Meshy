import glob
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import serial
from serial.tools import list_ports

from .catalog import CACHE_DIR
from .config import CHIP_IDS, DEFAULT_APP_OFFSET, NRF52_VIDS, PARTITION_TABLE_OFFSET

# --- Ports série


class SerialPort:
    def __init__(self, device, description, vid):
        self.device = device
        self.description = description
        self.is_nrf52 = vid in NRF52_VIDS

    def accessible(self):
        return os.access(self.device, os.R_OK | os.W_OK)


def list_serial_ports():
    # On ignore les ports non USB et les doublons /dev/tty.* de macOS.
    ports = []
    for p in list_ports.comports():
        if p.vid is None or p.device.startswith("/dev/tty."):
            continue
        ports.append(SerialPort(p.device, p.description or "?", p.vid))
    return ports


# --- ESP32 (esptool)


class ChipInfo:
    def __init__(self, chip, features, mac, flash_size):
        self.chip = chip
        self.features = features
        self.mac = mac
        self.flash_size = flash_size
        self.family = chip.split()[0] if chip else None


def esptool(*args, capture=False):
    return subprocess.run([sys.executable, "-m", "esptool", *args], capture_output=capture, text=True)


def read_chip_info(port):
    proc = esptool("--port", port, "flash-id", capture=True)
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(out.strip() or "esptool a échoué")

    def find(pattern):
        m = re.search(pattern, out, re.IGNORECASE)
        return m.group(1).strip() if m else None

    return ChipInfo(
        find(r"Chip (?:type|is):\s*(.+)"),
        find(r"Features:\s*(.+)"),
        find(r"MAC:\s*([0-9a-f:]{17})"),
        find(r"Detected flash size:\s*(\S+)"),
    )


def image_chip(path):
    """Puce pour laquelle une image .bin a été compilée."""
    head = path.read_bytes()[:16]
    if len(head) < 14 or head[0] != 0xE9:
        return None
    chip_id = head[12] | (head[13] << 8)
    return CHIP_IDS.get(chip_id, f"inconnue ({chip_id})")


def read_partitions(merged_bin):
    """Table de partitions du fichier merged : liste de (type, sous-type, offset, taille)."""
    data = merged_bin.read_bytes()
    parts = []
    for off in range(PARTITION_TABLE_OFFSET, PARTITION_TABLE_OFFSET + 0xC00, 32):
        entry = data[off:off + 32]
        if len(entry) < 32 or entry[:2] != b"\xaa\x50":
            break
        offset, size = struct.unpack("<II", entry[4:12])
        parts.append((entry[2], entry[3], offset, size))
    return parts


def flash_full(port, merged_bin):
    """Efface toute la flash puis écrit le fichier merged à 0x0."""
    return esptool("--port", port, "write-flash", "--erase-all", "0x0", str(merged_bin)).returncode


def flash_update(port, app_bin, merged_bin):
    """Écrit l'application dans app0 et vide otadata, sans toucher à nvs ni spiffs.

    Vider otadata force le démarrage sur app0
    """
    app_offset = None
    writes = []
    for ptype, subtype, offset, size in read_partitions(merged_bin):
        if ptype == 0 and subtype in (0x00, 0x10) and app_offset is None:
            app_offset = offset
        elif ptype == 1 and subtype == 0x00:
            blank = CACHE_DIR / "blank" / f"blank_{size:#x}.bin"
            if not blank.exists():
                blank.parent.mkdir(parents=True, exist_ok=True)
                blank.write_bytes(b"\xff" * size)
            writes += [hex(offset), str(blank)]
    if app_offset is None:
        app_offset = DEFAULT_APP_OFFSET
    writes += [hex(app_offset), str(app_bin)]
    return esptool("--port", port, "write-flash", *writes).returncode


# --- nRF52 (bootloader Adafruit)

def nrf52_ports():
    return {p.device: p.pid for p in list_ports.comports() if p.vid in NRF52_VIDS}


def enter_bootloader(port, timeout=10.0):
    before = nrf52_ports()
    try:
        s = serial.Serial()
        s.port = port
        s.baudrate = 1200
        s.dtr = True
        s.rts = True
        s.open()
        time.sleep(0.1)
        s.dtr = False
        time.sleep(0.1)
        s.close()
    except (serial.SerialException, OSError):
        pass  # la carte redémarre

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(0.25)
        for device, pid in nrf52_ports().items():
            # nouveau port, ou même port avec le PID du bootloader
            if before.get(device) != pid:
                time.sleep(1.0)
                return device

    # La carte était peut-être déjà en bootloader.
    if port in nrf52_ports():
        return port
    return None


def flash_dfu(port, package_zip):
    cmd = [
        sys.executable, "-m", "nordicsemi", "--verbose", "dfu", "serial",
        "--package", str(package_zip), "--port", port, "--baudrate", "115200", "--singlebank",
    ]
    return subprocess.run(cmd).returncode


def find_uf2_drive(timeout=0):
    """Cherche le lecteur USB du bootloader (il contient INFO_UF2.TXT).

    Il n'apparaît qu'après un double appui sur RESET.
    """
    if sys.platform == "darwin":
        patterns = ["/Volumes/*"]
    else:
        user = os.environ.get("USER", "*")
        patterns = [f"/media/{user}/*", "/media/*", "/run/media/*/*", "/mnt/*"]

    deadline = time.monotonic() + timeout
    while True:
        for pattern in patterns:
            for d in glob.glob(pattern):
                if (Path(d) / "INFO_UF2.TXT").is_file():
                    return Path(d)
        if time.monotonic() >= deadline:
            return None
        time.sleep(0.5)


def flash_uf2(drive, uf2):
    # La carte se flashe puis redémarre seule. Le lecteur disparaît pendant la copie.
    try:
        shutil.copyfile(uf2, drive / uf2.name)
    except OSError:
        pass
