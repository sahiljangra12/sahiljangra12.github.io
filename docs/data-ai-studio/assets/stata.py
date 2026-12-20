"""Data AI Studio: Stata commands, run in the browser on the open table.

Loaded by py-worker.js after engine.py, as a module of its own that is handed engine.py's NS (the table is NS["df"]),
STATE, _finger and _tidy. stata_run(text) runs
one or more commands and returns JSON: {"out": text in Stata's layout, "graphs": [...], "table_changed": {...} or absent}.
It understands the everyday commands of a Stata session (help lists them), panel models included (xtset, xtreg with
fe, re and be, areg, reghdfe): describe, summarize, tabulate, list, count,
generate, replace, egen, drop, keep, rename, sort, gsort, order, label variable, encode, decode, destring, tostring,
recode, collapse, duplicates, sample, preserve and restore, regress, logit, logistic, probit, poisson, predict, test,
ttest, correlate, pwcorr, tabstat, oneway, anova, margins, stset, sts, stcox, mixed, svyset, svy:, histogram, scatter, twoway, graph bar and box, display, set seed and
by/bysort prefixes, with if and in qualifiers, varlist wildcards (x*, a-c), factor variables (i.region) and weights.
"""
import json as _json
import math as _math
import re as _re
import numpy as _np
import pandas as _pd

_ST = {"est": None, "labels": {}, "preserved": None, "seed": None, "graphs": []}
_LINE = "-" * 78


class StataError(Exception):
    def __init__(self, msg, code=198):
        super().__init__(msg)
        self.code = code


# ------------------------------------------------------------------ numbers in Stata's style
def _g(x, w=9):
    """a number the way Stata's %9.0g shows it: up to 7 significant digits, no leading zero"""
    if x is None or (isinstance(x, float) and _math.isnan(x)):
        return ".".rjust(w)
    if isinstance(x, (int, _np.integer)) or (float(x).is_integer() and abs(x) < 1e9):
        s = str(int(x))
    else:
        x = float(x)
        a = abs(x)
        if a >= 1e7 or a < 1e-4:
            s = f"{x:.3e}".replace("e+0", "e+").replace("e-0", "e-")
        else:
            digits = max(0, 7 - (int(_math.floor(_math.log10(a))) + 1 if a >= 1 else 0))
            s = f"{x:.{min(digits, 7)}f}"
            if "." in s:
                s = s.rstrip("0").rstrip(".")
            if s.startswith("0."):
                s = s[1:]
            elif s.startswith("-0."):
                s = "-" + s[2:]
    return s.rjust(w)


def _f(x, dec=4, w=9):
    if x is None or (isinstance(x, float) and _math.isnan(x)):
        return ".".rjust(w)
    return f"{x:.{dec}f}".rjust(w)


def _p(x, w=8):
    return ("." if x is None or _math.isnan(x) else f"{x:.3f}").rjust(w)


def _name(s, w=12):
    s = str(s)
    return (s if len(s) <= w else s[: w - 2] + "~" + s[-1]).rjust(w)


def _df():
    df = NS.get("df")  # noqa: F821 (engine.py)
    if not isinstance(df, _pd.DataFrame):
        raise StataError("no variables defined", 111)
    return df


def _set(df):
    NS["df"] = df  # noqa: F821


# ------------------------------------------------------------------ variable lists
def _vars(spec, df, allow_new=False, one=False):
    cols = list(map(str, df.columns))
    out = []
    for tok in spec.split():
        if tok in ("_all", "*"):
            out += cols
            continue
        if "-" in tok and not tok.startswith("-"):
            a, b = tok.split("-", 1)
            a, b = _unab(a, cols), _unab(b, cols)
            i, j = cols.index(a), cols.index(b)
            out += cols[min(i, j): max(i, j) + 1]
            continue
        if any(ch in tok for ch in "*?~"):
            rx = _re.compile("^" + _re.escape(tok).replace(r"\*", ".*").replace(r"\?", ".").replace("~", ".*") + "$")
            hit = [c for c in cols if rx.match(c)]
            if not hit:
                raise StataError(f"variable {tok} not found", 111)
            out += hit
            continue
        if tok in cols:
            out.append(tok)
        elif allow_new:
            out.append(tok)
        else:
            out.append(_unab(tok, cols))
    if one and len(out) != 1:
        raise StataError("too many variables specified" if out else "varlist required", 103 if out else 100)
    seen = set()
    return [c for c in out if not (c in seen or seen.add(c))]


def _unab(tok, cols):
    if tok in cols:
        return tok
    low = [c for c in cols if c.lower() == tok.lower()]
    if len(low) == 1:
        return low[0]
    pre = [c for c in cols if c.startswith(tok)]
    if len(pre) == 1:
        return pre[0]
    if len(pre) > 1:
        raise StataError(f"{tok} ambiguous abbreviation", 111)
    raise StataError(f"variable {tok} not found", 111)


# ------------------------------------------------------------------ expressions
_TOK = _re.compile(r'\s*(?:(?P<num>\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)|(?P<str>"[^"]*"|`"[^"]*"\')|(?P<miss>\.[a-z]?)(?![\w])|(?P<name>[A-Za-z_][A-Za-z0-9_]*)|(?P<op>==|!=|~=|>=|<=|[-+*/^<>&|!~(),\[\]=]))')


def _tokens(s):
    out, i = [], 0
    s = s.strip()
    while i < len(s):
        m = _TOK.match(s, i)
        if not m or m.end() == i:
            if s[i:].strip() == "":
                break
            raise StataError(f"invalid syntax near '{s[i:i+12]}'")
        i = m.end()
        kind = m.lastgroup
        v = m.group(kind)
        out.append((kind, v))
    return out


class _Expr:
    """Stata expression -> pandas values. Missing (.) sorts above every number, as in Stata."""

    def __init__(self, text, df, n_offset=None, group=None):
        self.t = _tokens(text)
        self.p = 0
        self.df = df
        self.group = group      # a Series of group ids for _n/_N under by:

    def peek(self):
        return self.t[self.p] if self.p < len(self.t) else (None, None)

    def take(self, v=None):
        k, x = self.peek()
        if v is not None and x != v:
            raise StataError(f"'{v}' expected")
        self.p += 1
        return x

    def parse(self):
        v = self.orx()
        if self.p < len(self.t):
            raise StataError(f"invalid syntax near '{self.t[self.p][1]}'")
        return v

    def orx(self):
        a = self.andx()
        while self.peek()[1] == "|":
            self.take()
            b = self.andx()
            a = _num(_truth(a) | _truth(b))
        return a

    def andx(self):
        a = self.notx()
        while self.peek()[1] == "&":
            self.take()
            b = self.notx()
            a = _num(_truth(a) & _truth(b))
        return a

    def notx(self):
        if self.peek()[1] in ("!", "~"):
            self.take()
            return _num(~_truth(self.notx()))
        return self.rel()

    def rel(self):
        a = self.add()
        while self.peek()[1] in ("==", "!=", "~=", ">", "<", ">=", "<=", "="):
            op = self.take()
            b = self.add()
            a = _compare(a, b, "==" if op == "=" else "!=" if op == "~=" else op)
        return a

    def add(self):
        a = self.mul()
        while self.peek()[1] in ("+", "-"):
            op = self.take()
            b = self.mul()
            if op == "+" and (_is_str(a) or _is_str(b)):
                a = _concat(a, b)
            else:
                a = a + b if op == "+" else a - b
        return a

    def mul(self):
        a = self.unary()
        while self.peek()[1] in ("*", "/"):
            op = self.take()
            b = self.unary()
            if op == "*":
                a = a * b
            else:
                with _np.errstate(divide="ignore", invalid="ignore"):
                    a = _nanzero(a / b, b)
        return a

    def unary(self):
        if self.peek()[1] == "-":
            self.take()
            return -self.unary()
        if self.peek()[1] == "+":
            self.take()
            return self.unary()
        return self.pow()

    def pow(self):
        a = self.atom()
        if self.peek()[1] == "^":
            self.take()
            b = self.unary()
            with _np.errstate(all="ignore"):
                a = a ** b
        return a

    def atom(self):
        k, v = self.peek()
        if k is None:
            raise StataError("invalid syntax: expression ends too early")
        self.p += 1
        if k == "num":
            return float(v)
        if k == "str":
            return v[2:-2] if v.startswith("`") else v[1:-1]
        if k == "miss":
            return _np.nan
        if v == "(":
            x = self.orx()
            self.take(")")
            return x
        if k == "name":
            if self.peek()[1] == "(":
                self.take()
                args = []
                if self.peek()[1] != ")":
                    args.append(self.orx())
                    while self.peek()[1] == ",":
                        self.take()
                        args.append(self.orx())
                self.take(")")
                return self.fn(v, args)
            if v == "_n":
                return self._n()
            if v == "_N":
                return self._N()
            if v == "_pi":
                return _math.pi
            col = _unab(v, list(map(str, self.df.columns)))
            s = self.df[col]
            if self.peek()[1] == "[":
                self.take()
                idx = self.orx()
                self.take("]")
                return self.sub(s, idx)
            return s.astype("float64") if s.dtype == bool else s
        raise StataError(f"invalid syntax near '{v}'")

    def _n(self):
        if self.group is None:
            return _pd.Series(_np.arange(1, len(self.df) + 1, dtype="float64"), index=self.df.index)
        return self.group.groupby(self.group, sort=False).cumcount().astype("float64") + 1

    def _N(self):
        if self.group is None:
            return float(len(self.df))
        return self.group.map(self.group.value_counts()).astype("float64")

    def sub(self, s, idx):
        """x[_n-1] and friends: the value at another row (within the by-group)"""
        pos = _np.arange(len(self.df))
        if self.group is not None:
            g = self.group.values
            n = self._n().values.astype(int)
            target = _np.asarray(idx if not _np.isscalar(idx) else _np.full(len(pos), idx), dtype="float64")
            start = pos - (n - 1)
            size = self._N().values.astype(int)
            ok = (target >= 1) & (target <= size) & ~_np.isnan(target)
            j = _np.where(ok, start + target.astype("int64", copy=False).clip(1) - 1, 0)
        else:
            target = _np.asarray(idx if not _np.isscalar(idx) else _np.full(len(pos), idx), dtype="float64")
            ok = (target >= 1) & (target <= len(pos)) & ~_np.isnan(target)
            j = _np.where(ok, _np.nan_to_num(target).astype("int64") - 1, 0)
        vals = s.values[j]
        if s.dtype == object or str(s.dtype).startswith("str"):
            out = _pd.Series(_np.where(ok, vals, ""), index=self.df.index)
        else:
            out = _pd.Series(_np.where(ok, vals.astype("float64") if s.dtype.kind in "biuf" else vals, _np.nan), index=self.df.index)
        return out

    def fn(self, name, a):
        f = name.lower()
        idx = self.df.index

        def S(x):
            return x if isinstance(x, _pd.Series) else _pd.Series([x] * len(idx), index=idx)
        num1 = {"abs": _np.abs, "exp": _np.exp, "sqrt": _np.sqrt, "floor": _np.floor, "ceil": _np.ceil, "sin": _np.sin, "cos": _np.cos, "tan": _np.tan,
                "atan": _np.arctan, "asin": _np.arcsin, "acos": _np.arccos}
        with _np.errstate(all="ignore"):
            if f in num1:
                return num1[f](a[0])
            if f in ("ln", "log"):
                return _np.log(_np.where(_asnum(a[0]) > 0, a[0], _np.nan)) if not _np.isscalar(a[0]) else (_math.log(a[0]) if a[0] > 0 else _np.nan)
            if f == "log10":
                return _np.log10(a[0])
            if f in ("int", "trunc"):
                return _np.trunc(a[0])
            if f == "round":
                u = a[1] if len(a) > 1 else 1.0
                return _np.floor(_asnum(a[0]) / u + 0.5) * u
            if f == "mod":
                return _np.mod(a[0], a[1])
            if f in ("min", "max"):
                frame = _pd.concat([S(x).astype("float64") for x in a], axis=1)
                return frame.min(axis=1) if f == "min" else frame.max(axis=1)
            if f in ("missing", "mi"):
                return _num(_pd.concat([_miss(S(x)) for x in a], axis=1).any(axis=1))
            if f == "inlist":
                x = S(a[0])
                return _num(x.isin([v for v in a[1:]]))
            if f == "inrange":
                x = _asnum(S(a[0]))
                return _num((x >= a[1]) & (x <= a[2]))
            if f == "cond":
                c = S(a[0])
                out = _pd.Series(_np.where(_truth(c), S(a[1]), S(a[2])), index=idx)
                if len(a) > 3:
                    out = out.where(~_miss(c), S(a[3]))
                return out
            if f in ("strlen", "length", "ustrlen"):
                return S(a[0]).astype(str).str.len().astype("float64")
            if f in ("upper", "strupper", "ustrupper"):
                return S(a[0]).astype(str).str.upper()
            if f in ("lower", "strlower", "ustrlower"):
                return S(a[0]).astype(str).str.lower()
            if f in ("trim", "strtrim", "ustrtrim"):
                return S(a[0]).astype(str).str.strip()
            if f in ("ltrim", "strltrim"):
                return S(a[0]).astype(str).str.lstrip()
            if f in ("rtrim", "strrtrim"):
                return S(a[0]).astype(str).str.rstrip()
            if f in ("substr", "usubstr"):
                st, n = int(a[1]), (int(a[2]) if len(a) > 2 and not _math.isnan(a[2]) else None)
                s = S(a[0]).astype(str)
                return s.str[st - 1: (st - 1 + n) if n is not None else None] if st > 0 else s.str[st: (st + n) if n is not None and st + n < 0 else None]
            if f in ("strpos", "ustrpos"):
                return (S(a[0]).astype(str).str.find(str(a[1])) + 1).astype("float64")
            if f in ("subinstr", "usubinstr"):
                n = a[3] if len(a) > 3 else _np.nan
                return S(a[0]).astype(str).str.replace(str(a[1]), str(a[2]), n=-1 if _math.isnan(n) else int(n), regex=False)
            if f == "word":
                return S(a[0]).astype(str).str.split().str.get(int(a[1]) - 1).fillna("")
            if f == "regexm":
                return _num(S(a[0]).astype(str).str.contains(str(a[1]), regex=True))
            if f == "strofreal" or f == "string":
                return S(a[0]).map(lambda v: "" if v is None or (isinstance(v, float) and _math.isnan(v)) else _g(v, 0).strip())
            if f == "real":
                return _pd.to_numeric(S(a[0]), errors="coerce")
            if f in ("year", "month", "day", "dow", "quarter", "doy", "week"):
                d = _todate(S(a[0]))
                return {"year": d.dt.year, "month": d.dt.month, "day": d.dt.day, "dow": (d.dt.dayofweek + 1) % 7, "quarter": d.dt.quarter,
                        "doy": d.dt.dayofyear, "week": d.dt.isocalendar().week}[f].astype("float64")
            if f == "mdy":
                return _pd.to_datetime(_pd.DataFrame({"year": S(a[2]), "month": S(a[0]), "day": S(a[1])}), errors="coerce")
            if f in ("date", "daily"):
                return _pd.to_datetime(S(a[0]), errors="coerce")
            if f == "sum":
                x = _asnum(S(a[0])).fillna(0)
                return x.groupby(self.group, sort=False).cumsum() if self.group is not None else x.cumsum()
            if f == "runiform":
                lo, hi = (a[0], a[1]) if len(a) == 2 else (0.0, 1.0)
                return _pd.Series(_rng().uniform(lo, hi, len(idx)), index=idx)
            if f == "rnormal":
                m, sd = (a[0] if a else 0.0), (a[1] if len(a) > 1 else 1.0)
                return _pd.Series(_rng().normal(m, sd, len(idx)), index=idx)
            if f == "runiformint":
                return _pd.Series(_rng().integers(int(a[0]), int(a[1]) + 1, len(idx)).astype("float64"), index=idx)
            if f in ("normal", "invnormal", "normalden", "ttail", "invttail", "chi2tail", "Ftail"):
                from scipy import stats
                if f == "normal":
                    return stats.norm.cdf(a[0])
                if f == "invnormal":
                    return stats.norm.ppf(a[0])
                if f == "normalden":
                    return stats.norm.pdf(a[0])
                if f == "ttail":
                    return stats.t.sf(a[1], a[0])
                if f == "invttail":
                    return stats.t.isf(a[1], a[0])
                if f == "chi2tail":
                    return stats.chi2.sf(a[1], a[0])
                return stats.f.sf(a[2], a[0], a[1])
        raise StataError(f"unknown function {name}()", 133)


def _rng():
    if _ST.get("rng") is None:
        _ST["rng"] = _np.random.default_rng(_ST["seed"])
    return _ST["rng"]


def _is_str(x):
    return isinstance(x, str) or (isinstance(x, _pd.Series) and (x.dtype == object or str(x.dtype).startswith("str")))


def _concat(a, b):
    a = a.astype(str) if isinstance(a, _pd.Series) else str(a)
    b = b.astype(str) if isinstance(b, _pd.Series) else str(b)
    return a + b


def _asnum(x):
    if isinstance(x, _pd.Series):
        if x.dtype.kind in "biuf":
            return x.astype("float64")
        if x.dtype.kind == "M":
            return (x - _pd.Timestamp("1960-01-01")).dt.days.astype("float64")
        return _pd.to_numeric(x, errors="coerce")
    return x


def _todate(s):
    return s if s.dtype.kind == "M" else _pd.Timestamp("1960-01-01") + _pd.to_timedelta(_asnum(s), unit="D")


def _miss(x):
    if isinstance(x, _pd.Series):
        if x.dtype.kind in "biufM":
            return x.isna()
        return x.isna() | (x.astype(str) == "")
    return x is None or (isinstance(x, float) and _math.isnan(x)) or x == ""


def _truth(x):
    """Stata's truth: nonzero is true and missing counts as true"""
    if isinstance(x, _pd.Series):
        if x.dtype.kind in "biuf":
            return (x != 0) | x.isna()
        if x.dtype == bool:
            return x
        raise StataError("type mismatch", 109)
    if isinstance(x, str):
        raise StataError("type mismatch", 109)
    return bool(x != 0 or _math.isnan(x))


def _num(b):
    if isinstance(b, _pd.Series):
        return b.astype("float64")
    return 1.0 if b else 0.0


def _nanzero(v, b):
    if isinstance(v, _pd.Series):
        return v.replace([_np.inf, -_np.inf], _np.nan)
    return _np.nan if not _np.isfinite(v) else v


def _compare(a, b, op):
    if _is_str(a) or _is_str(b):
        if not (_is_str(a) and _is_str(b)):
            if not ((isinstance(a, float) and _math.isnan(a)) or (isinstance(b, float) and _math.isnan(b))):
                raise StataError("type mismatch", 109)
        x = a.astype(str) if isinstance(a, _pd.Series) else a
        y = b.astype(str) if isinstance(b, _pd.Series) else b
        if isinstance(a, float):
            x = ""
        if isinstance(b, float):
            y = ""
        r = {"==": lambda: x == y, "!=": lambda: x != y, ">": lambda: x > y, "<": lambda: x < y, ">=": lambda: x >= y, "<=": lambda: x <= y}[op]()
        return _num(r)
    x, y = _asnum(a), _asnum(b)
    big = _np.inf
    xs = x.fillna(big) if isinstance(x, _pd.Series) else (big if _math.isnan(x) else x)
    ys = y.fillna(big) if isinstance(y, _pd.Series) else (big if _math.isnan(y) else y)
    r = {"==": lambda: xs == ys, "!=": lambda: xs != ys, ">": lambda: xs > ys, "<": lambda: xs < ys, ">=": lambda: xs >= ys, "<=": lambda: xs <= ys}[op]()
    return _num(r)


