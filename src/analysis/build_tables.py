"""Every results table, from data/outcome_counts.csv.

  python src/analysis/build_tables.py      writes results/tables/*.md
"""
import csv
import os

import numpy as np
import pandas as pd

import counts as L
import paired as T

D = L.load()
P = lambda r, s="P", n="": D[s, r, n]
C = [("Load-aware minus pinned", P("load-aware"), P("pinned")), ("Load-aware minus random edge", P("load-aware"), P("random-edge")),
     ("Load-aware minus own device", P("load-aware"), P("own-device")), ("Load-aware minus random device", P("load-aware"), P("random-device")),
     ("Load-aware minus fastest idle node", P("load-aware"), P("idle-speed")), ("Load-aware minus the same with edge and cloud only", P("load-aware"), P("no-devices")),
     ("Load-aware, edge and cloud only, minus random edge", P("no-devices"), P("random-edge")),
     ("Load-aware with 10 s old readings minus own device", D["T", "load-aware", 10.0], P("own-device")),
     ("Bounded recourse minus pinned", P("recourse"), P("pinned")), ("Escalation minus pinned", P("escalate"), P("pinned")),
     ("Yielding minus load-aware", P("yield"), P("load-aware")), ("Reserved cloud minus load-aware", P("reserve"), P("load-aware")), ("High-first queues minus load-aware", P("high-first"), P("load-aware")),
     ("Yielding minus load-aware, 1.0 s deadlines", P("yield", "U"), P("load-aware", "U")), ("Reserved cloud minus load-aware, 1.0 s deadlines", P("reserve", "U"), P("load-aware", "U")),
     ("High-first queues minus load-aware, 1.0 s deadlines", P("high-first", "U"), P("load-aware", "U"))]


m = lambda x, f="%+.1f": (f % (0 if abs(x) < 0.05 else x)).replace("-", "−").replace("+0.0", "0.0")
def fmt(x, lo, hi): return "%s (%s to %s)" % (m(x), m(lo), m(hi))
def contrasts():
    E = {}
    for f in ("High", "Medium", "cw"):
        d = [np.array(L.v(a, f)) - np.array(L.v(b, f)) for _, a, b in C]; q = T.holm([T.signflip(x) for x in d])
        E[f] = [(x.mean(), *T.boot(x), p) for x, p in zip(d, q)]
    out = ["| Contrast | High | $p$ | Medium | $p$ | $C_w$ | $p$ |", "|---|---|---|---|---|---|---|"]
    P = lambda p: "1" if p > .9995 else "%.3f" % p
    for i, (n, _, _) in enumerate(C):
        out.append("| %s | " % n + " | ".join("%s | %s" % (fmt(*E[f][i][:3]), P(E[f][i][3])) for f in ("High", "Medium", "cw")) + " |")
    return "\n".join(out)
def windows():
    out = ["| Window | High share (%) | Peak High tasks per minute | Minutes above capacity | Total High load / capacity | Predicted (%) | Pinned (%) | Load-aware (%) |", "|---|---|---|---|---|---|---|---|"]
    for k in range(12):
        a = np.array([sum(x == "High" for x in r[1:]) * 4 for r in list(csv.reader(open(L.H + "/data/windows/device_tiers_rep%02d.csv" % k)))[1:]])
        b = ok = 0.0
        for x in a:
            ok += x if b <= 0 and x <= 1200 else 0; b = max(0, b + x - 1200)
        out.append("| %d | %s | %s | %d | %.2f | %.1f | %.1f | %.1f |" % (k + 1, ("%.2f" if a.sum() < 240 else "%.1f") % (a.sum() / 2400), format(a.max(), ","), (a > 1200).sum(), a.sum() / 72000, 100 * ok / a.sum(), D["P", "pinned", ""][k]["High"], D["P", "load-aware", ""][k]["High"]))
    return "\n".join(out)

RULES = [("pinned", "Pinned"), ("pinned-edge", "Pinned, High to edge"), ("escalate", "Pinned with escalation"),
         ("recourse", "Pinned with bounded recourse"), ("yield", "Yielding"), ("reserve", "Reserved cloud"),
         ("high-first", "High-first queues"), ("load-aware", "Load-aware"), ("no-devices", "Load-aware, edge and cloud only"),
         ("edge", "Static edge"), ("idle-speed", "Fastest idle node"), ("random-edge", "Random edge"),
         ("random-device", "Random device"), ("own-device", "Own device")]


def by_rule(stage):
    out = ["| Rule | Low | Medium | High | $C_w$ |", "|---|---|---|---|---|"]
    for r, n in RULES:
        if (stage, r, "") in D:
            d = D[stage, r, ""]
            c = lambda k: "%.1f (%.1f–%.1f)" % (np.mean(L.v(d, k)), *T.boot(L.v(d, k)))
            out.append("| %s | %.1f | %s | %s | %s |" % (n, np.mean(L.v(d, "Low")), c("Medium"), c("High"), c("cw")))
    return "\n".join(out)


def every_condition():
    out = ["| Stage | Rule | Setting | Runs | Low | Medium | High | High within 60 s | $C_w$ | High on devices | on edge | on cloud |",
           "|" + "---|" * 12]
    for k in sorted(D, key=str):
        f = lambda x: "%.1f" % np.mean(L.v(D[k], x))
        out.append("| %s | %s | %s | %d | " % (k[0], k[1], k[2], len(D[k])) + " | ".join(f(x) for x in ("Low", "Medium", "High", "High_60s", "cw", "High_device", "High_edge", "High_cloud")) + " |")
    return "\n".join(out)


MODELS = [("logistic", "Logistic regression"), ("middle", "Middle network"), ("large, same inputs", "Largest network, pollutants only"),
          ("large", "Largest network, with weather")]


def models():
    d = pd.read_csv(os.path.join(L.H, "results", "models", "models_by_class.csv"))
    out = ["| Horizon (h) | Model | All hours | Low | Medium | High | Onset recall |", "|---|---|---|---|---|---|---|"]
    spread = lambda s: "%.3f" % s.mean() + (" (%.3f–%.3f)" % (s.min(), s.max()) if len(s) > 1 else "")
    for h in (1, 6, 12, 24):
        for m, n in MODELS:
            q = d[(d.horizon == h) & (d.model == m)]
            f, a = q.groupby("cls").f1.mean(), q[q.cls == "All"]
            out.append("| %d | %s | %s | %.3f | %.3f | %.3f | %s |" % (h, n, spread(a.f1), f.Low, f.Medium, f.High, spread(a.onset_recall)))
    return "\n".join(out)


if __name__ == "__main__":
    out = os.path.join(L.H, "results", "tables")
    os.makedirs(out, exist_ok=True)
    for name, text in (("table_5_models_by_class", models()), ("table_6_primary", by_rule("P")), ("table_7_contrasts", contrasts()), ("table_8_windows", windows()),
                       ("equal_deadlines", by_rule("U")), ("every_condition", every_condition())):
        with open(os.path.join(out, name + ".md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        print(name)
