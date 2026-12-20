"""Data AI Studio: the Python side of the analysis engine.

It runs inside the visitor's browser (Pyodide in a web worker, see py-worker.js). The open table is here as the pandas
DataFrame `df`. The AI writes short pandas code; run() checks it, runs it, and hands back what it printed, the value of its
last line, anything it asked to show (tables and charts), and the table itself when the code changed it.

Nothing here can reach the network: the worker blocks it, and check() refuses code that tries.
Tested by tools/data-ai-studio/check_engine.mjs.
"""
import ast
import builtins as _b
import contextlib
import io
import json
import math
import warnings

import numpy as np
import pandas as pd

warnings.simplefilter("ignore")
pd.set_option("display.width", 120, "display.max_columns", 20, "display.max_rows", 40, "display.float_format", lambda v: f"{v:,.6g}")

# ---------- what code may do ----------
ALLOWED = {
    "pandas", "numpy", "scipy", "statsmodels", "sklearn", "patsy", "dateutil", "math", "statistics", "re", "datetime", "collections",
    "itertools", "functools", "operator", "json", "string", "textwrap", "decimal", "fractions", "random", "calendar", "time", "typing",
    "dataclasses", "enum", "numbers", "bisect", "heapq", "copy", "unicodedata", "difflib", "warnings", "io",
    "matplotlib", "mpl_toolkits", "csv", "seaborn", "pathlib", "glob", "os", "sys",
}
SHIMMED = ("os", "sys")      # scripts import these out of habit; they get a small safe stand-in, never the real module
BANNED = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint", "globals", "locals", "vars", "getattr", "setattr",
          "delattr", "exit", "quit", "help", "memoryview"}


