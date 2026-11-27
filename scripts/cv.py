"""Leave-one-month-out cross-validation of the soft-penalty Q-agent: each summer month is the test set once.

Usage: .venv/bin/python scripts/cv.py [--seeds 0 1 2] [--episodes 2500] [--k 15]

Folds: test June (train Jul + Aug), test July (train Jun + Aug), test August (train Jun + Jul).
Price edges come from each fold's training months only. Runs folds x seeds in parallel.
"""
import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import train as T                     # noqa: E402
from agents import QAgent             # noqa: E402
from dr_env import DRenv              # noqa: E402

FOLDS = {"2019-06": ("2019-07", "2019-08"),
         "2019-07": ("2019-06", "2019-08"),
         "2019-08": ("2019-06", "2019-07")}


def run_fold(args):
    test_month, seed, episodes, k = args
    env = DRenv(T.DATA, T.HOMES, T.CAP, seed=seed)
    train_days = sorted(d for d in env.days if d.startswith(FOLDS[test_month]))
    test_days = sorted(d for d in env.days if d.startswith(test_month))
    agent = QAgent(len(env.actions), T.CAP, T.price_edges(env, train_days), seed=seed)
    before = T.summarise(T.evaluate(env, agent, test_days, k))     # untrained agent = never offers incentives
    T.train(env, agent, train_days, episodes, k, seed=seed)
    after = T.summarise(T.evaluate(env, agent, test_days, k))
    return test_month, seed, before, after


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--episodes", type=int, default=2500)
    ap.add_argument("--k", type=float, default=15.0)
    a = ap.parse_args()

    jobs = [(m, s, a.episodes, a.k) for m in FOLDS for s in a.seeds]
    with ProcessPoolExecutor() as ex:
        runs = list(ex.map(run_fold, jobs))

    for m, s, _, r in runs:
        print(f"{m} seed {s}: violations {r['violations']:.0f}, kWh over {r['kwh_over']:.1f}, reward {r['reward']:.0f}¢, "
              f"AC cut {r['ac_cut']:.1f}, laundry moved {r['laundry_moved']:.1f}")

    print(f"\nk = {a.k}, {a.episodes} episodes, seeds {a.seeds} (mean ± std over seeds)")
    print("test     | none: viol / kWh over | soft: viol      | soft: kWh over  | infeasible")
    for m in FOLDS:
        rows = [(b, r) for mm, _, b, r in runs if mm == m]
        b = rows[0][0]
        v = np.array([r["violations"] for _, r in rows])
        kwh = np.array([r["kwh_over"] for _, r in rows])
        sd = lambda x: x.std(ddof=1) if len(x) > 1 else 0.0
        print(f"{m}  | {b['violations']:4.0f} / {b['kwh_over']:6.1f}         | {v.mean():5.1f} ± {sd(v):4.1f}  "
              f"| {kwh.mean():6.1f} ± {sd(kwh):4.1f} | {rows[0][1]['infeasible']:.0f}")


if __name__ == "__main__":
    main()