def _eval(text, df, group=None):
    return _Expr(text, df, group=group).parse()


# ------------------------------------------------------------------ splitting a command
def _split(line):
    """'by g: cmd args if exp in a/b [w=x], opts' -> dict"""
    s = line.strip()
    out = {"by": None, "bysort": None, "quietly": False}
    m = _re.match(r"^(qui|quietly|noi|noisily)\s*:?\s+(.*)$", s)
    if m:
        out["quietly"] = m.group(1).startswith("qui")
        s = m.group(2)
    m = _re.match(r"^(bysort|bys|by)\s+([^:]+):\s*(.*)$", s)
    if m:
        spec = m.group(2).strip()
        sort_extra = []
        mm = _re.match(r"^(.*?)\s*\((.*)\)\s*$", spec)
        if mm:
            spec, sort_extra = mm.group(1), mm.group(2).split()
        out["by"] = spec.split()
        out["sortby"] = sort_extra
        out["bysort"] = m.group(1) != "by"
        s = m.group(3)
    # options after the first top-level comma
    depth, cut, q = 0, None, False
    for i, ch in enumerate(s):
        if ch == '"':
            q = not q
        elif not q and ch in "([":
            depth += 1
        elif not q and ch in ")]":
            depth -= 1
        elif not q and ch == "," and depth == 0:
            cut = i
            break
    body, opts = (s[:cut], s[cut + 1:]) if cut is not None else (s, "")
    parts = body.strip().split(None, 1)
    out["cmd"] = parts[0] if parts else ""
    rest = parts[1] if len(parts) > 1 else ""
    w = _re.search(r"\[\s*(aw|aweight|fw|fweight|pw|pweight|iw|iweight)\s*=\s*([^\]]+)\]", rest)
    out["weight"] = (w.group(1)[:2], w.group(2).strip()) if w else None
    if w:
        rest = rest[: w.start()] + rest[w.end():]
    m_in = _re.search(r"\bin\s+(-?\w+)(?:\s*/\s*(-?\w+))?\s*$", rest)
    out["in"] = None
    if m_in and not _re.search(r"\bif\b", rest[m_in.start():][2:]):
        out["in"] = (m_in.group(1), m_in.group(2))
        rest = rest[: m_in.start()]
    m_if = _re.search(r"(?:^|\s)if\s+(.*)$", rest)
    out["if"] = None
    if m_if:
        out["if"] = m_if.group(1).strip()
        rest = rest[: m_if.start()]
        m_in2 = _re.search(r"\bin\s+(-?\w+)(?:\s*/\s*(-?\w+))?\s*$", out["if"])
        if m_in2 and out["in"] is None:
            out["in"] = (m_in2.group(1), m_in2.group(2))
            out["if"] = out["if"][: m_in2.start()].strip()
    out["args"] = rest.strip()
    out["opts"] = _opts(opts)
    return out


