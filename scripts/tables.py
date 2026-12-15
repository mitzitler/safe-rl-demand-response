"""Paper tables, built only from saved results and the processed data (no training).

Usage: .venv/bin/python scripts/tables.py

Writes results/tables.md (to check by eye), results/tables.tex (booktabs, all tables) and results/tables/<label>.tex
(one file per table, for \\input in the paper):
  Table 1  the six homes: city, size, build year, solar, July mean AC and total load
  Table 2  the six runs: homes, cap and where it comes from, price scale, no-DR violations
  Table 3a/3b  fixability: violated hours / unfixable / fixable left, Austin (A1-A4) and Ithaca (I1-I2)
  Table 4  reproduction: average daily peak, mean load and PAR, base paper (Table 6) vs A1 and A3
  Table 5a/5b  kWh over the cap / violated hours / objective, Austin (A1-A4) and Ithaca (I1-I2)
  Table 6  benefit-split ratio (SP profit / household gain)
  Table A2a/A2b  SP profit / household gain / ratio behind Table 6, Austin (A1-A4) and Ithaca (I1-I2)
  Table A1 accuracy of the masks' beta estimates (results/beta_accuracy.json, from scripts/beta_accuracy.py)

Every cell is the mean over 3 seeds; Ithaca cells are also the mean over the three test months (folds).
"""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
RUNS = {  # run -> (results file, city, cap basis, price scale, what it tests)
    "A1": ("cv_results_austin.json", "Austin", "7 kW as stated", "×1", "direct reproduction"),
    "A2": ("cv_results_austin_cap8.79.json", "Austin", "75% rule, Apr–Sep", "×1", "the stated 75% rule"),
    "A3": ("cv_results_austin_px10.json", "Austin", "7 kW as stated", "×10", "incentive units"),
    "A4": ("cv_results_austin_cap8.79_px10.json", "Austin", "75% rule, Apr–Sep", "×10", "rule + units"),
    "I1": ("cv_results_ithaca.json", "Ithaca", "75% rule, July", "×1", "port to Ithaca"),
    "I2": ("cv_results_ithaca_px10.json", "Ithaca", "75% rule, July", "×10", "port + units"),
}
HOMES = {"Austin": [661, 3039, 8565], "Ithaca": [558, 1417, 5982]}
YEAR = {"Austin": 2018, "Ithaca": 2019}
METHODS = {  # results key -> label, in table order: rules first, then the learned methods
    "rule: never offer": "Never offer",
    "rule: always max": "Always max",
    "rule: max if over cap": "Max if over cap",
    "soft": "Soft penalty",
    "paper_soft": "Full penalty Φ",
    "lagrangian": "Lagrangian",
    "mask": "Action mask",
    "mask_look2": "Mask + lookahead",
}
BASE_PAPER = {"No DR": (11.89, 6.46, 1.84), "CCRL-DR": (7.60, 5.34, 1.42)}   # Abband Pashaki et al. (2026), Table 6


def load_run(run):
    """Mean over seeds, then over test months: one row per method."""
    d = json.load(open(RES / RUNS[run][0]))
    df = pd.DataFrame(d["rows"]).groupby(["method", "month"]).mean(numeric_only=True).groupby("method").mean()
    df["fixable_left"] = df.violations - df.unfixable
    df["split"] = df.sp_profit / df.eu_gain
    return df.loc[list(METHODS)], d["cap"]


def city_load(city):
    h = pd.read_csv(ROOT / "data" / "processed" / f"{city.lower()}_hourly.csv")
    return h[h.dataid.isin(HOMES[city])]


# ---------------------------------------------------------------- formatting

def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


TEX_ESC = {"|β̂ − β|": r"$|\hat\beta - \beta|$", "β̂": r"$\hat\beta$", "−": r"$-$", "÷": r"$\div$", "$": r"\$",
           "Φ": r"$\Phi$", "×": r"$\times$", "–": "--", "β": r"$\beta$", "%": r"\%", "≤": r"$\le$", "¢": r"\textcent{}"}


