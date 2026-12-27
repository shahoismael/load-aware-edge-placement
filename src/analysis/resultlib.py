"""Loader for every table and figure. Reads data/outcome_counts.csv.

Every rate is a share of the tasks GENERATED in a class. Tasks for which a rule
found no feasible node were never placed and count as failures.
"""
import csv
import math
import os
import statistics as st
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
COUNTS = os.path.join(DATA, "outcome_counts.csv")
WINDOWS = os.path.join(DATA, "windows")
TRACES = os.path.join(DATA, "traces")
TABLES = os.path.join(ROOT, "results", "tables")
FIGURES = os.path.join(ROOT, "figures")

WEIGHT = {"Low": 1.0, "Medium": 2.0, "High": 3.0}
SHORT = {"Low": "low", "Medium": "med", "High": "high"}
# F1 score of the model each class runs (results/models/model_profile.csv)
F1 = {"Low": 0.7505, "Medium": 0.9801, "High": 0.9801}
NAME = {"priority": "Severity-priority", "blind": "Load-aware", "static": "Static edge",
        "severity": "Severity-pinned", "offline": "Offline plan", "bounded": "Bounded recourse"}
ORDER = ["priority", "blind", "static", "severity", "offline"]
T95 = {3: 4.303, 12: 2.201}          # two-sided 95 % point of Student t for n values


def ci95(v):
    return T95[len(v)] * st.stdev(v) / math.sqrt(len(v))


def metrics(cls):
    tot = sum(c["generated"] for c in cls.values())
    m = {"cw": 100.0 * sum(WEIGHT[k] * c["succeeded"] for k, c in cls.items())
               / sum(WEIGHT[k] * c["generated"] for k, c in cls.items()),
         "acc": sum(F1[k] * c["succeeded"] for k, c in cls.items()) / tot,
         "completion": 100.0 * sum(c["succeeded"] for c in cls.values()) / tot,
         "unplaced": 100.0 * sum(c["generated"] - c["returned"] for c in cls.values()) / tot,
         "cls": cls}
    for k, s in SHORT.items():
        c = cls[k]
        m[s] = 100.0 * c["succeeded"] / c["generated"]
        m[s + "_unplaced"] = 100.0 * (c["generated"] - c["returned"]) / c["generated"]
    return m


def key(r):
    """Condition of a row inside its stage."""
    if r["stage"] == "B1":
        return "r100" if r["edge_mips"] == "20000" else "r025"
    if r["stage"] == "B2":
        return r["cloud_fraction"]
    if r["stage"] == "B5":
        return r["workload"].split("rho")[1].split("_")[0]
    if r["stage"] == "C" and r["rule"] == "priority":
        return r["budget"]
    return ""


def load(stage, devices=4000):
    """{condition: {rule: {replicate: metrics}}}"""
    raw = defaultdict(dict)
    with open(COUNTS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["stage"] == stage and int(r["devices"]) == devices:
                c = {k: int(r[k]) for k in ("generated", "returned", "succeeded", "mist", "edge", "cloud")}
                if not c["succeeded"] <= c["returned"] <= c["generated"]:
                    raise ValueError("counts disagree in " + r["configuration"])
                raw[key(r), r["rule"], int(r["replicate"])][r["class"]] = c
    out = defaultdict(lambda: defaultdict(dict))
    for (k, rule, rep), cls in raw.items():
        out[k][rule][rep] = metrics(cls)
    return out
