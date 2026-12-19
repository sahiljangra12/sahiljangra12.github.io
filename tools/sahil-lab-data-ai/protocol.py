"""The on-device chat protocol of Data AI Studio, in Python.

Everything here mirrors docs/data-ai-studio/assets/chat.js so that the model is trained on exactly what it will see in
the browser:

- LOCAL_SYSTEM(...)   the system prompt of localTurn (chat.js, "the on-device model")
- brief(...)          the description of the table that ends that prompt (chat.js, brief())
- the four table tools the on-device model may CALL: aggregate, get_rows, run_test, show_chart, returning the same
  JSON shapes as chat.js
- js_json(...)        JSON written the way the browser's JSON.stringify writes it (1234570, not 1234570.0)
- RESULT_SUFFIX       the line the page adds after every RESULT

If chat.js changes its prompt or a tool's result, change it here too: tools/sahil-lab-data-ai/check_protocol.py fails
when the two drift apart.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

import numpy as np
from scipy import stats as sps

# ---------------------------------------------------------------- numbers as the browser writes them
def prec(v, p=6):
    """JavaScript's +(+v).toPrecision(p)."""
    if v is None:
        return None
    v = float(v)
    if not math.isfinite(v):
        return None
    if v == 0:
        return 0
    return float(f"{v:.{p}g}")


def js_num(v):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, np.integer)):
        return int(v)
    v = float(v)
    if math.isfinite(v) and v == int(v) and abs(v) < 1e21:
        return int(v)
    return v


