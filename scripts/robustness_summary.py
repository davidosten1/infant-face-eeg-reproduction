#!/usr/bin/env python
"""Summarise the robustness variants against the main analysis.

Reads results/stats/summary_<tag>.json and group_inter_<tag>.csv for the main run
("ours") and each variant, and writes:
  results/robustness/robustness_table.csv / .md    one row per variant
  results/robustness/robustness_curves.png         group curves of all variants overlaid

Usage: python scripts/robustness_summary.py [--tags ours conservative_rating ...]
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

LABELS = {
    "ours": "Main analysis (authors' choices)",
    "conservative_rating": "Attention: both raters must agree",
    "autoreject_default": "Autoreject with hyperparameter search (epochs may be rejected)",
    "average_reference": "Plain average reference (no PREP channel repair)",
    "main_lda": "Classifier: shrinkage LDA instead of logistic regression",
    "main_cvshuffle": "Cross-validation: shuffled folds (mean of 5 seeds)",
}
# validated categorical palette (dataviz reference), main first
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
INK, INK2, GRID = "#1f1f1e", "#5f5e58", "#e6e5e0"


def load(tag: str):
    stats_dir = config.RESULTS_DIR / "stats"
    summ = json.loads((stats_dir / f"summary_{tag}.json").read_text())
    curve = pd.read_csv(stats_dir / f"group_inter_{tag}.csv")
    return summ, curve


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tags", nargs="+", default=list(LABELS))
    args = p.parse_args()
    out = config.RESULTS_DIR / "robustness"
    out.mkdir(parents=True, exist_ok=True)

    main_summ, main_curve = load("ours")
    rows, curves = [], {}
    for tag in args.tags:
        try:
            summ, curve = load(tag)
        except FileNotFoundError:
            print(f"skipping {tag}: no results"); continue
        s = summ["inter"]
        sig = [c for c in s["clusters"] if c["significant"]]
        main_cl = [c for c in sig if c["n_points"] == max(c["n_points"] for c in sig)] if sig else []
        r = np.corrcoef(curve["mean"], main_curve["mean"])[0, 1]
        rows.append({
            "variant": tag, "description": LABELS.get(tag, tag),
            "n_participants": s["n_participants"],
            "peak_accuracy_pct": round(100 * s["peak_accuracy"], 2), "peak_ms": round(s["peak_ms"]),
            "mean_accuracy_0_1s_pct": round(100 * s["mean_accuracy_post_onset"], 2),
            "largest_cluster_ms": f"{main_cl[0]['start_ms']:.0f}-{main_cl[0]['end_ms']:.0f}" if main_cl else "none",
            "largest_cluster_p": round(main_cl[0]["p"], 4) if main_cl else None,
            "n_significant_clusters": len(sig),
            "depth_significant_points": s["n_depth_significant"],
            "intra_human_clusters": sum(c["significant"] for c in summ["intra_human"]["clusters"]),
            "intra_monkey_clusters": sum(c["significant"] for c in summ["intra_monkey"]["clusters"]),
            "corr_with_main_curve": round(r, 3),
            "max_abs_diff_from_main_pct": round(100 * np.abs(curve["mean"] - main_curve["mean"]).max(), 2),
        })
        curves[tag] = curve
    df = pd.DataFrame(rows)
    df.to_csv(out / "robustness_table.csv", index=False)
    with open(out / "robustness_table.md", "w") as f:
        f.write("| Variant | n | Peak | Mean 0–1 s | Largest significant cluster | p | Depth-sig. points | Individuation clusters | r with main |\n")
        f.write("| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n")
        for _, r in df.iterrows():
            f.write(f"| {r.description} | {r.n_participants} | {r.peak_accuracy_pct:.1f} % at {r.peak_ms} ms | "
                    f"{r.mean_accuracy_0_1s_pct:.2f} % | {r.largest_cluster_ms} ms | {r.largest_cluster_p if r.largest_cluster_p is not None else '–'} | "
                    f"{r.depth_significant_points} | {r.intra_human_clusters + r.intra_monkey_clusters} | {r.corr_with_main_curve:.3f} |\n")
    print(df.drop(columns="description").to_string(index=False))

    # overlay figure
    times = main_curve["times"].values * 1000
    fig, ax = plt.subplots(figsize=(9, 5.2))
    for (tag, curve), color in zip(curves.items(), COLORS):
        lw = 2.4 if tag == "ours" else 1.4
        ax.plot(times, curve["mean"], color=color, lw=lw, label=LABELS.get(tag, tag), alpha=0.95)
    ax.axhline(0.5, color=INK2, lw=0.8, ls="--"); ax.axvline(0, color=INK2, lw=0.8, ls="--")
    # significant windows as stacked bars
    y0 = 0.466
    for k, ((tag, curve), color) in enumerate(zip(curves.items(), COLORS)):
        sig = curve["p_mass"].values < 0.05
        if sig.any():
            ax.scatter(times[sig], np.full(sig.sum(), y0 - 0.003 * k), s=6, color=color, lw=0)
    ax.set_ylim(0.44, 0.545)
    ax.set_xlabel("time from face onset (ms)", color=INK2, fontsize=9)
    ax.set_ylabel("decoding accuracy (balanced)", color=INK2, fontsize=9)
    ax.set_title("Human vs monkey decoding under alternative analysis choices (group mean; dots: cluster p < .05)",
                 loc="left", fontsize=10.5, color=INK)
    ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2)
    fig.tight_layout(); fig.savefig(out / "robustness_curves.png", dpi=160); plt.close(fig)
    print(f"-> {out}")


if __name__ == "__main__":
    main()
