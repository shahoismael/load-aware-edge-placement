"""F1 score of the three classifiers at forecast horizons of 1, 6, 12 and 24 hours.

  python horizon_sweep.py PRSA_FOLDER         writes horizon_sweep.csv

Needs about 16 GB of memory for the largest network.
"""
import sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import f1_score, roc_auc_score, balanced_accuracy_score

from profile_models import (POLL, MET, H, SPLIT, STRIDE, DTYPE,
                            load_all, exceedance, flops_logreg, flops_mlp)

HORIZONS = [1, 6, 12, 24]


def windows_h(d, cols, h, horizon, stride=STRIDE):
    y = exceedance(d).shift(-horizon)
    X = pd.concat([d[cols].shift(i).add_suffix(f"_t{i}") for i in range(h)], axis=1)
    ok = (X.notna().all(axis=1) & y.notna()).to_numpy()
    idx = np.where(ok)[0][::stride]
    return X.iloc[idx].astype(DTYPE), y.iloc[idx].astype(np.int8), X.index[idx]


def run(frames, cols, hist, model, horizon):
    Xs, ys = [], []
    for d in frames:
        X, y, _ = windows_h(d, cols, hist, horizon)
        Xs.append(X); ys.append(y)
    X = pd.concat(Xs); y = pd.concat(ys); del Xs, ys
    tr, te = X.index < SPLIT, X.index >= SPLIT
    sc = StandardScaler().fit(X[tr])
    model.fit(sc.transform(X[tr]), y[tr])
    p = model.predict(sc.transform(X[te])); s = model.predict_proba(sc.transform(X[te]))[:, 1]
    return (f1_score(y[te], p), roc_auc_score(y[te], s), balanced_accuracy_score(y[te], p))


if __name__ == "__main__":
    frames = load_all(sys.argv[1])
    rows = []
    for hz in HORIZONS:
        specs = [
            ("tiny_logreg", POLL, 1, LogisticRegression(max_iter=1000, class_weight="balanced"),
             flops_logreg(len(POLL))),
            ("small_mlp", POLL, H, MLPClassifier((64, 32), max_iter=40, random_state=10, early_stopping=True),
             flops_mlp([len(POLL) * H, 64, 32, 1])),
            ("large_mlp", POLL + MET, H, MLPClassifier((256, 128, 64), max_iter=40, random_state=10, early_stopping=True),
             flops_mlp([(len(POLL) + len(MET)) * H, 256, 128, 64, 1])),
        ]
        for name, cols, hist, mdl, fl in specs:
            f1, auc, bacc = run(frames, cols, hist, mdl, hz)
            rows.append({"horizon_h": hz, "model": name, "flops": fl,
                         "f1": f1, "auc": auc, "balanced_acc": bacc})
            print(f"  h={hz:>2}  {name:<12} F1={f1:.4f} AUC={auc:.4f} bAcc={bacc:.4f}", flush=True)
    pd.DataFrame(rows).to_csv("horizon_sweep.csv", index=False, lineterminator="\n")
