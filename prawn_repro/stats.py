"""Group-level inference for time-resolved decoding curves.

The question: at which time points is the *group-mean* decoding accuracy
reliably above chance (50 %)? Testing 351 time points one by one would produce
many false positives, so the authors use permutation tests that control the
family-wise error rate (FWER):

1. **Sign-flip permutation.** Under the null hypothesis each participant's
   curve minus 0.5 is as likely to be positive as negative. We therefore
   randomly flip the sign of each participant's whole curve 10,000 times and
   recompute the group mean each time. This builds the distribution of group
   means we would expect if there were no effect at all.
2. **Cluster-mass test** (Maris & Oostenveld, 2007). Adjacent time points whose
   group mean exceeds a threshold (here 1 % above chance) form a cluster; its
   *mass* is the sum of the exceedances. A real effect produces a large, long
   cluster, noise produces small ones. The observed cluster is significant if its
   mass is larger than 95 % of the *largest* cluster masses found in the
   permutations. Inference is at the cluster level: we can say "there is an
   effect somewhere in 156-788 ms", not that every point in it is significant.
3. **Cluster-depth test** (Frossard & Renaud, 2022). A refinement that gives a
   corrected p-value for each individual time point, based on its depth (position)
   inside its cluster, counted from the cluster's head and from its tail, with a
   Troendle step-down correction across depths.

Both tests are ports of the ``permuco`` 1.1.3 R functions the authors used
(``compute_clustermass`` and ``compute_clusterdepth`` with
``alternative="greater"``), validated against R on the authors' own curves.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import rankdata


def sign_flip_distribution(curves: np.ndarray, n_perm: int = 10_000, chance: float = 0.5,
                           seed: int = 0) -> np.ndarray:
    """Return an (n_perm + 1, n_times) array: row 0 is the observed group mean of
    ``curves - chance``; the other rows are sign-flipped group means."""
    x = np.asarray(curves, float) - chance            # n_sub × n_times
    rng = np.random.default_rng(seed)
    signs = rng.choice([1.0, -1.0], size=(n_perm, x.shape[0]))
    perm = signs @ x / x.shape[0]
    return np.vstack([x.mean(axis=0), perm])


# ----------------------------------------------------------------- clusters

def _cluster_ids(distribution: np.ndarray, threshold: float, side: str = "all") -> np.ndarray:
    """Integer cluster labels per row (0 = no cluster), after permuco's
    ``get_cluster_matrix``. ``side='starting'`` ignores a cluster touching the
    left border, ``'ending'`` one touching the right border."""
    above = distribution > threshold
    n_rows, n_cols = above.shape
    res = np.zeros_like(above, dtype=int)
    for r in range(n_rows):
        a = above[r]
        if not a.any():
            continue
        edges = np.flatnonzero(np.diff(np.concatenate([[0], a.astype(int), [0]])))
        starts, ends = edges[0::2], edges[1::2]
        k = 0
        for s, e in zip(starts, ends):
            if side == "starting" and s == 0:
                continue  # left-border cluster is ignored (and does not consume an id)
            k += 1
            res[r, s:e] = k
        if side == "ending" and ends[-1] == n_cols:
            res[r, starts[-1]:n_cols] = 0
    return res


def _clusters_from_ids(ids_row: np.ndarray) -> list[np.ndarray]:
    return [np.flatnonzero(ids_row == k) for k in range(1, ids_row.max() + 1)]


def cluster_mass_test(distribution: np.ndarray, threshold: float = 0.01) -> dict:
    """One-sided (greater) cluster-mass test, as ``permuco::compute_clustermass``.

    Returns per-time-point corrected p-values (1 outside clusters), the observed
    clusters, their masses and p-values, and the null distribution of the
    maximal cluster mass (which includes the observed row, as in permuco).
    """
    ids = _cluster_ids(distribution, threshold, "all")
    max_mass = np.zeros(len(distribution))
    for r in range(len(distribution)):
        for c in _clusters_from_ids(ids[r]):
            max_mass[r] = max(max_mass[r], distribution[r, c].sum())
    clusters = _clusters_from_ids(ids[0])
    masses = np.array([distribution[0, c].sum() for c in clusters])
    pvals = np.array([(max_mass >= m).mean() for m in masses])
    p_time = np.ones(distribution.shape[1])
    for c, p in zip(clusters, pvals):
        p_time[c] = p
    return {"p_time": p_time, "clusters": clusters, "masses": masses, "p_clusters": pvals,
            "null_max_mass": max_mass}


# ------------------------------------------------------------- cluster depth

def _depth_matrix(ids: np.ndarray, from_tail: bool) -> np.ndarray:
    """Depth of each position inside its cluster (1 = first position), counted
    from the head or from the tail; 0 outside clusters."""
    depth = np.zeros_like(ids)
    cols = range(ids.shape[1] - 1, -1, -1) if from_tail else range(ids.shape[1])
    for r in range(ids.shape[0]):
        acc = 0
        for c in cols:
            acc = acc + 1 if ids[r, c] > 0 else 0
            depth[r, c] = acc
    return depth


def _depth_distribution(distribution: np.ndarray, depth: np.ndarray, from_tail: bool) -> np.ndarray:
    """Per row and depth: the maximal statistic over clusters at that depth
    (``depth_distribution_head`` / ``_tail``). For the tail the deepest column is
    the last one, mirroring permuco's layout."""
    max_depth = int(depth.max())
    res = np.zeros((distribution.shape[0], max_depth))
    rows, cols = np.nonzero(depth)
    for r, c in zip(rows, cols):
        d = depth[r, c] - 1
        j = max_depth - 1 - d if from_tail else d
        res[r, j] = max(res[r, j], distribution[r, c])
    return res


