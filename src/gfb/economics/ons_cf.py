"""D-62: capacity factor of each accepted Brazilian unit from the ONS hourly plant generation of 2023 (sensitivity beside the base, which keeps one fleet factor per fuel).

* A unit takes a factor only through the reviewed unit table of S2 (``config/bra_unit_crosswalk.csv``), accepted rows only, and only for the fuels of ``config/bra_capacity_factor.yaml``.
  The ANEEL code of the row (ONS column ``ceg``; the ONS writes the last segment with two digits, ANEEL with one: both are normalized) selects the ONS records. Units that share one
  record share its generation in proportion to their capacity, so they have the same factor. A composite row sums its records and needs all of them in the ONS file.
* The factor is generation / (capacity x hours), with the capacity of the unit in the model (GEM) and the hours of ``settings.yaml``: the repository holds no ANEEL capacity, and with
  this denominator the modelled generation of the unit equals the generation of the ONS record (choice of this study, reversible). An observed factor above one is kept and listed, not changed; the rescaled variant limits each unit to 1.0.
* **N** (D-62): a unit without a usable factor takes the fleet factor of the draw and the modelled cost, **never a factor of zero**. N is a unit that is not in the ONS file (or whose
  hours are all empty), or whose generation sums to zero; both are counted and listed separately.
* ``apply_unit_capacity_factors`` has two variants: ``rescale`` makes the capacity-weighted mean of the units with data equal to the fleet factor of the draw (by fuel); without it
  the factors are as observed.

The ONS files are checked (sha256 and row count of ``ons_csv_manifest.csv``) before they are read. Missing files or a mismatch raise ``CapacityFactorError``.
"""

from __future__ import annotations

import csv
import functools
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from gfb.acquisition import ons_csv
from gfb.economics import observed as O

CONFIG = Path(__file__).resolve().parents[3] / "config" / "bra_capacity_factor.yaml"


class CapacityFactorError(Exception):
    pass


def read_config(path: Path | None = None) -> dict:
    """``config/bra_capacity_factor.yaml``; a missing file, a missing key or an invalid variant is an error."""
    path = CONFIG if path is None else path
    if not path.is_file():
        raise CapacityFactorError(f"capacity-factor file not found: {path.name}")
    c = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    miss = {"ons_dir", "year", "file_pattern", "fuels", "variants", "chunk_rows"} - set(c)
    if miss:
        raise CapacityFactorError(f"{path.name}: missing keys {sorted(miss)}")
    for name, v in c["variants"].items():
        if set(v) != {"rescale"} or not isinstance(v["rescale"], bool):
            raise CapacityFactorError(f"{path.name}: variant {name!r} needs exactly the boolean key rescale")
    if not c["fuels"] or not set(c["fuels"]) <= {"coal", "gas"}:
        raise CapacityFactorError(f"{path.name}: fuels must be a non-empty subset of coal and gas")
    return c


def normalize_ceg(text: str) -> str:
    """ANEEL and ONS codes without the leading zeros of the last segment (``...-2.01`` equals ``...-2.1``)."""
    parts = text.strip().upper().split(".")
    if len(parts) > 1:
        parts[-1] = parts[-1].lstrip("0") or "0"
    return ".".join(parts)


def split_ceg(cell: str) -> list[str]:
    """Normalized codes of a table cell; a composite joins them with ``+``; an empty cell has none."""
    return [normalize_ceg(x) for x in cell.split("+") if x.strip()]


