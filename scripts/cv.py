"""Leave-one-month-out cross-validation of every safety method and the simple rules: each summer month is the test set once.

Usage: .venv/bin/python scripts/cv.py [--city ithaca|austin] [--methods soft paper_soft lagrangian mask mask_look2]
                                     [--seeds 0 1 2] [--episodes 2500] [--k 15] [--monthly-cap]

Ithaca folds: test June (train Jul + Aug), test July (train Jun + Aug), test August (train Jun + Jul).
Austin (replication of Abband Pashaki et al.): test July 2018, train Apr-Jun + Aug-Sep 2018, cap 7 kW (the paper's stated value).
Methods: soft = -k·kW over only; paper_soft = the paper's full shaping term Φ; lagrangian; mask; mask_lookN.
Price edges come from each fold's training months only. Runs folds x seeds x methods in parallel.
Rules (no learning) are evaluated on the same test days: never offer, always max, max when over the cap.
Columns: violated hours, of which unfixable (the biggest offer wouldn't have worked), kWh over the cap, reward.
"""
import argparse
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import train as T                                  # noqa: E402
from agents import QAgent                          # noqa: E402
from dr_env import DRenv                           # noqa: E402
from safety import Lagrangian, Mask, PaperPenalty, SoftPenalty   # noqa: E402

CITIES = {
    # the Pecan Street "New York" homes are all in the Ithaca area: NYISO Zone C prices, 5.03 kW cap (paper's 75% rule, July)
    "ithaca": {"data": T.DATA, "homes": T.HOMES, "cap": T.CAP,
               "folds": {"2019-06": ("2019-07", "2019-08"),
                         "2019-07": ("2019-06", "2019-08"),
                         "2019-08": ("2019-06", "2019-07")}},
    "austin": {"data": T.ROOT / "data" / "processed" / "austin_hourly.csv", "homes": [661, 3039, 8565], "cap": 7.0,
               "folds": {"2018-07": ("2018-04", "2018-05", "2018-06", "2018-08", "2018-09")}},
}
FOLDS = CITIES["ithaca"]["folds"]


class RuleAgent:
    """A fixed rule with no learning: offer the biggest incentive when `when(state)` is true, else nothing."""
    def __init__(self, n_actions, when):
        self.max, self.when, self.cap = n_actions - 1, when, None   # cap is reset to the day's cap by run_episode

    def act(self, state, greedy=True, allowed=None):
        return self.max if self.when(state, self.cap) else 0


RULES = {"rule: never offer": lambda s, cap: False,
         "rule: always max": lambda s, cap: True,
         "rule: max if over cap": lambda s, cap: s[1] > cap}


def monthly_caps(env, share=0.75):
    """The paper's cap rule (share x the homes' average daily peak), applied to each month separately."""
    peaks = {}
    for date, day in env.days.items():
        peaks.setdefault(date[:7], []).append(day.groupby("hour_et").grid_kw.sum().max())
    return {month: round(share * float(np.mean(p)), 2) for month, p in peaks.items()}


def cap_for(env, monthly):
    return monthly_caps(env) if monthly else env.cap


def make_coach(method, k):
    if method.startswith("mask_look"):
        return Mask(k, lookahead=int(method[len("mask_look"):]))
    return {"soft": lambda: SoftPenalty(k), "paper_soft": lambda: PaperPenalty(k), "lagrangian": lambda: Lagrangian(),
            "mask": lambda: Mask(k)}[method]()


PRICE_SCALE = 1.0


def make_env(city, seed):
    c = CITIES[city]
    return DRenv(c["data"], c["homes"], c["cap"], seed=seed, price_scale=PRICE_SCALE)


def days_for(env, test_month, folds=None):
    folds = folds or next(c["folds"] for c in CITIES.values() if test_month in c["folds"])   # ny and ithaca share folds
    train_days = sorted(d for d in env.days if d.startswith(folds[test_month]))
    test_days = sorted(d for d in env.days if d.startswith(test_month))
    return train_days, test_days


def run_method(args):
    method, test_month, seed, episodes, k, monthly, city, cap, scale = args
    global PRICE_SCALE
    CITIES[city]["cap"], PRICE_SCALE = cap, scale
    env = make_env(city, seed)
    env.caps = cap_for(env, monthly) if monthly else None
    train_days, test_days = days_for(env, test_month)
    agent = QAgent(len(env.actions), env.cap, T.price_edges(env, train_days), seed=seed)
    coach = make_coach(method, k)
    T.evaluate(env, agent, test_days, SoftPenalty(k))     # untrained pass, keeps the random draws the same as before
    T.train(env, agent, train_days, episodes, coach, seed=seed)
    return method, test_month, T.summarise(T.evaluate(env, agent, test_days, coach))


