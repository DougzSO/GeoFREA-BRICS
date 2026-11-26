"""Random number streams (decision D-17).

One independent stream per country x technology x analysis, derived from a single root seed with
``numpy.random.SeedSequence``. The spawn key is a stable function of the names, so a stream does
not depend on the order in which streams are requested. Root seed and spawn keys are exported to
the run manifest.
"""

from __future__ import annotations

import hashlib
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
    for field in ("root_seed", "numpy_version", "bit_generator"):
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
