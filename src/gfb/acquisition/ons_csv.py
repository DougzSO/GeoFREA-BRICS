"""ONS monthly hourly plant generation (D-62): parquet to CSV, and the verifier of the CSV manifest.

The project environment has no parquet reader, so the conversion runs in a separate environment through
``tools/ons_parquet_to_csv.py``, which gives this module a reader. Everything else is here and uses the
standard library only (``yaml`` is imported only to read the configuration)::

    python -m gfb.acquisition.ons_csv spec --out SPEC.json
    <converter python> tools/ons_parquet_to_csv.py --spec SPEC.json --data-root DIR --out-dir NEW_DIR
    python -m gfb.acquisition.ons_csv verify --out-dir NEW_DIR

One CSV per month: UTF-8, "," separator, LF line ends, ISO 8601 time without zone (as in the source), every
text copied as it is, null and empty text both written empty. A column holding both would lose the
difference, so it is an error. Sources are only read; the output folder must not exist. The manifest is
written last: a folder without it is an unfinished run.
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import hashlib
import json
import re
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Context, Decimal, Inexact
from pathlib import Path, PurePosixPath

ENTRY = "ons_generation"
MANIFEST = "ons_csv_manifest.csv"
REPORT = "conversion_report.json"
SPEC_KEYS = ("year", "source_subdir", "source_manifest", "file_pattern", "columns", "time_column",
             "value_column", "distinct_columns", "batch_rows", "min_free_gb", "note")
SUMMARY_FIELDS = ("rows", "empty_or_null", "time_min", "time_max", "distinct", "value_count", "value_sum",
                  "value_min", "value_max", "content_sha256")
MANIFEST_FIELDS = ["dest", "bytes", "sha256", "columns", "column_types", "null_counts", "empty_counts",
                   *SUMMARY_FIELDS, "source", "source_bytes", "source_sha256", "license", "note",
                   "python_version", "pyarrow_version", "converted_utc"]
RANGED = ("batch_rows", "min_free_gb")
NUMBER = re.compile(r"-?\d+(\.\d+)?([eE][-+]?\d+)?")
EXACT = Context(prec=60, traps=[Inexact])     # a sum that would need rounding is an error
GIB = 1024 ** 3


class OnsError(Exception):
    pass


@dataclass(frozen=True)
class SourceTable:
    """What a reader gives for one source file."""

    schema: Sequence[tuple[str, str]]                # (column, type), in file order
    num_rows: int                                    # from the file metadata
    batches: Callable[[], Iterable[list[list]]]      # each batch: one list of values per column


def _say(msg: str) -> None:
    print(msg, flush=True)


def check_spec(spec: dict) -> dict:
    missing = [k for k in SPEC_KEYS if k not in spec]
    if missing:
        raise OnsError(f"{ENTRY}: missing {', '.join(missing)}")
    named = [spec["time_column"], spec["value_column"], *spec["distinct_columns"]]
    unknown = [c for c in named if c not in spec["columns"]]
    if unknown:
        raise OnsError(f"{ENTRY}: columns not declared: {', '.join(unknown)}")
    return spec


def load_spec(path: Path) -> dict:
    """The configured entry, each ranged parameter replaced by its level in use."""
    import yaml

    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if ENTRY not in doc:
        raise OnsError(f"{path.name}: missing entry {ENTRY}")
    spec = dict(check_spec(doc[ENTRY]))
    use = spec.pop("use", None)
    for key in RANGED:
        levels = spec[key]
        if not isinstance(levels, dict) or set(levels) != {"low", "central", "high"} or use not in levels:
            raise OnsError(f"{ENTRY}: {key} needs low, central, high and a level in 'use'")
        spec[key] = levels[use]
    return spec


def expected_files(spec: dict) -> list[str]:
    return [spec["file_pattern"].format(year=spec["year"], month=m) for m in range(1, 13)]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def memory_probe() -> dict:
    """Free physical memory, and the peak working set and peak commit of this process, in bytes (Windows)."""
    if sys.platform != "win32":
        raise OnsError("the memory counters are read on Windows only")
    from ctypes import wintypes

    class SystemMemory(ctypes.Structure):       # MEMORYSTATUSEX
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD), *(
            (n, ctypes.c_ulonglong) for n in
            ("total_phys", "avail_phys", "total_page", "avail_page", "total_virtual", "avail_virtual",
             "avail_extended"))]

    class ProcessMemory(ctypes.Structure):      # PROCESS_MEMORY_COUNTERS
        _fields_ = [("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD), *(
            (n, ctypes.c_size_t) for n in
            ("peak_working_set", "working_set", "peak_paged_pool", "paged_pool", "peak_nonpaged_pool",
             "nonpaged_pool", "pagefile", "peak_pagefile"))]

    kernel, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GlobalMemoryStatusEx.argtypes = [ctypes.c_void_p]
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    system, process = SystemMemory(), ProcessMemory()
    system.length, process.cb = ctypes.sizeof(system), ctypes.sizeof(process)
    if not (kernel.GlobalMemoryStatusEx(ctypes.byref(system))
            and psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(process), process.cb)):
        raise OnsError("the memory counters could not be read")
    return {"free": system.avail_phys, "peak_working_set": process.peak_working_set,
            "peak_commit": process.peak_pagefile}


class Summary:
    """Facts of one month, accumulated row by row; the source and its CSV must give the same ones."""

    def __init__(self, spec: dict, name: str, month: int):
        columns = list(spec["columns"])
        self.name, self.columns = name, columns
        self.time_at = columns.index(spec["time_column"])
        self.value_at = columns.index(spec["value_column"])
        self.distinct_at = {c: columns.index(c) for c in spec["distinct_columns"]}
        self.prefix = f"{spec['year']:04d}-{month:02d}-"
        self.rows = 0
        self.nulls = [0] * len(columns)
        self.empty = [0] * len(columns)
        self.seen = {c: set() for c in self.distinct_at}
        self.time_min = self.time_max = None
        self.value_count, self.value_sum = 0, Decimal(0)
        self.low = self.high = None       # (number, text)
        self.digest = hashlib.sha256()

    def add(self, row: Sequence[str | None]) -> list[str]:
        """Count a row of texts (None for null) and return it as written in the CSV."""
        self.rows += 1
        for i, v in enumerate(row):
            if v is None:
                self.nulls[i] += 1
            elif v == "":
                self.empty[i] += 1
        text = ["" if v is None else v for v in row]
        self.digest.update(("\x1f".join(text) + "\x1e").encode("utf-8"))
        instant = text[self.time_at]
        if not instant.startswith(self.prefix):
            raise OnsError(f"{self.name}: row {self.rows}: instant {instant!r} outside {self.prefix[:-1]}")
        if self.time_min is None or instant < self.time_min:
            self.time_min = instant
        if self.time_max is None or instant > self.time_max:
            self.time_max = instant
        for column, i in self.distinct_at.items():
            if text[i]:
                self.seen[column].add(text[i])
        value = text[self.value_at]
        if value:
            if not NUMBER.fullmatch(value):
                raise OnsError(f"{self.name}: row {self.rows}: {value!r} is not a number")
            number = Decimal(value)
            self.value_count += 1
            self.value_sum = EXACT.add(self.value_sum, number)
            if self.low is None or number < self.low[0]:
                self.low = (number, value)
            if self.high is None or number > self.high[0]:
                self.high = (number, value)
        return text

    def result(self) -> dict:
        """The comparable facts, as the texts the manifest holds."""
        values = {
            "rows": self.rows,
            "empty_or_null": _json({c: a + b for c, a, b in zip(self.columns, self.nulls, self.empty)}),
            "time_min": self.time_min or "", "time_max": self.time_max or "",
            "distinct": _json({c: len(s) for c, s in self.seen.items()}),
            "value_count": self.value_count, "value_sum": str(self.value_sum),
            "value_min": self.low[1] if self.low else "", "value_max": self.high[1] if self.high else "",
            "content_sha256": self.digest.hexdigest(),
        }
        return {k: str(v) for k, v in values.items()}


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def _time_text(value, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, datetime) or value.tzinfo is not None or value.microsecond:
        raise OnsError(f"{name}: instant {value!r} is not a whole second without zone")
    return value.isoformat()


def source_rows(table: SourceTable, spec: dict, name: str) -> Iterator[list]:
    time_at = list(spec["columns"]).index(spec["time_column"])
    for batch in table.batches():
        batch = list(batch)
        batch[time_at] = [_time_text(v, name) for v in batch[time_at]]
        for row in zip(*batch, strict=True):
            if any(v is not None and not isinstance(v, str) for v in row):
                raise OnsError(f"{name}: a value outside the time column is not text")
            yield list(row)


def summarize_csv(path: Path, spec: dict, month: int) -> dict:
    """Read a CSV again and return its facts."""
    summary = Summary(spec, path.name, month)
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != summary.columns:
            raise OnsError(f"{path.name}: header differs from the declared columns")
        for row in reader:
            if len(row) != len(summary.columns):
                raise OnsError(f"{path.name}: line {reader.line_num}: {len(row)} fields")
            summary.add(row)
    return summary.result()


def check_sources(spec: dict, data_root: Path) -> list[dict]:
    """The twelve source files, each equal to its row of the source manifest (bytes and sha256)."""
    manifest = data_root / spec["source_manifest"]
    if not manifest.is_file():
        raise OnsError(f"source manifest not found: {spec['source_manifest']}")
    with open(manifest, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    checked = []
    for name in expected_files(spec):
        found = [r for r in rows if PurePosixPath(r["dest"]).name == name]
        if len(found) != 1:
            raise OnsError(f"{name}: {len(found)} rows in the source manifest, expected 1")
        relative = f"{spec['source_subdir']}/{name}"
        path = data_root / relative
        if not path.is_file():
            raise OnsError(f"{name}: file not found under the data root")
        size, sha = path.stat().st_size, sha256_file(path)
        if size != int(found[0]["bytes"]) or sha != found[0]["sha256"].lower():
            raise OnsError(f"{name}: bytes or sha256 differ from the source manifest")
        if not found[0]["license"]:
            raise OnsError(f"{name}: no license in the source manifest")
        checked.append({"path": path, "source": relative, "source_bytes": size, "source_sha256": sha,
                        "license": found[0]["license"]})
    return checked


def convert_month(spec: dict, month: int, source: dict, out_dir: Path, open_source: Callable) -> dict:
    """Write one CSV, read it again and return its manifest fields."""
    name = source["path"].name
    table = open_source(source["path"], spec["batch_rows"])
    declared = list(spec["columns"].items())
    if [tuple(c) for c in table.schema] != declared:
        raise OnsError(f"{name}: schema differs from the declared one: {list(table.schema)}")
    summary = Summary(spec, name, month)
    dest = out_dir / f"{source['path'].stem}.csv"
    part = dest.with_name(dest.name + ".part")
    with open(part, "x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(summary.columns)
        writer.writerows(summary.add(row) for row in source_rows(table, spec, name))
    if summary.rows != table.num_rows:
        raise OnsError(f"{name}: {summary.rows} rows read, the file metadata declares {table.num_rows} rows")
    mixed = [c for c, a, b in zip(summary.columns, summary.nulls, summary.empty) if a and b]
    if mixed:
        raise OnsError(f"{name}: columns with both null and empty values: {', '.join(mixed)}")
    facts = summary.result()
    again = summarize_csv(part, spec, month)
    wrong = [k for k in SUMMARY_FIELDS if again[k] != facts[k]]
    if wrong:
        raise OnsError(f"{name}: the CSV read again differs in {', '.join(wrong)}")
    part.rename(dest)
    return {
        "dest": dest.name, "bytes": dest.stat().st_size, "sha256": sha256_file(dest),
        "columns": _json(summary.columns), "column_types": _json(dict(declared)),
        "null_counts": _json(dict(zip(summary.columns, summary.nulls))),
        "empty_counts": _json(dict(zip(summary.columns, summary.empty))),
        **facts, **{k: v for k, v in source.items() if k != "path"},
    }


def convert(spec: dict, data_root: Path, out_dir: Path, open_source: Callable, versions: dict,
            probe: Callable[[], dict] = memory_probe) -> dict:
    """Convert the twelve months into a new folder and return the run report."""
    check_spec(spec)
    free = probe()["free"]
    if free < spec["min_free_gb"] * GIB:
        raise OnsError(f"free memory {free / GIB:.2f} GB is below {spec['min_free_gb']} GB")
    if out_dir.exists():
        raise OnsError(f"output folder exists, nothing is overwritten: {out_dir.name}")
    started = time.monotonic()
    sources = check_sources(spec, data_root)
    _say(f"12 source files equal to the source manifest; free memory {free / GIB:.2f} GB")
    out_dir.mkdir(parents=True)
    rows = []
    for month, source in enumerate(sources, 1):
        row = convert_month(spec, month, source, out_dir, open_source)
        row.update(note=spec["note"], python_version=versions["python"], pyarrow_version=versions["pyarrow"],
                   converted_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
        rows.append(row)
        elapsed = time.monotonic() - started
        _say(f"{month}/12 {row['dest']}: {row['rows']} rows, {elapsed:.0f} s elapsed, "
             f"about {elapsed / month * (12 - month):.0f} s left")
    with open(out_dir / MANIFEST, "x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    memory = probe()
    report = {
        "files": len(rows), "rows": sum(int(r["rows"]) for r in rows),
        "seconds": round(time.monotonic() - started, 1), "free_bytes_before": free,
        "peak_working_set_bytes": memory["peak_working_set"], "peak_commit_bytes": memory["peak_commit"],
        "manifest_sha256": sha256_file(out_dir / MANIFEST), "versions": versions,
    }
    (out_dir / REPORT).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return report


def _relative(text: str) -> bool:
    return bool(text) and "\\" not in text and ":" not in text and not text.startswith("/") \
        and ".." not in text.split("/")


def verify(spec: dict, data_root: Path, out_dir: Path) -> dict:
    """Check a converted folder against its manifest and the sources; raise on the first difference."""
    check_spec(spec)
    manifest = out_dir / MANIFEST
    if not manifest.is_file():
        raise OnsError(f"{MANIFEST} not found: unfinished or foreign folder")
    with open(manifest, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != MANIFEST_FIELDS:
            raise OnsError(f"{MANIFEST}: unexpected header")
        rows = list(reader)
    for r in rows:
        if not (_relative(r["dest"]) and _relative(r["source"])):
            raise OnsError(f"{MANIFEST}: dest and source must be relative paths")
        if not r["license"]:
            raise OnsError(f"{r['dest']}: empty license")
    names = [f"{Path(n).stem}.csv" for n in expected_files(spec)]
    if sorted(r["dest"] for r in rows) != sorted(names):
        raise OnsError(f"{MANIFEST}: the twelve months must be listed once each")
    extra = sorted({p.name for p in out_dir.iterdir()} - {*names, MANIFEST, REPORT})
    if extra:
        raise OnsError(f"files not listed in the manifest: {', '.join(extra)}")
    sources = {s["source"]: s for s in check_sources(spec, data_root)}
    by_dest = {r["dest"]: r for r in rows}
    for month, name in enumerate(names, 1):
        row, path = by_dest[name], out_dir / name
        source = sources.get(row["source"])
        if source is None or Path(row["source"]).stem != path.stem \
                or row["source_sha256"] != source["source_sha256"]:
            raise OnsError(f"{name}: source differs from the source manifest")
        if not path.is_file() or path.stat().st_size != int(row["bytes"]) or sha256_file(path) != row["sha256"]:
            raise OnsError(f"{name}: bytes or sha256 differ from the manifest")
        columns = list(spec["columns"])
        if row["columns"] != _json(columns) or row["column_types"] != _json(spec["columns"]):
            raise OnsError(f"{name}: schema in the manifest differs from the declared one")
        facts = summarize_csv(path, spec, month)
        wrong = [k for k in SUMMARY_FIELDS if facts[k] != row[k]]
        if wrong:
            raise OnsError(f"{name}: the content differs from the manifest in {', '.join(wrong)}")
        # The CSV cannot tell null from empty text; each column holds one of them, and the two counts add up.
        nulls, empty = json.loads(row["null_counts"]), json.loads(row["empty_counts"])
        total = json.loads(facts["empty_or_null"])
        if any(nulls[c] + empty[c] != total[c] or (nulls[c] and empty[c]) for c in columns):
            raise OnsError(f"{name}: null and empty counts do not match the content")
        _say(f"{month}/12 {name}: {facts['rows']} rows verified")
    return {"files": len(rows), "rows": sum(int(r["rows"]) for r in rows)}


def main(argv=None) -> int:
    from gfb.core.config import load_settings

    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser(prog="python -m gfb.acquisition.ons_csv")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("spec", help="write the configured entry as JSON for the converter").add_argument(
        "--out", type=Path, required=True)
    sub.add_parser("verify", help="check a converted folder").add_argument("--out-dir", type=Path, required=True)
    a = ap.parse_args(argv)
    spec = load_spec(root / "config" / "acquisition.yaml")
    if a.command == "spec":
        with open(a.out, "x", encoding="utf-8") as f:
            f.write(json.dumps(spec, indent=1) + "\n")
    else:
        data_root = load_settings(root / "config" / "settings.yaml").paths.data_root
        _say(json.dumps(verify(spec, data_root, a.out_dir)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
