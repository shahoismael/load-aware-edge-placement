"""Every number reported about the severity index, from the two raw datasets.

  python index_facts.py AirQualityUCI.csv [PRSA_FOLDER]

With PRSA_FOLDER the Beijing index is computed again (several minutes). Without it
the stored index in data/index/beijing_severity.csv.gz is read.
Output: results/tables/index_facts.csv and results/tables/station_auc.csv
"""
import glob
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import severity_estimator as S

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TABLES = os.path.join(ROOT, "results", "tables")
LOW, HIGH = 30.0, 78.0
NO2_LIMIT = 200.0          # hourly limit of Directive 2008/50/EC, ug/m3


def auc(score, label):
    r = score.rank().to_numpy()
    y = label.to_numpy(bool)
    n1, n0 = y.sum(), (~y).sum()
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def shares(sev):
    v = sev.dropna()
    return 100 * (v <= LOW).mean(), 100 * ((v > LOW) & (v <= HIGH)).mean(), 100 * (v > HIGH).mean()


def main():
    raw = S.load_uci(sys.argv[1])
    res, sub, _ = S.compute(raw, low_max=LOW, med_max=HIGH)
    out = []
    add = lambda k, v: out.append((k, round(float(v), 5)))

    add("Italy, scored hours", res["Severity"].notna().sum())
    c = sub.corr().to_numpy()[np.triu_indices(4, 1)]
    add("Italy, lowest correlation between sub-indices", c.min())
    add("Italy, highest correlation between sub-indices", c.max())
    add("Italy, mean of the largest sub-index", sub[res["Severity"].notna()].max(axis=1).mean())
    t = np.arange(len(raw))
    for p in S.POLLUTANTS:
        ok = raw[p].notna().to_numpy()
        add("Italy, trend of raw %s (Spearman)" % p, spearmanr(t[ok], raw[p][ok])[0])
        v = sub[p]
        ok = v.notna().to_numpy()
        add("Italy, trend of sub-index %s (Spearman)" % p, spearmanr(np.arange(len(v))[ok], v[ok])[0])

    d = pd.DataFrame({"s": res["Severity"], "no2": raw["NO2(GT)"].reindex(res.index)}).dropna()
    y = d["no2"] > NO2_LIMIT
    add("Italy, hours above the NO2 limit", y.sum())
    add("Italy, AUC", auc(d["s"], y))
    for a in (0, 0.25, 0.5, 0.7, 0.9, 1):
        v = S.compute(raw, alpha=a)[0]["Severity"].reindex(d.index)
        add("Italy, AUC with alpha = %g" % a, auc(v, y))
    grid = np.arange(50, 100)
    j = [(d["s"][y] > g).mean() - (d["s"][~y] > g).mean() for g in grid]
    add("Italy, whole-number threshold with the largest Youden J", grid[int(np.argmax(j))])
    add("Italy, detection rate at 78, %", 100 * (d["s"][y] > HIGH).mean())
    add("Italy, false positive rate at 78, %", 100 * (d["s"][~y] > HIGH).mean())
    add("Italy, lowest severity above the limit", d["s"][y].min())
    for k, v in zip(("Low", "Medium", "High"), shares(res["Severity"])):
        add("Italy, share of %s, %%" % k, v)

    if len(sys.argv) > 2:
        import beijing_severity as B
        parts = []
        for path in sorted(glob.glob(os.path.join(sys.argv[2], "*.csv"))):
            df = B.load_station(path)
            sev, _ = B.score_station(df)
            parts.append(pd.DataFrame({"station": df["station"].iloc[0], "Severity": sev,
                                       "Exceedance": B.exceedance(df).reindex(sev.index)}))
        bj = pd.concat(parts)
    else:
        bj = pd.read_csv(os.path.join(ROOT, "data", "index", "beijing_severity.csv.gz"),
                         index_col=0, parse_dates=True)
    bj = bj.dropna(subset=["Severity"])
    add("Beijing, scored station-hours", len(bj))
    for k, v in zip(("Low", "Medium", "High"), shares(bj["Severity"])):
        add("Beijing, share of %s, %%" % k, v)
    st = [(n, auc(g["Severity"], g["Exceedance"])) for n, g in bj.groupby("station")]
    a = np.array([v for _, v in st])
    add("Beijing, mean AUC", a.mean())
    add("Beijing, lowest AUC", a.min())
    add("Beijing, highest AUC", a.max())
    w = bj.pivot_table(index=bj.index, columns="station", values="Severity").corr().to_numpy()
    w = w[np.triu_indices(len(w), 1)]
    add("Beijing, mean correlation between stations", w.mean())
    add("Beijing, lowest correlation between stations", w.min())
    add("Beijing, highest correlation between stations", w.max())

    os.makedirs(TABLES, exist_ok=True)
    pd.DataFrame(out, columns=["quantity", "value"]).to_csv(os.path.join(TABLES, "index_facts.csv"), index=False, lineterminator="\n")
    pd.DataFrame(st, columns=["station", "auc"]).round(4).to_csv(os.path.join(TABLES, "station_auc.csv"), index=False, lineterminator="\n")
    for k, v in out:
        print("%-58s %s" % (k, v))


if __name__ == "__main__":
    main()
