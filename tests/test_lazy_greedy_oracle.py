"""Differential tests for the optimized lazy_greedy implementation."""

import numpy as np

from gfb.economics import investment as I


def _exhaustive_reference(
    He, Hi, Hl, Hg, nbr, gen, ef,
    bin_usd, k_max_usd, eps, record_cells=False,
):
    """Heap-free reference: recompute every unit's next available bin per event."""
    techs = list(He)
    rem = np.asarray(gen, dtype=float).copy()
    events = {
        "inv": [],
        "e": {tech: [] for tech in techs},
        "gw": {tech: [] for tech in techs},
        "lc": [],
        "disp": [],
        "co2": [],
        "unit": [],
    }
    cell_records = []
    cumulative_investment = 0.0

    while cumulative_investment < k_max_usd:
        candidates = []

        for unit in range(len(gen)):
            if rem[unit] <= eps or gen[unit] <= 0 or ef[unit] <= 0:
                continue

            cells = nbr[unit]
            if cells.size == 0:
                continue

            # Deliberately recompute from the technology arrays; no cached S
            # and no per-unit cached starting-bin index are used.
            stock_by_bin = sum(
                He[tech][cells].sum(axis=0)
                for tech in techs
            )
            available = np.flatnonzero(stock_by_bin > eps)
            if available.size == 0:
                continue

            bin_index = int(available[0])
            cost = (bin_index + 0.5) * bin_usd / ef[unit]
            candidates.append(
                (cost, unit, bin_index, float(stock_by_bin[bin_index]), cells)
            )

        if not candidates:
            break

        _, unit, bin_index, available_stock, cells = min(
            candidates,
            key=lambda candidate: (candidate[0], candidate[1]),
        )

        amount = min(rem[unit], available_stock)
        fraction = amount / available_stock

        energy = {
            tech: fraction * He[tech][cells, bin_index]
            for tech in techs
        }
        investment = {
            tech: fraction * Hi[tech][cells, bin_index]
            for tech in techs
        }
        lcoe = {
            tech: fraction * Hl[tech][cells, bin_index]
            for tech in techs
        }
        capacity = {
            tech: fraction * Hg[tech][cells, bin_index]
            for tech in techs
        }

        for tech in techs:
            for array in (He[tech], Hi[tech], Hl[tech], Hg[tech]):
                array[cells, bin_index] *= 1.0 - fraction

        event_investment = float(
            sum(values.sum() for values in investment.values())
        )
        cumulative_investment += event_investment

        events["inv"].append(cumulative_investment)
        for tech in techs:
            events["e"][tech].append(float(energy[tech].sum()))
            events["gw"][tech].append(float(capacity[tech].sum()))

        events["lc"].append(float(sum(v.sum() for v in lcoe.values())))
        events["disp"].append(amount)
        events["co2"].append(amount * ef[unit])
        events["unit"].append(unit)

        if record_cells:
            cell_records.append((unit, cells, energy, lcoe, capacity))

        rem[unit] -= amount

    result = {
        "inv": np.array([0.0] + events["inv"]),
        "disp": np.concatenate([[0.0], np.cumsum(events["disp"])]),
        "co2": np.concatenate([[0.0], np.cumsum(events["co2"])]),
        "lc": np.concatenate([[0.0], np.cumsum(events["lc"])]),
        "unit": np.asarray(events["unit"], dtype=int),
        "rem": rem,
        "cells": cell_records,
    }
    for tech in techs:
        result[f"e_{tech}"] = np.concatenate(
            [[0.0], np.cumsum(events["e"][tech])]
        )
        result[f"gw_{tech}"] = np.concatenate(
            [[0.0], np.cumsum(events["gw"][tech])]
        )
    return result


def _copy_arrays(mapping):
    return {
        key: np.asarray(value, dtype=float).copy()
        for key, value in mapping.items()
    }


