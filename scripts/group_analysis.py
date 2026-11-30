#!/usr/bin/env python
"""Group-level analysis and the Figure 1 reproduction.

Reads per-participant decoding curves (results/decoding/<tag>/sub-*.npz), runs the
sign-flip permutation with cluster-mass and cluster-depth tests for each contrast,
writes tables, and draws:

  results/figures/figure1_reproduction.png   our three panels (A face categorization,
                                              B human individuation, C monkey individuation)
  results/figures/figure1A_comparison.png    our face-categorization curve overlaid on the
                                              authors' published group curve

Usage: python scripts/group_analysis.py [--tag ours] [--n-perm 10000] [--seed 1]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prawn_repro import config  # noqa: E402
from prawn_repro.stats import (cluster_depth_test, cluster_mass_test, sign_flip_distribution,  # noqa: E402
                               summarize_clusters)

CONTRASTS = {"inter": "Face categorization (human vs monkey)",
             "intra_human": "Human face individuation",
             "intra_monkey": "Monkey face individuation"}
# validated categorical slots (dataviz reference palette): ours, published, mass, depth
C_OURS, C_PUB, C_MASS, C_DEPTH = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
INK, INK2, GRID = "#1f1f1e", "#5f5e58", "#e6e5e0"


def load_curves(tag: str) -> tuple[np.ndarray, dict[str, pd.DataFrame]]:
    files = sorted((config.DECODING_DIR / tag).glob("sub-*.npz"))
    if not files:
        sys.exit(f"no decoding results under {config.DECODING_DIR / tag}")
    times = np.load(files[0])["times"]
    out = {}
    for c in CONTRASTS:
        cols = {f.stem: np.load(f)[c] for f in files if c in np.load(f).files}
        out[c] = pd.DataFrame(cols, index=times)  # times × participants
    return times, out


def load_published() -> dict[str, pd.DataFrame]:
    df = pd.read_csv(config.PUBLISHED_CURVES)
    times = np.linspace(config.EPOCH_TMIN, config.EPOCH_TMAX, 351)
    return {c: df[df.species == c].drop(columns="species").set_index(times) for c in CONTRASTS}


def run_stats(curves: pd.DataFrame, n_perm: int, seed: int) -> dict:
    dist = sign_flip_distribution(curves.values.T, n_perm=n_perm, seed=seed)
    cm = cluster_mass_test(dist, threshold=0.01)
    cd = cluster_depth_test(dist, threshold=0.01)
    return {"dist": dist, "mass": cm, "depth": cd}


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def panel(ax, times, curves: pd.DataFrame, stats: dict, title: str, color: str, ymin: float, label: str):
    mean = curves.mean(axis=1).values
    sem = curves.std(axis=1, ddof=1).values / np.sqrt(curves.shape[1])
    t_ms = times * 1000
    ax.fill_between(t_ms, mean - sem, mean + sem, color=color, alpha=0.18, lw=0)
    ax.plot(t_ms, mean, color=color, lw=2, label=label)
    ax.axhline(0.5, color=INK2, lw=0.8, ls="--")
    ax.axvline(0, color=INK2, lw=0.8, ls="--")
    pm = stats["mass"]["p_time"]
    pdp = np.nan_to_num(stats["depth"]["p_time"], nan=1.0)
    ax.scatter(t_ms[pm < 0.05], np.full((pm < 0.05).sum(), ymin + 0.006), s=9, color=C_MASS, lw=0,
               label="cluster-mass p < .05 (FWER)")
    ax.scatter(t_ms[pdp < 0.05], np.full((pdp < 0.05).sum(), ymin + 0.001), s=9, color=C_DEPTH, lw=0,
               label="cluster-depth p < .05 (FWER)")
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.set_xlabel("time from face onset (ms)", color=INK2, fontsize=9)
    style(ax)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tag", default="ours")
    p.add_argument("--n-perm", type=int, default=10_000)
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    fig_dir = config.RESULTS_DIR / "figures"
    suffix = "" if args.tag == "ours" else f"_{args.tag}"  # variants never overwrite the main figures
    stats_dir = config.RESULTS_DIR / "stats"
    fig_dir.mkdir(parents=True, exist_ok=True); stats_dir.mkdir(parents=True, exist_ok=True)

    times, ours = load_curves(args.tag)
    pub = load_published()
    summary = {}
    stats = {}
    for c in CONTRASTS:
        stats[c] = run_stats(ours[c], args.n_perm, args.seed)
        pub_stats = run_stats(pub[c], args.n_perm, args.seed)
        m = ours[c].mean(axis=1).values
        summary[c] = {
            "n_participants": int(ours[c].shape[1]),
            "mean_accuracy_post_onset": float(m[times >= 0].mean()),
            "peak_accuracy": float(m.max()), "peak_ms": float(times[m.argmax()] * 1000),
            "clusters": summarize_clusters(times, stats[c]["mass"]),
            "n_depth_significant": int((np.nan_to_num(stats[c]["depth"]["p_time"], nan=1) < 0.05).sum()),
            "published": {
                "n_participants": int(pub[c].shape[1]),
                "clusters": summarize_clusters(times, pub_stats["mass"]),
                "n_depth_significant": int((np.nan_to_num(pub_stats["depth"]["p_time"], nan=1) < 0.05).sum()),
            },
        }
        common = sorted(set(ours[c].columns) & set(pub[c].columns))
        per_sub_r = [np.corrcoef(ours[c][s], pub[c][s])[0, 1] for s in common]
        summary[c]["per_participant_corr_with_published"] = {
            "n": len(common), "median": float(np.median(per_sub_r)), "min": float(np.min(per_sub_r)),
            "max_abs_diff": float(np.max(np.abs(ours[c][common].values - pub[c][common].values)))}
        pd.DataFrame({"times": times, "mean": m, "sem": ours[c].std(axis=1, ddof=1).values / np.sqrt(ours[c].shape[1]),
                      "p_mass": stats[c]["mass"]["p_time"], "p_depth": stats[c]["depth"]["p_time"]}
                     ).to_csv(stats_dir / f"group_{c}_{args.tag}.csv", index=False)
    (stats_dir / f"summary_{args.tag}.json").write_text(json.dumps(summary, indent=2))

    # ---- Figure 1 reproduction (three panels)
    ymin, ymax = 0.46, 0.56
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
    for ax, (c, title), letter in zip(axes, CONTRASTS.items(), "ABC"):
        panel(ax, times, ours[c], stats[c], f"{letter}  {title}", C_OURS, ymin,
              f"group mean ± SEM (n = {ours[c].shape[1]})")
        ax.set_ylim(ymin, ymax)
    axes[0].set_ylabel("decoding accuracy (balanced)", color=INK2, fontsize=9)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(0.5, -0.04))
    fig.suptitle("Reproduction of Kessler & Skeide (2025) Figure 1: time-resolved decoding in infants",
                 fontsize=12, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(fig_dir / f"figure1_reproduction{suffix}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # ---- Figure 1A comparison with the published curve
    fig, ax = plt.subplots(figsize=(8, 4))
    t_ms = times * 1000
    for curves, color, label in [(pub["inter"], C_PUB, f"authors' published curves (n = {pub['inter'].shape[1]})"),
                                 (ours["inter"], C_OURS, f"this reproduction (n = {ours['inter'].shape[1]})")]:
        mean = curves.mean(axis=1).values
        sem = curves.std(axis=1, ddof=1).values / np.sqrt(curves.shape[1])
        ax.fill_between(t_ms, mean - sem, mean + sem, color=color, alpha=0.15, lw=0)
        ax.plot(t_ms, mean, color=color, lw=2, label=label)
    ax.axhline(0.5, color=INK2, lw=0.8, ls="--"); ax.axvline(0, color=INK2, lw=0.8, ls="--")
    pm = stats["inter"]["mass"]["p_time"]
    for cl in stats["inter"]["mass"]["clusters"]:
        if pm[cl[0]] < 0.05:
            ax.plot([t_ms[cl[0]], t_ms[cl[-1]]], [ymin + 0.004] * 2, color=C_MASS, lw=4, solid_capstyle="round",
                    label=f"significant cluster, this reproduction: {t_ms[cl[0]]:.0f}–{t_ms[cl[-1]]:.0f} ms")
    ax.set_ylim(ymin, ymax)
    ax.set_xlabel("time from face onset (ms)", color=INK2, fontsize=9)
    ax.set_ylabel("decoding accuracy (balanced)", color=INK2, fontsize=9)
    ax.set_title("A  Face categorization: reproduction vs. published", loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    style(ax)
    fig.tight_layout()
    fig.savefig(fig_dir / f"figure1A_comparison{suffix}.png", dpi=160)
    plt.close(fig)

    for c, s in summary.items():
        sig = [f"{k['start_ms']:.0f}–{k['end_ms']:.0f} ms (p={k['p']:.4f})" for k in s["clusters"] if k["significant"]]
        print(f"{c}: n={s['n_participants']}, peak {s['peak_accuracy']:.3f} @ {s['peak_ms']:.0f} ms, "
              f"significant mass clusters: {sig or 'none'}; depth-significant points: {s['n_depth_significant']}")
        r = s["per_participant_corr_with_published"]
        print(f"   vs published: {r['n']} shared participants, median r {r['median']:.4f}, min r {r['min']:.4f}, "
              f"max |diff| {r['max_abs_diff']:.2e}")
    print(f"figures -> {fig_dir}")


if __name__ == "__main__":
    main()
