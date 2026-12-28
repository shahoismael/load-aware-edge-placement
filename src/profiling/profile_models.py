"""Data, limits and settings of the early-warning task, used by models_by_class.py.

Task: from the past hours at a Beijing station, will any Grade II limit of
GB 3095-2012 be exceeded? Training data run to December 2015 and test data from
January 2016. flops_logreg and flops_mlp count inference cost from the architecture.
"""
import glob, os
import numpy as np
import pandas as pd

POLL = ["PM2.5", "PM10", "SO2", "NO2", "CO", "O3"]
MET = ["TEMP", "PRES", "DEWP", "RAIN", "WSPM"]
LIM_1H = {"SO2": 500, "NO2": 200, "O3": 200, "CO": 10000}
LIM_24H = {"PM2.5": 75, "PM10": 150}
H = 24
SPLIT = "2016-01-01"
STRIDE = 6          # subsample hours: the 264-feature matrix is multi-GB at full rate
DTYPE = np.float32


def load_all(src):
    frames = []
    for p in sorted(glob.glob(os.path.join(src, "*.csv"))):
        d = pd.read_csv(p)
        d["Timestamp"] = pd.to_datetime(d[["year", "month", "day", "hour"]])
        frames.append(d.set_index("Timestamp").sort_index())
    return frames


def exceedance(d):
    f = pd.Series(False, index=d.index)
    for p, l in LIM_1H.items():
        f |= (d[p] > l).fillna(False)
    for p, l in LIM_24H.items():
        f |= (d[p].rolling(24, min_periods=18).mean() > l).fillna(False)
    return f


def windows(d, cols, h, stride=STRIDE):
    """Lagged design matrix: h hours of `cols`, target = exceedance next hour.

    Built in float32 and subsampled by `stride`; at full rate and 264 features the
    stacked matrix exceeds available memory.
    """
    y = exceedance(d).shift(-1)
    X = pd.concat([d[cols].shift(i).add_suffix(f"_t{i}") for i in range(h)], axis=1)
    ok = (X.notna().all(axis=1) & y.notna()).to_numpy()
    idx = np.where(ok)[0][::stride]
    return (X.iloc[idx].astype(DTYPE), y.iloc[idx].astype(np.int8), X.index[idx])


def flops_logreg(d):                      # multiply-add per feature, plus sigmoid
    return 2 * d + 10


def flops_mlp(dims):                      # dense layers: 2*in*out, plus activations
    f = 0
    for a, b in zip(dims[:-1], dims[1:]):
        f += 2 * a * b + b
    return f


if __name__ == "__main__":                # operations of Table 2
    print("logistic regression", flops_logreg(6))
    for d in ([144, 64, 32, 1], [144, 256, 128, 64, 1], [264, 256, 128, 64, 1]):
        print("network", d, flops_mlp(d))
