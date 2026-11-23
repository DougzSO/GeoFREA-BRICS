"""Files registered for reuse (``local_reuse.csv``, D-19) and files downloaded in Command 6b
(``raw_new_manifest.csv``), looked up by layer and country. No fallback: a missing or changed file
raises ``LayerError``.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List, Optional

import pandas as pd

from gfb.core.schemas import Settings

_BAD_INTEGRITY = ("empty", "ERROR")


class RegistryError(Exception):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def registered_files(
    settings: Settings,
    layer: str,
    country: Optional[str] = None,
    verify_hash: bool = False,
    include_new: bool = True,
) -> List[Path]:
    """Paths of the usable files of ``layer`` (optionally for one ISO3 code or ``GLOBAL``).

    Reused files come from ``manifests/local_reuse.csv`` (status starting with ``reuso local``, integrity
    not empty or error), then files from ``manifests/raw_new_manifest.csv``. The size is always
    checked against the registry and the sha256 when ``verify_hash`` is true.
    """
    out: List[Path] = []
    mdir = settings.data_dir("manifests")
    reuse = mdir / "local_reuse.csv"
    if not reuse.is_file():
        raise RegistryError(f"manifest not found: {reuse}")
    df = pd.read_csv(reuse, dtype=str).fillna("")
    rows = df[(df["layer"] == layer) & df["status"].str.startswith("reuso local")]
    rows = rows[~rows["integrity"].str.startswith(_BAD_INTEGRITY)]
    if country is not None:
        rows = rows[rows["country"] == country]
    entries = [(Path(r["path"]), int(r["bytes"]), r["sha256"]) for _, r in rows.iterrows()]
    if include_new:
        new = mdir / "raw_new_manifest.csv"
        if new.is_file():
            nd = pd.read_csv(new, dtype=str).fillna("")
            nd = nd[nd["layer"] == layer]
            if country is not None:
                nd = nd[nd["country"] == country]
            raw_new = settings.data_dir("raw_new")
            entries += [(raw_new / r["dest"], int(r["bytes"]), r["sha256"]) for _, r in nd.iterrows()]
    for path, size, sha in entries:
        if not path.is_file():
            raise RegistryError(f"{path}: registered but missing")
        if path.stat().st_size != size:
            raise RegistryError(f"{path}: size differs from the registry")
        if verify_hash and _sha256(path) != sha:
            raise RegistryError(f"{path}: sha256 differs from the registry")
        out.append(path)
    if not out:
        raise RegistryError(f"no registered file for layer {layer!r}, country {country!r}")
    return out
