"""Free-memory gate for the country stages (G32-PREP item 11).

``Gate(config, log_path).stage(iso, name)`` is a context manager: it reads the free physical memory before the stage and raises
``MemoryGateError`` (the stage does not start) when it is below the threshold of ``config/memory_gate.yaml``; while the stage runs a sampler
records the minimum free memory, and one JSON line per stage (ok or not) is appended to ``log_path``. A reader that cannot report the free
memory raises: there is no silent fallback.
"""

from __future__ import annotations

import contextlib
import ctypes
import json
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parents[3] / "config" / "memory_gate.yaml"
LEVELS = ("low", "central", "high")


class MemoryGateError(Exception):
    """Free memory is below the gate, or the gate configuration or reader is invalid."""


def _levels(block: object, where: str) -> dict[str, float]:
    if not isinstance(block, dict) or set(block) != set(LEVELS):
        raise MemoryGateError(f"{where}: needs exactly low, central and high")
    lo, ce, hi = (float(block[k]) for k in LEVELS)
    if not 0 < lo <= ce <= hi:
        raise MemoryGateError(f"{where}: needs 0 < low <= central <= high, got {lo}, {ce}, {hi}")
    return {"low": lo, "central": ce, "high": hi}


def validate_config(cfg: dict) -> dict:
    _levels(cfg.get("min_free_gb"), "min_free_gb")
    for iso, block in (cfg.get("by_country") or {}).items():
        _levels(block, f"by_country.{iso}")
    if not float(cfg.get("sample_seconds") or 0) > 0:
        raise MemoryGateError("sample_seconds must be positive")
    if not str(cfg.get("source") or "").strip():
        raise MemoryGateError("source is required")
    return cfg


def load_config(path: Path | None = None) -> dict:
    return validate_config(yaml.safe_load((path or CONFIG).read_text(encoding="utf-8")))


def threshold(cfg: dict, iso: str, level: str = "central") -> float:
    if level not in LEVELS:
        raise MemoryGateError(f"unknown gate level {level!r}")
    block = (cfg.get("by_country") or {}).get(iso) or cfg["min_free_gb"]
    return float(block[level])


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]


def read_free_gb() -> float:
    """Free physical memory in GB (Windows: GlobalMemoryStatusEx; Linux: MemAvailable). Any other system raises."""
    if sys.platform == "win32":
        status = _MemoryStatus()
        status.dwLength = ctypes.sizeof(_MemoryStatus)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise MemoryGateError("GlobalMemoryStatusEx failed")
        return status.ullAvailPhys / 1024**3
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        for line in meminfo.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                return float(line.split()[1]) / 1024**2
    raise MemoryGateError(f"no free-memory reader for platform {sys.platform}")


class Gate:
    def __init__(self, cfg: dict, log_path: Path, level: str = "central", free_reader: Callable[[], float] = read_free_gb):
        self.cfg, self.log_path, self.level, self.free_reader = validate_config(cfg), Path(log_path), level, free_reader

    @classmethod
    def for_settings(cls, settings, level: str = "central") -> Gate:
        """The repository gate; its log is ``<outputs>/qc/memory_gate.jsonl`` of the data root."""
        return cls(load_config(), settings.data_dir("outputs") / "qc" / "memory_gate.jsonl", level)

    def _log(self, row: dict) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row) + "\n")

    @contextlib.contextmanager
    def stage(self, iso: str, name: str) -> Iterator[None]:
        required = threshold(self.cfg, iso, self.level)
        before = float(self.free_reader())
        row = {"iso": iso, "stage": name, "level": self.level, "required_gb": required, "free_before_gb": before,
               "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        if before < required:
            self._log({**row, "ok": False, "error": "below the gate; the stage did not start"})
            raise MemoryGateError(f"{iso} stage {name}: {before:.2f} GB free, the gate asks {required:.2f} GB; stop, free memory and run again")
        low = [before]
        stop = threading.Event()

        def sample() -> None:
            while not stop.wait(float(self.cfg["sample_seconds"])):
                low.append(float(self.free_reader()))

        worker = threading.Thread(target=sample, daemon=True)
        t0 = time.time()
        worker.start()
        error = None
        try:
            yield
        except BaseException as exc:
            error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            stop.set()
            worker.join()
            after = float(self.free_reader())
            low.append(after)
            self._log({**row, "ok": error is None, "free_min_gb": min(low), "free_after_gb": after, "seconds": round(time.time() - t0, 1),
                       **({"error": error} if error else {})})
