# safe-rl-demand-response

Safe reinforcement learning for capacity-constrained incentive-based demand response, tested on real wholesale market data (NYISO Zone J / NYC).

NYU CS-GY 6613 (AI 1) final project, Fall 2026.

## Layout

```
scripts/     data download / prep
src/         environment and agents
notebooks/   exploration and plots
results/     small output CSVs and figures
data/        local only (gitignored)
```

## Setup

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/jupyter lab
```

Developed on Python 3.14.

## Data

- **NYISO Zone J prices** (public): `python3 scripts/fetch_nyiso.py 2026 7` writes hourly day-ahead + real-time LBMP to `data/nyiso/`.
- **Pecan Street Dataport** household load: academic license, **not redistributable**. Put files under `data/pecanstreet/` locally; never commit them.