def read_generation(ons_dir: Path, config: dict, chunk_rows: int) -> pd.DataFrame:
    """Per normalized code: ``mwh`` (sum of the hourly values), ``rows`` and ``hours_empty`` (rows without a value, not counted as zero). Hash and row count are checked first."""
    ons_dir = Path(ons_dir)
    manifest = ons_dir / ons_csv.MANIFEST
    if not manifest.is_file():
        raise CapacityFactorError(f"manifest not found: {manifest.name}")
    with manifest.open(encoding="utf-8", newline="") as f:
        listed = {r["dest"]: r for r in csv.DictReader(f)}
    names = [config["file_pattern"].format(year=config["year"], month=m) for m in range(1, 13)]
    for name in names:
        if not (ons_dir / name).is_file():
            raise CapacityFactorError(f"ONS file not found: {name}")
        if name not in listed:
            raise CapacityFactorError(f"ONS file not in the manifest: {name}")
        if ons_csv.sha256_file(ons_dir / name) != listed[name]["sha256"]:
            raise CapacityFactorError(f"ONS file {name}: sha256 differs from the manifest")
    acc: dict[str, list[float]] = {}
    for name in names:
        total = 0
        for chunk in pd.read_csv(ons_dir / name, usecols=["ceg", "val_geracao"], dtype={"ceg": str, "val_geracao": float}, keep_default_na=False,
                                 na_values={"val_geracao": [""]}, chunksize=chunk_rows):
            total += len(chunk)
            g = chunk.groupby("ceg", sort=False)["val_geracao"].agg(mwh="sum", rows="size", filled="count")
            for ceg, mwh, n, filled in g.itertuples():
                a = acc.setdefault(ceg, [0.0, 0, 0])
                a[0] += float(mwh)
                a[1] += int(n)
                a[2] += int(filled)
        if total != int(listed[name]["rows"]):
            raise CapacityFactorError(f"ONS file {name}: {total} rows read, the manifest lists {listed[name]['rows']} (rows)")
    raw = pd.DataFrame.from_dict(acc, orient="index", columns=["mwh", "rows", "filled"])
    raw.index = [normalize_ceg(x) for x in raw.index]
    out = raw.groupby(level=0).sum()
    out["hours_empty"] = out["rows"] - out["filled"]
    return out[["mwh", "rows", "hours_empty"]]


def unit_capacity_factors(table: pd.DataFrame, units: pd.DataFrame, generation: pd.DataFrame, hours: float, fuels) -> tuple[np.ndarray, dict]:
    """(observed factor per unit of ``units``, NaN for N or for a unit outside the table's accepted rows and ``fuels``; status). Never a zero."""
    ids = units["gem_unit_id"].astype(str)
    missing, extra = sorted(set(ids) - set(table["gem_unit_id"])), sorted(set(table["gem_unit_id"]) - set(ids))
    if missing or extra or ids.duplicated().any():
        raise CapacityFactorError(f"unit table and screened units differ: not in the table {missing}, not screened {extra}, repeated {sorted(ids[ids.duplicated()])}")
    rows = table.set_index("gem_unit_id")
    accepted = ids.map(lambda u: rows.loc[u, "decision"] in O.ACCEPTED).to_numpy()
    cell = ids.map(lambda u: rows.loc[u, "aneel_ceg"].strip()).to_numpy()
    owner: dict[str, str] = {}
    for u, ok, text in zip(ids, accepted, cell, strict=True):
        for code in split_ceg(text) if ok else []:
            if owner.setdefault(code, text) != text:
                raise CapacityFactorError(f"ANEEL code {code} belongs to more than one row group of the unit table ({owner[code]!r} and {text!r})")
    cap = units["capacity_mw"].to_numpy(float)
    group_cap: dict[str, float] = {}
    for ok, text, c in zip(accepted, cell, cap, strict=True):
        if ok:
            group_cap[text] = group_cap.get(text, 0.0) + float(c)
    fuel = units["fuel_group"].astype(str).to_numpy()
    cf = np.full(len(units), np.nan)
    by_fuel = {f: {"accepted": 0, "with_factor": 0, "n_no_data": 0, "n_zero_generation": 0} for f in sorted(set(fuel))}
    no_data, zero_gen, above_one = [], [], []
    outside = 0
    for i, (uid, ok, text, f) in enumerate(zip(ids, accepted, cell, fuel, strict=True)):
        if not ok:
            continue
        by_fuel[f]["accepted"] += 1
        if f not in fuels:
            outside += 1
            continue
        codes = split_ceg(text)
        have = [c for c in codes if c in generation.index]
        if not codes or len(have) < len(codes) or (generation.loc[have, "rows"] == generation.loc[have, "hours_empty"]).any():
            by_fuel[f]["n_no_data"] += 1
            no_data.append(uid)
            continue
        mwh = float(generation.loc[have, "mwh"].sum())
        if mwh <= 0.0:
            by_fuel[f]["n_zero_generation"] += 1
            zero_gen.append(uid)
            continue
        cf[i] = mwh / (group_cap[text] * hours)
        by_fuel[f]["with_factor"] += 1
        if cf[i] > 1.0:
            above_one.append(uid)
    status = {"units_with_factor": int(np.isfinite(cf).sum()), "n_no_data": len(no_data), "n_zero_generation": len(zero_gen), "n_rejected_or_unmatched": int((~accepted).sum()),
              "n_outside_fuels": outside, "fuels": list(fuels), "by_fuel": by_fuel, "ids_no_data": no_data, "ids_zero_generation": zero_gen, "ids_factor_above_one": above_one}
    return cf, status


