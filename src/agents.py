import numpy as np

class QAgent:
    """
    Tabular Q-learning on a bucketed state (see project_notes "Phase 2 design decision").
    state from DRenv: (hour, total_load_kw, price_c_per_kwh, laundry_waiting_kwh)
    """
    def __init__(self, n_actions, cap_kw, price_edges, near=0.9,
                alpha=0.1, gamma=0.99, epsilon=0.1, seed=0):
        self.n_actions = n_actions
        self.cap, self.near = cap_kw, near
        self.price_edges = price_edges
        self.alpha, self.gamma, self.epsilon = alpha, gamma, epsilon
        self.rng = np.random.default_rng(seed)
        self.Q = {}                             # bucket tuple -> array of n_actions values, made on first visit

    def bucket(self, state):
        hour, load, price, waiting = state
        low, high = self.price_edges
        load_b = 0 if load < self.near * self.cap else 1 if load <= self.cap else 2
        price_b = 0 if price < low else 1 if price <= high else 2
        wait_b = 0 if waiting == 0 else 1
        return (hour, load_b, price_b, wait_b)

    def q(self, b):
        # the row of Q-values for bucket b; a new bucket starts at all zeros
        if b not in self.Q:
            self.Q[b] = np.zeros(self.n_actions)
        return self.Q[b]

    def act(self, state, greedy=False):
        if not greedy and self.rng.random() < self.epsilon: # not greedy
            return int(self.rng.integers(self.n_actions))
        this_row = self.q(self.bucket(state)) # greedy
        return int(np.argmax(this_row))

    def update(self, s, a, r, s2, done):
        # get row
        this_row = self.q(self.bucket(s))
        if done:
            target = r
        else:
            max_s2 = self.q(self.bucket(s2)).max()
            target = r + self.gamma * max_s2
        this_row[a] += self.alpha * (target - this_row[a])
