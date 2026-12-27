"""All results tables, from data/outcome_counts.csv.

  python src/analysis/build_results.py      writes results/tables/*.md and *.csv

Tables 5 to 8 carry the numbers of the paper. The other files hold the values that
the text quotes. The build stops if a replicate is missing.
"""
import csv
import math
import os
import statistics as st
import sys

import resultlib as R
from stats import holm, tcdf_p

MEI = 2.0          # smallest difference called material, in points
sys.stdout.reconfigure(encoding="utf-8")


def mean(v):
    return sum(v) / len(v)


def pm(v, f="%.2f"):
    return (f + " ± " + f) % (mean(v), R.ci95(v))


def emit(stem, title, head, rows):
    os.makedirs(R.TABLES, exist_ok=True)
    md = ["**%s**" % title, "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    md += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    with open(os.path.join(R.TABLES, stem + ".md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(md) + "\n")
    with open(os.path.join(R.TABLES, stem + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, lineterminator="\n").writerows([head] + rows)
    print("\n".join(md) + "\n")


def need(g, n, what):
    if sorted(g) != list(range(n)):
        raise SystemExit("INCOMPLETE %s: %s" % (what, sorted(g)))
    return g


def paired(a, b, field, scale=1.0):
    d = [scale * (a[r][field] - b[r][field]) for r in sorted(a)]
    m, s = mean(d), st.stdev(d)
    if s < 1e-9:
        return {"diff": m, "ci": 0.0, "p": 1.0 if abs(m) < 1e-9 else 0.0, "d": float("nan")}
    return {"diff": m, "ci": R.ci95(d), "p": tcdf_p(m / (s / math.sqrt(len(d))), len(d) - 1), "d": m / s}


def verdict(t, up="better", down="worse"):
    if t["p_holm"] >= 0.05:
        return "not significant"
    if abs(t["diff"]) < MEI:
        return "not material"
    return up if t["diff"] > 0 else down


def ptxt(p):
    return "%.3f" % p if p >= 0.001 else "%.0e" % p


b1, b2, b3, b4, b5, c = (R.load(s) for s in ("B1", "B2", "B3", "B4", "B5", "C"))
base = b1["r025"]
for p in R.ORDER:
    for k in ("r025", "r100"):
        need(b1[k][p], 12, "B1 %s %s" % (k, p))
    for k in ("0.005", "0.05", "1.0"):
        need(b2[k][p], 12, "B2 %s %s" % (k, p))
    need(b3[""][p], 12, "B3 " + p)
    need(b4[""][p], 12, "B4 " + p)
    for k in ("00", "035", "07", "085"):
        need(b5[k][p], 3, "B5 %s %s" % (k, p))
bounded = need(c[""]["bounded"], 12, "C bounded")

S = lambda g, f: [g[r][f] for r in sorted(g)]

# where tasks were left unplaced
rows = []
for lab, d in [("primary, r = 0.25", base), ("primary, r = 1.00", b1["r100"]),
               ("cloud 0.5 %", b2["0.005"]), ("cloud 5 %", b2["0.05"]), ("cloud 100 %", b2["1.0"]),
               ("uniform deadline", b3[""]), ("escalation on", b4[""]),
               ("correlation 0.00", b5["00"]), ("correlation 0.35", b5["035"]),
               ("correlation 0.70", b5["07"]), ("correlation 0.85", b5["085"]),
               ("bounded recourse", {"bounded": bounded}),
               ("beta 0.70", c["0.7"]), ("beta 0.95", c["0.95"]), ("beta 1.00", c["1.0"])]:
    for p, g in d.items():
        v = [mean(S(g, k)) for k in ("low_unplaced", "med_unplaced", "high_unplaced", "unplaced")]
        if max(v) > 0:
            rows.append([lab, R.NAME[p], len(g)] + ["%.3f" % x for x in v])
emit("unplaced_tasks", "Tasks for which no feasible node was found, % of generated. Conditions not listed have none.",
     ["Condition", "Rule", "n", "Low %", "Med %", "High %", "All %"], rows)

emit("table_5_primary", "Table 5. Primary comparison, 4,000 devices, 12 windows, cloud at 1 %",
     ["r", "Rule", "n", "Completion %", "C_w %", "Delivered F1", "Low %", "Med %", "High %"],
     [[lab, R.NAME[p], 12, pm(S(b1[k][p], "completion")), pm(S(b1[k][p], "cw")), pm(S(b1[k][p], "acc"), "%.4f")]
      + ["%.1f" % mean(S(b1[k][p], x)) for x in ("low", "med", "high")]
      for k, lab in (("r025", "0.25"), ("r100", "1.00")) for p in R.ORDER])

with open(os.path.join(R.WINDOWS, "windows.csv"), encoding="utf-8") as f:
    high = {int(r["rep"]): float(r["high"]) for r in csv.DictReader(f)}
emit("cw_by_window", "C_w by window, r = 0.25, cloud at 1 %",
     ["Window", "High share %"] + [R.NAME[p] for p in ("severity", "offline", "priority", "blind", "static")],
     [[r, "%.1f" % high[r]] + ["%.2f" % base[p][r]["cw"] for p in ("severity", "offline", "priority", "blind", "static")]
      for r in range(12)])

rows = []
for f, lab, sc in (("cw", "C_w %", 1.0), ("acc", "Delivered F1 ×100", 100.0)):
    fam = [dict(paired(b1[k][p], b1[k]["blind"], f, sc), k=k, pol=p)
           for k in ("r025", "r100") for p in ("priority", "static", "severity", "offline")]
    holm(fam)
    rows += [[lab, {"r025": "0.25", "r100": "1.00"}[t["k"]], R.NAME[t["pol"]], "%+.2f" % t["diff"],
              "%.2f" % t["ci"], ptxt(t["p_holm"]), "%+.2f" % t["d"], verdict(t)] for t in fam]
emit("table_6_paired_tests", "Table 6. Paired against load-aware, 12 windows, Holm-corrected over the 8 tests of each endpoint",
     ["Endpoint", "r", "Rule", "Difference", "95 % CI, ±", "p (Holm)", "Cohen's d", "Verdict"], rows)

rows = []
for p in R.ORDER:
    sw = [b5["00"][p][r]["cw"] - b5["085"][p][r]["cw"] for r in range(3)]
    rows.append([R.NAME[p]] + ["%.2f" % mean(S(b5[k][p], "cw")) for k in ("00", "035", "07", "085")] + ["%+.2f ± %.2f" % (mean(sw), R.ci95(sw))])
emit("correlation", "C_w against correlation, 3 draws per level",
     ["Rule", "0.00", "0.35", "0.70", "0.85", "Swing, 0.00 minus 0.85"], rows)

emit("controls", "Controls, r = 0.25, 12 windows in every column",
     ["Rule", "C_w, per-class deadlines", "High %", "C_w, uniform 1.0 s", "High %", "C_w, escalation on", "High %"],
     [[R.NAME[p]] + [x for g in (base[p], b3[""][p], b4[""][p]) for x in (pm(S(g, "cw")), "%.1f" % mean(S(g, "high")))]
      for p in R.ORDER])

emit("table_7_recourse", "Table 7. Forms of recourse, r = 0.25, cloud at 1 %, 12 windows in every row",
     ["Rule", "C_w %", "Delivered F1", "Low %", "Med %", "High %"],
     [[lab, pm(S(g, "cw")), "%.4f" % mean(S(g, "acc"))] + ["%.1f" % mean(S(g, x)) for x in ("low", "med", "high")]
      for lab, g in (("Pinned, no recourse", base["severity"]), ("Pinned, unbounded escalation", b4[""]["severity"]),
                     ("Pinned, bounded recourse", bounded), ("Severity-priority", base["priority"]), ("Load-aware", base["blind"]))])

emit("deadline_budget", "Deadline budget, 12 windows", ["β", "C_w %", "Delivered F1", "Low %", "F1 advantage ×100"],
     [[lab, "%.2f" % mean(S(g, "cw")), "%.4f" % mean(S(g, "acc")), "%.1f" % mean(S(g, "low")),
       "%+.2f" % paired(g, base["blind"], "acc", 100)["diff"]]
      for lab, g in (("0.70", need(c["0.7"]["priority"], 12, "b07")), ("0.85", base["priority"]),
                     ("0.95", need(c["0.95"]["priority"], 12, "b095")), ("1.00", need(c["1.0"]["priority"], 12, "b10")))])

CF = [("0.5 %", b2["0.005"]), ("1 %", base), ("5 %", b2["0.05"]), ("100 %", b2["1.0"])]
emit("table_8_cloud", "Table 8. Cloud capacity, r = 0.25, 12 windows in every column",
     ["Rule"] + ["C_w, " + l for l, _ in CF] + ["F1, " + l for l, _ in CF] + ["High %, " + l for l, _ in CF],
     [[R.NAME[p]] + ["%.2f" % mean(S(d[p], "cw")) for _, d in CF] + ["%.4f" % mean(S(d[p], "acc")) for _, d in CF]
      + ["%.1f" % mean(S(d[p], "high")) for _, d in CF] for p in R.ORDER])

# every contrast the text relies on
rows = []
con = [("Severity-priority minus load-aware, primary", base["priority"], base["blind"]),
       ("Escalation minus pinned", b4[""]["severity"], base["severity"]),
       ("Bounded recourse minus pinned", bounded, base["severity"]),
       ("Bounded recourse minus load-aware", bounded, base["blind"]),
       ("Uniform minus per-class deadline, pinned", b3[""]["severity"], base["severity"]),
       ("Pinned minus offline plan", base["severity"], base["offline"]),
       ("Severity-priority minus load-aware, uniform deadline", b3[""]["priority"], b3[""]["blind"]),
       ("Severity-priority minus load-aware, cloud 0.5 %", b2["0.005"]["priority"], b2["0.005"]["blind"]),
       ("Severity-priority minus load-aware, cloud 5 %", b2["0.05"]["priority"], b2["0.05"]["blind"]),
       ("Severity-priority minus load-aware, cloud 100 %", b2["1.0"]["priority"], b2["1.0"]["blind"]),
       ("Pinned minus load-aware, cloud 5 %", b2["0.05"]["severity"], b2["0.05"]["blind"])]
for f, lab, sc in (("cw", "C_w %", 1.0), ("acc", "Delivered F1 ×100", 100.0), ("low", "Low %", 1.0), ("med", "Medium %", 1.0), ("high", "High %", 1.0)):
    fam = [dict(paired(a, b, f, sc), n=n) for n, a, b in con]
    holm(fam)
    rows += [[lab, t["n"], "%+.2f" % t["diff"], "%.2f" % t["ci"], ptxt(t["p_holm"]), verdict(t, "higher", "lower")] for t in fam]
emit("contrasts", "Paired contrasts used in the text, 12 windows, Holm-corrected over the 11 tests of each endpoint",
     ["Endpoint", "Contrast", "Difference", "95 % CI, ±", "p (Holm)", "Verdict"], rows)
# outcomes at every device count
rows = []
for d in (1000, 2000, 3000, 4000):
    g = R.load("B1", d)["r025"]
    rows += [[d, R.NAME[p], pm(S(g[p], "cw"))] + ["%.1f" % mean(S(g[p], x)) for x in ("low", "med", "high")] for p in R.ORDER]
emit("device_count", "Primary comparison at r = 0.25 for each device count, 12 windows",
     ["Devices", "Rule", "C_w %", "Low %", "Med %", "High %"], rows)

# where High tasks ran
rows = []
for p in R.ORDER:
    c3 = [base[p][r]["cls"]["High"] for r in range(12)]
    rows.append([R.NAME[p]] + ["%.1f" % mean([100.0 * x[t] / x["generated"] for x in c3]) for t in ("mist", "edge", "cloud")])
emit("high_task_location", "Tier in which High tasks ran, % of generated, r = 0.25, cloud at 1 %, 12 windows",
     ["Rule", "Mist", "Edge", "Cloud"], rows)
print("tables written to", R.TABLES)
