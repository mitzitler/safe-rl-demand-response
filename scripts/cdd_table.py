"""Monthly cooling degree days (CDD) next to the zonal price and our homes' AC use.

Usage: .venv/bin/python scripts/cdd_table.py [--site ithaca|nyc]

  ithaca (default): data/weather/USC00304174.csv (NOAA GHCN-Daily, Ithaca Cornell University; where the homes are)
                    + data/processed/ithaca_hourly.csv (NYISO Zone C)  -> data/processed/cdd_daily_ithaca.csv
  nyc:              data/weather/USW00094728.csv (Central Park) + data/processed/ny_hourly.csv (Zone J)
                    -> data/processed/cdd_daily.csv
TMAX/TMIN are in tenths of °C.

CDD for a day = max(0, mean temperature − 65°F), mean = (TMAX + TMIN) / 2 (the usual degree-day convention).
"""
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SITES = {  # site -> (weather station file, hourly household + price table, output)
    "ithaca": ("USC00304174.csv", "ithaca_hourly.csv", "cdd_daily_ithaca.csv"),
    "nyc": ("USW00094728.csv", "ny_hourly.csv", "cdd_daily.csv"),
}
BASE_F = 65


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", choices=SITES, default="ithaca")
    station, hourly, out = SITES[ap.parse_args().site]
    WEATHER = ROOT / "data" / "weather" / station
    HOURLY = ROOT / "data" / "processed" / hourly
    OUT = ROOT / "data" / "processed" / out

    w = pd.read_csv(WEATHER, usecols=["DATE", "TMAX", "TMIN"], low_memory=False)
    w = w[(w.DATE >= "2019-05-01") & (w.DATE <= "2019-09-30")].copy()
    tmean_c = (w.TMAX + w.TMIN) / 2 / 10          # tenths of °C -> °C
    w["tmean_f"] = tmean_c * 9 / 5 + 32
    w["cdd"] = (w.tmean_f - BASE_F).clip(lower=0)
    w = w.rename(columns={"DATE": "date"})[["date", "tmean_f", "cdd"]]

    h = pd.read_csv(HOURLY)
    h["date"] = h.hour_et.str[:10]
    price = h.drop_duplicates("hour_et").groupby("date").rt_lbmp.mean() / 10   # ¢/kWh
    use = h.groupby("date")[["ac_kw", "grid_kw"]].sum()                          # kW over 1 h = kWh
    daily = (w.set_index("date")
              .join(price.rename("rt_mean_c"))
              .join(use.rename(columns={"ac_kw": "ac_kwh", "grid_kw": "grid_kwh"}))
              .dropna())
    daily.round(3).to_csv(OUT)

    daily["month"] = daily.index.str[:7]
    monthly = daily.groupby("month").agg(
        days=("cdd", "size"), mean_temp_f=("tmean_f", "mean"), cdd=("cdd", "sum"),
        hot_days=("tmean_f", lambda t: int((t >= 80).sum())),
        rt_mean_c=("rt_mean_c", "mean"), ac_kwh=("ac_kwh", "sum"), grid_kwh=("grid_kwh", "sum"))
    print(monthly.round(1).to_string())
    print("\nDaily correlation with CDD (May-Sep):")
    print(daily[["cdd", "rt_mean_c", "ac_kwh", "grid_kwh"]].corr()["cdd"].drop("cdd").round(2).to_string())
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
