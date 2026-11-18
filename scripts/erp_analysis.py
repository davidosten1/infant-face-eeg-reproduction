#!/usr/bin/env python
"""ERP comparison of human vs monkey faces (secondary analysis).

Outputs (results/erp/):
  component_amplitudes.csv   per participant and component: mean amplitude and peak latency
  component_tests.csv        paired tests human vs monkey with Holm correction
  cluster_tests.json         ROI time-course cluster tests and the exploratory spatiotemporal test
  erp_roi_waveforms.png      grand-average ERPs at the two ROIs with significant clusters
  erp_topomaps.png           human, monkey and difference topographies at component latencies
  erp_component_effects.png  per-participant human−monkey differences per component

Usage: python scripts/erp_analysis.py [--n-workers 8]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import mne  # noqa: E402
import numpy as np  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prawn_repro import config  # noqa: E402
from prawn_repro import erp  # noqa: E402

C_HUMAN, C_MONKEY, C_SIG, C_DIFF = "#2a78d6", "#eb6834", "#1baf7a", "#5f5e58"
INK, INK2, GRID = "#1f1f1e", "#5f5e58", "#e6e5e0"
mne.set_log_level("ERROR")


def _build(subject, files, out_dir):
    h, m, info = erp.participant_evokeds(files)
    h.comment, m.comment = "human", "monkey"
    mne.write_evokeds(out_dir / f"{subject}-ave.fif", [h, m], overwrite=True, verbose=False)
    return subject, info


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n-workers", type=int, default=8)
    args = p.parse_args()
    out = config.RESULTS_DIR / "erp"
    ave_dir = config.DATA_DIR / "erp"
    out.mkdir(parents=True, exist_ok=True); ave_dir.mkdir(parents=True, exist_ok=True)

    sessions = erp.participant_sessions()
    infos = dict(Parallel(n_jobs=args.n_workers)(delayed(_build)(s, f, ave_dir) for s, f in sessions.items()))
    subjects = sorted(infos)
    humans = [mne.read_evokeds(ave_dir / f"{s}-ave.fif", condition="human", verbose=False) for s in subjects]
    monkeys = [mne.read_evokeds(ave_dir / f"{s}-ave.fif", condition="monkey", verbose=False) for s in subjects]
    n_tr = [infos[s]["n_trials_per_condition"] for s in subjects]
    print(f"{len(subjects)} participants; trials per condition after equalising: "
          f"median {int(np.median(n_tr))}, range {min(n_tr)}–{max(n_tr)}")

    # ---- component tests
    table = erp.component_table(humans, monkeys, subjects)
    table.to_csv(out / "component_amplitudes.csv", index=False)
    tests = erp.paired_tests(table)
    tests.to_csv(out / "component_tests.csv", index=False)
    print("\nComponent tests (mean amplitude, human vs monkey, paired t, n = %d):" % len(subjects))
    for _, r in tests.iterrows():
        print(f"  {r.component:5s} human {r.human_uV:6.2f} µV, monkey {r.monkey_uV:6.2f} µV, diff {r.diff_uV:+.2f} "
              f"[{r.ci95_low:+.2f}, {r.ci95_high:+.2f}], t({r.n - 1}) = {r.t:+.2f}, p = {r.p:.4f} (Holm {r.p_holm:.4f}), "
              f"dz = {r.dz:+.2f}; peak latency {r.human_peak_ms:.0f} vs {r.monkey_peak_ms:.0f} ms (p = {r.latency_p:.3f})")

    # ---- cluster tests
    cl = {roi: erp.roi_cluster_test(humans, monkeys, roi) for roi in erp.ROIS}
    st = erp.spatiotemporal_cluster_test(humans, monkeys)
    summary = {"n_participants": len(subjects), "trials_per_condition": dict(zip(subjects, n_tr)),
               "roi_clusters": {roi: [{"tmin_ms": a * 1000, "tmax_ms": b * 1000, "p": p, "mean_diff_uV": d}
                                      for a, b, p, d in cl[roi]["significant"]] for roi in cl},
               "spatiotemporal_clusters": st["significant"], "spatiotemporal_n_clusters": st["n_clusters"]}
    (out / "cluster_tests.json").write_text(json.dumps(summary, indent=2))
    print("\nROI cluster tests (human − monkey, two-sided, 10,000 permutations):")
    for roi in cl:
        s = cl[roi]["significant"]
        print(f"  {roi}: " + ("; ".join(f"{a * 1000:.0f}–{b * 1000:.0f} ms, p = {p:.4f}, mean diff {d:+.2f} µV" for a, b, p, d in s) or "no significant cluster"))
    print(f"Spatiotemporal cluster test (all channels, 0–1000 ms): {len(st['significant'])} significant of {st['n_clusters']}")
    for c in st["significant"]:
        print(f"  p = {c['p']:.4f}, {c['tmin_ms']:.0f}–{c['tmax_ms']:.0f} ms, mean diff {c['mean_diff_uV']:+.2f} µV, "
              f"{len(c['channels'])} channels: {' '.join(c['channels'])}")

    # ---- figure 1: ROI waveforms
    times = humans[0].times * 1000
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
    for ax, roi in zip(axes, erp.ROIS):
        H = np.array([erp.roi_timecourse(h, roi) for h in humans]) * 1e6
        M = np.array([erp.roi_timecourse(m, roi) for m in monkeys]) * 1e6
        for X, c, lab in [(H, C_HUMAN, "human faces"), (M, C_MONKEY, "monkey faces")]:
            mu, se = X.mean(0), X.std(0, ddof=1) / np.sqrt(len(X))
            ax.fill_between(times, mu - se, mu + se, color=c, alpha=0.18, lw=0)
            ax.plot(times, mu, color=c, lw=2, label=lab)
        ymin, ymax = -10, 16
        for name, (r, t0, t1, _) in erp.COMPONENTS.items():
            if r == roi:
                ax.axvspan(t0 * 1000, t1 * 1000, color=GRID, alpha=0.5, lw=0)
                ax.text((t0 + t1) / 2 * 1000, ymax - 0.8, name, ha="center", fontsize=9, color=INK2)
        for a, b, pval, _ in cl[roi]["significant"]:
            ax.plot([a * 1000, b * 1000], [ymin + 0.5] * 2, color=C_SIG, lw=4, solid_capstyle="round",
                    label=f"human ≠ monkey, cluster p = {pval:.3f}")
        ax.axhline(0, color=INK2, lw=0.8); ax.axvline(0, color=INK2, lw=0.8, ls="--")
        ax.set_ylim(ymin, ymax)
        ax.set_title(f"{roi} ({', '.join(erp.ROIS[roi])})", loc="left", fontsize=11, color=INK)
        ax.set_xlabel("time from face onset (ms)", color=INK2, fontsize=9)
        ax.legend(frameon=False, fontsize=9, loc="upper left")
        style(ax)
    axes[0].set_ylabel("amplitude (µV), robust average reference", color=INK2, fontsize=9)
    fig.suptitle(f"Grand-average ERPs, human vs monkey faces (n = {len(subjects)} infants, mean ± SEM)",
                 fontsize=12, color=INK, x=0.01, ha="left")
    fig.tight_layout(); fig.savefig(out / "erp_roi_waveforms.png", dpi=160); plt.close(fig)

    # ---- figure 2: topographies
    ga_h = mne.grand_average(humans); ga_m = mne.grand_average(monkeys)
    ga_d = mne.combine_evoked([ga_h, ga_m], weights=[1, -1])
    lat = [0.29, 0.45, 0.60]
    fig, axes = plt.subplots(3, len(lat), figsize=(2.6 * len(lat), 7.2))
    for row, (ev, name, vlim) in enumerate([(ga_h, "human", (-12, 12)), (ga_m, "monkey", (-12, 12)), (ga_d, "human − monkey", (-3, 3))]):
        for col, t in enumerate(lat):
            ev.plot_topomap(times=t, axes=axes[row, col], show=False, colorbar=False, vlim=vlim, cmap="RdBu_r",
                            time_unit="ms", time_format="%0.0f ms" if row == 0 else "", sensors=True, contours=4)
            if col == 0:
                axes[row, col].text(-0.25, 0.5, f"{name}\n±{vlim[1]} µV", transform=axes[row, col].transAxes,
                                    ha="right", va="center", fontsize=10, color=INK)
    fig.suptitle("Grand-average topographies at component latencies", fontsize=12, color=INK, x=0.01, ha="left")
    fig.tight_layout(); fig.savefig(out / "erp_topomaps.png", dpi=160); plt.close(fig)

    # ---- figure 3: per-participant effects
    fig, ax = plt.subplots(figsize=(7, 4))
    rng = np.random.default_rng(0)
    for i, name in enumerate(erp.COMPONENTS):
        d = table[table.component == name]
        diff = d.human_uV.values - d.monkey_uV.values
        x = i + rng.uniform(-0.18, 0.18, len(diff))
        ax.scatter(x, diff, s=18, color=C_DIFF, alpha=0.6, lw=0)
        r = tests[tests.component == name].iloc[0]
        ax.errorbar(i, r.diff_uV, yerr=[[r.diff_uV - r.ci95_low], [r.ci95_high - r.diff_uV]], fmt="o", color=C_HUMAN,
                    ms=8, capsize=5, lw=2, zorder=3)
        ax.text(i, 9.0, f"p = {r.p_holm:.3f}\ndz = {r.dz:+.2f}", ha="center", fontsize=9, color=INK2)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(range(len(erp.COMPONENTS)))
    ax.set_xticklabels([f"{k}\n{v[0]}, {int(v[1] * 1000)}–{int(v[2] * 1000)} ms" for k, v in erp.COMPONENTS.items()], fontsize=9)
    ax.set_ylabel("human − monkey mean amplitude (µV)", color=INK2, fontsize=9)
    ax.set_ylim(-12, 12)
    ax.set_title("Per-participant condition differences (dots) with mean and 95 % CI", loc="left", fontsize=11, color=INK)
    style(ax)
    fig.tight_layout(); fig.savefig(out / "erp_component_effects.png", dpi=160); plt.close(fig)
    print(f"\nfigures and tables -> {out}")


if __name__ == "__main__":
    main()
