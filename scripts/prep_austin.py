"""Build the Austin hourly household + price table (replication of Abband Pashaki et al.'s setting), same columns as ithaca_hourly.csv.

Usage: .venv/bin/python scripts/prep_austin.py [--homes 661 3039 8565] [--out data/processed/austin_hourly.csv]

Reads:
  data/pecanstreet/raw/15minute_data_austin.csv   (Pecan Street Austin 2018, 15-min kW; stamps are fixed UTC-6)
  data/ercot/raw/unzipped/*RTMLZHBSPP_2018.xlsx   (ERCOT real-time load-zone prices, 15-min, $/MWh, Central prevailing time;
                                                   downloaded from ercot.com, report 13061, RTMLZHBSPP_2018.zip)

Differences from the Ithaca table:
  grid_kw   = grid + solar + solar2: household CONSUMPTION. Two of the three homes have rooftop solar, and grid alone
              is net of it; the paper's no-DR numbers (Table 6) match consumption, not net grid. (The Ithaca homes have no solar.)
  hour_et   keeps its name so DRenv reads it unchanged, but here it is local Austin time (America/Chicago).
  rt_lbmp   ERCOT LZ_AEN (Austin Energy load zone) real-time settlement point price, hourly mean of the 4 intervals.
  da_lbmp   left empty (the env doesn't use it).
Months: April-September 2018, the paper's window.
"""
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "pecanstreet" / "raw" / "15minute_data_austin.csv"
ERCOT = ROOT / "data" / "ercot" / "raw" / "unzipped"
ZONE = "LZ_AEN"
MONTHS = range(4, 10)

FLEX_GROUPS = {
    "ac_kw": ["air1", "air2", "air3", "airwindowunit1"],
    "dryer_kw": ["drye1", "dryg1"],
    "washer_kw": ["clotheswasher1", "clotheswasher_dryg1"],
    "dishwasher_kw": ["dishwasher1"],
    "ev_kw": ["car1", "car2"],
    "waterheater_kw": ["waterheater1", "waterheater2"],
}
SOLAR = ["solar", "solar2"]


def load_homes(homes):
    have = set(pd.read_csv(RAW, nrows=0).columns)
    cols = [c for c in ["dataid", "local_15min", "grid", *SOLAR, *(c for cs in FLEX_GROUPS.values() for c in cs)] if c in have]
    df = pd.read_csv(RAW, usecols=cols)
    df = df[df.dataid.isin(homes)].copy()

    df["hour_utc"] = pd.to_datetime(df.pop("local_15min"), utc=True).dt.floor("h")
    df["grid_kw"] = df.pop("grid").fillna(0) + df[[c for c in SOLAR if c in df]].fillna(0).sum(axis=1)
    for out, circuits in FLEX_GROUPS.items():
        present = [c for c in circuits if c in df]
        df[out] = df[present].fillna(0).sum(axis=1) if present else 0.0

    keep = ["grid_kw", *FLEX_GROUPS]
    g = df.groupby(["dataid", "hour_utc"])
    hourly = g[keep].mean()
    hourly["n_readings"] = g.size()
    return hourly.reset_index()


def load_prices():
    files = sorted(ERCOT.glob("*RTMLZHBSPP_2018.xlsx"))
    if not files:
        raise SystemExit(f"No ERCOT workbook in {ERCOT}")
    sheets = pd.read_excel(files[0], sheet_name=None)
    p = pd.concat(sheets.values())
    p = p[p["Settlement Point Name"] == ZONE]
    start = pd.to_datetime(p["Delivery Date"], format="%m/%d/%Y") + pd.to_timedelta(p["Delivery Hour"] - 1, unit="h")
    p = p.assign(start=start)[start.dt.month.isin(MONTHS)]      # no DST switch inside Apr-Sep, so local times are unambiguous
    hourly = p.groupby("start")["Settlement Point Price"].mean().reset_index()
    hourly["hour_utc"] = hourly.start.dt.tz_localize("America/Chicago").dt.tz_convert("UTC")
    return hourly.rename(columns={"Settlement Point Price": "rt_lbmp"})[["hour_utc", "rt_lbmp"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--homes", type=int, nargs="+", default=[661, 3039, 8565])
    ap.add_argument("--out", default=str(ROOT / "data" / "processed" / "austin_hourly.csv"))
    a = ap.parse_args()

    h = load_homes(a.homes)
    missing = set(a.homes) - set(h.dataid)
    if missing:
        raise SystemExit(f"Homes not found in Pecan Street Austin data: {sorted(missing)}")
    partial = h[h.n_readings < 4]
    h = h[h.n_readings == 4].drop(columns="n_readings")
    h["fixed_kw"] = h.grid_kw - h[list(FLEX_GROUPS)].sum(axis=1)

    df = h.merge(load_prices(), on="hour_utc", how="inner")       # inner: keeps Apr-Sep only
    df.insert(1, "hour_et", df.hour_utc.dt.tz_convert("America/Chicago").dt.strftime("%Y-%m-%d %H:%M"))
    df.insert(df.columns.get_loc("rt_lbmp"), "da_lbmp", float("nan"))
    df = df.sort_values(["dataid", "hour_utc"])

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, float_format="%.4f")
    print(f"{len(df)} rows: {df.dataid.nunique()} homes x {df.hour_utc.nunique()} hours "
          f"({df.hour_et.min()} -> {df.hour_et.max()} local)")
    print(f"dropped {len(partial)} home-hours with <4 readings")
    print(f"{ZONE} RT price, $/MWh: mean {df.rt_lbmp.mean():.1f}, max {df.rt_lbmp.max():.0f}, min {df.rt_lbmp.min():.1f}")
    print("mean kW by home:")
    print(df.groupby("dataid")[["grid_kw", *FLEX_GROUPS, "fixed_kw"]].mean().round(2).to_string())
    print(f"-> {out}")


if __name__ == "__main__":
    main()
