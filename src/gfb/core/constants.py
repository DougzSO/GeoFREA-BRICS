"""Physical and format constants. Model parameters do NOT live here: they live in config with
``low / central / high`` and a source (see ``gfb.core.schemas.Parameter``)."""

from __future__ import annotations

# WGS84 ellipsoid (NGA.STND.0036). Defining constants, not model parameters.
WGS84_A_M: float = 6_378_137.0
WGS84_INV_F: float = 298.257223563

HOURS_PER_YEAR: int = 8760

NODATA_FLOAT: float = -9999.0
