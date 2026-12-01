"""Low-memory mode of ``acquire register`` and ``acquire verify`` (``--low-memory``).

Only the storage differs from the normal mode: the zip and its parts are streamed to temporary files
under the data root, each shapefile is read in batches, the API file is parsed site by site and the
sites of both sides are kept in SQLite, with their geometries as WKB. The zip validation, the grouping
by site and every check are those of ``acquire``. The union of the report-only area figures is not
computed.

A run needs ``min_free_gb`` of free physical memory before it opens any data. Its commit is compared
with ``max_commit_gb`` at each batch and site and again before the report is written, using the peak, so
an excess at any moment stops the run without a report. This is a check between steps, not a limit set
in the operating system. The memory counters are those of Windows.

Temporary files are removed at the end of a successful run, and only those the run created. After a
failure they are all kept.
"""

from __future__ import annotations

import contextlib
import ctypes
import functools
import gzip
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from gfb.acquisition import acquire as aq

GIB, MIB = 1024 ** 3, 1024 ** 2
EXTRA = "designation_eng"     # key of the informative column in a record


# --------------------------------------------------------------------------------------
# Memory counters
# --------------------------------------------------------------------------------------


@functools.cache
def _windows_counters() -> tuple:
    """The structures and functions of the counters, built once.

    ``ctypes.POINTER`` keeps every structure class it is given, so classes built at each reading would
    stay in memory (about 15 KB a reading, one reading per site).
    """
    from ctypes import wintypes

    class SystemMemory(ctypes.Structure):      # MEMORYSTATUSEX
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD), *(
            (name, ctypes.c_ulonglong) for name in
            ("total_phys", "avail_phys", "total_page", "avail_page", "total_virtual", "avail_virtual",
             "avail_extended"))]

    class ProcessMemory(ctypes.Structure):     # PROCESS_MEMORY_COUNTERS
        _fields_ = [("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD), *(
            (name, ctypes.c_size_t) for name in
            ("peak_working_set", "working_set", "peak_paged_pool", "paged_pool", "peak_nonpaged_pool",
             "nonpaged_pool", "pagefile", "peak_pagefile"))]

    kernel, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(SystemMemory)]
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD]
    return SystemMemory, ProcessMemory, kernel, psapi


def memory_probe() -> dict:
    """Free physical memory, and the peak working set and peak commit of this process, in bytes."""
    if sys.platform != "win32":
        raise aq.AcquisitionError("--low-memory reads the memory counters of Windows only")
    SystemMemory, ProcessMemory, kernel, psapi = _windows_counters()
    system, process = SystemMemory(), ProcessMemory()
    system.length, process.cb = ctypes.sizeof(system), ctypes.sizeof(process)
    if not (kernel.GlobalMemoryStatusEx(ctypes.byref(system))
            and psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(process), process.cb)):
        raise aq.AcquisitionError("the memory counters could not be read")
    return {"free": system.avail_phys, "peak_working_set": process.peak_working_set,
            "peak_commit": process.peak_pagefile}


# --------------------------------------------------------------------------------------
# Incremental reader of one API file
# --------------------------------------------------------------------------------------


class JsonStream:
    """The values of a JSON text, one at a time, reading no more of it than the current value needs."""

    def __init__(self, stream, chunk: int):
        self.stream, self.chunk = stream, chunk
        self.text, self.at, self.ended = "", 0, False
        self.decoder = json.JSONDecoder()

    def fill(self) -> None:
        pending = self.text[self.at:]
        more = self.stream.read(max(self.chunk, len(pending)))     # doubles for a value larger than a block
        self.text, self.at, self.ended = pending + more, 0, not more

    def peek(self) -> str:
        """The next character that is not white space; empty at the end."""
        while True:
            while self.at < len(self.text) and self.text[self.at] in " \t\r\n":
                self.at += 1
            if self.at < len(self.text):
                return self.text[self.at]
            if self.ended:
                return ""
            self.fill()

    def take(self, wanted: str) -> str:
        char = self.peek()
        if not char or char not in wanted:
            raise ValueError(f"expected one of {wanted!r}, found {char!r}")
        self.at += 1
        return char

    def value(self):
        first = self.peek()
        while True:
            try:
                found, end = self.decoder.raw_decode(self.text, self.at)
            except ValueError:
                if self.ended:
                    raise
            else:
                # a number or a literal may go on in the next block
                if first in '{["' or self.ended or len(self.text) - end > 2:
                    self.at = end
                    return found
            self.fill()


