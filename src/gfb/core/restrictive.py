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


RESTRICTIVE_INDEX = 2            # position of "restrictive" in ``gfb.potential.tables.SCENARIOS`` (permissive, central, restrictive); checked by a test


def defined_draws(iso: str, draws: dict, path: Path | None = None):
    """Indices of the Monte Carlo draws whose protection scenario is defined, or ``None`` when every draw is.

    For a skipped country (L-57) the draws that picked the restrictive scenario have no value; the downstream results are conditional on the
    other two scenarios and report how many draws they kept. Nothing is substituted for the missing scenario.
    """
    import numpy as np
    if not is_skipped(iso, path):
        return None
    return np.flatnonzero(np.asarray(draws["p"]) != RESTRICTIVE_INDEX)


def take_draws(arrays: dict, idx, n: int) -> dict:
    """The entries of ``arrays`` that hold one value per draw (first axis ``n``), restricted to ``idx``; other entries are kept as they are."""
    import numpy as np
    if idx is None:
        return arrays
    return {k: (v[idx] if isinstance(v, np.ndarray) and v.shape[:1] == (n,) else v) for k, v in arrays.items()}


def conditional_note(n_defined: int, n_total: int) -> dict[str, object]:
    return {"restrictive": NOT_COMPUTED, "conditional_on": ["permissive", "central"], "n_draws_defined": int(n_defined), "n_draws_total": int(n_total)}
