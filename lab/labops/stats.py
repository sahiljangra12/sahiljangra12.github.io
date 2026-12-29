"""Deterministic statistics used to re-check published numbers, written without third-party libraries.

tests/test_stats.py compares every function with scipy and with worked examples."""
import math


def _betacf(a, b, x):
    tiny = 1e-300
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1)
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 500):
        for num in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                    -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1.0 + num * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + num / c
            c = c if abs(c) > tiny else tiny
            step = c * d
            h *= step
        if abs(step - 1) < 1e-15:
            return h
    raise ArithmeticError('incomplete beta did not converge')


def betainc(a, b, x):
    """Regularized incomplete beta function I_x(a, b)."""
    if not 0 <= x <= 1:
        raise ValueError('x must be in [0, 1]')
    if x in (0, 1):
        return float(x)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def t_two_sided_p(t, df):
    return betainc(df / 2, 0.5, df / (df + t * t))


def t_critical(df, level=0.95):
    lo, hi = 0.0, 1e4
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if t_two_sided_p(mid, df) > 1 - level else (lo, mid)
    return (lo + hi) / 2


def mean_var(xs):
    n = len(xs)
    if n < 2:
        raise ValueError('need at least two observations')
    m = math.fsum(xs) / n
    return m, math.fsum((x - m) ** 2 for x in xs) / (n - 1)


def welch(a, b, level=0.95):
    """Difference in means a - b with unequal variances: estimate, interval, p value, degrees of freedom."""
    (ma, va), (mb, vb) = mean_var(a), mean_var(b)
    ea, eb = va / len(a), vb / len(b)
    if ea + eb == 0:
        raise ValueError('both groups are constant')
    se = math.sqrt(ea + eb)
    df = (ea + eb) ** 2 / (ea ** 2 / (len(a) - 1) + eb ** 2 / (len(b) - 1))
    d, k = ma - mb, t_critical(df, level)
    return {'diff': d, 'se': se, 'df': df, 'lo': d - k * se, 'hi': d + k * se, 'p': t_two_sided_p(d / se, df)}
