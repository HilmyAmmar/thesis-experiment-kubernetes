import math
from functools import lru_cache


@lru_cache(maxsize=None)
def u_count(n1, n2, u):
    if u < 0:
        return 0
    if n1 == 0 or n2 == 0:
        return 1 if u == 0 else 0
    return u_count(n1 - 1, n2, u - n2) + u_count(n1, n2 - 1, u)


def mann_whitney(x, y):
    n1, n2 = len(x), len(y)
    if n1 == 0 or n2 == 0:
        return float("nan"), float("nan")
    allv = sorted((v, g) for g, vs in ((0, x), (1, y)) for v in vs)
    ranks, i = {}, 0
    rank_of = []
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2 + 1
        rank_of.extend([(allv[k], r) for k in range(i, j + 1)])
        i = j + 1
    r1 = sum(r for (v, g), r in rank_of if g == 0)
    u1 = r1 - n1 * (n1 + 1) / 2
    ties = len(set(v for v, _ in allv)) < len(allv)
    if not ties:
        total = math.comb(n1 + n2, n1)
        u_small = min(u1, n1 * n2 - u1)
        p = 2 * sum(u_count(n1, n2, k) for k in range(int(u_small) + 1)) / total
        return min(p, 1.0), u1
    n = n1 + n2
    counts = {}
    for v, _ in allv:
        counts[v] = counts.get(v, 0) + 1
    tie_term = sum(t ** 3 - t for t in counts.values()) / (n * (n - 1))
    sigma = math.sqrt(n1 * n2 / 12 * ((n + 1) - tie_term))
    if sigma == 0:
        return 1.0, u1
    z = (abs(u1 - n1 * n2 / 2) - 0.5) / sigma
    p = math.erfc(max(z, 0) / math.sqrt(2))
    return min(p, 1.0), u1


def jain(xs):
    xs = [x for x in xs if x is not None]
    if not xs or sum(x * x for x in xs) == 0:
        return float("nan")
    return sum(xs) ** 2 / (len(xs) * sum(x * x for x in xs))


def benjamini_hochberg(pvals, q=0.05):
    m = len(pvals)
    if m == 0:
        return [], []
    order = sorted(range(m), key=lambda i: pvals[i])
    q_vals = [1.0] * m
    running_min = 1.0
    max_k = -1
    for rank_idx in range(m - 1, -1, -1):
        orig_i = order[rank_idx]
        rank = rank_idx + 1
        running_min = min(running_min, pvals[orig_i] * m / rank)
        q_vals[orig_i] = min(1.0, running_min)
        if max_k < 0 and pvals[orig_i] * m <= rank * q + 1e-15:
            max_k = rank_idx
    rejected = [False] * m
    for rank_idx in range(max_k + 1):
        rejected[order[rank_idx]] = True
    return rejected, q_vals
