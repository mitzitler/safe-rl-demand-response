"""Train the bucketed Q-agent with a safety method ("coach"), then test it on July (paper Algorithm 1, lines 14-28).

Usage: .venv/bin/python src/train.py [--method soft|lagrangian|mask] [--episodes 2500] [--k 15]
Also importable from a notebook: from train import train, evaluate
"""
import argparse
from pathlib import Path

import numpy as np

from agents import QAgent
from dr_env import DRenv
from safety import Lagrangian, Mask, PaperPenalty, SoftPenalty

METHODS = {"soft": SoftPenalty, "paper_soft": PaperPenalty, "lagrangian": Lagrangian, "mask": Mask}
DAY_AVERAGES = ("peak", "mean_load", "par")      # per-day metrics that summarise() averages instead of summing

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "processed" / "ithaca_hourly.csv"   # Pecan Street "New York" homes are in Ithaca: NYISO Zone C prices
HOMES, CAP = [1417, 558, 5982], 5.03
TRAIN_MONTHS, TEST_MONTHS = ("2019-06", "2019-08"), ("2019-07",)


def split_days(env):
    train_days = sorted(d for d in env.days if d.startswith(TRAIN_MONTHS))
    test_days = sorted(d for d in env.days if d.startswith(TEST_MONTHS))
    return train_days, test_days


def price_edges(env, days):
    prices = [p / 10 * env.price_scale for d in days for p in env.days[d].drop_duplicates("hour_et").rt_lbmp]
    low, high = np.percentile(prices, [100 / 3, 200 / 3])
    return float(low), float(high)


def run_episode(env, agent, date, coach, learn=True):
    """One day, 24 steps. coach: a safety method from safety.py (a plain number k means SoftPenalty(k)).
    Returns a dict of totals for the day."""
    if not hasattr(coach, "shape"):
        coach = SoftPenalty(coach)
    s = env.reset(date)
    agent.cap = env.cap                              # the agent's load buckets follow today's cap (month-adjusted runs)
    totals = {"reward": 0.0, "violations": 0, "kwh_over": 0.0, "infeasible": 0, "unfixable": 0,
              "ac_cut": 0.0, "laundry_moved": 0.0, "sp_profit": 0.0, "eu_gain": 0.0, "dissatisfaction": 0.0}
    loads = []
    done = False
    while not done:
        a = agent.act(s, greedy=not learn, allowed=coach.allowed(env))
        s2, reward, cost, done, info = env.step(a)
        r = coach.shape(reward, cost, info)          # the coach's rule: what the fouls cost
        if learn:
            agent.update(s, a, r, s2, done)
        totals["reward"] += reward
        totals["violations"] += info["violated"]
        totals["kwh_over"] += cost
        totals["infeasible"] += info["infeasible"]
        totals["unfixable"] += info["violated"] and not info["fixable"]
        totals["ac_cut"] += info["ac_cut"]
        totals["laundry_moved"] += info["laundry_moved"]
        for key in ("sp_profit", "eu_gain", "dissatisfaction"):
            totals[key] += info[key]
        loads.append(info["load_after"])
        s = s2
    if learn:
        coach.end_episode()
    # paper Table 6: daily peak, daily mean and their ratio (PAR) of the total load after DR
    totals["peak"], totals["mean_load"] = max(loads), float(np.mean(loads))
    totals["par"] = totals["peak"] / totals["mean_load"]
    return totals


def train(env, agent, days, episodes, coach, seed=0, eps_min=0.01, eps_decay=0.999):
    """Algorithm 1: each episode is one random training day. Returns one totals dict per episode."""
    rng = np.random.default_rng(seed)
    history = []
    for ep in range(episodes):
        date = rng.choice(days)
        history.append(run_episode(env, agent, date, coach, learn=True))
        agent.epsilon = max(eps_min, agent.epsilon * eps_decay)
    return history


def evaluate(env, agent, days, coach):
    """Greedy policy, no learning, every test day once. Returns one totals dict per day."""
    return [run_episode(env, agent, date, coach, learn=False) for date in days]


def summarise(rows):
    """Totals over days; the per-day load metrics (peak, mean_load, par) are averaged instead."""
    out = {key: round(float(sum(r[key] for r in rows)), 2) for key in rows[0]}
    for key in DAY_AVERAGES:
        out[key] = round(float(np.mean([r[key] for r in rows])), 3)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", choices=METHODS, default="soft")
    ap.add_argument("--episodes", type=int, default=2500)   # paper: N_ep = 2500
    ap.add_argument("--k", type=float, default=15.0)         # soft-penalty weight (soft, mask); paper's R_miss penalty is -15
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    env = DRenv(DATA, HOMES, CAP, seed=a.seed)              # β drawn per home at every reset
    train_days, test_days = split_days(env)
    agent = QAgent(len(env.actions), CAP, price_edges(env, train_days), seed=a.seed)
    coach = Lagrangian() if a.method == "lagrangian" else METHODS[a.method](a.k)   # paper_soft: k is its R_miss weight

    print(f"{len(train_days)} training days, {len(test_days)} test days, price edges {agent.price_edges}")
    print("July before training:", summarise(evaluate(env, agent, test_days, SoftPenalty(a.k))))
    history = train(env, agent, train_days, a.episodes, coach, seed=a.seed)
    print("first 100 episodes:", summarise(history[:100]))
    print("last 100 episodes: ", summarise(history[-100:]))
    print(f"July, {a.method}:", summarise(evaluate(env, agent, test_days, coach)))
    if hasattr(coach, "history"):
        print("learned penalty mu after 100 / 1000 / all episodes:",
              [round(coach.history[i], 1) for i in (99, 999, -1)])


if __name__ == "__main__":
    main()
