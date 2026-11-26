import pytest

from gfb.economics.budget_grid import (
    BudgetGridError,
    grid_index_for_pct,
)


@pytest.mark.parametrize(
    ("grid", "target", "expected"),
    [
        ([0.0, 0.25, 0.5, 1.0, 1.5, 2.0], 1.0, 3),
        ([0.0, 0.25, 0.5, 1.0 + 5e-9, 1.5, 2.0], 1.0, 3),
        ([0.0, 0.05, 0.1, 0.15, 0.2], 0.2, 4),
    ],
)
def test_grid_index_selects_the_unique_exact_point(grid, target, expected):
    assert grid_index_for_pct(grid, target) == expected


def test_grid_index_rejects_missing_point_instead_of_selecting_nearest():
    with pytest.raises(BudgetGridError, match="found 0"):
        grid_index_for_pct([0.0, 0.25, 0.5, 0.9, 1.5, 2.0], 1.0)


def test_grid_index_rejects_ambiguous_duplicate_points():
    with pytest.raises(BudgetGridError, match="found 2"):
        grid_index_for_pct([0.0, 1.0, 1.0, 2.0], 1.0)


@pytest.mark.parametrize(
    "grid",
    [
        [],
        [0.0, float("nan"), 1.0],
        [0.0, float("inf"), 1.0],
    ],
)
def test_grid_index_rejects_empty_or_non_finite_grids(grid):
    with pytest.raises(BudgetGridError):
        grid_index_for_pct(grid, 1.0)


def test_grid_index_rejects_invalid_tolerance():
    with pytest.raises(BudgetGridError, match="tolerance"):
        grid_index_for_pct([0.0, 1.0], 1.0, atol=-1.0)
