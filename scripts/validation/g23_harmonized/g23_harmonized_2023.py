"""D-71 (G23, R2.2): harmonized 2023 comparison of the technical potential with Ember demand and capacity.

``python scripts/validation/g23_harmonized/g23_harmonized_2023.py --outputs <GFB_DATA_ROOT>/outputs --out <new directory>``

Inputs: ``manuscript_numbers.json`` and ``qc/potential_<ISO>.json`` of ``--outputs``, and the committed five-country 2023 extract of the Ember yearly file (CC BY 4.0, see
``ember_2023_brics5.provenance.json``). No download and no pipeline run. The output directory must not exist.
"""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ISO = ["BRA", "CHN", "IND", "RUS", "ZAF"]
YEAR = "2023"

ap = argparse.ArgumentParser()
ap.add_argument("--outputs", required=True, help="outputs directory of a pipeline run (manuscript_numbers.json and qc/)")
ap.add_argument("--out", required=True, help="new directory for the three result files")
ap.add_argument("--root-label", default="G32 canonical root", help="name of the pipeline root written in the release column")
args = ap.parse_args()
G32, OUT, LABEL = Path(args.outputs).as_posix(), Path(args.out).as_posix(), args.root_label


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


PROV = json.loads((HERE / "ember_2023_brics5.provenance.json").read_text(encoding="utf-8"))
EMBER = HERE / PROV["extract"]
if sha(EMBER) != PROV["extract_sha256"]:
    raise SystemExit("the Ember extract differs from its provenance record")
ember_sha, EURL, EACC = PROV["full_file_sha256"], PROV["url"], PROV["accessed_utc"]
ERELEASE = "Ember yearly generation file as downloaded %s (sha256 %s...); release label not stated in file" % (EACC, ember_sha[:12])

mn_path = G32 + "/manuscript_numbers.json"
mn_sha = sha(mn_path)
NUM = json.load(open(mn_path, encoding="utf-8"))["numbers"]
pot, pot_sha = {}, {}
for c in ISO:
    p = "%s/qc/potential_%s.json" % (G32, c)
    pot[c] = json.load(open(p, encoding="utf-8"))
    pot_sha[c] = sha(p)
TECH = {"solar_pv": "Solar", "wind_onshore": "Wind"}  # model tech -> Ember source

# ---- Ember extraction (exact strings, no recomputation) ----
E = {}
for d in csv.DictReader(open(EMBER, encoding="utf-8")):
    if d["Year"] == YEAR and d["ISO 3 code"] in ISO and d["Area type"] == "Country or economy":
        E[(d["ISO 3 code"], d["Electricity source"])] = d
rows, gaps = [], []
def add(country, metric, tech, value, unit, source, release, url, acc, notes):
    rows.append(dict(country=country, year=YEAR if "model_installed" not in metric else "", metric=metric,
                     technology=tech, value=value, unit=unit, source=source, release=release, url=url,
                     access_date=acc, notes=notes))
EMB_SRC = "Ember yearly electricity data, column '%s', Electricity source '%s'"
for c in ISO:
    for src, tech in (("Solar", "solar"), ("Wind", "wind"), ("Total generation", "total")):
        d = E.get((c, src))
        for col, metric, unit in (("Generation (TWh)", "generation", "TWh/yr"), ("Capacity (GW)", "capacity", "GW")):
            v = d[col] if d else ""
            if v == "":
                gaps.append("%s %s %s %s missing in Ember" % (c, YEAR, tech, metric)); continue
            note = ""
            if tech == "wind": note = "Ember Wind aggregates onshore and offshore; the model is onshore only"
            if tech == "solar" and metric == "capacity": note = "Ember capacity: AC basis not asserted by the file; base not stated (see README, DC/AC)"
            add(c, metric, tech, v, unit, EMB_SRC % (col, src), ERELEASE, EURL, EACC, note)
    for src, metric in (("Demand", "demand"), ("Net imports", "net_imports")):
        d = E.get((c, src)); v = d["Generation (TWh)"] if d else ""
        if v == "": gaps.append("%s %s %s missing in Ember" % (c, YEAR, metric)); continue
        n = "Ember demand = total generation + net imports (Ember definition, used as published)" if metric == "demand" else "Negative = net exports"
        add(c, metric, "total", v, "TWh/yr", EMB_SRC % ("Generation (TWh)", src), ERELEASE, EURL, EACC, n)

