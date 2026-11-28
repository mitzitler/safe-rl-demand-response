"""Paper figures (phase 4). Writes PNGs to results/figures/.

Usage: .venv/bin/python scripts/figures.py [--retrain]

  fig1_context.png  why July is hard: cooling degree days, mean real-time price, and violated hours with no offers, per month
  fig2_frontier.png the tradeoff: kWh over the cap (x) vs reward (y) for every method and rule, one panel per test month
  fig3_day.png      one hot July day, hour by hour: load with no offers, the soft penalty, and the 2-hour-lookahead mask

Reads results/cv_results.json (from scripts/cv.py) and data/processed/cdd_daily.csv (from scripts/cdd_table.py).
fig3 trains two agents on the July fold (seed 0) and caches their hourly loads in data/processed/ (gitignored,
since hourly loads of three homes are close to the raw Pecan Street data); --retrain ignores the cache.
"""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
import pandas as pd               # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import cv                         # noqa: E402
import train as T                 # noqa: E402

OUT = ROOT / "results" / "figures"
DAY_CACHE = ROOT / "data" / "processed" / "fig3_day_loads.json"
MONTHS = {"2019-06": "June", "2019-07": "July", "2019-08": "August"}

# dataviz reference palette (light): blue = masks, orange = penalty methods, neutral gray = rules / references
BLUE, ORANGE, GRAY = "#2a78d6", "#eb6834", "#8a8984"
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"

STYLE = {  # method -> (label, colour, marker, filled)
    "rule: never offer":     ("never offer", GRAY, "s", False),
    "rule: always max":      ("always max", GRAY, "s", False),
    "rule: max if over cap": ("max if over cap", GRAY, "s", False),
    "soft":                  ("soft penalty", ORANGE, "o", True),
    "lagrangian":            ("Lagrangian", ORANGE, "D", True),
    "mask":                  ("mask", BLUE, "o", True),
    "mask_look2":            ("mask, 2-h lookahead", BLUE, "^", True),
}


def setup():
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
        "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
        "grid.color": GRID, "grid.linewidth": 0.6, "axes.titleweight": "bold", "axes.titlelocation": "left",
    })
    OUT.mkdir(parents=True, exist_ok=True)


def load_cv():
    rows = json.loads((ROOT / "results" / "cv_results.json").read_text())["rows"]
    return pd.DataFrame(rows)


def bars(ax, labels, values, colours, fmt, title):
    xs = np.arange(len(labels))
    ax.bar(xs, values, width=0.6, color=colours, edgecolor=SURFACE, linewidth=2)
    for x, v in zip(xs, values):
        ax.annotate(fmt.format(v), (x, v), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=7.5, color=INK)
    ax.set_xticks(xs, labels)
    ax.set_title(title)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, max(values) * 1.18)


def fig1_context(cvdf):
    daily = pd.read_csv(ROOT / "data" / "processed" / "cdd_daily.csv", parse_dates=["date"])
    daily = daily[daily.date.dt.strftime("%Y-%m").isin(MONTHS)]
    by_month = daily.groupby(daily.date.dt.strftime("%Y-%m")).agg(cdd=("cdd", "sum"), price=("rt_mean_c", "mean"))
    none = cvdf[cvdf.method == "rule: never offer"].groupby("month").violations.mean()
    labels = [MONTHS[m][:3] for m in MONTHS]
    colours = [GRAY, BLUE, GRAY]                                   # July highlighted: the heat-wave month
    fig, axes = plt.subplots(1, 3, figsize=(6.5, 2.0))
    bars(axes[0], labels, [by_month.cdd[m] for m in MONTHS], colours, "{:.0f}", "Cooling degree days")
    bars(axes[1], labels, [by_month.price[m] for m in MONTHS], colours, "{:.2f}", "Mean price (¢/kWh)")
    bars(axes[2], labels, [none[m] for m in MONTHS], colours, "{:.0f}", "Over-cap hours, no offers")
    fig.tight_layout(w_pad=2)
    fig.savefig(OUT / "fig1_context.png", dpi=300)
    plt.close(fig)


