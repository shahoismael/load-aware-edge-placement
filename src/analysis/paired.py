"""Exact sign-flip test, bootstrap interval and Holm correction for paired windows."""
import itertools
import numpy as np
_S = {}
def signflip(d):
    d = np.asarray(d, float); n = len(d)
    if n not in _S: _S[n] = np.array(list(itertools.product((1, -1), repeat=n)), dtype=np.int8)
    m = np.abs(_S[n] @ d); return float((m >= abs(d.sum()) - 1e-9).mean())
def boot(d, seed=1, k=20000):
    d = np.asarray(d, float); r = np.random.default_rng(seed)
    m = d[r.integers(0, len(d), (k, len(d)))].mean(1); return np.quantile(m, [.025, .975])
def holm(p):
    o = np.argsort(p); out = np.empty(len(p)); prev = 0
    for i, j in enumerate(o): prev = max(prev, min(1, (len(p) - i) * p[j])); out[j] = prev
    return out
