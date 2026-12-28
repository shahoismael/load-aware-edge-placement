"""Workloads of the correlation experiment: three windows below, near and above the
capacity of the reduced cloud, four target correlations, three draws."""
import os
import numpy as np, pandas as pd
H = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build_device_traces as D
W = {"below": os.path.join(H, "data", "windows", "window_rep04.csv"),
     "near": os.path.join(H, "data", "correlation", "window_near.csv"),
     "above": os.path.join(H, "data", "windows", "window_rep09.csv")}
OUT = os.path.join(H, "data", "correlation"); os.makedirs(OUT, exist_ok=True)
rows = []
for name, f in W.items():
    win = pd.read_csv(f, index_col=0, parse_dates=True)
    for rho in (0.0, 0.35, 0.70, 0.85):
        for d in range(3):
            s = D.build(win, rho=max(rho, 1e-6), seed=2000 + 17 * d); t = D.to_tiers(s)
            t.to_csv(os.path.join(OUT, "%s_rho%03d_d%d.csv" % (name, round(rho * 100), d)), lineterminator="\n")
            c = s.corr().to_numpy(); m = t.stack().value_counts(normalize=True) * 100
            h = (t == "High").sum(axis=1).to_numpy() * 4
            rows.append([name, rho, d, np.nanmean(c[np.triu_indices(1000, 1)]), m.get("Low", 0), m.get("Medium", 0), m.get("High", 0), h.max(), h.sum()])
r = pd.DataFrame(rows, columns="window rho draw realised low medium high peak_high_per_min total_high".split())
r.to_csv(os.path.join(OUT, "correlation.csv"), index=False, lineterminator="\n"); print(r.round(3).to_string())
