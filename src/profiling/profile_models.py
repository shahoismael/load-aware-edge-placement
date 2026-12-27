"""Accuracy and inference cost of three classifiers.

Task: from the past hours at a Beijing station, will any Grade II limit of
GB 3095-2012 be exceeded in the next hour? Training data run to December 2015 and
test data from January 2016. Cost is counted from the architecture.

  python profile_models.py PRSA_FOLDER        writes model_profile.csv
"""
import glob, os, sys
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import f1_score, roc_auc_score, balanced_accuracy_score, precision_score, recall_score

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


def evaluate(name, model, Xtr, ytr, Xte, yte, flops):
    model.fit(Xtr, ytr)
    p = model.predict(Xte)
    s = model.predict_proba(Xte)[:, 1]
    return {
        "model": name,
        "features": Xtr.shape[1],
        "flops": int(flops),
        "f1": float(f1_score(yte, p)),
        "auc": float(roc_auc_score(yte, s)),
        "balanced_acc": float(balanced_accuracy_score(yte, p)),
        "precision": float(precision_score(yte, p, zero_division=0)),
        "recall": float(recall_score(yte, p)),
    }


if __name__ == "__main__":
    src = sys.argv[1]
    frames = load_all(src)
    print(f"stations: {len(frames)}")

    results = []

    # --- Tier 1 (Mist): logistic regression on the current hour only ----------
    Xs, ys = [], []
    for d in frames:
        X, y, _ = windows(d, POLL, 1)
        Xs.append(X); ys.append(y)
    X = pd.concat(Xs); y = pd.concat(ys)
    tr, te = X.index < SPLIT, X.index >= SPLIT
    sc = StandardScaler().fit(X[tr])
    print("  tier1 matrix", X.shape, X.values.nbytes//10**6, "MB", flush=True)
    results.append(evaluate("tiny_logreg", LogisticRegression(max_iter=1000, class_weight="balanced"),
                            sc.transform(X[tr]), y[tr], sc.transform(X[te]), y[te],
                            flops_logreg(X.shape[1])))
    print(f"  tier1 rows train={tr.sum()} test={te.sum()} positives={100*y.mean():.1f}%")

    # --- Tier 2 (Edge): small MLP on 24 h of pollutants ----------------------
    Xs, ys = [], []
    for d in frames:
        Xw, yw, _ = windows(d, POLL, H)
        Xs.append(Xw); ys.append(yw)
    X2 = pd.concat(Xs); y2 = pd.concat(ys)
    tr2, te2 = X2.index < SPLIT, X2.index >= SPLIT
    print("  tier2 matrix", X2.shape, X2.values.nbytes//10**6, "MB", flush=True)
    sc2 = StandardScaler().fit(X2[tr2])
    del Xs, ys
    results.append(evaluate("small_mlp", MLPClassifier((64, 32), max_iter=40, random_state=10, early_stopping=True),
                            sc2.transform(X2[tr2]), y2[tr2], sc2.transform(X2[te2]), y2[te2],
                            flops_mlp([X2.shape[1], 64, 32, 1])))

    # --- Tier 3 (Cloud): larger MLP on 24 h of pollutants + meteorology ------
    Xs, ys = [], []
    for d in frames:
        Xw, yw, _ = windows(d, POLL + MET, H)
        Xs.append(Xw); ys.append(yw)
    X3 = pd.concat(Xs); y3 = pd.concat(ys)
    tr3, te3 = X3.index < SPLIT, X3.index >= SPLIT
    print("  tier3 matrix", X3.shape, X3.values.nbytes//10**6, "MB", flush=True)
    sc3 = StandardScaler().fit(X3[tr3])
    results.append(evaluate("large_mlp", MLPClassifier((256, 128, 64), max_iter=40, random_state=10, early_stopping=True),
                            sc3.transform(X3[tr3]), y3[tr3], sc3.transform(X3[te3]), y3[te3],
                            flops_mlp([X3.shape[1], 256, 128, 64, 1])))

    r = pd.DataFrame(results)
    r["flops_ratio"] = (r.flops / r.flops.iloc[0]).round(1)
    r.to_csv("model_profile.csv", index=False, lineterminator="\n")
    print()
    print(r[["model", "features", "flops", "flops_ratio", "f1", "auc", "balanced_acc", "precision", "recall"]]
          .to_string(index=False, float_format=lambda v: f"{v:.4f}"))