def _all_pvalues_greater(col: np.ndarray) -> np.ndarray:
    """permuco ``compute_all_pvalue(alternative='greater')``: p of every entry
    against the whole column, with average ranks for ties."""
    col = np.round(col, 10)
    return np.ceil(rankdata(-col, method="average")) / len(col)


def _troendle_greater(distribution: np.ndarray) -> np.ndarray:
    """Step-down min-p correction across columns (``compute_troendle``). Row 0 is
    the observed vector; returns corrected p-values per column."""
    rank_mat = np.column_stack([_all_pvalues_greater(distribution[:, j]) for j in range(distribution.shape[1])])
    p_obs = rank_mat[0]
    rank_uncorr = rankdata(p_obs, method="average")
    order_vals = np.unique(rank_uncorr)
    groups = [np.flatnonzero(rank_uncorr == v) for v in order_vals]
    mins = np.column_stack([rank_mat[:, g].min(axis=1) for g in groups])   # rows × groups
    cummins = np.minimum.accumulate(mins[:, ::-1], axis=1)[:, ::-1]        # min over groups k..K
    p_corr = np.array([(cummins[:, k] <= np.round(cummins[0, k], 10)).mean() for k in range(len(groups))])
    p_corr = np.maximum.accumulate(p_corr)
    out = np.empty(distribution.shape[1])
    for k, g in enumerate(groups):
        out[g] = p_corr[k]
    return out


def cluster_depth_test(distribution: np.ndarray, threshold: float = 0.01) -> dict:
    """One-sided cluster-depth test, port of ``permuco::compute_clusterdepth``
    (``border="ignore"``). Returns per-time-point corrected p-values; NaN where
    permuco returns NA (outside clusters, or clusters touching a border)."""
    n_times = distribution.shape[1]
    obs_ids = _cluster_ids(distribution[:1], threshold, "all")[0]
    p_head = np.full(n_times, np.nan)
    p_tail = np.full(n_times, np.nan)

    ids_h = _cluster_ids(distribution, threshold, "starting")
    distr_h = _depth_distribution(distribution, _depth_matrix(ids_h, from_tail=False), from_tail=False)
    for c in _clusters_from_ids(ids_h[0]):
        top = np.concatenate([distribution[0, c], np.zeros(distr_h.shape[1] - len(c))])
        di = np.vstack([top, distr_h])
        p_head[c] = _troendle_greater(di)[:len(c)]

    ids_t = _cluster_ids(distribution, threshold, "ending")
    distr_t = _depth_distribution(distribution, _depth_matrix(ids_t, from_tail=True), from_tail=True)
    for c in _clusters_from_ids(ids_t[0]):
        top = np.concatenate([np.zeros(distr_t.shape[1] - len(c)), distribution[0, c]])
        di = np.vstack([top, distr_t])
        p_tail[c] = _troendle_greater(di)[distr_t.shape[1] - len(c):]

    p_time = np.maximum(p_head, p_tail)  # NaN propagates, as max(na.rm = FALSE)
    return {"p_time": p_time, "p_head": p_head, "p_tail": p_tail, "clusters": _clusters_from_ids(obs_ids)}


def summarize_clusters(times: np.ndarray, result: dict, alpha: float = 0.05) -> list[dict]:
    out = []
    for c, m, p in zip(result["clusters"], result["masses"], result["p_clusters"]):
        out.append({"start_ms": float(times[c[0]] * 1000), "end_ms": float(times[c[-1]] * 1000),
                    "n_points": int(len(c)), "mass": float(m), "p": float(p), "significant": bool(p < alpha)})
    return out
