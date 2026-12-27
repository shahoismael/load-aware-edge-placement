"""Student t p-value and Holm correction, without external packages."""
import math


def tcdf_p(t, df):
    """Two-sided p for Student t, via the incomplete beta continued fraction."""
    x = df / (df + t * t)
    a, b = df / 2.0, 0.5

    def betacf(a, b, x):
        tiny = 1e-300
        qab, qap, qam = a + b, a + 1.0, a - 1.0
        c, d = 1.0, 1.0 - qab * x / qap
        d = 1.0 / (d if abs(d) > tiny else tiny)
        h = d
        for m in range(1, 300):
            m2 = 2 * m
            aa = m * (b - m) * x / ((qam + m2) * (a + m2))
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + aa / c
            if abs(c) < tiny:
                c = tiny
            h *= d * c
            aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + aa / c
            if abs(c) < tiny:
                c = tiny
            de = d * c
            h *= de
            if abs(de - 1.0) < 3e-12:
                break
        return h

    lbeta = (math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b))
    if x <= 0:
        return 0.0
    front = math.exp(a * math.log(x) + b * math.log(1 - x) - lbeta) / a
    ib = front * betacf(a, b, x)
    return max(0.0, min(1.0, ib))


def holm(tests):
    order = sorted(range(len(tests)), key=lambda i: tests[i]["p"])
    m = len(tests)
    prev = 0.0
    for rank, i in enumerate(order):
        adj = min(1.0, (m - rank) * tests[i]["p"])
        adj = max(adj, prev)
        prev = adj
        tests[i]["p_holm"] = adj
    return tests
