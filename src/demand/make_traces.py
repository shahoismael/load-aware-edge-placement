"""Workloads of the correlation experiment: four target correlations, three draws.

One additional window of the Beijing record (window_12stations.csv) is used at
every level, so the mix of classes stays almost constant while the correlation
between devices changes.

  python make_traces.py             writes data/traces/
"""
import os

import numpy as np
import pandas as pd

import build_device_traces as D

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "data", "traces")


def main():
    win = pd.read_csv(os.path.join(OUT, "window_12stations.csv"), index_col=0, parse_dates=True)
    for rho in (0.00, 0.35, 0.70, 0.85):
        for draw in range(3):
            sev = D.build(win, rho=max(rho, 1e-6), seed=2000 + 17 * draw)
            tiers = D.to_tiers(sev)
            c = sev.corr().to_numpy()
            mix = tiers.stack().value_counts(normalize=True).mul(100)
            tag = "rho%s_d%d" % (str(rho).replace(".", ""), draw)
            tiers.to_csv(os.path.join(OUT, "device_tiers_%s.csv" % tag), lineterminator="\n")
            sev.to_csv(os.path.join(OUT, "device_severity_%s.csv" % tag), lineterminator="\n")
            print("target %.2f  draw %d  realised %.3f  Low/Medium/High %.1f/%.1f/%.1f"
                  % (rho, draw, np.nanmean(c[np.triu_indices(len(c), 1)]),
                     mix.get("Low", 0), mix.get("Medium", 0), mix.get("High", 0)))


if __name__ == "__main__":
    main()