def _js(o):
    if isinstance(o, dict):
        return {k: _js(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_js(v) for v in o]
    if isinstance(o, (float, int, np.floating, np.integer)) and not isinstance(o, bool):
        return js_num(o)
    return o


def js_number(x: float) -> str:
    """Number.prototype.toString in JavaScript: plain digits from 1e-6 up to 1e21, otherwise 1.5e-7 or 1.5e+21."""
    r = repr(float(x))
    if "e" not in r:
        return r[:-2] if r.endswith(".0") else r
    if 1e-6 <= abs(x) < 1e21:
        s = format(Decimal(r), "f")
        return s.rstrip("0").rstrip(".") if "." in s else s
    mant, exp = r.split("e")
    return f"{mant}e{exp[0]}{int(exp[1:])}"


_EXP = re.compile(r'(?<![\w."])-?\d+(?:\.\d+)?e[+-]\d+(?![\w"])')


def js_json(o) -> str:
    """JSON.stringify(o): no spaces, integers without .0, numbers written as JavaScript writes them."""
    s = json.dumps(_js(o), separators=(",", ":"), ensure_ascii=False)
    return _EXP.sub(lambda m: js_number(float(m.group(0))), s)


def pfix(p):
    return "< 0.0001" if p < 0.0001 else prec(p, 3)


def round6(v):
    return prec(v, 6)


def group_label(v):
    """String(v) for a number group key, as groupKey() in analyse.js."""
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


# ---------------------------------------------------------------- the table
@dataclass
class Col:
    name: str
    kind: str                      # num | cat | date | text
    v: list                        # num: float (nan for empty); date: ms since 1970 (nan for empty); cat/text: str or None
    year_like: bool = False
    id_like: bool = False

    @property
    def missing(self):
        if self.kind in ("num", "date"):
            return int(sum(1 for x in self.v if x != x))
        return int(sum(1 for x in self.v if x is None or x == ""))


@dataclass
class Table:
    name: str
    cols: list
    format: str = "CSV"
    n: int = field(init=False)

    def __post_init__(self):
        self.n = len(self.cols[0].v)

    def col(self, name):
        if name is None:
            return None
        for c in self.cols:
            if c.name == name:
                return c
        low = str(name).strip().lower()
        for c in self.cols:
            if c.name.lower() == low:
                return c
        return None


class ToolError(Exception):
    pass


KIND_WORD = {"num": "numbers", "date": "dates"}


def need(T: Table, name, what=None) -> Col:
    c = T.col(name)
    if c is None:
        raise ToolError(f'There is no column called "{name}". The columns are: {", ".join(x.name for x in T.cols)}.')
    if what and c.kind not in what:
        raise ToolError(f'"{c.name}" holds {KIND_WORD.get(c.kind, "text")}, which does not suit this.')
    return c


def val(c: Col, i):
    x = c.v[i]
    if c.kind in ("num", "date"):
        return None if x != x else x
    return x


def date_text(ms):
    d = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
    return d.strftime("%Y-%m-%d") if d.strftime("%H:%M:%S") == "00:00:00" else d.strftime("%Y-%m-%d %H:%M")


def shown(c: Col, i):
    x = c.v[i]
    if c.kind == "num":
        return "" if x != x else x
    if c.kind == "date":
        return "" if x != x else date_text(x)
    return "" if x is None else x


def out(c: Col, i):
    v = shown(c, i)
    if v == "":
        return None
    if isinstance(v, (float, int)):
        return prec(v, 8)
    return v


def group_key(c: Col, i):
    if c.kind == "num":
        return None if c.v[i] != c.v[i] else group_label(c.v[i])
    return c.v[i]


# ---------------------------------------------------------------- column profiles (analyse.js)
def profile(c: Col):
    vals = [x for x in c.v if (x == x if c.kind in ("num", "date") else (x is not None and x != ""))]
    p = {"n": len(vals), "unique": len(set(vals))}
    if not vals:
        return p
    if c.kind in ("num", "date"):
        a = np.sort(np.array(vals, dtype=float))
        p.update(min=a[0], max=a[-1], median=float(np.median(a)), mean=float(a.mean()),
                 q1=float(np.quantile(a, 0.25)), q3=float(np.quantile(a, 0.75)), sd=float(a.std(ddof=1)) if len(a) > 1 else 0.0)
    else:
        counts = {}
        for x in vals:
            counts[x] = counts.get(x, 0) + 1
        p["top"] = sorted(counts.items(), key=lambda kv: (-kv[1], vals.index(kv[0])))
    return p


def col_profile(c: Col):
    p = profile(c)
    o = {"name": c.name, "type": {"num": "number", "date": "date", "cat": "category", "text": "text"}[c.kind],
         "filled": len(c.v) - c.missing, "empty": c.missing}
    if not p["n"]:
        return o
    if c.kind == "num":
        o.update(min=round6(p["min"]), q1=round6(p["q1"]), median=round6(p["median"]), mean=round6(p["mean"]),
                 q3=round6(p["q3"]), max=round6(p["max"]), sd=round6(p["sd"]), distinct=p["unique"])
        if c.year_like:
            o["looks_like"] = "year"
        elif c.id_like:
            o["looks_like"] = "identifier"
    elif c.kind == "date":
        o.update({"from": date_text(p["min"]), "to": date_text(p["max"]), "distinct": p["unique"]})
    else:
        o.update(distinct=p["unique"], most_common=[[k if len(k) <= 60 else k[:59] + "…", n] for k, n in p["top"][:8]])
    return o


def fmt_int(n):
    return f"{n:,}"


def brief(T: Table) -> str:
    lines = [f"Table: {fmt_int(T.n)} rows, {len(T.cols)} columns{', ' + T.format if T.format else ''}.", "Columns (name: type; profile):"]
    for c in T.cols:
        o = col_profile(c)
        if c.kind == "num":
            extra = f"min {_tpl(o.get('min'))}, median {_tpl(o.get('median'))}, mean {_tpl(o.get('mean'))}, max {_tpl(o.get('max'))}" + (f", looks like {o['looks_like']}" if o.get("looks_like") else "")
        elif c.kind == "date":
            extra = f"{o.get('from')} to {o.get('to')}"
        elif o.get("most_common"):
            extra = f"{o['distinct']} distinct; e.g. " + "; ".join(x[0] for x in o["most_common"][:4])
        else:
            extra = "empty"
        lines.append(f"- {c.name}: {o['type']}, {o['empty']} empty; {extra}")
    lines.append("First rows:")
    for i in range(min(4, T.n)):
        lines.append(", ".join(f"{c.name}={str(_js_str(shown(c, i)))[:30]}" for c in T.cols[:14]))
    s = "\n".join(lines)
    if len(s) > 8800:
        s = s[:8700] + "\n(more columns: use describe_columns)"
    return s


def _tpl(v):
    """A number put into a JavaScript template string: ${v}."""
    return "undefined" if v is None else _js_str(v)


def _js_str(v):
    """String(v) in JavaScript, for a cell shown in the brief."""
    if isinstance(v, (float, int, np.floating, np.integer)) and not isinstance(v, bool):
        v = float(v)
        return str(int(v)) if v == int(v) and abs(v) < 1e21 else js_number(v)
    return str(v)


# ---------------------------------------------------------------- the system prompt (chat.js, LOCAL_SYSTEM("table"))
def LOCAL_SYSTEM(T: Table) -> str:
    return f'''You are Data AI, answering questions about the visitor's own table "{T.name}". You run on their device.

To read the file, reply with one line and nothing else:
CALL {{"tool":"NAME","args":{{...}}}}
You then get a line starting with RESULT. Tools:
- aggregate {{"stat":"mean","measure":"column","group_by":"column"}} : stat is count, sum, mean, median, min, max. group_by is optional
- get_rows {{"sort_by":"column","order":"top","n":5,"columns":["a","b"]}} : rows, highest first. order "bottom" for lowest
- run_test {{"test":"relationship","y":"column","x":"column"}} : test is relationship, compare_groups (x = group column) or trend (x = date or year column)
- show_chart {{"kind":"bar","group_by":"column","y":"column","stat":"mean"}} : kind is bar, line (x = date or year column), scatter (y and x) or histogram (y)

Rules:
- Read the file with a tool before giving any figure or quotation. Copy figures exactly from RESULT.
- Column names must be written exactly as listed below.
- When you have what you need, answer in under 100 words, plain text, the direct answer first. Put ** around key numbers.

{brief(T)[:2600]}'''


RESULT_SUFFIX = "\nIf this is enough, write the answer now. Otherwise send one more CALL line."


def result_message(res) -> str:
    return f"RESULT {js_json(res)[:1800]}{RESULT_SUFFIX}"


def call_text(tool, args) -> str:
    return "CALL " + js_json({"tool": tool, "args": args})


# ---------------------------------------------------------------- the tools (chat.js)
def stat_of(stat, xs):
    if stat == "count":
        return len(xs)
    if not xs:
        return None
    if stat == "distinct":
        return len(set(xs))
    a = np.sort(np.array(xs, dtype=float))
    return {"sum": lambda: float(a.sum()), "mean": lambda: float(a.mean()), "median": lambda: float(np.median(a)),
            "min": lambda: float(a[0]), "max": lambda: float(a[-1]),
            "sd": lambda: float(a.std(ddof=1)) if len(a) > 1 else 0.0}.get(stat, lambda: None)()


def bucket_of(ms, b):
    s = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
    return s[:4] if b == "year" else s[:7] if b == "month" else s


def group_rows(T, idx, gname, bucket=None):
    g = need(T, gname)
    is_time = g.kind == "date" or (g.kind == "num" and g.year_like)
    m = {}
    if g.kind == "date":
        p = profile(g)
        span = p["max"] - p["min"] if p["n"] else 0
        bucket = bucket or ("year" if span > 3 * 365 * 864e5 else "month" if span > 90 * 864e5 else "day")
    for i in idx:
        if g.kind == "date":
            k = None if g.v[i] != g.v[i] else bucket_of(g.v[i], bucket)
        else:
            k = group_key(g, i)
        if k is None:
            continue
        m.setdefault(k, []).append(i)
    return g, m, is_time


def aggregate(T, a):
    stat = a.get("stat") or "count"
    idx = list(range(T.n))
    m = need(T, a["measure"], None if stat in ("distinct", "count") else ["num", "date"]) if a.get("measure") else None
    if not m and stat != "count":
        raise ToolError(f'"{stat}" needs a measure column.')
    vals = (lambda rows: [val(m, i) for i in rows if val(m, i) is not None]) if m else (lambda rows: rows)
    if not a.get("group_by"):
        r = {"stat": stat, "measure": m.name if m else None, "rows_matched": len(idx), "value": round6(stat_of(stat, vals(idx)))}
        if m and m.kind == "date" and stat in ("min", "max", "median"):
            r["as_date"] = date_text(stat_of(stat, vals(idx)))
        return r
    g, groups, is_time = group_rows(T, idx, a["group_by"], a.get("time_bucket"))
    lst = [{"group": k, "value": round6(stat_of(stat, vals(rows))), "rows": len(rows)} for k, rows in groups.items()]
    lst = [x for x in lst if x["value"] is not None]
    if is_time:
        lst.sort(key=lambda x: x["group"])
    else:
        lst.sort(key=lambda x: x["value"], reverse=a.get("order") != "bottom")
    n = max(1, min(60 if is_time else 40, a.get("n") or (60 if is_time else 15)))
    total = len(lst)
    if is_time and total > n:
        step = total / n
        lst = [lst[int(i * step)] for i in range(n)] + [lst[-1]]
    else:
        lst = lst[:n]
    return {"stat": stat, "measure": m.name if m else None, "group_by": g.name, "rows_matched": len(idx), "groups_total": total, "groups": lst}


def get_rows(T, a):
    idx = list(range(T.n))
    matched = len(idx)
    if a.get("sort_by"):
        c = need(T, a["sort_by"])
        idx = [i for i in idx if val(c, i) is not None]
        idx.sort(key=lambda i: val(c, i), reverse=a.get("order") != "bottom")
    cs = [need(T, n) for n in a["columns"]] if a.get("columns") else T.cols[:12]
    n = max(1, min(25, a.get("n") or 10))
    rows = [dict([("row", i + 1)] + [(c.name, out(c, i)) for c in cs]) for i in idx[:n]]
    r = {"rows_matched": matched, "columns": [c.name for c in cs], "rows": rows}
    if len(T.cols) > len(cs) and not a.get("columns"):
        r["note"] = f"First 12 of {len(T.cols)} columns; name the columns wanted to see others."
    return r


def pairs(T, a: Col, b: Col):
    xs, ys, rows = [], [], []
    for i in range(T.n):
        x, y = val(a, i), val(b, i)
        if x is not None and y is not None:
            xs.append(x); ys.append(y); rows.append(i)
    return xs, ys, rows


def _ols(y, x):
    X = np.column_stack([np.ones(len(x)), x])
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ b
    r2 = 1 - (res @ res) / ((y - y.mean()) @ (y - y.mean())) if len(y) > 1 and y.std() > 0 else 0.0
    return b, r2


def _mann_kendall(y):
    n = len(y)
    s = 0
    for i in range(n - 1):
        s += np.sign(y[i + 1:] - y[i]).sum()
    _, ties = np.unique(y, return_counts=True)
    var = (n * (n - 1) * (2 * n + 5) - sum(t * (t - 1) * (2 * t + 5) for t in ties if t > 1)) / 18
    z = (s - np.sign(s)) / math.sqrt(var) if s != 0 else 0.0
    p = min(1.0, 2 * sps.norm.sf(abs(z)))
    tau = s / (n * (n - 1) / 2)
    return tau, p


def run_test(T, a):
    t = a.get("test")
    if t == "relationship":
        y, x = need(T, a.get("y"), ["num"]), need(T, a.get("x"), ["num"])
        xs, ys, _ = pairs(T, x, y)
        if len(xs) < 5:
            raise ToolError("Fewer than five rows have both values.")
        xs_, ys_ = np.array(xs, float), np.array(ys, float)
        pr = sps.pearsonr(xs_, ys_)
        ci = pr.confidence_interval(0.95) if hasattr(pr, "confidence_interval") else (float("nan"), float("nan"))
        sp = sps.spearmanr(xs_, ys_)
        b, r2 = _ols(ys_, xs_)
        return {"test": "Pearson and Spearman correlation, straight-line fit", "rows_used": len(xs), "pearson_r": round6(pr.statistic),
                "pearson_p": pfix(pr.pvalue), "r_95_range": [round6(ci[0]), round6(ci[1])], "spearman_rho": round6(sp.statistic),
                "spearman_p": pfix(sp.pvalue), "slope": round6(b[1]), "slope_meaning": f"{y.name} changes by this much for each 1 more of {x.name}",
                "intercept": round6(b[0]), "r_squared": round6(r2)}
    if t == "compare_groups":
        y = need(T, a.get("y"), ["num"])
        g, m, _ = group_rows(T, range(T.n), a.get("x"))
        groups = [{"name": k, "values": [val(y, i) for i in rows if val(y, i) is not None]} for k, rows in m.items()]
        groups = [x for x in groups if len(x["values"]) >= 2]
        groups.sort(key=lambda x: -float(np.median(x["values"])))
        if len(groups) < 2:
            raise ToolError(f'"{g.name}" needs at least two groups with two or more values.')
        if len(groups) > 30:
            raise ToolError(f'"{g.name}" has {len(groups)} groups, too many to compare at once.')
        summary = [{"group": x["name"], "rows": len(x["values"]), "mean": round6(np.mean(x["values"])), "median": round6(np.median(x["values"]))} for x in groups[:12]]
        if len(groups) == 2:
            a0, a1 = np.array(groups[0]["values"]), np.array(groups[1]["values"])
            w = sps.ttest_ind(a0, a1, equal_var=False)
            diff = a0.mean() - a1.mean()
            se = math.sqrt(a0.var(ddof=1) / len(a0) + a1.var(ddof=1) / len(a1))
            dfw = w.df if hasattr(w, "df") else len(a0) + len(a1) - 2
            tq = sps.t.ppf(0.975, dfw)
            sp_ = math.sqrt(((len(a0) - 1) * a0.var(ddof=1) + (len(a1) - 1) * a1.var(ddof=1)) / (len(a0) + len(a1) - 2))
            mw = sps.mannwhitneyu(a0, a1, alternative="two-sided")
            return {"test": "Welch t-test and Mann-Whitney U", "groups": summary, "difference_in_means": round6(diff),
                    "diff_95_range": [round6(diff - tq * se), round6(diff + tq * se)], "welch_p": pfix(w.pvalue),
                    "cohens_d": round6(diff / sp_ if sp_ else 0), "mann_whitney_p": pfix(mw.pvalue),
                    "note": "Use the Mann-Whitney result when a group is small (under 30) or lopsided."}
        vals = [np.array(x["values"]) for x in groups]
        an = sps.f_oneway(*vals)
        allv = np.concatenate(vals)
        ssb = sum(len(v) * (v.mean() - allv.mean()) ** 2 for v in vals)
        sst = ((allv - allv.mean()) ** 2).sum()
        kw = sps.kruskal(*vals)
        return {"test": "One-way ANOVA and Kruskal-Wallis", "groups": summary, "groups_total": len(groups), "anova_F": round6(an.statistic),
                "anova_p": pfix(an.pvalue), "eta_squared": round6(ssb / sst if sst else 0), "kruskal_H": round6(kw.statistic), "kruskal_p": pfix(kw.pvalue)}
    if t == "trend":
        y, x = need(T, a.get("y"), ["num"]), need(T, a.get("x"), ["num", "date"])
        xs, ys, _ = pairs(T, x, y)
        if len(xs) < 5:
            raise ToolError("Fewer than five rows have both values.")
        order = sorted(range(len(xs)), key=lambda i: xs[i])
        tx = np.array([(xs[i] / (365.25 * 864e5) if x.kind == "date" else xs[i]) for i in order], float)
        ty = np.array([ys[i] for i in order], float)
        tau, p = _mann_kendall(ty)
        ts = sps.theilslopes(ty, tx)
        return {"test": "Mann-Kendall trend test and Theil-Sen slope", "rows_used": len(ty),
                "direction": ("rising" if tau > 0 else "falling") if p < 0.05 else "no clear trend", "kendall_tau": round6(tau), "p": pfix(p),
                "slope_per": "year" if x.kind == "date" else f"1 of {x.name}", "slope": round6(ts.slope),
                "slope_95_range": [round6(ts.low_slope), round6(ts.high_slope)], "first": round6(ty[0]), "last": round6(ty[-1])}
    raise ToolError("Unknown test.")


def show_chart(T, a):
    kind = a.get("kind")
    if kind == "histogram":
        y = need(T, a.get("y"), ["num"])
        vs = sorted(val(y, i) for i in range(T.n) if val(y, i) is not None)
        return {"drawn": "histogram", "column": y.name, "values": len(vs), "min": round6(vs[0]), "median": round6(float(np.median(vs))), "max": round6(vs[-1])}
    if kind == "scatter":
        y, x = need(T, a.get("y"), ["num"]), need(T, a.get("x"), ["num"])
        xs, ys, _ = pairs(T, x, y)
        r = {"drawn": "scatter", "rows": len(xs)}
        if len(xs) > 2:
            b, _ = _ols(np.array(ys, float), np.array(xs, float))
            r.update(r=round6(sps.pearsonr(xs, ys).statistic), slope=round6(b[1]))
        return r
    if kind == "line":
        xname = a.get("x") or next((c.name for c in T.cols if c.kind == "date" or (c.kind == "num" and c.year_like)), None)
        x = need(T, xname, ["num", "date"])
        stat = a.get("stat") or ("mean" if a.get("y") else "count")
        r = aggregate(T, {"stat": stat, "measure": a.get("y"), "group_by": x.name, "n": 400})
        g = r["groups"]
        return {"drawn": "line", "periods": r["groups_total"], "first": g[0], "last": g[-1],
                "highest": max(g, key=lambda q: q["value"]), "lowest": min(g, key=lambda q: q["value"])}
    stat = a.get("stat") or ("sum" if a.get("y") else "count")
    gb = a.get("group_by") or a.get("x") or next((c.name for c in T.cols if c.kind == "cat"), None)
    r = aggregate(T, {"stat": stat, "measure": a.get("y"), "group_by": gb, "n": min(25, a.get("n") or 15), "order": a.get("order")})
    return {"drawn": "bar", "groups_total": r["groups_total"], "groups": r["groups"][:10]}


TOOLS = {"aggregate": aggregate, "get_rows": get_rows, "run_test": run_test, "show_chart": show_chart}


def run_tool(T, name, args):
    if name not in TOOLS:
        return {"error": f"That tool is not for this table."}
    try:
        return TOOLS[name](T, args or {})
    except ToolError as e:
        return {"error": str(e)}
    except Exception:                                   # a malformed request from the model
        return {"error": "That could not be worked out."}


# ---------------------------------------------------------------- reading the model's reply (brain-local.js)
CALL_START = re.compile(r"^(CALL\b|`{0,3}\s*(json)?\s*\{|\{)", re.I)


def parse_call(text):
    s = text.strip()
    if not CALL_START.match(s):
        return None
    a = s.find("{")
    if a < 0:
        return None
    depth, in_str, end, i = 0, False, -1, a
    while i < len(s):
        ch = s[i]
        if in_str:
            if ch == "\\":
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i
                break
        i += 1
    if end < 0:
        return None
    try:
        o = json.loads(s[a:end + 1])
    except Exception:
        return None
    tool = o.get("tool") or o.get("name") or o.get("function")
    args = o.get("args") or o.get("arguments") or o.get("parameters") or {}
    return {"tool": tool, "args": args} if isinstance(tool, str) and isinstance(args, dict) else None


NUM_RE = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\w])")
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"


