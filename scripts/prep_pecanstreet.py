"""Build the hourly household + price table the environment reads.

Usage: .venv/bin/python scripts/prep_pecanstreet.py [--homes 1417 558 5982] [--zone CENTRL] [--out data/processed/ithaca_hourly.csv]

The Pecan Street "New York" homes are all in the Ithaca area (metadata.csv), i.e. NYISO Zone C (CENTRL), which is the
default. --zone N.Y.C. rebuilds the earlier table with NYC Zone J prices (data/processed/ny_hourly.csv).

Reads:
  data/pecanstreet/raw/15minute_data_newyork.sqlite3   (Pecan Street NY, 15-min kW; stamps are true UTC-5)
  data/nyiso/nyiso_<zone>_hourly_YYYYMM.csv            (from scripts/fetch_nyiso.py --zone; hour-beginning ET)

Writes one row per (home, hour), joined on UTC:
  hour_utc, hour_et, dataid,
  grid_kw                          whole-home draw from the grid (= kWh in that hour)
  ac_kw, dryer_kw, washer_kw,      metered flexible loads, circuits summed by type
  dishwasher_kw, ev_kw, waterheater_kw
  fixed_kw                         grid_kw minus the flexible loads above
  da_lbmp, rt_lbmp                 NYISO zonal day-ahead / real-time price, $/MWh
"""
import argparse
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "pecanstreet" / "raw" / "15minute_data_newyork.sqlite3"
NYISO = ROOT / "data" / "nyiso"

# Load type -> Pecan Street circuits that make it up
FLEX_GROUPS = {
    "ac_kw": ["air1", "air2", "air3", "airwindowunit1"],
    "dryer_kw": ["drye1", "dryg1"],
    "washer_kw": ["clotheswasher1", "clotheswasher_dryg1"],
    "dishwasher_kw": ["dishwasher1"],
    "ev_kw": ["car1", "car2"],
    "waterheater_kw": ["waterheater1", "waterheater2"],
}


def load_homes(homes):
    cols = ["dataid", "local_15min", "grid"] + [c for cs in FLEX_GROUPS.values() for c in cs]
    con = sqlite3.connect(RAW)
    have = set(pd.read_sql('SELECT * FROM "15minute_data_newyork" LIMIT 1', con).columns)
    cols = [c for c in cols if c in have]
    marks = ",".join("?" * len(homes))
    df = pd.read_sql(f'SELECT {", ".join(cols)} FROM "15minute_data_newyork" WHERE dataid IN ({marks})',
                     con, params=list(homes))
    con.close()

    df["hour_utc"] = pd.to_datetime(df.pop("local_15min"), utc=True).dt.floor("h")
    for out, circuits in FLEX_GROUPS.items():
        present = [c for c in circuits if c in df]
        df[out] = df[present].fillna(0).sum(axis=1) if present else 0.0
    df = df.rename(columns={"grid": "grid_kw"})

    keep = ["grid_kw", *FLEX_GROUPS]
    g = df.groupby(["dataid", "hour_utc"])
    hourly = g[keep].mean()
    hourly["n_readings"] = g.size()
    return hourly.reset_index()


def load_prices(zone):
    zname = "zoneJ" if zone == "N.Y.C." else zone.replace(".", "").replace(" ", "_")   # file naming in fetch_nyiso.py
    files = sorted(NYISO.glob(f"nyiso_{zname}_hourly_2019*.csv"))
    if not files:
        raise SystemExit(f"No NYISO files in {NYISO}; run scripts/fetch_nyiso.py first")
    p = pd.concat(pd.read_csv(f) for f in files)
    et = pd.to_datetime(p.hour_beginning_ET).dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT")
    p["hour_utc"] = et.dt.tz_convert("UTC")
    return p.dropna(subset=["hour_utc"])[["hour_utc", "da_lbmp", "rt_lbmp"]].drop_duplicates("hour_utc")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--homes", type=int, nargs="+", default=[1417, 558, 5982])
    ap.add_argument("--zone", default="CENTRL")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    a.out = a.out or str(ROOT / "data" / "processed" / ("ny_hourly.csv" if a.zone == "N.Y.C." else "ithaca_hourly.csv"))

    h = load_homes(a.homes)
    missing = set(a.homes) - set(h.dataid)
    if missing:
        raise SystemExit(f"Homes not found in Pecan Street NY data: {sorted(missing)}")

    partial = h[h.n_readings < 4]
    h = h[h.n_readings == 4].drop(columns="n_readings")
    h["fixed_kw"] = h.grid_kw - h[list(FLEX_GROUPS)].sum(axis=1)

    df = h.merge(load_prices(a.zone), on="hour_utc", how="left")
    df.insert(1, "hour_et", df.hour_utc.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d %H:%M"))
    df = df.sort_values(["dataid", "hour_utc"])

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, float_format="%.4f")

    no_price = df.rt_lbmp.isna().sum()
    print(f"{len(df)} rows: {df.dataid.nunique()} homes x {df.hour_utc.nunique()} hours "
          f"({df.hour_et.min()} -> {df.hour_et.max()} ET)")
    print(f"dropped {len(partial)} home-hours with <4 readings; {no_price} rows without a NYISO price")
    print("mean kW by home:")
    print(df.groupby("dataid")[["grid_kw", *FLEX_GROUPS, "fixed_kw"]].mean().round(2).to_string())
    print(f"-> {out}")


if __name__ == "__main__":
    main()
