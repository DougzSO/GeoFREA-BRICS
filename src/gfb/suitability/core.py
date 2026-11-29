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
    for v, p, n in zip(values, pis, nis, strict=True):
        dp += (v - np.float32(p)) ** 2
        dm += (v - np.float32(n)) ** 2
    dp, dm = np.sqrt(dp), np.sqrt(dm)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (dm / (dp + dm)).astype(np.float32)


def sample_pairwise_weights(rng: np.random.Generator, p10: np.ndarray, p90: np.ndarray, n_accept: int,
                            cr_limit: float = CR_LIMIT, max_proposals: int | None = None) -> Tuple[np.ndarray, Dict[str, int]]:
    """Sample consistent AHP weights with a finite rejection budget.

    ``p10`` and ``p90`` are reciprocal-ratio matrices. Only their upper triangles
    define the sampled log-ratio intervals; the lower triangle is reconstructed.
    The default proposal budget is generous relative to the requested batch while
    guaranteeing that an impossible CR constraint cannot hang a pipeline run.
    """
    p10 = np.asarray(p10, dtype=float)
    p90 = np.asarray(p90, dtype=float)
    if p10.ndim != 2 or p10.shape[0] != p10.shape[1] or p10.shape[0] not in (3, 4):
        raise ValueError("p10 must be a square 3x3 or 4x4 matrix")
    if p90.shape != p10.shape:
        raise ValueError("p90 must have the same shape as p10")
    if isinstance(n_accept, (bool, np.bool_)) or not isinstance(n_accept, (int, np.integer)) or n_accept <= 0:
        raise ValueError("n_accept must be a positive integer")
    if not np.isfinite(cr_limit) or not 0.0 <= float(cr_limit) <= 1.0:
        raise ValueError("cr_limit must be finite and between 0 and 1")
    n = p10.shape[0]
    iu = np.triu_indices(n, 1)
    lo_values, hi_values = p10[iu], p90[iu]
    if not np.isfinite(lo_values).all() or not np.isfinite(hi_values).all() or np.any(lo_values <= 0) or np.any(hi_values <= 0):
        raise ValueError("upper-triangle P10/P90 ratios must be finite and positive")
    if max_proposals is None:
        max_proposals = max(1000, 100 * int(n_accept))
    if isinstance(max_proposals, (bool, np.bool_)) or not isinstance(max_proposals, (int, np.integer)) or max_proposals < n_accept:
        raise ValueError("max_proposals must be an integer >= n_accept")
    lo = np.log(np.minimum(lo_values, hi_values))
    hi = np.log(np.maximum(lo_values, hi_values))
    out, proposed = [], 0
    while len(out) < n_accept and proposed < max_proposals:
        r = np.exp(rng.uniform(lo, hi))
        m = np.eye(n)
        m[iu] = r
        m[(iu[1], iu[0])] = 1.0 / r
        proposed += 1
        w, cr = ahp_eigen(m)
        if np.isfinite(cr) and cr <= cr_limit:
            out.append(w)
    if len(out) != n_accept:
        raise RuntimeError(
            f"AHP sampler accepted {len(out)}/{n_accept} matrices after "
            f"{proposed} proposals (CR limit={cr_limit:g}); check pairwise ranges"
        )
    return np.asarray(out, dtype=float), {"proposed": proposed, "accepted": len(out)}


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