def numbers(text):
    t = re.sub(r"\d{4}-\d{2}-\d{2}(T[\d:.]+Z?)?|\b\d{1,2}:\d{2}(:\d{2})?\b|https?://\S+", " ", str(text))
    t = re.sub(rf"\b\d{{1,2}}(st|nd|rd|th)?\s+({MONTHS})\b", " ", t)
    t = re.sub(r"(?m)^\s*\d+[.)]\s", " ", t)
    res = []
    for m in NUM_RE.finditer(t):
        raw = m.group(0).replace(",", "").lstrip("-")
        try:
            x = float(raw)
        except ValueError:
            continue
        res.append((x, len(raw.split(".")[1]) if "." in raw else 0))
    return res


def plain(n):
    x, dec = n
    return dec == 0 and (x <= 12 or 1800 <= x <= 2100)


def ungrounded(text, evidence):
    seen = list({n[0] for n in numbers(evidence)})
    bad = []
    for n in numbers(text):
        if plain(n):
            continue
        x, dec = n
        tol = 0.5 * 10 ** (-dec) + 1e-9
        if not any(abs(e / k - x) <= tol for e in seen for k in (1, 1e3, 1e6, 1e9, 1e12, 0.01)):
            bad.append(str(x))
    return sorted(set(bad))
