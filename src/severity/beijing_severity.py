"""Severity index of the twelve Beijing stations, hourly, March 2013 to February 2017.

Same method as severity_estimator.py, with six pollutants, at least four valid
ones per hour and 80 shifted copies per station. Exceedance marks hours above any
Grade II limit of GB 3095-2012.

  python beijing_severity.py PRSA_FOLDER OUT_FOLDER
"""
import glob, os, sys

import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from severity_estimator import (rolling_percentile, aggregate, empirical_null,
                                calibrate, WINDOW, ALPHA)

POLLUTANTS = ["PM2.5", "PM10", "SO2", "NO2", "CO", "O3"]

# GB 3095-2012 Grade II. CO is reported in ug/m3 in this dataset.
LIMITS_1H = {"SO2": 500, "NO2": 200, "O3": 200, "CO": 10000}
LIMITS_24H = {"PM2.5": 75, "PM10": 150}


def load_station(path):
    df = pd.read_csv(path)
    df["Timestamp"] = pd.to_datetime(df[["year", "month", "day", "hour"]])
    return df.set_index("Timestamp").sort_index()


def exceedance(df):
    """True where any pollutant breaches its GB 3095-2012 Grade II limit."""
    flag = pd.Series(False, index=df.index)
    for p, lim in LIMITS_1H.items():
        flag |= (df[p] > lim).fillna(False)
    for p, lim in LIMITS_24H.items():
        flag |= (df[p].rolling(24, min_periods=18).mean() > lim).fillna(False)
    return flag


def score_station(df, alpha=ALPHA, n_rep=80, seed=10):
    sub = pd.DataFrame({c: rolling_percentile(df[c], WINDOW) for c in POLLUTANTS},
                       index=df.index).iloc[WINDOW:]
    T, n_valid = aggregate(sub, alpha=alpha, min_valid=4)
    null = empirical_null(sub, alpha=alpha, n_rep=n_rep, seed=seed)
    return calibrate(T, null), sub


if __name__ == "__main__":
    src, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    frames, diag = [], []
    for path in sorted(glob.glob(os.path.join(src, "*.csv"))):
        df = load_station(path)
        name = df["station"].iloc[0]
        sev, sub = score_station(df)
        exc = exceedance(df).reindex(sev.index)
        frames.append(pd.DataFrame({"station": name, "Severity": sev, "Exceedance": exc}))
        diag.append({"station": name, "hours": int(sev.notna().sum()),
                     "mean_corr": float(sub.corr().values[np.triu_indices(len(POLLUTANTS), 1)].mean()),
                     "exceedance_pct": float(100 * exc.mean()),
                     "sev_median": float(sev.median())})
        print(f"  {name:<16} hours={sev.notna().sum():>6} "
              f"exceedance={100*exc.mean():>5.1f}%  median severity={sev.median():>5.1f}")
    pd.concat(frames).to_csv(os.path.join(out_dir, "beijing_severity.csv"), lineterminator="\n")
    pd.DataFrame(diag).to_csv(os.path.join(out_dir, "beijing_station_diagnostics.csv"), index=False, lineterminator="\n")
    print(f"\nwrote {out_dir}/beijing_severity.csv")
