import itertools
import pandas as pd
from households import respond_hour

class DRenv:
    def __init__(self, data_path, homes, cap_kw, betas, levels=(0, 0.25, 0.5, 0.75, 0.95), rho=0.5):
        self.homes, self.cap, self.betas, self.rho = homes, cap_kw, betas, rho
        self.actions = list(itertools.product(levels, repeat=len(homes)))

        df = pd.read_csv(data_path)
        df = df[df.dataid.isin(homes)]
        df["date"] = df.hour_et.str[:10]

        # build self.days
        self.days = {}
        for date, day in df.groupby("date"):
            if len(day) == 24 * len(homes):
                self.days[date] = day

    def reset(self, date):
        self.today = self.days[date]
        self.h = 0
        return self._state()
    
    def _rows(self):
        return self.today[self.today.hour_et.str[11:13].astype(int) == self.h].set_index("dataid").loc[self.homes]
    
    def _state(self):
        # what the agent sees BEFORE acting: hour, total load before DR, price ($/kWh)\
        rows = self._rows()
        hour = self.h
        price = rows.rt_lbmp.iloc[0] / 1000
        total_load = sum(rows.grid_kw)
        return hour, total_load, price
    
    def step(self, action):
        rows = self._rows()
        price = rows.rt_lbmp.iloc[0] / 1000
        incentives = [lvl * price for lvl in self.actions[action]]

        reductions, dissats, load_after = respond_hour(list(rows.ac_kw), list(rows.grid_kw), incentives, self.betas)
        
        reward = 0.0
        for lam, dE, c in zip(incentives, reductions, dissats):
            # eq 11 in Abband Pashaki et al
            r = (price - lam)*dE + self.rho*lam*dE - (1 - self.rho)*c
            reward += r
        
        cost = max(0, load_after - self.cap)
        self.h += 1
        done = self.h == 24
        next_state = None if done else self._state()
        info = {"load_after": load_after, "violated": cost > 0}
        
        return next_state, reward, cost, done, info
        