# ---- model capacity and GEM (complementary) ----
for c in ISO:
    for t, tl in (("solar_pv", "solar"), ("wind_onshore", "wind")):
        s = pot[c]["techs"][t]["sanity"]
        add(c, "model_installed_capacity", tl, repr(s["installed_gw"]), "GW",
            "potential_%s.json techs.%s.sanity.installed_gw" % (c, t),
            "%s; file sha256 %s...; installed_year=%s" % (LABEL, pot_sha[c][:12], s["installed_year"]), "n/a", "n/a",
            "Reference year of the model figure is %s, not 2023; solar base DC per model convention; not an Ember value" % s["installed_year"])
        k = "%s.%s.gem_operating_capacity_mw" % (c, t)
        if k in NUM:
            assert NUM[k]["unit"].lower().startswith("mw"), NUM[k]["unit"]
            add(c, "gem_operating_capacity_complementary", tl, repr(NUM[k]["value"] / 1000.0), "GW",
                "manuscript_numbers.json %s (%s)" % (k, NUM[k]["source"]), "%s; file sha256 %s..." % (LABEL, mn_sha[:12]), "n/a", "n/a",
                "Complementary only (GEM operating capacity, MW/1000); not equal to Ember or model installed capacity")
        else: gaps.append("GEM key missing %s" % k)

# ---- numerators (exact-theta technical potential, D-70) ----
NUMER = {}
for c in ISO:
    for t, tl in (("solar_pv", "solar"), ("wind_onshore", "wind")):
        th = NUM["%s.%s.min_cf.central.theta" % (c, t)]["value"]
        for q in ("p05", "p50", "p95"):
            for var, unit, m in (("potential_twh_yr", "TWh/yr", "potential_energy"), ("potential_gw", "GW", "potential_capacity")):
                k = "%s.%s.min_cf.central.%s.%s" % (c, t, var, q)
                e = NUM[k]; assert e["unit"] in ("TWh/yr", "GW"), e["unit"]
                NUMER[(c, tl, var, q)] = e["value"]
                add(c, m + "_" + q, tl, repr(e["value"]), unit, "manuscript_numbers.json " + k + " <- " + e["source"],
                    "%s; file sha256 %s...; theta=%s (central, exact, D-70)" % (LABEL, mn_sha[:12], th), "n/a", "n/a",
                    "Technical potential, DC solar; percentile of the potential Monte Carlo (main triangular, n=20000)")

# ---- ratios ----
def fval(c, tech, metric):
    for r in rows:
        if r["country"] == c and r["technology"] == tech and r["metric"] == metric and r["year"] == YEAR: return float(r["value"])
    return None
