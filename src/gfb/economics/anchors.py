"""Command 13c (D-54d): the three anchors of the budget axis of the transition-investment scenarios.

``python -m gfb.economics.anchors [--fetch]``

* ``--fetch`` downloads the documents listed in ``config/anchors.yaml`` (``sources``) into ``<raw_new>/anchors`` with a manifest row each (url, sha256, bytes, accessed_utc, license).
* ``anchor_budgets(settings)`` returns, per country, the three anchors in USD billion per year of the base year and as a share of the GDP (WDI, latest year):
  (i) current annual investment in clean energy and grids (IEA World Energy Investment 2025), (ii) the annualised investment planned in the official plan,
  (iii) the electricity investment of the 2 degrees scenario of McCollum et al. (2018). An anchor without a value in the document read is ``None`` with the reason (no proxy);
  scope, period and tier are carried with the value because the anchors do not cover the same things.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import yaml

from gfb.acquisition.http import (
    UA,
    append_manifest,
    atomic_write_bytes,
    fetch_bytes,
    utc_now,
)
from gfb.core.config import load_settings
from gfb.economics.wdi import fx_year, gdp_latest

DL_ID = "DL-12"


class AnchorError(Exception):
    pass


def load_anchors(root: Path) -> dict[str, object]:
    return yaml.safe_load((root / "config" / "anchors.yaml").read_text(encoding="utf-8"))


def fetch(settings, root: Path) -> None:
    doc = load_anchors(root)
    d = settings.data_dir("raw_new") / "anchors"
    d.mkdir(parents=True, exist_ok=True)
    man = settings.data_dir("manifests") / "raw_new_manifest.csv"

    for key, source in doc["sources"].items():
        body, final = fetch_bytes(
            source["url"],
            timeout=120,
            headers={"User-Agent": "Mozilla/5.0 " + UA},
        )
        dest = d / source["file"]
        atomic_write_bytes(dest, body)
        append_manifest(
            man,
            {
                "id": DL_ID,
                "layer": f"anchor_{key}",
                "country": "",
                "url_requested": source["url"],
                "url_final": final,
                "dest": f"anchors/{source['file']}",
                "bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
                "accessed_utc": utc_now(),
                "license": source["license"],
                "note": "anchor of the budget axis of the investment scenarios (D-54d)",
            },
        )
        print(f"{key}: {len(body)} bytes", flush=True)


def _deflate(settings, usd: float, from_year: int) -> float:
    cpi = settings.retirement.usd_cpi_annual_mean
    return usd * cpi[settings.retirement.base_year] / cpi[from_year]


def anchor_budgets(settings, root: Path) -> dict[str, dict[str, object]]:
    doc = load_anchors(root)
    rt = settings.retirement
    gdp = gdp_latest(settings)
    out: dict[str, dict[str, object]] = {}
    for c in settings.countries:
        iso = c.iso3
        gdp_bn = gdp[iso][1] / 1e9
        a: dict[str, object] = {}
        # (i)
        e = doc["current_investment"][iso]
        if e["usd_bn_per_year"] is None:
            a["i"] = {"value": None, "reason": e["reason"], "source": e["source"]}
        else:
            v = _deflate(settings, float(e["usd_bn_per_year"]), rt.base_year)           # the report gives USD of 2024
            a["i"] = {"value": v, "pct_gdp": 100.0 * v / gdp_bn, "scope": e["scope"], "year": e["year"], "source": e["source"], "locator": e["locator"], "region": bool(e.get("region", False))}
        # (ii)
        p = doc["plans"][iso]
        if p["plan"] is None:
            a["ii"] = {"value": None, "reason": p["reason"]}
        else:
            lcu_per_year = float(p["amount_lcu"]) / float(p["years"])
            fx = float(p["fx_lcu_per_usd"]) if "fx_lcu_per_usd" in p else fx_year(settings, iso, rt.fx_price_year)
            usd_year = int(p.get("usd_year", rt.fx_price_year))
            v = _deflate(settings, lcu_per_year / fx / 1e9, usd_year)
            a["ii"] = {"value": v, "pct_gdp": 100.0 * v / gdp_bn, "plan": p["plan"], "period": p["period"], "years": p["years"], "scope": p["scope"], "source": p["source"], "locator": p["locator"],
                       "fx_lcu_per_usd": fx, "usd_year": usd_year}
        # (iii)
        pr = doc["paris"]
        key = pr["mapping"][iso]
        rows = pr["rows"][key]
        parts = [rows["renewables"], rows["transmission_distribution_storage"]]
        mean, lo, hi = (sum(x[k] for x in parts) for k in (0, 1, 2))
        usd_year = int(pr["usd_year"])
        mean, lo, hi = (
            _deflate(settings, float(value), usd_year)
            for value in (mean, lo, hi)
        )
        is_region = iso in pr["regions_are_not_countries"]
        a["iii"] = {"value": mean, "low": lo, "high": hi, "region": is_region, "mapped_to": key, "scenario": pr["scenario"], "source": pr["source"], "locator": pr["locator"],
                    "scope": "electricity: non-biomass renewables plus transmission, distribution and storage, multi-model mean (sum of the component minima and maxima as outer bounds), average 2016-2050",
                    "pct_gdp": None if is_region else 100.0 * mean / gdp_bn,
                    "pct_gdp_note": "region: the paper gives no regional GDP, so no share is derived" if is_region else "derived with the WDI GDP of the latest year (declared: the paper's average is over 2016-2050)"}
        out[iso] = {"gdp_usd_bn": gdp_bn, "gdp_year": gdp[iso][0], "anchors": a}
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    s = load_settings(root / "config" / "settings.yaml")
    if "--fetch" in (argv if argv is not None else sys.argv[1:]):
        fetch(s, root)
    res = anchor_budgets(s, root)
    for iso, d in res.items():
        line = f"{iso}: GDP {d['gdp_usd_bn']:,.0f} bn; "
        for k in ("i", "ii", "iii"):
            x = d["anchors"][k]
            line += f"{k}: " + ("absent" if x["value"] is None else f"{x['value']:,.1f} bn/yr" + (f" ({x['pct_gdp']:.2f}% GDP)" if x.get("pct_gdp") is not None else "")) + "; "
        print(line, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
