"""Safety methods ("coaches"): how much the agent should care about going over the cap.

The env reports reward (profit) and cost (kW over the cap) separately, like a referee reporting the score
and the fouls. A coach decides what the fouls cost. Each coach has the same three methods:
  shape(reward, cost, info) -> the number the agent learns from
  allowed(env)              -> which actions the agent may pick this hour (None = all)
  end_episode()             -> called once after each training day
"""
import numpy as np


class SoftPenalty:
    """Fixed price per kW over the cap (the paper's soft penalty, its -15·R_miss term)."""
    name = "soft"

    def __init__(self, k=15.0):
        self.k = k

    def shape(self, reward, cost, info):
        return reward - self.k * cost

    def allowed(self, env):
        return None

    def end_episode(self):
        pass


class PaperPenalty(SoftPenalty):
    """The paper's full reward shaping term Φ (Abband Pashaki et al. §3.3), all four parts:
      no reduction needed (load before DR <= cap):  +5 if no incentive is offered, else -5 · Σλ
      reduction needed:                              -15 · R_miss (doubled if no incentive is offered) - 0.5 · R_over
    R_miss = kW still over the cap after DR; R_over = reduction beyond what was needed. λ in ¢/kWh, as in the env."""
    name = "paper_soft"

    def __init__(self, k=15.0, bonus=5.0, idle_rate=5.0, over_rate=0.5):
        super().__init__(k)
        self.bonus, self.idle_rate, self.over_rate = bonus, idle_rate, over_rate

    def shape(self, reward, cost, info):
        need = max(0.0, info["load_before"] - info["cap"])          # the reduction this hour required
        offered = sum(info["incentives"])
        if need == 0:
            phi = self.bonus if offered == 0 else -self.idle_rate * offered
        else:
            reduced = info["load_before"] - info["load_after"]
            miss, over = cost, max(0.0, reduced - need)
            phi = -self.k * miss * (2 if offered == 0 else 1) - self.over_rate * over
        return reward + phi


class Lagrangian(SoftPenalty):
    """The price per kW over the cap is learned instead of fixed (a constrained-MDP method).
    After each training day: mu goes up if the day had avoidable violations above the budget, down if below.
    Only fixable hours count (info["fixable"]: the biggest offer would have worked), because fining
    fouls nobody could avoid just drives mu to its ceiling (project_notes, Lagrangian first try).
    Note: "fixable" uses the env's true comfort weights, so this coach gets a little inside information."""
    name = "lagrangian"

    def __init__(self, mu=15.0, lr=1.0, budget=0.0, mu_max=200.0):
        self.mu, self.lr, self.budget, self.mu_max = mu, lr, budget, mu_max
        self.day_cost = 0.0
        self.history = []

    def shape(self, reward, cost, info):
        if info["fixable"]:
            self.day_cost += cost
        return reward - self.mu * cost

    def end_episode(self):
        self.mu = min(self.mu_max, max(0.0, self.mu + self.lr * (self.day_cost - self.budget)))
        self.history.append(self.mu)
        self.day_cost = 0.0


class Mask(SoftPenalty):
    """Only allow the offers predicted to be the safest (a safety shield). Each offer is scored by the predicted
    kWh over the cap this hour plus the next `lookahead` hours (assuming no offers then, so rebound from pushed
    laundry shows up); offers within a small tolerance of the best score are allowed. With lookahead=0 this is
    "allow offers that keep this hour under the cap; if none does, allow the one that gets closest".
    Predictions need the homes' comfort weights, which the coach doesn't know. It starts each day at the
    paper's mean (AC 3.5, laundry 0.5) and re-estimates each home's AC weight from how that home actually
    responded to today's offers (revealed preference: the weight on a grid that best reproduces the cuts seen).
    Keeps the soft penalty in the reward, so the only difference from SoftPenalty is the mask."""
    name = "mask"
    GRID = np.round(np.arange(0.1, 12.01, 0.1), 2)

    def __init__(self, k=15.0, prior_ac=3.5, prior_laundry=0.5, lookahead=0, tol=1e-6):
        super().__init__(k)
        self.lookahead, self.tol = lookahead, tol
        if lookahead:
            self.name = f"mask_look{lookahead}"
        self.prior_ac, self.prior_laundry = prior_ac, prior_laundry
        self.errors, self.betas = [], []

    def _cut_for_each_beta(self, e, lam, m=4):
        # ac_response for every weight on the grid at once: the cut each weight would have chosen
        cuts = np.arange(m + 1) / m * e                             # kWh cut at each level
        net = lam * cuts - self.GRID[:, None] * cuts ** 2           # rows: weights, columns: levels
        return cuts[np.argmax(net, axis=1)]                         # first best level, like ac_response

    def _learn(self, i, e, lam, cut):
        # add one observation to home i's running error for every weight, then pick the best-fitting weight
        if e <= 0 or lam <= 0:
            return                                                  # no offer or no AC: says nothing about the weight
        self.errors[i] += (self._cut_for_each_beta(e, lam) - cut) ** 2
        best = self.errors[i].min()
        ties = self.GRID[self.errors[i] <= best + 1e-12]
        self.betas[i] = float(ties[np.argmin(np.abs(ties - self.prior_ac))])   # among equal fits, stay near the prior

    def allowed(self, env):
        if env.h == 0:                                              # a new day: new homes, start from the prior
            self.errors = [np.zeros(len(self.GRID)) for _ in env.homes]
            self.betas = [self.prior_ac] * len(env.homes)
        betas = self.betas
        laundry = [self.prior_laundry] * len(env.homes)
        over = [sum(max(0.0, load - env.cap) for load in env.predict_window(a, self.lookahead, betas, laundry))
                for a in range(len(env.actions))]
        best = min(over)
        return [a for a, o in enumerate(over) if o <= best + self.tol]

    def shape(self, reward, cost, info):
        for i, (e, lam, cut) in enumerate(zip(info["ac_kwh"], info["incentives"], info["ac_cuts"])):
            self._learn(i, e, lam, cut)
        return super().shape(reward, cost, info)