ratios = []
for c in ISO:
    for tl in ("solar", "wind"):
        for var, den_metric, den_tech, rtype, num_unit, den_unit in (
            ("potential_twh_yr", "demand", "total", "potential_over_demand", "TWh/yr", "TWh/yr"),
            ("potential_gw", "capacity", tl, "potential_over_installed_capacity", "GW", "GW")):
            den = fval(c, den_tech, den_metric)
            if den is None or den <= 0:
                gaps.append("%s %s %s: denominator missing" % (c, tl, rtype)); continue
            vals = {q: NUMER[(c, tl, var, q)] / den for q in ("p05", "p50", "p95")}
            note = "percentile interval conditional on a fixed %s denominator (Ember %s, no uncertainty attributed to Ember); not a joint confidence interval" % (YEAR, den_metric)
            if rtype.endswith("capacity"):
                note += ("; DC technical potential / AC installed capacity, indicative only (no conversion factor applied)" if tl == "solar"
                         else "; wind: Ember capacity aggregates onshore and offshore, model is onshore only; DC/AC does not apply, base of Ember capacity not stated")
            ratios.append(dict(country=c, technology=tl, ratio_type=rtype, year_denominator=YEAR,
                               numerator="technical potential (%s) exact theta" % num_unit, numerator_source="manuscript_numbers.json %s.<tech>.min_cf.central.%s" % (c, var),
                               denominator="%s %s %s (%s)" % (c, den_tech, den_metric, den_unit), denominator_value=repr(den),
                               denominator_source=EMB_SRC % ("Generation (TWh)" if den_metric == "demand" else "Capacity (GW)", "Demand" if den_metric == "demand" else {"solar": "Solar", "wind": "Wind"}[tl]),
                               p05=repr(vals["p05"]), p50=repr(vals["p50"]), p95=repr(vals["p95"]), unit="dimensionless (x); x100 = percent",
                               formula="p_q(numerator)/denominator, q in {5,50,95}", notes=note))

# ---- divergences (model installed vs Ember vs GEM), reported, nothing forced ----
div = []
for c in ISO:
    for t, tl in (("solar_pv", "solar"), ("wind_onshore", "wind")):
        m = float(pot[c]["techs"][t]["sanity"]["installed_gw"]); e = fval(c, tl, "capacity")
        g = NUM.get("%s.%s.gem_operating_capacity_mw" % (c, t)); g = g["value"] / 1000.0 if g else None
        div.append(dict(country=c, technology=tl, model_installed_gw=m, model_installed_year=pot[c]["techs"][t]["sanity"]["installed_year"],
                        ember_2023_capacity_gw=e, gem_operating_gw=g,
                        model_over_ember=(m / e if e else None), gem_over_ember=(g / e if (g is not None and e) else None),
                        reading="Differences reflect reference year (model 2025 vs Ember 2023), basis (DC vs not stated), coverage (Ember wind includes offshore), definition and source; none reconciled or adjusted"))

# ---- validation ----
for r in ratios:
    assert all(math.isfinite(float(r[q])) for q in ("p05", "p50", "p95"))
    assert float(r["p05"]) <= float(r["p50"]) <= float(r["p95"]), r
for r in rows:
    if r["value"] != "": assert math.isfinite(float(r["value"])), r
need = [(c, m, t) for c in ISO for m, t in (("generation", "solar"), ("generation", "wind"), ("generation", "total"), ("capacity", "solar"), ("capacity", "wind"), ("capacity", "total"), ("demand", "total"))]
miss = [n for n in need if fval(n[0], n[2], n[1]) is None]
if miss: gaps.append("required cells missing: %s" % miss)
assert len(ratios) == 20 or gaps, len(ratios)

os.makedirs(OUT, exist_ok=False)
cols = ["country", "year", "metric", "technology", "value", "unit", "source", "release", "url", "access_date", "notes"]
with open(OUT + "/g23_harmonized_2023.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, cols, lineterminator="\n"); w.writeheader(); w.writerows(rows)
rcols = list(ratios[0].keys())
with open(OUT + "/g23_ratios_2023.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, rcols, lineterminator="\n"); w.writeheader(); w.writerows(ratios)
meta = dict(task="G23", year=int(YEAR), countries=ISO, ember_sha256=ember_sha, ember_url=EURL, ember_accessed_utc=EACC,
            manuscript_numbers_sha256=mn_sha, potential_json_sha256=pot_sha, gaps=gaps,
            uncertainty="percentile interval of the potential conditional on fixed 2023 denominators; no uncertainty attributed to Ember",
            dc_ac="solar ratio potential/capacity is DC technical potential / AC installed capacity, indicative only")
json.dump(dict(meta=meta, long_table=rows, ratios=ratios, divergences=div), open(OUT + "/g23_harmonized_2023.json", "w", encoding="utf-8"), indent=1)
print("rows", len(rows), "ratios", len(ratios), "gaps", gaps)
