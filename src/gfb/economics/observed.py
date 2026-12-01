"""Commands 13b and 13c: observed thermal costs supplied by the author, matched to the GEM units.

* **BRA** (substitutes the modelled SRMC): the NEWAVE deck of the CCEE (``retirement.ccee_zip``, member ``CLAST.DAT``): unit variable cost (CVU, R$/MWh) by thermal plant, first
  study year, with the modifications of ``CLAST.DAT`` that cover the month of the deck applied; the plant capacity comes from ``TERM.DAT``. R$ are converted to USD with the
  World Bank official exchange rate of ``fx_price_year`` and brought to the base year with the US CPI (``retirement`` block of ``config/settings.yaml``; the deck of
  November 2026 is read at the price level of the latest annual exchange rate, declared).
* **IND** (validation only): the monthly power purchase of MSEDCL (``retirement.msedcl_file``, the author's PDF transcribed to CSV; columns ``station``, ``plant``, ``fuel``,
  ``myt_mu``, ``actual_mu``, ``myt_cr``, ``actual_cr``). The file gives energy and **total** cost (fixed plus variable) by station, not the variable cost: the implied average cost
  ``actual Rs crore x 10 / actual MU`` (Rs/kWh) is an **upper bound** of the variable cost, so it validates the modelled SRMC only as a bound (n, ratio, share below the bound).
* Generic files ``<observed_dir>/ccee_cvu_BRA.*`` (columns ``plant``, ``cvu_usd_mwh``, optional ``lat``, ``lon``) are still read when the deck is absent.

A missing input file is an error of :func:`observed_srmc` (BRA: neither the deck nor a generic file; IND: no MSEDCL file). A plant that an existing file does not list takes no observed
value (NaN, never zero).

A plant is matched to the GEM unit of the same country whose plant name has the highest similarity (at least ``observed_match_min_ratio``; the 12-character names of NEWAVE are
compared with the prefix of the GEM name), with the capacity of the plant within ``observed_capacity_tolerance`` of the GEM plant when both are known and, with coordinates,
within ``observed_match_max_km``. The status is written to the output and to the report (no silent fallback). An observed name that fits more than one GEM plant is assigned by the
owner rule of ``config/observed_owners.yaml`` (D-64, India).
"""

from __future__ import annotations

import re
import unicodedata
import zipfile
from collections.abc import Mapping
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd
import yaml

from gfb.economics.wdi import fx_year

FILES = {"BRA": "ccee_cvu_BRA", "IND": "merit_IND"}
NUM = re.compile(r"\d+\.\d+")
OWNERS = Path(__file__).resolve().parents[3] / "config" / "observed_owners.yaml"


def _norm(s: object) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def _geodesic_km(lat1, lon1, lat2, lon2, radius_km: float) -> float:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2.0 * radius_km * np.arcsin(np.sqrt(a))


def _prefix(n: str, name: str) -> float:
    """Similarity of ``n`` with the prefix of ``name``; the prefix must end at a word boundary (so that Chandrapur does not match Chandrapura)."""
    k = len(n)
    if k < 11 and len(name) > k and name[k] != " ":              # names of 11-12 characters may be truncated (NEWAVE), shorter ones are complete
        return 0.0
    return SequenceMatcher(None, n, name[:k]).ratio()


def _ratio(n: str, pn: str, pun: str) -> float:
    return max(SequenceMatcher(None, n, pn).ratio(), _prefix(n, pn), _prefix(n, pun))


