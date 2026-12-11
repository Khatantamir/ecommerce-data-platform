"""Extract: download the Olist source files with checksum verification.

Source files are pinned by SHA-256 in ``manifest.json``. A file whose hash
does not match is rejected before it can reach the warehouse, so a silently
changed upstream file fails the pipeline instead of corrupting history.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

import requests

log = logging.getLogger(__name__)

BASE_URL = "https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets"
MANIFEST = json.loads((Path(__file__).parent / "manifest.json").read_text())


class ChecksumError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(path: Path, expected: str) -> None:
    actual = sha256(path)
    if actual != expected:
        raise ChecksumError(f"{path.name}: expected {expected[:12]}…, got {actual[:12]}…")


def download(dest: Path, base_url: str = BASE_URL, manifest: dict = MANIFEST,
             session: requests.Session | None = None) -> dict[str, Path]:
    """Download every manifest file into ``dest`` (cached; re-verified)."""
    dest.mkdir(parents=True, exist_ok=True)
    http = session or requests.Session()
    paths = {}
    for name, meta in manifest.items():
        path = dest / f"{name}.csv"
        if not (path.exists() and sha256(path) == meta["sha256"]):
            log.info("downloading %s (%.1f MB)", name, meta["bytes"] / 1e6)
            tmp = path.with_suffix(".part")
            with http.get(f"{base_url}/{name}.csv", stream=True, timeout=300) as r:
                r.raise_for_status()
                with open(tmp, "wb") as fh:
                    for chunk in r.iter_content(1 << 20):
                        fh.write(chunk)
            try:
                verify(tmp, meta["sha256"])
            except ChecksumError:
                tmp.unlink()
                raise
            tmp.replace(path)
        paths[name] = path
    return paths