def stream_download(path: Path, header: dict, chunk: int) -> Iterator[dict]:
    """The sites of one API file, one at a time; ``header`` receives the other keys of the file."""
    failure = None
    try:
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            doc = JsonStream(stream, chunk)
            doc.take("{")
            closing = ""
            while closing != "}":
                key = doc.value()
                doc.take(":")
                if key != "sites":
                    header[key] = doc.value()
                else:
                    header[key] = True
                    doc.take("[")
                    separator = doc.take("]") if doc.peek() == "]" else ""
                    while separator != "]":
                        yield doc.value()
                        separator = doc.take(",]")
                closing = doc.take(",}")
            if doc.peek():
                raise ValueError("text after the document")
    except (OSError, EOFError, ValueError) as exc:
        failure = type(exc).__name__
    if failure:
        raise aq.AcquisitionError(f"{path.name}: unreadable download ({failure})")
    if not {"sites", "total_count"} <= set(header):
        raise aq.AcquisitionError(f"{path.name}: the download lacks 'sites' or 'total_count'")


# --------------------------------------------------------------------------------------
# Sites on disk
# --------------------------------------------------------------------------------------


class Geometries(Sequence):
    """The geometries of one site, read from disk when first used. Their number is known without it."""

    def __init__(self, store: SiteStore, site_id: int, count: int):
        self.store, self.site_id, self.count, self.loaded = store, site_id, count, None

    def __len__(self) -> int:
        return self.count

    def __getitem__(self, k):
        if self.loaded is None:
            self.loaded = self.store.geometries(self.site_id)
        return self.loaded[k]


class SiteStore(Mapping):
    """The result of ``acquire.by_site``, kept in SQLite: attributes as JSON, geometries as WKB."""

    def __init__(self, db: sqlite3.Connection, side: str):
        self.db, self.sites, self.geoms = db, f"site_{side}", f"geom_{side}"
        self.ids: dict[int, None] = {}      # in the order of the first record of each site
        self.has_extra = False
        db.execute(f"CREATE TABLE {self.sites} (site_id INTEGER PRIMARY KEY, meta TEXT, geometries INTEGER)")
        db.execute(f"CREATE TABLE {self.geoms} (site_id INTEGER, k INTEGER, wkb BLOB, "
                   "PRIMARY KEY (site_id, k)) WITHOUT ROWID")

    def row(self, site_id: int):
        return self.db.execute(f"SELECT meta, geometries FROM {self.sites} WHERE site_id = ?",
                               (site_id,)).fetchone()

    def add(self, records: list[dict]) -> None:
        """Merge the records into their sites, one at a time, so that sums keep the order of reading."""
        import shapely

        for r in records:
            [(i, new)] = aq.by_site([r]).items()
            old = self.row(i) if i in self.ids else None
            meta = json.loads(old[0]) if old else {"gis_area": None, "values": {}, "realm": [], "error": None,
                                                   "extra": []}
            count = old[1] if old else 0
            if new["gis_area"] is not None:
                meta["gis_area"] = (meta["gis_area"] or 0.0) + new["gis_area"]
            for key, values in new["values"].items():
                kept = meta["values"].setdefault(key, [])
                kept += [v for v in values if v not in kept]
            meta["realm"] = sorted(set(meta["realm"]) | new["realm"])
            meta["error"] = meta["error"] or new["error"]
            if EXTRA in r:
                self.has_extra = True
                if r[EXTRA] and str(r[EXTRA]) not in meta["extra"]:
                    meta["extra"].append(str(r[EXTRA]))
            for g in new["geometries"]:
                self.db.execute(f"INSERT INTO {self.geoms} VALUES (?, ?, ?)",
                                (i, count, shapely.to_wkb(g)))
                count += 1
            self.db.execute(f"INSERT OR REPLACE INTO {self.sites} VALUES (?, ?, ?)",
                            (i, json.dumps(meta), count))
            self.ids[i] = None
        self.db.commit()

    def geometries(self, site_id: int) -> list:
        import shapely

        rows = self.db.execute(f"SELECT wkb FROM {self.geoms} WHERE site_id = ? ORDER BY k",
                               (site_id,))
        return [shapely.from_wkb(blob) for (blob,) in rows]

    def extra(self, site_id: int) -> list[str]:
        return json.loads(self.row(site_id)[0])["extra"]

    def __getitem__(self, site_id: int) -> dict:
        if site_id not in self.ids:
            raise KeyError(site_id)
        text, count = self.row(site_id)
        meta = json.loads(text)
        return {"geometries": Geometries(self, site_id, count), "gis_area": meta["gis_area"],
                "values": {k: set(v) for k, v in meta["values"].items()}, "realm": set(meta["realm"]),
                "error": meta["error"]}

    def __contains__(self, site_id) -> bool:
        return site_id in self.ids

    def __iter__(self):
        return iter(self.ids)

    def __len__(self) -> int:
        return len(self.ids)


