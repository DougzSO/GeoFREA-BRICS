"""G25 / C15 V2 (D-76, D-77): Brazil, ONS 2023 plant capacity factor against the modelled capacity factor.

Read-only on every input; writes only a new run directory under ``outputs/validation/C15/V2/BRA/`` of the data root.
No parameter is adjusted, no threshold exists, and a poor agreement is reported as it is.

    GFB_DATA_ROOT=... GFB_RAW_ROOT=... python scripts/validation/c15_v2_bra/c15_v2_bra.py --siga-csv SIGA.csv

Steps: (1) hourly ONS generation of the plants that carry an individual CEG (wind, solar), summed over 2023;
(2) key match to the ANEEL SIGA snapshot with the declared normalization (no silent matching); (3) capacity, coordinates and
entry date from SIGA; (4) modelled CF at the plant pixel from the same layers as the model (solar PVOUT/24, wind CF of the
IEC class of the pixel, D-21); (5) descriptive metrics with a bootstrap interval, plant-weighted and MW-weighted.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[3]
CONFIG = REPO / "config" / "c15_v2_bra.yaml"
ONS_COLS = ["din_instante", "cod_modalidadeoperacao", "nom_tipousina", "nom_usina", "ceg", "val_geracao"]


class V2Error(Exception):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def normalize_ons_key(ceg: str) -> str:
    """Last segment ``0N`` -> ``N`` (G24 diagnostic rule). Applied to the ONS key only; anything else is returned unchanged."""
    return re.sub(r"\.0(\d)$", r".\1", ceg.strip())


def _num(text) -> float:
    """SIGA numbers use a decimal comma in some columns; empty -> NaN."""
    if text is None:
        return float("nan")
    t = str(text).strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return float("nan")


# ------------------------------------------------------------------ ONS
def aggregate_ons(files: list[Path], cfg: dict, log=print) -> tuple[pd.DataFrame, dict]:
    """Per individually coded wind and solar plant: hours, hours with a value, MWh. Plus the totals of the records that carry no CEG ('-': sets of plants, MMGD),
    which cannot be matched to a plant and are only counted."""
    prefixes = {t: v["ons_type_prefix"] for t, v in cfg["technologies"].items()}
    acc: dict[tuple[str, str], dict] = {}
    unmatched_total: dict[str, dict] = {t: {"records": 0, "mwh": 0.0, "units": set()} for t in prefixes}
    for k, f in enumerate(files, 1):
        t0 = time.time()
        for ch in pd.read_csv(f, usecols=ONS_COLS, dtype=str, chunksize=int(cfg["chunk_rows"]), keep_default_na=False):
            typ = ch["nom_tipousina"].str.upper()
            for tech, pre in prefixes.items():
                sub = ch[typ.str.startswith(pre)]
                if sub.empty:
                    continue
                val = pd.to_numeric(sub["val_geracao"].str.replace(",", ".", regex=False), errors="coerce")
                has = val.notna()
                no_ceg = sub["ceg"].str.strip().isin(["-", ""])
                u = unmatched_total[tech]
                u["records"] += int(no_ceg.sum())
                u["mwh"] += float(val[no_ceg & has].sum())
                u["units"].update(sub.loc[no_ceg, "nom_usina"].unique().tolist())
                for ceg, g in sub[~no_ceg].groupby("ceg"):
                    e = acc.setdefault((tech, ceg), {"tech": tech, "ceg": ceg, "ons_name": g["nom_usina"].iloc[0], "ons_modality": g["cod_modalidadeoperacao"].iloc[0],
                                                     "hours": 0, "hours_with_value": 0, "mwh": 0.0, "negative_hours": 0, "months": set()})
                    gv = val.loc[g.index]
                    e["hours"] += len(g)
                    e["hours_with_value"] += int(gv.notna().sum())
                    e["mwh"] += float(gv.sum())
                    e["negative_hours"] += int((gv < 0).sum())
                    e["months"].add(k)
        log(f"  ONS month {k:02d}/{len(files)} read in {time.time() - t0:.1f}s", flush=True)
    rows = []
    for e in acc.values():
        e = dict(e)
        e["months"] = len(e["months"])
        rows.append(e)
    df = pd.DataFrame(rows, columns=["tech", "ceg", "ons_name", "ons_modality", "hours", "hours_with_value", "mwh", "negative_hours", "months"])
    df = df.sort_values(["tech", "ceg"]).reset_index(drop=True)
    summary = {t: {"records_without_ceg": v["records"], "mwh_without_ceg": v["mwh"], "units_without_ceg": sorted(v["units"])} for t, v in unmatched_total.items()}
    return df, summary


# ------------------------------------------------------------------ SIGA
def read_siga(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path, sep=";", dtype=str, encoding="utf-8", keep_default_na=False)
    need = {"CodCEG", "SigTipoGeracao", "DscFaseUsina", "DatEntradaOperacao", "MdaPotenciaFiscalizadaKw", "NumCoordNEmpreendimento", "NumCoordEEmpreendimento"}
    if need - set(raw.columns):
        raise V2Error(f"SIGA file lacks columns: {sorted(need - set(raw.columns))}")
    return raw


def match_to_siga(ons: pd.DataFrame, siga: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """One row per ONS plant with a status; no silent matching. MATCH_UNIQUE needs exactly one SIGA row for the normalized key and the same technology."""
    by_key = {k: g for k, g in siga.groupby("CodCEG")}
    cutoff = pd.Timestamp(cfg["full_year_cutoff"])
    lat0, lat1 = cfg["lat_bounds"]
    lon0, lon1 = cfg["lon_bounds"]
    out = []
    for r in ons.itertuples(index=False):
        key = normalize_ons_key(r.ceg)
        g = by_key.get(key)
        row = {"tech": r.tech, "ceg_ons": r.ceg, "ceg_normalized": key, "ons_name": r.ons_name, "ons_modality": r.ons_modality, "hours": r.hours, "hours_with_value": r.hours_with_value,
               "mwh": r.mwh, "match_status": "NO_MATCH", "siga_name": "", "siga_phase": "", "siga_entry_date": "", "capacity_mw": np.nan, "lat": np.nan, "lon": np.nan, "exclusion": ""}
        if g is None:
            row["exclusion"] = "NO_SIGA_MATCH"
        elif len(g) > 1:
            row["match_status"] = "AMBIGUOUS"
            row["exclusion"] = "AMBIGUOUS_SIGA_KEY"
        else:
            s = g.iloc[0]
            row.update(match_status="MATCH_UNIQUE", siga_name=s.get("NomEmpreendimento", ""), siga_phase=s["DscFaseUsina"], siga_entry_date=s["DatEntradaOperacao"],
                       capacity_mw=_num(s["MdaPotenciaFiscalizadaKw"]) / 1000.0, lat=_num(s["NumCoordNEmpreendimento"]), lon=_num(s["NumCoordEEmpreendimento"]))
            want = cfg["technologies"][r.tech]["siga_type"]
            entry = pd.to_datetime(s["DatEntradaOperacao"], errors="coerce")
            if s["SigTipoGeracao"] != want:
                row["exclusion"] = "TECHNOLOGY_MISMATCH"
            elif s["DscFaseUsina"] != cfg["siga_phase"]:
                row["exclusion"] = "NOT_IN_OPERATION"
            elif not np.isfinite(row["capacity_mw"]) or row["capacity_mw"] <= 0:
                row["exclusion"] = "NO_CAPACITY"
            elif pd.isna(entry):
                row["exclusion"] = "NO_ENTRY_DATE"
            elif entry > cutoff:
                row["exclusion"] = "ENTRY_AFTER_CUTOFF_PARTIAL_YEAR"
            elif not (np.isfinite(row["lat"]) and np.isfinite(row["lon"])) or not (lat0 <= row["lat"] <= lat1 and lon0 <= row["lon"] <= lon1):
                row["exclusion"] = "INVALID_COORDINATES"
        if not row["exclusion"] and (r.hours != cfg["hours_per_year"] or r.hours_with_value != cfg["hours_per_year"]):
            row["exclusion"] = "INCOMPLETE_ONS_HOURS"
        out.append(row)
    return pd.DataFrame(out)


def siga_fleet_mw(siga: pd.DataFrame, cfg: dict) -> dict:
    """Operating SIGA capacity per technology with entry on or before the cutoff: the (indicative) denominator of the coverage. SIGA is a current snapshot (D-76)."""
    cutoff = pd.Timestamp(cfg["full_year_cutoff"])
    entry = pd.to_datetime(siga["DatEntradaOperacao"], errors="coerce")
    mw = siga["MdaPotenciaFiscalizadaKw"].map(_num) / 1000.0
    res = {}
    for tech, v in cfg["technologies"].items():
        m = (siga["SigTipoGeracao"] == v["siga_type"]) & (siga["DscFaseUsina"] == cfg["siga_phase"]) & (entry <= cutoff)
        res[tech] = {"units": int(m.sum()), "capacity_mw": float(mw[m].sum())}
    return res


# ------------------------------------------------------------------ model CF
def model_cf(settings, lat: np.ndarray, lon: np.ndarray, tech: str) -> tuple[np.ndarray, np.ndarray]:
    """(modelled CF at the pixel, inside the country mask), the same layers and rules as the model (D-07, D-21). NaN where the layer has no value."""
    from gfb.criteria import core as C
    from gfb.criteria.run import Ctx
    from gfb.potential.gem_threshold import pixel_values

    ctx = Ctx(settings, "BRA")
    mask = pixel_values(ctx, lat, lon, ["country_mask.tif"])[0]
    inside = np.isfinite(mask) & (mask > 0)
    if tech == "solar_pv":
        cf = C.solar_cf(pixel_values(ctx, lat, lon, ["pvout_kwh_kwp_day.tif"])[0])
    else:
        v = pixel_values(ctx, lat, lon, ["wind_speed_100m.tif", "wind_cf_iec1.tif", "wind_cf_iec2.tif", "wind_cf_iec3.tif"])
        cf = C.wind_cf_by_class(v[0], v[1], v[2], v[3])[0]
    return np.asarray(cf, dtype=float), inside


# ------------------------------------------------------------------ metrics
def _wmean(x: np.ndarray, w: np.ndarray) -> float:
    return float(np.sum(x * w) / np.sum(w))


def metrics(obs: np.ndarray, mod: np.ndarray, mw: np.ndarray, cfg: dict) -> dict:
    """Descriptive metrics of (modelled - observed). Interval of the mean bias by plant bootstrap only if n >= min_n; otherwise NA with the reason."""
    n = int(obs.size)
    out = {"n": n, "matched_capacity_mw": float(mw.sum()) if n else 0.0}
    if n == 0:
        return out
    err = mod - obs
    out.update(
        observed_cf={"mean": float(obs.mean()), "median": float(np.median(obs)), "min": float(obs.min()), "max": float(obs.max()), "mw_weighted_mean": _wmean(obs, mw)},
        modelled_cf={"mean": float(mod.mean()), "median": float(np.median(mod)), "min": float(mod.min()), "max": float(mod.max()), "mw_weighted_mean": _wmean(mod, mw)},
        bias_mean=float(err.mean()), bias_median=float(np.median(err)), bias_mw_weighted_mean=_wmean(err, mw),
        mae=float(np.abs(err).mean()), rmse=float(np.sqrt((err**2).mean())),
        share_model_above_observed=float((err > 0).mean()),
    )
    ns = int(cfg["min_n_spearman"])
    out["spearman"] = float(pd.Series(obs).corr(pd.Series(mod), method="spearman")) if n >= ns else None
    if out["spearman"] is None or not np.isfinite(out["spearman"]):
        out["spearman"], out["spearman_note"] = None, f"NA: n={n} below {ns}, or a constant series"
    b = cfg["bootstrap"]
    if n >= int(b["min_n"]):
        rng = np.random.default_rng(int(b["seed"]))
        idx = rng.integers(0, n, size=(int(b["draws"]), n))
        bm = err[idx].mean(axis=1)
        bw = (err[idx] * mw[idx]).sum(axis=1) / mw[idx].sum(axis=1)
        out["bias_mean_p5_p95"] = [float(x) for x in np.percentile(bm, [5, 95])]
        out["bias_mw_weighted_p5_p95"] = [float(x) for x in np.percentile(bw, [5, 95])]
    else:
        out["bias_mean_p5_p95"] = None
        out["interval_note"] = f"NA: n={n} below {b['min_n']}; no interval is reported"
    return out


def label_gates(tech_block: dict) -> dict:
    """Evidence-quality classification of the protocol (not a pass/fail). G0-G3 pass is impossible here: the ONS file feeds D-62 (partial independence) and the boundaries differ."""
    return {
        "evidence_label": "VALIDATION-LIMITED",
        "overlap": "PARTIAL_OVERLAP",
        "G0_independence": "PARTIAL: the same ONS 2023 file feeds the D-62 capacity factor treatment of thermal units; no independence is claimed. The wind and solar model layers (GWA, Global Solar Atlas) do not use ONS.",
        "G1_data_integrity": "key match by declared normalization; ambiguous, unmatched, partial-year, incomplete-hour and invalid-coordinate plants are listed and excluded; no coordinate snapping",
        "G2_harmonization": "NOT EQUIVALENT: ONS is net generation of 2023 (curtailment, availability, wake and electrical losses, single weather year); the model is a long-term gross resource capacity factor of the pixel (no losses) and, for solar, a DC basis. A positive bias is expected from the boundary alone.",
        "G3_reproducibility": "inputs and their SHA-256 are in the run metrics file; script and configuration are in the repository",
        "G4_coverage": "see n, matched capacity and the coverage fields: individually coded plants are a small part of the fleet; sets of plants and MMGD records carry no CEG",
        "G5_interpretation": "plant-level comparison of a few plants; it is neither a validation of the potential nor of the national fleet",
    }


def run(settings, siga_csv: Path, out_root: Path, cfg: dict, log=print) -> Path:
    ons_dir = settings.data_dir("interim") / "ons_geracao_usina_2023_csv"
    files = [ons_dir / f"GERACAO_USINA-2_{cfg['year']}_{m:02d}.csv" for m in range(1, 13)]
    miss = [f.name for f in files if not f.is_file()]
    if miss:
        raise V2Error(f"ONS CSV files missing: {miss}")
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    run_dir = out_root / f"run_{stamp}"
    if run_dir.exists():
        raise V2Error(f"run directory exists: {run_dir}")
    log("reading ONS (12 files, about 750 MB; a few minutes)", flush=True)
    ons, unmatched = aggregate_ons(files, cfg, log)
    siga = read_siga(siga_csv)
    tab = match_to_siga(ons, siga, cfg)
    tab["model_cf"] = np.nan
    tab["observed_cf"] = np.nan
    tab["inside_country_mask"] = pd.Series([pd.NA] * len(tab), dtype="object")
    for tech in cfg["technologies"]:
        sel = (tab["tech"] == tech) & (tab["exclusion"] == "")
        if not sel.any():
            continue
        cf, inside = model_cf(settings, tab.loc[sel, "lat"].to_numpy(float), tab.loc[sel, "lon"].to_numpy(float), tech)
        tab.loc[sel, "model_cf"] = cf
        tab.loc[sel, "inside_country_mask"] = inside
        bad = np.where(~inside | ~np.isfinite(cf))[0]
        ids = tab.index[sel][bad]
        tab.loc[ids, "exclusion"] = np.where(~inside[bad], "OUTSIDE_COUNTRY_MASK", "MODEL_CF_NODATA")
    ok = tab["exclusion"] == ""
    tab.loc[ok, "observed_cf"] = tab.loc[ok, "mwh"] / (tab.loc[ok, "capacity_mw"] * cfg["hours_per_year"])
    tab["observed_cf_above_one"] = tab["observed_cf"] > 1.0
    fleet = siga_fleet_mw(siga, cfg)
    res = {"status": "DESCRIPTIVE_NOT_PASS_FAIL", **label_gates({}), "technologies": {}, "ons_records_without_ceg": unmatched}
    for tech in cfg["technologies"]:
        t = tab[tab["tech"] == tech]
        k = t[t["exclusion"] == ""]
        m = metrics(k["observed_cf"].to_numpy(float), k["model_cf"].to_numpy(float), k["capacity_mw"].to_numpy(float), cfg)
        m.update(ons_plants_with_ceg=len(t), exclusions=t[t["exclusion"] != ""]["exclusion"].value_counts().to_dict(), siga_operating_fleet_cutoff=fleet[tech],
                 coverage_capacity_share_of_siga_fleet=(m["matched_capacity_mw"] / fleet[tech]["capacity_mw"]) if fleet[tech]["capacity_mw"] else None,
                 ons_generation_with_ceg_mwh=float(t["mwh"].sum()), weighting="plant-weighted and MW-weighted both reported")
        res["technologies"][tech] = m
    res["inputs"] = {"siga_csv_sha256": sha256_file(siga_csv), "ons_csv_sha256": {f.name: sha256_file(f) for f in files}, "config_sha256": sha256_file(CONFIG)}
    res["generated_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    res["command"] = "scripts/validation/c15_v2_bra/c15_v2_bra.py --siga-csv <SIGA snapshot of 2026-11-26>"
    run_dir.mkdir(parents=True)
    tab.to_csv(run_dir / "matching_and_plant_table.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    (run_dir / "v2_metrics.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return run_dir


def main(argv=None) -> int:
    from gfb.core.config import load_settings

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--siga-csv", required=True, type=Path)
    a = ap.parse_args(argv)
    for v in ("GFB_DATA_ROOT", "GFB_RAW_ROOT"):
        if v not in os.environ:
            raise V2Error(f"environment variable {v} is required")
    settings = load_settings(REPO / "config" / "settings.yaml")
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    out_root = settings.data_dir("outputs") / "validation" / "C15" / "V2" / "BRA"
    run_dir = run(settings, a.siga_csv, out_root, cfg)
    print(f"written: {run_dir}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
