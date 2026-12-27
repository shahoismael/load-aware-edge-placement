"""Severity index: how unusual the current pollution hour is, from 0 to 100.

1. Each pollutant is ranked against its own previous 168 hours.
2. The ranks are combined, T = alpha * max + (1 - alpha) * mean, over the valid
   pollutants of the hour.
3. T is turned into a percentile of a reference distribution, built by shifting
   each pollutant's rank series circularly by its own random offset. The shift
   keeps the distribution and autocorrelation of each pollutant and breaks the
   alignment between them, so independence is not assumed.

This module holds the functions and the settings of the Italian record.

  python severity_estimator.py AirQualityUCI.csv out.csv 30 78
"""

import warnings

import numpy as np
import pandas as pd

POLLUTANTS = ["CO(GT)", "NOx(GT)", "NO2(GT)", "C6H6(GT)"]
MISSING = -200
WINDOW = 24 * 7          # 1 week of hourly readings
ALPHA = 0.7
MIN_VALID_POLLUTANTS = 3
N_NULL_REPLICATES = 200
RNG_SEED = 10


def load_uci(filepath):
    df = pd.read_csv(filepath, sep=";", decimal=",", na_values=[MISSING, str(MISSING)])
    df = df.dropna(axis=1, how="all")
    df = df[df["Date"].notna()]
    df["Timestamp"] = pd.to_datetime(
        df["Date"] + " " + df["Time"].str.replace(".", ":", regex=False),
        format="%d/%m/%Y %H:%M:%S", errors="coerce")
    return df.set_index("Timestamp").drop(columns=["Date", "Time"]).sort_index()


def rolling_percentile(series, window):
    """Fraction of the preceding `window` observations below the current value."""
    def rank_last(x):
        cur = x[-1]
        if np.isnan(cur):
            return np.nan
        hist = x[:-1][~np.isnan(x[:-1])]
        if len(hist) < 2:
            return np.nan
        return (hist < cur).sum() / len(hist)
    return series.rolling(window=window + 1, min_periods=3).apply(rank_last, raw=True)


def sub_indices(df, pollutants=POLLUTANTS, window=WINDOW):
    present = [c for c in pollutants if c in df.columns]
    if not present:
        raise ValueError(f"none of {pollutants} in {list(df.columns)}")
    return pd.DataFrame(
        {c: rolling_percentile(df[c], window) for c in present}, index=df.index)


def aggregate(sub, alpha=ALPHA, min_valid=MIN_VALID_POLLUTANTS):
    """Raw aggregate T and the per-row count of valid sub-indices."""
    n_valid = sub.notna().sum(axis=1)
    T = alpha * sub.max(axis=1) + (1 - alpha) * sub.mean(axis=1)
    return T.where(n_valid >= min_valid), n_valid


def empirical_null(sub, alpha=ALPHA, n_rep=N_NULL_REPLICATES, seed=RNG_SEED):
    """
    Null distribution of T under independent circular shifts of each pollutant.
    """
    rng = np.random.default_rng(seed)
    arr = sub.to_numpy()
    n_rows, n_cols = arr.shape
    draws = []
    for _ in range(n_rep):
        shifted = np.column_stack(
            [np.roll(arr[:, j], rng.integers(0, n_rows)) for j in range(n_cols)])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)      # hours without any valid rank
            mx = np.nanmax(shifted, axis=1)
            mn = np.nanmean(shifted, axis=1)
        draws.append(alpha * mx + (1 - alpha) * mn)
    null = np.concatenate(draws)
    return np.sort(null[~np.isnan(null)])


def calibrate(T, null_sorted):
    """Severity(t) = 100 x percentile of T(t) within the empirical null."""
    vals = T.to_numpy(dtype=float)
    out = np.full(vals.shape, np.nan)
    ok = ~np.isnan(vals)
    out[ok] = 100.0 * np.searchsorted(null_sorted, vals[ok], side="left") / len(null_sorted)
    return pd.Series(out, index=T.index, name="Severity")


def assign_tiers(severity, low_max, med_max):
    return pd.cut(severity, bins=[-np.inf, low_max, med_max, np.inf],
                  labels=["Low", "Medium", "High"])


def compute(df, alpha=ALPHA, window=WINDOW, low_max=None, med_max=None,
            n_rep=N_NULL_REPLICATES, seed=RNG_SEED):
    sub = sub_indices(df, window=window)
    burn_in = sub.index[:window]                      # no stable history yet
    sub = sub.drop(index=burn_in)
    T, n_valid = aggregate(sub, alpha=alpha)
    null = empirical_null(sub, alpha=alpha, n_rep=n_rep, seed=seed)
    severity = calibrate(T, null)

    out = pd.DataFrame({"Severity": severity, "T_raw": T, "N_valid": n_valid})
    for c in sub.columns:
        out[f"s_{c}"] = sub[c]
    if low_max is not None and med_max is not None:
        out["Tier"] = assign_tiers(severity, low_max, med_max)
    return out, sub, null


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: severity_estimator.py <AirQualityUCI.csv> <out.csv> [low_max] [med_max]")
        sys.exit(2)
    low = float(sys.argv[3]) if len(sys.argv) > 3 else None
    med = float(sys.argv[4]) if len(sys.argv) > 4 else None
    data = load_uci(sys.argv[1])
    res, _, _ = compute(data, low_max=low, med_max=med)
    res.to_csv(sys.argv[2], lineterminator="\n")
    print(res["Severity"].describe())
    if "Tier" in res:
        print(res["Tier"].value_counts(normalize=True).mul(100).round(2))