def tex(s):
    s = str(s)
    for k, v in TEX_ESC.items():
        s = s.replace(k, "\0" + str(list(TEX_ESC).index(k)) + "\0")   # placeholders, so "$" in one swap isn't escaped by a later one
    for i, v in enumerate(TEX_ESC.values()):
        s = s.replace(f"\0{i}\0", v)
    s = re.sub(r"(^|[\s(])-(?=\d)", r"\1$-$", s)   # minus signs, not hyphens
    return re.sub(r"(^|\s)'", r"\1`", s)   # opening quotes


def tex_table(label, caption, header, rows, groups=None):
    """groups: [(title, n_columns), ...] for a cmidrule'd header row above `header`."""
    numeric = re.compile(r"^[-−–\d.,/%() ]*$")   # numbers right-align
    cols = "l" + "".join("r" if all(numeric.match(str(r[i])) for r in rows) else "l" for i in range(1, len(header)))
    lines = [r"\begin{table}[htbp]", r"\centering", r"\small",
             r"\caption{%s}" % tex(caption), r"\label{tab:%s}" % label]
    body = [r"\begin{tabular}{%s}" % cols, r"\toprule"]
    if groups:
        cells, rules, c = [""], [], 2
        for title, n in groups:
            cells.append(r"\multicolumn{%d}{c}{%s}" % (n, tex(title)))
            rules.append(r"\cmidrule(lr){%d-%d}" % (c, c + n - 1))
            c += n
        body += [" & ".join(cells) + r" \\", " ".join(rules)]
    body += [" & ".join(tex(h) for h in header) + r" \\", r"\midrule"]
    body += [" & ".join(tex(c) for c in r) + r" \\" for r in rows]
    body += [r"\bottomrule", r"\end{tabular}"]
    # shrink to the text width only when the table is wider than it (needs \usepackage{adjustbox})
    body = [r"\begin{adjustbox}{max width=\textwidth}"] + body + [r"\end{adjustbox}"]
    return "\n".join(lines + body + [r"\end{table}"])


def n0(x):
    return f"{x:,.0f}"


def n1(x):
    return f"{x:,.1f}"


# ---------------------------------------------------------------- tables

def table1():
    meta = pd.read_csv(ROOT / "data" / "pecanstreet" / "raw" / "metadata.csv", skiprows=[1], low_memory=False)
    meta = meta.set_index(meta.dataid.astype(int))
    rows = []
    for city, homes in HOMES.items():
        h = city_load(city)
        july = h[h.hour_et.str[5:7] == "07"].groupby("dataid")[["ac_kw", "grid_kw"]].mean()
        for i in homes:
            m = meta.loc[i]
            rows.append([i, city, m.building_type.split(" 001")[0], n0(m.total_square_footage),
                         int(m.house_construction_year), "yes" if m.pv == "yes" else "no",
                         f"{july.ac_kw[i]:.2f}", f"{july.grid_kw[i]:.2f}"])
    header = ["Home", "City", "Type", "Sq ft", "Built", "Solar", "July AC (kW)", "July total (kW)"]
    cap = ("Table 1: The six Pecan Street homes. July means are hourly averages of consumption "
           "(grid plus solar in Austin; grid only in Ithaca, where none of the three homes has solar). "
           "Home 5982 has no AC circuit.")
    return "table1", cap, header, rows


def table2():
    rows = []
    for run, (_, city, basis, scale, tests) in RUNS.items():
        df, cap = load_run(run)
        never = df.loc["rule: never offer"]
        rows.append([run, city, f"{cap:.2f}", basis, scale,
                     f"{n0(never.kwh_over)} / {never.violations:.0f}", tests])
    header = ["Run", "City", "Cap (kW)", "Cap basis", "Price scale",
              "No-DR kWh over / violated h", "Tests"]
    cap = ("Table 2: The six runs. The cap basis is 75% of the homes' average daily peak of combined load over the "
           "named period. Austin trains on Apr–Jun and Aug–Sep 2018; Ithaca uses leave-one-month-out "
           "cross-validation over Jun–Aug 2019. No-DR columns are the 'never offer' rule.")
    return "table2", cap, header, rows