def read_owners(iso: str, path: Path = OWNERS) -> dict[str, str]:
    """{observed plant name: only GEM plant name that may take it} of the country; a missing file or country is an error."""
    if not path.is_file():
        raise ValueError(f"owner file not found: {path.name}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if iso not in data:
        raise ValueError(f"{path.name}: no entry for {iso}")
    return data[iso]


def match(observed: pd.DataFrame, units: pd.DataFrame, min_ratio: float, max_km: float, earth_km: float, cap_tol: float | None = None, col: str = "cvu_usd_mwh",
          owners: Mapping[str, str] | None = None) -> np.ndarray:
    """Observed value (``col``) per unit of ``units`` (NaN where no plant matches); each unit takes the best-matching plant. ``owners`` restricts an observed name to one GEM plant name."""
    out = np.full(len(units), np.nan)
    best = np.zeros(len(units))
    pname = units["plant_name"].fillna("").astype(str)
    owners = owners or {}
    for plant, owner in owners.items():
        if plant not in set(observed["plant"]) or owner not in set(pname):
            raise ValueError(f"owner rule {plant!r} -> {owner!r}: observed row or GEM plant not found")
    names = [(_norm(p), _norm(f"{p} {u}")) for p, u in zip(pname, units["unit_name"].fillna("").astype(str), strict=True)]
    plant_cap = units.groupby(pname)["capacity_mw"].transform("sum").to_numpy(float)
    lat, lon = units["latitude"].to_numpy(float), units["longitude"].to_numpy(float)
    have_xy = {"lat", "lon"} <= set(observed.columns)
    have_cap = cap_tol is not None and "cap_mw" in observed.columns
    for _, r in observed.iterrows():
        n = _norm(r["plant"])
        if not n or not np.isfinite(r[col]):
            continue
        for k, (pn, pun) in enumerate(names):
            if r["plant"] in owners and pname.iloc[k] != owners[r["plant"]]:
                continue
            ratio = _ratio(n, pn, pun)
            if ratio < min_ratio or ratio <= best[k]:
                continue
            if have_xy and np.isfinite(r["lat"]) and np.isfinite(r["lon"]) and _geodesic_km(r["lat"], r["lon"], lat[k], lon[k], earth_km) > max_km:
                continue
            if have_cap and np.isfinite(r["cap_mw"]) and r["cap_mw"] > 0 and abs(r["cap_mw"] - plant_cap[k]) / plant_cap[k] > cap_tol:
                continue
            out[k], best[k] = float(r[col]), ratio
    return out


def read_observed(path) -> pd.DataFrame:
    df = pd.read_excel(path) if str(path).lower().endswith(("xlsx", "xls")) else pd.read_csv(path)
    df.columns = [str(c).strip().lower() for c in df.columns]
    miss = {"plant", "cvu_usd_mwh"} - set(df.columns)
    if miss:
        raise ValueError(f"{path}: missing columns {sorted(miss)}")
    df["cvu_usd_mwh"] = pd.to_numeric(df["cvu_usd_mwh"], errors="coerce")
    return df


def to_usd_base(value_lcu: pd.Series | np.ndarray, settings, iso: str) -> np.ndarray:
    """Local currency at the price level of ``fx_price_year`` to USD of the base year: exchange rate of that year and the US CPI ratio."""
    rt = settings.retirement
    cpi = rt.usd_cpi_annual_mean
    return np.asarray(value_lcu, dtype=float) / fx_year(settings, iso, rt.fx_price_year) * cpi[rt.base_year] / cpi[rt.fx_price_year]


# ---------------------------------------------------------------------------------------------------------------------------------------------
# BRA: NEWAVE deck of the CCEE
# ---------------------------------------------------------------------------------------------------------------------------------------------

def parse_clast(text: str, term: str, deck_month: int, deck_year: int) -> pd.DataFrame:
    """CVU (R$/MWh) of the first study year by thermal plant from ``CLAST.DAT`` text, with the modifications covering the deck month; capacity (MW) from ``TERM.DAT`` text."""
    rows: Dict[int, dict] = {}
    mods = []
    section = 1
    for line in text.splitlines():
        if "XXXX   XXXX.XX" in line or line.strip().startswith("NUM     CUSTO"):
            section = 2
            continue
        if section == 1:
            m = re.match(r"^\s*(\d+) (.{12}) (.{10})\s+(.*)$", line)
            if not m or "XXXX" in line:
                continue
            costs = NUM.findall(m.group(4))
            if costs:
                rows[int(m.group(1))] = {"num": int(m.group(1)), "plant": m.group(2).strip(), "fuel": m.group(3).strip(), "cvu_lcu": float(costs[0])}
        else:
            m = re.match(r"^\s*(\d+)\s+(\d+\.\d+)\s+(\d+)\s+(\d{4})\s*(?:(\d+)\s+(\d{4}))?", line)
            if m and "XXXX" not in line:
                start = (int(m.group(4)), int(m.group(3)))
                end = (int(m.group(6)), int(m.group(5))) if m.group(5) else (9999, 12)
                mods.append((int(m.group(1)), float(m.group(2)), start, end))
    now = (deck_year, deck_month)
    for num, cost, start, end in mods:
        if num in rows and start <= now <= end:
            rows[num]["cvu_lcu"] = cost
    pot = {}
    for line in term.splitlines():
        m = re.match(r"^\s*(\d+) (.{12})\s+(\d+)\.", line)
        if m:
            pot[int(m.group(1))] = float(m.group(3))
    df = pd.DataFrame(list(rows.values()))
    df["cap_mw"] = df["num"].map(pot)
    return df


def read_ccee(settings) -> pd.DataFrame | None:
    rt = settings.retirement
    p = settings.data_dir("raw_new").parent / rt.ccee_zip
    if not p.is_file():
        return None
    with zipfile.ZipFile(p) as z:
        names = {n.upper(): n for n in z.namelist()}
        clast = z.read(names["CLAST.DAT"]).decode("latin-1")
        term = z.read(names["TERM.DAT"]).decode("latin-1")
    df = parse_clast(clast, term, rt.ccee_deck_month, rt.ccee_deck_year)
    df["cvu_usd_mwh"] = to_usd_base(df["cvu_lcu"], settings, "BRA")
    return df[df["cvu_lcu"] > 0].reset_index(drop=True)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# IND: MSEDCL monthly power purchase (validation only)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def read_msedcl(settings) -> pd.DataFrame | None:
    p = settings.data_dir("raw_new").parent / settings.retirement.msedcl_file
    if not p.is_file():
        return None
    d = pd.read_csv(p)
    d = d[(d["actual_mu"] > 0) & (d["actual_cr"] > 0)]
    g = d.groupby("plant", as_index=False)[["actual_mu", "actual_cr"]].sum()
    g["rs_per_kwh"] = g["actual_cr"] * 10.0 / g["actual_mu"]
    g["avg_cost_usd_mwh"] = to_usd_base(g["rs_per_kwh"] * 1000.0, settings, "IND")
    return g.rename(columns={"plant": "plant"})


def observed_srmc(settings, iso: str, units: pd.DataFrame) -> Tuple[np.ndarray | None, np.ndarray | None, Dict[str, object]]:
    """(observed variable cost per unit that replaces the modelled SRMC or None, upper bound per unit used only for validation or None, status)."""
    rt = settings.retirement
    earth = settings.competitiveness.constants.earth_radius_km
    if iso == "BRA":
        df = read_ccee(settings)
        source = "CCEE NEWAVE deck, CLAST.DAT"
        if df is None:
            d = settings.data_dir("raw_new").parent / rt.observed_dir
            found = [d / f"{FILES[iso]}{e}" for e in (".csv", ".xlsx", ".xls") if (d / f"{FILES[iso]}{e}").is_file()]
            if not found:
                raise ValueError(f"observed cost file of BRA not found (paths relative to the data root): expected {rt.ccee_zip} (CCEE NEWAVE deck, member CLAST.DAT) "
                                 f"or {rt.observed_dir}/{FILES[iso]}.csv|xlsx|xls (columns plant, cvu_usd_mwh)")
            df, source = read_observed(found[0]), found[0].name
        vec = match(df, units, rt.observed_match_min_ratio, rt.observed_match_max_km, earth, rt.observed_capacity_tolerance)
        n = int(np.isfinite(vec).sum())
        cap = units["capacity_mw"].to_numpy(float)
        return vec, None, {"status": "matched", "kind": "observed variable cost (substitutes the modelled SRMC)", "source": source, "plants_in_file": int(len(df)), "units_matched": n,
                           "units_total": int(len(units)), "match_rate_units": n / max(1, len(units)), "capacity_matched_share": float(cap[np.isfinite(vec)].sum() / cap.sum()),
                           "usd_per_mwh_base_year": rt.base_year, "fx_lcu_per_usd": fx_year(settings, iso, rt.fx_price_year), "fx_year": rt.fx_price_year}
    if iso == "IND":
        g = read_msedcl(settings)
        if g is None:
            raise ValueError(f"observed cost file of IND not found (path relative to the data root): expected {rt.msedcl_file} (MSEDCL monthly power purchase, transcribed to CSV)")
        g = g.assign(cvu_usd_mwh=g["avg_cost_usd_mwh"])
        vec = match(g, units, rt.observed_match_min_ratio, rt.observed_match_max_km, earth, owners=read_owners("IND"))
        n = int(np.isfinite(vec).sum())
        cap = units["capacity_mw"].to_numpy(float)
        return None, vec, {"status": "validation only", "kind": "average power purchase cost of MSEDCL (fixed plus variable), an upper bound of the variable cost; one state", "source": rt.msedcl_file,
                           "stations_grouped_into_plants": int(len(g)), "units_matched": n, "units_total": int(len(units)), "match_rate_units": n / max(1, len(units)),
                           "capacity_matched_share": float(cap[np.isfinite(vec)].sum() / cap.sum()), "fx_lcu_per_usd": fx_year(settings, iso, rt.fx_price_year), "fx_year": rt.fx_price_year}
    return None, None, {"status": "not applicable", "detail": "no observed source defined for this country"}
