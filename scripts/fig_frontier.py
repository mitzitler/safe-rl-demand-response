"""Safety-value frontier for the paper, prices x10 runs. Writes results/figures/fig_frontier.png.

Usage: .venv/bin/python scripts/fig_frontier.py

  left  A3: results/cv_results_austin_px10.json (Austin, 7 kW cap, prices x10, test month 2018-07)
  right I2: results/cv_results_ithaca_px10.json (Ithaca, 5.03 kW cap, prices x10, folds 2019-06/07/08)

x = kWh over the cap, y = objective (SP profit + household gain, scaled ¢), one point per method/rule,
error bars = ±1 SD across the 3 seeds. "rule: never offer" is left out (1,630 / 167 kWh over would squash x).
Reuses the house style (setup, STYLE, palette) from scripts/figures.py; legend labels are overridden here.
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import pandas as pd               # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from figures import OUT, STYLE, SURFACE, setup  # noqa: E402  (main() only runs under __name__ == "__main__")

RUNS = [  # (results file, panel title)
    (ROOT / "results" / "cv_results_austin_px10.json", "A3: Austin, 7 kW cap, ×10\n(one test month, July 2018)"),
    (ROOT / "results" / "cv_results_ithaca_px10.json", "I2: Ithaca, 5.03 kW cap, ×10\n(mean of 3 folds)"),
]
METHODS = ["rule: always max", "rule: max if over cap", "soft", "paper_soft", "lagrangian", "mask", "mask_look2"]
LABELS = {  # local fix of the legend labels in figures.STYLE
    "rule: always max": "rule: always max",
    "rule: max if over cap": "rule: max if over cap",
    "soft": "soft penalty (−k·kWh over)",
    "paper_soft": "full penalty Φ",
    "lagrangian": "Lagrangian",
    "mask": "action mask",
    "mask_look2": "mask + 2-h lookahead",
}


def load(path):
    """Per-seed rows. cv.py writes rows in (method, month, seed) order, so seed = position within (method, month)."""
    d = json.loads(path.read_text())
    df = pd.DataFrame(d["rows"])
    df["seed"] = df.groupby(["method", "month"]).cumcount().map(dict(enumerate(d["seeds"])))
    return df


def frontier_stats(df):
    """Point = mean over months of the per-month seed means (as in the paper's tables).
    Error = std across seeds of each seed's mean over months (ddof=1). With one month (A3) this is
    just mean and std over seeds."""
    per_seed = df.groupby(["method", "seed"])[["kwh_over", "reward"]].mean()     # each seed's mean over months
    month_means = df.groupby(["method", "month"])[["kwh_over", "reward"]].mean()  # each month's mean over seeds
    mean = month_means.groupby("method").mean()
    sd = per_seed.groupby("method").std()
    return mean.join(sd.add_suffix("_sd")).loc[METHODS]


def thousands(y, _):
    return f"{y:,.0f}"


def main():
    setup()
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 3.0))
    for ax, (path, title) in zip(axes, RUNS):
        st = frontier_stats(load(path))
        print(title)
        print(st.round(1).to_string(), "\n")
        for m in METHODS:
            _, colour, marker, filled = STYLE[m]
            r = st.loc[m]
            ax.errorbar(r.kwh_over, r.reward, xerr=r.kwh_over_sd, yerr=r.reward_sd, fmt="none", ecolor=colour,
                        elinewidth=0.8, alpha=0.5, capsize=0)
            ax.plot(r.kwh_over, r.reward, marker=marker, ms=6, ls="none", color=colour,
                    mfc=colour if filled else SURFACE, mew=1.5, mec=colour if not filled else SURFACE,
                    label=LABELS[m] if ax is axes[0] else None, zorder=3)
        ax.set_title(title)
        ax.set_xlabel("kWh over the cap (lower is safer)")
        ax.yaxis.set_major_formatter(FuncFormatter(thousands))
        ax.margins(x=0.15, y=0.12)
    axes[0].set_ylabel("Objective, SP + households (scaled ¢)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, fontsize=7.5,
               handletextpad=0.3, columnspacing=1.2)
    fig.tight_layout(rect=(0, 0.14, 1, 1), w_pad=1.5)
    fig.savefig(OUT / "fig_frontier.png", dpi=300)
    plt.close(fig)
    print(f"-> {OUT / 'fig_frontier.png'}")


if __name__ == "__main__":
    main()
