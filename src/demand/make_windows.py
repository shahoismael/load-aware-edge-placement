"""The twelve workload windows: 60 consecutive hourly records each, no shared hours.

Windows are taken at evenly spaced quantiles of the share of High station-hours, so
the set runs from calm to a full pollution episode. Many candidates have the same
share. Which of them a sort returns first depends on the platform, so the twelve
starting hours used in the paper are listed below and checked against the rule. Only hours in which all twelve
stations have a severity value are used. Each window has its own assignment of
streams to devices.

  python make_windows.py            writes data/windows/
"""
import os

import numpy as np
import pandas as pd

import build_device_traces as D

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INDEX = os.path.join(ROOT, "data", "index", "beijing_severity.csv.gz")
OUT = os.path.join(ROOT, "data", "windows")
LENGTH, STRIDE = 60, 12
STARTS = ["2014-04-18 21:00", "2014-08-03 05:00", "2016-07-12 02:00", "2013-04-18 12:00",
          "2014-12-17 01:00", "2016-12-21 15:00", "2017-01-04 03:00", "2013-09-09 16:00",
          "2016-01-12 19:00", "2013-12-21 04:00", "2017-01-16 09:00", "2014-07-25 08:00"]


def main():
    long = pd.read_csv(INDEX, index_col=0, parse_dates=True)
    wide = long.pivot_table(index=long.index, columns="station", values="Severity").dropna(how="any")
    print("complete hours %d, stations %d" % wide.shape)

    cand = []
    for i in range(0, len(wide) - LENGTH, STRIDE):
        w = wide.iloc[i:i + LENGTH]
        m = w.mean(axis=1)
        cand.append({"i": i, "start": w.index[0], "rng": float(m.max() - m.min()),
                     "high": float((w.to_numpy() > D.TH_HIGH).mean() * 100.0), "mean": float(m.mean())})
    cand = pd.DataFrame(cand).set_index("start", drop=False)

    picks, used = [], []
    for q, start in zip(np.linspace(0.04, 0.96, len(STARTS)), STARTS):
        p = cand.loc[pd.Timestamp(start)]
        free = cand[[all(abs(i - u) >= LENGTH for u in used) for i in cand["i"]]]
        target = cand["high"].quantile(q)
        best = (free["high"] - target).abs().min()
        if p["start"] not in free.index or abs(abs(p["high"] - target) - best) > 1e-9:
            raise SystemExit("window %s does not follow the selection rule" % start)
        used.append(int(p["i"]))
        picks.append(p)

    os.makedirs(OUT, exist_ok=True)
    rows = []
    for k, p in enumerate(picks):
        w = wide.iloc[int(p["i"]):int(p["i"]) + LENGTH]
        w.to_csv(os.path.join(OUT, "window_rep%02d.csv" % k), lineterminator="\n")
        sev = D.build(w, seed=1000 + k)
        tiers = D.to_tiers(sev)
        tiers.to_csv(os.path.join(OUT, "device_tiers_rep%02d.csv" % k), lineterminator="\n")
        c = sev.corr().to_numpy()
        rho = float(np.nanmean(c[np.triu_indices(len(c), 1)]))
        mix = tiers.stack().value_counts(normalize=True).mul(100)
        rows.append({"rep": k, "start": p["start"], "range": p["rng"], "high_pct": p["high"],
                     "mean_sev": p["mean"], "realised_rho": rho, "low": mix.get("Low", 0),
                     "medium": mix.get("Medium", 0), "high": mix.get("High", 0)})
        print("window %2d  start %s  High %.1f %%  correlation %.3f" % (k, p["start"], p["high"], rho))
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "windows.csv"), index=False, lineterminator="\n")


if __name__ == "__main__":
    main()
