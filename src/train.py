"""Train the bucketed Q-agent with a soft capacity penalty, then test it on July (paper Algorithm 1, lines 14-28).

Usage: .venv/bin/python src/train.py [--episodes 2500] [--k 5]
Also importable from a notebook: from train import train, evaluate
"""
import argparse
from pathlib import Path

import numpy as np

from agents import QAgent
from dr_env import DRenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "processed" / "ny_hourly.csv"
HOMES, CAP = [1417, 558, 5982], 5.03
TRAIN_MONTHS, TEST_MONTHS = ("2019-06", "2019-08"), ("2019-07",)


def split_days(env):
    train_days = sorted(d for d in env.days if d.startswith(TRAIN_MONTHS))
    test_days = sorted(d for d in env.days if d.startswith(TEST_MONTHS))
    return train_days, test_days


def price_edges(env, days):
    prices = [p / 10 for d in days for p in env.days[d].drop_duplicates("hour_et").rt_lbmp]
    low, high = np.percentile(prices, [100 / 3, 200 / 3])
    return float(low), float(high)


def run_episode(env, agent, date, k, learn=True):
    """One day, 24 steps. Returns a dict of totals for the day."""
    s = env.reset(date)
    totals = {"reward": 0.0, "violations": 0, "kwh_over": 0.0, "infeasible": 0,
              "ac_cut": 0.0, "laundry_moved": 0.0}
    done = False
    while not done:
        a = agent.act(s, greedy=not learn)
        s2, reward, cost, done, info = env.step(a)
        r_soft = reward - k * cost
        if learn:
            agent.update(s, a, r_soft, s2, done)
        totals["reward"] += reward
        totals["violations"] += info["violated"]
        totals["kwh_over"] += cost
        totals["infeasible"] += info["infeasible"]
        totals["ac_cut"] += info["ac_cut"]
        totals["laundry_moved"] += info["laundry_moved"]
        s = s2
    return totals


def train(env, agent, days, episodes, k, seed=0, eps_min=0.01, eps_decay=0.999):
    """Algorithm 1: each episode is one random training day. Returns one totals dict per episode."""
    rng = np.random.default_rng(seed)
    history = []
    for ep in range(episodes):
        date = rng.choice(days)
        history.append(run_episode(env, agent, date, k, learn=True))
        agent.epsilon = max(eps_min, agent.epsilon * eps_decay)
    return history


def evaluate(env, agent, days, k):
    """Greedy policy, no learning, every test day once. Returns one totals dict per day."""
    return [run_episode(env, agent, date, k, learn=False) for date in days]


def summarise(rows):
    return {key: round(float(sum(r[key] for r in rows)), 2) for key in rows[0]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=2500)   # paper: N_ep = 2500
    ap.add_argument("--k", type=float, default=15.0)         # soft-penalty weight; paper's R_miss penalty is -15
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    env = DRenv(DATA, HOMES, CAP, seed=a.seed)              # β drawn per home at every reset
    train_days, test_days = split_days(env)
    agent = QAgent(len(env.actions), CAP, price_edges(env, train_days), seed=a.seed)

    print(f"{len(train_days)} training days, {len(test_days)} test days, price edges {agent.price_edges}")
    print("July before training:", summarise(evaluate(env, agent, test_days, a.k)))
    history = train(env, agent, train_days, a.episodes, a.k, seed=a.seed)
    print("first 100 episodes:", summarise(history[:100]))
    print("last 100 episodes: ", summarise(history[-100:]))
    print("July, soft penalty:", summarise(evaluate(env, agent, test_days, a.k)))


if __name__ == "__main__":
    main()
