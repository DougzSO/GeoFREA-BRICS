"""Build the C16 scientific freeze directory (G33).

Read-only on every source. Subcommands:

* ``plan``  - compute the copy plan and sizes; writes nothing.
* ``build`` - create the (new) destination, copy the selected artifacts with source and
  destination SHA-256, write the full-root manifest, the environment record, the frozen
  claim/number table and the consistency checks. Refuses to run if the destination exists.
* ``seal``  - write ``SHA256SUMS.txt`` over every file of the destination (run after the
  hand-written documents were added).

All paths are arguments; nothing is hardcoded. Output is unbuffered with progress.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import shutil
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

CHUNK = 8 * 1024 * 1024
MAX_GROUP_MB = 400.0  # guard: a group above this raises instead of copying silently

PRODUCERS = {
    "criteria_": "src/gfb/criteria/run.py",
    "uncertainty_": "src/gfb/suitability/uncertainty.py",
    "potential_": "src/gfb/potential/mc.py",
    "gem_threshold": "src/gfb/potential/gem_threshold.py",
    "ghi_conversion": "src/gfb/potential/ghi_conversion.py",
    "lcoe_": "src/gfb/economics/lcoe.py",
    "competitiveness_": "src/gfb/economics/competitiveness.py",
    "retirement_": "src/gfb/economics/retirement.py",
    "investment_": "src/gfb/economics/investment.py",
    "sobol_": "src/gfb/sensitivity/sobol.py",
}
AGGREGATOR = "src/gfb/potential/numbers.py"
SOBOL_RUN = "outputs/qc/c14_runs/G32S4_FIVE_20261203"

REPO_DOCS = [
    "docs/METHODOLOGY.md", "docs/LIMITATIONS.md", "docs/OPEN_QUESTIONS.md", "docs/STATUS.md",
    "docs/CLAIM_NUMBER_TABLE.md", "docs/DATA_MANIFEST.md", "docs/RESULTS_C10.md", "docs/RESULTS_C11.md",
    "docs/RESULTS_C12.md", "docs/RESULTS_C13.md", "docs/RESULTS_C13b.md", "docs/RESULTS_C13c.md",
    "docs/RESULTS_C15.md",
]


def say(msg: str) -> None:
    print(msg, flush=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            block = fh.read(CHUNK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def run_git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return out.stdout.strip()


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def tree(base: Path, rel: str, skip: tuple[str, ...] = ()) -> list[Path]:
    root = base / rel
    if not root.exists():
        raise FileNotFoundError(f"missing source group: {root}")
    return sorted(p for p in root.rglob("*") if p.is_file() and not any(s in p.as_posix() for s in skip))


def plan_copies(a: argparse.Namespace) -> list[tuple[str, Path, str]]:
    """Return (role, source path, destination relative path)."""
    root, parent, repo = Path(a.root), Path(a.parent_root), Path(a.repo)
    items: list[tuple[str, Path, str]] = []

    def add(role: str, base: Path, files: list[Path], dest_prefix: str) -> None:
        for p in files:
            items.append((role, p, f"{dest_prefix}/{p.relative_to(base).as_posix()}"))

    add("numbers", root, [root / "outputs/manuscript_numbers.json"] + sorted((root / "outputs").glob("narrative_facts_*.json")), "artifacts/g32_root")
    add("qc_outputs", root, tree(root, "outputs/qc"), "artifacts/g32_root")
    add("validation_c15", root, tree(root, "outputs/validation"), "artifacts/g32_root")
    add("run_records", root, tree(root, "outputs/g32_s1") + tree(root, "outputs/g32_s2"), "artifacts/g32_root")
    add("figures", root, tree(root, "figures/manuscript/png") + tree(root, "figures/manuscript/pdf") + tree(root, "figures/manuscript/data"), "artifacts/g32_root")
    add("tables", root, tree(root, f"figures/manuscript/tables/{a.tables_run}"), "artifacts/g32_root")
    add("manifests", root, tree(root, "manifests"), "artifacts/g32_root")
    add("literature", root, tree(root, "literature"), "artifacts/g32_root")
    add("c14_official_reference", parent, tree(parent, f"outputs/qc/c14_runs/{a.c14_official}"), "artifacts/parent_root")
    tracked = run_git(repo, "ls-files", "src", "scripts", "config", "tests", "pyproject.toml", "requirements-win-py311.lock").splitlines()
    add("code_config", repo, [repo / t for t in tracked], "repo_snapshot")
    add("docs", repo, [repo / d for d in REPO_DOCS], "repo_snapshot")
    for d in a.evidence:
        ev = Path(d)
        add("external_evidence", ev.parent, sorted(p for p in ev.glob("*.md") if p.stat().st_size < 5_000_000), "external_evidence")
    for h in a.historical:
        hp = Path(h)
        items.append(("historical_pre_g32", hp, f"historical_pre_g32/{hp.name}"))
    return items


def cmd_plan(a: argparse.Namespace) -> None:
    items = plan_copies(a)
    by: dict[str, list[int]] = {}
    for role, p, _ in items:
        by.setdefault(role, []).append(p.stat().st_size)
    for role, sizes in by.items():
        mb = sum(sizes) / 1048576
        flag = "  <-- EXCEEDS GUARD" if mb > MAX_GROUP_MB else ""
        say(f"{role:24s} {len(sizes):5d} files {mb:9.1f} MB{flag}")
    say(f"total {len(items)} files {sum(s for v in by.values() for s in v) / 1048576:.1f} MB")
    say(f"destination exists: {Path(a.dest).exists()}")


def resolve(obj, tokens: list[str]):
    if not tokens:
        return obj
    for i in range(len(tokens), 0, -1):
        key = ".".join(tokens[:i])
        if isinstance(obj, dict) and key in obj:
            try:
                return resolve(obj[key], tokens[i:])
            except KeyError:
                continue
        if isinstance(obj, list) and i == 1 and tokens[0].lstrip("-").isdigit():
            idx = int(tokens[0])
            if -len(obj) <= idx < len(obj):
                return resolve(obj[idx], tokens[1:])
    raise KeyError(".".join(tokens))


def producer_for(file_name: str) -> str:
    for prefix, script in PRODUCERS.items():
        if file_name.startswith(prefix):
            return script
    return "UNRESOLVED"


def build_claim_table(a: argparse.Namespace, dest: Path, copy_rel: dict[str, str]) -> dict:
    root, repo = Path(a.root), Path(a.repo)
    data = json.loads((root / "outputs/manuscript_numbers.json").read_text(encoding="utf-8"))
    numbers = data["numbers"]
    commit_cache: dict[str, str] = {}
    sha_cache: dict[str, str] = {}
    json_cache: dict[str, object] = {}
    rows: list[list] = []
    stats = {"total": len(numbers), "match": 0, "mismatch": 0, "derived_expression": 0, "unresolved_path": 0,
             "missing_file": 0, "non_numeric_compare": 0}
    mismatches: list[str] = []
    t0 = time.time()
    for n, (key, ent) in enumerate(numbers.items(), 1):
        src = ent["source"]
        file_part, _, path_part = src.partition(": ")
        file_part, path_part = file_part.strip(), path_part.strip()
        fname = Path(file_part).name
        resolved = file_part
        note = ""
        if fname.startswith("sobol_") and fname != "sobol_independence.json":
            resolved = f"{SOBOL_RUN}/{fname}"
            note = "source path in manuscript_numbers.json does not exist; resolved to the G32 C14 run (G31 note 11)"
        if fname.startswith("competitiveness_") and "level_a" in path_part:
            # level (a) keys are not in the canonical level (b) file; look in the other recorded locations
            for alt in ("outputs/qc/competitiveness_level_a", "outputs/qc/competitiveness_s5_composite"):
                cand = f"{alt}/{fname}"
                if (root / cand).exists():
                    if cand not in sha_cache:
                        sha_cache[cand] = sha256_file(root / cand)
                        json_cache[cand] = json.loads((root / cand).read_text(encoding="utf-8"))
                    try:
                        resolve(json_cache[cand], path_part.replace("[", ".").replace("]", "").split("."))
                        resolved, note = cand, "level (a) keys: resolved in the file named here, not in the canonical level (b) file named by source_ref"
                        break
                    except KeyError:
                        continue
        fpath = root / resolved
        status = "NOT_CHECKED"
        if not fpath.exists():
            status = "MISSING_FILE"
            stats["missing_file"] += 1
        else:
            if resolved not in sha_cache:
                sha_cache[resolved] = sha256_file(fpath)
                json_cache[resolved] = json.loads(fpath.read_text(encoding="utf-8")) if fpath.suffix == ".json" else None
            if any(op in path_part for op in (" / ", " * ", " + ", " - ", "(")) or not path_part:
                status = "DERIVED_EXPRESSION"
                stats["derived_expression"] += 1
            else:
                try:
                    got = resolve(json_cache[resolved], path_part.replace("[", ".").replace("]", "").split("."))
                    want = ent["value"]
                    if isinstance(got, (int, float)) and isinstance(want, (int, float)) and not isinstance(got, bool):
                        ok = math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-12)
                        status = "MATCH" if ok else "MISMATCH"
                        stats["match" if ok else "mismatch"] += 1
                        if not ok and len(mismatches) < 200:
                            mismatches.append(f"{key}: manuscript={want!r} source={got!r} ({resolved})")
                    elif got == want:
                        status = "MATCH"
                        stats["match"] += 1
                    else:
                        status = "NON_NUMERIC_COMPARE"
                        stats["non_numeric_compare"] += 1
                except KeyError:
                    status = "UNRESOLVED_PATH"
                    stats["unresolved_path"] += 1
        script = producer_for(fname)
        if script != "UNRESOLVED" and script not in commit_cache:
            commit_cache[script] = run_git(repo, "log", "-1", "--format=%h", "--", script)
        rows.append([key, ent["command"], ent["unit"], ent["value"], src, resolved, sha_cache.get(resolved, ""),
                     script, commit_cache.get(script, ""), AGGREGATOR,
                     f"artifacts/g32_root/{resolved}" if (dest / "artifacts/g32_root" / resolved).exists() else "hash-only (not copied)",
                     status, note])
        if n % 2000 == 0:
            say(f"  claim table {n}/{len(numbers)} ({time.time() - t0:.0f}s)")
    write_csv(dest / "CLAIM_NUMBER_TABLE_FROZEN.csv",
              ["key", "command", "unit", "value", "source_ref", "source_file_resolved", "source_file_sha256",
               "producer_script", "producer_script_last_commit", "aggregator_script", "frozen_copy",
               "lineage_check", "note"], rows)
    stats["mismatch_samples"] = mismatches
    stats["meta"] = data["meta"]
    return stats


def cmd_build(a: argparse.Namespace) -> None:
    dest, root, repo = Path(a.dest), Path(a.root), Path(a.repo)
    if dest.exists():
        say(f"STOP: destination already exists: {dest}. Propose another name; nothing was written.")
        sys.exit(2)
    items = plan_copies(a)
    for role in {r for r, _, _ in items}:
        mb = sum(p.stat().st_size for r, p, _ in items if r == role) / 1048576
        if mb > MAX_GROUP_MB:
            raise RuntimeError(f"group {role} is {mb:.0f} MB, above the guard of {MAX_GROUP_MB} MB")
    dest.mkdir(parents=True)
    t0 = time.time()
    say(f"[1/5] copying {len(items)} files")
    rows, copy_rel, problems = [], {}, []
    for n, (role, src, rel) in enumerate(items, 1):
        sha_src = sha256_file(src)
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        sha_dst = sha256_file(target)
        ok = sha_src == sha_dst
        if not ok:
            problems.append(rel)
        rows.append([role, str(src.name), rel, src.stat().st_size, sha_src, sha_dst, "EQUAL" if ok else "DIFFERENT"])
        if role in ("qc_outputs", "numbers", "validation_c15", "run_records"):
            try:
                copy_rel[src.relative_to(root).as_posix()] = rel
            except ValueError:
                pass
        if n % 100 == 0 or n == len(items):
            say(f"  copied {n}/{len(items)} ({time.time() - t0:.0f}s)")
    write_csv(dest / "FREEZE_MANIFEST.csv", ["role", "name", "dest_relative", "bytes", "sha256_source", "sha256_dest", "check"], rows)
    if problems:
        say(f"BLOCKER: {len(problems)} copies differ from source: {problems[:5]}")

    say("[2/5] full root manifest (every file of the official G32 root)")
    files = sorted(p for p in root.rglob("*") if p.is_file() and dest not in p.parents)  # the freeze itself is not part of the root
    total = sum(p.stat().st_size for p in files)
    done, full, t1 = 0, [], time.time()
    for n, p in enumerate(files, 1):
        done += p.stat().st_size
        full.append([p.relative_to(root).as_posix(), p.stat().st_size, sha256_file(p)])
        if n % 50 == 0 or n == len(files):
            rate = done / max(time.time() - t1, 1e-9)
            say(f"  hashed {n}/{len(files)} files, {done / 1073741824:.2f}/{total / 1073741824:.2f} GB, eta {(total - done) / max(rate, 1):.0f}s")
    write_csv(dest / "FULL_ROOT_MANIFEST_data_g32.csv", ["relative_path", "bytes", "sha256"], full)

    say("[3/5] environment record")
    status = run_git(repo, "status", "--porcelain")
    env = {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_head": run_git(repo, "rev-parse", "HEAD"), "git_branch": run_git(repo, "branch", "--show-current"),
        "git_status_porcelain": status.splitlines(), "working_tree_clean": status == "",
        "python": sys.version, "platform": platform.platform(),
        "lock_sha256": sha256_file(repo / "requirements-win-py311.lock"), "pyproject_sha256": sha256_file(repo / "pyproject.toml"),
        "config_sha256": {p.name: sha256_file(p) for p in sorted((repo / "config").glob("*.yaml"))},
        "packages": sorted(f"{d.metadata['Name']}=={d.version}" for d in metadata.distributions()),
        "root_files": len(files), "root_bytes": total,
    }
    (dest / "ENVIRONMENT.json").write_text(json.dumps(env, indent=1), encoding="utf-8")

    say("[4/5] claim/number table with lineage check")
    stats = build_claim_table(a, dest, copy_rel)

    say("[5/5] consistency checks")
    checks: dict = {"claim_table": stats, "copy_problems": problems}
    meta = stats["meta"]
    checks["numbers_sha256_prefix"] = sha256_file(root / "outputs/manuscript_numbers.json")[:16]
    checks["parameters_sha256_meta_equals_current_config"] = meta["parameters_sha256"] == env["config_sha256"].get("parameters.yaml")
    checks["settings_sha256_meta_equals_current_config"] = meta["settings_sha256"] == env["config_sha256"].get("settings.yaml")
    promo = list(csv.DictReader((root / "manifests/promotion_S5_20261203.csv").open(encoding="utf-8")))
    bad = [r["destination_relative_g32"] for r in promo
           if not (root / r["destination_relative_g32"]).exists() or sha256_file(root / r["destination_relative_g32"]) != r["sha256_destination"]]
    checks["promotion_S5"] = {"rows": len(promo), "differs_now": bad}
    tr = root / "figures/manuscript/tables" / a.tables_run
    tm = json.loads((tr / "manifest.json").read_text(encoding="utf-8"))
    tbad = []
    for name, rec in tm["source_files"].items():
        cand = root / "figures/manuscript/data" / name
        if not cand.exists() or sha256_file(cand) != rec["sha256"]:
            tbad.append(name)
    checks["tables_manifest_source_files"] = {"listed": len(tm["source_files"]), "differs_now_from_figure_data": tbad}
    checks["table_files"] = sorted(p.relative_to(tr).as_posix() for p in tr.rglob("*") if p.is_file())
    figs = {p.name for p in (root / "figures/manuscript/png").glob("*.png")}
    checks["figure_png_count"] = len(figs)
    checks["figures_missing_pdf_or_data"] = sorted(
        n for n in figs if not (root / "figures/manuscript/pdf" / n.replace(".png", ".pdf")).exists())
    doc_text = (repo / "docs/STATUS.md").read_text(encoding="utf-8") + (repo / "docs/CLAIM_NUMBER_TABLE.md").read_text(encoding="utf-8")
    checks["docs_mention_numbers_prefix_and_count"] = {"1b5ca2f6": "1b5ca2f6" in doc_text, "11,476": "11,476" in doc_text}
    (dest / "CONSISTENCY_CHECKS.json").write_text(json.dumps(checks, indent=1, default=str), encoding="utf-8")
    say(f"claim table: {json.dumps({k: v for k, v in stats.items() if k not in ('mismatch_samples', 'meta')})}")
    say(f"build done in {time.time() - t0:.0f}s; copy problems: {len(problems)}")


def cmd_claims(a: argparse.Namespace) -> None:
    """Regenerate only the claim table (pass 2); pass 1 is kept under a superseded name. Not allowed after seal."""
    dest = Path(a.dest)
    if (dest / "SHA256SUMS.txt").exists():
        say("STOP: the freeze is sealed.")
        sys.exit(2)
    old = dest / "CLAIM_NUMBER_TABLE_FROZEN.csv"
    keep = dest / "superseded_pass1_CLAIM_NUMBER_TABLE_FROZEN.csv"
    if keep.exists() or not old.exists():
        say("STOP: pass 2 was already produced or pass 1 is missing.")
        sys.exit(2)
    old.rename(keep)
    stats = build_claim_table(a, dest, {})
    cc_path = dest / "CONSISTENCY_CHECKS.json"
    cc = json.loads(cc_path.read_text(encoding="utf-8"))
    cc["claim_table_pass1"] = cc.pop("claim_table")
    cc["claim_table"] = stats
    cc_path.write_text(json.dumps(cc, indent=1, default=str), encoding="utf-8")
    say(f"claim table pass 2: {json.dumps({k: v for k, v in stats.items() if k not in ('mismatch_samples', 'meta')})}")


def cmd_addendum(a: argparse.Namespace) -> None:
    """Explain the two raw differences of ``build`` (S5 promotion hashes after G28; tables manifest source locations)."""
    dest, root, parent = Path(a.dest), Path(a.root), Path(a.parent_root)
    out = dest / "CONSISTENCY_ADDENDUM.json"
    if out.exists() or (dest / "SHA256SUMS.txt").exists():
        say("STOP: addendum exists or the freeze is sealed.")
        sys.exit(2)
    cc = json.loads((dest / "CONSISTENCY_CHECKS.json").read_text(encoding="utf-8"))
    regen = {r["relative_path"].replace("\\", "/"): r for r in csv.DictReader((parent / "figures/G28_REGEN_MANIFEST_20261206.csv").open(encoding="utf-8-sig"))}
    removal = (parent / "figures/G28_REMOVAL_LOG_20261206.csv").read_text(encoding="utf-8-sig")
    full = {r["relative_path"]: r["sha256"] for r in csv.DictReader((dest / "FULL_ROOT_MANIFEST_data_g32.csv").open(encoding="utf-8"))}
    explained, unexplained = [], []
    for rel in cc["promotion_S5"]["differs_now"]:
        sub = rel.removeprefix("figures/manuscript/")
        if rel not in full and Path(rel).name in removal:
            explained.append([rel, "REMOVED_IN_G28 (obsolete aggregate, backup hash verified per G28 log)"])
        elif sub in regen and full.get(rel, "").lower() == regen[sub]["sha256_new"].lower():
            explained.append([rel, f"REGENERATED_IN_G28 (current hash equals sha256_new of the G28 manifest, state {regen[sub]['state']})"])
        else:
            unexplained.append(rel)
    tm = json.loads((next((root / "figures/manuscript/tables").glob(f"{a.tables_run}")) / "manifest.json").read_text(encoding="utf-8"))
    tbad = []
    for name, rec in tm["source_files"].items():
        cands = [root / "outputs" / name, root / "figures/manuscript/data" / name]
        found = [c for c in cands if c.exists()]
        if not found or sha256_file(found[0]) != rec["sha256"]:
            tbad.append(name)
    res = {"promotion_S5_differences": {"total": len(cc["promotion_S5"]["differs_now"]), "explained": len(explained),
                                        "unexplained": unexplained, "explained_detail": explained},
           "tables_manifest_source_files": {"listed": len(tm["source_files"]), "hash_differs_or_missing_now": tbad}}
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    say(json.dumps({k: (v if k != "promotion_S5_differences" else {x: y for x, y in v.items() if x != "explained_detail"}) for k, v in res.items()}))


def cmd_seal(a: argparse.Namespace) -> None:
    dest = Path(a.dest)
    out = dest / "SHA256SUMS.txt"
    if out.exists():
        say("STOP: SHA256SUMS.txt already exists; not overwriting.")
        sys.exit(2)
    files = sorted(p for p in dest.rglob("*") if p.is_file())
    lines = [f"{sha256_file(p)}  {p.relative_to(dest).as_posix()}" for p in files]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    say(f"sealed {len(lines)} files")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["plan", "build", "claims", "addendum", "seal"])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--root", required=True, help="official G32 data root")
    ap.add_argument("--parent-root", required=True, help="parent data root holding the official C14 run")
    ap.add_argument("--dest", required=True)
    ap.add_argument("--tables-run", required=True)
    ap.add_argument("--c14-official", required=True)
    ap.add_argument("--evidence", nargs="*", default=[], help="external audit folders (top-level *.md only)")
    ap.add_argument("--historical", nargs="*", default=[], help="pre-G32 documents kept as historical references")
    a = ap.parse_args()
    {"plan": cmd_plan, "build": cmd_build, "claims": cmd_claims, "addendum": cmd_addendum, "seal": cmd_seal}[a.command](a)


if __name__ == "__main__":
    main()
