"""Least squares without another dependency."""

from collections.abc import Callable

import numpy as np


def least_squares(residual: Callable[[np.ndarray], np.ndarray], x, rounds: int = 60) -> np.ndarray:
    """Levenberg-Marquardt with numeric derivatives. Fine for a few dozen unknowns."""
    x = np.asarray(x, float).copy()
    r, damp = residual(x), 1e-3
    for _ in range(rounds):
        step = 1e-6 * np.maximum(np.abs(x), 1e-3)
        j = np.stack([(residual(x + step * unit) - r) / step[i] for i, unit in enumerate(np.eye(len(x)))], 1)
        a, g = j.T @ j, j.T @ r
        while damp < 1e9:
            new = x - np.linalg.solve(a + damp * np.diag(np.maximum(np.diag(a), 1e-12)), g)
            r_new = residual(new)
            if r_new @ r_new < r @ r:
                break
            damp *= 4
        else:
            return x
        done = r @ r - r_new @ r_new < 1e-10 * (r @ r)
        x, r, damp = new, r_new, max(damp / 5, 1e-9)
        if done:
            break
    return x
