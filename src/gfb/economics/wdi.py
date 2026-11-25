"""Command 13b (D-52e): GDP of the five countries from the World Bank WDI (``python -m gfb.economics.wdi``).

Acquired by code, one JSON per country in ``<raw_new>/worldbank/`` with a manifest row (url, sha256, bytes, accessed_utc, license) in ``raw_new_manifest.csv``.
``gdp_latest(settings)`` returns the latest year available for each country (GDP in current US$; the year is reported with the value).
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from typing import Dict, Tuple

from gfb.acquisition.http import UA, append_manifest, utc_now
from gfb.core.config import load_settings

URL = "https://api.worldbank.org/v2/country/{iso}/indicator/{ind}?format=json&per_page=100&date=2015:2026"
LICENSE = "World Bank Open Data, CC BY 4.0"


class WdiError(Exception):
    pass


def _dir(settings) -> Path:
    return settings.data_dir("raw_new") / "worldbank"


def acquire(settings, indicator: str | None = None, dl_id: str | None = None, note: str | None = None) -> None:
    rt = settings.retirement
    indicator = indicator or rt.gdp_indicator
    dl_id = dl_id or rt.gdp_dl_id
    note = note or "GDP (current US$) used to express the cost of the replacement as a share of GDP (D-52e)"
    man = settings.data_dir("manifests") / "raw_new_manifest.csv"
    d = _dir(settings)
    d.mkdir(parents=True, exist_ok=True)
    for c in settings.countries:
        url = URL.format(iso=c.iso3, ind=indicator)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            final = r.geturl()
        doc = json.loads(body)
        if not isinstance(doc, list) or len(doc) < 2 or not doc[1]:
            raise WdiError(f"{c.iso3}: unexpected WDI response")
        dest = d / f"{indicator}_{c.iso3}.json"
        dest.write_bytes(body)
        append_manifest(man, {"id": dl_id, "layer": f"worldbank_{indicator}", "country": c.iso3, "url_requested": url, "url_final": final,
                              "dest": str(dest.relative_to(settings.data_dir("raw_new"))).replace("\\", "/"), "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                              "accessed_utc": utc_now(), "license": LICENSE, "note": note})
        print(f"{c.iso3}: {len(body)} bytes", flush=True)


def fx_year(settings, iso: str, year: int) -> float:
    """Official exchange rate (LCU per US$, period average) of a country in a given year."""
    p = _dir(settings) / f"{settings.retirement.fx_indicator}_{iso}.json"
    if not p.is_file():
        raise WdiError(f"{p.name} not found: run `python -m gfb.economics.wdi` first")
    for x in json.loads(p.read_text(encoding="utf-8"))[1]:
        if int(x["date"]) == year and x["value"] is not None:
            return float(x["value"])
    raise WdiError(f"{iso}: no exchange rate for {year}")


def gdp_latest(settings) -> Dict[str, Tuple[int, float]]:
    rt = settings.retirement
    out: Dict[str, Tuple[int, float]] = {}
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
    if not (_dir(s) / f"{rt.gdp_indicator}_{s.countries[0].iso3}.json").is_file():
        acquire(s)
    if not (_dir(s) / f"{rt.fx_indicator}_{s.countries[0].iso3}.json").is_file():
        acquire(s, rt.fx_indicator, rt.fx_dl_id, "official exchange rate (LCU per US$, period average) used to convert observed thermal variable costs to USD (Command 13c)")
    for iso, (y, v) in gdp_latest(s).items():
        print(f"{iso}: GDP {y} = {v / 1e9:,.0f} billion current US$", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
