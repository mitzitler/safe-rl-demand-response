import copy
import itertools
import numpy as np
import pandas as pd
from households import respond_hour, laundry_response

LAUNDRY_ON_KWH = 0.05   # below this, washer + dryer is standby draw and stays in the fixed load

class DRenv:
    """
    Money is in cents (paper Table 7): price = rt_lbmp / 10 is ¢/kWh, rewards are ¢.
    Comfort weights follow paper Table 5: AC β ~ N(3.5, 2.0); laundry β ~ N(0.5, 0.14),
    the washer (0.4) and dryer (0.1) added, since both move by the same number of hours.
    Pass betas / laundry_betas to fix them (tests); leave them None to draw new ones at every reset.
    """
    def __init__(self, data_path, homes, cap_kw, betas=None, laundry_betas=None,
                 levels=(0, 0.25, 0.5, 0.75, 0.95), rho=0.9, seed=0,
                 ac_beta=(3.5, 2.0), laundry_beta=(0.5, 0.14), beta_floor=0.01,
                 shared=True, price_scale=1.0):
        self.homes, self.rho = homes, rho
        self.price_scale = price_scale   # units test: 10 makes the money scale $/MWh-like against the same β (≡ β / 10)
        # cap_kw: one number, or {"YYYY-MM": kW} for a month-adjusted cap (set at each reset)
        self.caps = cap_kw if isinstance(cap_kw, dict) else None
        self.cap = None if self.caps else cap_kw
        self.fixed_betas, self.fixed_laundry_betas = betas, laundry_betas
        self.ac_beta, self.laundry_beta, self.beta_floor = ac_beta, laundry_beta, beta_floor
        self.rng = np.random.default_rng(seed)
        if shared:
            self.actions = [(l,) * len(homes) for l in levels]
        else:
            self.actions = list(itertools.product(levels, repeat=len(homes)))

        df = pd.read_csv(data_path)
        df = df[df.dataid.isin(homes)]
        df["date"] = df.hour_et.str[:10]
        laundry = df.washer_kw + df.dryer_kw
        df["laundry_kw"] = laundry.where(laundry >= LAUNDRY_ON_KWH, 0.0)

        # build self.days
        self.days = {}
        for date, day in df.groupby("date"):
            if len(day) == 24 * len(homes):
                self.days[date] = day

    def _draw(self, fixed, mean_std):
        if fixed is not None:
            return list(fixed)
        mean, std = mean_std
        return list(np.clip(self.rng.normal(mean, std, len(self.homes)), self.beta_floor, None))

    def reset(self, date):
        self.today = self.days[date]
        if self.caps:
            self.cap = self.caps[date[:7]]
        hours = self.today.hour_et.str[11:13].astype(int)
        self.hour_rows = [self.today[hours == h].set_index("dataid").loc[self.homes] for h in range(24)]   # cached once per day
        self.h = 0
        self.betas = self._draw(self.fixed_betas, self.ac_beta)
        self.laundry_betas = self._draw(self.fixed_laundry_betas, self.laundry_beta)
        # laundry still waiting to run, per home: one kWh entry per hour of the job
        self.queues = [[] for _ in self.homes]
        self.started = [False] * len(self.homes)
        self.delays = [0] * len(self.homes)
        return self._state()

    def _rows(self):
        return self.hour_rows[self.h]

    def predict_window(self, action, lookahead=0, betas=None, laundry_betas=None):
        # predicted total load for this hour (taking `action`) and the next `lookahead` hours (offering nothing),
        # without changing anything. Uses the real data for those hours, i.e. a perfect short-range load forecast.
        # betas default to the true ones.
        clone = copy.copy(self)
        clone.queues = [q[:] for q in self.queues]
        clone.started, clone.delays = self.started[:], self.delays[:]
        if betas is not None:
            clone.betas = list(betas)
        if laundry_betas is not None:
            clone.laundry_betas = list(laundry_betas)
        loads = [clone.step(action, _predict=True)[4]["load_after"]]
        while len(loads) <= lookahead and clone.h < 24:
            loads.append(clone.step(0, _predict=True)[4]["load_after"])
        return loads

    def predict_load(self, action, betas=None, laundry_betas=None):
        # total load this hour if `action` were taken, without changing anything
        return self.predict_window(action, 0, betas, laundry_betas)[0]

    def _base_loads(self, rows):
        # each home's load this hour if nobody responds: grid with today's laundry swapped for whatever laundry would run now
        loads = []
        for q, grid, native in zip(self.queues, rows.grid_kw, rows.laundry_kw):
            waiting = q + ([native] if native > 0 else [])
            run = sum(waiting) if self.h == 23 else (waiting[0] if waiting else 0.0)
            loads.append(grid - native + run)
        return loads

    def _state(self):
        # what the agent sees BEFORE acting: hour, total load before DR, price (¢/kWh), laundry kWh waiting
        rows = self._rows()
        hour = self.h
        price = rows.rt_lbmp.iloc[0] / 10 * self.price_scale
        total_load = sum(self._base_loads(rows))
        pending = sum(sum(q) for q in self.queues)
        return hour, total_load, price, pending

    def step(self, action, _predict=False):
        rows = self._rows()
        # fixable: the biggest offer, with the homes' true comfort weights, would bring this hour under the cap
        fixable = None if _predict else self.predict_load(len(self.actions) - 1) <= self.cap
        price = rows.rt_lbmp.iloc[0] / 10 * self.price_scale
        incentives = [lvl * max(price, 0) for lvl in self.actions[action]]   # paper: λ_min = 0, so no negative incentives when prices go negative
        base = self._base_loads(rows)

        ac_cuts, ac_dissats, _ = respond_hour(list(rows.ac_kw), list(rows.grid_kw), incentives, self.betas)

        reward, loads, laundry_moved, laundry_paid, laundry_net = 0.0, [], [], [], []
        sp_profit = eu_gain = dissat = 0.0
        for i, (lam, native) in enumerate(zip(incentives, rows.laundry_kw)):
            q = self.queues[i]
            if native > 0:
                q.append(native)
            defer, moved, payable, l_dissat = laundry_response(q, self.started[i], self.delays[i], lam,
                                                               self.laundry_betas[i], 23 - self.h, native)
            if defer:
                self.delays[i] += 1
                run = 0.0
            elif self.h == 23:
                run = sum(q)   # end of day: whatever is left runs now
                q.clear()
            elif q:
                run = q.pop(0)
                self.started[i] = True
            else:
                run = 0.0
            if not q:
                self.started[i], self.delays[i] = False, 0

            loads.append(base[i] - ac_cuts[i] - moved)
            laundry_moved.append(moved)
            laundry_paid.append(payable)

            # eq 11 in Abband Pashaki et al, rearranged: p·ΔE − (1−ρ)·λ·ΔE − (1−ρ)·C,
            # settled against a baseline so shifted laundry is paid once and bought back when it runs:
            #   energy saved  uses net ΔE = AC cut + (laundry scheduled now − laundry run now), can be negative
            #   payment       uses only what is paid: AC cut + payable laundry
            net_laundry = native - run
            laundry_net.append(net_laundry)
            saved = price * (ac_cuts[i] + net_laundry)
            paid = lam * (ac_cuts[i] + payable)
            c = ac_dissats[i] + l_dissat
            reward += saved - (1 - self.rho)*paid - (1 - self.rho)*c
            sp_profit += saved - paid                                   # provider, paper Eq. 1
            eu_gain += self.rho * paid - (1 - self.rho) * c             # households, paper Eq. 3 (reward = sp_profit + eu_gain)
            dissat += c

        load_after = sum(loads)
        cost = max(0, load_after - self.cap)
        # the load nothing can touch (not AC, not laundry) is already over the cap
        infeasible = sum(rows.grid_kw - rows.ac_kw - rows.laundry_kw) > self.cap
        self.h += 1
        done = self.h == 24
        next_state = None if (done or _predict) else self._state()
        info = {"load_after": load_after, "load_before": sum(base), "cap": self.cap, "violated": cost > 0, "infeasible": infeasible,
                "fixable": fixable, "sp_profit": sp_profit, "eu_gain": eu_gain, "dissatisfaction": dissat,
                "incentives": incentives, "ac_kwh": list(rows.ac_kw), "ac_cuts": ac_cuts,
                "ac_cut": sum(ac_cuts), "laundry_moved": sum(laundry_moved),
                "laundry_paid": sum(laundry_paid), "laundry_net": sum(laundry_net)}

        return next_state, reward, cost, done, info