def _compare_optimized_and_reference(
    He, Hi, Hl, Hg, nbr, gen, ef, bin_usd, budget, eps=1e-9,
):
    optimized_inputs = [
        _copy_arrays(mapping) for mapping in (He, Hi, Hl, Hg)
    ]
    reference_inputs = [
        _copy_arrays(mapping) for mapping in (He, Hi, Hl, Hg)
    ]

    actual = I.lazy_greedy(
        *optimized_inputs, nbr, gen, ef, bin_usd, budget, eps,
        record_cells=True,
    )
    expected = _exhaustive_reference(
        *reference_inputs, nbr, gen, ef, bin_usd, budget, eps,
        record_cells=True,
    )

    assert actual.keys() == expected.keys()
    for key in actual:
        if key == "unit":
            np.testing.assert_array_equal(actual[key], expected[key])
        elif key == "cells":
            assert len(actual[key]) == len(expected[key])
            for got, want in zip(actual[key], expected[key], strict=True):
                got_unit, got_cells, got_e, got_l, got_g = got
                want_unit, want_cells, want_e, want_l, want_g = want
                assert got_unit == want_unit
                np.testing.assert_array_equal(got_cells, want_cells)
                for got_map, want_map in (
                    (got_e, want_e),
                    (got_l, want_l),
                    (got_g, want_g),
                ):
                    assert got_map.keys() == want_map.keys()
                    for tech in got_map:
                        np.testing.assert_allclose(
                            got_map[tech], want_map[tech],
                            rtol=1e-11, atol=1e-8,
                        )
        else:
            np.testing.assert_allclose(
                actual[key], expected[key],
                rtol=1e-11, atol=1e-8,
            )

    # Both algorithms must also consume the same stock in place.
    for got_map, want_map in zip(optimized_inputs, reference_inputs, strict=True):
        for tech in got_map:
            np.testing.assert_allclose(
                got_map[tech], want_map[tech],
                rtol=1e-11, atol=1e-8,
            )


def test_lazy_greedy_matches_reference_with_no_stock_and_empty_neighbours():
    He = {
        "solar_pv": np.zeros((2, 3)),
        "wind_onshore": np.zeros((2, 3)),
    }
    Hi = {key: value.copy() for key, value in He.items()}
    Hl = {key: value.copy() for key, value in He.items()}
    Hg = {key: value.copy() for key, value in He.items()}

    _compare_optimized_and_reference(
        He, Hi, Hl, Hg,
        [np.array([], dtype=int), np.array([0, 1])],
        np.array([2.0, 3.0]),
        np.array([1.0, 0.5]),
        100.0, 1e9,
    )


def test_lazy_greedy_matches_reference_with_shared_stock_and_budget_cut():
    He = {
        "solar_pv": np.array([[1.0, 0.0], [0.0, 2.0]]),
        "wind_onshore": np.array([[0.0, 1.0], [1.0, 0.0]]),
    }
    centres = np.array([50.0, 150.0])
    Hi = {key: value * centres[None, :] * 1e6 for key, value in He.items()}
    Hl = {key: value * 40.0 for key, value in He.items()}
    Hg = {key: value * 0.2 for key, value in He.items()}

    _compare_optimized_and_reference(
        He, Hi, Hl, Hg,
        [np.array([0, 1]), np.array([0, 1])],
        np.array([0.4, 3.0]),
        np.array([1.0, 0.5]),
        100.0, 30e6,
    )


def test_lazy_greedy_matches_exhaustive_reference_on_seeded_random_cases():
    rng = np.random.default_rng(20261125)

    for case in range(75):
        n_cells = int(rng.integers(1, 7))
        n_bins = int(rng.integers(1, 6))
        n_units = int(rng.integers(1, 6))
        bin_usd = float(rng.choice([25.0, 50.0, 100.0]))
        centres = (np.arange(n_bins) + 0.5) * bin_usd

        He = {}
        Hi = {}
        Hl = {}
        Hg = {}

        for tech in ("solar_pv", "wind_onshore"):
            stock = rng.gamma(1.5, 1.0, size=(n_cells, n_bins))
            stock[rng.random(size=stock.shape) < 0.45] = 0.0
            if case % 11 == 0:
                stock[:] = 0.0

            He[tech] = stock
            Hi[tech] = stock * centres[None, :] * 1e6
            Hl[tech] = stock * rng.uniform(20.0, 150.0, size=stock.shape)
            Hg[tech] = stock * rng.uniform(0.05, 1.5, size=stock.shape)

        nbr = []
        for _ in range(n_units):
            count = int(rng.integers(0, n_cells + 1))
            cells = np.sort(
                rng.choice(n_cells, size=count, replace=False)
            ).astype(int)
            nbr.append(cells)

        if case % 7 == 0:
            nbr[0] = np.array([], dtype=int)

        gen = rng.uniform(0.05, 4.0, size=n_units)
        ef = rng.uniform(0.2, 1.2, size=n_units)

        if case % 5 == 0:
            gen[0] = 0.0
        if case % 6 == 0:
            ef[-1] = 0.0
        if case % 10 == 0:
            ef[:] = 1.0  # deliberate cost ties; unit index breaks ties

        total_investment = sum(value.sum() for value in Hi.values())
        budget_fraction = (0.0, 0.15, 0.6, 2.0)[case % 4]
        budget = float(total_investment * budget_fraction)

        _compare_optimized_and_reference(
            He, Hi, Hl, Hg, nbr, gen, ef,
            bin_usd, budget,
        )


if __name__ == "__main__":
    raise SystemExit("Run with pytest: tests/test_lazy_greedy_oracle.py")