# --------------------------------------------------------------------------------------
# The mode
# --------------------------------------------------------------------------------------


class ZipStore(aq.InMemory):
    """``read_site_zip`` with the parts streamed to disk and each layer handed over in batches."""

    def __init__(self, run: LowMemory, take, columns: dict):
        super().__init__()        # ``records`` stays empty
        self.run, self.take, self.columns = run, take, columns

    def workdir(self):
        return contextlib.nullcontext(str(self.run.folder))     # removed by the run, not here

    def open_inner(self, outer: zipfile.ZipFile, name: str, tmp: str) -> zipfile.ZipFile:
        dest = Path(tmp) / Path(name).name
        with outer.open(name) as source:
            self.run.copy(source, dest)
        return zipfile.ZipFile(dest)

    def extract(self, inner: zipfile.ZipFile, member: str, folder: Path) -> None:
        with inner.open(member) as source:
            self.run.copy(source, folder / member)

    def layer(self, shp: Path, zc: dict, may_lack: tuple, layer: str) -> tuple[int, list[str]]:
        from pyogrio import read_info

        total, size = int(read_info(shp)["features"]), self.run.batch
        wanted = {**zc, "columns": {**zc["columns"], **self.columns}}
        lack = (*may_lack, *self.columns.values())
        read, fields, start = 0, None, time.monotonic()
        for skip in range(0, max(total, 1), size):      # one read even when empty, for the checks and columns
            self.run.checkpoint()
            got, cols = aq.read_layer(shp, wanted, lack, **({"skip_features": skip, "max_features": size}
                                                            if total else {}))
            absent = [k for k, c in self.columns.items() if c not in cols]
            records = [{**{k: v for k, v in r.items() if k not in absent}, "layer": layer} for r in got]
            self.take(records)
            fields = cols
            read += len(got)
            eta = (time.monotonic() - start) / max(read, 1) * (total - read)
            aq._say(f"  {shp.name}: {read}/{total} features, about {eta:.0f}s left")
            del got, records
        self.run.checkpoint()
        if read != total:
            raise aq.AcquisitionError(f"{shp.name}: {read} features read, {total} stated by the file")
        return read, fields


