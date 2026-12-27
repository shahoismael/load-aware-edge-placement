"""Collect the outcome counts of finished runs into one table.

  python src/simulation/collect.py [RUNS_FOLDER] [OUTPUT_CSV]

One row per configuration, device count and severity class. 'returned' counts tasks
that were placed and came back; 'succeeded' counts those within their deadline.
The mist, edge and cloud columns say where the returned tasks ran. 'generated' is
the number of tasks created, read from the workload file.
"""
import csv
import glob
import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import run_experiments as X

TIER = {"EDGE_DEVICE": "mist", "EDGE_DATACENTER": "edge", "CLOUD": "cloud"}
HEAD = ["stage", "configuration", "rule", "replicate", "edge_mips", "cloud_fraction", "uniform_deadline",
        "escalation", "budget", "workload", "devices", "class", "generated", "returned", "succeeded",
        "mist", "edge", "cloud"]


def generated(path):
    c = Counter()
    with open(path, encoding="utf-8") as f:
        for r in list(csv.reader(f))[1:]:
            c.update(r[1:])
    return c


def main():
    runs = sys.argv[1] if len(sys.argv) > 1 else os.path.join(X.ROOT, "runs")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(X.ROOT, "data", "outcome_counts.csv")
    jobs = X.all_jobs()
    gen = {p: generated(p) for p in {j["tiers"] for j in jobs}}

    def one(j):
        f = glob.glob(os.path.join(runs, j["stage"], j["tag"], "*", "per_class.csv"))
        if len(f) != 1:
            return j["tag"]
        with open(f[0], encoding="utf-8") as fh:
            got = {(int(r["devices"]), r["class"][4:]): r for r in csv.DictReader(fh)}
        rows = []
        for d in (1000, 2000, 3000, 4000):
            for c in ("Low", "Medium", "High"):
                r = got.pop((d, c), None)
                t = {v: 0 for v in TIER.values()}
                for part in (r["tier_breakdown"].split() if r else []):
                    k, v = part.split(":")
                    t[TIER[k]] += int(v)
                n = int(r["seen"]) if r else 0
                g = gen[j["tiers"]][c] * d // 1000
                if sum(t.values()) != n or n > g:
                    raise SystemExit("counts disagree in " + j["tag"])
                rows.append([j["stage"], j["tag"], j["rule"], j["rep"], j["mips"], j["cloud"], int(j["uniform"]),
                             j["escalation"], j["budget"], os.path.basename(j["tiers"]), d, c, g, n,
                             int(r["succeeded"]) if r else 0, t["mist"], t["edge"], t["cloud"]])
        if got:
            raise SystemExit("unexpected rows in " + j["tag"])
        return rows

    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(one, jobs))
    missing = [r for r in res if isinstance(r, str)]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEAD)
        for r in res:
            if not isinstance(r, str):
                w.writerows(r)
    print("%d configurations written to %s, %d missing" % (len(res) - len(missing), out, len(missing)))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
