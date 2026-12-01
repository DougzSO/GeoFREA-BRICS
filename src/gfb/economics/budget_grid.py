"""Exact selection of requested points on the investment budget grid."""

from __future__ import annotations

import math
from collections.abc import Sequence


class BudgetGridError(ValueError):
    """Raised when a requested budget is absent or ambiguous on the grid."""


def grid_index_for_pct(
    grid_pct_gdp: Sequence[float],
    target_pct: float,
    *,
    atol: float = 1e-8,
    source: str = "grid_pct_gdp",
) -> int:
    """Return the unique grid index matching a GDP-budget percentage.

    Relative tolerance is deliberately zero: the absolute tolerance is explicit
    and small. Nearest-neighbour selection is never used.
    """
    try:
        values = [float(value) for value in grid_pct_gdp]
        target = float(target_pct)
        tolerance = float(atol)
    except (TypeError, ValueError, OverflowError) as exc:
        raise BudgetGridError(
            f"{source}: invalid grid, target, or tolerance"
        ) from exc

    if not values:
        raise BudgetGridError(f"{source}: budget grid is empty")
    if not math.isfinite(target):
        raise BudgetGridError(f"{source}: target percentage is not finite")
    if not math.isfinite(tolerance) or tolerance < 0:
        raise BudgetGridError(f"{source}: absolute tolerance must be finite and non-negative")
    if not all(math.isfinite(value) for value in values):
        raise BudgetGridError(f"{source}: grid contains non-finite values")

    matches = [
        index
        for index, value in enumerate(values)
        if math.isclose(value, target, rel_tol=0.0, abs_tol=tolerance)
    ]

    if len(matches) != 1:
        nearest = ""
        if values:
            nearest_index = min(
                range(len(values)),
                key=lambda index: abs(values[index] - target),
            )
            nearest = (
                f"; nearest point={values[nearest_index]:g}% "
                f"at index {nearest_index}"
            )
        raise BudgetGridError(
            f"{source}: expected exactly one grid point at {target:g}% GDP "
            f"(absolute tolerance {tolerance:g}); found {len(matches)}"
            f"{nearest}"
        )

    return matches[0]
