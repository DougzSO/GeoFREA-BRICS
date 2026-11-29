"""Random number streams (decision D-17).

One independent stream per country x technology x analysis, derived from a single root seed with
``numpy.random.SeedSequence``. The spawn key is a stable function of the names, so a stream does
not depend on the order in which streams are requested. Root seed and spawn keys are exported to
the run manifest.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np


def _key(name: str) -> int:
    """Stable 32-bit integer for a name (not Python's salted ``hash``)."""
    return int.from_bytes(hashlib.sha256(name.encode("utf-8")).digest()[:4], "big")


class RunRng:
    def __init__(self, root_seed: int):
        if not isinstance(root_seed, int) or root_seed < 0:
            raise ValueError("root_seed must be a non-negative integer")
        self.root_seed = root_seed
        self._used: Dict[Tuple[str, str, str], Tuple[int, int, int]] = {}

    def spawn_key(self, country: str, tech: str, analysis: str) -> Tuple[int, int, int]:
        return (_key(country), _key(tech), _key(analysis))

    def stream(self, country: str, tech: str, analysis: str) -> np.random.Generator:
        """Fresh generator for the triple; calling twice returns two generators with the same
        state (so a stage can be re-run reproducibly)."""
        key = self.spawn_key(country, tech, analysis)
        self._used[(country, tech, analysis)] = key
        return np.random.Generator(
            np.random.PCG64(np.random.SeedSequence(entropy=self.root_seed, spawn_key=key))
        )

    def manifest(self) -> Dict[str, object]:
        streams: List[Dict[str, object]] = [
            {"country": c, "tech": t, "analysis": a, "spawn_key": list(k)}
            for (c, t, a), k in sorted(self._used.items())
        ]
        return {
            "root_seed": self.root_seed,
            "numpy_version": np.__version__,
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "platform_system": platform.system(),
            "platform_machine": platform.machine(),
            "bit_generator": "PCG64",
            "streams": streams,
        }



def merge_rng_manifests(previous: dict | None, current: dict) -> dict:
    """Merge partial-run RNG manifests without dropping untouched streams.

    The root seed and generator environment must match. A named stream cannot
    silently change its spawn key across partial runs.
    """
    if previous is None:
        return current
    for field in (
        "root_seed",
        "numpy_version",
        "python_version",
        "python_implementation",
        "platform_system",
        "platform_machine",
        "bit_generator",
    ):
        old_value, new_value = previous.get(field), current.get(field)
        if old_value is not None and new_value is not None and old_value != new_value:
            raise ValueError(f"Cannot merge RNG manifests with different {field}: {old_value!r} != {new_value!r}")
    streams = {}
    for manifest in (previous, current):
        for item in manifest.get("streams", []):
            key = (item["country"], item["tech"], item["analysis"])
            old = streams.get(key)
            if old is not None and old.get("spawn_key") != item.get("spawn_key"):
                raise ValueError(f"Conflicting RNG spawn key for stream {key}")
            streams[key] = item
    merged = {**previous, **current}
    merged["streams"] = [streams[k] for k in sorted(streams)]
    return merged


@contextmanager
def _manifest_file_lock(path: Path) -> Iterator[None]:
    """Serialize read/merge/write operations for one manifest.

    The sidecar lock file is intentionally retained: deleting it can let
    concurrent writers lock different file objects for the same manifest.
    """
    lock_path = path.with_name(path.name + ".lock")
    with lock_path.open("a+b") as lock_file:
        lock_file.seek(0, os.SEEK_END)
        if lock_file.tell() == 0:
            lock_file.write(b"\\0")
            lock_file.flush()

        if os.name == "nt":
            import msvcrt

            deadline = time.monotonic() + 120.0
            while True:
                lock_file.seek(0)
                try:
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"Timed out locking RNG manifest: {path}")
                    time.sleep(0.05)

            try:
                yield
            finally:
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _atomic_write_manifest(path: Path, manifest: dict) -> None:
    """Write JSON through a unique same-directory temporary file."""
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            fd = -1
            handle.write(json.dumps(manifest, indent=1))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def write_rng_manifest(path: str | Path, current: dict) -> dict:
    """Lock, merge and atomically write a partial-run RNG manifest.

    Existing manifests from before runtime metadata was introduced remain
    readable. Their missing metadata is filled from the current manifest.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    with _manifest_file_lock(target):
        previous = (
            json.loads(target.read_text(encoding="utf-8"))
            if target.is_file()
            else None
        )
        merged = merge_rng_manifests(previous, current)
        _atomic_write_manifest(target, merged)

    return merged
