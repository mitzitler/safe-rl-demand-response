"""Leave-one-month-out cross-validation of every safety method and the simple rules: each summer month is the test set once.

Usage: .venv/bin/python scripts/cv.py [--methods soft lagrangian mask mask_look2] [--seeds 0 1 2] [--episodes 2500] [--k 15]

Folds: test June (train Jul + Aug), test July (train Jun + Aug), test August (train Jun + Jul).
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
from safety import Lagrangian, Mask, SoftPenalty   # noqa: E402

FOLDS = {"2019-06": ("2019-07", "2019-08"),
         "2019-07": ("2019-06", "2019-08"),
         "2019-08": ("2019-06", "2019-07")}


class RuleAgent:
    """A fixed rule with no learning: offer the biggest incentive when `when(state)` is true, else nothing."""
    def __init__(self, n_actions, when):
        self.max, self.when, self.cap = n_actions - 1, when, T.CAP   # cap is reset to the day's cap by run_episode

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
    return monthly_caps(env) if monthly else T.CAP


def make_coach(method, k):
    if method.startswith("mask_look"):
        return Mask(k, lookahead=int(method[len("mask_look"):]))
    return {"soft": lambda: SoftPenalty(k), "lagrangian": lambda: Lagrangian(), "mask": lambda: Mask(k)}[method]()


def days_for(env, test_month):
    train_days = sorted(d for d in env.days if d.startswith(FOLDS[test_month]))
    test_days = sorted(d for d in env.days if d.startswith(test_month))
    return train_days, test_days


def run_method(args):
    method, test_month, seed, episodes, k, monthly = args
    env = DRenv(T.DATA, T.HOMES, T.CAP, seed=seed)
    env.caps = cap_for(env, monthly) if monthly else None
    train_days, test_days = days_for(env, test_month)
    agent = QAgent(len(env.actions), T.CAP, T.price_edges(env, train_days), seed=seed)
    coach = make_coach(method, k)
    T.evaluate(env, agent, test_days, SoftPenalty(k))     # untrained pass, keeps the random draws the same as before
    T.train(env, agent, train_days, episodes, coach, seed=seed)
    return method, test_month, T.summarise(T.evaluate(env, agent, test_days, coach))


def run_rule(args):
    name, test_month, seed, k, monthly = args
    env = DRenv(T.DATA, T.HOMES, T.CAP, seed=seed)
    env.caps = cap_for(env, monthly) if monthly else None
    _, test_days = days_for(env, test_month)
    agent = RuleAgent(len(env.actions), RULES[name])
    return name, test_month, T.summarise(T.evaluate(env, agent, test_days, SoftPenalty(k)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--methods", nargs="+", default=["soft", "lagrangian", "mask", "mask_look2"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--episodes", type=int, default=2500)
    ap.add_argument("--k", type=float, default=15.0)
    ap.add_argument("--monthly-cap", action="store_true", help="the paper's 75%% rule per month instead of fixed 5.03 kW")
    ap.add_argument("--out", default=None)   # per-seed rows, read by scripts/figures.py
    a = ap.parse_args()
    a.out = a.out or str(ROOT / "results" / ("cv_results_monthly_cap.json" if a.monthly_cap else "cv_results.json"))

    results = defaultdict(list)
    with ProcessPoolExecutor() as ex:
        learned = ex.map(run_method, [(m, f, s, a.episodes, a.k, a.monthly_cap) for m in a.methods for f in FOLDS for s in a.seeds])
        rules = ex.map(run_rule, [(r, f, s, a.k, a.monthly_cap) for r in RULES for f in FOLDS for s in a.seeds])
        for name, month, row in list(learned) + list(rules):
            results[(name, month)].append(row)

    Path(a.out).parent.mkdir(exist_ok=True)
    Path(a.out).write_text(json.dumps({"k": a.k, "episodes": a.episodes, "seeds": a.seeds,
                                       "rows": [{"method": n, "month": m, **r} for (n, m), rs in results.items() for r in rs]},
                                      indent=1))
    if a.monthly_cap:
        print("month-adjusted caps (kW):", {m: c for m, c in cap_for(DRenv(T.DATA, T.HOMES, T.CAP), True).items() if m[:7] in FOLDS})
    print(f"k = {a.k}, {a.episodes} episodes, seeds {a.seeds} (mean ± std over seeds) -> {a.out}")
    for month in FOLDS:
        print(f"\ntest {month}           violated       unfixable   kWh over         reward")
        for name in [*RULES, *a.methods]:
            rows = results[(name, month)]
            col = lambda key: np.array([r[key] for r in rows])
            sd = lambda x: x.std(ddof=1) if len(x) > 1 else 0.0
            v, u, kwh, rew = col("violations"), col("unfixable"), col("kwh_over"), col("reward")
            print(f"  {name:22} {v.mean():5.1f} ± {sd(v):4.1f}   {u.mean():5.1f}   {kwh.mean():6.1f} ± {sd(kwh):4.1f}   {rew.mean():6.0f}")


if __name__ == "__main__":
    main()