def check(tree):
    """A sentence saying why the code may not run, or None."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in ALLOWED:
                    return f"The module '{a.name}' is not available here. Use pandas, numpy, scipy, statsmodels or sklearn."
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] not in ALLOWED:
                return f"The module '{node.module}' is not available here. Use pandas, numpy, scipy, statsmodels or sklearn."
        elif isinstance(node, ast.Name) and (node.id in BANNED or (node.id.startswith("__") and node.id != "__name__")):
            return f"'{node.id}' may not be used here."
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return f"'.{node.attr}' may not be used here."
    return None


def _shims():
    import posixpath
    import types
    import os as real_os
    import sys as real_sys
    o = types.ModuleType("os")
    o.path, o.sep, o.linesep, o.curdir, o.pardir, o.name = posixpath, "/", "\n", ".", "..", "posix"
    o.environ = {}
    o.getenv = lambda k, default=None: default
    o.getcwd = real_os.getcwd
    o.listdir = lambda p=".": [f for f in real_os.listdir(p) if not f.startswith(".")]
    o.makedirs = lambda p, mode=0o777, exist_ok=True: real_os.makedirs(p, exist_ok=True)
    o.mkdir = lambda p, mode=0o777: real_os.makedirs(p, exist_ok=True)
    o.chdir = lambda p: None
    o.cpu_count = lambda: 1
    y = types.ModuleType("sys")
    y.argv, y.path, y.platform, y.maxsize = ["script.py"], [], "emscripten", real_sys.maxsize
    y.version, y.version_info, y.float_info = real_sys.version, real_sys.version_info, real_sys.float_info
    y.exit = lambda *a: None
    y.getsizeof = real_sys.getsizeof
    y.stdout = y.stderr = type("Out", (), {"write": staticmethod(lambda t: print(t, end="")), "flush": staticmethod(lambda: None)})()
    return {"os": o, "sys": y, "os.path": posixpath}


_SHIM = _shims()


def _import(name, globals=None, locals=None, fromlist=(), level=0):
    if not level and name.split(".")[0] in SHIMMED:
        if name in _SHIM:
            return _SHIM[name] if (fromlist or "." not in name) else _SHIM[name.split(".")[0]]
        raise ImportError(f"The module '{name}' is not available here.")
    if level or name.split(".")[0] not in ALLOWED:
        raise ImportError(f"The module '{name}' is not available here.")
    return _b.__import__(name, globals, locals, fromlist, level)


SAFE = {k: getattr(_b, k) for k in dir(_b) if k not in BANNED and not k.startswith("_")}
SAFE["__import__"] = _import
SAFE["__build_class__"] = _b.__build_class__
SAFE["__name__"] = "analysis"

DISPLAY = []          # what the code asked to show the visitor, in order

import os as _os
import sys as _sys
_os.environ.setdefault("MPLBACKEND", "agg")          # figures are drawn off screen and handed over as pictures


def _figs(keep=True):
    """Every matplotlib figure the code left open becomes a picture in the output (plt.show() has no window here)."""
    plt = _sys.modules.get("matplotlib.pyplot")
    if plt is None:
        return
    try:
        if keep:
            import base64
            for num in plt.get_fignums()[:12]:
                fig = plt.figure(num)
                if not fig.get_axes():
                    continue
                title = (fig._suptitle.get_text() if getattr(fig, "_suptitle", None) else "") or next((a.get_title() for a in fig.get_axes() if a.get_title()), "")
                raw = io.BytesIO()
                fig.savefig(raw, format="png", dpi=130, bbox_inches="tight", facecolor="white")
                DISPLAY.append({"type": "image", "png": base64.b64encode(raw.getvalue()).decode("ascii"), "title": _short(title or f"Figure {num}", 120)})
    finally:
        plt.close("all")


def _listing():
    try:
        return {f: _os.stat(f).st_mtime_ns for f in _os.listdir(".") if _os.path.isfile(f) and not f.startswith(".")}
    except OSError:
        return {}


def _written(before):
    """Files the code wrote (df.to_csv("out.csv"), plt.savefig("fig.png")) are handed over so the person can save them:
    there is no disk here for them to land on."""
    import base64
    now = _listing()
    made = [f for f, t in now.items() if before.get(f) != t][:8]
    for f in made:
        try:
            size = _os.path.getsize(f)
            if size <= 8_000_000:
                with io.open(f, "rb") as h:
                    DISPLAY.append({"type": "file", "name": _short(f, 120), "size": int(size), "b64": base64.b64encode(h.read()).decode("ascii")})
            else:
                DISPLAY.append({"type": "file", "name": _short(f, 120), "size": int(size), "b64": None})
        except OSError:
            pass


def _reader(orig):
    """A script written for a desk says pd.read_csv("sales.csv"). That file is not inside the studio's Python, and the
    table the person opened is: hand that over, and say so."""
    import functools

    @functools.wraps(orig)
    def read(path=None, *a, **k):
        if isinstance(path, (str, _os.PathLike)) and "://" not in str(path) and not _os.path.exists(str(path)) and isinstance(NS.get("df"), pd.DataFrame):      # a web address is still refused
            print(f"[{_os.path.basename(str(path)) or path} is not inside the studio's Python, so the open table was used instead]")
            return NS["df"].copy()
        return orig(path, *a, **k)
    return read

NS = {"pd": pd, "np": np, "df": None, "__builtins__": SAFE, "__name__": "__main__"}
STATE = {"prev": None, "name": "table"}


# ---------- values the browser can draw ----------
def _cell(v):
    if v is None or v is pd.NaT:
        return None
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        v = float(v)
        if math.isnan(v) or math.isinf(v):
            return None
        return float(f"{v:.8g}")
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d") if v == v.normalize() else v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, pd.Timedelta):
        return str(v)
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    s = str(v)
    return s if len(s) <= 160 else s[:159] + "…"


def _frame(obj):
    """Anything table-like as a DataFrame whose index, when it carries meaning, is an ordinary column."""
    if isinstance(obj, pd.Series):
        obj = obj.to_frame(name=obj.name if obj.name is not None else "value")
    elif isinstance(obj, np.ndarray):
        obj = pd.DataFrame(obj)
    elif isinstance(obj, dict):
        obj = pd.Series(obj).to_frame("value") if not any(isinstance(v, (list, tuple, np.ndarray, pd.Series)) for v in obj.values()) else pd.DataFrame(obj)
    elif isinstance(obj, (list, tuple)):
        obj = pd.DataFrame(obj)
    if not isinstance(obj, pd.DataFrame):
        raise TypeError("show() and chart() take a DataFrame, a Series, a dict or a list.")
    plain = isinstance(obj.index, pd.RangeIndex) and obj.index.name is None
    if not plain:
        obj = obj.copy()
        if isinstance(obj.index, pd.MultiIndex):
            obj.index.names = [n if n is not None else f"level_{i}" for i, n in enumerate(obj.index.names)]
        elif obj.index.name is None:
            obj.index.name = "index" if "index" not in obj.columns else "row"
        clash = [n for n in obj.index.names if n in obj.columns]
        obj = obj.reset_index(drop=bool(clash))
    if isinstance(obj.columns, pd.MultiIndex):
        obj = obj.copy()
        obj.columns = [" ".join(str(p) for p in c if str(p) != "").strip() for c in obj.columns]
    obj.columns = [str(c) for c in obj.columns]
    return obj


def _table(obj, rows, cols=40):
    f = _frame(obj)
    part = f.iloc[:rows, :cols]
    return {"columns": list(part.columns), "rows": [[_cell(v) for v in r] for r in part.itertuples(index=False, name=None)],
            "rows_total": int(len(f)), "columns_total": int(f.shape[1])}


def show(obj, title=None):
    """Show a table to the visitor, above the reply. They can save it as CSV or Excel."""
    t = _table(obj, 2000)
    t.update(type="table", title=str(title)[:140] if title else "")
    DISPLAY.append(t)


def _xkind(s):
    if pd.api.types.is_datetime64_any_dtype(s):
        return "date"
    if isinstance(s.dtype, pd.PeriodDtype):
        return "period"
    if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
        return "num"
    return "cat"


def _thin(n, limit):
    return np.arange(n) if n <= limit else np.unique(np.linspace(0, n - 1, limit).round().astype(int))


def chart(data, kind="line", x=None, y=None, title=None, label=None):
    """Draw a chart for the visitor, above the reply.

    kind "line": y (one column or a list) over x, a date or number column. kind "bar": one y for each x label.
    kind "scatter": y against x, both numbers; label names a column for the dots. kind "hist": how y is spread.
    x and y default to the first column and the number columns that follow."""
    kind = {"histogram": "hist", "bars": "bar", "lines": "line", "area": "line", "barh": "bar", "column": "bar"}.get(str(kind).lower(), str(kind).lower())
    if kind not in ("line", "bar", "scatter", "hist"):
        raise ValueError("kind must be 'line', 'bar', 'scatter' or 'hist'.")
    f = _frame(data)
    nums = [c for c in f.columns if _xkind(f[c]) == "num"]
    out = {"type": "chart", "kind": kind, "title": str(title)[:140] if title else ""}
    if kind == "hist":
        col = y if isinstance(y, str) else (y[0] if y else (x or (nums[0] if nums else None)))
        if col not in f.columns:
            raise ValueError("chart(kind='hist') needs y, a number column.")
        v = pd.to_numeric(f[col], errors="coerce").dropna().to_numpy()
        out.update(values=[float(a) for a in v[_thin(len(v), 20000)]], label=str(col), n=int(len(v)))
        DISPLAY.append(out)
        return
    if x is None:
        x = f.columns[0]
    if x not in f.columns:
        raise ValueError(f"There is no column '{x}' to use as x. The columns are: {', '.join(f.columns)}.")
    ys = [y] if isinstance(y, str) else list(y) if y is not None else [c for c in nums if c != x]
    for c in ys:
        if c not in f.columns:
            raise ValueError(f"There is no column '{c}' to use as y. The columns are: {', '.join(f.columns)}.")
    if not ys:
        raise ValueError("chart() found no number column to draw as y.")
    xs = f[x]
    xk = _xkind(xs)
    if xk == "period":
        xs, xk = xs.dt.to_timestamp(), "date"
    if xk == "cat" and kind == "line":                         # "2024-01" style labels are dates; anything else becomes bars
        try:
            xs, xk = pd.to_datetime(xs, errors="raise"), "date"
        except Exception:
            kind = out["kind"] = "bar"
    if kind == "scatter":
        if xk != "num":
            raise ValueError("A scatter chart needs a number column as x.")
        yy = pd.to_numeric(f[ys[0]], errors="coerce")
        ok = (xs.notna() & yy.notna()).to_numpy()
        idx = np.flatnonzero(ok)
        idx = idx[_thin(len(idx), 3000)]
        lab = f[label] if label in f.columns else None
        out.update(xLabel=str(x), yLabel=str(ys[0]), n=int(ok.sum()),
                   pts=[{"x": float(xs.iloc[i]), "y": float(yy.iloc[i]), "label": _cell(lab.iloc[i]) if lab is not None else f"Row {i + 1}"} for i in idx])
    elif kind == "bar":
        yy = pd.to_numeric(f[ys[0]], errors="coerce")
        keep = yy.notna().to_numpy()
        labels, vals = xs[keep], yy[keep]
        out.update(yLabel=str(ys[0]), xLabel=str(x), n=int(len(vals)),
                   rows=[{"label": str(_cell(a)), "value": float(b)} for a, b in list(zip(labels, vals))[:40]])
    else:
        if xk == "date":
            t = xs.to_numpy().astype("datetime64[ms]").astype("float64")
            t[pd.isna(xs).to_numpy()] = np.nan
        else:
            t = pd.to_numeric(xs, errors="coerce").to_numpy(dtype="float64")
        whole = xk == "num" and np.all(np.isnan(t) | (t == np.round(t))) and np.nanmin(t) >= 1000 and np.nanmax(t) <= 2200
        series = []
        for c in ys[:6]:
            v = pd.to_numeric(f[c], errors="coerce").to_numpy(dtype="float64")
            ok = np.flatnonzero(~np.isnan(t) & ~np.isnan(v))
            ok = ok[np.argsort(t[ok], kind="stable")]
            ok = ok[_thin(len(ok), 600)]
            series.append({"name": str(c), "pts": [[float(t[i]), float(f"{v[i]:.8g}")] for i in ok]})
        out.update(x="date" if xk == "date" else "year" if whole else "num", xLabel=str(x), series=series)
    DISPLAY.append(out)


NS["show"] = show
NS["chart"] = chart


# ---------- the table ----------
def load(names, kinds, cols, name):
    """Take the table from the page: number and date columns as float arrays (dates in milliseconds), text as lists."""
    js = lambda v: v.to_py() if hasattr(v, "to_py") else v          # typed arrays and lists arrive as JavaScript proxies
    data = {}
    for n, k, c in zip(js(names), js(kinds), cols):
        c = js(c)
        if k in ("num", "date"):
            a = np.array(c, dtype="float64")
            if k == "date":
                a = pd.to_datetime(a, unit="ms")
            elif len(a) and not np.isnan(a).any() and np.all(a == np.round(a)) and np.abs(a).max() < 9e15:
                a = a.astype("int64")
            data[str(n)] = a
        else:
            data[str(n)] = pd.Series([v if isinstance(v, str) else None for v in c], dtype="str")   # null arrives as jsnull
    NS["df"] = pd.DataFrame(data)
    STATE["prev"] = None
    STATE["name"] = str(name)
    for k in [k for k in NS if k not in ("pd", "np", "df", "show", "chart", "__builtins__", "__name__")]:
        del NS[k]
    return list(NS["df"].shape)


def _tidy(d):
    """The table with an ordinary row index: a meaningful index (named, or not whole numbers) becomes columns."""
    ix = d.index
    if isinstance(ix, pd.RangeIndex) and ix.name is None:
        out = d
    elif not isinstance(ix, pd.MultiIndex) and ix.name is None and pd.api.types.is_integer_dtype(ix):
        out = d.reset_index(drop=True)
    else:
        out = _frame(d)
    if isinstance(out.columns, pd.MultiIndex) or any(not isinstance(c, str) for c in out.columns):
        out = _frame(out)
    return out


def _finger(d):
    if not isinstance(d, pd.DataFrame):
        return None
    try:
        h = int(pd.util.hash_pandas_object(d, index=False).sum())
    except Exception:
        h = hash(d.astype(str).to_csv(index=False))
    return (d.shape, tuple(map(str, d.columns)), tuple(map(str, d.dtypes)), h)


def export_table():
    """The table for the page: [name, kind, values] for each column."""
    d = NS["df"]
    out = []
    for c in d.columns:
        s = d[c]
        if pd.api.types.is_datetime64_any_dtype(s):
            if getattr(s.dt, "tz", None) is not None:
                s = s.dt.tz_convert("UTC").dt.tz_localize(None)
            a = s.to_numpy().astype("datetime64[ms]").astype("float64")
            a[s.isna().to_numpy()] = np.nan
            out.append([str(c), "date", a])
        elif pd.api.types.is_bool_dtype(s):
            out.append([str(c), "text", [None if pd.isna(v) else ("true" if v else "false") for v in s]])
        elif pd.api.types.is_timedelta64_dtype(s):
            out.append([str(c), "num", s.dt.total_seconds().to_numpy(dtype="float64")])
        elif pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_complex_dtype(s):
            out.append([str(c), "num", pd.to_numeric(s, errors="coerce").to_numpy(dtype="float64", na_value=np.nan)])
        else:
            out.append([str(c), "text", [None if (v is None or v is pd.NaT or (isinstance(v, float) and math.isnan(v)) or v is pd.NA) else str(v) for v in s]])
    return out


def undo():
    if STATE["prev"] is None:
        return False
    NS["df"], STATE["prev"] = STATE["prev"], None
    return True


def export_bytes(fmt):
    """The table in a format pandas writes: Stata (.dta)."""
    d = NS["df"].copy()
    if fmt != "dta":
        raise ValueError("Unknown format.")
    for c in d.columns:
        s = d[c]
        if s.dtype == object or pd.api.types.is_string_dtype(s):
            d[c] = s.map(lambda v: "" if v is None or (isinstance(v, float) and math.isnan(v)) or v is pd.NA else str(v)[:2000]).astype(object)
        elif pd.api.types.is_bool_dtype(s):
            d[c] = s.astype("float64")
        elif isinstance(s.dtype, pd.PeriodDtype):
            d[c] = s.astype(str)
        elif pd.api.types.is_datetime64_any_dtype(s) and getattr(s.dt, "tz", None) is not None:
            d[c] = s.dt.tz_convert("UTC").dt.tz_localize(None)
    buf = io.BytesIO()
    d.to_stata(buf, write_index=False, version=118)
    return buf.getvalue()


# ---------- running code ----------
def _short(text, n):
    text = text.strip("\n")
    return text if len(text) <= n else text[: n - 40] + f"\n… ({len(text) - n + 40:,} more characters not shown)"


def run(code):
    """Run the AI's code. Returns JSON: ok, stdout, result, displayed, display, table_changed, error."""
    DISPLAY.clear()
    out = {"ok": True}
    try:
        tree = ast.parse(code, "<analysis>")
    except SyntaxError as e:
        return json.dumps({"ok": False, "error": f"SyntaxError: {e.msg} (line {e.lineno})"})
    bad = check(tree)
    if bad:
        return json.dumps({"ok": False, "error": bad})
    was = NS.get("df")
    files_before = _listing()
    before = _finger(was)
    keep = was.copy() if isinstance(was, pd.DataFrame) and was.memory_usage(deep=False).sum() < 4e8 else None
    last = ast.Expression(tree.body.pop().value) if tree.body and isinstance(tree.body[-1], ast.Expr) else None
    buf, val = io.StringIO(), None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            exec(compile(tree, "<analysis>", "exec"), NS)
            if last is not None:
                val = eval(compile(last, "<analysis>", "eval"), NS)
    except BaseException as e:                                  # includes KeyboardInterrupt from a stop
        line = None
        tb = e.__traceback__
        while tb:
            if tb.tb_frame.f_code.co_filename == "<analysis>":
                line = tb.tb_lineno
            tb = tb.tb_next
        msg = str(e)
        if isinstance(e, KeyError) and isinstance(was, pd.DataFrame):
            msg = f"{msg}. The columns of df are: {', '.join(map(str, was.columns[:60]))}"
        _figs(False)
        DISPLAY.clear()
        if keep is not None:
            NS["df"] = keep                                     # a failed run leaves the table as it was
        return json.dumps({"ok": False, "error": _short(f"{type(e).__name__}: {msg}", 900) + (f" (line {line})" if line else ""), "stdout": _short(buf.getvalue(), 1200)})
    _figs()
    _written(files_before)
    if isinstance(NS.get("df"), pd.Series):                      # df = df.groupby(...)[col].sum() gives a Series: keep it as a table
        NS["df"] = _frame(NS["df"])
    if not isinstance(NS.get("df"), pd.DataFrame):
        NS["df"] = keep if keep is not None else was
    text = buf.getvalue()
    if text.strip():
        out["stdout"] = _short(text, 3000)
    if val is not None:
        if isinstance(val, (pd.DataFrame, pd.Series)):
            out["result"] = _table(val, 30, 16)
        elif isinstance(val, (bool, int, float, np.generic)):
            out["result"] = _cell(val)
        elif isinstance(val, (dict, list, tuple)) and len(repr(val)) < 3000:
            try:
                out["result"] = json.loads(json.dumps(val, default=_cell))
            except Exception:
                out["result"] = _short(repr(val), 3000)
        else:
            out["result"] = _short(str(val), 3200)
    if DISPLAY:
        out["displayed"] = [f"{d['type']}: {d.get('title') or d.get('kind') or ''}".strip() for d in DISPLAY]
        out["display"] = list(DISPLAY)
    after = _finger(NS["df"])
    if before is not None and after != before:
        NS["df"] = _tidy(NS["df"])
        d, old = NS["df"], set(map(str, was.columns)) if keep is None else set(map(str, keep.columns))
        new = list(map(str, d.columns))
        STATE["prev"] = keep
        out["table_changed"] = {"rows": int(len(d)), "columns": int(d.shape[1]), "rows_before": int(before[0][0]), "columns_before": int(before[0][1]),
                                "added": [c for c in new if c not in old][:20], "removed": [c for c in old if c not in set(new)][:20], "can_undo": keep is not None}
    return json.dumps(out, default=_cell)


for _n in ("read_csv", "read_excel", "read_table", "read_parquet", "read_stata", "read_spss", "read_sas", "read_feather"):
    if hasattr(pd, _n):
        setattr(pd, _n, _reader(getattr(pd, _n)))
