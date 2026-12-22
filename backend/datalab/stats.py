"""Small-sample statistics for robot trials. 20 trials is not many; say so with numbers."""

from math import comb, sqrt

Z = 1.959964


def wilson(successes: int, trials: int) -> tuple[float, float]:
    """95% interval for a success rate."""
    p, z2 = successes / trials, Z * Z
    mid = (p + z2 / (2 * trials)) / (1 + z2 / trials)
    half = Z * sqrt(p * (1 - p) / trials + z2 / (4 * trials**2)) / (1 + z2 / trials)
    return max(0.0, mid - half), min(1.0, mid + half)


def difference(s1: int, n1: int, s2: int, n2: int) -> tuple[float, float, float]:
    """rate2 - rate1 with a 95% interval (Newcombe's method)."""
    p1, p2 = s1 / n1, s2 / n2
    l1, u1 = wilson(s1, n1)
    l2, u2 = wilson(s2, n2)
    d = p2 - p1
    return d, d - sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2), d + sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2)


def fisher_p(s1: int, n1: int, s2: int, n2: int) -> float:
    """Two-sided Fisher exact test."""
    k, n = s1 + s2, n1 + n2

    def prob(x):
        return comb(n1, x) * comb(n2, k - x) / comb(n, k)

    observed = prob(s1)
    return min(1.0, sum(p for x in range(max(0, k - n2), min(k, n1) + 1) if (p := prob(x)) <= observed * (1 + 1e-9)))
