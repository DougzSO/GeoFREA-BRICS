"""Per-country skip of the restrictive protection scenario (owner decision 2026-12-01, L-57).

``config/restrictive_skip.yaml`` lists the countries without a restrictive scenario. A skipped country never gets
the buffer raster; consumers report ``NOT_COMPUTED`` and never invent a value.
"""

from __future__ import annotations

from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parents[3] / "config" / "restrictive_skip.yaml"
NOT_COMPUTED = "not computed (L-57)"


class RestrictiveSkipError(ValueError):
    pass


def load_skips(path: Path | None = None) -> dict[str, str]:
    """ISO3 -> reason. A malformed entry is an error (no silent fallback)."""
    cfg = yaml.safe_load(Path(path or CONFIG).read_text(encoding="utf-8")) or {}
    block = cfg.get("skip_restrictive") or {}
    if not isinstance(block, dict):
        raise RestrictiveSkipError("skip_restrictive must map ISO3 codes to a reason")
    for iso, reason in block.items():
        if not (isinstance(iso, str) and len(iso) == 3 and iso.isupper()):
            raise RestrictiveSkipError(f"{iso!r} is not an ISO3 code")
        if not (isinstance(reason, str) and reason.strip()):
            raise RestrictiveSkipError(f"{iso}: a skip needs a written reason")
    return dict(block)


def is_skipped(iso: str, path: Path | None = None) -> bool:
    return iso in load_skips(path)
