"""Loads data/outcome_counts.csv. All rates are shares of the generated tasks of a class."""
import csv, math, os, statistics as st
from collections import defaultdict
H = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = {"Low": 1, "Medium": 2, "High": 3}
NUM = "returned in_time within_10s within_60s within_300s delay_s network_s wait_s network_estimate_s wait_estimate_s".split()
def load():
    """{(stage, rule, note): {rep: metrics}}"""
    raw = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, {}])))
    for r in csv.DictReader(open(os.path.join(H, "data", "outcome_counts.csv"), encoding="utf-8")):
        wl = r["workload"][:-4]
        if r["stage"] == "R": n, x, d = wl.split("_"); note, rep = (n, int(x[3:])), int(d[1:])
        else:
            rep = int(wl[-2:]); note = {"K": int(r["cloud_cores"]), "T": float(r["refresh_s"]), "S": float(r["share"]), "B": float(r["budget"]), "D": int(r["devices"])}.get(r["stage"], "")
        c = raw[r["stage"], r["rule"], note][rep][r["class"]]
        c[0] = int(r["generated"]); c[1][r["tier"]] = {k: float(r[k]) for k in NUM}
    out = {}
    for k, reps in raw.items():
        out[k] = {}
        for rep, cl in reps.items():
            m = {}
            for c, (g, t) in cl.items():
                s = lambda f: sum(x[f] for x in t.values())
                m[c] = 100 * s("in_time") / g
                for q in ("within_10s", "within_60s", "within_300s"): m[c + q[6:]] = 100 * s(q) / g
                m[c + "_gen"] = g; m[c + "_ok"] = s("in_time"); m[c + "_ret"] = s("returned")
                for tt, x in t.items(): m[c + "_" + tt] = 100 * x["returned"] / g; m[c + "_" + tt + "_raw"] = x
            tot = sum(g for g, _ in cl.values())
            m["cw"] = 100 * sum(W[c] * m[c + "_ok"] for c in W) / sum(W[c] * m[c + "_gen"] for c in W)
            m["all"] = 100 * sum(m[c + "_ok"] for c in W) / tot
            out[k][rep] = m
    return out
def v(d, f): return [d[r][f] for r in sorted(d)]
def ci(x): return {3: 4.303, 12: 2.201}[len(x)] * st.stdev(x) / math.sqrt(len(x))