def _opts(text):
    """'robust vce(cluster g) by(region) detail' -> {'robust': '', 'vce': 'cluster g', ...}"""
    out, i, t = {}, 0, text.strip()
    while i < len(t):
        m = _re.match(r"\s*([A-Za-z_][\w]*)", t[i:])
        if not m:
            i += 1
            continue
        name = m.group(1).lower()
        i += m.end()
        val = ""
        if i < len(t) and t[i] == "(":
            depth, j = 0, i
            while j < len(t):
                if t[j] == "(":
                    depth += 1
                elif t[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            val = t[i + 1: j]
            i = j + 1
        out[name] = val
    return out


def _opt(o, *names):
    for n in names:
        for k in o:
            if k == n or (len(k) >= 3 and n.startswith(k)):
                return o[k]
    return None


def _rows(df, c):
    """the rows a command works on: if and in"""
    mask = _pd.Series(True, index=df.index)
    if c["in"]:
        a, b = c["in"]
        n = len(df)

        def pos(x):
            if x in ("f", "F"):
                return 1
            if x in ("l", "L"):
                return n
            v = int(x)
            return n + v + 1 if v < 0 else v
        lo, hi = pos(a), pos(b) if b else pos(a)
        sel = _np.zeros(n, bool)
        sel[max(0, lo - 1): min(n, hi)] = True
        mask &= sel
    if c["if"]:
        v = _eval(c["if"], df)
        if isinstance(v, _pd.Series):
            mask &= _truth(v).astype(bool)
        elif not _truth(v):
            mask &= False
    return mask


# ------------------------------------------------------------------ the commands
OUT = []


def _say(s=""):
    OUT.append(s)


def _hdr(title, w=12):
    return f"{_name(title, w)} |"


def c_describe(c):
    df = _df()
    cols = _vars(c["args"], df) if c["args"] else list(map(str, df.columns))
    _say(f"Observations:{len(df):>14,}")
    _say(f"   Variables:{df.shape[1]:>14,}")
    _say(_LINE)
    _say(f"{'Variable':<16}{'Storage':<9}{'Display':<10}{'Value':<7}")
    _say(f"{'    name':<16}{'   type':<9}{'format':<10}{'label':<7}Variable label")
    _say(_LINE)
    for col in cols:
        s = df[col]
        if s.dtype.kind == "f":
            t, fmt = "double", "%10.0g"
        elif s.dtype.kind in "iu":
            t, fmt = ("byte" if s.abs().max() < 100 else "int" if s.abs().max() < 32740 else "long") if len(s) else "long", "%10.0g"
        elif s.dtype.kind == "M":
            t, fmt = "double", "%td"
        else:
            L = int(s.astype(str).str.len().max() or 1) if len(s) else 1
            t, fmt = (f"str{min(L, 2045)}" if L <= 2045 else "strL"), f"%-{min(L, 30)}s"
        _say(f"{col[:15]:<16}{t:<9}{fmt:<10}{'':<7}{_ST['labels'].get(col, '')}")
    _say(_LINE)


def _wmean(x, w):
    return float(_np.sum(x * w) / _np.sum(w))


def c_summarize(c):
    df = _df()
    rows = _rows(df, c)
    cols = _vars(c["args"], df) if c["args"] else list(map(str, df.columns))
    detail = _opt(c["opts"], "detail") is not None
    w = c["weight"]
    if not detail:
        _say(f"{'Variable':>12} |{'Obs':>11}{'Mean':>12}{'Std. dev.':>12}{'Min':>10}{'Max':>11}")
        _say("-" * 13 + "+" + "-" * 57)
    for col in cols:
        s = df.loc[rows, col]
        if s.dtype.kind not in "biufM":
            if not detail:
                _say(f"{_name(col)} |{0:>11}")
            continue
        x = _asnum(s).dropna()
        if w:
            ww = _asnum(df.loc[x.index, _unab(w[1], list(df.columns))]).astype(float)
            ok = ww.notna() & (ww > 0)
            x, ww = x[ok], ww[ok]
            mean = _wmean(x.values, ww.values)
            sd = _math.sqrt(_np.sum(ww * (x - mean) ** 2) / (ww.sum() - 1)) if w[0] == "fw" else _math.sqrt(_np.sum(ww * (x - mean) ** 2) / ww.sum() * len(x) / max(1, len(x) - 1))
        else:
            mean, sd = (float(x.mean()) if len(x) else _np.nan), (float(x.std()) if len(x) > 1 else _np.nan)
        if not detail:
            _say(f"{_name(col)} |{len(x):>11,}{_g(mean, 12)}{_g(sd, 12)}{_g(float(x.min()) if len(x) else _np.nan, 10)}{_g(float(x.max()) if len(x) else _np.nan, 11)}")
            continue
        lab = _ST["labels"].get(col, col)
        _say(f"{lab:^61}")
        _say("-" * 61)
        q = [1, 5, 10, 25, 50, 75, 90, 95, 99]
        pct = _np.percentile(x, q, method="averaged_inverted_cdf") if len(x) else [_np.nan] * 9
        srt = _np.sort(x.values)
        sm = [srt[i] if i < len(srt) else _np.nan for i in range(4)]
        lg = [srt[-1 - i] if i < len(srt) else _np.nan for i in range(4)]
        from scipy import stats
        sk = float(stats.skew(x)) if len(x) > 2 else _np.nan
        ku = float(stats.kurtosis(x, fisher=False)) if len(x) > 3 else _np.nan
        var = sd * sd if sd == sd else _np.nan
        mid = {0: _g(sm[0], 14), 1: _g(sm[1], 14), 2: _g(sm[2], 14), 3: _g(sm[3], 14), 5: _g(lg[3], 14), 6: _g(lg[2], 14), 7: _g(lg[1], 14), 8: _g(lg[0], 14)}
        right = {2: ("Obs", f"{len(x):>13,}"), 3: ("Sum of wgt.", f"{len(x):>13,}"), 4: ("Mean", _g(mean, 13)), 5: ("Std. dev.", _g(sd, 13)),
                 6: ("Variance", _g(var, 13)), 7: ("Skewness", _g(sk, 13)), 8: ("Kurtosis", _g(ku, 13))}
        _say(f"{'Percentiles':>17}{'Smallest':>14}")
        for i, p in enumerate(q):
            if i == 4:
                _say("")
            m = mid.get(i, " " * 14)
            r = right.get(i)
            tail = f"       {r[0]:<11}{r[1]}" if r else ""
            _say(f"{str(p) + '%':>3}{_g(pct[i], 14)}{m}{tail}")
            if i == 4:
                _say(f"{'':>17}{'Largest':>14}")
        _say("")


def c_tabulate(c):
    df = _df()
    rows = _rows(df, c)
    v = _vars(c["args"], df)
    o = c["opts"]
    miss = _opt(o, "missing") is not None
    if len(v) == 1:
        s = df.loc[rows, v[0]]
        if not miss:
            s = s[~_miss(s)]
        vc = s.value_counts(dropna=False).sort_index(key=lambda k: k.map(lambda x: (1, "") if x is None or (isinstance(x, float) and _math.isnan(x)) else (0, x) if isinstance(x, str) else (0, float(x) if not isinstance(x, _pd.Timestamp) else x.value)))
        tot = int(vc.sum())
        if _opt(o, "generate") is not None:
            stub = _opt(o, "generate")
            for i, k in enumerate(vc.index, 1):
                df[f"{stub}{i}"] = (df[v[0]] == k).astype("float64")
            _set(df)
        _say(f"{_name(_ST['labels'].get(v[0], v[0]), 11)} |{'Freq.':>11}{'Percent':>12}{'Cum.':>12}")
        _say("-" * 12 + "+" + "-" * 35)
        cum = 0
        for k, n in vc.items():
            cum += n
            _say(f"{_name('.' if k is None or (isinstance(k, float) and _math.isnan(k)) else _g(k, 0).strip() if not isinstance(k, str) else k, 11)} |{n:>11,}{100 * n / tot:>12.2f}{100 * cum / tot:>12.2f}")
        _say("-" * 12 + "+" + "-" * 35)
        _say(f"{'Total':>11} |{tot:>11,}{100:>12.2f}")
        return
    if len(v) != 2:
        raise StataError("too many variables specified", 103)
    a, b = df.loc[rows, v[0]], df.loc[rows, v[1]]
    if not miss:
        keep = ~_miss(a) & ~_miss(b)
        a, b = a[keep], b[keep]
    t = _pd.crosstab(a, b)
    if t.shape[1] > 12:
        raise StataError(f"too many values of {v[1]} for a readable table ({t.shape[1]}); use tabstat or a pivot table instead", 134)
    rowp, colp = _opt(o, "row") is not None, _opt(o, "column", "col") is not None
    lab = lambda k: _g(k, 0).strip() if not isinstance(k, str) else k
    cw = 10
    _say(f"{'':>12} |{_name(v[1], cw * t.shape[1] // 2 + 4).strip():^{cw * t.shape[1]}}|")
    _say(f"{_name(v[0], 12)} |" + "".join(f"{lab(k)[:cw - 1]:>{cw}}" for k in t.columns) + f" |{'Total':>{cw}}")
    _say("-" * 13 + "+" + "-" * (cw * t.shape[1]) + "-+" + "-" * cw)
    N = int(t.values.sum())
    for k, r in t.iterrows():
        _say(f"{_name(lab(k), 12)} |" + "".join(f"{int(x):>{cw},}" for x in r.values) + f" |{int(r.sum()):>{cw},}")
        if rowp:
            _say(f"{'':>12} |" + "".join(f"{100 * x / max(1, r.sum()):>{cw}.2f}" for x in r.values) + f" |{100:>{cw}.2f}")
        if colp:
            _say(f"{'':>12} |" + "".join(f"{100 * x / max(1, t[col].sum()):>{cw}.2f}" for x, col in zip(r.values, t.columns)) + f" |{100 * r.sum() / N:>{cw}.2f}")
    _say("-" * 13 + "+" + "-" * (cw * t.shape[1]) + "-+" + "-" * cw)
    _say(f"{'Total':>12} |" + "".join(f"{int(x):>{cw},}" for x in t.sum().values) + f" |{N:>{cw},}")
    if _opt(o, "chi2") is not None:
        from scipy import stats
        chi2, p, dof, _ = stats.chi2_contingency(t.values, correction=False)
        _say("")
        _say(f"{'Pearson chi2(' + str(dof) + ') =':>30}{chi2:>10.4f}   Pr = {p:.3f}")


def c_list(c):
    df = _df()
    rows = _rows(df, c)
    cols = _vars(c["args"], df) if c["args"] else list(map(str, df.columns))
    d = df.loc[rows, cols]
    cap = 200
    shown = d.head(cap)
    width = {col: max(len(col), *(len(_cell(v)) for v in shown[col].values)) if len(shown) else len(col) for col in cols}
    _say("     +" + "-".join("-" * (width[c2] + 2) for c2 in cols) + "+")
    _say("     | " + "   ".join(f"{c2:>{width[c2]}}" for c2 in cols) + " |")
    _say("     |" + "-".join("-" * (width[c2] + 2) for c2 in cols) + "|")
    for i, (_, r) in enumerate(shown.iterrows()):
        pos = int(_np.flatnonzero(rows.values)[i]) + 1
        _say(f"{pos:>3}. | " + "   ".join(f"{_cell(r[c2]):>{width[c2]}}" for c2 in cols) + " |")
    _say("     +" + "-".join("-" * (width[c2] + 2) for c2 in cols) + "+")
    if len(d) > cap:
        _say(f"  ({len(d) - cap:,} more observations not listed; use in 1/{len(d)} to page)")


def _cell(v):
    if v is None or (isinstance(v, float) and _math.isnan(v)) or v is _pd.NaT:
        return "."
    if isinstance(v, _pd.Timestamp):
        return v.strftime("%d%b%Y").lower() if v.hour == 0 and v.minute == 0 else v.strftime("%d%b%Y %H:%M")
    if isinstance(v, (float, _np.floating)):
        return _g(v, 0).strip()
    return str(v)


def c_count(c):
    df = _df()
    _say(f"  {int(_rows(df, c).sum()):,}")


def _byframe(c, df):
    if not c["by"]:
        return None
    by = _vars(" ".join(c["by"]), df)
    return by


def _assign(c, new):
    df = _df()
    m = _re.match(r"^(?:(byte|int|long|float|double|str\d*|strL)\s+)?([A-Za-z_]\w*)\s*=\s*(.+)$", c["args"], _re.S)
    if not m:
        raise StataError("invalid syntax: use  generate newvar = expression")
    name, expr = m.group(2), m.group(3)
    if new and name in df.columns:
        raise StataError(f"variable {name} already defined", 110)
    if not new:
        name = _unab(name, list(map(str, df.columns)))
    by = _byframe(c, df)
    if by:
        order = by + (c.get("sortby") or [])
        if c["bysort"]:
            df = df.sort_values(order, kind="mergesort").reset_index(drop=True)
        grp = df[by].astype(str).agg("\x1f".join, axis=1)
        val = _eval(expr, df, group=grp)
    else:
        val = _eval(expr, df)
    mask = _rows(df, c)
    if not isinstance(val, _pd.Series):
        val = _pd.Series([val] * len(df), index=df.index)
    if new:
        is_text = _is_str(val)
        col = _pd.Series([("" if is_text else _np.nan)] * len(df), index=df.index, dtype=object if is_text else "float64")
        col[mask] = val[mask]
        df[name] = col.astype("str") if is_text else col
        missing = int((~mask).sum() + (val[mask].isna().sum() if not is_text else 0))
        _set(df)
        if missing:
            _say(f"({missing:,} missing value{'s' if missing != 1 else ''} generated)")
    else:
        old = df[name]
        if _is_str(old) != _is_str(val) and not (isinstance(val, _pd.Series) and val.isna().all()):
            raise StataError("type mismatch", 109)
        changed = int(((old != val) & ~(old.isna() & val.isna()))[mask].sum())
        if not _is_str(old):
            df[name] = old.astype("float64")
        df.loc[mask, name] = val[mask]
        _set(df)
        _say(f"({changed:,} real change{'s' if changed != 1 else ''} made)")


def c_generate(c):
    _assign(c, True)


def c_replace(c):
    _assign(c, False)


def c_egen(c):
    df = _df()
    m = _re.match(r"^(?:\w+\s+)?([A-Za-z_]\w*)\s*=\s*(\w+)\((.*)\)\s*$", c["args"])
    if not m:
        raise StataError("invalid syntax: use  egen newvar = fcn(arguments)")
    name, fn, arg = m.group(1), m.group(2).lower(), m.group(3)
    if name in df.columns:
        raise StataError(f"variable {name} already defined", 110)
    by = c["by"] or (_opt(c["opts"], "by").split() if _opt(c["opts"], "by") else None)
    if by:
        by = _vars(" ".join(by), df)
    mask = _rows(df, c)
    row_fns = {"rowmean": "mean", "rowtotal": "sum", "rowmax": "max", "rowmin": "min", "rowsd": "std", "rownonmiss": "count", "rowmiss": "miss"}
    if fn in row_fns:
        cols = _vars(arg, df)
        X = df[cols].apply(_asnum)
        r = X.isna().sum(axis=1).astype(float) if fn == "rowmiss" else getattr(X, row_fns[fn])(axis=1)
        if fn == "rowtotal":
            r = X.sum(axis=1, min_count=0)
        df[name] = r.where(mask)
        _set(df)
        return
    if fn in ("group", "tag", "concat"):
        cols = _vars(arg, df)
        if fn == "group":
            key = df[cols].astype(str).agg("\x1f".join, axis=1)
            ok = mask & ~df[cols].apply(_miss).any(axis=1)
            codes = {k: i + 1 for i, k in enumerate(sorted(key[ok].unique(), key=lambda s: [(_try_float(p), p) for p in s.split("\x1f")]))}
            df[name] = key.map(codes).where(ok).astype("float64")
        elif fn == "tag":
            key = df[cols].astype(str).agg("\x1f".join, axis=1)
            df[name] = (~key.duplicated() & mask).astype("float64")
        else:
            df[name] = df[cols].astype(str).agg("".join, axis=1)
        _set(df)
        return
    x = _asnum(_eval(arg, df)) if arg.strip() else None
    if isinstance(x, (int, float)):
        x = _pd.Series(x, index=df.index, dtype="float64")
    x = x.where(mask)
    stat = {"mean": "mean", "sum": "sum", "total": "sum", "max": "max", "min": "min", "sd": "std", "median": "median", "count": "count", "iqr": None, "pctile": None, "rank": None, "std": None}
    if fn not in stat:
        raise StataError(f"unknown egen function {fn}()", 133)
    g = x.groupby([df[b] for b in by], sort=False, dropna=False) if by else None
    if fn == "rank":
        r = g.rank(method="average") if g is not None else x.rank(method="average")
    elif fn == "std":
        mu = g.transform("mean") if g is not None else x.mean()
        sd = g.transform("std") if g is not None else x.std()
        r = (x - mu) / sd
    elif fn in ("pctile", "iqr"):
        p = float(_opt(c["opts"], "p") or 50) / 100
        if fn == "iqr":
            r = (g.transform(lambda s: s.quantile(.75) - s.quantile(.25)) if g is not None else _pd.Series(x.quantile(.75) - x.quantile(.25), index=x.index))
        else:
            r = g.transform(lambda s: s.quantile(p)) if g is not None else _pd.Series(x.quantile(p), index=x.index)
    else:
        r = g.transform(stat[fn]) if g is not None else _pd.Series(getattr(x, stat[fn])(), index=x.index)
        if fn in ("sum", "total") and g is None:
            r = _pd.Series(x.sum(), index=x.index)
    df[name] = _pd.Series(r, index=df.index).astype("float64").where(mask)
    _set(df)
    n = int(df[name].isna().sum())
    if n:
        _say(f"({n:,} missing value{'s' if n != 1 else ''} generated)")


def _try_float(s):
    try:
        return float(s)
    except ValueError:
        return float("inf")


def c_drop(c):
    df = _df()
    if c["if"] or c["in"]:
        mask = _rows(df, c)
        _set(df[~mask].reset_index(drop=True))
        _say(f"({int(mask.sum()):,} observation{'s' if mask.sum() != 1 else ''} deleted)")
        return
    cols = _vars(c["args"], df)
    _set(df.drop(columns=cols))


def c_keep(c):
    df = _df()
    if c["if"] or c["in"]:
        mask = _rows(df, c)
        _set(df[mask].reset_index(drop=True))
        _say(f"({int((~mask).sum()):,} observation{'s' if (~mask).sum() != 1 else ''} deleted)")
        return
    cols = _vars(c["args"], df)
    _set(df[cols])


def c_rename(c):
    df = _df()
    a = c["args"].split()
    if len(a) == 2 and a[0].startswith("(") is False:
        old = _unab(a[0], list(df.columns))
        if a[1] in df.columns:
            raise StataError(f"variable {a[1]} already defined", 110)
        _set(df.rename(columns={old: a[1]}))
        if old in _ST["labels"]:
            _ST["labels"][a[1]] = _ST["labels"].pop(old)
        return
    m = _re.match(r"^\((.*)\)\s*\((.*)\)$", c["args"])
    if m:
        olds, news = _vars(m.group(1), df), m.group(2).split()
        if len(olds) != len(news):
            raise StataError("the lists of old and new names must be the same length")
        _set(df.rename(columns=dict(zip(olds, news))))
        return
    raise StataError("invalid syntax: use  rename oldname newname")


def c_sort(c):
    df = _df()
    cols = _vars(c["args"], df)
    _set(df.sort_values(cols, kind="mergesort", na_position="last").reset_index(drop=True))


def c_gsort(c):
    df = _df()
    cols, asc = [], []
    for tok in c["args"].split():
        d = tok.startswith("-")
        name = _unab(tok.lstrip("+-"), list(df.columns))
        cols.append(name)
        asc.append(not d)
    _set(df.sort_values(cols, ascending=asc, kind="mergesort", na_position="last").reset_index(drop=True))


def c_order(c):
    df = _df()
    first = _vars(c["args"], df)
    if _opt(c["opts"], "last") is not None:
        _set(df[[x for x in df.columns if x not in first] + first])
    else:
        _set(df[first + [x for x in df.columns if x not in first]])


def c_label(c):
    m = _re.match(r'^var(?:iable)?\s+(\w+)\s+"?(.*?)"?\s*$', c["args"])
    if m:
        col = _unab(m.group(1), list(_df().columns))
        _ST["labels"][col] = m.group(2)
        return
    m = _re.match(r'^data\s+"?(.*?)"?\s*$', c["args"])
    if m:
        return
    raise StataError("only  label variable name \"text\"  is available here; value labels are kept as text values")


def c_destring(c):
    df = _df()
    cols = _vars(c["args"], df)
    o = c["opts"]
    ignore = _opt(o, "ignore")
    gen = _opt(o, "generate")
    news = gen.split() if gen else cols
    for col, new in zip(cols, news):
        s = df[col].astype(str)
        if ignore:
            s = s.str.replace("[" + _re.escape(ignore.strip('"')) + "]", "", regex=True)
        x = _pd.to_numeric(s.replace({"": None, ".": None, "nan": None, "None": None}), errors="coerce")
        bad = int(((df[col].astype(str).str.strip() != "") & x.isna()).sum())
        if bad and _opt(o, "force") is None:
            _say(f"{col}: contains nonnumeric characters; no {'generate' if gen else 'replace'}")
            continue
        df[new] = x
        _say(f"{col}: all characters numeric; {'generated as' if gen else 'replaced as'} double" + (f" ({bad} missing values created)" if bad else ""))
    _set(df)


def c_tostring(c):
    df = _df()
    cols = _vars(c["args"], df)
    gen = _opt(c["opts"], "generate")
    news = gen.split() if gen else cols
    for col, new in zip(cols, news):
        df[new] = df[col].map(lambda v: "" if v is None or (isinstance(v, float) and _math.isnan(v)) else _cell(v)).astype("str")
        _say(f"{col} {'was double now str' if not gen else 'generated as str'}")
    _set(df)


def c_encode(c):
    df = _df()
    col = _vars(c["args"], df, one=True)[0]
    new = _opt(c["opts"], "generate")
    if not new:
        raise StataError("option generate() required", 198)
    s = df[col]
    levels = sorted(v for v in s.dropna().unique() if v != "")
    df[new] = s.map({v: float(i + 1) for i, v in enumerate(levels)})
    _ST.setdefault("vlab", {})[new] = {float(i + 1): v for i, v in enumerate(levels)}
    _set(df)


def c_decode(c):
    df = _df()
    col = _vars(c["args"], df, one=True)[0]
    new = _opt(c["opts"], "generate")
    if not new:
        raise StataError("option generate() required", 198)
    lab = _ST.get("vlab", {}).get(col)
    df[new] = df[col].map(lambda v: lab.get(v, "") if lab else ("" if _math.isnan(v) else _cell(v))).astype("str")
    _set(df)


def c_recode(c):
    df = _df()
    m = _re.match(r"^(.+?)\s+((?:\([^)]*\)\s*)+)$", c["args"])
    if not m:
        raise StataError("invalid syntax: use  recode var (1 2 = 1) (3/5 = 2) (else = .)")
    cols = _vars(m.group(1), df)
    rules = _re.findall(r"\(([^)]*)\)", m.group(2))
    gen = _opt(c["opts"], "generate")
    news = gen.split() if gen else cols
    for col, new in zip(cols, news):
        x = _asnum(df[col])
        out = x.copy()
        done = _pd.Series(False, index=df.index)
        for rule in rules:
            lhs, rhs = [t.strip() for t in rule.split("=", 1)]
            val = _np.nan if rhs == "." else float(rhs)
            hit = _pd.Series(False, index=df.index)
            if lhs == "else":
                hit = ~done
            elif lhs in ("missing", "."):
                hit = x.isna()
            elif lhs == "nonmissing":
                hit = x.notna()
            else:
                for part in lhs.split():
                    if "/" in part:
                        lo, hi = part.split("/")
                        lo = -_np.inf if lo == "min" else float(lo)
                        hi = _np.inf if hi == "max" else float(hi)
                        hit |= (x >= lo) & (x <= hi)
                    else:
                        hit |= x == float(part)
            hit &= ~done
            out[hit] = val
            done |= hit
        df[new] = out
        _say(f"({col}: {int(done.sum()):,} changes made)")
    _set(df)


def c_collapse(c):
    df = _df()
    df = df[_rows(df, c)]
    by = _opt(c["opts"], "by")
    by = _vars(by, df) if by else []
    spec = c["args"]
    parts = _re.findall(r"(?:\((\w+)\))?\s*([^()]+)", spec)
    stat, aggs = "mean", {}
    names = {"mean": "mean", "sum": "sum", "count": "count", "max": "max", "min": "min", "sd": "std", "median": "median", "p50": "median", "first": "first", "last": "last", "iqr": None, "p25": None, "p75": None}
    for st, body in _re.findall(r"(?:\((\w+)\))?([^()]*)", spec):
        if st:
            stat = st.lower()
        for tok in body.split():
            m = _re.match(r"^(\w+)=(\w+)$", tok)
            new, src = (m.group(1), m.group(2)) if m else (tok, tok)
            for s2 in _vars(src, df):
                aggs[new if m else s2] = (s2, stat)
    if not aggs:
        raise StataError("varlist required", 100)
    g = df.groupby(by, sort=True, dropna=False) if by else None
    out = {}
    for new, (src, st) in aggs.items():
        x = _asnum(df[src])
        if st in ("p25", "p75"):
            q = int(st[1:]) / 100
            v = x.groupby([df[b] for b in by]).quantile(q) if by else _pd.Series([x.quantile(q)])
        elif st == "iqr":
            v = (x.groupby([df[b] for b in by]).quantile(.75) - x.groupby([df[b] for b in by]).quantile(.25)) if by else _pd.Series([x.quantile(.75) - x.quantile(.25)])
        else:
            if st not in names or names[st] is None:
                raise StataError(f"unknown statistic ({st})", 198)
            v = x.groupby([df[b] for b in by], sort=True, dropna=False).agg(names[st]) if by else _pd.Series([getattr(x, names[st])() if names[st] not in ("first", "last") else x.iloc[0 if st == "first" else -1]])
        out[new] = v
    res = _pd.DataFrame(out)
    res = res.reset_index() if by else res.reset_index(drop=True)
    _set(res)


def c_duplicates(c):
    df = _df()
    a = c["args"].split()
    sub = a[0] if a else "report"
    cols = _vars(" ".join(a[1:]), df) if len(a) > 1 else list(df.columns)
    d = df.duplicated(cols, keep=False)
    if sub.startswith("r"):
        copies = df.groupby(cols, dropna=False).size()
        t = copies.value_counts().sort_index()
        _say(f"Duplicates in terms of {'all variables' if len(a) <= 1 else ' '.join(cols)}")
        _say("")
        _say("--------------------------------------")
        _say("   Copies | Observations       Surplus")
        _say("----------+---------------------------")
        for k, n in t.items():
            _say(f"{k:>9} | {k * n:>12,}{(k - 1) * n:>14,}")
        _say("--------------------------------------")
    elif sub.startswith("drop"):
        n0 = len(df)
        _set(df.drop_duplicates(cols).reset_index(drop=True))
        _say(f"({n0 - len(_df()):,} observations deleted)")
    elif sub.startswith("tag"):
        g = _opt(c["opts"], "generate")
        df[g] = df.groupby(cols, dropna=False).cumcount().where(d, 0).astype("float64")
        df[g] = df.groupby(cols, dropna=False)[cols[0]].transform("size").sub(1).astype("float64")
        _set(df)
    else:
        raise StataError("duplicates report, drop or tag")


def c_sample(c):
    df = _df()
    a = c["args"].split()
    if not a:
        raise StataError("sample # [, count]")
    n = float(a[0])
    keep = int(n) if _opt(c["opts"], "count") is not None else int(round(len(df) * n / 100))
    _set(df.sample(n=min(keep, len(df)), random_state=_ST["seed"]).sort_index().reset_index(drop=True))
    _say(f"({len(df) - len(_df()):,} observations deleted)")


def c_preserve(c):
    _ST["preserved"] = _df().copy()


def c_restore(c):
    if _ST["preserved"] is None:
        raise StataError("nothing to restore", 622)
    _set(_ST["preserved"])
    _ST["preserved"] = None


def c_set(c):
    a = c["args"].split()
    if a and a[0] == "seed":
        _ST["seed"] = int(a[1])
        _ST["rng"] = None
        return
    if a and a[0] in ("more", "linesize", "varabbrev", "type", "obs"):
        if a[0] == "obs":
            df = _df()
            n = int(a[1])
            if n > len(df):
                _set(_pd.concat([df, _pd.DataFrame(index=range(n - len(df)), columns=df.columns)], ignore_index=True))
        return
    _say(f"(set {a[0] if a else ''} has no effect here)")


def c_display(c):
    text = (c["args"] + ("," + ",".join(f"{k}({v})" if v else k for k, v in c["opts"].items()) if c["opts"] else "")).strip()
    df = NS.get("df")  # noqa: F821
    parts, out = _re.findall(r'"[^"]*"|[^"]+', text), []
    for p in parts:
        if p.startswith('"'):
            out.append(p[1:-1])
        elif p.strip():
            frame = df if isinstance(df, _pd.DataFrame) else _pd.DataFrame(index=[0])
            v = _eval(p, frame)
            if isinstance(v, _pd.Series):
                v = v.iloc[0] if len(v) else _np.nan
            out.append(_g(v, 0).strip() if isinstance(v, (int, float, _np.floating)) else str(v))
    _say("".join(out))


# ------------------------------------------------------------------ estimation
def _design(c, df, needy=True):
    """'y x1 i.g c.x#c.z' + if/in -> y, X (with _cons), names, rows"""
    toks = c["args"].split()
    if not toks:
        raise StataError("varlist required", 100)
    yname = _unab(toks[0], list(df.columns)) if needy else None
    terms = toks[1:] if needy else toks
    mask = _rows(df, c)
    cols, names = [], []

    def expand(t):
        if t.startswith(("i.", "ib")):
            m = _re.match(r"^i(?:b(\d+|n|first|last)?)?\.(.+)$", t)
            base, v = (m.group(1), m.group(2)) if m else (None, t[2:])
            v = _unab(v, list(df.columns))
            levels = sorted(df.loc[mask, v].dropna().unique(), key=lambda x: (str(type(x)), x))
            if base and base not in ("first", "n"):
                b = levels[-1] if base == "last" else type(levels[0])(base) if levels else None
            else:
                b = levels[0] if levels else None
            return [(f"{lev}.{v}" if not isinstance(lev, str) else f"{v}={lev}", (df[v] == lev).astype("float64").where(df[v].notna())) for lev in levels if lev != b]
        if "#" in t:
            parts = [p for p in t.split("#") if p]
            out = [("", _pd.Series(1.0, index=df.index))]
            for p in parts:
                cont = p.startswith("c.") or not p.startswith("i.")
                ex = [(p.replace("c.", ""), _asnum(df[_unab(p.replace("c.", ""), list(df.columns))]))] if cont else expand(p)
                out = [((a + "#" if a else "") + b, sa * sb) for a, sa in out for b, sb in ex]
            return out
        v = _unab(t.replace("c.", ""), list(df.columns))
        s = df[v]
        if s.dtype.kind not in "biufM":
            raise StataError(f"{v}: string variables are not allowed in this list; use i.{v} for its categories", 109)
        return [(v, _asnum(s))]
    for t in terms:
        if any(ch in t for ch in "*?") or ("-" in t and not t.startswith("-")):
            for v in _vars(t, df):
                for n, s in expand(v):
                    names.append(n)
                    cols.append(s)
        else:
            for n, s in expand(t):
                names.append(n)
                cols.append(s)
    X = _pd.concat(cols, axis=1) if cols else _pd.DataFrame(index=df.index)
    X.columns = names
    y = _asnum(df[yname]) if needy else None
    ok = mask & X.notna().all(axis=1) & ((y.notna()) if needy else True)
    w = None
    if c["weight"]:
        w = _asnum(df[_unab(c["weight"][1], list(df.columns))])
        ok &= w.notna() & (w > 0)
        w = w[ok]
    X = X[ok]
    keep = [n for n in X.columns if X[n].std() > 0 or X[n].nunique() > 1]
    dropped = [n for n in X.columns if n not in keep]
    X = X[keep]
    # collinear columns are omitted, as Stata does
    if len(X.columns):
        rank_cols = []
        for n in X.columns:
            trial = _np.column_stack([X[k].values for k in rank_cols + [n]] + [_np.ones(len(X))])
            if _np.linalg.matrix_rank(trial) == len(rank_cols) + 2:
                rank_cols.append(n)
            else:
                dropped.append(n)
        X = X[rank_cols]
    for n in dropped:
        _say(f"note: {n} omitted because of collinearity.")
    X = X.assign(_cons=1.0)
    return (y[ok] if needy else None), X, list(X.columns), ok, w, yname


def _vce(o, df, ok):
    v = _opt(o, "vce") or ""
    if _opt(o, "robust") is not None or v.startswith("r"):
        return {"cov_type": "HC1"}, "Robust"
    if v.startswith("cl"):
        g = _unab(v.split()[1], list(df.columns))
        codes = _pd.factorize(df.loc[ok, g])[0]
        return {"cov_type": "cluster", "cov_kwds": {"groups": codes}, "use_t": True}, f"Robust (clustered by {g})"
    return {}, None


def _coef_table(depname, names, b, se, stat, p, lo, hi, statname="t", eform=None, extra=None):
    head = eform or "Coefficient"
    _ST["table"] = {"names": list(names), "b": [float(x) for x in b], "se": [float(x) for x in se], "stat": [float(x) for x in stat], "p": [float(x) for x in p],
                    "lo": [float(x) for x in lo], "hi": [float(x) for x in hi], "head": head, "statname": statname, "dep": depname, "ref": 1.0 if eform else 0.0}
    _say(_LINE)
    _say(f"{_name(depname)} | {head:>11}{'Std. err.':>11}{statname:>9}{'P>|' + statname + '|':>8}     [95% conf. interval]")
    _say("-" * 13 + "+" + "-" * 64)
    for i, n in enumerate(names):
        _say(f"{_name(n)} | {_g(b[i], 10)} {_g(se[i], 10)} {_f(stat[i], 2, 8)}{_p(p[i])}    {_g(lo[i], 10)}  {_g(hi[i], 10)}")
    if extra:
        for line in extra:
            _say(line)
    _say(_LINE)


def _sm():
    import statsmodels.api as sm
    return sm


def c_regress(c):
    df = _df()
    sm = _sm()
    y, X, names, ok, w, yname = _design(c, df)
    if len(y) <= X.shape[1]:
        raise StataError("insufficient observations", 2001)
    kw, vce = _vce(c["opts"], df, ok)
    mod = sm.WLS(y.values, X.values, weights=w.values) if w is not None else sm.OLS(y.values, X.values)
    r = mod.fit(**kw)
    n, k = int(r.nobs), X.shape[1] - 1
    ess, rss = float(r.ess), float(r.ssr)
    tss = ess + rss
    if vce is None:
        _say(f"{'Source':>12} |{'SS':>14}{'df':>11}{'MS':>11}   Number of obs   = {n:>9,}")
        _say("-" * 13 + "+" + "-" * 34 + f"   {'F(' + str(k) + ', ' + str(n - k - 1) + ')':<16}= {_f(float(r.fvalue) if k else _np.nan, 2, 9)}")
        _say(f"{'Model':>12} |{_g(ess, 14)}{k:>11}{_g(ess / k if k else _np.nan, 11)}   Prob > F        = {_f(float(r.f_pvalue) if k else _np.nan, 4, 9)}")
        _say(f"{'Residual':>12} |{_g(rss, 14)}{n - k - 1:>11,}{_g(rss / (n - k - 1), 11)}   R-squared       = {_f(float(r.rsquared), 4, 9)}")
        _say("-" * 13 + "+" + "-" * 34 + f"   Adj R-squared   = {_f(float(r.rsquared_adj), 4, 9)}")
        _say(f"{'Total':>12} |{_g(tss, 14)}{n - 1:>11,}{_g(tss / (n - 1), 11)}   Root MSE        = {_g(_math.sqrt(rss / (n - k - 1)), 9)}")
    else:
        _say(f"Linear regression{'':<30}Number of obs     = {n:>9,}")
        G = len(_np.unique(kw["cov_kwds"]["groups"])) if "cluster" in vce else None
        _say(f"{'':<47}{'F(' + str(k) + ', ' + (str(int(r.df_resid)) if G is None else str(G - 1)) + ')':<18}= {_f(float(r.fvalue) if k else _np.nan, 2, 9)}")
        _say(f"{'':<47}Prob > F          = {_f(float(r.f_pvalue) if k else _np.nan, 4, 9)}")
        _say(f"{'':<47}R-squared         = {_f(float(r.rsquared), 4, 9)}")
        _say(f"{'':<47}Root MSE          = {_g(_math.sqrt(rss / (n - k - 1)), 9)}")
        _say("")
        if G is not None:
            _say(f"{'':>30}(Std. err. adjusted for {G:,} clusters in {vce.split('by ')[1].rstrip(')')})")
    _say("")
    ci = r.conf_int()
    _coef_table(yname, names, r.params, r.bse, r.tvalues, r.pvalues, ci[:, 0], ci[:, 1])
    _ST["est"] = {"cmd": "regress", "res": r, "names": names, "y": yname, "args": c["args"], "kind": "ols", "ok": ok, "w": None if w is None else w.values}
    _ST["fit"] = {"model": "OLS", "n": n, "r2": float(r.rsquared), "adj_r2": float(r.rsquared_adj), "f": float(r.fvalue) if k else None, "p_f": float(r.f_pvalue) if k else None, "vce": vce or "OLS", "dropped": int((~ok).sum() - (~_rows(df, c)).sum())}


def _binary(c, kind):
    df = _df()
    sm = _sm()
    y, X, names, ok, w, yname = _design(c, df)
    vals = set(_np.unique(y))
    if kind != "poisson" and not vals <= {0.0, 1.0}:
        y = (y != 0).astype(float)
    if kind != "poisson" and y.nunique() < 2:
        raise StataError("outcome does not vary; remember:\n                                  0 = negative outcome,\n        all other nonmissing values = positive outcome", 2000)
    kw, vce = _vce(c["opts"], df, ok)
    model = {"logit": sm.Logit, "probit": sm.Probit, "poisson": sm.Poisson}[kind](y.values, X.values)
    r = model.fit(disp=0, maxiter=200, **kw)
    title = {"logit": "Logistic regression", "probit": "Probit regression", "poisson": "Poisson regression"}[kind]
    n = int(r.nobs)
    _say(f"Iteration 0:  Log likelihood = {_g(float(r.llnull), 10).strip()}")
    _say(f"Iteration {r.mle_retvals.get('iterations', 1) if hasattr(r, 'mle_retvals') else 1}:  Log likelihood = {_g(float(r.llf), 10).strip()}")
    _say("")
    _say(f"{title:<47}Number of obs     = {n:>9,}")
    _say(f"{'':<47}{('Wald' if vce else 'LR') + ' chi2(' + str(int(r.df_model)) + ')':<18}= {_f(float(r.llr) if not vce else float(r.wald_test(_np.eye(len(names))[:-1], scalar=True).statistic), 2, 9)}")
    _say(f"{'':<47}Prob > chi2       = {_f(float(r.llr_pvalue), 4, 9)}")
    _say(f"Log likelihood = {_g(float(r.llf), 10).strip():<29}Pseudo R2         = {_f(float(r.prsquared), 4, 9)}")
    _say("")
    eform = c["cmd"] in ("logistic",) or _opt(c["opts"], "or") is not None or (kind == "poisson" and _opt(c["opts"], "irr") is not None)
    b, se, ci = _np.asarray(r.params), _np.asarray(r.bse), _np.asarray(r.conf_int())
    if eform:
        lab = "Odds ratio" if kind != "poisson" else "IRR"
        _coef_table(yname, names, _np.exp(b), _np.exp(b) * se, r.tvalues, r.pvalues, _np.exp(ci[:, 0]), _np.exp(ci[:, 1]), "z", lab)
    else:
        _coef_table(yname, names, b, se, r.tvalues, r.pvalues, ci[:, 0], ci[:, 1], "z")
    _ST["est"] = {"cmd": kind, "res": r, "names": names, "y": yname, "args": c["args"], "kind": kind, "ok": ok, "w": None}
    _ST["fit"] = {"model": {"logit": "Logistic", "probit": "Probit", "poisson": "Poisson"}[kind], "n": n, "pseudo_r2": float(r.prsquared), "ll": float(r.llf), "vce": vce or "OIM", "dropped": int((~ok).sum() - (~_rows(df, c)).sum())}


def c_logit(c):
    _binary(c, "logit")


def c_logistic(c):
    c["cmd"] = "logistic"
    _binary(c, "logit")


def c_probit(c):
    _binary(c, "probit")


def c_poisson(c):
    _binary(c, "poisson")


# ------------------------------------------------------------------ panel data and absorbed fixed effects
def _demean(M, codes_list, tol=1e-10, maxit=2000):
    """sweep group means out of every column of M (alternating projections when there are several sets of groups)"""
    M = M.astype("float64").copy()
    if not codes_list:
        return M
    counts = [_np.bincount(g).astype("float64") for g in codes_list]
    for it in range(maxit):
        delta = 0.0
        for g, n in zip(codes_list, counts):
            for j in range(M.shape[1]):
                m = _np.bincount(g, weights=M[:, j], minlength=len(n)) / n
                delta = max(delta, float(_np.abs(m).max()))
                M[:, j] -= m[g]
        if len(codes_list) == 1 or delta < tol:
            break
    return M


def _cluster_opt(o, df, ok):
    v = _opt(o, "vce") or ""
    cl = _opt(o, "cluster")
    if v.startswith("cl"):
        cl = v.split()[1]
    if cl:
        g = _unab(cl.strip(), list(df.columns))
        return "cluster", g, _pd.factorize(df.loc[ok, g])[0]
    if _opt(o, "robust") is not None or v.startswith("r"):
        return "robust", None, None
    return "ols", None, None


def _fit_within(y, X, codes_list, vce, cl, df_absorb, small_k=None):
    """OLS of demeaned y on demeaned X. Returns b, V, rss, df_resid, residuals, demeaned parts."""
    n, k = X.shape
    Z = _demean(_np.column_stack([y, X]), codes_list)
    yd, Xd = Z[:, 0], Z[:, 1:]
    XtX_inv = _np.linalg.pinv(Xd.T @ Xd)
    b = XtX_inv @ (Xd.T @ yd)
    e = yd - Xd @ b
    rss = float(e @ e)
    dfr = n - k - df_absorb
    if vce == "ols":
        V = XtX_inv * rss / dfr
    elif vce == "robust":
        meat = (Xd * (e ** 2)[:, None]).T @ Xd
        V = XtX_inv @ meat @ XtX_inv * n / dfr
    else:
        G = int(cl.max()) + 1
        S = _np.zeros((G, k))
        _np.add.at(S, cl, Xd * e[:, None])
        K = small_k if small_k is not None else k + df_absorb
        V = XtX_inv @ (S.T @ S) @ XtX_inv * (G / (G - 1)) * ((n - 1) / (n - K))
        dfr = G - 1
    return b, V, rss, dfr, e, yd, Xd


def _panel_table(yname, names, b, V, dfr, dist="t"):
    from scipy import stats
    se = _np.sqrt(_np.diag(V))
    t = b / se
    if dist == "t":
        p = 2 * stats.t.sf(_np.abs(t), dfr)
        q = stats.t.ppf(0.975, dfr)
    else:
        p = 2 * stats.norm.sf(_np.abs(t))
        q = stats.norm.ppf(0.975)
    return se, t, p, b - q * se, b + q * se


def c_xtset(c):
    df = _df()
    a = c["args"].split()
    if not a:
        if not _ST.get("panel"):
            raise StataError("panel variable not set; use xtset varname ...", 459)
    else:
        _ST["panel"] = _unab(a[0], list(df.columns))
        _ST["time"] = _unab(a[1], list(df.columns)) if len(a) > 1 else None
    g = df[_ST["panel"]]
    sizes = g.value_counts()
    _say(f"Panel variable: {_ST['panel']} ({'strongly balanced' if sizes.nunique() == 1 else 'unbalanced'})")
    if _ST.get("time"):
        t = df[_ST["time"]]
        _say(f" Time variable: {_ST['time']}, {_cell(t.min())} to {_cell(t.max())}")


def _fe_header(title, n, groupvar, sizes, r2w, r2b, r2o, stat_label, stat, pval, extra_left=""):
    _say(f"{title:<48}Number of obs     = {n:>9,}")
    _say(f"{'Group variable: ' + groupvar:<48}Number of groups  = {len(sizes):>9,}")
    _say("")
    _say(f"{'R-squared:':<48}Obs per group:")
    _say(f"{'     Within  = ' + format(r2w, '.4f'):<48}              min = {int(sizes.min()):>9,}")
    _say(f"{'     Between = ' + format(r2b, '.4f'):<48}              avg = {sizes.mean():>9.1f}")
    _say(f"{'     Overall = ' + format(r2o, '.4f'):<48}              max = {int(sizes.max()):>9,}")
    _say("")
    _say(f"{'':<48}{stat_label:<18}= {_f(stat, 2, 9)}")
    _say(f"{extra_left:<48}{'Prob > ' + ('F' if stat_label.startswith('F') else 'chi2'):<18}= {_f(pval, 4, 9)}")
    _say("")


def _corr2(a, b):
    if _np.std(a) == 0 or _np.std(b) == 0:
        return 0.0
    return float(_np.corrcoef(a, b)[0, 1] ** 2)


def c_xtreg(c):
    from scipy import stats
    df = _df()
    if not _ST.get("panel"):
        raise StataError("panel variable not set; use xtset varname ...", 459)
    pv = _ST["panel"]
    o = c["opts"]
    mode = "fe" if _opt(o, "fe") is not None else "be" if _opt(o, "be") is not None else "re"
    y, X, names, ok, w, yname = _design(c, df)
    ok = ok & df[pv].notna()
    y, X = y[ok[ok].index.intersection(y.index)], X.loc[ok[ok].index.intersection(X.index)]
    xn = [n for n in names if n != "_cons"]
    Xv, yv = X[xn].values.astype("float64"), y.values.astype("float64")
    codes = _pd.factorize(df.loc[X.index, pv])[0]
    sizes = _pd.Series(codes).value_counts()
    n, k, G = len(yv), len(xn), len(sizes)
    vce, clname, cl = _cluster_opt(o, df, X.index)
    if vce == "robust":                                            # for xtreg, robust means clustered on the panel
        vce, clname, cl = "cluster", pv, codes
    cnt = _np.bincount(codes).astype("float64")
    ybar = _np.bincount(codes, weights=yv) / cnt
    xbar = _np.column_stack([_np.bincount(codes, weights=Xv[:, j]) / cnt for j in range(k)]) if k else _np.zeros((G, 0))
    if mode == "fe":
        b, V, rss, dfr, e, yd, Xd = _fit_within(yv, Xv, [codes], vce, cl, G, small_k=k + 1)
        s2e = rss / (n - G - k)
        cons = float(yv.mean() - Xv.mean(axis=0) @ b)
        xm = Xv.mean(axis=0)
        vcons = float(xm @ V @ xm) + (s2e / n if vce == "ols" else 0.0)
        r2w = 1 - rss / float(yd @ yd)
        r2b, r2o = _corr2(xbar @ b, ybar), _corr2(Xv @ b, yv)
        u = ybar - xbar @ b - cons
        F = float(b @ _np.linalg.pinv(V) @ b) / k if k else _np.nan
        pF = float(stats.f.sf(F, k, dfr)) if k else _np.nan
        corr_ux = float(_np.corrcoef(u[codes], Xv @ b)[0, 1]) if k and _np.std(Xv @ b) > 0 else 0.0
        _fe_header("Fixed-effects (within) regression", n, pv, sizes, r2w, r2b, r2o, f"F({k}, {dfr})", F, pF, f"corr(u_i, Xb) = {corr_ux:.4f}")
        if vce == "cluster":
            _say(f"{'':>24}(Std. err. adjusted for {int(cl.max()) + 1:,} clusters in {clname})")
        bb, VV = _np.append(b, cons), _np.zeros((k + 1, k + 1))
        VV[:k, :k] = V
        VV[k, k] = vcons
        se, t, p, lo, hi = _panel_table(yname, xn + ["_cons"], bb, VV, dfr)
        su = float(_np.std(u, ddof=1)) if G > 1 else 0.0
        se_e = _math.sqrt(s2e)
        extra = ["-" * 13 + "+" + "-" * 64, f"{'sigma_u':>12} | {_g(su, 10)}", f"{'sigma_e':>12} | {_g(se_e, 10)}",
                 f"{'rho':>12} | {_g(su ** 2 / (su ** 2 + se_e ** 2), 10)}   (fraction of variance due to u_i)"]
        _coef_table(yname, xn + ["_cons"], bb, se, t, p, lo, hi, "t", extra=extra)
        if vce == "ols":
            X1 = _np.column_stack([Xv, _np.ones(n)])
            b0 = _np.linalg.lstsq(X1, yv, rcond=None)[0]
            rss0 = float(((yv - X1 @ b0) ** 2).sum())
            Fu = ((rss0 - rss) / (G - 1)) / s2e
            _say(f"F test that all u_i=0: F({G - 1}, {n - G - k}) = {Fu:.2f}{'':>21}Prob > F = {stats.f.sf(Fu, G - 1, n - G - k):.4f}")
        _ST["est"] = None
        return
    # between regression (also the first step of random effects)
    Xb1 = _np.column_stack([xbar, _np.ones(G)])
    bb_ = _np.linalg.lstsq(Xb1, ybar, rcond=None)[0]
    rss_b = float(((ybar - Xb1 @ bb_) ** 2).sum())
    if mode == "be":
        s2 = rss_b / (G - k - 1)
        V = _np.linalg.pinv(Xb1.T @ Xb1) * s2
        r2b = 1 - rss_b / float(((ybar - ybar.mean()) ** 2).sum())
        F = float(bb_[:k] @ _np.linalg.pinv(V[:k, :k]) @ bb_[:k]) / k
        _fe_header("Between regression (regression on group means)", n, pv, sizes, _corr2(_demean(Xv, [codes]) @ bb_[:k], _demean(yv[:, None], [codes])[:, 0]), r2b, _corr2(Xv @ bb_[:k], yv), f"F({k}, {G - k - 1})", F, float(stats.f.sf(F, k, G - k - 1)), f"sd(u_i + avg(e_i.)) = {_math.sqrt(s2):.6g}")
        se, t, p, lo, hi = _panel_table(yname, xn + ["_cons"], bb_, V, G - k - 1)
        _coef_table(yname, xn + ["_cons"], bb_, se, t, p, lo, hi, "t")
        return
    bw, Vw, rss_w, _, _, yd, Xd = _fit_within(yv, Xv, [codes], "ols", None, G)
    s2e = rss_w / (n - G - k)
    Tbar = G / float((1 / cnt).sum())
    s2u = max(0.0, rss_b / (G - k - 1) - s2e / Tbar)
    theta = 1 - _np.sqrt(s2e / (cnt * s2u + s2e))
    th = theta[codes]
    ys = yv - th * ybar[codes]
    Xs = _np.column_stack([Xv - th[:, None] * xbar[codes], 1 - th])
    XtX_inv = _np.linalg.pinv(Xs.T @ Xs)
    b = XtX_inv @ (Xs.T @ ys)
    e = ys - Xs @ b
    if vce == "cluster":
        Gc = int(cl.max()) + 1
        S = _np.zeros((Gc, k + 1))
        _np.add.at(S, cl, Xs * e[:, None])
        V = XtX_inv @ (S.T @ S) @ XtX_inv * (Gc / (Gc - 1))
    else:
        V = XtX_inv * s2e
    chi2 = float(b[:k] @ _np.linalg.pinv(V[:k, :k]) @ b[:k]) if k else _np.nan
    r2w = _corr2(Xd @ b[:k], yd)
    _fe_header("Random-effects GLS regression", n, pv, sizes, r2w, _corr2(xbar @ b[:k], ybar), _corr2(Xv @ b[:k], yv), f"Wald chi2({k})", chi2, float(stats.chi2.sf(chi2, k)) if k else _np.nan, "corr(u_i, X) = 0 (assumed)")
    if vce == "cluster":
        _say(f"{'':>24}(Std. err. adjusted for {int(cl.max()) + 1:,} clusters in {clname})")
    se, z, p, lo, hi = _panel_table(yname, xn + ["_cons"], b, V, None, dist="z")
    su, se_e = _math.sqrt(s2u), _math.sqrt(s2e)
    extra = ["-" * 13 + "+" + "-" * 64, f"{'sigma_u':>12} | {_g(su, 10)}", f"{'sigma_e':>12} | {_g(se_e, 10)}",
             f"{'rho':>12} | {_g(su ** 2 / (su ** 2 + se_e ** 2), 10)}   (fraction of variance due to u_i)"]
    _coef_table(yname, xn + ["_cons"], b, se, z, p, lo, hi, "z", extra=extra)


def _absorbed(c, df, which):
    spec = _opt(c["opts"], "absorb")
    if not spec:
        raise StataError("option absorb() required", 198)
    names = [_unab(t.replace("i.", ""), list(df.columns)) for t in spec.split()]
    if which == "areg" and len(names) != 1:
        raise StataError("areg absorbs one variable; use reghdfe for several", 198)
    return names


def c_areg(c, cmd="areg"):
    from scipy import stats
    df = _df()
    abs_names = _absorbed(c, df, cmd)
    y, X, names, ok, w, yname = _design(c, df)
    keep = X.index[df.loc[X.index, abs_names].notna().all(axis=1).values]
    y, X = y.loc[keep], X.loc[keep]
    xn = [n for n in names if n != "_cons"]
    Xv, yv = X[xn].values.astype("float64"), y.values.astype("float64")
    codes = [_pd.factorize(df.loc[keep, a])[0] for a in abs_names]
    levels = [int(g.max()) + 1 for g in codes]
    n, k = len(yv), len(xn)
    df_abs = sum(levels) - (len(levels) - 1)                       # one level of each further set is redundant
    vce, clname, cl = _cluster_opt(c["opts"], df, keep)
    nested = 0
    if vce == "cluster":                                           # fixed effects nested within clusters cost no degrees of freedom
        for a, L in zip(abs_names, levels):
            if df.loc[keep].groupby(a)[clname].nunique().max() == 1:
                nested += L
    K = k + df_abs - nested + (1 if nested else 0)
    b, V, rss, dfr, e, yd, Xd = _fit_within(yv, Xv, codes, vce, cl, df_abs, small_k=K)
    tss = float(((yv - yv.mean()) ** 2).sum())
    r2 = 1 - rss / tss
    dfe = n - k - df_abs
    r2a = 1 - (rss / dfe) / (tss / (n - 1))
    r2w = 1 - rss / float(yd @ yd)
    F = float(b @ _np.linalg.pinv(V) @ b) / k if k else _np.nan
    title = "Linear regression, absorbing indicators" if cmd == "areg" else "HDFE Linear regression"
    _say(f"{title:<48}Number of obs     = {n:>9,}")
    _say(f"{'Absorbed variable: ' + abs_names[0] if cmd == 'areg' else 'Absorbing ' + str(len(abs_names)) + ' HDFE group' + ('s' if len(abs_names) > 1 else ''):<48}{'No. of categories' if cmd == 'areg' else 'F(' + str(k) + ', ' + str(dfr) + ')':<18}= {levels[0] if cmd == 'areg' else _f(F, 2, 9).strip():>9}")
    if cmd == "areg":
        _say(f"{'':<48}{'F(' + str(k) + ', ' + str(dfr) + ')':<18}= {_f(F, 2, 9)}")
    _say(f"{'':<48}Prob > F          = {_f(float(stats.f.sf(F, k, dfr)) if k else _np.nan, 4, 9)}")
    _say(f"{'':<48}R-squared         = {_f(r2, 4, 9)}")
    _say(f"{'':<48}Adj R-squared     = {_f(r2a, 4, 9)}")
    _say(f"{'':<48}Within R-sq.      = {_f(r2w, 4, 9)}")
    _say(f"{'':<48}Root MSE          = {_g(_math.sqrt(rss / dfe), 9)}")
    _say("")
    if vce == "cluster":
        _say(f"{'':>24}(Std. err. adjusted for {int(cl.max()) + 1:,} clusters in {clname})")
    cons = float(yv.mean() - Xv.mean(axis=0) @ b)
    xm = Xv.mean(axis=0)
    bb, VV = _np.append(b, cons), _np.zeros((k + 1, k + 1))
    VV[:k, :k] = V
    VV[k, k] = float(xm @ V @ xm) + (rss / dfe / n if vce == "ols" else 0.0)
    se, t, p, lo, hi = _panel_table(yname, xn + ["_cons"], bb, VV, dfr)
    _coef_table(yname, xn + ["_cons"], bb, se, t, p, lo, hi, "t")
    if cmd == "areg":
        if vce == "ols":
            X1 = _np.column_stack([Xv, _np.ones(n)])
            rss0 = float(((yv - X1 @ _np.linalg.lstsq(X1, yv, rcond=None)[0]) ** 2).sum())
            Fa = ((rss0 - rss) / (levels[0] - 1)) / (rss / dfe)
            _say(f"F test of absorbed indicators: F({levels[0] - 1}, {dfe}) = {Fa:.3f}{'':>14}Prob > F = {stats.f.sf(Fa, levels[0] - 1, dfe):.3f}")
    else:
        _say("")
        _say("Absorbed degrees of freedom:")
        _say("-" * 53 + "+")
        _say(f"{' Absorbed FE':<13}| {'Categories':>10}  - {'Redundant':>9}  = {'Num. Coefs':>10} |")
        _say("-" * 13 + "+" + "-" * 39 + "|")
        for i, (a, L) in enumerate(zip(abs_names, levels)):
            red = L if (vce == "cluster" and df.loc[keep].groupby(a)[clname].nunique().max() == 1) else (1 if i else 0)
            _say(f"{_name(a, 12)} | {L:>10,}  {red:>10,}  {L - red:>12,} |")
        _say("-" * 53 + "+")


def c_reghdfe(c):
    c_areg(c, cmd="reghdfe")


def c_merge(c):
    raise StataError("merge needs a second dataset. In the SQL tab, add the other file with + Add a table and JOIN it to data, then Open as table.", 198)


def c_predict(c):
    e = _ST["est"]
    if not e:
        raise StataError("last estimates not found", 301)
    df = _df()
    a = c["args"].split()
    if not a:
        raise StataError("varlist required", 100)
    name = a[-1]
    if name in df.columns:
        raise StataError(f"variable {name} already defined", 110)
    fake = {"args": e["args"], "if": None, "in": None, "weight": None, "opts": {}}
    toks = e["args"].split()
    # rebuild X for every row (missing where a regressor is missing)
    _, Xall, names, ok, _, _ = _design(dict(fake, args=" ".join(toks)), df)
    out = []
    import io as _io
    X = _pd.DataFrame(0.0, index=df.index, columns=names)
    full = _design_rows(e, df, names)
    xb = full @ _np.asarray(e["res"].params)
    o = c["opts"]
    if _opt(o, "residuals", "resid") is not None:
        yv = _asnum(df[e["y"]])
        val = yv - xb if e["kind"] == "ols" else yv - _link(e["kind"], xb)
    elif _opt(o, "xb") is not None or e["kind"] == "ols":
        val = xb
    else:
        val = _link(e["kind"], xb)
    df[name] = _pd.Series(val, index=df.index).astype("float64")
    _set(df)
    n = int(df[name].isna().sum())
    if n:
        _say(f"({n:,} missing value{'s' if n != 1 else ''} generated)")


def _design_rows(e, df, names):
    cols = {}
    for n in names:
        if n == "_cons":
            cols[n] = _pd.Series(1.0, index=df.index)
        elif "#" in n:
            prod = _pd.Series(1.0, index=df.index)
            for part in n.split("#"):
                prod = prod * _one_term(part, df)
            cols[n] = prod
        else:
            cols[n] = _one_term(n, df)
    return _pd.DataFrame(cols)[names].values


def _one_term(n, df):
    if "=" in n:
        v, lev = n.split("=", 1)
        return (df[v] == lev).astype("float64").where(df[v].notna())
    m = _re.match(r"^(-?[\d.e+]+)\.(.+)$", n)
    if m and m.group(2) in df.columns:
        lev = float(m.group(1))
        return (_asnum(df[m.group(2)]) == lev).astype("float64").where(df[m.group(2)].notna())
    return _asnum(df[n])


def _link(kind, xb):
    if kind == "logit":
        return 1 / (1 + _np.exp(-xb))
    if kind == "probit":
        from scipy import stats
        return stats.norm.cdf(xb)
    if kind == "poisson":
        return _np.exp(xb)
    return xb


def c_test(c):
    e = _ST["est"]
    if not e:
        raise StataError("last estimates not found", 301)
    r, names = e["res"], e["names"]
    terms = [t for t in _re.split(r"[\s=]+", c["args"]) if t and t != "0"]
    idx = []
    for t in terms:
        hit = [i for i, n in enumerate(names) if n == t or n.endswith("." + t) or n.startswith(t + "=")]
        if not hit:
            raise StataError(f"{t} not found", 111)
        idx += hit
    R = _np.zeros((len(idx), len(names)))
    for k, i in enumerate(idx):
        R[k, i] = 1
    res = r.wald_test(R, scalar=True, use_f=e["kind"] == "ols")
    _say("")
    for k, i in enumerate(idx, 1):
        _say(f" ( {k})  {names[i]} = 0")
    _say("")
    if e["kind"] == "ols":
        _say(f"       F({len(idx)}, {int(r.df_resid)}) = {_f(float(res.statistic), 2, 8).strip()}")
        _say(f"            Prob > F = {_f(float(res.pvalue), 4, 8).strip()}")
    else:
        _say(f"           chi2({len(idx)}) = {_f(float(res.statistic), 2, 8).strip()}")
        _say(f"         Prob > chi2 = {_f(float(res.pvalue), 4, 8).strip()}")


def c_ttest(c):
    from scipy import stats
    df = _df()
    rows = _rows(df, c)
    o = c["opts"]
    by = _opt(o, "by")
    m = _re.match(r"^(\w+)\s*==\s*(.+)$", c["args"])
    unequal = _opt(o, "unequal") is not None

    def line(name, x):
        n, mu, sd = len(x), x.mean(), x.std(ddof=1)
        se = sd / _math.sqrt(n) if n else _np.nan
        t = stats.t.ppf(0.975, n - 1) if n > 1 else _np.nan
        _say(f"{_name(name, 8)} |{n:>9,}{_g(mu, 11)}{_g(se, 11)}{_g(sd, 11)}{_g(mu - t * se, 12)}{_g(mu + t * se, 11)}")
    head = lambda title: (_say(title), _say("-" * 78), _say(f"{'Variable':>8} |{'Obs':>9}{'Mean':>11}{'Std. err.':>11}{'Std. dev.':>11}{'[95% conf. interval]':>23}"), _say("-" * 9 + "+" + "-" * 68))
    if by:
        g = _unab(by, list(df.columns))
        v = _unab(c["args"].strip(), list(df.columns))
        d = df.loc[rows, [v, g]].dropna()
        levels = sorted(d[g].unique(), key=lambda z: (str(type(z)), z))
        if len(levels) != 2:
            raise StataError(f"more than 2 groups found, only 2 allowed ({len(levels)} found)", 420)
        a, b = _asnum(d.loc[d[g] == levels[0], v]), _asnum(d.loc[d[g] == levels[1], v])
        head(f"Two-sample t test with {'unequal' if unequal else 'equal'} variances")
        line(_cell(levels[0]), a)
        line(_cell(levels[1]), b)
        _say("-" * 9 + "+" + "-" * 68)
        r = stats.ttest_ind(a, b, equal_var=not unequal)
        dfree = (len(a) + len(b) - 2) if not unequal else ((a.var() / len(a) + b.var() / len(b)) ** 2 / ((a.var() / len(a)) ** 2 / (len(a) - 1) + (b.var() / len(b)) ** 2 / (len(b) - 1)))
        diff = a.mean() - b.mean()
        se = diff / r.statistic if r.statistic else _np.nan
        _say(f"{'diff':>8} |{'':>9}{_g(diff, 11)}{_g(se, 11)}{'':>11}{_g(diff - stats.t.ppf(.975, dfree) * se, 12)}{_g(diff + stats.t.ppf(.975, dfree) * se, 11)}")
        _say("-" * 78)
        _say(f"    diff = mean({_cell(levels[0])}) - mean({_cell(levels[1])}){'':>10}t = {_f(float(r.statistic), 4, 9).strip()}")
        _say(f"H0: diff = 0{'':>30}{'Satterthwaite' if unequal else ''} degrees of freedom = {_g(dfree, 0).strip()}")
        _say("")
        pt = float(r.pvalue)
        tl = stats.t.cdf(r.statistic, dfree)
        _say("    Ha: diff < 0                 Ha: diff != 0                 Ha: diff > 0")
        _say(f" Pr(T < t) = {tl:.4f}         Pr(|T| > |t|) = {pt:.4f}          Pr(T > t) = {1 - tl:.4f}")
        return
    if not m:
        raise StataError("use  ttest var == #,  ttest var1 == var2  or  ttest var, by(group)")
    v = _unab(m.group(1), list(df.columns))
    rhs = m.group(2).strip()
    x = _asnum(df.loc[rows, v])
    try:
        mu0 = float(rhs)
        x = x.dropna()
        head("One-sample t test")
        line(v, x)
        _say("-" * 78)
        r = stats.ttest_1samp(x, mu0)
        _say(f"    mean = mean({v}){'':>35}t = {_f(float(r.statistic), 4, 9).strip()}")
        _say(f"H0: mean = {_g(mu0, 0).strip()}{'':>34}Degrees of freedom = {len(x) - 1:>8,}")
        tl = stats.t.cdf(r.statistic, len(x) - 1)
        _say("")
        _say(f"   Ha: mean < {_g(mu0, 0).strip():<12}     Ha: mean != {_g(mu0, 0).strip():<12}      Ha: mean > {_g(mu0, 0).strip()}")
        _say(f" Pr(T < t) = {tl:.4f}         Pr(|T| > |t|) = {float(r.pvalue):.4f}          Pr(T > t) = {1 - tl:.4f}")
    except ValueError:
        w = _unab(rhs, list(df.columns))
        d = _pd.DataFrame({"a": x, "b": _asnum(df.loc[rows, w])}).dropna()
        head("Paired t test")
        line(v, d.a)
        line(w, d.b)
        _say("-" * 9 + "+" + "-" * 68)
        line("diff", d.a - d.b)
        _say("-" * 78)
        r = stats.ttest_rel(d.a, d.b)
        _say(f" mean(diff) = mean({v} - {w}){'':>22}t = {_f(float(r.statistic), 4, 9).strip()}")
        _say(f" H0: mean(diff) = 0{'':>26}Degrees of freedom = {len(d) - 1:>8,}")
        tl = stats.t.cdf(r.statistic, len(d) - 1)
        _say("")
        _say(f" Pr(T < t) = {tl:.4f}         Pr(|T| > |t|) = {float(r.pvalue):.4f}          Pr(T > t) = {1 - tl:.4f}")


def c_correlate(c, pairwise=False):
    df = _df()
    rows = _rows(df, c)
    cols = _vars(c["args"], df) if c["args"] else [x for x in df.columns if df[x].dtype.kind in "biuf"]
    d = df.loc[rows, cols].apply(_asnum)
    if not pairwise:
        d = d.dropna()
        _say(f"(obs={len(d):,})")
        _say("")
    m = d.corr()
    sig = _opt(c["opts"], "sig") is not None
    for start in range(0, len(cols), 7):
        block = cols[start: start + 7]
        _say(f"{'':>13}|" + "".join(f"{_name(b, 9)}" for b in block))
        _say("-" * 13 + "+" + "-" * (9 * len(block)))
        for i, a in enumerate(cols):
            if i < start:
                continue
            vals = [m.loc[a, b] if cols.index(b) <= i else None for b in block]
            _say(f"{_name(a)} |" + "".join(_f(v, 4, 9) if v is not None else " " * 9 for v in vals))
            if pairwise and sig:
                from scipy import stats
                ps = []
                for b in block:
                    if cols.index(b) < i:
                        pair = d[[a, b]].dropna()
                        ps.append(_f(stats.pearsonr(pair[a], pair[b])[1], 4, 9))
                    else:
                        ps.append(" " * 9)
                _say(f"{'':>13}|" + "".join(ps))
                _say(f"{'':>13}|")
        _say("")


def c_pwcorr(c):
    c_correlate(c, pairwise=True)


def c_tabstat(c):
    df = _df()
    rows = _rows(df, c)
    cols = _vars(c["args"], df)
    o = c["opts"]
    stats_ = (_opt(o, "statistics", "stats") or "mean").replace(",", " ").split()
    fn = {"mean": "mean", "n": "count", "count": "count", "sum": "sum", "sd": "std", "min": "min", "max": "max", "median": "median", "p50": "median", "var": "var", "range": None, "iqr": None, "p25": None, "p75": None, "semean": "sem", "cv": None}
    by = _opt(o, "by")
    d = df.loc[rows]

    def compute(x, s):
        x = _asnum(x).dropna()
        if s in ("p25", "p75", "p10", "p90", "p5", "p95", "p1", "p99"):
            return x.quantile(int(s[1:]) / 100)
        if s == "iqr":
            return x.quantile(.75) - x.quantile(.25)
        if s == "range":
            return x.max() - x.min()
        if s == "cv":
            return x.std() / x.mean()
        if s not in fn:
            raise StataError(f"{s} is not a valid statistic", 198)
        return getattr(x, fn[s])()
    if by:
        g = _unab(by, list(df.columns))
        _say("")
        _say(f"Summary statistics: {' '.join(stats_)}")
        _say(f"Group variable: {g}")
        _say("")
        _say(f"{_name(g)} |" + "".join(_name(cc, 10) for cc in cols))
        _say("-" * 13 + "+" + "-" * (10 * len(cols)))
        levels = sorted(d[g].dropna().unique(), key=lambda z: (str(type(z)), z))
        for lev in levels + ["Total"]:
            part = d if lev == "Total" else d[d[g] == lev]
            for i, s in enumerate(stats_):
                _say(f"{_name(_cell(lev) if i == 0 else '')} |" + "".join(_g(compute(part[cc], s), 10) for cc in cols))
            if lev == levels[-1] if levels else False:
                _say("-" * 13 + "+" + "-" * (10 * len(cols)))
        return
    _say("")
    _say(f"{'Stats':>9} |" + "".join(_name(cc, 10) for cc in cols))
    _say("-" * 10 + "+" + "-" * (10 * len(cols)))
    for s in stats_:
        _say(f"{s:>9} |" + "".join(_g(compute(d[cc], s), 10) for cc in cols))
    _say("-" * 10 + "+" + "-" * (10 * len(cols)))


def c_oneway(c):
    from scipy import stats
    df = _df()
    rows = _rows(df, c)
    a = c["args"].split()
    y, g = _unab(a[0], list(df.columns)), _unab(a[1], list(df.columns))
    d = df.loc[rows, [y, g]].dropna()
    d[y] = _asnum(d[y])
    groups = [grp[y].values for _, grp in d.groupby(g)]
    grand = d[y].mean()
    ssb = sum(len(x) * (x.mean() - grand) ** 2 for x in groups)
    ssw = sum(((x - x.mean()) ** 2).sum() for x in groups)
    k, n = len(groups), len(d)
    F = (ssb / (k - 1)) / (ssw / (n - k))
    p = stats.f.sf(F, k - 1, n - k)
    if _opt(c["opts"], "tabulate") is not None:
        _say(f"{_name(g)} |{'Mean':>12}{'Std. dev.':>12}{'Freq.':>10}")
        _say("-" * 13 + "+" + "-" * 34)
        for lev, grp in d.groupby(g):
            _say(f"{_name(_cell(lev))} |{_g(grp[y].mean(), 12)}{_g(grp[y].std(), 12)}{len(grp):>10,}")
        _say("")
    _say(f"{'Analysis of variance':^78}")
    _say(f"{'Source':>12}{'SS':>16}{'df':>10}{'MS':>14}{'F':>10}{'Prob > F':>12}")
    _say("-" * 78)
    _say(f"{'Between groups':>16}{_g(ssb, 12)}{k - 1:>10}{_g(ssb / (k - 1), 14)}{_f(F, 2, 10)}{_f(p, 4, 12)}")
    _say(f"{'Within groups':>16}{_g(ssw, 12)}{n - k:>10,}{_g(ssw / (n - k), 14)}")
    _say("-" * 78)
    _say(f"{'Total':>16}{_g(ssb + ssw, 12)}{n - 1:>10,}{_g((ssb + ssw) / (n - 1), 14)}")
    stat = stats.bartlett(*groups) if all(len(x) > 1 for x in groups) else None
    if stat:
        _say("")
        _say(f"Bartlett's equal-variances test: chi2({k - 1}) = {stat.statistic:.4f}    Prob>chi2 = {stat.pvalue:.3f}")


def c_anova(c):
    a = c["args"].split()
    if len(a) == 2:
        return c_oneway(c)
    sm = _sm()
    from statsmodels.formula.api import ols
    df = _df()
    rows = _rows(df, c)
    y = _unab(a[0], list(df.columns))
    terms = []
    for t in a[1:]:
        if t.startswith("c."):
            terms.append(f"Q('{_unab(t[2:], list(df.columns))}')")
        else:
            terms.append(f"C(Q('{_unab(t, list(df.columns))}'))")
    d = df.loc[rows].copy()
    d[y] = _asnum(d[y])
    model = ols(f"Q('{y}') ~ " + " + ".join(terms), data=d).fit()
    t = sm.stats.anova_lm(model, typ=2)
    _say(f"{'Number of obs = ' + format(int(model.nobs), ',') + '    R-squared = ' + format(model.rsquared, '.4f'):^78}")
    _say(f"{'Root MSE = ' + _g(_math.sqrt(model.mse_resid), 0).strip() + '    Adj R-squared = ' + format(model.rsquared_adj, '.4f'):^78}")
    _say("")
    _say(f"{'Source':>16} | {'Partial SS':>12}{'df':>8}{'MS':>13}{'F':>10}{'Prob>F':>10}")
    _say("-" * 17 + "+" + "-" * 55)
    for name, row in t.iterrows():
        label = _re.sub(r"C\(Q\('(.+?)'\)\)|Q\('(.+?)'\)", lambda m: m.group(1) or m.group(2), name).replace("Residual", "Residual")
        F, p = row.get("F"), row.get("PR(>F)")
        _say(f"{label:>16} | {_g(row['sum_sq'], 12)}{int(row['df']):>8,}{_g(row['sum_sq'] / row['df'], 13)}{_f(F, 2, 10) if F == F else ' ' * 10}{_f(p, 4, 10) if p == p else ''}")


# ------------------------------------------------------------------ graphs (drawn by the page)
def _graph(g):
    _ST["graphs"].append(g)


def _sample_pts(x, y, cap=4000):
    n = len(x)
    if n <= cap:
        return x, y
    idx = _np.linspace(0, n - 1, cap).astype(int)
    return x[idx], y[idx]


def c_histogram(c):
    df = _df()
    v = _vars(c["args"], df, one=True)[0]
    x = _asnum(df.loc[_rows(df, c), v]).dropna()
    _graph({"kind": "hist", "values": x.values.tolist()[:200000], "label": _ST["labels"].get(v, v), "title": f"Histogram of {v}"})
    _say(f"(bin={int(_opt(c['opts'], 'bin') or max(5, min(50, round(2 * len(x) ** (1 / 3)))))}, start={_g(x.min(), 0).strip()}, width={_g((x.max() - x.min()) / max(1, int(_opt(c['opts'], 'bin') or max(5, min(50, round(2 * len(x) ** (1 / 3)))))), 0).strip()})")


def c_scatter(c, fit=False):
    df = _df()
    a = _vars(c["args"], df)
    if len(a) < 2:
        raise StataError("too few variables specified", 102)
    y, x = a[0], a[-1]
    d = df.loc[_rows(df, c), [x, y]].apply(_asnum).dropna()
    xs, ys = _sample_pts(d[x].values, d[y].values)
    g = {"kind": "scatter", "pts": [{"x": float(p), "y": float(q)} for p, q in zip(xs, ys)], "xLabel": _ST["labels"].get(x, x), "yLabel": _ST["labels"].get(y, y), "title": f"{y} against {x}"}
    if fit and len(d) > 2:
        b, a0 = _np.polyfit(d[x].values, d[y].values, 1)
        g["fit"] = {"a": float(a0), "b": float(b)}
    _graph(g)


def c_line(c):
    df = _df()
    a = _vars(c["args"], df)
    x, ys = a[-1], a[:-1]
    d = df.loc[_rows(df, c), a].copy()
    d = d.sort_values(x)
    kind = "date" if d[x].dtype.kind == "M" else "num"
    xs = (d[x].astype("int64") // 10 ** 6).values if kind == "date" else _asnum(d[x]).values
    series = []
    for y in ys:
        yy = _asnum(d[y]).values
        ok = ~(_np.isnan(yy) | _np.isnan(xs.astype(float)))
        px, py = _sample_pts(xs[ok], yy[ok])
        series.append({"name": _ST["labels"].get(y, y), "pts": [[float(p), float(q)] for p, q in zip(px, py)]})
    _graph({"kind": "line", "series": series, "x": kind, "title": " and ".join(ys) + f" over {x}"})


def c_twoway(c):
    body = c["args"]
    plots = _re.findall(r"\(([^()]*)\)", body) or [body]
    done = False
    for p in plots:
        parts = p.split(None, 1)
        if not parts:
            continue
        kind, rest = parts[0], parts[1] if len(parts) > 1 else ""
        sub = dict(c, args=rest, cmd=kind)
        if kind in ("scatter", "sc"):
            fit = any(q.split()[0] in ("lfit", "lfitci") for q in plots if q.split())
            c_scatter(sub, fit=fit)
            done = True
        elif kind in ("line", "connected", "tsline"):
            c_line(sub)
            done = True
    if not done:
        raise StataError("twoway: use (scatter y x), (lfit y x) or (line y x)")


def c_graph(c):
    a = c["args"].split(None, 1)
    if not a:
        raise StataError("graph bar, graph hbar or graph box")
    kind, rest = a[0], a[1] if len(a) > 1 else ""
    df = _df()
    over = _opt(c["opts"], "over")
    if kind in ("bar", "hbar"):
        m = _re.match(r"^(?:\((\w+)\)\s*)?(.+)$", rest.strip())
        stat, var = (m.group(1) or "mean"), _vars(m.group(2), df, one=True)[0]
        d = df.loc[_rows(df, c)]
        x = _asnum(d[var])
        f = {"mean": "mean", "sum": "sum", "count": "count", "median": "median", "max": "max", "min": "min", "sd": "std"}.get(stat, "mean")
        if over:
            g = _unab(over.split(",")[0].strip(), list(df.columns))
            s = x.groupby(d[g]).agg(f).sort_values(ascending=False)
            rows = [{"label": _cell(k), "value": float(v)} for k, v in s.items()][:40]
        else:
            rows = [{"label": var, "value": float(getattr(x, f)())}]
        _graph({"kind": "bars", "rows": rows, "title": f"{stat} of {var}" + (f" by {over}" if over else "")})
        return
    if kind == "box":
        var = _vars(rest, df, one=True)[0]
        d = df.loc[_rows(df, c)]
        if over:
            g = _unab(over.split(",")[0].strip(), list(df.columns))
            groups = [{"name": _cell(k), "values": _asnum(grp[var]).dropna().values.tolist()[:20000]} for k, grp in d.groupby(g)][:30]
        else:
            groups = [{"name": var, "values": _asnum(d[var]).dropna().values.tolist()[:20000]}]
        _graph({"kind": "strip", "groups": groups, "title": f"{var}" + (f" by {over}" if over else "")})
        return
    if kind == "twoway":
        return c_twoway(dict(c, args=rest))
    raise StataError(f"graph {kind} is not available here; use graph bar, graph hbar, graph box or twoway")


def c_help(c):
    _say("Commands you can use here, on the open table:")
    _say("")
    groups = [
        ("Look", "describe  summarize [, detail]  tabulate a [b] [, row col chi2 missing]  list [vars] [in 1/20]  count  codebook  tabstat x, by(g) stat(mean sd n)"),
        ("Change", "generate  replace  egen (mean sum count max min sd median rank group tag rowmean rowtotal pctile std)  drop  keep  rename  sort  gsort  order"),
        ("", "label variable  encode  decode  destring  tostring  recode  collapse (mean) x (sum) y, by(g)  duplicates report|drop|tag  sample  preserve  restore"),
        ("Models", "regress [, robust vce(cluster g)]  logit  logistic  probit  poisson  predict [, xb pr resid]  test  ttest  correlate  pwcorr  oneway  anova"),
        ("Margins", "margins  margins i.g  margins, dydx(*) [atmeans]  margins, at(x=(10 20 30))   (after regress, logit, probit, poisson)"),
        ("Plots", "coefplot [vars] [, cons]  (forest plot of the last model or margins)   lroc  (ROC curve and area, after logit or probit)"),
        ("Survival", "stset time, failure(died)  sts list [, by(g)]  sts graph [, by(g)]  sts test g  stcox x i.g [, nohr efron]"),
        ("Multilevel", "mixed y x || school: [x] [, reml]   (one grouping level; independent random effects)"),
        ("Survey", "svyset psu [pw=w], strata(s)  svy: mean x  svy: total x  svy: regress y x  svy: logit y x   (linearized standard errors)"),
        ("Panel", "xtset id [time]  xtreg y x, fe|re|be [vce(cluster g)]  areg y x, absorb(g)  reghdfe y x, absorb(g1 g2) [vce(cluster g)]"),
        ("Graphs", "histogram x  scatter y x  twoway (scatter y x) (lfit y x)  line y x  graph bar (mean) y, over(g)  graph box y, over(g)"),
        ("Other", "display  set seed #  by g: / bysort g:  if  in  [aw=w] [fw=w] [pw=w]  i.factor  c.x#c.z   * comments and // comments"),
    ]
    for a, b in groups:
        _say(f"{a:>8}  {b}")


def c_codebook(c):
    df = _df()
    cols = _vars(c["args"], df) if c["args"] else list(df.columns)
    for col in cols:
        s = df[col]
        _say(_LINE)
        _say(f"{col:<40}{_ST['labels'].get(col, '(unlabeled)'):>38}")
        _say(_LINE)
        _say("")
        if s.dtype.kind in "biuf":
            x = _asnum(s)
            _say(f"{'Type:':>20} Numeric")
            _say(f"{'Range:':>20} [{_g(x.min(), 0).strip()},{_g(x.max(), 0).strip()}]")
            _say(f"{'Unique values:':>20} {x.nunique():,}{'Missing .:':>26} {int(x.isna().sum()):,}/{len(x):,}")
            _say(f"{'Mean:':>20} {_g(x.mean(), 0).strip()}")
            _say(f"{'Std. dev.:':>20} {_g(x.std(), 0).strip()}")
        else:
            _say(f"{'Type:':>20} String")
            _say(f"{'Unique values:':>20} {s.nunique():,}{'Missing \"\":':>26} {int(_miss(s).sum()):,}/{len(s):,}")
            top = s[~_miss(s)].value_counts().head(5)
            _say(f"{'Tabulation:':>20} Freq.  Value")
            for k, n in top.items():
                _say(f"{'':>20} {n:>5,}  \"{k}\"")
        _say("")


# ------------------------------------------------------------------ margins (after regress, logit, probit, poisson)
def _model_vars(args):
    """the variables named on the right of an estimation command, and which are factors (i.)"""
    out, fac = [], set()
    for t in args.split()[1:]:
        for part in [p for p in t.split("#") if p]:
            isf = part.startswith(("i.", "ib"))
            v = _re.sub(r"^(?:i(?:b(?:\d+|n|first|last)?)?|c)\.", "", part)
            if v not in out:
                out.append(v)
            if isf:
                fac.add(v)
    return out, fac


def _jac(f, b, eps=1e-6):
    b = _np.asarray(b, float)
    f0 = _np.atleast_1d(f(b))
    J = _np.zeros((len(f0), len(b)))
    for j in range(len(b)):
        h = eps * max(1.0, abs(b[j]))
        bp, bm = b.copy(), b.copy()
        bp[j] += h
        bm[j] -= h
        J[:, j] = (_np.atleast_1d(f(bp)) - _np.atleast_1d(f(bm))) / (2 * h)
    return f0, J


def c_margins(c):
    e = _ST["est"]
    if not e or e.get("kind") not in ("ols", "logit", "probit", "poisson") or "ok" not in e:
        raise StataError("margins works here after regress, logit, logistic, probit or poisson", 301)
    df = _df()
    o = c["opts"]
    names, kind, res = e["names"], e["kind"], e["res"]
    b = _np.asarray(res.params, float)
    V = _np.asarray(res.cov_params(), float)
    ok = e["ok"]
    base = df.loc[ok].copy()
    w = e.get("w")
    wv = _np.ones(len(base)) if w is None else _np.asarray(w, float)
    wv = wv / wv.sum()
    mvars, fac = _model_vars(e["args"])
    atmeans = _opt(o, "atmeans") is not None
    means = {n: float(_np.average(_design_rows(e, base, [n])[:, 0], weights=wv)) for n in names}

    def X_of(d, focus=()):
        X = _design_rows(e, d, names)
        if atmeans:
            touched = [j for j, n in enumerate(names) if n != "_cons" and not any(_re.search(rf"(^|[.#=]){_re.escape(v)}($|[#=])", n) for v in focus)]
            for j in touched:
                X[:, j] = means[names[j]]
        return X

    def mean_pred(d, focus=()):
        X = X_of(d, focus)
        return lambda bb: float(_np.dot(wv, _link(kind, X @ bb)))

    rows = []                                                        # (label, estimate, se)
    dydx = _opt(o, "dydx", "eyex")
    at = _opt(o, "at")
    terms = [t for t in c["args"].split() if t]
    if dydx is not None:
        want = mvars if dydx.strip() in ("*", "_all") else [_unab(v.replace("i.", ""), list(df.columns)) for v in dydx.split()]
        for v in want:
            if v not in mvars:
                raise StataError(f"variable {v} not found in list of covariates", 322)
            if v in fac:
                levels = sorted(base[v].dropna().unique(), key=lambda x: (str(type(x)), x))
                d0 = base.copy()
                d0[v] = levels[0]
                f0 = mean_pred(d0, (v,))
                for lev in levels[1:]:
                    d1 = base.copy()
                    d1[v] = lev
                    f1 = mean_pred(d1, (v,))
                    est, J = _jac(lambda bb: f1(bb) - f0(bb), b)
                    rows.append((f"{lev}.{v}" if not isinstance(lev, str) else f"{v}={lev}", float(est[0]), float(_np.sqrt(J @ V @ J.T)[0, 0])))
            else:
                x = _asnum(base[v])
                h = 1e-4 * max(1.0, float(_np.nanstd(x)))
                dp, dm = base.copy(), base.copy()
                dp[v] = x + h
                dm[v] = x - h
                fp, fm = mean_pred(dp, (v,)), mean_pred(dm, (v,))
                est, J = _jac(lambda bb: (fp(bb) - fm(bb)) / (2 * h), b)
                rows.append((v, float(est[0]), float(_np.sqrt(J @ V @ J.T)[0, 0])))
        title, what = "Average marginal effects", "dy/dx"
    elif at:
        m = _re.match(r"^\s*(\w+)\s*=\s*\(?([^)]*)\)?\s*$", at)
        if not m:
            raise StataError("at(): write at(x=(1 2 3)) or at(x=5)", 198)
        v = _unab(m.group(1), list(df.columns))
        vals = _numlist(m.group(2)) if _re.search(r"[(/]|\bto\b", m.group(2)) else [float(z) for z in m.group(2).split()]
        for val in vals:
            d1 = base.copy()
            d1[v] = val
            est, J = _jac(mean_pred(d1, (v,)), b)
            rows.append((f"{v}={_g(val, 0).strip()}", float(est[0]), float(_np.sqrt(J @ V @ J.T)[0, 0])))
        title, what = "Predictive margins", "Margin"
    elif terms:
        for t in terms:
            v = _unab(t.replace("i.", ""), list(df.columns))
            levels = sorted(base[v].dropna().unique(), key=lambda x: (str(type(x)), x))
            if v not in fac and len(levels) > 12:
                raise StataError(f"{v} is not a factor variable; use at({v}=(…)) for chosen values", 198)
            for lev in levels:
                d1 = base.copy()
                d1[v] = lev
                est, J = _jac(mean_pred(d1, (v,)), b)
                rows.append((f"{lev}.{v}" if not isinstance(lev, str) else f"{v}={lev}", float(est[0]), float(_np.sqrt(J @ V @ J.T)[0, 0])))
        title, what = "Predictive margins", "Margin"
    else:
        est, J = _jac(mean_pred(base), b)
        rows.append(("_cons", float(est[0]), float(_np.sqrt(J @ V @ J.T)[0, 0])))
        title, what = "Predictive margins", "Margin"
    from scipy import stats
    use_t = kind == "ols"
    dfr = float(res.df_resid) if use_t else None
    crit = stats.t.ppf(0.975, dfr) if use_t else stats.norm.ppf(0.975)
    resp = {"ols": "Linear prediction, predict()", "logit": "Pr(" + e["y"] + "), predict()", "probit": "Pr(" + e["y"] + "), predict()", "poisson": "Predicted number of events, predict()"}[kind]
    _say(f"{(title + (' at means' if atmeans else '')):<47}Number of obs = {int(ok.sum()):>9,}")
    _say(f"Model VCE: {'OLS' if kind == 'ols' else 'OIM'}")
    _say("")
    _say(f"Expression: {resp}")
    if dydx is not None:
        _say(f"dy/dx wrt:  {' '.join(r[0] for r in rows)}")
    _say("")
    stat = [r[1] / r[2] if r[2] > 0 else _np.nan for r in rows]
    p = [2 * (stats.t.sf(abs(s), dfr) if use_t else stats.norm.sf(abs(s))) for s in stat]
    _say(_LINE)
    _say(f"{'':>12} |{'Delta-method':>22}")
    _coef_table("", [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows], stat, p, [r[1] - crit * r[2] for r in rows], [r[1] + crit * r[2] for r in rows], "t" if use_t else "z", what)
    _ST["margins"] = rows


# ------------------------------------------------------------------ survival: stset, sts list | graph | test, stcox
def c_stset(c):
    df = _df()
    a = c["args"].split()
    if not a:
        raise StataError("time variable required", 100)
    t = _unab(a[0], list(df.columns))
    f = _opt(c["opts"], "failure")
    fv = _unab(f.split("==")[0].strip(), list(df.columns)) if f else None
    tt = _asnum(df[t])
    if (tt < 0).any():
        raise StataError(f"{t} has negative values; survival time must be 0 or more", 498)
    _ST["st"] = {"t": t, "f": fv}
    ok = tt.notna() & (tt > 0)
    fails = int((_asnum(df.loc[ok, fv]).fillna(0) != 0).sum()) if fv else int(ok.sum())
    _say(f"Survival-time data settings")
    _say("")
    _say(f"   Failure event: {fv + ' != 0 & ' + fv + ' < .' if fv else '(assumed to fail at time=' + t + ')'}")
    _say(f"Observed time interval: (0, {t}]")
    _say("")
    _say(_LINE)
    _say(f"{int(len(df)):>12,}  total observations")
    if int((~ok).sum()):
        _say(f"{int((~ok).sum()):>12,}  observations end on or before enter() or have missing time")
    _say(_LINE)
    _say(f"{int(ok.sum()):>12,}  observations remaining, representing")
    _say(f"{fails:>12,}  failures in single-record/single-failure data")
    _say(f"{_g(float(tt[ok].sum()), 12)}  total analysis time at risk and under observation")


def _st():
    s = _ST.get("st")
    if not s:
        raise StataError("data not st; use stset", 119)
    return s


def _km(t, d):
    """Kaplan-Meier: event times, at risk, events, S(t), Greenwood se"""
    order = _np.argsort(t, kind="mergesort")
    t, d = t[order], d[order]
    times = _np.unique(t[d > 0])
    S, var, out = 1.0, 0.0, []
    for u in times:
        n = int((t >= u).sum())
        k = int(((t == u) & (d > 0)).sum())
        S *= 1 - k / n
        var += k / (n * (n - k)) if n > k else _np.inf
        out.append((float(u), n, k, S, S * _math.sqrt(var) if _np.isfinite(var) else _np.nan))
    return out


def _st_frame(c, extra=()):
    s = _st()
    df = _df()
    cols = [s["t"]] + ([s["f"]] if s["f"] else []) + list(extra)
    d = df.loc[_rows(df, c), cols].copy()
    d["_t"] = _asnum(d[s["t"]])
    d["_d"] = (_asnum(d[s["f"]]).fillna(0) != 0).astype(float) if s["f"] else 1.0
    d = d[d["_t"].notna() & (d["_t"] > 0)]
    return d


def c_sts(c):
    a = c["args"].split()
    sub = (a[0] if a else "list").lower()
    by = _opt(c["opts"], "by")
    rest = a[1:]
    if sub.startswith("t"):                                        # sts test g
        if not rest:
            raise StataError("varlist required: sts test group", 100)
        g = _unab(rest[0], list(_df().columns))
        d = _st_frame(c, [g]).dropna(subset=[g])
        from statsmodels.duration.survfunc import survdiff
        chi2, p = survdiff(d["_t"].values, d["_d"].values, d[g].values)
        levels = sorted(d[g].unique(), key=lambda x: (str(type(x)), x))
        _say(f"Equality of survivor functions")
        _say(f"Log-rank test")
        _say("")
        _say(f"{_name(g)} |  Observed       Expected")
        _say("-" * 13 + "+" + "-" * 26)
        tt, dd = d["_t"].values, d["_d"].values
        times = _np.unique(tt[dd > 0])
        for lev in levels:
            gi = (d[g] == lev).values
            obs = dd[gi].sum()
            exp = sum(((tt[gi] >= u).sum()) * (((tt == u) & (dd > 0)).sum()) / max(1, (tt >= u).sum()) for u in times)
            _say(f"{_name(str(lev))} | {_g(obs, 9)}  {_g(exp, 13)}")
        _say("-" * 13 + "+" + "-" * 26)
        _say(f"{'Total':>12} | {_g(dd.sum(), 9)}  {_g(dd.sum(), 13)}")
        _say("")
        _say(f"{'':>20}chi2({len(levels) - 1}) = {_f(float(chi2), 2, 8)}")
        _say(f"{'':>20}Pr>chi2 = {_f(float(p), 4, 8)}")
        _ST["r"] = {"chi2": float(chi2), "p": float(p)}
        return
    g = _unab(by, list(_df().columns)) if by else None
    d = _st_frame(c, [g] if g else [])
    groups = [(None, d)] if not g else [(lev, d[d[g] == lev]) for lev in sorted(d[g].dropna().unique(), key=lambda x: (str(type(x)), x))]
    if sub.startswith("g"):                                        # sts graph [, by(g)]
        series = []
        for lev, part in groups:
            km = _km(part["_t"].values, part["_d"].values)
            pts, prev = [[0.0, 1.0]], 1.0
            for u, n, k, S, se in km:
                pts += [[u, prev], [u, S]]
                prev = S
            pts.append([float(part["_t"].max()), prev])
            series.append({"name": "Survival" if lev is None else f"{g} = {lev}", "pts": pts})
        _graph({"kind": "line", "series": series, "x": "num", "yLabel": "Probability of surviving", "xLabel": "Analysis time", "title": "Kaplan–Meier survival estimate" + (f" by {g}" if g else ""), "zero": True})
        _say("(Kaplan–Meier survival curve drawn below)")
        return
    for lev, part in groups:                                       # sts list
        if g:
            _say(f"{g} = {lev}")
        _say(f"{'Time':>9} {'Beg. total':>11} {'Fail':>6} {'Survivor function':>18} {'Std. err.':>10}   [95% conf. int.]")
        _say("-" * 78)
        for u, n, k, S, se in _km(part["_t"].values, part["_d"].values):
            if 0 < S < 1:                                          # log-log interval, as Stata
                v = (se / (S * _math.log(S))) ** 2 if S > 0 else _np.nan
                z = 1.959963984540054
                lo, hi = S ** _math.exp(z * _math.sqrt(v)), S ** _math.exp(-z * _math.sqrt(v))
            else:
                lo = hi = _np.nan
            _say(f"{_g(u, 9)} {n:>11,} {k:>6,} {_f(S, 4, 18)} {_f(se, 4, 10)}   {_f(lo, 4, 7)} {_f(hi, 4, 7)}")
        _say("-" * 78)


def c_stcox(c):
    s = _st()
    df = _df()
    from statsmodels.duration.hazard_regression import PHReg
    df2 = df.copy()
    df2["_st_t"] = _asnum(df[s["t"]])
    y, X, names, ok, w, _ = _design(dict(c, args="_st_t " + c["args"]), df2)
    X = X[(df2.loc[X.index, "_st_t"] > 0).values]
    X = X[[n for n in X.columns if n != "_cons"]]
    if not len(X.columns):
        raise StataError("no covariates: stcox needs at least one", 102)
    t = df2.loc[X.index, "_st_t"].values
    d = (_asnum(df.loc[X.index, s["f"]]).fillna(0) != 0).astype(float).values if s["f"] else _np.ones(len(X))
    ties = "efron" if _opt(c["opts"], "efron") is not None else "breslow"
    r = PHReg(t, X.values, status=d, ties=ties).fit()
    null = PHReg(t, _np.zeros((len(t), 1)), status=d, ties=ties).loglike(_np.zeros(1))
    lr = 2 * (r.llf - null)
    from scipy import stats
    names = list(X.columns)
    _say(f"Cox regression with {'Efron' if ties == 'efron' else 'Breslow'} method for ties")
    _say("")
    _say(f"No. of subjects = {len(t):>12,}{'':<18}Number of obs = {len(t):>9,}")
    _say(f"No. of failures = {int(d.sum()):>12,}")
    _say(f"Time at risk    = {_g(float(t.sum()), 12)}")
    _say(f"{'':<47}LR chi2({len(names)})    = {_f(float(lr), 2, 9)}")
    _say(f"Log likelihood = {_g(float(r.llf), 10).strip():<29}Prob > chi2   = {_f(float(stats.chi2.sf(lr, len(names))), 4, 9)}")
    _say("")
    b, se = _np.asarray(r.params), _np.asarray(r.bse)
    z = b / se
    p = 2 * stats.norm.sf(_np.abs(z))
    lo, hi = b - 1.959963984540054 * se, b + 1.959963984540054 * se
    if _opt(c["opts"], "nohr") is not None:
        _coef_table("_t", names, b, se, z, p, lo, hi, "z")
    else:
        _coef_table("_t", names, _np.exp(b), _np.exp(b) * se, z, p, _np.exp(lo), _np.exp(hi), "z", "Haz. ratio")
    _ST["est"] = {"cmd": "stcox", "res": r, "names": names, "y": "_t", "args": c["args"], "kind": "cox"}


# ------------------------------------------------------------------ multilevel: mixed y x || g: [z] [, reml]
def c_mixed(c):
    df = _df()
    parts = [p.strip() for p in c["args"].split("||")]
    if len(parts) < 2:
        raise StataError("random-effects equation required: mixed y x || group:", 198)
    if len(parts) > 2:
        raise StataError("only one level of grouping is supported here (y x || group:)", 198)
    m = _re.match(r"^(\w+)\s*:\s*(.*)$", parts[1])
    if not m:
        raise StataError("write the group as  || group:", 198)
    g = _unab(m.group(1), list(df.columns))
    slopes = [_unab(v, list(df.columns)) for v in m.group(2).split() if v and v != "_cons"]
    y, X, names, ok, w, yname = _design(dict(c, args=parts[0]), df)
    grp = df.loc[X.index, g]
    keep = grp.notna()
    for v in slopes:
        keep &= _asnum(df.loc[X.index, v]).notna()
    y, X, grp = y[keep], X[keep], grp[keep]
    Z = _np.column_stack([_np.ones(len(X))] + [_asnum(df.loc[X.index, v]).values for v in slopes])
    import statsmodels.api as sm
    from statsmodels.regression.mixed_linear_model import MixedLMParams
    reml = _opt(c["opts"], "reml") is not None
    mod = sm.MixedLM(y.values, X.values, groups=_pd.factorize(grp)[0], exog_re=Z)
    k_re = Z.shape[1]
    free = MixedLMParams.from_components(_np.ones(X.shape[1]), _np.eye(k_re))   # independent random effects, Stata's default
    r = mod.fit(reml=reml, free=free if k_re > 1 else None, method=["lbfgs", "bfgs", "cg"])
    from scipy import stats
    sizes = grp.value_counts()
    b, se = _np.asarray(r.fe_params), _np.asarray(r.bse_fe)
    z = b / se
    p = 2 * stats.norm.sf(_np.abs(z))
    wald = float(b[:-1] @ _np.linalg.solve(_np.asarray(r.cov_params())[: len(b) - 1, : len(b) - 1], b[:-1])) if len(b) > 1 else _np.nan
    _say(f"Mixed-effects {'REML' if reml else 'ML'} regression{'':<20}Number of obs     = {len(y):>9,}")
    _say(f"Group variable: {g:<31}Number of groups  = {len(sizes):>9,}")
    _say(f"{'':<47}Obs per group:")
    _say(f"{'':<47}{'min':>14} = {int(sizes.min()):>9,}")
    _say(f"{'':<47}{'avg':>14} = {_f(float(sizes.mean()), 1, 9)}")
    _say(f"{'':<47}{'max':>14} = {int(sizes.max()):>9,}")
    _say(f"{'':<47}Wald chi2({len(b) - 1}){'':<6}= {_f(wald, 2, 9)}")
    _say(f"Log {'restricted-' if reml else ''}likelihood = {_g(float(r.llf), 10).strip():<{max(1, 29 - (11 if reml else 0))}}Prob > chi2       = {_f(float(stats.chi2.sf(wald, len(b) - 1)) if len(b) > 1 else _np.nan, 4, 9)}")
    _say("")
    lo, hi = b - 1.959963984540054 * se, b + 1.959963984540054 * se
    _coef_table(yname, names, b, se, z, p, lo, hi, "z")
    cov = _np.asarray(r.cov_re)
    _say("")
    _say(f"{'Random-effects parameters':>28} |   Estimate")
    _say("-" * 29 + "+" + "-" * 12)
    _say(f"{g + ': ' + ('Independent' if k_re > 1 else 'Identity'):<29}|")
    labs = ["_cons"] + slopes
    for i, lab in enumerate(labs):
        _say(f"{'var(' + lab + ')':>28} | {_g(float(cov[i, i]), 10)}")
    _say("-" * 29 + "+" + "-" * 12)
    _say(f"{'var(Residual)':>28} | {_g(float(r.scale), 10)}")
    _say(_LINE)
    if not reml:
        ols = sm.OLS(y.values, X.values).fit()
        chib = max(0.0, 2 * (float(r.llf) - float(ols.llf)))
        pv = 0.5 * stats.chi2.sf(chib, 1) if k_re == 1 else float(stats.chi2.sf(chib, k_re))
        _say(f"LR test vs. linear model: {'chibar2(01)' if k_re == 1 else 'chi2(' + str(k_re) + ')'} = {_f(chib, 2, 0).strip()}{'':<10}Prob >= {'chibar2' if k_re == 1 else 'chi2'} = {_f(pv, 4, 0).strip()}")
    icc = float(cov[0, 0]) / (float(cov[0, 0]) + float(r.scale)) if k_re == 1 else None
    if icc is not None:
        _say(f"Intraclass correlation (share of variance between {g}s) = {_f(icc, 4, 0).strip()}")
    _say("(Variance components are estimates only; their standard errors are not computed here.)")
    _ST["est"] = {"cmd": "mixed", "res": r, "names": names, "y": yname, "args": parts[0], "kind": "mixed"}


# ------------------------------------------------------------------ survey data: svyset, svy: mean | total | regress | logit
def c_svyset(c):
    df = _df()
    a = c["args"].split()
    psu = None if not a or a[0] in ("_n",) else _unab(a[0], list(df.columns))
    w = _unab(c["weight"][1], list(df.columns)) if c["weight"] else None
    st = _opt(c["opts"], "strata")
    st = _unab(st.strip(), list(df.columns)) if st else None
    _ST["svy"] = {"psu": psu, "w": w, "strata": st}
    _say(f"Sampling weights: {w or '<none>'}")
    _say(f"             VCE: linearized")
    _say(f"     Single unit: missing")
    _say(f"        Strata 1: {st or '<one>'}")
    _say(f" Sampling unit 1: {psu or '<observations>'}")
    _say(f"           FPC 1: <zero>")


def _svy_design(idx, df):
    s = _ST.get("svy")
    if not s:
        raise StataError("data not set up for svy, use svyset", 119)
    w = _asnum(df.loc[idx, s["w"]]).values if s["w"] else _np.ones(len(idx))
    h = df.loc[idx, s["strata"]].values if s["strata"] else _np.zeros(len(idx))
    u = df.loc[idx, s["psu"]].values if s["psu"] else _np.arange(len(idx))
    return w, h, u


def _svy_meat(Zs, h, u):
    """sum over strata of n_h/(n_h-1) * sum over PSUs of (z_hi - zbar_h)(z_hi - zbar_h)'"""
    k = Zs.shape[1]
    G = _np.zeros((k, k))
    nstr, npsu, single = 0, 0, False
    for hv in _pd.unique(h):
        sel = h == hv
        ids = _pd.factorize(u[sel])[0]
        n_h = ids.max() + 1
        nstr += 1
        npsu += n_h
        if n_h < 2:
            single = True
            continue
        tot = _np.zeros((n_h, k))
        _np.add.at(tot, ids, Zs[sel])
        dev = tot - tot.mean(axis=0)
        G += n_h / (n_h - 1) * dev.T @ dev
    return G, nstr, npsu, single


def _svy_header(title, n, nstr, npsu, popw):
    _say(f"Survey: {title}")
    _say("")
    _say(f"Number of strata = {nstr:>6,}{'':<23}Number of obs   = {n:>9,}")
    _say(f"Number of PSUs   = {npsu:>6,}{'':<23}Population size = {_g(popw, 9).strip():>9}")
    _say(f"{'':<47}Design df       = {npsu - nstr:>9,}")
    _say("")


def c_svy(c, inner):
    df = _df()
    from scipy import stats
    sub = inner["cmd"]
    if sub in ("mean", "total"):
        vs = _vars(inner["args"], df)
        mask = _rows(df, inner)
        for v in vs:
            mask &= _asnum(df[v]).notna()
        idx = df.index[mask]
        w, h, u = _svy_design(idx, df)
        ok = w > 0
        idx, w, h, u = idx[ok], w[ok], h[ok], u[ok]
        W = w.sum()
        est, se = [], []
        for v in vs:
            x = _asnum(df.loc[idx, v]).values
            if sub == "mean":
                m = float((w * x).sum() / W)
                Z = (w * (x - m) / W)[:, None]
            else:
                m = float((w * x).sum())
                Z = (w * x)[:, None]
            G, nstr, npsu, single = _svy_meat(Z, h, u)
            est.append(m)
            se.append(_np.nan if single else float(_np.sqrt(G[0, 0])))
        dfd = npsu - nstr
        _svy_header(f"{'Mean' if sub == 'mean' else 'Total'} estimation", len(idx), nstr, npsu, float(W))
        _say(_LINE)
        _say(f"{'':>12} |{'Linearized':>22}")
        crit = stats.t.ppf(0.975, dfd)
        _say(f"{'':>12} | {'Mean' if sub == 'mean' else 'Total':>10}   std. err.     [95% conf. interval]")
        _say("-" * 13 + "+" + "-" * 64)
        for v, m, s in zip(vs, est, se):
            _say(f"{_name(v)} | {_g(m, 10)} {_g(s, 10)}     {_g(m - crit * s, 10)}  {_g(m + crit * s, 10)}")
        _say(_LINE)
        _ST["r"] = {"est": est, "se": se}
        return
    if sub not in ("regress", "logit"):
        raise StataError(f"svy: {sub} is not available here; svy works with mean, total, regress and logit", 198)
    y, X, names, ok, _, yname = _design(dict(inner, weight=None), df)
    idx = X.index
    w, h, u = _svy_design(idx, df)
    keep = w > 0
    X, y, w, h, u = X[keep], y[keep], w[keep], h[keep], u[keep]
    Xv, yv = X.values, y.values
    if sub == "regress":
        XtW = Xv.T * w
        A = XtW @ Xv
        b = _np.linalg.solve(A, XtW @ yv)
        e = yv - Xv @ b
        Z = Xv * (w * e)[:, None]
    else:
        yv = (yv != 0).astype(float)
        b = _np.zeros(Xv.shape[1])
        for _ in range(100):
            p = 1 / (1 + _np.exp(-(Xv @ b)))
            A = (Xv.T * (w * p * (1 - p))) @ Xv
            step = _np.linalg.solve(A, Xv.T @ (w * (yv - p)))
            b += step
            if _np.max(_np.abs(step)) < 1e-10:
                break
        p = 1 / (1 + _np.exp(-(Xv @ b)))
        A = (Xv.T * (w * p * (1 - p))) @ Xv
        Z = Xv * (w * (yv - p))[:, None]
    G, nstr, npsu, single = _svy_meat(Z, h, u)
    Ai = _np.linalg.inv(A)
    V = Ai @ G @ Ai
    se = _np.sqrt(_np.diag(V))
    dfd = npsu - nstr
    tstat = b / se
    pv = 2 * stats.t.sf(_np.abs(tstat), dfd)
    crit = stats.t.ppf(0.975, dfd)
    _svy_header("Linear regression" if sub == "regress" else "Logistic regression", len(yv), nstr, npsu, float(w.sum()))
    if sub == "regress":
        r2 = 1 - float((w * e ** 2).sum()) / float((w * (yv - _np.average(yv, weights=w)) ** 2).sum())
        _say(f"{'':<47}R-squared       = {_f(r2, 4, 9)}")
        _say("")
    _say(f"{'':>12} |{'Linearized':>22}")
    _coef_table(yname, names, b, se, tstat, pv, b - crit * se, b + crit * se, "t")
    if single:
        _say("Note: a stratum has a single sampling unit, so standard errors are missing, as in Stata.")


def c_svy_prefix(line):
    m = _re.match(r"^svy\s*(?:,[^:]*)?:\s*(.*)$", line.strip())
    inner = _split(m.group(1))
    name = inner["cmd"].lower()
    inner["cmd"] = ABBR.get(name, name) or name
    c_svy(None, inner)


# ------------------------------------------------------------------ lroc (ROC curve after logit or probit) and coefplot (forest plot)
def c_lroc(c):
    e = _ST["est"]
    if not e or e.get("kind") not in ("logit", "probit") or "ok" not in e:
        raise StataError("lroc works after logit, logistic or probit", 301)
    df = _df()
    base = df.loc[e["ok"]]
    p = _link(e["kind"], _design_rows(e, base, e["names"]) @ _np.asarray(e["res"].params))
    y = (_asnum(base[e["y"]]).values != 0).astype(int)
    order = _np.argsort(-p, kind="mergesort")
    ps, ys = p[order], y[order]
    P, N = ys.sum(), len(ys) - ys.sum()
    if not P or not N:
        raise StataError("the outcome has only one value in the estimation sample", 2000)
    tp = fp = 0
    pts = [[0.0, 0.0]]
    i = 0
    while i < len(ps):
        j = i
        while j < len(ps) and ps[j] == ps[i]:
            tp += ys[j]
            fp += 1 - ys[j]
            j += 1
        pts.append([fp / N, tp / P])
        i = j
    auc = sum((pts[k][0] - pts[k - 1][0]) * (pts[k][1] + pts[k - 1][1]) / 2 for k in range(1, len(pts)))
    _say(f"{'Logistic' if e['kind'] == 'logit' else 'Probit'} model for {e['y']}")
    _say("")
    _say(f"Number of observations = {len(ys):>8,}")
    _say(f"Area under ROC curve   = {_f(auc, 4, 8).strip():>8}")
    step = max(1, len(pts) // 1500)
    curve = pts[::step] + ([pts[-1]] if (len(pts) - 1) % step else [])
    _graph({"kind": "line", "x": "num", "series": [{"name": f"ROC curve (area {auc:.4f})", "pts": curve}, {"name": "Chance", "pts": [[0.0, 0.0], [1.0, 1.0]]}],
            "xLabel": "1 − Specificity (false positive rate)", "yLabel": "Sensitivity (true positive rate)", "title": f"ROC curve, area = {auc:.4f}", "zero": True})
    _ST["r"] = {"area": float(auc), "N": int(len(ys))}


def c_coefplot(c):
    t = _ST.get("table")
    if not t:
        raise StataError("no estimates to plot; run a model (or margins) first", 301)
    keep_cons = _opt(c["opts"], "cons") is not None
    want = c["args"].split()
    rows = [{"name": n, "b": b, "lo": lo, "hi": hi} for n, b, lo, hi in zip(t["names"], t["b"], t["lo"], t["hi"])
            if (keep_cons or n != "_cons") and (not want or n in want) and _np.isfinite(b)]
    if not rows:
        raise StataError("nothing to plot", 2000)
    _graph({"kind": "forest", "rows": rows, "ref": t["ref"], "label": t["head"] + " with 95% confidence interval", "title": f"{t['head']}s{' for ' + t['dep'] if t['dep'] else ''}"})
    _say(f"({len(rows)} estimate{'s' if len(rows) != 1 else ''} plotted with 95% confidence intervals)")


CMDS = {
    "describe": c_describe, "summarize": c_summarize, "tabulate": c_tabulate, "list": c_list, "count": c_count, "generate": c_generate, "replace": c_replace,
    "egen": c_egen, "drop": c_drop, "keep": c_keep, "rename": c_rename, "sort": c_sort, "gsort": c_gsort, "order": c_order, "label": c_label,
    "destring": c_destring, "tostring": c_tostring, "encode": c_encode, "decode": c_decode, "recode": c_recode, "collapse": c_collapse,
    "duplicates": c_duplicates, "sample": c_sample, "preserve": c_preserve, "restore": c_restore, "set": c_set, "display": c_display,
    "regress": c_regress, "logit": c_logit, "logistic": c_logistic, "probit": c_probit, "poisson": c_poisson, "predict": c_predict, "test": c_test,
    "ttest": c_ttest, "correlate": c_correlate, "pwcorr": c_pwcorr, "tabstat": c_tabstat, "oneway": c_oneway, "anova": c_anova,
    "margins": c_margins, "lroc": c_lroc, "coefplot": c_coefplot, "stset": c_stset, "sts": c_sts, "stcox": c_stcox, "mixed": c_mixed, "svyset": c_svyset,
    "xtset": c_xtset, "xtreg": c_xtreg, "areg": c_areg, "reghdfe": c_reghdfe, "merge": c_merge, "append": c_merge, "histogram": c_histogram, "scatter": c_scatter, "line": c_line, "twoway": c_twoway, "graph": c_graph, "help": c_help, "codebook": c_codebook,
}
ABBR = {"d": "describe", "de": "describe", "des": "describe", "desc": "describe", "su": "summarize", "sum": "summarize", "summ": "summarize", "summa": "summarize",
        "ta": "tabulate", "tab": "tabulate", "tabu": "tabulate", "tab1": "tabulate", "tab2": "tabulate", "l": "list", "li": "list", "g": "generate", "gen": "generate", "gene": "generate",
        "ren": "rename", "reg": "regress", "regr": "regress", "cor": "correlate", "corr": "correlate", "di": "display", "dis": "display", "disp": "display",
        "lab": "label", "la": "label", "hist": "histogram", "histo": "histogram", "sc": "scatter", "tw": "twoway", "gr": "graph", "h": "help",
        "logi": "logit", "prob": "probit", "pois": "poisson", "pred": "predict", "dup": "duplicates", "qui": None, "cou": "count", "codeb": "codebook"}
CHANGES = {"generate", "replace", "egen", "drop", "keep", "rename", "sort", "gsort", "order", "destring", "tostring", "encode", "decode", "recode",
           "collapse", "duplicates", "sample", "restore", "predict", "set", "tabulate"}


def _lines(text):
    text = _re.sub(r"/\*.*?\*/", " ", text, flags=_re.S)
    text = _re.sub(r"///[^\n]*\n\s*", " ", text)
    out = []
    for raw in text.split("\n"):
        s = _re.sub(r"(^|\s)//.*$", "", raw).rstrip()
        if not s.strip() or s.lstrip().startswith("*"):
            continue
        out.append(s.strip())
    return out


def _by_run(fn, c, df):
    """by g: summarize/tabulate/count/list etc.: run the command once per group"""
    by = _vars(" ".join(c["by"]), df)
    if not c["bysort"]:
        srt = df.sort_values(by, kind="mergesort").reset_index(drop=True)
        if not srt[by].equals(df[by].reset_index(drop=True)):
            raise StataError("not sorted", 5)
    d = df.sort_values(by + (c.get("sortby") or []), kind="mergesort").reset_index(drop=True)
    for key, grp in d.groupby(by, sort=False, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        _say("")
        _say("-" * 78)
        _say("-> " + ", ".join(f"{b} = {_cell(k)}" for b, k in zip(by, key)))
        _say("")
        NS["df"] = grp.reset_index(drop=True)  # noqa: F821
        try:
            fn(dict(c, by=None))
        finally:
            NS["df"] = d  # noqa: F821
    _set(d if c["bysort"] else df)


# ---- what a do-file opens and closes with, macros, loops, stored results ----
_MAC, _GLO = {}, {}


def _note(msg):
    _say(f"({msg})")


def c_usefile(c):
    """use / import / sysuse / insheet: the file named is on the person's disk, not here; the open table is the data."""
    _df()
    name = _re.findall(r'"([^"]+)"', c["args"]) or [a for a in c["args"].replace("using", " ").split() if a not in ("delimited", "excel", "clear")][:1]
    _note(f"{name[0] if name else 'that file'} is not inside the studio: the open table is used as the data")


def c_noop(c):
    what = {"clear": "the open table is kept", "log": "the log is the output shown here; save it with Save log", "cd": "there are no folders here",
            "save": "nothing is written to disk here; use Save for the table", "export": "nothing is written to disk here; use Save for the table",
            "outsheet": "nothing is written to disk here; use Save for the table", "graph": "graphs are shown here; save them from the output"}.get(c["cmd"])
    if what:
        _note(what)


def c_notrun(c):
    _note(f"{c['cmd']} is not available here, so this line was skipped")


def _fmt_num(v):
    if v is None or (isinstance(v, float) and _np.isnan(v)):
        return "."
    return repr(int(v)) if float(v).is_integer() and abs(v) < 1e15 else repr(float(v))


def _stored(full, c):
    """r() after summarize and count, as Stata leaves them"""
    try:
        df = _df()
        rows = _rows(df, c)
        if full == "count":
            _ST["r"] = {"N": float(rows.sum())}
        elif full == "summarize":
            cols = _vars(c["args"], df) if c["args"] else list(map(str, df.columns))
            x = _pd.to_numeric(df.loc[rows, cols[-1]], errors="coerce").dropna()
            r = {"N": float(len(x))}
            if len(x):
                r.update(mean=float(x.mean()), sd=float(x.std(ddof=1)) if len(x) > 1 else _np.nan, Var=float(x.var(ddof=1)) if len(x) > 1 else _np.nan,
                         min=float(x.min()), max=float(x.max()), sum=float(x.sum()), p50=float(x.median()), p25=float(x.quantile(0.25)), p75=float(x.quantile(0.75)))
            _ST["r"] = r
    except Exception:
        pass


def _expand(line):
    for _ in range(6):
        new = _re.sub(r"`([A-Za-z_]\w*)'", lambda m: _MAC.get(m.group(1), ""), line)
        new = _re.sub(r"\$\{([A-Za-z_]\w*)\}|\$([A-Za-z_]\w*)", lambda m: _GLO.get(m.group(1) or m.group(2), m.group(0)), new)
        if new == line:
            break
        line = new
    r = _ST.get("r") or {}
    return _re.sub(r"\br\((\w+)\)", lambda m: _fmt_num(r[m.group(1)]) if m.group(1) in r else m.group(0), line)


def _macro(line, store):
    """local x = exp | local x "text" | local x text | local x : word count ... (not handled: kept as text)"""
    m = _re.match(r"^(?:local|global|loc|gl)\s+([A-Za-z_]\w*)\s*(.*)$", line)
    name, rest = m.group(1), m.group(2).strip()
    if rest.startswith("="):
        exp = rest[1:].strip()
        df = NS.get("df")  # noqa: F821
        v = _eval(exp, df if isinstance(df, _pd.DataFrame) else _pd.DataFrame(index=[0]))
        if isinstance(v, _pd.Series):
            v = v.iloc[0] if len(v) else _np.nan
        store[name] = _fmt_num(v) if isinstance(v, (int, float, _np.floating, _np.integer, bool, _np.bool_)) else str(v)
    else:
        store[name] = rest[1:-1] if len(rest) >= 2 and rest[0] == '"' and rest[-1] == '"' else rest


def _numlist(s):
    out = []
    for part in s.replace(",", " ").split():
        m = _re.match(r"^(-?\d+)\s*/\s*(-?\d+)$", part)
        m2 = _re.match(r"^(-?\d+)\((-?\d+)\)(-?\d+)$", part)
        if m:
            out += list(range(int(m.group(1)), int(m.group(2)) + 1))
        elif m2 and int(m2.group(2)):
            out += list(range(int(m2.group(1)), int(m2.group(3)) + (1 if int(m2.group(2)) > 0 else -1), int(m2.group(2))))
        else:
            out.append(part)
    return [str(x) for x in out]


def _block(lines, i):
    """the lines between the { that ends line i and its matching }, and the index after it"""
    depth, j = 1, i + 1
    while j < len(lines):
        t = lines[j].strip()
        if t.endswith("{"):
            depth += 1
        if t.startswith("}"):
            depth -= 1
            if depth == 0:
                return lines[i + 1:j], j
        j += 1
    raise StataError("a { is not closed with }", 198)


def _cond_true(exp):
    df = NS.get("df")  # noqa: F821
    v = _eval(exp, df if isinstance(df, _pd.DataFrame) else _pd.DataFrame(index=[0]))
    if isinstance(v, _pd.Series):
        v = v.iloc[0] if len(v) else 0
    return bool(v) and not (isinstance(v, float) and _np.isnan(v))


def _one(line):
    """run one command line; returns an error text, or None"""
    capture = False
    m = _re.match(r"^(cap|capt|captu|captur|capture)\s*:?\s+(.*)$", line)
    if m:
        capture, line = True, m.group(2)
    line = _re.sub(r"^(noi|noisily)\s*:?\s+", "", line)
    OUT.append(". " + line)
    start = len(OUT)
    try:
        if _re.match(r"^(local|global|loc|gl)\s+[A-Za-z_]", line):
            _macro(line, _GLO if line.startswith("g") else _MAC)
            OUT.append("")
            return None
        if _re.match(r"^svy\s*(?:,[^:]*)?:", line.strip()):
            c_svy_prefix(line)
            OUT.append("")
            return None
        c = _split(line)
        name = c["cmd"].lower()
        full = ABBR.get(name, name)
        if full not in CMDS:
            hit = [k for k in CMDS if k.startswith(name) and len(name) >= 3]
            full = hit[0] if len(hit) == 1 else full
        if full not in CMDS:
            raise StataError(f"command {c['cmd']} is unrecognized", 199)
        c["cmd"] = full
        fn = CMDS[full]
        if c["by"] and full not in ("generate", "replace", "egen"):
            _by_run(fn, c, _df())
        else:
            fn(c)
        if full in ("summarize", "count"):
            _stored(full, c)
        if c["quietly"]:
            del OUT[start:]
    except StataError as e:
        if capture:
            del OUT[start:]
        else:
            OUT.append(str(e))
            OUT.append(f"r({e.code});")
            return str(e)
    except KeyError as e:
        if capture:
            del OUT[start:]
        else:
            OUT.append(f"variable {e.args[0]} not found")
            OUT.append("r(111);")
            return str(e)
    except Exception as e:  # a bug or a case not handled: say so plainly, as Stata would stop
        if capture:
            del OUT[start:]
        else:
            OUT.append(f"{type(e).__name__}: {e}")
            OUT.append("r(198);")
            return str(e)
    OUT.append("")
    return None


def _program(lines, depth=0):
    """run lines in order, with foreach / forvalues / if { } else { }; returns an error text, or None"""
    if depth > 8:
        raise StataError("loops are nested too deeply", 198)
    i, budget = 0, [0]
    while i < len(lines):
        raw = lines[i]
        head = _expand(raw)
        m_each = _re.match(r"^foreach\s+(\w+)\s+(in|of\s+varlist|of\s+local|of\s+global|of\s+numlist|of\s+newlist)\s+(.*?)\s*\{$", head)
        m_vals = _re.match(r"^forv(?:alues|alue|alu|al|a)?\s+(\w+)\s*=\s*(.*?)\s*\{$", head)
        m_if = _re.match(r"^if\s+(.*?)\s*\{$", head)
        if m_each or m_vals:
            body, end = _block(lines, i)
            if m_vals:
                var, items = m_vals.group(1), _numlist(m_vals.group(2).replace(" ", ""))
            else:
                var, kind, rest = m_each.group(1), m_each.group(2).split()[-1], m_each.group(3)
                items = (_vars(rest, _df()) if kind == "varlist" else (_MAC if kind == "local" else _GLO).get(rest.strip(), "").split() if kind in ("local", "global")
                         else _numlist(rest) if kind == "numlist" else _re.findall(r'"[^"]*"|\S+', rest))
                items = [x[1:-1] if len(x) >= 2 and x[0] == '"' and x[-1] == '"' else x for x in items]
            if len(items) > 500:
                raise StataError("a loop of more than 500 passes is not run here", 198)
            for item in items:
                _MAC[var] = str(item)
                err = _program(body, depth + 1)
                if err:
                    return err
            i = end + 1
            continue
        if m_if:
            body, end = _block(lines, i)
            took = _cond_true(m_if.group(1))
            if took:
                err = _program(body, depth + 1)
                if err:
                    return err
            i = end + 1
            # else { ... } on the closing line or the next one
            tail = lines[end].strip()[1:].strip() if end < len(lines) else ""
            nxt = tail if tail.startswith("else") else (lines[i].strip() if i < len(lines) and lines[i].strip().startswith("else") else "")
            if nxt.endswith("{"):
                at = end if tail.startswith("else") else i
                body2, end2 = _block(lines, at)
                if not took:
                    err = _program(body2, depth + 1)
                    if err:
                        return err
                i = end2 + 1
            continue
        if head.strip() == "}":
            i += 1
            continue
        if _re.match(r"^(exit|end)\b", head.strip()):
            return None
        err = _one(head)
        if err:
            return err
        i += 1
    return None


CMDS.update({"use": c_usefile, "import": c_usefile, "sysuse": c_usefile, "webuse": c_usefile, "insheet": c_usefile, "infile": c_usefile,
             "clear": c_noop, "log": c_noop, "cd": c_noop, "version": c_noop, "save": c_noop, "export": c_noop, "outsheet": c_noop, "more": c_noop, "pause": c_noop,
             "compress": c_noop, "macro": c_noop, "program": c_noop, "set": CMDS["set"],
             "ssc": c_notrun, "net": c_notrun, "eststo": c_notrun, "esttab": c_notrun, "estout": c_notrun, "outreg2": c_notrun, "estimates": c_notrun, "putexcel": c_notrun})
_graph_was = CMDS.get("graph")


def c_graph2(c):
    if c["args"].split()[:1] == ["export"]:
        return c_noop(dict(c, cmd="graph"))
    return _graph_was(c)


if _graph_was:
    CMDS["graph"] = c_graph2


def stata_run(text):
    OUT.clear()
    _ST["graphs"] = []
    _MAC.clear()
    _ST["fit"] = None
    was = NS.get("df")  # noqa: F821
    was_cols = list(map(str, was.columns)) if isinstance(was, _pd.DataFrame) else []
    before = _finger(was) if isinstance(was, _pd.DataFrame) else None  # noqa: F821
    keep = was.copy() if isinstance(was, _pd.DataFrame) and was.memory_usage(deep=False).sum() < 4e8 else None
    try:
        error = _program(_lines(text))
    except StataError as e:
        OUT.append(str(e))
        OUT.append(f"r({e.code});")
        error = str(e)
    out = {"out": "\n".join(OUT).rstrip() + "\n", "graphs": _ST["graphs"], "error": error}
    if _ST.get("fit"):
        out["fit"] = _ST["fit"]
        out["coef"] = _ST.get("table")
    d = NS.get("df")  # noqa: F821
    after = _finger(d) if isinstance(d, _pd.DataFrame) else None  # noqa: F821
    if before is not None and after != before:
        NS["df"] = _tidy(d)  # noqa: F821
        STATE["prev"] = keep  # noqa: F821
        out["table_changed"] = {"rows": int(len(d)), "columns": int(d.shape[1]), "rows_before": int(before[0][0]), "columns_before": int(before[0][1]),
                                "added": [x for x in map(str, d.columns) if x not in set(was_cols)][:20],
                                "removed": [x for x in was_cols if x not in set(map(str, d.columns))][:20], "can_undo": keep is not None}
    return _json.dumps(out, default=lambda v: None if v is None else (float(v) if isinstance(v, (_np.floating, _np.integer)) else str(v)))
