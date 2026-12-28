"""Correlated severity streams for the devices.

  F(t)    common factor, the standardised mean of the station normal scores
  z_d(t)  = sqrt(rho) * F(t) + sqrt(1 - rho) * eps_d(t)

eps_d is the residual series of a randomly chosen station, shifted circularly by a
random offset. The scores are mapped back through the empirical quantiles of the
severities in the window, which preserves the mix of classes. Streams 0 to 11 are
the station records themselves.

Used by make_windows.py and make_correlation.py.
"""
import numpy as np
import pandas as pd
from scipy import stats

TH_LOW, TH_HIGH = 30.0, 78.0
TARGET_RHO = 0.757          # mean cross-station severity correlation
N_STREAMS = 1000
SEED = 10


def build(win, n_streams=N_STREAMS, rho=TARGET_RHO, seed=SEED):
    rng = np.random.default_rng(seed)
    pooled = win.to_numpy().ravel()                         # real marginal, this window
    p = (win.to_numpy() / 100.0).clip(1e-4, 1 - 1e-4)
    z = stats.norm.ppf(p)                                   # T x S normal scores
    # Standardise on POOLED moments, not per column: per-column standardisation
    # would erase each station's severity level and force every stream to a
    # uniform marginal, destroying the window's real tier distribution.
    z = (z - z.mean()) / z.std()

    F = z.mean(axis=1)                                      # common city factor
    F = (F - F.mean()) / F.std()

    resid = z - np.outer(F, [np.corrcoef(F, z[:, s])[0, 1] for s in range(z.shape[1])])
    resid = (resid - resid.mean(0)) / resid.std(0)

    T, S = z.shape
    out = np.empty((T, n_streams))
    out[:, :S] = z                                          # real stations first
    for d in range(S, n_streams):
        donor = rng.integers(0, S)
        eps = np.roll(resid[:, donor], rng.integers(1, T))
        out[:, d] = np.sqrt(rho) * F + np.sqrt(1 - rho) * eps

    # Map synthetic streams back through the EMPIRICAL pooled distribution of real
    # severity in this window, so their marginal - and hence the tier mix - matches
    # the observed data rather than being uniform by construction.
    ref = np.sort(pooled)
    sev = np.empty_like(out)
    sev[:, :S] = win.to_numpy()                             # real stations untouched
    zz = (out[:, S:] - out[:, S:].mean()) / out[:, S:].std()
    u = stats.norm.cdf(zz).clip(0, 1)
    sev[:, S:] = np.quantile(ref, u)
    return pd.DataFrame(sev, index=win.index,
                        columns=[f"stream{i}" for i in range(n_streams)])


def to_tiers(sev):
    return sev.apply(lambda col: pd.cut(col, [-np.inf, TH_LOW, TH_HIGH, np.inf],
                                        labels=["Low", "Medium", "High"]))

