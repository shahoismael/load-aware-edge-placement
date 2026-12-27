"""The six figures of the paper, from data/. Output: figures/Figure_N.eps and .png.

  python src/analysis/build_figures.py


Drawn at final width: 178 mm (double column) or 85 mm (single column).
Fonts: Arial, or Liberation Sans where Arial is missing.
"""
import csv
import os
import sys
from statistics import mean

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

import resultlib as R
sys.path.insert(0, os.path.join(R.ROOT, "src", "demand"))
import build_device_traces as D

OUT = R.FIGURES
MM = 1 / 25.4
DOUBLE, SINGLE = 178 * MM, 85 * MM
mpl.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans"],
    "mathtext.fontset": "custom", "mathtext.rm": "Liberation Sans", "mathtext.it": "Liberation Sans:italic",
    "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "legend.fontsize": 7.5, "axes.linewidth": 0.7, "lines.linewidth": 1.2, "lines.markersize": 4.5,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "ps.fonttype": 42, "axes.unicode_minus": True})
C = {"severity": ("#D55E00", "o", "-"), "offline": ("#666666", "x", ":"), "bounded": ("#CC79A7", "D", "-."),
     "escalation": ("#000000", "v", "--"), "priority": ("#0072B2", "s", "-"),
     "blind": ("#009E73", "^", "--"), "static": ("#B07700", "P", ":")}
N = {"severity": "Severity-pinned", "offline": "Offline plan", "bounded": "Bounded recourse",
     "escalation": "Unbounded escalation", "priority": "Severity-priority", "blind": "Load-aware", "static": "Static edge"}


def save(fig, n):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, "Figure_%d.eps" % n))
    fig.savefig(os.path.join(OUT, "Figure_%d.png" % n), dpi=600)
    plt.close(fig)
    print("Figure", n)


def letter(ax, s):
    ax.set_title("(%s)" % s, loc="left", fontweight="bold", fontsize=9, pad=5)


def fig1():
    w, h = 178, 62
    fig = plt.figure(figsize=(w * MM, h * MM))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis("off")
    bw, bh, y = 31, 21, 36
    xs = [15, 57, 104, 146]
    txt = [("Severity index", "percentile rank\nagainst a null"), ("Demand model", "1,000 correlated\ndevice streams"),
           ("Placement rule", "six rules\ncompared"), ("Execution", "mist, edge\nand cloud")]
    cols = ["#0072B2", "#009E73", "#D55E00", "#666666"]

    def box(x, y0, t, s, c):
        ax.add_patch(FancyBboxPatch((x, y0), bw, bh, boxstyle="round,pad=0,rounding_size=1.8", fc="white", ec=c, lw=1.3))
        ax.text(x + bw / 2, y0 + bh - 5, t, ha="center", va="center", fontsize=8.5, fontweight="bold")
        ax.text(x + bw / 2, y0 + 7.2, s, ha="center", va="center", fontsize=7.5, linespacing=1.25)

    def arrow(p, q, **k):
        ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", lw=1.1, color="black", shrinkA=0, shrinkB=0, mutation_scale=9, **k))
    for x, (t, s), c in zip(xs, txt, cols):
        box(x, y, t, s, c)
    m = y + bh / 2
    arrow((1.5, m), (xs[0], m)); ax.text(1, m + 2, "pollutant\nreadings", fontsize=7.5, va="bottom", ha="left", linespacing=1.15)
    arrow((xs[0] + bw, m), (xs[1], m)); ax.text((xs[0] + bw + xs[1]) / 2, m + 2, "class", fontsize=7.5, ha="center", va="bottom")
    arrow((xs[1] + bw, m), (xs[2], m)); ax.text((xs[1] + bw + xs[2]) / 2, m + 2, "tasks", fontsize=7.5, ha="center", va="bottom")
    arrow((xs[2] + bw, m), (xs[3], m)); ax.text((xs[2] + bw + xs[3]) / 2, m + 2, "node", fontsize=7.5, ha="center", va="bottom")
    # queue state back to the rule
    a, b, low = xs[3] + 6, xs[2] + bw / 2, 28.5
    ax.plot([a, a, b], [y, low, low], color="black", lw=1.1, ls=(0, (4, 2)))
    arrow((b, low), (b, y))
    ax.text((a + b) / 2, low - 1.3, "queue state", fontsize=7.5, ha="center", va="top")
    box(xs[3], 3, "Metrics", "completion by class,\n$C_w$, delivered F1", "#666666")
    arrow((xs[3] + 23, y), (xs[3] + 23, 3 + bh))
    save(fig, 1)


