import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

from .config import API_URL, FIRMWARE_TYPES, RELEASES_TTL, ROLE_LABELS, SUPPORTED_PLATFORMS


def user_cache_dir():
    if os.environ.get("MESHYFLASHER_CACHE"):
        return Path(os.environ["MESHYFLASHER_CACHE"]).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "meshyflasher"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "meshyflasher"


CACHE_DIR = user_cache_dir()
RELEASES_CACHE = CACHE_DIR / "releases.json"

# Tags : companion-v1.18.0 ; fichiers : <carte>_<rôle>-v<version>-<commit>[-merged].<ext>
TAG_RE = re.compile(r"^([a-z-]+)-v(\d+(?:\.\d+)*)$")
ASSET_RE = re.compile(
    r"^(.+?)_(companion_radio_[a-z]+|repeater|room_server)-v[\d.]+-[0-9a-f]+(-merged)?\.(bin|uf2|zip|hex)$",
    re.IGNORECASE,
)


class FirmwareFile:
    def __init__(self, name, url, size, sha256, ext, merged):
        self.name = name
        self.url = url
        self.size = size
        self.sha256 = sha256
        self.ext = ext
        self.merged = merged

    def kind(self):
        if self.ext == "bin":
            return "esp32-complet" if self.merged else "esp32-mise-a-jour"
        if self.ext == "zip":
            return "nrf52-dfu"
        return self.ext


class Build:
    def __init__(self, board, role):
        self.board = board
        self.role = role
        self.files = []

    def role_label(self):
        return ROLE_LABELS.get(self.role, self.role)

    def by_kind(self):
        return {f.kind(): f for f in self.files}

    def platform(self):
        # ESP32 : .bin + -merged.bin, nRF52 : .zip + .uf2, RP2040 : .bin + .uf2, STM32 : .bin + .hex
        exts = {f.ext for f in self.files}
        if any(f.ext == "bin" and f.merged for f in self.files):
            return "esp32"
        if "zip" in exts:
            return "nrf52"
        if "bin" in exts and "uf2" in exts:
            return "rp2040"
        if "hex" in exts:
            return "stm32"
        return "autre"


class Release:
    def __init__(self, tag, fw_type, version, date, prerelease, builds):
        self.tag = tag
        self.fw_type = fw_type
        self.version = version
        self.date = date
        self.prerelease = prerelease
        self.builds = builds

    def builds_for(self, platforms=SUPPORTED_PLATFORMS):
        return [b for b in self.builds if b.platform() in platforms]


def fetch_releases_json():
    if RELEASES_CACHE.exists() and time.time() - RELEASES_CACHE.stat().st_mtime < RELEASES_TTL:
        return json.loads(RELEASES_CACHE.read_text())

    headers = {"Accept": "application/vnd.github+json", "User-Agent": "MeshyFlasher"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        resp = requests.get(API_URL, params={"per_page": 100}, headers=headers, timeout=30)
        resp.raise_for_status()
    except requests.RequestException:
        # Hors ligne : on se contente du cache
        if RELEASES_CACHE.exists():
            return json.loads(RELEASES_CACHE.read_text())
        raise
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    RELEASES_CACHE.write_text(resp.text)
    return resp.json()


def parse_release(raw):
    m = TAG_RE.match(raw["tag_name"])
    if not m or m.group(1) not in FIRMWARE_TYPES or raw.get("draft"):
        return None

    builds = {}
    for asset in raw.get("assets", []):
        am = ASSET_RE.match(asset["name"])
        if not am:
            continue
        board, role = am.group(1), am.group(2).lower()
        digest = asset.get("digest") or ""
        sha256 = digest[len("sha256:"):] if digest.startswith("sha256:") else None
        fw = FirmwareFile(
            asset["name"],
            asset["browser_download_url"],
            asset["size"],
            sha256,
            am.group(4).lower(),
            am.group(3) is not None,
        )
        if (board, role) not in builds:
            builds[(board, role)] = Build(board, role)
        builds[(board, role)].files.append(fw)

    return Release(
        raw["tag_name"],
        m.group(1),
        m.group(2),
        (raw.get("published_at") or "")[:10],
        raw.get("prerelease", False),
        list(builds.values()),
    )


def version_key(release):
    return [int(x) for x in release.version.split(".")]


def load_catalog():
    """Renvoie {type: [releases, de la plus récente à la plus ancienne]}."""
    catalog = {}
    for raw in fetch_releases_json():
        release = parse_release(raw)
        if release:
            catalog.setdefault(release.fw_type, []).append(release)
    for releases in catalog.values():
        releases.sort(key=version_key, reverse=True)
    return catalog


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(fw, release_tag, progress=None):
    """Télécharge un fichier dans le cache (s'il n'y est pas déjà) et vérifie son SHA-256."""
    dest = CACHE_DIR / "firmware" / release_tag / fw.name
    if dest.exists() and sha256_of(dest) == fw.sha256:
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    with requests.get(fw.url, headers={"User-Agent": "MeshyFlasher"}, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(64 * 1024):
                f.write(chunk)
                if progress:
                    progress(len(chunk))

    if fw.sha256 and sha256_of(tmp) != fw.sha256:
        tmp.unlink()
        raise RuntimeError(f"Somme SHA-256 invalide pour {fw.name} : téléchargement corrompu.")
    tmp.replace(dest)
    return dest