def per_method_table(runs, cell):
    rows = []
    for key, label in METHODS.items():
        rows.append([label] + [c for run in runs for c in cell(load_run(run)[0].loc[key])])
    return rows


def run_title(run):   # "A1 (×1, 7 kW)": run, price scale and cap
    return f"{run} ({RUNS[run][3]}, {load_run(run)[1]:g} kW)"


def ratio(r):   # benefit split as Table 6 shows it; shared with Table A2
    return "–" if r.eu_gain == 0 else f"{r.split:.2f}"


def table3(runs, label, cap):
    rows = per_method_table(runs, lambda r: [f"{r.violations:.0f} / {r.unfixable:.0f} / {r.fixable_left:.0f}"])
    return label, cap, ["Method"] + runs, rows


def table4():
    rows = [["Base paper, " + k, "July 2018 (stated)", f"{p:.2f}", f"{m:.2f}", f"{r:.2f}"]
            for k, (p, m, r) in BASE_PAPER.items()]
    h = city_load("Austin")
    L = h.groupby("hour_et").grid_kw.sum().to_frame("L")
    L["date"], L["month"] = L.index.str[:10], L.index.str[5:7]
    for label, sub in [("This paper, no DR", L), ("This paper, no DR", L[L.month == "07"])]:
        day = sub.groupby("date").L.agg(["max", "mean"])
        period = "Apr–Sep 2018" if len(day) > 31 else "July 2018"
        rows.append([label, period, f"{day['max'].mean():.2f}", f"{sub.L.mean():.2f}",
                     f"{(day['max'] / day['mean']).mean():.2f}"])
    for run in ["A1", "A3"]:
        df = load_run(run)[0]
        for key in ["mask", "soft", "paper_soft", "rule: max if over cap"]:
            r = df.loc[key]
            rows.append([f"{run}, {METHODS[key]}", "July 2018", f"{r.peak:.2f}", f"{r.mean_load:.2f}", f"{r.par:.2f}"])
    header = ["Load", "Period", "Avg daily peak (kW)", "Mean load (kW)", "PAR"]
    cap = ("Table 4: Reproduction check against Abband Pashaki et al. (2026, Table 6). Combined load of homes "
           "661, 3039 and 8565. PAR is the daily peak divided by the daily mean, averaged over days.")
    return "table4", cap, header, rows


def table5(runs, label, title):
    rows = per_method_table(runs, lambda r: [n1(r.kwh_over), f"{r.violations:.1f}", n0(r.reward)])
    header = ["Method"] + ["kWh over", "Violated h", "Objective"] * len(runs)
    groups = [(run_title(run), 3) for run in runs]
    cap = (f"{title}, kWh over the cap, violated hours and objective (SP profit + household gain, ¢; "
           "at ×10, in scaled ¢) per test month.")
    return label, cap, header, rows, groups


def table6():
    runs = list(RUNS)
    rows = per_method_table(runs, lambda r: [ratio(r)])
    header = ["Method"] + runs
    cap = ("Table 6: Benefit-split ratio, SP profit ÷ household gain (0.41 = the SP keeps 41¢ per $1 of household "
           "gain; negative = the SP loses money). 'Never offer' has no gain to split. Tables A2a and A2b give the SP profit and "
           "household gain behind each ratio.")
    return "table6", cap, header, rows


def tableA2(runs, label, cap):
    rows = per_method_table(runs, lambda r: [f"{n0(r.sp_profit)} / {n0(r.eu_gain)} / {ratio(r)}"])
    return label, cap, ["Method"] + [run_title(run) for run in runs], rows


