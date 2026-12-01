"""Command 13b (D-52e): GDP of the five countries from the World Bank WDI (``python -m gfb.economics.wdi``).

Acquired by code (``gfb.acquisition.generic``), one JSON per country in ``<raw_new>/worldbank/`` with a manifest row (url, sha256, bytes, accessed_utc, license) in ``raw_new_manifest.csv``.
Only the countries not recorded yet are fetched, so a partial set is completed.
``gdp_latest(settings)`` returns the latest year available for each country (GDP in current US$; the year is reported with the value).
"""

from __future__ import annotations

import json
import sys
from functools import partial
from pathlib import Path

from gfb.acquisition.generic import Source, acquire
from gfb.core.config import load_settings

URL = "https://api.worldbank.org/v2/country/{iso}/indicator/{ind}?format=json&per_page=100&date=2015:2026"
LICENSE = "World Bank Open Data, CC BY 4.0"
GDP_NOTE = "GDP (current US$) used to express the cost of the replacement as a share of GDP (D-52e)"
FX_NOTE = "official exchange rate (LCU per US$, period average) used to convert observed thermal variable costs to USD (Command 13c)"


class WdiError(Exception):
    pass


def _dir(settings) -> Path:
    return settings.data_dir("raw_new") / "worldbank"


def _check_response(iso: str, body: bytes) -> None:
    doc = json.loads(body)
    if not isinstance(doc, list) or len(doc) < 2 or not doc[1]:
        raise WdiError(f"{iso}: unexpected WDI response")


def sources(settings, indicator: str, dl_id: str, note: str) -> list[Source]:
    """One source per country, saved as ``worldbank/<indicator>_<ISO3>.json`` under ``raw_new``."""
    return [
        Source(
            key=f"{indicator}_{c.iso3}", id=dl_id, layer=f"worldbank_{indicator}", country=c.iso3,
            url=URL.format(iso=c.iso3, ind=indicator), dest=f"worldbank/{indicator}_{c.iso3}.json",
            license=LICENSE, note=note, mode="api", max_bytes=64 * 1024 * 1024,
            validate=partial(_check_response, c.iso3),
        )
        for c in settings.countries
    ]


def fx_year(settings, iso: str, year: int) -> float:
    """Official exchange rate (LCU per US$, period average) of a country in a given year."""
    p = _dir(settings) / f"{settings.retirement.fx_indicator}_{iso}.json"
    if not p.is_file():
        raise WdiError(f"{p.name} not found: run `python -m gfb.economics.wdi` first")
    for x in json.loads(p.read_text(encoding="utf-8"))[1]:
        if int(x["date"]) == year and x["value"] is not None:
            return float(x["value"])
    raise WdiError(f"{iso}: no exchange rate for {year}")


def gdp_latest(settings) -> dict[str, tuple[int, float]]:
    rt = settings.retirement
    out: dict[str, tuple[int, float]] = {}
    for c in settings.countries:
        p = _dir(settings) / f"{rt.gdp_indicator}_{c.iso3}.json"
        if not p.is_file():
            raise WdiError(f"{p.name} not found: run `python -m gfb.economics.wdi` first")
        rows = [(int(x["date"]), float(x["value"])) for x in json.loads(p.read_text(encoding="utf-8"))[1] if x["value"] is not None]
        if not rows:
            raise WdiError(f"{c.iso3}: no GDP value")
        out[c.iso3] = max(rows)
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    s = load_settings(root / "config" / "settings.yaml")
    rt = s.retirement
    wanted = sources(s, rt.gdp_indicator, rt.gdp_dl_id, GDP_NOTE) + sources(s, rt.fx_indicator, rt.fx_dl_id, FX_NOTE)
    acquire(wanted, s.data_dir("raw_new"), s.data_dir("manifests") / "raw_new_manifest.csv")
    for iso, (y, v) in gdp_latest(s).items():
        print(f"{iso}: GDP {y} = {v / 1e9:,.0f} billion current US$", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
