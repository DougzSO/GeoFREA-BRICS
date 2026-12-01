"""Command 11 inputs: the water-buffer rasters at the low and high levels and the restrictive protection raster for every country.

``python -m gfb.potential.prepare [--countries ZAF,BRA]``

Reuses the stages of Command 8 (``gfb.criteria.run``); existing rasters are kept.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from gfb.core.config import load_parameters, load_settings
from gfb.core.memgate import Gate
from gfb.criteria.run import Ctx, stage_protected, stage_release_check, stage_water


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--countries", default="")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    stage_release_check(s)
    params, _ = load_parameters(Path(a.parameters))
    gate = Gate.for_settings(s)
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        for level in ("low", "central", "high"):
            with gate.stage(iso, f"water_{level}"):
                stage_water(Ctx(s, iso, "central", level), params, False)
        with gate.stage(iso, "protected_restrictive"):
            stage_protected(Ctx(s, iso, "restrictive", "central"), params, False)
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
