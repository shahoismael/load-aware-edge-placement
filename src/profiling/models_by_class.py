"""F1 of the classifiers by severity class, forecast horizon and training seed.
  python models_by_class.py PRSA_FOLDER"""
import glob, os, sys, warnings
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import f1_score, recall_score
warnings.filterwarnings("ignore")
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(os.path.dirname(H))
import profile_models as P
sev = pd.read_csv(os.path.join(B, "data", "index", "beijing_severity.csv.gz"), index_col=0, parse_dates=True)
OUT = os.path.join(B, "results", "models", "models_by_class.csv")
frames = []
for p in sorted(glob.glob(os.path.join(sys.argv[1], "*.csv"))):
    d = pd.read_csv(p); d.index = pd.to_datetime(d[["year", "month", "day", "hour"]]); d = d.sort_index()
    s = sev[sev.station == d.station.iloc[0]].Severity.reindex(d.index)
    frames.append((d, P.exceedance(d), s))
rows = []
for hz in (1, 6, 12, 24):
    X, y, S, T, now = [], [], [], [], []
    for d, e, s in frames:
        x = pd.concat([d[P.POLL + P.MET].shift(i).add_suffix("_t%d" % i) for i in range(P.H)], axis=1)
        t = e.shift(-hz); ok = np.where((x.notna().all(axis=1) & t.notna() & s.notna()).to_numpy())[0][::P.STRIDE]
        X.append(x.iloc[ok].astype("float32")); y.append(t.iloc[ok].astype(int)); S.append(s.iloc[ok]); now.append(e.iloc[ok].astype(int))
    X, y, S, now = pd.concat(X), pd.concat(y).to_numpy(), pd.concat(S).to_numpy(), pd.concat(now).to_numpy()
    tr = np.asarray(X.index < P.SPLIT); te = ~tr
    poll24 = [c for c in X.columns if c.rsplit("_t", 1)[0] in P.POLL]; poll1 = [c + "_t0" for c in P.POLL]
    cls = {"All": S > -1, "Low": S <= 30, "Medium": (S > 30) & (S <= 78), "High": S > 78}
    for name, cols, seeds, mk in (("logistic", poll1, [0], lambda s: LogisticRegression(max_iter=1000, class_weight="balanced")),
                                  ("middle", poll24, range(5), lambda s: MLPClassifier((64, 32), max_iter=40, random_state=10 + s, early_stopping=True)),
                                  ("large", list(X.columns), range(5), lambda s: MLPClassifier((256, 128, 64), max_iter=40, random_state=10 + s, early_stopping=True)),
                                  ("large, same inputs", poll24, range(5), lambda s: MLPClassifier((256, 128, 64), max_iter=40, random_state=10 + s, early_stopping=True))):
        sc = StandardScaler().fit(X.loc[tr, cols]); A, Z = sc.transform(X.loc[tr, cols]), sc.transform(X.loc[te, cols])
        for s in seeds:
            q = mk(s).fit(A, y[tr]).predict(Z)
            for c, m in cls.items():
                m = m[te]; on = m & (now[te] == 0)
                rows.append([hz, name, len(cols), s, c, int(m.sum()), y[te][m].mean(), f1_score(y[te][m], q[m]), recall_score(y[te][m], q[m]), recall_score(y[te][on], q[on], zero_division=np.nan)])
            pd.DataFrame(rows, columns="horizon model features seed cls n positive f1 recall onset_recall".split()).to_csv(OUT, index=False, lineterminator="\n")
        print(hz, name, [round(np.mean([r[7] for r in rows if r[0] == hz and r[1] == name and r[4] == c]), 4) for c in cls], flush=True)
print("DONE")