def run_rule(args):
    name, test_month, seed, k, monthly, city, cap, scale = args
    global PRICE_SCALE
    CITIES[city]["cap"], PRICE_SCALE = cap, scale
    env = make_env(city, seed)
    env.caps = cap_for(env, monthly) if monthly else None
    _, test_days = days_for(env, test_month)
    agent = RuleAgent(len(env.actions), RULES[name])
    return name, test_month, T.summarise(T.evaluate(env, agent, test_days, SoftPenalty(k)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--city", choices=CITIES, default="ithaca")
    ap.add_argument("--methods", nargs="+", default=["soft", "paper_soft", "lagrangian", "mask", "mask_look2"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--episodes", type=int, default=2500)
    ap.add_argument("--k", type=float, default=15.0)
    ap.add_argument("--cap", type=float, default=None, help="override the city's cap (kW)")
    ap.add_argument("--price-scale", type=float, default=1.0, help="units test: multiply prices (and so incentives) by this")
    ap.add_argument("--monthly-cap", action="store_true", help="the paper's 75%% rule per month instead of fixed 5.03 kW")
    ap.add_argument("--out", default=None)   # per-seed rows, read by scripts/figures.py
    a = ap.parse_args()
    if a.cap is not None:
        CITIES[a.city]["cap"] = a.cap
    suffix = f"_{a.city}" + ("_monthly_cap" if a.monthly_cap else "") + \
             (f"_cap{a.cap:g}" if a.cap is not None else "") + (f"_px{a.price_scale:g}" if a.price_scale != 1 else "")
    a.out = a.out or str(ROOT / "results" / f"cv_results{suffix}.json")
    folds = CITIES[a.city]["folds"]

    results = defaultdict(list)
    with ProcessPoolExecutor() as ex:
        learned = ex.map(run_method, [(m, f, s, a.episodes, a.k, a.monthly_cap, a.city, CITIES[a.city]['cap'], a.price_scale) for m in a.methods for f in folds for s in a.seeds])
        rules = ex.map(run_rule, [(r, f, s, a.k, a.monthly_cap, a.city, CITIES[a.city]['cap'], a.price_scale) for r in RULES for f in folds for s in a.seeds])
        for name, month, row in list(learned) + list(rules):
            results[(name, month)].append(row)

    Path(a.out).parent.mkdir(exist_ok=True)
    Path(a.out).write_text(json.dumps({"city": a.city, "cap": CITIES[a.city]["cap"], "k": a.k, "episodes": a.episodes, "seeds": a.seeds,
                                       "rows": [{"method": n, "month": m, **r} for (n, m), rs in results.items() for r in rs]},
                                      indent=1))
    if a.monthly_cap:
        print("month-adjusted caps (kW):", {m: c for m, c in cap_for(make_env(a.city, 0), True).items() if m in folds})
    print(f"{a.city}, cap {CITIES[a.city]['cap']} kW, price x{a.price_scale:g}, k = {a.k}, {a.episodes} episodes, seeds {a.seeds} (mean ± std over seeds) -> {a.out}")
    for month in folds:
        none = results[("rule: never offer", month)]
        par0 = np.mean([r["peak"] for r in none]) / np.mean([r["mean_load"] for r in none])
        print(f"\ntest {month}           violated       unfixable   kWh over         objective")
        for name in [*RULES, *a.methods]:
            rows = results[(name, month)]
            col = lambda key: np.array([r[key] for r in rows])
            sd = lambda x: x.std(ddof=1) if len(x) > 1 else 0.0
            v, u, kwh, rew = col("violations"), col("unfixable"), col("kwh_over"), col("reward")
            print(f"  {name:22} {v.mean():5.1f} ± {sd(v):4.1f}   {u.mean():5.1f}   {kwh.mean():6.1f} ± {sd(kwh):4.1f}   {rew.mean():6.0f}")
        print(f"  {'(paper Table 6 / Eq. 1 / Eq. 3)':22} peak kW  mean kW   PAR   ΔPAR    provider ¢  households ¢  discomfort ¢")
        for name in [*RULES, *a.methods]:
            rows = results[(name, month)]
            col = lambda key: np.mean([r[key] for r in rows])
            par = col("peak") / col("mean_load")             # paper's arithmetic: average peak / average mean
            print(f"  {name:22} {col('peak'):6.2f}  {col('mean_load'):6.2f}  {par:5.2f}  {100 * (par / par0 - 1):+5.1f}%"
                  f"  {col('sp_profit'):10.0f}  {col('eu_gain'):12.0f}  {col('dissatisfaction'):12.0f}")


if __name__ == "__main__":
    main()