def tableA1():
    acc = json.load(open(RES / "beta_accuracy.json"))
    names = {"A3 mask": "A3, action mask", "A3 mask_look2": "A3, mask + lookahead",
             "I2 mask": "I2, action mask", "I2 mask_look2": "I2, mask + lookahead"}
    rows = [[names[k], v["home_days_with_estimate"], f"{v['beta_abs_err_median']:.2f} ({v['beta_abs_err_mean']:.2f})",
             f"{v['share_within_0.5']:.0%} / {v['share_within_1.0']:.0%}",
             f"{v['hourly_cut_prediction_exact'] * 100:.1f}", f"{v['hourly_predictions']:,}",
             f"{v['mean_abs_cut_err_kwh']:.3f}"] for k, v in acc.items()]
    header = ["Run, method", "Home-days", "|β̂ − β| med. (mean)", "Within 0.5 / 1.0",
              "Cut exact (%)", "Hours", "Cut error (kWh)"]   # Hours: hourly cut predictions checked
    cap = ("Table A1: Accuracy of the masks' β estimates on the test month, 3 seeds. A home-day is estimated once the "
           "home has cut AC in response to an offer. The prior β̂ = 3.5 alone has a median error of about 1.35.")
    return "tableA1", cap, header.copy(), rows


def main():
    tables = [table1(), table2(),
              table3(["A1", "A2", "A3", "A4"], "table3a",
                     "Table 3a: Austin (A1–A4): violated hours / unfixable hours (infeasible + unreachable) / fixable "
                     "hours left, per test month. At ×1 (A1, A2) almost every violated hour is unfixable, so every "
                     "method nearly ties."),
              table3(["I1", "I2"], "table3b",
                     "Table 3b: Ithaca (I1–I2): violated hours / unfixable hours (infeasible + unreachable) / fixable "
                     "hours left, mean per test month over the three folds. At ×1 (I1) almost every violated hour "
                     "is unfixable."),
              table4(),
              table5(["A1", "A2", "A3", "A4"], "table5a", "Table 5a: Austin (A1–A4)"),
              table5(["I1", "I2"], "table5b", "Table 5b: Ithaca (I1–I2)"),
              table6(),
              tableA2(["A1", "A2", "A3", "A4"], "tableA2a",
                      "Table A2a: Austin (A1–A4): SP profit / household gain / benefit-split ratio (SP profit ÷ "
                      "household gain) per test month, in ¢ (at ×10, scaled ¢). The ratio column repeats Table 6; "
                      "the objective in Table 5a is SP profit + household gain."),
              tableA2(["I1", "I2"], "tableA2b",
                      "Table A2b: Ithaca (I1–I2): SP profit / household gain / benefit-split ratio, mean per test "
                      "month over the three folds, in ¢ (at ×10, scaled ¢). The ratio column repeats Table 6; the "
                      "objective in Table 5b is SP profit + household gain."),
              tableA1()]
    md, tx = [], []
    (RES / "tables").mkdir(exist_ok=True)
    for t in tables:
        label, cap, header, rows, *groups = t
        groups = groups[0] if groups else None
        md_header = header
        if groups:   # markdown has no spanning headers: prefix each column with its group
            owners = [g for g, n in groups for _ in range(n)]
            md_header = [header[0]] + [f"{g}: {h}" for g, h in zip(owners, header[1:])]
        md += [f"**{cap}**", "", md_table(md_header, rows), ""]
        tx += [tex_table(label, cap.split(": ", 1)[1], header, rows, groups), ""]
        (RES / "tables" / f"{label}.tex").write_text(tx[-2] + "\n")   # one file per table, for \\input in the paper
    (RES / "tables.md").write_text("\n".join(md))
    (RES / "tables.tex").write_text("\n".join(tx))
    print("\n".join(md))
    print(f"-> {RES / 'tables.md'}, {RES / 'tables.tex'}")


if __name__ == "__main__":
    main()
