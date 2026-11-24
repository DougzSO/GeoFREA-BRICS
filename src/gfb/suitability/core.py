"""Command 9 pure functions: AHP weights from a pairwise matrix and TOPSIS closeness with a single normalization.

D-15: the criteria arrive already rescaled to [0, 1] (area-weighted P5-P95); cost criteria are inverted (1 - x) and the
AHP weight is applied to the rescaled value, so the weight used is the AHP weight. D-40: C* defines priority zones as
area-weighted quantiles; it does not size potential.
"""

from __future__ import annotations

from typing import Dict, Sequence, Tuple

import numpy as np

# Saaty random index (n = 3, 4); the matrices of the project have four criteria (D-31).
RANDOM_INDEX: Dict[int, float] = {3: 0.58, 4: 0.90}
CR_LIMIT = 0.10


def ahp_eigen(matrix: Sequence[Sequence[float]]) -> Tuple[np.ndarray, float]:
    """Principal-eigenvector weights and consistency ratio of a positive reciprocal matrix (no CR limit applied)."""
    m = np.asarray(matrix, dtype=np.float64)
    n = m.shape[0]
    if m.shape != (n, n) or n not in RANDOM_INDEX:
        raise ValueError(f"AHP matrix must be square with 3 or 4 criteria, got {m.shape}")
    if not np.all(m > 0) or not np.allclose(m * m.T, 1.0, rtol=1e-3):
        raise ValueError("AHP matrix is not positive reciprocal")
    ev, evec = np.linalg.eig(m)
    k = int(ev.real.argmax())
    w = np.abs(evec[:, k].real)
    w = w / w.sum()
    cr = float((ev.real.max() - n) / (n - 1) / RANDOM_INDEX[n])
    return w, cr


def ahp_weights(matrix: Sequence[Sequence[float]]) -> Tuple[np.ndarray, float]:
    """``ahp_eigen`` with the CR limit: raises if the matrix is not positive reciprocal or if CR exceeds 0.10."""
    w, cr = ahp_eigen(matrix)
    if cr > CR_LIMIT:
        raise ValueError(f"AHP consistency ratio {cr:.4f} exceeds {CR_LIMIT}")
    return w, cr


def weighted_values(x: np.ndarray, weight: float, cost: bool) -> np.ndarray:
    """Weighted rescaled value of one criterion (cost criteria inverted before weighting, D-15)."""
    v = (1.0 - x) if cost else x
    return (weight * v).astype(np.float32)


def closeness(values: Sequence[np.ndarray], pis: Sequence[float], nis: Sequence[float]) -> np.ndarray:
    """TOPSIS closeness ``C* = D- / (D+ + D-)`` of weighted values to the ideal (``pis``) and anti-ideal (``nis``).
    Where both distances are 0 (every criterion equal for ideal and anti-ideal) the result is NaN."""
    dp = np.zeros(values[0].shape, dtype=np.float32)
    dm = np.zeros(values[0].shape, dtype=np.float32)
    for v, p, n in zip(values, pis, nis):
        dp += (v - np.float32(p)) ** 2
        dm += (v - np.float32(n)) ** 2
    dp, dm = np.sqrt(dp), np.sqrt(dm)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (dm / (dp + dm)).astype(np.float32)


def sample_pairwise_weights(rng: np.random.Generator, p10: np.ndarray, p90: np.ndarray, n_accept: int,
                            cr_limit: float = CR_LIMIT) -> Tuple[np.ndarray, Dict[str, int]]:
    """Weight vectors from perturbed pairwise matrices (Command 10, R2.7, D-12). For every pair i < j the log-ratio is drawn
    uniform between the P10 and P90 limits of the studies (``p10``, ``p90`` are ratio matrices); the lower triangle is the
    reciprocal. Matrices with CR above ``cr_limit`` are rejected. Returns ``(weights[n_accept, n], {"proposed", "accepted"})``."""
    n = p10.shape[0]
    iu = np.triu_indices(n, 1)
    lo, hi = np.log(np.minimum(p10[iu], p90[iu])), np.log(np.maximum(p10[iu], p90[iu]))
    out, proposed = [], 0
    while len(out) < n_accept:
        r = np.exp(rng.uniform(lo, hi))
        m = np.eye(n)
        m[iu] = r
        m[(iu[1], iu[0])] = 1.0 / r
        proposed += 1
        w, cr = ahp_eigen(m)
        if cr <= cr_limit:
            out.append(w)
    return np.array(out), {"proposed": proposed, "accepted": len(out)}


def closeness_batch(x: np.ndarray, w2: np.ndarray, xmax: np.ndarray, xmin: np.ndarray) -> np.ndarray:
    """TOPSIS closeness of many pixels for many weight vectors at once. ``x`` (m, k) holds the rescaled criteria already
    oriented as benefits (cost criteria as 1 - x, D-15); ``w2`` (B, k) the squared weights; ``xmax`` and ``xmin`` (k,) the national
    extremes of each oriented criterion. With a single normalization and positive weights the ideal weighted value of a criterion is
    ``w x_max`` and the anti-ideal ``w x_min``, so ``D+ ^ 2 = sum w^2 (x_max - x)^2`` and ``D- ^ 2 = sum w^2 (x - x_min)^2``.
    Returns ``(m, B)`` float32."""
    dm = np.sqrt(((x - xmin) ** 2) @ w2.T)
    dp = np.sqrt(((xmax - x) ** 2) @ w2.T)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (dm / (dp + dm)).astype(np.float32)