class LowMemory(aq.Normal):
    """One low-memory run of ``register`` or ``verify``."""

    keep_geometry = False

    def __init__(self, cfg: dict, root: Path, command: str, iso3: str, *, batch_features: int | None = None,
                 max_commit_gb: float | None = None, probe=None):
        lm = cfg["low_memory"]
        use = lm["use"]
        self.batch = lm["batch_features"][use] if batch_features is None else batch_features
        self.max_commit_gb = lm["max_commit_gb"][use] if max_commit_gb is None else max_commit_gb
        self.min_free_gb = lm["min_free_gb"][use]
        if self.batch < 1 or not self.max_commit_gb > 0:
            raise aq.AcquisitionError("the batch size and the commit limit must be positive")
        self.chunk, self.every = lm["stream_chunk_bytes"], lm["progress_every"]
        self.column = lm["informative_column"]
        self.root, self.base = Path(root).resolve(), Path(root).resolve() / lm["work_subdir"]
        self.prefix = f"{command}_{iso3}_"
        self.probe = probe or (lambda: memory_probe())
        self.folder: Path | None = None
        self.db: sqlite3.Connection | None = None
        self.informative: dict = {}
        self.free_at_start = 0

    def __enter__(self):
        # numpy reserves memory per BLAS thread when first imported; one thread is enough here
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
        self.free_at_start = self.probe()["free"]
        if self.free_at_start < self.min_free_gb * GIB:
            raise aq.AcquisitionError(f"free memory is {self.free_at_start / GIB:.2f} GB, below the "
                                      f"{self.min_free_gb} GB needed; no data was opened")
        self.made_base = not self.base.exists()
        self.base.mkdir(parents=True, exist_ok=True)
        self.folder = Path(tempfile.mkdtemp(prefix=self.prefix, dir=self.base))
        aq._say(f"low-memory mode: {self.free_at_start / GIB:.2f} GB free, batch of {self.batch} features, "
                f"commit limit {self.max_commit_gb} GB, temporary files in "
                f"{self.folder.relative_to(self.root).as_posix()}")
        return self

    def __exit__(self, kind, value, trace) -> None:
        if self.db is not None:
            self.db.close()
            self.db = None
        seen = self.probe()
        aq._say(f"low-memory peaks: working set {seen['peak_working_set'] / MIB:.0f} MB, "
                f"commit {seen['peak_commit'] / MIB:.0f} MB")
        shown = self.folder.relative_to(self.root).as_posix()
        if kind is not None:
            aq._say(f"temporary files kept in {shown}; nothing was deleted")
            return
        try:
            shutil.rmtree(self.folder)      # a directory made by this run
            if self.made_base and not any(self.base.iterdir()):
                self.base.rmdir()
        except OSError as exc:
            aq._say(f"  temporary files in {shown} could not be removed ({type(exc).__name__})")

    def checkpoint(self) -> None:
        peak = self.probe()["peak_commit"]
        if peak > self.max_commit_gb * GIB:
            raise aq.AcquisitionError(f"the commit of the process reached {peak / GIB:.2f} GB, above the limit of "
                                      f"{self.max_commit_gb} GB; no report was written")

    def copy(self, source, dest: Path) -> None:
        with open(dest, "wb") as out:
            shutil.copyfileobj(source, out, self.chunk)
        self.checkpoint()

    def store(self, side: str) -> SiteStore:
        if self.db is None:
            self.db = sqlite3.connect(self.folder / "sites.sqlite")
            self.db.execute("PRAGMA journal_mode = OFF")     # a temporary file: no recovery needed
            self.db.execute("PRAGMA synchronous = OFF")
        return SiteStore(self.db, side)

    def zip_content(self, path: Path, cfg: dict, iso3: str, release: str) -> tuple[dict, dict]:
        summary = aq.ZipSummary()
        counts = Counter()

        def take(records: list[dict]) -> None:
            summary.add(records)
            for r in records:
                if EXTRA in r:
                    counts["features_read_with_the_column"] += 1
                    counts["features_with_value"] += bool(r[EXTRA])
                    counts["features_differing_from_designation"] += bool(r[EXTRA]) and r[EXTRA] != r["designation"]

        content = aq.read_site_zip(path, cfg, iso3, release, ZipStore(self, take, {EXTRA: self.column}))
        self.informative = {"column": self.column, **(counts or {"not_available": "column absent"})}
        return content, summary.result()

    def api_side(self, path: Path, row: dict, cfg: dict) -> tuple[SiteStore, int, list[str]]:
        sites, header = self.store("api"), {}
        in_file = lacking = 0
        ids: set = set()
        batch: list[dict] = []
        start = time.monotonic()
        for site in stream_download(path, header, self.chunk):
            in_file += 1
            if aq.lacks_key(site, cfg["api"]):
                lacking += 1
                continue
            ids.add(site["site_id"])
            batch += aq.api_records([site])
            if len(batch) >= self.batch:
                sites.add(batch)
                batch.clear()
                self.checkpoint()
            if in_file % self.every == 0:
                total = int(row["total_obtained"] or 0)
                eta = (time.monotonic() - start) / in_file * max(total - in_file, 0)
                aq._say(f"  API site {in_file}/{total}, about {eta:.0f}s left")
        sites.add(batch)
        self.checkpoint()
        aq._say(f"  API file read: {in_file} sites")
        problems = aq.count_problems(row, header["total_count"], in_file, len(ids), lacking)
        return sites, header["total_count"], problems

    def zip_side(self, path: Path, cfg: dict, iso3: str, release: str) -> SiteStore:
        sites = self.store("zip")
        aq.read_site_zip(path, cfg, iso3, release, ZipStore(self, sites.add, {EXTRA: self.column}))
        return sites

    def report_fields(self, *sides) -> dict:
        """The ``execution`` block: the mode, its limits, the peaks so far and the informative count."""
        if sides:
            api, site = sides
            if site.has_extra:
                matched = [i for i in api if i in site]
                self.informative = {
                    "column": self.column, "matched_sites": len(matched),
                    "api_designation_not_among_zip_values": sum(
                        not api[i]["values"]["designation"] <= set(site.extra(i)) for i in matched)}
            else:
                self.informative = {"column": self.column, "not_available": "column absent"}
        seen = self.probe()
        return {"execution": {
            "mode": "low_memory", "batch_features": self.batch, "min_free_gb": self.min_free_gb,
            "free_gb_at_start": round(self.free_at_start / GIB, 3), "max_commit_gb": self.max_commit_gb,
            "peak_working_set_mb": round(seen["peak_working_set"] / MIB, 1),
            "peak_commit_mb": round(seen["peak_commit"] / MIB, 1),
            "peaks_measured": "before the report was serialized and written",
            "informative": {"note": "a count only, never a check", **self.informative},
        }}
