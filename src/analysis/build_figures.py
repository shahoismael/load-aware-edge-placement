"""The six figures of the paper. Output: figures/Figure_N.eps and .png at final width.

  python src/analysis/build_figures.py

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

import counts as L
import paired as T
sys.path.insert(0, os.path.join(L.H, "src", "demand"))
import build_device_traces as B

OUT = os.path.join(L.H, "figures")
MM = 1 / 25.4
DOUBLE, SINGLE = 178 * MM, 85 * MM
mpl.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans"],
    "mathtext.fontset": "custom", "mathtext.rm": "Liberation Sans", "mathtext.it": "Liberation Sans:italic",
    "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "legend.fontsize": 7.5, "axes.linewidth": 0.7, "lines.linewidth": 1.2, "lines.markersize": 4.5,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "ps.fonttype": 42, "axes.unicode_minus": True})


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
           ("Placement rule", "14 rules\ncompared"), ("Execution", "devices, edge\nand cloud")]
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
    ax.text((a + b) / 2, low - 1.3, "unfinished work", fontsize=7.5, ha="center", va="top")
    box(xs[3], 3, "Metrics", "completion by class,\nlateness", "#666666")
    arrow((xs[3] + 23, y), (xs[3] + 23, 3 + bh))
    save(fig, 1)


def fig2(rep=7):
    w = pd.read_csv(os.path.join(os.path.join(L.H, "data", "windows"), "window_rep%02d.csv" % rep), index_col=0)
    sev = B.build(w, seed=1000 + rep)
    stored = pd.read_csv(os.path.join(os.path.join(L.H, "data", "windows"), "device_tiers_rep%02d.csv" % rep), index_col=0)
    assert (B.to_tiers(sev).astype(str).values == stored.values).all()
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



D = L.load(); P = lambda r, s="P", n="": D[s, r, n]
C = {"pinned": ("#D55E00", "o", "-"), "load-aware": ("#009E73", "^", "-"), "own-device": ("#666666", "x", ":"), "random-edge": ("#B07700", "P", ":"),
     "idle-speed": ("#CC79A7", "D", "-."), "no-devices": ("#0072B2", "s", "--"), "high-first": ("#0072B2", "s", "--"), "reserve": ("#CC79A7", "D", "-.")}
N = {"pinned": "Pinned", "load-aware": "Load-aware", "own-device": "Own device", "random-edge": "Random edge", "idle-speed": "Fastest idle node",
     "no-devices": "Load-aware, edge and cloud only", "high-first": "High-first queues", "reserve": "Reserved cloud"}
def line(a, x, y, r, **k):
    c, m, l = C[r]; a.plot(x, y, color=c, marker=m, ls=l, clip_on=False, label=k.pop("label", N[r]), **k)
def err(a, x, v, r, **k):
    c, m, _ = C[r]; lo, hi = T.boot(v); a.errorbar(x, mean(v), yerr=[[mean(v) - lo], [hi - mean(v)]], color=c, marker=m, ls="", capsize=2, elinewidth=.9, ms=5, clip_on=False, **k)
def fig3():
    share = [100 * P("pinned")[k]["High_gen"] / 240000 for k in range(12)]
    f, (a, b) = plt.subplots(1, 2, figsize=(DOUBLE, 80 * MM), layout="constrained", gridspec_kw=dict(width_ratios=[1, 1.15]))
    R = ["load-aware", "random-edge", "own-device", "idle-speed", "pinned"]
    for r in R: line(a, share, L.v(P(r), "High"), r)
    a.set(xlim=(-1.5, 72), ylim=(-3, 103), xlabel="High tasks in the window (% of tasks)", ylabel="High tasks completed (%)"); letter(a, "a")
    R = ["load-aware", "no-devices", "random-edge", "own-device", "idle-speed", "pinned"]
    for i, k in enumerate(("Low", "Medium", "High")):
        for j, r in enumerate(R): err(b, i + (j - 2.5) * .13, L.v(P(r), k), r, label=N[r] if i == 0 else None)
    b.set(xlim=(-.5, 2.5), ylim=(-3, 103), xlabel="Severity class", ylabel="Tasks completed (%)"); b.set_xticks([0, 1, 2], ["Low", "Medium", "High"]); letter(b, "b")
    f.legend(*b.get_legend_handles_labels(), loc="outside lower center", ncol=3, handletextpad=.4, columnspacing=1.6); save(f, 3)
def fig4():
    real = {}
    for r in csv.DictReader(open(os.path.join(L.H, "data", "correlation", "correlation.csv"))): real.setdefault((r["window"], round(float(r["rho"]) * 100)), []).append(float(r["realised"]))
    f, ax = plt.subplots(1, 3, figsize=(DOUBLE, 66 * MM), layout="constrained", sharey=True)
    for a, w, t, l in zip(ax, ("below", "near", "above"), ("High load 45–56% of capacity", "High load 71–83% of capacity", "High load 137–144% of capacity"), "abc"):
        x = [mean(real[w, q]) for q in (0, 35, 70, 85)]
        for r in ("load-aware", "pinned"):
            line(a, x, [mean(L.v(D["R", r, (w, q)], "High")) for q in (0, 35, 70, 85)], r)
            for q, xx in zip((0, 35, 70, 85), x): a.plot([xx] * 3, L.v(D["R", r, (w, q)], "High"), ls="", marker="_", color="black", ms=6, clip_on=False, zorder=5)
        a.set(xlim=(-.03, .93), ylim=(-3, 103), xlabel="Realised correlation"); a.set_title("(%s) %s" % (l, t), loc="left", fontsize=8)
    ax[0].set_ylabel("High tasks completed (%)"); f.legend(*ax[0].get_legend_handles_labels(), loc="outside lower center", ncol=2); save(f, 4)
def fig5():
    f, (a, b) = plt.subplots(1, 2, figsize=(DOUBLE, 76 * MM), layout="constrained")
    R = ["load-aware", "high-first", "reserve"]
    for i, (s, k) in enumerate((("P", "High"), ("U", "High"), ("P", "Medium"))):
        for j, r in enumerate(R): err(a, i + (j - 1) * .2, L.v(P(r, s), k), r, label=N[r] if i == 0 else None)
    a.axvline(1.5, color="#BBBBBB", lw=.7); a.set(xlim=(-.5, 2.5), ylim=(70, 101), ylabel="Tasks completed (%)"); a.set_xticks(range(3), ["High\n2.0 s", "High\n1.0 s", "Medium\n1.0 s"]); a.set_xlabel("Class and its deadline"); letter(a, "a"); a.legend(loc="lower left")
    x = [1, 2, 4, 6, 8, 10, 200]; g = lambda r, n: P(r) if n == 2 else D["K", r, n]
    q = range(7); line(b, q, [mean(L.v(g("pinned", n), "High")) for n in x], "pinned"); xi = [0, 1, 5, 6]; line(b, xi, [mean(L.v(g("load-aware", x[i]), "High")) for i in xi], "load-aware")
    b.axvline(3 + (6.667 - 6) / 2, color="black", ls="--", lw=.9); b.text(3.42, 30, "6.7 cores:\npeak load\n= capacity", fontsize=7.5, va="center")
    b.set(xlim=(-.3, 6.3), ylim=(-3, 103), xlabel="Cloud cores", ylabel="High tasks completed (%)"); b.set_xticks(q, [str(n) for n in x]); letter(b, "b"); b.legend(loc="lower right"); save(f, 5)


def fig6():
    f, (a, b) = plt.subplots(1, 2, figsize=(DOUBLE, 74 * MM), layout="constrained")
    x = [0, 1, 2]
    for r in ("load-aware", "no-devices"):
        for i, d in zip(x, (P(r), D["T", r, 10.], D["T", r, 60.])): err(a, i + (-.06 if r == "load-aware" else .06), L.v(d, "High"), r, label=N[r] if i == 0 else None)
        c = C[r]; a.plot([i + (-.06 if r == "load-aware" else .06) for i in x], [mean(L.v(d, "High")) for d in (P(r), D["T", r, 10.], D["T", r, 60.])], color=c[0], ls=c[2], lw=1)
    for r, dy in (("random-edge", 1.6), ("own-device", -1.8)):
        m = mean(L.v(P(r), "High")); a.axhline(m, color=C[r][0], ls=":", lw=1.1); a.text(2.38, m + dy * .75, N[r], fontsize=7.5, ha="right", va="center")
    a.set(xlim=(-.4, 2.4), ylim=(65, 101), xlabel="Reuse of one load reading (s)", ylabel="High tasks completed (%)"); a.set_xticks(x, ["0", "10", "60"]); letter(a, "a"); a.legend(loc="lower left")
    s = [1, 10, 100]; y = [L.v(d, "High") for d in (D["S", "load-aware", .01], D["S", "load-aware", .1], P("load-aware"))]; z = [L.v(d, "Medium") for d in (D["S", "load-aware", .01], D["S", "load-aware", .1], P("load-aware"))]
    for v, m, c, n in ((y, "^", "#009E73", "High"), (z, "s", "#0072B2", "Medium")):
        lo = [mean(q) - T.boot(q)[0] for q in v]; hi = [T.boot(q)[1] - mean(q) for q in v]; b.errorbar(s, [mean(q) for q in v], yerr=[lo, hi], color=c, marker=m, capsize=2, label=n, clip_on=False)
    b.set_xscale("log"); b.set_xticks(s, ["1", "10", "100"]); b.minorticks_off(); b.set(ylim=(65, 101), xlim=(.8, 125), xlabel="Devices that run tasks of others (%, log scale)", ylabel="Tasks completed, load-aware rule (%)"); letter(b, "b"); b.legend(loc="lower right"); save(f, 6)


if __name__ == "__main__":
    fig1(); fig2(); fig3(); fig4(); fig5(); fig6()
