"""How accurate are the mask's beta estimates? Trains each mask like scripts/cv.py, then on every test day
records (1) end-of-day |beta_hat - beta| per home with AC and at least one informative offer, and
(2) for every hour with an offer and AC load, whether the cut predicted from beta_hat (before that hour's update)
equals the cut the home actually made."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np

REPO = Path("/Users/mitzi/Documents/school_repos/nyu-fall2026/ai1/project/safe-rl-demand-response")
sys.path.insert(0, str(REPO / "src")); sys.path.insert(0, str(REPO / "scripts"))
import cv, train as T
from agents import QAgent
from safety import SoftPenalty

RUNS = {"A3": ("austin", 7.0, 10.0), "I2": ("ithaca", 5.03, 10.0)}

def job(args):
    run, method, test_month, seed = args
    city, cap, scale = RUNS[run]
    cv.CITIES[city]["cap"], cv.PRICE_SCALE = cap, scale
    env = cv.make_env(city, seed)
    env.caps = None
    train_days, test_days = cv.days_for(env, test_month)
    agent = QAgent(len(env.actions), env.cap, T.price_edges(env, train_days), seed=seed)
    coach = cv.make_coach(method, 15.0)
    T.evaluate(env, agent, test_days, SoftPenalty(15.0))
    T.train(env, agent, train_days, 2500, coach, seed=seed)

    hits, n_pred, cut_err = 0, 0, []
    orig = coach.shape
    def shape(reward, cost, info):
        nonlocal hits, n_pred
        for i, (e, lam, cut) in enumerate(zip(info["ac_kwh"], info["incentives"], info["ac_cuts"])):
            if e > 0 and lam > 0:
                idx = int(np.argmin(np.abs(coach.GRID - coach.betas[i])))
                pred = coach._cut_for_each_beta(e, lam)[idx]
                hits += abs(pred - cut) < 1e-9; n_pred += 1
                cut_err.append(abs(pred - cut))
        return orig(reward, cost, info)
    coach.shape = shape

    errs, informed, total = [], 0, 0
    for date in test_days:
        T.run_episode(env, agent, date, coach, learn=False)
        for i in range(len(env.homes)):
            total += 1
            if coach.errors and coach.errors[i].any():          # at least one informative observation today
                informed += 1
                errs.append(abs(coach.betas[i] - env.betas[i]))
    return run, method, errs, informed, total, hits, n_pred, cut_err

if __name__ == "__main__":
    jobs = [(r, m, f, s) for r, (city, _, _) in RUNS.items() for m in ("mask", "mask_look2")
            for f in cv.CITIES[city]["folds"] for s in (0, 1, 2)]
    agg = {}
    with ProcessPoolExecutor() as ex:
        for run, method, errs, informed, total, hits, n_pred, cut_err in ex.map(job, jobs):
            a = agg.setdefault((run, method), {"errs": [], "informed": 0, "total": 0, "hits": 0, "n": 0, "cut_err": []})
            a["errs"] += errs; a["informed"] += informed; a["total"] += total; a["hits"] += hits; a["n"] += n_pred; a["cut_err"] += cut_err
    out = {}
    for (run, method), a in agg.items():
        e = np.array(a["errs"])
        out[f"{run} {method}"] = {
            "home_days_with_estimate": f'{a["informed"]}/{a["total"]}',
            "beta_abs_err_median": round(float(np.median(e)), 2), "beta_abs_err_mean": round(float(e.mean()), 2),
            "share_within_0.5": round(float((e <= 0.5).mean()), 2), "share_within_1.0": round(float((e <= 1.0).mean()), 2),
            "hourly_cut_prediction_exact": round(a["hits"] / a["n"], 3), "hourly_predictions": a["n"],
            "mean_abs_cut_err_kwh": round(float(np.mean(a["cut_err"])), 3)}
    print(json.dumps(out, indent=1))
    Path(__file__).with_name("beta_accuracy.json").write_text(json.dumps(out, indent=1))