def apply_unit_capacity_factors(fleet_cf: np.ndarray, observed_cf: np.ndarray, cap_mw: np.ndarray, is_coal: np.ndarray, rescale: bool, capped: np.ndarray | None = None) -> np.ndarray:
    """Factor per unit for one draw. A unit with an observed factor above zero takes it (``rescale``: scaled, by fuel, so that the capacity-weighted mean of the units with data
    equals their fleet factor, then limited to 1.0 per unit); any other unit keeps the fleet factor, never zero.

    The limit (D-62, choice of this study, reversible) applies to the rescaled variant only: a factor above one is physically impossible. A limited unit lowers the weighted mean
    of its fuel below the fleet factor. ``capped`` (boolean, one per unit), if given, is overwritten with the units limited in this call."""
    out = np.array(fleet_cf, dtype=float)
    obs = np.asarray(observed_cf, dtype=float)
    have = np.isfinite(obs) & (obs > 0.0)
    if capped is not None:
        capped[:] = False
    if not rescale:
        out[have] = obs[have]
        return out
    cap = np.asarray(cap_mw, dtype=float)
    for mask in (np.asarray(is_coal, dtype=bool), ~np.asarray(is_coal, dtype=bool)):
        h = have & mask
        if h.any():
            out[h] = obs[h] * float((cap[h] * out[h]).sum() / (cap[h] * obs[h]).sum())
            over = h & (out > 1.0)
            out[over] = 1.0
            if capped is not None:
                capped |= over
    return out


@functools.lru_cache(maxsize=1)
def _generation_cached(ons_dir: str, year: int, pattern: str, chunk_rows: int) -> pd.DataFrame:
    return read_generation(Path(ons_dir), {"year": year, "file_pattern": pattern}, chunk_rows)


def brazil_unit_capacity_factors(settings, units: pd.DataFrame) -> tuple[np.ndarray, dict]:
    """(observed factor per screened unit, status) of Brazil from the repository table and the ONS files under the data root."""
    config = read_config()
    bra = O.read_bra_config()
    table = O.read_crosswalk(bra["crosswalk"])
    ons_dir = settings.paths.data_root / config["ons_dir"]                                  # relative to the data root
    hours = float(settings.competitiveness.constants.hours_per_year)
    generation = _generation_cached(str(ons_dir), int(config["year"]), config["file_pattern"], int(config["chunk_rows"]["central"]))
    cf, status = unit_capacity_factors(table, units, generation, hours, config["fuels"])
    return cf, status | {"year": config["year"], "hours_per_year": hours, "unit_table": bra["crosswalk"].name, "ons_dir": config["ons_dir"], "ons_records": len(generation)}
