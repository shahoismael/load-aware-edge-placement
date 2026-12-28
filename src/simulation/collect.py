"""Collect all finished runs into data/outcome_counts.csv, one row per run, class and tier.

  python src/simulation/collect.py [RUNS_FOLDER]
"""
import csv, os, sys
from collections import Counter
import run_experiments as X
if len(sys.argv) > 1: X.RUNS = os.path.abspath(sys.argv[1])
HEAD = "stage configuration rule workload seed devices edge_mips cloud_cores uniform_deadline budget refresh_s share length class generated tier returned in_time within_10s within_60s within_300s delay_s network_s wait_s network_estimate_s wait_estimate_s".split()
T = {"EDGE_DEVICE": "device", "EDGE_DATACENTER": "edge", "CLOUD": "cloud"}
gen, n = {}, 0
with open(os.path.join(X.H, "data", "outcome_counts.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(HEAD)
    for j in X.jobs():
        if not X.finished(j): raise SystemExit("not finished: " + j["tag"])
        p = j["tiers"]
        if p not in gen:
            c = Counter()
            for r in list(csv.reader(open(p, encoding="utf-8")))[1:]: c.update(r[1:])
            assert sum(c.values()) == 60000; gen[p] = c
        rows = X.result(j); got = {(r["class"], r["tier"]): r for r in rows}
        for cl in ("Low", "Medium", "High"):
            g = gen[p][cl] * j["devices"] // 1000; tot = 0
            for t in T:
                r = got.pop((cl, t), None); v = [r[k] for k in HEAD[16:]] if r else [0] * 10; tot += int(v[0])
                w.writerow([j["stage"], j["tag"], j["rule"], os.path.basename(p), j["seed"], j["devices"], j["mips"], j["cores"], int(j["uniform"]), j["budget"], j["refresh"], j["share"], j["length"], cl, g, T[t]] + v)
            assert tot <= g, (j["tag"], cl, tot, g)
        assert not got; n += 1
print(n, "runs collected")