def fig2_frontier(cvdf):
    stats = cvdf.groupby(["method", "month"]).agg(
        kwh=("kwh_over", "mean"), kwh_sd=("kwh_over", "std"), reward=("reward", "mean"), reward_sd=("reward", "std"),
        viol=("violations", "mean")).reset_index()
    methods = [m for m in STYLE if m in set(stats.method) and m != "rule: never offer"]
    legend_methods = [m for m in methods if not m.startswith("rule")]
    fig, axes = plt.subplots(1, 3, figsize=(6.5, 2.6))
    for ax, month in zip(axes, MONTHS):
        s = stats[stats.month == month].set_index("method")
        for m in methods:
            label, colour, marker, filled = STYLE[m]
            r = s.loc[m]
            ax.errorbar(r.kwh, r.reward, xerr=r.kwh_sd, yerr=r.reward_sd, fmt="none", ecolor=colour,
                        elinewidth=0.8, alpha=0.5, capsize=0)
            ax.plot(r.kwh, r.reward, marker=marker, ms=6, ls="none", color=colour,
                    mfc=colour if filled else SURFACE, mew=1.5, mec=colour if not filled else SURFACE,
                    label=label if month == "2019-06" and m in legend_methods else None, zorder=3)
            if m.startswith("rule"):                                # both rules share a marker: label them directly
                ax.annotate(label, (r.kwh, r.reward), xytext=(7, -2), textcoords="offset points",
                            fontsize=6.5, color=INK2, va="top")
        ax.set_title(MONTHS[month])
        ax.set_xlabel("kWh over the cap (lower is safer)")
        ax.margins(x=0.15, y=0.12)
    axes[0].set_ylabel("Objective, provider + homes (¢)")
    handles, labels = axes[0].get_legend_handles_labels()
    handles.append(plt.Line2D([], [], marker="s", ls="none", ms=6, mfc=SURFACE, mec=GRAY, mew=1.5))
    labels.append("simple rule (labelled)")
    fig.legend(handles, labels, loc="lower center", ncol=len(labels), frameon=False, fontsize=7.5,
               handletextpad=0.3, columnspacing=1.2)
    fig.tight_layout(rect=(0, 0.1, 1, 1), w_pad=1.5)
    fig.savefig(OUT / "fig2_frontier.png", dpi=300)
    plt.close(fig)


def hottest_july_day():
    daily = pd.read_csv(ROOT / "data" / "processed" / "cdd_daily.csv")
    july = daily[daily.date.str.startswith("2019-07")]
    return july.loc[july.cdd.idxmax(), "date"]


def day_loads(args):
    method, date, seed = args
    from agents import QAgent
    from dr_env import DRenv
    from safety import SoftPenalty
    env = DRenv(T.DATA, T.HOMES, T.CAP, seed=seed)
    train_days, test_days = cv.days_for(env, "2019-07")
    agent = QAgent(len(env.actions), T.CAP, T.price_edges(env, train_days), seed=seed)
    if method == "rule: never offer":
        agent = cv.RuleAgent(len(env.actions), cv.RULES[method])
        coach = SoftPenalty()
    else:
        coach = cv.make_coach(method, 15.0)
        T.train(env, agent, train_days, 2500, coach, seed=seed)
    s, done, loads = env.reset(date), False, []
    while not done:
        a = agent.act(s, greedy=True, allowed=coach.allowed(env))
        s, reward, cost, done, info = env.step(a)
        coach.shape(reward, cost, info)
        loads.append(info["load_after"])
    return method, loads


def fig3_day(retrain):
    date = hottest_july_day()
    methods = ["rule: never offer", "soft", "mask_look2"]
    cache = json.loads(DAY_CACHE.read_text()) if DAY_CACHE.exists() and not retrain else {}
    if cache.get("date") != date or set(cache.get("loads", {})) != set(methods):
        with ProcessPoolExecutor() as ex:
            cache = {"date": date, "loads": dict(ex.map(day_loads, [(m, date, 0) for m in methods]))}
        DAY_CACHE.write_text(json.dumps(cache))
    hours = np.arange(24)
    colours = {"rule: never offer": GRAY, "soft": ORANGE, "mask_look2": BLUE}
    fig, ax = plt.subplots(figsize=(6.5, 2.4))
    for m in methods:
        ax.plot(hours, cache["loads"][m], color=colours[m], lw=2, label=STYLE[m][0],
                ls="--" if m == "rule: never offer" else "-")
    ax.axhline(T.CAP, color=INK, lw=1)
    ax.annotate(f"cap {T.CAP} kW", (23, T.CAP), xytext=(-2, 3), textcoords="offset points", fontsize=7.5,
                color=INK, ha="right")
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 3), [f"{h:02d}:00" for h in range(0, 24, 3)])
    ax.set_ylabel("Total load, 3 homes (kW)")
    ax.set_title(f"Hottest July day ({date}), July test fold, seed 0")
    ax.set_ylim(top=6.2)
    ax.legend(frameon=False, fontsize=7.5, loc="upper left", ncol=3)
    fig.tight_layout()
    fig.savefig(OUT / "fig3_day.png", dpi=300)
    plt.close(fig)
    return date


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrain", action="store_true")
    a = ap.parse_args()
    setup()
    cvdf = load_cv()
    fig1_context(cvdf)
    fig2_frontier(cvdf)
    date = fig3_day(a.retrain)
    print(f"-> {OUT} (fig3 day {date})")


if __name__ == "__main__":
    main()
