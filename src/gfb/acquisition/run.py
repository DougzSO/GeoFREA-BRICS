"""Run the approved downloads: ``python -m gfb.acquisition.run [--dry-run] [--only DL-05,...]``.

Writes ``manifests/raw_new_manifest.csv`` (url, sha256, bytes, accessed_utc, license) in the data root.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from gfb.acquisition import http
from gfb.acquisition import items as plan
from gfb.core.config import load_settings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    default_cfg = Path(__file__).resolve().parents[3] / "config" / "settings.yaml"
    ap.add_argument("--config", default=str(default_cfg))
    ap.add_argument("--dry-run", action="store_true", help="HEAD requests and disk check only")
    ap.add_argument("--only", default="", help="comma-separated item ids")
    a = ap.parse_args(argv)

    s = load_settings(Path(a.config))
    raw_new = s.data_dir("raw_new")
    manifest = s.data_dir("manifests") / "raw_new_manifest.csv"
    only = {x for x in a.only.split(",") if x}
    todo = [i for i in plan.all_items() if not only or i.id in only]
    if not all(i.id in plan.APPROVED_IDS for i in todo):
        raise SystemExit("item outside the approved plan")

    heads = {i: http.head(i.url) for i in todo}
    total = sum(h.size for h in heads.values())
    raw_new.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(raw_new).free
    print(
        f"{len(todo)} files, {total / 1e9:.3f} GB to transfer; free on the target drive "
        f"{free / 1e9:.1f} GB (minimum required 2x = {2 * total / 1e9:.1f} GB)",
        flush=True,
    )
    if free < 2 * total:
        print("NOT ENOUGH FREE SPACE", flush=True)
        return 2
    if a.dry_run:
        return 0
    done = 0
    for k, i in enumerate(todo, 1):
        h = heads[i]
        print(f"[{k}/{len(todo)}] {i.id} {i.country} {i.dest} ({h.size / 1e6:.1f} MB)", flush=True)
        sha = http.download(raw_new / i.dest, h)
        http.append_manifest(manifest, {
            "id": i.id, "layer": i.layer, "country": i.country, "url_requested": i.url,
            "url_final": h.url_final, "dest": i.dest, "bytes": h.size, "sha256": sha,
            "accessed_utc": http.utc_now(), "license": i.license, "note": i.note,
        })
        done += h.size
        print(f"  ok {done / 1e9:.2f}/{total / 1e9:.2f} GB", flush=True)
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
