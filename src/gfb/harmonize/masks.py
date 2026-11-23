"""Scope masks of D-08 and D-20, as bit flags on the national grid, and their reported areas.

Bit 1: Russia solar, north of the measured PVOUT data limit (D-25, 60N)
Bit 2: Russia, north of 78N, all technologies (D-20)
Bit 4: Russia, east of 180E, all technologies (D-20 extension)
Bit 8: India wind, north of the GWA country file limit (D-20 extension)

A mask removes area from the eligible domain of the technologies it applies to; it never changes the
harmonized layers. Reported areas use A(phi) and are given in km2 and as a share of the national area.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np

from gfb.core.schemas import Settings
from gfb.harmonize.grid import Grid

BIT_RUS_SOLAR_65N = 1
BIT_RUS_ARCTIC_78N = 2
BIT_RUS_EAST_180E = 4
BIT_IND_WIND_NORTH = 8

FLAG_INFO = {
    BIT_RUS_SOLAR_65N: ("D-25", "RUS", "solar_pv", "north of the PVOUT data limit"),
    BIT_RUS_ARCTIC_78N: ("D-20", "RUS", "all", "north of 78N"),
    BIT_RUS_EAST_180E: ("D-20", "RUS", "all", "east of 180E"),
    BIT_IND_WIND_NORTH: ("D-20", "IND", "wind_onshore", "north of the GWA file limit"),
}

# Which flag bits remove area for each technology.
TECH_BITS = {
    "solar_pv": BIT_RUS_SOLAR_65N | BIT_RUS_ARCTIC_78N | BIT_RUS_EAST_180E,
    "wind_onshore": BIT_RUS_ARCTIC_78N | BIT_RUS_EAST_180E | BIT_IND_WIND_NORTH,
}


def build_mask_flags(settings: Settings, iso3: str, grid: Grid) -> np.ndarray:
    """uint8 raster of the flags above for the country (zeros elsewhere)."""
    m = settings.masks
    flags = np.zeros(grid.shape, dtype=np.uint8)
    lat = grid.lat_centers()[:, None]
    lon = grid.lon_centers()[None, :]
    if iso3 == "RUS":
        flags |= np.where(lat > m.rus_solar_north_deg, BIT_RUS_SOLAR_65N, 0).astype(np.uint8) * np.ones_like(lon, dtype=np.uint8)
        flags |= np.where(lat > m.rus_arctic_north_deg, BIT_RUS_ARCTIC_78N, 0).astype(np.uint8) * np.ones_like(lon, dtype=np.uint8)
        flags |= np.where(lon > m.rus_east_deg, BIT_RUS_EAST_180E, 0).astype(np.uint8) * np.ones_like(lat, dtype=np.uint8)
    elif iso3 == "IND":
        flags |= np.where(lat > m.ind_wind_north_deg, BIT_IND_WIND_NORTH, 0).astype(np.uint8) * np.ones_like(lon, dtype=np.uint8)
    return flags


def eligible_domain(inside: np.ndarray, flags: np.ndarray, technology: str) -> np.ndarray:
    """Cells of the country not removed by a scope mask for ``technology``."""
    return inside & ((flags & TECH_BITS[technology]) == 0)


def mask_report(iso3: str, flags: np.ndarray, inside: np.ndarray, area: np.ndarray) -> List[Dict[str, object]]:
    """One row per mask flag active in the country: masked area (km2) and share of the national area."""
    total = float(area[inside].sum(dtype=np.float64))
    rows = []
    for bit, (dec, c, tech, desc) in FLAG_INFO.items():
        if c != iso3:
            continue
        sel = inside & ((flags & bit) != 0)
        a = float(area[sel].sum(dtype=np.float64))
        rows.append({"country": iso3, "decision": dec, "technology": tech, "mask": desc,
                     "cells": int(sel.sum()), "area_km2": a, "share_of_national_area": a / total})
    # union per technology
    for tech, bits in TECH_BITS.items():
        if not any(c == iso3 and (bit & bits) for bit, (_, c, _, _) in FLAG_INFO.items()):
            continue
        sel = inside & ((flags & bits) != 0)
        a = float(area[sel].sum(dtype=np.float64))
        rows.append({"country": iso3, "decision": "union", "technology": tech, "mask": "all masks for the technology",
                     "cells": int(sel.sum()), "area_km2": a, "share_of_national_area": a / total})
    return rows
