"""Command 13b, item 2: observed variable costs of thermal plants supplied by the author, matched to the GEM units.

Files in ``<data root>/<retirement.observed_dir>/`` (CSV or XLSX), one per country:

* BRA: ``ccee_cvu_BRA.csv|xlsx`` (CCEE unit variable cost, CVU);
* IND: ``merit_IND.csv|xlsx`` (variable cost by station of the MERIT portal, or the equivalent CEA/CERC publication).

Columns (case-insensitive): ``plant`` (name), ``cvu_usd_mwh`` (variable cost in USD/MWh, already converted by the author to 2024 USD, with the source and
the exchange rate noted in the file or in the manifest), optional ``lat`` and ``lon``. A plant is matched to the GEM unit whose plant or unit name has the highest
similarity (at least ``observed_match_min_ratio``) and, when both have coordinates, lies within ``observed_match_max_km``. The observed value replaces the modelled SRMC of the
matched units (``retirement.screen``); the match rate is reported. When a file is absent the status is ``pending`` and nothing is substituted (no silent fallback: the
status is written to the output and to the report).
"""

from __future__ import annotations

import unicodedata
from difflib import SequenceMatcher
from typing import Dict, Tuple

import numpy as np
import pandas as pd

FILES = {"BRA": "ccee_cvu_BRA", "IND": "merit_IND"}


def _norm(s: object) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def _geodesic_km(lat1, lon1, lat2, lon2, radius_km: float) -> float:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2.0 * radius_km * np.arcsin(np.sqrt(a))


def match(observed: pd.DataFrame, units: pd.DataFrame, min_ratio: float, max_km: float, earth_km: float) -> np.ndarray:
    """Observed cost (USD/MWh) per unit of ``units`` (NaN where no plant matches); when several units match one plant each gets the plant value."""
    out = np.full(len(units), np.nan)
    names = [(_norm(p), _norm(f"{p} {u}")) for p, u in zip(units["plant_name"].fillna(""), units["unit_name"].fillna(""))]
    lat, lon = units["latitude"].to_numpy(float), units["longitude"].to_numpy(float)
    have_xy = {"lat", "lon"} <= set(observed.columns)
    for _, r in observed.iterrows():
        n = _norm(r["plant"])
        if not n or not np.isfinite(r["cvu_usd_mwh"]):
            continue
        for k, (pn, pun) in enumerate(names):
            ratio = max(SequenceMatcher(None, n, pn).ratio(), SequenceMatcher(None, n, pun).ratio())
            if ratio < min_ratio:
                continue
            if have_xy and np.isfinite(r["lat"]) and np.isfinite(r["lon"]) and _geodesic_km(r["lat"], r["lon"], lat[k], lon[k], earth_km) > max_km:
                continue
            out[k] = float(r["cvu_usd_mwh"])
    return out


def read_observed(path) -> pd.DataFrame:
    df = pd.read_excel(path) if str(path).lower().endswith(("xlsx", "xls")) else pd.read_csv(path)
    df.columns = [str(c).strip().lower() for c in df.columns]
    miss = {"plant", "cvu_usd_mwh"} - set(df.columns)
    if miss:
        raise ValueError(f"{path}: missing columns {sorted(miss)}")
    df["cvu_usd_mwh"] = pd.to_numeric(df["cvu_usd_mwh"], errors="coerce")
    return df


def observed_srmc(settings, iso: str, units: pd.DataFrame) -> Tuple[np.ndarray | None, Dict[str, object]]:
    """(observed variable cost per unit or None, status dict)."""
    stem = FILES.get(iso)
    if stem is None:
        return None, {"status": "not applicable", "detail": "no observed source defined for this country"}
    d = settings.data_dir("raw_new").parent / settings.retirement.observed_dir
    found = [d / f"{stem}{ext}" for ext in (".csv", ".xlsx", ".xls") if (d / f"{stem}{ext}").is_file()]
    if not found:
        return None, {"status": "pending", "detail": f"file {stem}.csv|xlsx not found in {settings.retirement.observed_dir}; modelled SRMC used for every unit"}
    obs = read_observed(found[0])
    rt = settings.retirement
    vec = match(obs, units, rt.observed_match_min_ratio, rt.observed_match_max_km, settings.competitiveness.constants.earth_radius_km)
    n = int(np.isfinite(vec).sum())
    return vec, {"status": "matched", "file": found[0].name, "plants_in_file": int(len(obs)), "units_matched": n, "units_total": int(len(units)),
                 "match_rate_units": n / max(1, len(units)), "capacity_matched_share": float(units["capacity_mw"].to_numpy(float)[np.isfinite(vec)].sum() / units["capacity_mw"].sum())}
