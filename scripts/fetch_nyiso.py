"""Download one month of NYISO Zone J (N.Y.C.) zonal LBMP from the public MIS archive.

Usage: python3 scripts/fetch_nyiso.py YEAR MONTH [--zone N.Y.C.]

Writes to data/nyiso/:
  nyiso_<zone>_hourly_YYYYMM.csv   hour-beginning ET: day-ahead LBMP, time-weighted real-time LBMP,
                                   real-time losses and congestion components ($/MWh)
  nyiso_<zone>_rt_5min_YYYYMM.csv  raw real-time intervals (timestamps are interval-ending ET)
"""
import argparse
import csv
import io
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

BASE = "http://mis.nyiso.com/public/csv"
OUT = Path(__file__).resolve().parent.parent / "data" / "nyiso"


def fetch_zip(kind, suffix, year, month):
    url = f"{BASE}/{kind}/{year}{month:02d}01{suffix}_csv.zip"
    with urllib.request.urlopen(url, timeout=60) as resp:
        return zipfile.ZipFile(io.BytesIO(resp.read()))


def zone_rows(zf, zone, fmt):
    for name in sorted(zf.namelist()):
        with zf.open(name) as fh:
            for r in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8")):
                if r["Name"] == zone:
                    yield datetime.strptime(r["Time Stamp"], fmt), r


def main():
    p = argparse.ArgumentParser()
    p.add_argument("year", type=int)
    p.add_argument("month", type=int)
    p.add_argument("--zone", default="N.Y.C.")
    a = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    tag = f"{a.year}{a.month:02d}"
    zname = "zoneJ" if a.zone == "N.Y.C." else a.zone.replace(".", "").replace(" ", "_")

    rt = sorted(
        (t, float(r["LBMP ($/MWHr)"]), float(r["Marginal Cost Losses ($/MWHr)"]),
         float(r["Marginal Cost Congestion ($/MWHr)"]))
        for t, r in zone_rows(fetch_zip("realtime", "realtime_zone", a.year, a.month), a.zone, "%m/%d/%Y %H:%M:%S")
    )
    with open(OUT / f"nyiso_{zname}_rt_5min_{tag}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["timestamp_interval_end_ET", "lbmp", "losses", "congestion"])
        w.writerows((t.isoformat(" "), *v) for t, *v in rt)

    # Weight each interval by its length; an interval ending at t belongs to the hour containing t - 1s
    acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    prev = datetime(a.year, a.month, 1)
    for t, lbmp, loss, cong in rt:
        dur = (t - prev).total_seconds()
        prev = t
        if dur <= 0:
            continue
        s = acc[(t - timedelta(seconds=1)).replace(minute=0, second=0)]
        s[0] += dur * lbmp
        s[1] += dur * loss
        s[2] += dur * cong
        s[3] += dur
    rt_hourly = {h: [round(x / s[3], 2) for x in s[:3]] for h, s in acc.items()}

    da = {t: float(r["LBMP ($/MWHr)"])
          for t, r in zone_rows(fetch_zip("damlbmp", "damlbmp_zone", a.year, a.month), a.zone, "%m/%d/%Y %H:%M")}

    hours = sorted(set(rt_hourly) | set(da))
    with open(OUT / f"nyiso_{zname}_hourly_{tag}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["hour_beginning_ET", "da_lbmp", "rt_lbmp", "rt_losses", "rt_congestion"])
        for h in hours:
            w.writerow([h.strftime("%Y-%m-%d %H:%M"), da.get(h, ""), *rt_hourly.get(h, ["", "", ""])])

    missing = sum(h not in rt_hourly or h not in da for h in hours)
    print(f"{a.zone} {tag}: {len(rt)} RT intervals, {len(hours)} hours, {missing} hours missing DA or RT -> {OUT}")


if __name__ == "__main__":
    main()