def fig2(rep=7):
    w = pd.read_csv(os.path.join(R.WINDOWS, "window_rep%02d.csv" % rep), index_col=0)
    sev = D.build(w, seed=1000 + rep)
    stored = pd.read_csv(os.path.join(R.WINDOWS, "device_tiers_rep%02d.csv" % rep), index_col=0)
    assert (D.to_tiers(sev).astype(str).values == stored.values).all()
    c = np.corrcoef(sev.values.T)[np.triu_indices(1000, 1)]
    fig, (a, b) = plt.subplots(1, 2, figsize=(DOUBLE, 62 * MM), layout="constrained")
    m = w.mean(axis=1).values
    a.plot(range(1, 61), m, color="#0072B2")
    for v, t in ((78, "High above 78"), (30, "Low up to 30")):
        a.axhline(v, color="black", lw=0.8, ls="--")
        a.text(60.8, v, t, fontsize=7.5, va="center", ha="left")
    a.set(xlim=(1, 60), ylim=(0, 100), xlabel="Hourly record in the window", ylabel="Mean severity of the 12 stations")
    a.set_xticks([1, 10, 20, 30, 40, 50, 60]); letter(a, "a")
    b.hist(c, bins=np.arange(0, 1.001, 0.025), color="#9CC9E8", edgecolor="#0072B2", lw=0.4, weights=np.full(len(c), 100 / len(c)))
    top = b.get_ylim()[1] * 1.17
    b.axvline(c.mean(), color="black", lw=1.2); b.axvline(0.757, color="#D55E00", lw=1.2, ls="--")
    b.text(c.mean() - 0.015, top * 0.97, "realised mean %.3f" % c.mean(), ha="right", va="top", fontsize=7.5)
    b.text(0.775, top * 0.97, "target 0.757", ha="left", va="top", fontsize=7.5, color="#B04A00")
    b.set(xlim=(0, 1), ylim=(0, top), xlabel="Correlation between two device streams", ylabel="Pairs of streams (%)"); letter(b, "b")
    print("  window", rep, "mean severity min %.1f max %.1f first>78 at %s last %.1f; r mean %.3f, 5-95%% %.2f-%.2f"
          % (m.min(), m.max(), np.where(m > 78)[0][:1] + 1, m[-1], c.mean(), *np.quantile(c, [.05, .95])))
    save(fig, 2)


