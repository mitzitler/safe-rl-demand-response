# safe-rl-demand-response

Safe reinforcement learning for capacity-constrained incentive-based demand response. Reproduces the setup of Abband Pashaki et al. (2026) in Austin, TX (Pecan Street homes, ERCOT LZ_AEN prices, 2018), ports it to Ithaca, NY (NYISO Zone C, 2019), and compares five safety methods (soft penalty, the paper's full penalty Φ, a Lagrangian, an action mask, a mask with a 2-hour lookahead) and three rule baselines on one tabular Q-learner.

NYU CS-GY 6613 (AI 1) final project, Fall 2026.

## Layout

```
src/         environment (dr_env), household responses, Q-learner, safety methods, training loop
scripts/     data prep, cross-validation runs, figures, tables, beta-accuracy check
notebooks/   exploration
results/     per-seed results (JSON), paper tables (md + tex), figures
data/        local only (gitignored)
```

## Setup

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Developed on Python 3.14.

## Reproducing the paper

| Run | Command |
|---|---|
| A1 Austin, 7 kW, ×1 | `.venv/bin/python scripts/cv.py --city austin --out results/cv_results_austin.json` |
| A2 Austin, 8.79 kW, ×1 | `… --city austin --cap 8.79` |
| A3 Austin, 7 kW, ×10 | `… --city austin --price-scale 10` |
| A4 Austin, 8.79 kW, ×10 | `… --city austin --cap 8.79 --price-scale 10` |
| I1 Ithaca, 5.03 kW, ×1 | `… --city ithaca` |
| I2 Ithaca, 5.03 kW, ×10 | `… --city ithaca --price-scale 10` |

Then:

- `scripts/tables.py` builds every paper table from the saved results (no retraining) → `results/tables.md`, `results/tables.tex`, one file per table in `results/tables/`
- `scripts/figures.py` → `results/figures/`
- `scripts/fig_par_days.py` (paper Figure 2, highest- vs lowest-PAR July day) and `scripts/fig_frontier.py` (paper Figure 3, safety–value frontier for A3 and I2) → `results/figures/`

Figures that plot hourly household load (`fig_par_days.png`, `fig3_day.png`) are not committed, because they show Pecan Street data; run the scripts locally with data access to regenerate them.
- `scripts/beta_accuracy.py` → `results/beta_accuracy.json` (accuracy of the masks' β estimates)

## Data

- **Pecan Street Dataport** household load (Austin 2018; New York 2019): academic license, **not redistributable**. Put files under `data/pecanstreet/raw/` locally and run `scripts/prep_austin.py` / `scripts/prep_pecanstreet.py`. Never commit them.
- **ERCOT** RTM load zone prices, 2018 (report 13061): `data/ercot/raw/`.
- **NYISO** real-time LBMP, Zone C (CENTRL): `scripts/fetch_nyiso.py`.
- **NOAA GHCN-Daily**, Ithaca Cornell University (USC00304174), for cooling degree days: `scripts/cdd_table.py`.
