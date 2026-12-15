"""PAR illustration figure. Writes results/figures/fig_par_days.png.

Usage: .venv/bin/python scripts/fig_par_days.py

  fig_par_days.png  hour-by-hour combined load of Austin homes 661, 3039, 8565 (July 2018, no offers)
                    on the July day with the highest PAR and the day with the lowest PAR

PAR per day = peak hourly load / mean hourly load, as in the paper. Reads data/processed/austin_hourly.csv
(Pecan Street); writes no data files.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
import pandas as pd               # noqa: E402

from figures import BLUE, INK, ORANGE, OUT, setup   # noqa: E402  (figures.py sets the Agg backend)

DATA = ROOT / "data" / "processed" / "austin_hourly.csv"
HOMES = [661, 3039, 8565]
CAP = 7.0   # Austin cap, kW


def july_days():
    df = pd.read_csv(DATA, usecols=["dataid", "hour_et", "grid_kw"])
    df = df[df.dataid.isin(HOMES) & df.hour_et.str.startswith("2018-07")]
    load = df.groupby("hour_et").grid_kw.sum()                      # combined load per hour, no offers
    load.index = pd.to_datetime(load.index)
    days = {d: g.values for d, g in load.groupby(load.index.date) if len(g) == 24}   # full days only
    par = pd.Series({d: v.max() / v.mean() for d, v in days.items()})
    return days, par


def main():
    setup()
    days, par = july_days()
    hi, lo = par.idxmax(), par.idxmin()
    hours = np.arange(24)
    fig, ax = plt.subplots(figsize=(6.5, 2.4))
    for d, colour, kind in [(hi, ORANGE, "highest"), (lo, BLUE, "lowest")]:
        v = days[d]
        ax.plot(hours, v, color=colour, lw=2,
                label=f"{d:%b} {d.day}, {kind} PAR: {par[d]:.2f} (peak {v.max():.1f}, mean {v.mean():.1f} kW)")
        ax.axhline(v.mean(), color=colour, lw=1, ls=(0, (4, 3)), zorder=3)   # that day's mean, drawn over the cap
    ax.axhline(CAP, color=INK, lw=0.8, zorder=2)
    ax.annotate(f"cap {CAP:g} kW", (3.3, CAP), xytext=(0, 3), textcoords="offset points", fontsize=7.5,
                color=INK, ha="left")   # 03:00-06:00 is clear of both lines
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 3), [f"{h:02d}:00" for h in range(0, 24, 3)])
    ax.set_ylabel("Combined load, 3 homes (kW)")
    ax.set_title("Austin, July 2018, no offers: highest- vs lowest-PAR day (dashed = day's mean)")
    ax.set_ylim(0, max(days[hi].max(), days[lo].max(), CAP) * 1.35)
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / "fig_par_days.png", dpi=300)
    plt.close(fig)
    print(f"-> {OUT / 'fig_par_days.png'}")
    for d in (hi, lo):
        print(f"{d}: PAR {par[d]:.3f}, peak {days[d].max():.2f} kW, mean {days[d].mean():.2f} kW")
    print(f"July PAR range over {len(par)} full days: {par.min():.3f} - {par.max():.3f}")


if __name__ == "__main__":
    main()