def main():
    fig1(); fig2()
    with open(os.path.join(R.WINDOWS, "windows.csv"), encoding="utf-8") as f:
        share = [float(r["high"]) for r in csv.DictReader(f)]
    b = R.load("B1")["r025"]
    esc, bnd, b5 = R.load("B4")[""]["severity"], R.load("C")[""]["bounded"], R.load("B5")
    G = dict(b, bounded=bnd, escalation=esc)
    v = lambda p, k: [G[p][r][k] for r in range(12)]

    # 3: outcome by window and by class
    fig, (a, c) = plt.subplots(1, 2, figsize=(DOUBLE, 74 * MM), layout="constrained", gridspec_kw={"width_ratios": [1, 1.12]})
    for p in ("static", "blind", "priority", "severity"):
        col, mk, ls = C[p]
        a.plot(share, v(p, "high"), color=col, marker=mk, ls=ls, mfc="white" if p == "blind" else col, clip_on=False, zorder=5 if p == "blind" else 3)
    a.set(xlim=(-1.5, 72), ylim=(-3, 103), xlabel="High tasks in the window (% of tasks)", ylabel="High tasks completed (%)"); letter(a, "a")
    rules = ["priority", "blind", "static", "severity", "offline"]
    for i, k in enumerate(("low", "med", "high")):
        for j, p in enumerate(rules):
            col, mk, _ = C[p]; x = i + (j - 2) * 0.15
            c.errorbar(x, mean(v(p, k)), yerr=R.ci95(v(p, k)), color=col, marker=mk, ls="", mfc="white" if p == "blind" else col,
                       capsize=2, elinewidth=0.9, ms=5, label=N[p] if i == 0 else None, clip_on=False)
    c.set(xlim=(-0.5, 2.5), ylim=(-3, 103), ylabel="Tasks completed (%)", xlabel="Severity class")
    c.set_xticks([0, 1, 2], ["Low", "Medium", "High"]); letter(c, "b")
    fig.legend(*c.get_legend_handles_labels(), loc="outside lower center", ncol=5, handletextpad=0.3, columnspacing=1.6)
    save(fig, 3)

    # 4: correlation
    real = []
    for k in ("00", "035", "07", "085"):
        real.append(mean(float(np.corrcoef(pd.read_csv(os.path.join(R.TRACES, "device_severity_rho%s_d%d.csv" % (k, d)), index_col=0).values.T)
                               [np.triu_indices(1000, 1)].mean()) for d in range(3)))
    print("  realised correlation", [round(x, 3) for x in real])
    fig, a = plt.subplots(figsize=(SINGLE, 78 * MM), layout="constrained")
    for p in ("priority", "blind", "static", "severity", "offline"):
        col, mk, ls = C[p]
        y = [[b5[k][p][d]["cw"] for d in range(3)] for k in ("00", "035", "07", "085")]
        a.plot(real, [mean(q) for q in y], color=col, marker=mk, ls=ls, mfc="white" if p == "blind" else col, label=N[p], clip_on=False, zorder=5 if p == "blind" else 3)
        print("  draw spread", p, round(max(max(q) - min(q) for q in y), 2))
    a.set(xlim=(-0.02, 0.82), ylim=(40, 100), xlabel="Realised correlation between device streams", ylabel="Severity-weighted completion (%)")
    fig.legend(loc="outside lower center", ncol=2, columnspacing=1.4)
    save(fig, 4)

    # 5: recourse, one line per window
    order = ["escalation", "severity", "bounded", "blind"]
    lab = ["Unbounded\nescalation", "Pinned, no\nrecourse", "Bounded\nrecourse", "Load-aware\nrule"]
    fig, ax = plt.subplots(1, 2, figsize=(DOUBLE, 74 * MM), layout="constrained")
    for a, k, yl, s in ((ax[0], "high", "High tasks completed (%)", "a"), (ax[1], "cw", "Severity-weighted completion (%)", "b")):
        for r in range(12):
            a.plot(range(4), [G[p][r][k] for p in order], color="#A8A8A8", lw=0.7, zorder=1)
        for i, p in enumerate(order):
            col, mk, _ = C[p]
            a.plot([i] * 12, v(p, k), ls="", marker=mk, color=col, ms=4, mfc="white", mew=0.9, zorder=2, clip_on=False)
            a.plot([i - 0.2, i + 0.2], [mean(v(p, k))] * 2, color=col, lw=2.6, zorder=3)
        a.set(xlim=(-0.35, 3.35), ylim=(-3, 103), ylabel=yl); a.set_xticks(range(4), ["%s\nmean %.1f" % (t, mean(v(p, k))) for t, p in zip(lab, order)]); letter(a, s)
    save(fig, 5)

    # 6: what priority changes, and cloud capacity
    b2 = R.load("B2")
    fig, (a, c) = plt.subplots(1, 2, figsize=(DOUBLE, 74 * MM), layout="constrained")
    a.axhspan(-2, 2, color="#E4E4E4", lw=0, zorder=0); a.axhline(0, color="black", lw=0.7)
    for i, k in enumerate(("low", "med", "high")):
        d = [b["priority"][r][k] - b["blind"][r][k] for r in range(12)]
        a.plot(i + np.linspace(-0.22, 0.02, 12), d, ls="", marker="o", mfc="white", mec="#0072B2", ms=4, mew=0.9)
        a.errorbar(i + 0.2, mean(d), yerr=R.ci95(d), color="black", marker="s", ms=5, capsize=2.5, elinewidth=1)
        a.text(i + 0.2 if i else 0.27, mean(d) + (6 if i else 0), ("%+.1f" % mean(d)).replace("-", "\u2212"), fontsize=7.5, va="center", ha="center" if i else "left")
    a.text(2.62, -5, "grey: not material", fontsize=7.5, va="top", ha="right")
    a.set(xlim=(-0.45, 2.65), ylim=(-90, 25), ylabel="Severity-priority minus load-aware,\ntasks completed (points)", xlabel="Severity class")
    a.set_xticks([0, 1, 2], ["Low", "Medium", "High"]); letter(a, "a")
    x = [0.5, 1, 5, 100]
    for p in ("static", "priority", "blind", "severity"):
        col, mk, ls = C[p]
        y = [mean(g[p][r]["cw"] for r in range(12)) for g in (b2["0.005"], b, b2["0.05"], b2["1.0"])]
        c.plot(x, y, color=col, marker=mk, ls=ls, mfc="white" if p == "blind" else col, label=N[p], clip_on=False, zorder=5 if p == "blind" else 3)
    c.set_xscale("log"); c.set_xticks(x, ["0.5", "1", "5", "100"]); c.minorticks_off()
    c.set(ylim=(40, 102), xlabel="Cloud capacity (% of 200 cores, log scale)", ylabel="Severity-weighted completion (%)"); letter(c, "b")
    c.legend(loc="lower right")
    save(fig, 6)


if __name__ == "__main__":
    main()
