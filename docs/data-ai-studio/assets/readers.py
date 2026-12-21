"""Data AI Studio: reading almost any data file as tables, in the browser (Pyodide, in file-worker.js).

read_any(path, name, choice) opens the file at `path` (its original name is `name`) and returns a dict:
  format      what the file is, in words
  tables      the tables inside it, when there is more than one (sheets of a database, datasets of an HDF5 file, members
              of an archive); `choice` picks one, else the first is opened
  table       the one opened
  columns, rows   the table: rows are lists of str, int, float, bool or None (dates as ISO text)
  total_rows  how many rows it has (rows holds at most MAX_ROWS)
  member      for an archive: the inner file to open instead, written to `member` (the page reads it with its own readers)
  notes       what the reader did, in plain words
A file that cannot be read raises ValueError with a message for the visitor (ending with a full stop).
Everything runs on the visitor's device. Libraries are Pyodide's own builds, loaded by file-worker.js as each format needs."""
import io, json, math, os, re, struct, zipfile, tarfile, datetime as _dt

MAX_ROWS = 500_000
MAX_CELLS = 6_000_000


class Unreadable(ValueError):
    pass


# ---------------------------------------------------------------- helpers
def _ext(name):
    n = name.lower()
    for double in (".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst", ".nii.gz"):
        if n.endswith(double):
            return double[1:]
    return n.rsplit(".", 1)[-1] if "." in n else ""


def _cell(v):
    import numpy as np
    if v is None:
        return None
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        v = int(v)
        return v if abs(v) < 2 ** 53 else str(v)
    if isinstance(v, (float, np.floating)):
        v = float(v)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(v, (_dt.datetime, _dt.date)):
        return v.isoformat()
    if isinstance(v, np.datetime64):
        return None if np.isnat(v) else str(np.datetime_as_string(v, unit="s"))
    if isinstance(v, bytes):
        try:
            s = v.decode("utf-8")
            return s if s.isprintable() else f"({len(v)} bytes)"
        except UnicodeDecodeError:
            return f"({len(v)} bytes)"
    if isinstance(v, str):
        return v
    try:
        import pandas as pd
        if v is pd.NaT or (not isinstance(v, (list, dict, tuple, np.ndarray)) and pd.isna(v)):
            return None
        if isinstance(v, pd.Timestamp):
            return v.isoformat()
    except Exception:
        pass
    if isinstance(v, np.ndarray):
        return json.dumps(v.tolist()[:50], default=str) if v.size <= 50 else f"array {v.shape} {v.dtype}"
    if isinstance(v, (list, tuple, dict)):
        s = json.dumps(v, default=str)
        return s if len(s) <= 500 else s[:497] + "…"
    s = str(v)
    return s if len(s) <= 500 else s[:497] + "…"


def _frame(df, notes, index=False):
    """a pandas DataFrame -> columns, rows (capped), total"""
    import pandas as pd
    if index and not isinstance(df.index, pd.RangeIndex):
        ix = df.index
        plain = ix.name is None and not isinstance(ix, pd.MultiIndex) and len(ix) and (
            (pd.api.types.is_integer_dtype(ix) and (list(ix) == list(range(len(ix))) or list(ix) == list(range(1, len(ix) + 1))))
            or [str(v) for v in ix] == [str(k) for k in range(1, len(ix) + 1)])          # R's default row names 1..n: not data
        df = df.reset_index(drop=True) if plain else df.reset_index()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [" ".join(str(x) for x in c if str(x) != "") for c in df.columns]
    total = len(df)
    cap = min(MAX_ROWS, max(1, MAX_CELLS // max(1, len(df.columns))))
    if total > cap:
        notes.append(f"The first {cap:,} of {total:,} rows are shown.")
        df = df.iloc[:cap]
    cols = [str(c) for c in df.columns]
    rows = [[_cell(v) for v in r] for r in df.itertuples(index=False, name=None)]
    return cols, rows, total


def _records(recs, notes):
    import pandas as pd
    return _frame(pd.json_normalize(recs, max_level=1) if recs and isinstance(recs[0], dict) else pd.DataFrame({"value": recs}), notes)


def _array(a, notes, name="value"):
    import numpy as np, pandas as pd
    a = np.asarray(a)
    if a.dtype.names:                                   # a structured array is a table already
        return _frame(pd.DataFrame({n: a[n].tolist() if a[n].ndim > 1 else a[n] for n in a.dtype.names}), notes)
    if a.ndim == 0:
        return ["value"], [[_cell(a.item())]], 1
    if a.ndim == 1:
        return _frame(pd.DataFrame({name: a}), notes)
    if a.ndim > 2:
        notes.append(f"The array has shape {a.shape}; its first {a.ndim - 1} dimensions are laid out as rows.")
        a = a.reshape(-1, a.shape[-1])
    if a.shape[1] > 2000:
        notes.append(f"The first 2,000 of {a.shape[1]:,} columns are shown.")
        a = a[:, :2000]
    return _frame(pd.DataFrame(a, columns=[f"{name}_{j}" for j in range(a.shape[1])]), notes)


def _object(obj, notes, label="object"):
    """any Python object (from a pickle, joblib file, .mat, .npz…) -> a table, or several"""
    import numpy as np, pandas as pd
    if isinstance(obj, pd.DataFrame):
        return {"": obj}
    if isinstance(obj, pd.Series):
        return {"": obj.to_frame(name=obj.name or "value").reset_index()}
    if isinstance(obj, np.ndarray):
        return {"": obj}
    if isinstance(obj, (list, tuple)) and obj and all(isinstance(x, dict) for x in obj[:50]):
        return {"": pd.json_normalize(list(obj), max_level=1)}
    if isinstance(obj, (list, tuple)) and obj and all(isinstance(x, (pd.DataFrame, np.ndarray)) for x in obj[:50]):
        return {f"item {i}": x for i, x in enumerate(obj)}
    if isinstance(obj, dict):
        parts = {str(k): v for k, v in obj.items() if isinstance(v, (pd.DataFrame, pd.Series, np.ndarray)) and not str(k).startswith("__")}
        if parts:
            return {k: (v.to_frame(name=v.name or k).reset_index() if isinstance(v, pd.Series) else v) for k, v in parts.items()}
        if obj and all(isinstance(v, (list, tuple)) for v in obj.values()) and len({len(v) for v in obj.values()}) == 1:
            return {"": pd.DataFrame(obj)}
        return {"": pd.DataFrame({"key": [str(k) for k in obj], "type": [type(v).__name__ for v in obj.values()], "value": [_cell(v) for v in obj.values()]})}
    if hasattr(obj, "get_params") and hasattr(obj, "fit"):          # a scikit-learn model
        notes.append(f"A {type(obj).__name__} model from scikit-learn: its settings and what it learned.")
        rows = [["setting", k, _cell(v)] for k, v in obj.get_params(deep=False).items()]
        for k, v in vars(obj).items():
            if k.endswith("_") and not k.startswith("_"):
                a = np.asarray(v) if not isinstance(v, (str, int, float)) else v
                if isinstance(a, np.ndarray) and a.size > 1:
                    for i, x in enumerate(a.ravel()[:200]):
                        rows.append(["learned", f"{k}[{i}]", _cell(x)])
                else:
                    rows.append(["learned", k, _cell(a if not isinstance(a, np.ndarray) else a.item())])
        return {"": pd.DataFrame(rows, columns=["part", "name", "value"])}
    notes.append(f"The file holds a {type(obj).__module__}.{type(obj).__name__}, not a table; its attributes are listed.")
    d = vars(obj) if hasattr(obj, "__dict__") else {}
    return {"": pd.DataFrame({"attribute": list(d) or ["value"], "value": [_cell(v) for v in d.values()] or [_cell(obj)]})}


def _pick(tables, choice, notes):
    names = list(tables)
    if not names:
        raise Unreadable("No table was found in the file.")
    pick = choice if choice in tables else names[0]
    return names, pick


def _to_table(obj, notes):
    import numpy as np, pandas as pd
    if isinstance(obj, pd.DataFrame):
        return _frame(obj, notes, index=True)
    if isinstance(obj, np.ndarray):
        return _array(obj, notes)
    if isinstance(obj, list):
        return _records(obj, notes)
    return _frame(pd.DataFrame(obj), notes)


def _multi(fmt, tables, choice, notes, describe=None):
    names, pick = _pick(tables, choice, notes)
    obj = tables[pick]
    obj = obj() if callable(obj) else obj
    cols, rows, total = _to_table(obj, notes)
    if len(names) > 1:
        notes.insert(0, f"{len(names)} tables in this file; showing {pick}." if pick else f"{len(names)} tables in this file.")
    return {"format": fmt, "tables": names if len(names) > 1 else [], "table": pick if len(names) > 1 else None, "columns": cols, "rows": rows, "total_rows": total, "notes": notes}


# ---------------------------------------------------------------- the readers
def r_pickle(path, choice, notes, joblib_=False):
    notes.append("Pickle and joblib files can run code when opened. This one was opened in a closed-off part of the page with no internet access.")
    if joblib_:
        import joblib
        obj = joblib.load(path)
    else:
        import pandas as pd
        obj = pd.read_pickle(path)
    return _multi("Python pickle" if not joblib_ else "joblib file", _object(obj, notes), choice, notes)


def r_numpy(path, choice, notes):
    import numpy as np
    obj = np.load(path, allow_pickle=False)
    if hasattr(obj, "files"):
        return _multi("NumPy archive (.npz)", {k: obj[k] for k in obj.files}, choice, notes)
    return _multi("NumPy array (.npy)", {"": obj}, choice, notes)


def r_mat(path, choice, notes):
    try:
        import scipy.io
        m = scipy.io.loadmat(path, squeeze_me=True)
        return _multi("MATLAB data (.mat)", {k: v for k, v in m.items() if not k.startswith("__") and hasattr(v, "shape")}, choice, notes)
    except NotImplementedError:
        notes.append("A MATLAB 7.3 file (HDF5 inside).")
        return r_hdf5(path, choice, notes, fmt="MATLAB data (.mat, v7.3)")


def r_mtx(path, choice, notes):
    import scipy.io, scipy.sparse, pandas as pd
    try: m = scipy.io.mmread(path)
    except RuntimeError:                                                   # the fast reader starts threads, which a browser worker cannot
        from scipy.io import _mmio
        m = _mmio.mmread(path)
    if scipy.sparse.issparse(m):
        c = m.tocoo()
        notes.append(f"A sparse matrix, {m.shape[0]:,} × {m.shape[1]:,}, with {c.nnz:,} values; each row is one value.")
        return _multi("Matrix Market (.mtx)", {"": pd.DataFrame({"row": c.row + 1, "column": c.col + 1, "value": c.data})}, choice, notes)
    return _multi("Matrix Market (.mtx)", {"": m}, choice, notes)


def r_sqlite(path, choice, notes, fmt="SQLite database"):
    import sqlite3, pandas as pd
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'gpkg_%' AND name NOT LIKE 'rtree_%' ORDER BY type, name")]
        tables = {n: (lambda n=n: pd.read_sql_query(f'SELECT * FROM "{n}" LIMIT {MAX_ROWS}', con)) for n in names}
        out = _multi(fmt, tables, choice, notes)
        t = out["table"] or names[0]
        out["total_rows"] = con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
        if out["total_rows"] > len(out["rows"]):
            notes.append(f"The first {len(out['rows']):,} of {out['total_rows']:,} rows are shown.")
        return out
    finally:
        con.close()


def r_sqldump(path, choice, notes):
    """a SQL dump (CREATE TABLE and INSERT statements, from SQLite, MySQL or PostgreSQL) -> run in SQLite"""
    import sqlite3
    sql = open(path, encoding="utf-8", errors="replace").read()
    if not re.search(r"\b(create\s+table|insert\s+into)\b", sql, re.I):
        raise Unreadable("This SQL file holds queries, not data. It opens as a document instead.")
    s = re.sub(r"/\*!.*?\*/;?", "", sql, flags=re.S)                     # MySQL version comments
    s = s.replace("`", '"')
    s = re.sub(r"\)\s*(ENGINE|DEFAULT CHARSET|AUTO_INCREMENT|COLLATE|CHARSET)[^;]*;", ");", s, flags=re.I)
    s = re.sub(r"\b(AUTO_INCREMENT|UNSIGNED|ON UPDATE CURRENT_TIMESTAMP)\b", "", s, flags=re.I)
    s = re.sub(r"^\s*(LOCK|UNLOCK|SET|USE|DELIMITER|\\connect|SELECT pg_catalog)\b[^;]*;", "", s, flags=re.I | re.M)
    s = re.sub(r"^\s*(KEY|UNIQUE KEY|FULLTEXT KEY|INDEX|CONSTRAINT)\s[^,\n]*,?\n", "", s, flags=re.I | re.M)
    s = re.sub(r",(\s*\))", r"\1", s)
    s = re.sub(r"\b(character varying|varchar|nvarchar|tinyint|smallint|mediumint|bigint|serial|bigserial|timestamp with(out)? time zone|datetime|enum\([^)]*\)|json|jsonb|uuid|bytea|longtext|mediumtext|tinytext)(\(\d+(,\d+)?\))?", "TEXT", s, flags=re.I)
    db = "/tmp/_dump.sqlite"
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    errors = 0
    for stmt in re.split(r";\s*\n", s):
        if stmt.strip():
            try:
                con.execute(stmt)
            except sqlite3.Error:
                errors += 1
    con.commit(); con.close()
    if errors:
        notes.append(f"{errors} statements in the dump are not plain SQL and were skipped (indexes, settings, database-specific commands).")
    return r_sqlite(db, choice, notes, fmt="SQL dump (loaded into a database here)")


def r_columnar(path, ext, choice, notes):
    import pyarrow as pa
    if ext == "orc":
        import pyarrow.orc as orc
        return _multi("ORC", {"": orc.read_table(path).to_pandas()}, choice, notes)
    import pyarrow.feather as feather
    try:
        t = feather.read_table(path)
    except Exception:
        with pa.memory_map(path) as src:
            try:
                t = pa.ipc.open_file(src).read_all()
            except Exception:
                t = pa.ipc.open_stream(src).read_all()
    return _multi("Arrow / Feather", {"": t.to_pandas()}, choice, notes)


def _avro_read(path):
    """a minimal Avro object container reader (null, deflate and snappy codecs; records, unions, arrays, maps, enums, fixed, logical dates)"""
    import zlib
    data = open(path, "rb").read()
    if data[:4] != b"Obj\x01":
        raise Unreadable("This is not an Avro container file.")
    pos = [4]

    def long_():
        b = data[pos[0]]; pos[0] += 1; n = b & 0x7F; shift = 7
        while b & 0x80:
            b = data[pos[0]]; pos[0] += 1; n |= (b & 0x7F) << shift; shift += 7
        return (n >> 1) ^ -(n & 1)

    def bytes_():
        n = long_(); v = data[pos[0]:pos[0] + n]; pos[0] += n; return v
    meta = {}
    while True:
        n = long_()
        if n == 0:
            break
        if n < 0:
            long_(); n = -n
        for _ in range(n):
            k = bytes_().decode(); meta[k] = bytes_()
    sync = data[pos[0]:pos[0] + 16]; pos[0] += 16
    schema = json.loads(meta["avro.schema"]); codec = meta.get("avro.codec", b"null").decode()
    named = {}

    def reg(s):
        if isinstance(s, dict):
            if s.get("name"):
                named[s["name"]] = s
                if s.get("namespace"):
                    named[s["namespace"] + "." + s["name"]] = s
            for f in s.get("fields", []):
                reg(f["type"])
            for k in ("items", "values"):
                if k in s:
                    reg(s[k])
        elif isinstance(s, list):
            for x in s:
                reg(x)
    reg(schema)

    def dec(s, buf, p):
        def lng():
            b = buf[p[0]]; p[0] += 1; n = b & 0x7F; shift = 7
            while b & 0x80:
                b = buf[p[0]]; p[0] += 1; n |= (b & 0x7F) << shift; shift += 7
            return (n >> 1) ^ -(n & 1)

        def byts():
            n = lng(); v = buf[p[0]:p[0] + n]; p[0] += n; return v
        if isinstance(s, str) and s in named:
            s = named[s]
        if isinstance(s, list):
            return dec(s[lng()], buf, p)
        t = s if isinstance(s, str) else s["type"]
        if t == "null": return None
        if t == "boolean": p[0] += 1; return buf[p[0] - 1] == 1
        if t in ("int", "long"):
            v = lng()
            lt = s.get("logicalType") if isinstance(s, dict) else None
            if lt == "date": return (_dt.date(1970, 1, 1) + _dt.timedelta(days=v)).isoformat()
            if lt == "timestamp-millis": return _dt.datetime.fromtimestamp(v / 1000, _dt.timezone.utc).isoformat()
            if lt == "timestamp-micros": return _dt.datetime.fromtimestamp(v / 1e6, _dt.timezone.utc).isoformat()
            return v
        if t == "float": v = struct.unpack("<f", buf[p[0]:p[0] + 4])[0]; p[0] += 4; return v
        if t == "double": v = struct.unpack("<d", buf[p[0]:p[0] + 8])[0]; p[0] += 8; return v
        if t == "bytes": return byts()
        if t == "string": return byts().decode("utf-8", "replace")
        if t == "record": return {f["name"]: dec(f["type"], buf, p) for f in s["fields"]}
        if t == "enum": return s["symbols"][lng()]
        if t == "fixed": v = buf[p[0]:p[0] + s["size"]]; p[0] += s["size"]; return v
        if t in ("array", "map"):
            out = [] if t == "array" else {}
            while True:
                n = lng()
                if n == 0: break
                if n < 0: lng(); n = -n
                for _ in range(n):
                    if t == "array": out.append(dec(s["items"], buf, p))
                    else: k = byts().decode(); out[k] = dec(s["values"], buf, p)
            return out
        if isinstance(t, (dict, list)): return dec(t, buf, p)
        raise Unreadable(f"Avro type {t} is not supported here.")

    def snappy(b):
        b = b[:-4]; p = [0]; n = 0; shift = 0
        while True:
            c = b[p[0]]; p[0] += 1; n |= (c & 0x7F) << shift; shift += 7
            if not c & 0x80: break
        out = bytearray()
        while p[0] < len(b):
            tag = b[p[0]]; p[0] += 1; kind = tag & 3
            if kind == 0:
                ln = tag >> 2
                if ln >= 60:
                    k = ln - 59; ln = int.from_bytes(b[p[0]:p[0] + k], "little"); p[0] += k
                ln += 1; out += b[p[0]:p[0] + ln]; p[0] += ln; continue
            if kind == 1: ln = ((tag >> 2) & 7) + 4; off = ((tag >> 5) << 8) | b[p[0]]; p[0] += 1
            elif kind == 2: ln = (tag >> 2) + 1; off = int.from_bytes(b[p[0]:p[0] + 2], "little"); p[0] += 2
            else: ln = (tag >> 2) + 1; off = int.from_bytes(b[p[0]:p[0] + 4], "little"); p[0] += 4
            for _ in range(ln): out.append(out[-off])
        return bytes(out)
    recs = []
    while pos[0] < len(data) and len(recs) < MAX_ROWS:
        count = long_(); size = long_(); block = data[pos[0]:pos[0] + size]; pos[0] += size + 16
        if codec == "deflate": block = zlib.decompress(block, -15)
        elif codec == "snappy": block = snappy(block)
        elif codec != "null": raise Unreadable(f"Avro files compressed with {codec} cannot be read here yet. Re-save with deflate or snappy.")
        bp = [0]
        for _ in range(count):
            recs.append(dec(schema, block, bp))
    return recs, schema


def r_avro(path, choice, notes):
    import pandas as pd
    recs, schema = _avro_read(path)
    return _multi("Avro", {"": pd.json_normalize(recs, max_level=1) if recs and isinstance(recs[0], dict) else pd.DataFrame({"value": recs})}, choice, notes)


def _pandas_hdf(g):
    """a DataFrame saved by pandas (fixed format): axis0 = columns, axis1 = index, blockN_items/values"""
    import numpy as np, pandas as pd
    cols = {}
    for k in sorted(x for x in g.keys() if x.endswith("_items")):
        items = [x.decode() if isinstance(x, bytes) else str(x) for x in g[k][()]]
        vals = g[k.replace("_items", "_values")][()]
        for j, name in enumerate(items):
            cols[name] = vals[:, j] if vals.ndim == 2 else vals
    index = g["axis1"][()] if "axis1" in g else None
    order = [x.decode() if isinstance(x, bytes) else str(x) for x in g["axis0"][()]]
    return pd.DataFrame({c: cols[c] for c in order if c in cols}, index=index)


def r_hdf5(path, choice, notes, fmt="HDF5"):
    import h5py, numpy as np, pandas as pd
    f = h5py.File(path, "r")
    tables, shapes = {}, {}

    def walk(name, obj):
        if isinstance(obj, h5py.Group) and "axis0" in obj and any(k.endswith("_values") for k in obj.keys()):
            tables["/" + name] = (lambda o=obj: _pandas_hdf(o))
        elif isinstance(obj, h5py.Dataset) and obj.shape and obj.dtype.kind in "biufcSUO" + ("V" if obj.dtype.names else ""):
            if not any(("/" + name).startswith(t + "/") for t in tables):     # inside a pandas table already read whole
                tables["/" + name] = (lambda o=obj: o[: MAX_ROWS] if o.ndim <= 2 else o[:50])
                shapes["/" + name] = obj.shape
    f.visititems(walk)
    # 1-D datasets that share a group and a length read best side by side
    groups = {}
    for k, s in shapes.items():
        if len(s) == 1:
            groups.setdefault(k.rsplit("/", 1)[0] or "/", {}).setdefault(s[0], []).append(k)
    for g, by in groups.items():
        for n, keys in by.items():
            if len(keys) > 1:
                tables[(g if g != "/" else "") + "/ (all columns)"] = (lambda keys=keys: pd.DataFrame({k.rsplit("/", 1)[-1]: f[k][: MAX_ROWS] for k in keys}))
    order = sorted(tables, key=lambda k: (not k.endswith("(all columns)"), k))
    if f.attrs:
        notes.append("File attributes: " + "; ".join(f"{k} = {_cell(v)}" for k, v in list(f.attrs.items())[:8]) + ".")
    return _multi(fmt, {k: tables[k] for k in order}, choice, notes)


def r_h5ad(path, choice, notes):
    """AnnData (.h5ad, single-cell): obs (cells), var (genes) and a summary of X"""
    import h5py, numpy as np, pandas as pd
    f = h5py.File(path, "r")

    dec = lambda x: x.decode() if isinstance(x, bytes) else x

    def elem(o):
        """one AnnData element: a plain array, a categorical, or a nullable array (values + mask)"""
        if isinstance(o, h5py.Dataset):
            v = o[()]
            return [dec(x) for x in v] if getattr(v, "dtype", None) is not None and v.dtype.kind in "SO" else v
        kind = str(o.attrs.get("encoding-type", ""))
        if "codes" in o and "categories" in o:
            cats = [dec(x) for x in o["categories"][()]]
            return [cats[i] if i >= 0 else None for i in o["codes"][()]]
        if "values" in o:
            v = elem(o["values"]); m = o["mask"][()] if "mask" in o else None
            return [None if (m is not None and m[i]) else x for i, x in enumerate(v)]
        return None

    def frame(g):
        if g is None: return pd.DataFrame()
        if isinstance(g, h5py.Dataset):                                   # old AnnData: a structured array
            return pd.DataFrame(g[()])
        idx_name = dec(g.attrs.get("_index", "_index"))
        order = [dec(c) for c in g.attrs.get("column-order", [])] or [k for k in g.keys() if k not in (idx_name, "__categories")]
        out = {}
        for c in order:
            if c not in g: continue
            v = elem(g[c])
            if "__categories" in g and c in g["__categories"]:            # AnnData before 0.7
                cats = [dec(x) for x in g["__categories"][c][()]]
                v = [cats[i] if i >= 0 else None for i in v]
            if v is not None: out[c] = v
        df = pd.DataFrame(out)
        if idx_name in g:
            df.insert(0, "name", elem(g[idx_name]))
        return df
    X = f.get("X")
    shape = tuple(X.attrs.get("shape", ())) if isinstance(X, h5py.Group) else (X.shape if X is not None else ())
    if shape:
        notes.append(f"Single-cell data (AnnData): {shape[0]:,} cells × {shape[1]:,} genes. The cells (obs) and genes (var) open as tables; the expression matrix X stays as it is.")

    def xsample():
        n = min(200, shape[0]); g = min(50, shape[1])
        if isinstance(X, h5py.Dataset):
            m = X[:n, :g]
        else:
            data, ind, ptr = X["data"], X["indices"], X["indptr"]
            m = np.zeros((n, g)); fmt = X.attrs.get("encoding-type", "csr_matrix")
            if "csr" in str(fmt):
                for i in range(n):
                    a, b = ptr[i], ptr[i + 1]
                    for j, v in zip(ind[a:b], data[a:b]):
                        if j < g: m[i, j] = v
        vf = frame(f.get("var")); names = vf["name"].tolist()[:g] if "name" in vf else [f"gene_{j}" for j in range(g)]
        return pd.DataFrame(m, columns=names)
    tables = {"obs (cells)": lambda: frame(f.get("obs")), "var (genes)": lambda: frame(f.get("var"))}
    for k in (f["obsm"].keys() if "obsm" in f else []):                   # embeddings such as X_umap, X_pca: one row per cell
        o = f["obsm"][k]
        if isinstance(o, h5py.Dataset) and o.ndim == 2:
            tables[f"obsm: {k} ({o.shape[1]} dimensions)"] = (lambda o=o, k=k: pd.DataFrame(o[:, :min(o.shape[1], 50)], columns=[f"{k}_{j + 1}" for j in range(min(o.shape[1], 50))]))
    if shape:
        tables["X (first 200 cells × 50 genes)"] = xsample
    return _multi("AnnData (.h5ad)", tables, choice, notes)


def r_netcdf4(path, choice, notes):
    """NetCDF-4 through h5py: each variable becomes a table with one row per cell and its dimensions as columns
    (time decoded from 'days since …', fill values as empty, scale_factor and add_offset applied)"""
    import h5py, numpy as np, pandas as pd
    f = h5py.File(path, "r")
    txt = lambda v: v.decode("utf-8", "replace") if isinstance(v, bytes) else (str(v[0].decode("utf-8", "replace")) if isinstance(v, np.ndarray) and v.dtype.kind == "S" and v.size == 1 else str(v))
    attrs = {k: txt(v) for k, v in f.attrs.items() if not k.startswith("_")}
    if attrs:
        notes.append("Attributes: " + "; ".join(f"{k} = {v[:80]}" for k, v in list(attrs.items())[:6]) + ".")
    variables = []
    def visit(name, obj):
        if isinstance(obj, h5py.Dataset): variables.append(obj)
    f.visititems(visit)
    is_scale = lambda d: txt(d.attrs.get("CLASS", b"")) == "DIMENSION_SCALE"
    only_dim = lambda d: "This is a netCDF dimension but not a netCDF variable" in txt(d.attrs.get("NAME", b""))

    def decode(d, values):
        a = np.asarray(values)
        if a.dtype.kind in "SO":
            return np.array([x.decode("utf-8", "replace") if isinstance(x, bytes) else x for x in a.ravel()], dtype=object).reshape(a.shape)
        if a.dtype.kind in "iuf":
            out = a.astype("float64")
            for key in ("_FillValue", "missing_value"):
                if key in d.attrs:
                    out[a == np.asarray(d.attrs[key]).ravel()[0]] = np.nan
            if "scale_factor" in d.attrs: out = out * float(np.asarray(d.attrs["scale_factor"]).ravel()[0])
            if "add_offset" in d.attrs: out = out + float(np.asarray(d.attrs["add_offset"]).ravel()[0])
            units = txt(d.attrs.get("units", b""))
            m = _re_since(units)
            if m:
                unit = {"second": "s", "minute": "m", "hour": "h", "day": "D", "millisecond": "ms"}.get(m[0].rstrip("s"))
                try:
                    if unit:
                        return (pd.Timestamp(m[1]) + pd.to_timedelta(out.ravel(), unit=unit)).values.reshape(out.shape)
                except Exception:
                    pass
            return out
        return a

    def table(d):
        name = d.name.split("/")[-1]
        dims = []
        if "DIMENSION_LIST" in d.attrs:
            for k, ref in enumerate(d.attrs["DIMENSION_LIST"]):
                sc = f[ref[0]] if len(ref) else None
                if sc is None or only_dim(sc):
                    dims.append((sc.name.split("/")[-1] if sc is not None else f"dim_{k}", np.arange(d.shape[k])))
                else:
                    dims.append((sc.name.split("/")[-1], decode(sc, sc[...])))
        else:
            dims = [(f"dim_{k}", np.arange(n)) for k, n in enumerate(d.shape)]
        data = decode(d, d[...])
        if not dims:
            return pd.DataFrame({name: np.asarray(data).ravel()})
        idx = pd.MultiIndex.from_product([v for _, v in dims], names=[n for n, _ in dims])
        return pd.DataFrame({name: np.asarray(data).ravel()}, index=idx).reset_index()
    tables = {}
    for d in variables:
        if is_scale(d): continue
        dn = []
        if "DIMENSION_LIST" in d.attrs:
            for k, ref in enumerate(d.attrs["DIMENSION_LIST"]):
                dn.append(f"{f[ref[0]].name.split('/')[-1]} {d.shape[k]}" if len(ref) else f"dim_{k} {d.shape[k]}")
        label = d.name.lstrip("/")
        tables[f"{label} ({' × '.join(dn)})" if dn else label] = (lambda d=d: table(d))
    if not tables:
        for d in variables:
            if not only_dim(d): tables[d.name.lstrip("/")] = (lambda d=d: table(d))
    if not tables:
        raise Unreadable("The NetCDF file holds no variables.")
    return _multi("NetCDF", tables, choice, notes)


def _re_since(units):
    import re
    m = re.match(r"^\s*(\w+)\s+since\s+(.+?)\s*$", units or "")
    return (m.group(1).lower(), m.group(2)) if m else None


def r_netcdf(path, choice, notes, ext):
    import xarray as xr
    classic = open(path, "rb").read(3) == b"CDF"                          # NetCDF-3: read in pure Python (scipy), NetCDF-4 is HDF5 underneath
    if classic:
        ds = xr.open_dataset(path, engine="scipy", decode_timedelta=True)
    else:
        return r_netcdf4(path, choice, notes)                              # NetCDF-4 is HDF5: read with h5py (the netCDF4 library overflows the stack in a browser)
    if ds.attrs:
        notes.append("Attributes: " + "; ".join(f"{k} = {_cell(v)}" for k, v in list(ds.attrs.items())[:6]) + ".")
    tables = {}
    for name, v in ds.data_vars.items():
        dims = " × ".join(f"{d} {ds.sizes[d]}" for d in v.dims)
        tables[f"{name} ({dims})" if dims else name] = (lambda v=v, name=name: v.to_dataframe(name=name).reset_index())
    if not tables:
        raise Unreadable("The NetCDF file holds no variables.")
    out = _multi("NetCDF", tables, choice, notes)
    return out


def r_vector(path, choice, notes, fmt):
    """geographic vector data (GeoPackage, shapefile, GeoJSON, KML, GPX, FlatGeobuf, File Geodatabase) via GDAL"""
    import geopandas as gpd, pandas as pd
    try:
        import fiona; layers = fiona.listlayers(path)
    except ImportError:
        import pyogrio; layers = [l[0] for l in pyogrio.list_layers(path)]

    def load(layer):
        g = gpd.read_file(path, layer=layer, rows=MAX_ROWS)
        df = pd.DataFrame(g.drop(columns=g.geometry.name)) if g.geometry is not None else pd.DataFrame(g)
        if g.geometry is not None and len(g):
            geom = g.geometry
            df["geometry_type"] = geom.geom_type.values
            try:
                pts = geom.to_crs(4326) if g.crs and not g.crs.is_geographic else geom
                c = pts.representative_point()
                df["longitude"], df["latitude"] = c.x.values, c.y.values
            except Exception:
                pass
            df["geometry_wkt"] = [w if len(w) <= 300 else w[:297] + "…" for w in geom.to_wkt().fillna("")]
            if g.crs:
                notes.append(f"Coordinates: {g.crs.to_string()}; longitude and latitude are each feature's representative point.")
        return df
    def count(l):
        try:
            import fiona
            with fiona.open(path, layer=l) as c: return len(c)
        except Exception:
            try:
                import pyogrio; return pyogrio.read_info(path, layer=l).get("features", 1)
            except Exception: return 1
    sizes = {l: count(l) for l in layers}
    layers = sorted(layers, key=lambda l: (sizes[l] == 0, l != "track_points" if fmt.startswith("GPX") else False))   # a layer with features first
    return _multi(fmt, {(f"{l} ({sizes[l]:,})" if sizes[l] >= 0 else l) if len(layers) > 1 else l: (lambda l=l: load(l)) for l in layers}, choice, notes)


def r_gpkg(path, choice, notes):
    """GeoPackage read as the SQLite database it is (GDAL's GeoPackage driver does not run in a browser): each feature
    table is a table; geometries are GeoPackage blobs (a small header, then WKB), decoded with shapely"""
    import sqlite3, struct, pandas as pd
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        geo = {t: (c, srs) for t, c, srs in con.execute("SELECT table_name, column_name, srs_id FROM gpkg_geometry_columns")}
        tabs = [r[0] for r in con.execute("SELECT table_name FROM gpkg_contents WHERE data_type IN ('features','attributes') ORDER BY data_type, table_name")]
    except sqlite3.Error:
        con.close(); return r_sqlite(path, choice, notes, "GeoPackage")
    sizes = {t: con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in tabs}
    tabs.sort(key=lambda t: sizes[t] == 0)
    def wkb(blob):
        if blob is None or len(blob) < 8 or blob[:2] != b"GP": return None
        flags = blob[3]; env = [0, 32, 48, 48, 64][(flags >> 1) & 7] if ((flags >> 1) & 7) < 5 else 0
        return bytes(blob[8 + env:])
    def load(t):
        df = pd.read_sql_query(f'SELECT * FROM "{t}" LIMIT {MAX_ROWS}', con)
        if t in geo and geo[t][0] in df.columns:
            gcol, srs = geo[t]
            try:
                import shapely.wkb
                shapes = [shapely.wkb.loads(w) if w else None for w in map(wkb, df[gcol])]
            except ImportError:
                shapes = None
            df = df.drop(columns=[gcol])
            if shapes is not None:
                df["geometry_type"] = [g.geom_type if g is not None else None for g in shapes]
                pts = [g.representative_point() if g is not None and not g.is_empty else None for g in shapes]
                if srs in (4326, 0, -1, None) or True:
                    df["longitude"] = [p.x if p is not None else None for p in pts]
                    df["latitude"] = [p.y if p is not None else None for p in pts]
                df["geometry_wkt"] = [(g.wkt if len(g.wkt) <= 300 else g.wkt[:297] + "…") if g is not None else "" for g in shapes]
                notes.append(f"Coordinates: EPSG:{srs}; longitude and latitude are each feature's representative point." if srs not in (4326,) else "Coordinates: EPSG:4326; longitude and latitude are each feature's representative point.")
        return df.drop(columns=[c for c in ("fid",) if c in df.columns and len(df.columns) > 1])
    out = _multi("GeoPackage", {(f"{t} ({sizes[t]:,})" if len(tabs) > 1 else t): (lambda t=t: load(t)) for t in tabs}, choice, notes)
    con.close()
    return out


def r_gpx(path, choice, notes):
    """GPX read directly: track points, route points and waypoints, each a table"""
    from lxml import etree
    import pandas as pd
    root = etree.parse(path, etree.XMLParser(recover=True, resolve_entities=False, no_network=True)).getroot()
    loc = lambda t: etree.QName(t).localname if isinstance(t, str) else None
    def point(el, **extra):
        r = dict(extra); r["latitude"] = float(el.get("lat")) if el.get("lat") else None; r["longitude"] = float(el.get("lon")) if el.get("lon") else None
        for ch in el:
            k = loc(ch.tag)
            if k in ("ele", "time", "name", "desc", "sym", "type", "cmt", "hdop", "sat", "speed", "course"):
                t = (ch.text or "").strip(); r[k] = float(t) if k in ("ele", "hdop", "speed", "course") and t else t
            elif k == "extensions":
                for x in ch.iter():
                    if x is not ch and len(x) == 0 and (x.text or "").strip(): r[loc(x.tag)] = _num(x.text.strip())
        return r
    tracks, routes, wpts = [], [], []
    for i, trk in enumerate([e for e in root.iter() if loc(e.tag) == "trk"], 1):
        name = next((c.text for c in trk if loc(c.tag) == "name"), None) or f"track {i}"
        for j, seg in enumerate([e for e in trk if loc(e.tag) == "trkseg"], 1):
            tracks += [point(p, track=name, segment=j) for p in seg if loc(p.tag) == "trkpt"]
    for i, rte in enumerate([e for e in root.iter() if loc(e.tag) == "rte"], 1):
        name = next((c.text for c in rte if loc(c.tag) == "name"), None) or f"route {i}"
        routes += [point(p, route=name) for p in rte if loc(p.tag) == "rtept"]
    wpts = [point(e) for e in root if loc(e.tag) == "wpt"]
    tables = {}
    if tracks: tables[f"track points ({len(tracks):,})"] = pd.DataFrame(tracks)
    if routes: tables[f"route points ({len(routes):,})"] = pd.DataFrame(routes)
    if wpts: tables[f"waypoints ({len(wpts):,})"] = pd.DataFrame(wpts)
    if not tables: raise Unreadable("This GPX file holds no tracks, routes or waypoints.")
    return _multi("GPX track", tables, choice, notes)


def _num(t):
    try: return int(t)
    except ValueError:
        try: return float(t)
        except ValueError: return t


def r_kml(path, choice, notes):
    """KML placemarks, read directly (GDAL's KML support varies): name, description, longitude, latitude, altitude"""
    from lxml import etree
    import pandas as pd
    root = etree.parse(path, etree.XMLParser(recover=True, resolve_entities=False, no_network=True)).getroot()
    loc = lambda t: etree.QName(t).localname if isinstance(t, str) else None
    rows = []
    for pm in root.iter():
        if loc(pm.tag) != "Placemark": continue
        row = {}
        for c in pm:
            n = loc(c.tag)
            if n in ("name", "description", "styleUrl", "visibility"): row[n] = (c.text or "").strip()
            if n == "ExtendedData":
                for d in c.iter():
                    if loc(d.tag) == "Data": row[d.get("name")] = "".join(x.strip() for x in d.itertext())
                    if loc(d.tag) == "SimpleData": row[d.get("name")] = (d.text or "").strip()
        coords = [el.text for el in pm.iter() if loc(el.tag) == "coordinates" and el.text]
        geoms = [loc(el.tag) for el in pm.iter() if loc(el.tag) in ("Point", "LineString", "Polygon", "MultiGeometry")]
        pts = [tuple(float(x) for x in t.split(",")[:3]) for c in coords for t in c.split() if t.count(",") >= 1]
        if pts:
            row["geometry_type"] = geoms[0] if geoms else ""
            row["longitude"] = sum(p[0] for p in pts) / len(pts); row["latitude"] = sum(p[1] for p in pts) / len(pts)
            if len(pts[0]) > 2: row["altitude"] = pts[0][2]
            row["points"] = len(pts)
        rows.append(row)
    if not rows: raise Unreadable("No placemarks were found in this KML file.")
    notes.append("Longitude and latitude are each placemark's point, or the middle of its line or shape.")
    return _multi("KML", {"": pd.DataFrame(rows)}, choice, notes)


def r_shp_alone(path, choice, notes):
    import shapefile, pandas as pd
    r = shapefile.Reader(shp=open(path, "rb"))
    rows = [{"shape": i + 1, "type": s.shapeTypeName, "points": len(s.points), "x": (s.bbox[0] + s.bbox[2]) / 2 if hasattr(s, "bbox") else (s.points[0][0] if s.points else None), "y": (s.bbox[1] + s.bbox[3]) / 2 if hasattr(s, "bbox") else (s.points[0][1] if s.points else None)} for i, s in enumerate(r.shapes())]
    notes.append("A .shp file holds only the shapes; their attributes are in the .dbf beside it. For both, zip the .shp, .shx, .dbf and .prj together and open the zip.")
    return _multi("Shapefile (shapes only)", {"": pd.DataFrame(rows)}, choice, notes)


def r_raster(path, choice, notes, fmt="Raster (GeoTIFF and others)"):
    import rasterio, numpy as np, pandas as pd
    from rasterio.enums import Resampling
    src = rasterio.open(path)
    notes.append(f"{src.width:,} × {src.height:,} cells, {src.count} band{'s' if src.count != 1 else ''}" + (f", {src.crs.to_string()}" if src.crs else "") + ".")
    step = max(1, int(math.ceil(math.sqrt(src.width * src.height / 250_000))))
    if step > 1:
        notes.append(f"Shown at 1 cell in {step} along each side ({src.width // step:,} × {src.height // step:,}); the band summary uses every cell.")

    def cells():
        h, w = max(1, src.height // step), max(1, src.width // step)
        data = src.read(out_shape=(src.count, h, w), resampling=Resampling.nearest, masked=True)
        tr = src.transform * src.transform.scale(src.width / w, src.height / h)
        rr, cc = np.mgrid[0:h, 0:w]
        xs, ys = rasterio.transform.xy(tr, rr.ravel(), cc.ravel())
        out = {"x": np.asarray(xs), "y": np.asarray(ys)}
        for b in range(src.count):
            band = data[b].astype("float64").filled(np.nan).ravel()
            desc = src.descriptions[b] or (src.tags(b + 1).get("GRIB_ELEMENT") if src.tags(b + 1) else None)
            out[desc or f"band_{b + 1}"] = band
        return pd.DataFrame(out)

    def summary():
        rows = []
        for b in range(1, src.count + 1):
            a = src.read(b, masked=True).astype("float64")
            t = src.tags(b)
            rows.append({"band": b, "name": src.descriptions[b - 1] or t.get("GRIB_ELEMENT") or "", "description": t.get("GRIB_COMMENT", ""), "valid_time": t.get("GRIB_VALID_TIME", ""),
                         "min": float(a.min()) if a.count() else None, "mean": float(a.mean()) if a.count() else None, "max": float(a.max()) if a.count() else None, "missing": int(a.mask.sum()) if a.mask is not np.ma.nomask else 0, "unit": t.get("GRIB_UNIT", "")})
        return pd.DataFrame(rows)
    return _multi(fmt, {"cells (x, y, value)": cells, "bands (summary)": summary}, choice, notes)


def r_ascgrid(path, choice, notes):
    try:
        return r_raster(path, choice, notes, fmt="ESRI ASCII grid")
    except Exception:
        import numpy as np, pandas as pd
        head, body = {}, []
        for line in open(path):
            p = line.split()
            if p and p[0].isalpha():
                head[p[0].lower()] = float(p[1])
            elif p:
                body.append([float(x) for x in p])
        a = np.array(body); nd = head.get("nodata_value")
        rows = [(head.get("xllcorner", 0) + (c + .5) * head.get("cellsize", 1), head.get("yllcorner", 0) + (a.shape[0] - r - .5) * head.get("cellsize", 1), None if a[r, c] == nd else a[r, c]) for r in range(a.shape[0]) for c in range(a.shape[1])]
        return _multi("ESRI ASCII grid", {"": pd.DataFrame(rows, columns=["x", "y", "value"])}, choice, notes)


def r_fits(path, choice, notes):
    from astropy.io import fits
    from astropy.table import Table
    import numpy as np, pandas as pd
    hd = fits.open(path)
    tables = {}
    for i, h in enumerate(hd):
        name = f"{i}: {h.name or 'HDU'}"
        if isinstance(h, (fits.BinTableHDU, fits.TableHDU)):
            tables[name] = (lambda h=h: Table(h.data).to_pandas())
        elif h.data is not None:
            tables[name + " (image)"] = (lambda h=h: h.data)
        tables[name + " (header)"] = (lambda h=h: pd.DataFrame([(k, _cell(v), h.header.comments[k]) for k, v in h.header.items()], columns=["keyword", "value", "comment"]))
    order = sorted(tables, key=lambda k: k.endswith("(header)"))
    return _multi("FITS", {k: tables[k] for k in order}, choice, notes)


def r_bio(path, ext, choice, notes):
    import pandas as pd
    if ext in ("fasta", "fa", "fna", "faa", "fastq", "fq"):
        from Bio import SeqIO
        kind = "fastq" if ext in ("fastq", "fq") else "fasta"
        rows = []
        for i, r in enumerate(SeqIO.parse(path, kind)):
            if i >= MAX_ROWS: break
            s = str(r.seq).upper(); gc = (s.count("G") + s.count("C")) / len(s) * 100 if s else None
            row = {"id": r.id, "description": r.description[len(r.id):].strip(), "length": len(s), "gc_percent": round(gc, 2) if gc is not None else None, "sequence": s if len(s) <= 120 else s[:117] + "…"}
            if kind == "fastq":
                q = r.letter_annotations.get("phred_quality", [])
                row["mean_quality"] = round(sum(q) / len(q), 2) if q else None
            rows.append(row)
        return _multi("FASTQ" if kind == "fastq" else "FASTA", {"": pd.DataFrame(rows)}, choice, notes)
    if ext in ("vcf", "bcf"):
        import pysam
        v = pysam.VariantFile(path)
        samples = list(v.header.samples)
        info_keys = list(v.header.info.keys())[:20]
        rows = []
        for i, r in enumerate(v):
            if i >= MAX_ROWS: break
            row = {"chrom": r.chrom, "pos": r.pos, "id": r.id, "ref": r.ref, "alt": ",".join(r.alts or ()), "qual": r.qual, "filter": ";".join(r.filter.keys()) or None}
            for k in info_keys:
                x = r.info.get(k)
                row[k] = ",".join(map(str, x)) if isinstance(x, tuple) else x
            for s in samples[:50]:
                gt = r.samples[s].get("GT")
                row[f"{s}_GT"] = "/".join("." if a is None else str(a) for a in gt) if gt else None
            rows.append(row)
        if len(samples) > 50:
            notes.append(f"Genotypes of the first 50 of {len(samples)} samples are shown.")
        return _multi("VCF (variants)" if ext == "vcf" else "BCF (variants)", {"": pd.DataFrame(rows)}, choice, notes)
    if ext in ("sam", "bam", "cram"):
        import pysam
        mode = {"sam": "r", "bam": "rb", "cram": "rc"}[ext]
        try:
            a = pysam.AlignmentFile(path, mode, check_sq=False)
        except Exception as e:
            raise Unreadable("This alignment file could not be read here" + (" (a CRAM file needs its reference genome)." if ext == "cram" else "."))
        rows = []
        for i, r in enumerate(a.fetch(until_eof=True)):
            if i >= MAX_ROWS: break
            rows.append({"read": r.query_name, "flag": r.flag, "reference": r.reference_name, "position": (r.reference_start + 1) if r.reference_start >= 0 else None, "mapq": r.mapping_quality, "cigar": r.cigarstring, "length": r.query_length, "mapped": not r.is_unmapped})
        return _multi({"sam": "SAM", "bam": "BAM", "cram": "CRAM"}[ext] + " (alignments)", {"": pd.DataFrame(rows)}, choice, notes)
    if ext in ("bed", "gff", "gff3", "gtf"):
        if ext == "bed":
            df = pd.read_csv(path, sep="\t", header=None, comment="#")
            df = df[~df[0].astype(str).str.startswith(("track", "browser"))]
            names = ["chrom", "start", "end", "name", "score", "strand", "thick_start", "thick_end", "rgb", "block_count", "block_sizes", "block_starts"]
            df.columns = names[:df.shape[1]] + [f"col{j}" for j in range(len(names), df.shape[1])]
            return _multi("BED (regions)", {"": df}, choice, notes)
        df = pd.read_csv(path, sep="\t", header=None, comment="#", names=["seqid", "source", "type", "start", "end", "score", "strand", "phase", "attributes"])
        sep = "=" if ext.startswith("gff") else " "
        attrs = df["attributes"].fillna("").map(lambda s: dict((kv.strip().split(sep, 1) + [""])[:2] for kv in s.strip().rstrip(";").split(";") if kv.strip()))
        keys = []
        for d in attrs[:2000]:
            for k in d:
                if k not in keys: keys.append(k)
        for k in keys[:15]:
            df[k] = attrs.map(lambda d: d.get(k, "").strip('"') or None)
        return _multi("GTF (annotation)" if ext == "gtf" else "GFF (annotation)", {"": df.drop(columns=["attributes"]) if keys else df}, choice, notes)
    if ext in ("pdb", "cif", "mmcif"):
        from Bio.PDB import PDBParser, MMCIFParser
        s = (MMCIFParser(QUIET=True) if ext != "pdb" else PDBParser(QUIET=True)).get_structure("s", path)
        rows = [{"model": a.get_parent().get_parent().get_parent().id, "chain": a.get_parent().get_parent().id, "residue": a.get_parent().get_resname(), "residue_number": a.get_parent().id[1],
                 "hetero": a.get_parent().id[0].strip() != "", "atom": a.get_id(), "element": a.element, "x": float(a.coord[0]), "y": float(a.coord[1]), "z": float(a.coord[2]), "b_factor": a.get_bfactor(), "occupancy": a.get_occupancy()} for a in s.get_atoms()]
        return _multi("Protein structure (atoms)", {"": pd.DataFrame(rows)}, choice, notes)
    raise Unreadable("Unknown biology format.")


def r_xml(path, choice, notes, fmt="XML"):
    """the element that repeats most becomes the rows; its attributes and children's text become columns"""
    from lxml import etree
    import pandas as pd
    tree = etree.parse(path, etree.XMLParser(recover=True, huge_tree=True, resolve_entities=False, no_network=True))
    root = tree.getroot()
    loc = lambda t: etree.QName(t).localname if isinstance(t, str) else None
    counts = {}
    for el in root.iter():
        if not isinstance(el.tag, str): continue
        p = el.getparent()
        key = (loc(p.tag) if p is not None else "", loc(el.tag))
        counts[key] = counts.get(key, 0) + 1
    fields = {}
    for el in root.iter():
        if isinstance(el.tag, str):
            p = el.getparent(); key = (loc(p.tag) if p is not None else "", loc(el.tag))
            fields.setdefault(key, set()).update(loc(c.tag) for c in el if isinstance(c.tag, str)); fields[key].update(el.attrib.keys())
    cands = sorted(((n * (1 + min(len(fields.get(k, ())), 20)), n, k) for k, n in counts.items() if n > 1), reverse=True)
    cands = [(n, k) for _, n, k in cands]
    tables = {}
    for n, (parent, tag) in cands[:12]:
        label = f"{tag} ({n:,})"
        if any(t.startswith(tag + " (") for t in tables): continue

        def load(tag=tag, parent=parent):
            rows = []
            for el in root.iter():
                if not isinstance(el.tag, str) or loc(el.tag) != tag: continue
                pp = el.getparent()
                if (loc(pp.tag) if pp is not None else "") != parent: continue
                row = {loc(k) or k: v for k, v in el.attrib.items()}
                txt = (el.text or "").strip()
                kids = [c for c in el if isinstance(c.tag, str)]
                if txt and not kids: row[tag] = txt
                for c in kids:
                    name = loc(c.tag)
                    for k, v in c.attrib.items(): row.setdefault(f"{name}_{loc(k) or k}", v)
                    t = (c.text or "").strip() or " ".join(x.strip() for x in c.itertext() if x.strip())[:500]
                    if t: row[name] = t if name not in row else row[name]
                rows.append(row)
                if len(rows) >= MAX_ROWS: break
            return pd.DataFrame(rows)
        tables[label] = load
    if not tables:
        raise Unreadable("No repeating records were found in this XML file.")
    return _multi(fmt, tables, choice, notes)


def r_html(path, choice, notes):
    import pandas as pd
    try:
        dfs = pd.read_html(path, flavor="lxml")
    except ValueError:
        raise Unreadable("This web page holds no tables. It opens as a document instead.")
    return _multi("Web page tables", {f"table {i + 1} ({len(d):,} rows)": d for i, d in enumerate(dfs)}, choice, notes)


def _structured(obj, notes, fmt, choice):
    import pandas as pd
    tables = {}
    if isinstance(obj, list):
        tables[""] = pd.json_normalize(obj, max_level=1) if obj and isinstance(obj[0], dict) else pd.DataFrame({"value": obj})
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                tables[str(k)] = pd.json_normalize(v, max_level=1)
        flat = {k: _cell(v) for k, v in obj.items() if not (isinstance(v, list) and v and isinstance(v[0], dict))}
        if flat:
            tables["settings" if tables else ""] = pd.DataFrame({"key": list(flat), "value": list(flat.values())})
    return _multi(fmt, tables or {"": pd.DataFrame({"value": [_cell(obj)]})}, choice, notes)


def r_ics(path, choice, notes):
    import pandas as pd
    text = open(path, encoding="utf-8", errors="replace").read().replace("\r\n ", "").replace("\n ", "")
    rows, cur = [], None
    for line in text.splitlines():
        if line == "BEGIN:VEVENT": cur = {}
        elif line == "END:VEVENT" and cur is not None: rows.append(cur); cur = None
        elif cur is not None and ":" in line:
            k, v = line.split(":", 1); k = k.split(";")[0].lower()
            if k in ("dtstart", "dtend", "dtstamp", "created", "last-modified") and re.match(r"^\d{8}(T\d{6}Z?)?$", v):
                v = f"{v[:4]}-{v[4:6]}-{v[6:8]}" + (f"T{v[9:11]}:{v[11:13]}:{v[13:15]}{'Z' if v.endswith('Z') else ''}" if "T" in v else "")
            cur[k] = v.replace("\\,", ",").replace("\\n", "\n")
    return _multi("Calendar (.ics)", {"": pd.DataFrame(rows)}, choice, notes)


def r_ofx(path, choice, notes):
    import pandas as pd
    text = open(path, encoding="utf-8", errors="replace").read()
    rows = []
    for block in re.findall(r"<STMTTRN>(.*?)</STMTTRN>", text, re.S | re.I):
        row = {}
        for k, v in re.findall(r"<([A-Z0-9.]+)>([^<\r\n]*)", block, re.I):
            v = v.strip()
            if k.upper() in ("DTPOSTED", "DTUSER", "DTAVAIL") and re.match(r"^\d{8}", v): v = f"{v[:4]}-{v[4:6]}-{v[6:8]}"
            elif k.upper() == "TRNAMT":
                try: v = float(v)
                except ValueError: pass
            row[k.lower()] = v
        rows.append(row)
    if not rows:
        raise Unreadable("No transactions were found in this bank file.")
    return _multi("Bank statement (OFX/QFX/QBO)", {"": pd.DataFrame(rows)}, choice, notes)


def r_edi(path, choice, notes):
    import pandas as pd
    text = open(path, encoding="utf-8", errors="replace").read().strip()
    seg_end = text[105] if text.startswith("ISA") and len(text) > 106 else "~"
    elem = text[3] if text.startswith("ISA") else "*"
    rows = []
    for i, seg in enumerate(s.strip() for s in text.split(seg_end) if s.strip()):
        p = seg.split(elem)
        rows.append({"segment": i + 1, "id": p[0], **{f"e{j:02d}": v for j, v in enumerate(p[1:], 1)}})
    notes.append("An EDI interchange: one row per segment, with its elements as columns.")
    return _multi("EDI (X12)", {"": pd.DataFrame(rows)}, choice, notes)


def r_pcap(path, choice, notes):
    import pandas as pd
    d = open(path, "rb").read()
    magic = d[:4]
    if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"): e = "<"
    elif magic in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"): e = ">"
    else: raise Unreadable("Only classic .pcap captures can be read here; save pcapng files as pcap first (Wireshark: File → Save As).")
    nano = magic in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
    link = struct.unpack(e + "I", d[20:24])[0]; pos = 24; rows = []
    PROTO = {1: "ICMP", 6: "TCP", 17: "UDP", 58: "ICMPv6"}
    while pos + 16 <= len(d) and len(rows) < MAX_ROWS:
        s, us, incl, orig = struct.unpack(e + "IIII", d[pos:pos + 16]); pkt = d[pos + 16:pos + 16 + incl]; pos += 16 + incl
        row = {"time": _dt.datetime.fromtimestamp(s + us / (1e9 if nano else 1e6), _dt.timezone.utc).isoformat(), "length": orig}
        ip = pkt[14:] if link == 1 and pkt[12:14] == b"\x08\x00" else (pkt if link == 101 else None)
        if ip and len(ip) >= 20 and ip[0] >> 4 == 4:
            row.update(source=".".join(map(str, ip[12:16])), destination=".".join(map(str, ip[16:20])), protocol=PROTO.get(ip[9], str(ip[9])))
            ihl = (ip[0] & 15) * 4
            if ip[9] in (6, 17) and len(ip) >= ihl + 4:
                row.update(source_port=struct.unpack(">H", ip[ihl:ihl + 2])[0], destination_port=struct.unpack(">H", ip[ihl + 2:ihl + 4])[0])
        rows.append(row)
    return _multi("Packet capture (.pcap)", {"": pd.DataFrame(rows)}, choice, notes)


def r_las(path, choice, notes):
    import numpy as np, pandas as pd
    d = open(path, "rb").read()
    if d[:4] != b"LASF":
        raise Unreadable("This is not a LAS point cloud.")
    off = struct.unpack("<I", d[96:100])[0]; fmt_id = d[104] & 0x3F; rec = struct.unpack("<H", d[105:107])[0]
    n = struct.unpack("<I", d[107:111])[0] or (struct.unpack("<Q", d[247:255])[0] if len(d) > 255 else 0)
    sx, sy, sz, ox, oy, oz = struct.unpack("<6d", d[131:179])
    take = min(n, MAX_ROWS); step = max(1, n // take) if take else 1
    a = np.frombuffer(d, dtype=np.uint8, count=n * rec, offset=off).reshape(n, rec)[::step][:take]
    X = a[:, 0:4].copy().view("<i4").ravel() * sx + ox; Y = a[:, 4:8].copy().view("<i4").ravel() * sy + oy; Z = a[:, 8:12].copy().view("<i4").ravel() * sz + oz
    I = a[:, 12:14].copy().view("<u2").ravel()
    cls = (a[:, 15] & 0x1F) if fmt_id < 6 else a[:, 16]
    notes.append(f"A LAS point cloud of {n:,} points" + (f"; every {step}th point is shown." if step > 1 else "."))
    return _multi("LAS point cloud", {"": pd.DataFrame({"x": X, "y": Y, "z": Z, "intensity": I, "classification": cls})}, choice, notes)


def r_edf(path, choice, notes):
    import numpy as np, pandas as pd
    d = open(path, "rb").read()
    h = lambda a, b: d[a:b].decode("ascii", "replace").strip()
    ns = int(h(252, 256)); nrec = int(h(236, 244)); dur = float(h(244, 252) or 1)
    pos = 256; fields = {}
    for name, w in [("label", 16), ("transducer", 80), ("dimension", 8), ("pmin", 8), ("pmax", 8), ("dmin", 8), ("dmax", 8), ("prefilter", 80), ("samples", 8), ("reserved", 32)]:
        fields[name] = [h(pos + k * w, pos + (k + 1) * w) for k in range(ns)]; pos += ns * w
    spr = [int(x) for x in fields["samples"]]
    raw = np.frombuffer(d, dtype="<i2", offset=256 * (ns + 1), count=nrec * sum(spr)).reshape(nrec, sum(spr))
    cols = {}; o = 0
    for k in range(ns):
        pmin, pmax, dmin, dmax = (float(fields[x][k]) for x in ("pmin", "pmax", "dmin", "dmax"))
        sig = raw[:, o:o + spr[k]].ravel().astype(float); o += spr[k]
        cols[fields["label"][k] or f"signal {k + 1}"] = (pmin + (sig - dmin) * (pmax - pmin) / (dmax - dmin or 1), spr[k] / dur)
    rate = max(r for _, r in cols.values())
    sig = {k: v for k, (v, r) in cols.items() if r == rate}
    n = min(len(next(iter(sig.values()))), MAX_ROWS)
    notes.append(f"EDF recording: {ns} signals, {nrec * dur:g} s. Signals sampled at {rate:g} Hz are shown together" + (f"; {len(cols) - len(sig)} others at other rates are left out." if len(cols) > len(sig) else "."))
    return _multi("EDF recording", {"": pd.DataFrame({"time_s": np.arange(n) / rate, **{k: v[:n] for k, v in sig.items()}})}, choice, notes)


def r_nifti(path, choice, notes):
    import gzip as gz, numpy as np, pandas as pd
    d = open(path, "rb").read()
    if d[:2] == b"\x1f\x8b": d = gz.decompress(d)
    e = "<" if struct.unpack("<i", d[:4])[0] == 348 else ">"
    dims = struct.unpack(e + "8h", d[40:56]); code = struct.unpack(e + "h", d[70:72])[0]; pix = struct.unpack(e + "8f", d[76:108]); off = int(struct.unpack(e + "f", d[108:112])[0])
    DT = {2: "u1", 4: "i2", 8: "i4", 16: "f4", 64: "f8", 256: "i1", 512: "u2", 768: "u4"}
    shape = dims[1:1 + dims[0]]; a = np.frombuffer(d, dtype=e + DT.get(code, "f4"), offset=off or 352, count=int(np.prod(shape))).reshape(shape, order="F")
    notes.append(f"A NIfTI image of {' × '.join(map(str, shape))} voxels ({' × '.join(f'{p:g}' for p in pix[1:1 + dims[0]])} mm).")
    mid = a[..., a.shape[2] // 2] if a.ndim >= 3 else a
    if mid.ndim > 2: mid = mid[..., 0]
    rr, cc = np.mgrid[0:mid.shape[0], 0:mid.shape[1]]
    return _multi("NIfTI image", {"middle slice (x, y, value)": pd.DataFrame({"x": rr.ravel(), "y": cc.ravel(), "value": mid.ravel()}),
                                  "summary": pd.DataFrame([{"dimensions": " × ".join(map(str, shape)), "min": float(a.min()), "mean": float(a.mean()), "max": float(a.max())}])}, choice, notes)


def r_msgpack(path, choice, notes):
    import msgpack
    return _structured(msgpack.unpackb(open(path, "rb").read(), raw=False, strict_map_key=False), notes, "MessagePack", choice)


# ---------------------------------------------------------------- AI model files: what is inside them
def _pb_fields(b):
    """a minimal protobuf reader: (field number, wire type, value) for each field of a message"""
    p = 0
    while p < len(b):
        k = 0; s = 0
        while True:
            c = b[p]; p += 1; k |= (c & 0x7F) << s; s += 7
            if not c & 0x80: break
        f, w = k >> 3, k & 7
        if w == 0:
            v = 0; s = 0
            while True:
                c = b[p]; p += 1; v |= (c & 0x7F) << s; s += 7
                if not c & 0x80: break
        elif w == 1: v = b[p:p + 8]; p += 8
        elif w == 2:
            n = 0; s = 0
            while True:
                c = b[p]; p += 1; n |= (c & 0x7F) << s; s += 7
                if not c & 0x80: break
            v = b[p:p + n]; p += n
        elif w == 5: v = b[p:p + 4]; p += 4
        else: raise Unreadable("This file is not a readable protobuf message.")
        yield f, w, v


def r_onnx(path, choice, notes):
    import pandas as pd
    DT = {1: "float32", 2: "uint8", 3: "int8", 5: "int16", 6: "int32", 7: "int64", 9: "bool", 10: "float16", 11: "float64", 16: "bfloat16"}
    model = open(path, "rb").read(); graph = None; meta = {}
    for f, w, v in _pb_fields(model):
        if f == 7: graph = v
        elif f == 2: meta["producer"] = v.decode(errors="replace")
        elif f == 1: meta["ir_version"] = v
        elif f == 8:
            for g, _, x in _pb_fields(v):
                if g == 2: meta["opset"] = x
    if graph is None: raise Unreadable("No graph was found in this ONNX file.")
    nodes, inits, ios = [], [], []
    for f, w, v in _pb_fields(graph):
        if f == 1:
            n = {"inputs": [], "outputs": []}
            for g, _, x in _pb_fields(v):
                if g == 1: n["inputs"].append(x.decode())
                elif g == 2: n["outputs"].append(x.decode())
                elif g == 3: n["name"] = x.decode()
                elif g == 4: n["op_type"] = x.decode()
            nodes.append({"step": len(nodes) + 1, "operation": n.get("op_type"), "name": n.get("name"), "inputs": ", ".join(n["inputs"]), "outputs": ", ".join(n["outputs"])})
        elif f == 5:
            t = {"dims": []}
            for g, wt, x in _pb_fields(v):
                if g == 1:
                    if wt == 2:
                        q = 0
                        while q < len(x):
                            k = 0; s = 0
                            while True:
                                c = x[q]; q += 1; k |= (c & 0x7F) << s; s += 7
                                if not c & 0x80: break
                            t["dims"].append(k)
                    else: t["dims"].append(x)
                elif g == 2: t["type"] = DT.get(x, str(x))
                elif g == 8: t["name"] = x.decode()
            size = 1
            for d in t["dims"]: size *= d
            inits.append({"weight": t.get("name"), "type": t.get("type"), "shape": " × ".join(map(str, t["dims"])) or "scalar", "parameters": size})
        elif f in (11, 12):
            name = next((x.decode() for g, _, x in _pb_fields(v) if g == 1), "")
            ios.append({"direction": "input" if f == 11 else "output", "name": name})
    total = sum(i["parameters"] for i in inits)
    notes.append(f"An ONNX model: {len(nodes)} operations, {len(inits)} weight tensors, {total:,} parameters" + (f"; made by {meta['producer']}" if meta.get("producer") else "") + (f", opset {meta['opset']}" if meta.get("opset") else "") + ".")
    return _multi("ONNX model", {"operations": pd.DataFrame(nodes), "weights": pd.DataFrame(inits), "inputs and outputs": pd.DataFrame(ios)}, choice, notes)


def r_safetensors(path, choice, notes):
    import pandas as pd
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]; h = json.loads(f.read(n))
    meta = h.pop("__metadata__", {}) or {}
    rows = []
    for k, v in h.items():
        size = 1
        for d in v["shape"]: size *= d
        rows.append({"tensor": k, "type": v["dtype"], "shape": " × ".join(map(str, v["shape"])) or "scalar", "parameters": size})
    notes.append(f"Model weights (safetensors): {len(rows)} tensors, {sum(r['parameters'] for r in rows):,} parameters." + (" Metadata: " + "; ".join(f"{k} = {v}" for k, v in list(meta.items())[:5]) + "." if meta else ""))
    return _multi("safetensors weights", {"": pd.DataFrame(rows)}, choice, notes)


def r_gguf(path, choice, notes):
    import pandas as pd
    f = open(path, "rb")
    if f.read(4) != b"GGUF": raise Unreadable("This is not a GGUF model file.")
    ver = struct.unpack("<I", f.read(4))[0]; nt, nkv = struct.unpack("<QQ", f.read(16))
    def s(): n = struct.unpack("<Q", f.read(8))[0]; return f.read(n).decode("utf-8", "replace")
    SZ = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
    def val(t):
        if t == 8: return s()
        if t == 9:
            it, n = struct.unpack("<IQ", f.read(12)); items = [val(it) for _ in range(n)]
            return f"[{n} items]" if n > 8 else items
        fm = SZ[t]; return struct.unpack(fm, f.read(struct.calcsize(fm)))[0]
    meta = []
    for _ in range(nkv):
        k = s(); t = struct.unpack("<I", f.read(4))[0]; meta.append({"key": k, "value": _cell(val(t))})
    GT = {0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 6: "Q5_0", 7: "Q5_1", 8: "Q8_0", 10: "Q2_K", 11: "Q3_K", 12: "Q4_K", 13: "Q5_K", 14: "Q6_K", 15: "Q8_K", 30: "BF16"}
    tens = []
    for _ in range(nt):
        name = s(); nd = struct.unpack("<I", f.read(4))[0]; dims = struct.unpack(f"<{nd}Q", f.read(8 * nd)); t = struct.unpack("<I", f.read(4))[0]; f.read(8)
        size = 1
        for d in dims: size *= d
        tens.append({"tensor": name, "type": GT.get(t, str(t)), "shape": " × ".join(map(str, dims)), "parameters": size})
    arch = next((m["value"] for m in meta if m["key"] == "general.architecture"), "")
    notes.append(f"A GGUF model (llama.cpp, version {ver}){' of architecture ' + str(arch) if arch else ''}: {nt} tensors, {sum(t['parameters'] for t in tens):,} parameters.")
    return _multi("GGUF model", {"metadata": pd.DataFrame(meta), "tensors": pd.DataFrame(tens)}, choice, notes)


def r_torch(path, choice, notes):
    """a PyTorch checkpoint (.pt/.pth, zip format): tensor names, types and shapes, read without PyTorch"""
    import pickle, pandas as pd
    z = zipfile.ZipFile(path)
    pk = next((n for n in z.namelist() if n.endswith("data.pkl")), None)
    if not pk: raise Unreadable("This PyTorch file uses the old format; re-save it with torch.save (PyTorch 1.6 or later) to open it here.")
    rows = []

    class T:
        def __init__(self, storage, offset, size, *a): self.dtype = storage; self.shape = tuple(size)
    def rebuild(storage, offset, size, stride, *a): return T(storage, offset, size)

    class U(pickle.Unpickler):
        def find_class(self, mod, name):
            if name.startswith("_rebuild_tensor") or name == "_rebuild_parameter": return (lambda *a: a[0] if name == "_rebuild_parameter" else rebuild(*a))
            if mod.startswith("torch") and name.endswith("Storage"): return name.replace("Storage", "")
            if mod == "collections" and name == "OrderedDict": import collections; return collections.OrderedDict
            if mod.startswith("torch"): return lambda *a, **k: None
            raise pickle.UnpicklingError(f"{mod}.{name} is not read here")
        def persistent_load(self, pid): return pid[1] if isinstance(pid, tuple) and len(pid) > 1 else "?"
    obj = U(io.BytesIO(z.read(pk))).load()

    def walk(o, prefix=""):
        if isinstance(o, T):
            size = 1
            for d in o.shape: size *= d
            rows.append({"tensor": prefix, "type": getattr(o.dtype, "__name__", str(o.dtype)), "shape": " × ".join(map(str, o.shape)) or "scalar", "parameters": size})
        elif isinstance(o, dict):
            for k, v in o.items(): walk(v, f"{prefix}.{k}" if prefix else str(k))
        elif isinstance(o, (list, tuple)):
            for i, v in enumerate(o): walk(v, f"{prefix}[{i}]")
    walk(obj)
    notes.append(f"A PyTorch checkpoint: {len(rows)} tensors, {sum(r['parameters'] for r in rows):,} parameters. Read without running any code from the file.")
    return _multi("PyTorch checkpoint", {"": pd.DataFrame(rows)}, choice, notes)


def r_keras(path, choice, notes):
    import pandas as pd
    z = zipfile.ZipFile(path); cfg = json.loads(z.read("config.json"))
    layers = cfg.get("config", {}).get("layers", [])
    rows = [{"layer": i + 1, "type": l.get("class_name"), "name": l.get("config", {}).get("name"), "units": l.get("config", {}).get("units") or l.get("config", {}).get("filters"), "activation": l.get("config", {}).get("activation")} for i, l in enumerate(layers)]
    notes.append(f"A Keras model ({cfg.get('class_name')}) with {len(rows)} layers.")
    return _multi("Keras model", {"": pd.DataFrame(rows)}, choice, notes)


def r_tfrecord(path, choice, notes):
    import pandas as pd
    d = open(path, "rb").read(); p = 0; rows = []
    while p + 12 <= len(d) and len(rows) < MAX_ROWS:
        n = struct.unpack("<Q", d[p:p + 8])[0]; rec = d[p + 12:p + 12 + n]; p += 16 + n
        row = {}
        for f, _, feats in _pb_fields(rec):                               # tf.train.Example: features (1) -> feature map
            for g, _, entry in _pb_fields(feats):
                key, val = None, None
                for h, _, x in _pb_fields(entry):
                    if h == 1: key = x.decode()
                    elif h == 2:
                        for kind, _, lst in _pb_fields(x):
                            vals = [y for _, _, y in _pb_fields(lst)]
                            if kind == 1: val = [b.decode("utf-8", "replace") for b in vals]
                            elif kind == 2:
                                fl = []
                                for y in vals: fl += list(struct.unpack(f"<{len(y) // 4}f", y)) if isinstance(y, bytes) else [struct.unpack("<f", y)[0]]
                                val = fl
                            elif kind == 3: val = vals
                if key: row[key] = val[0] if isinstance(val, list) and len(val) == 1 else _cell(val)
        rows.append(row)
    return _multi("TFRecord (tf.train.Example)", {"": pd.DataFrame(rows)}, choice, notes)


# ---------------------------------------------------------------- archives: list, then open the chosen member
ARCH = ("zip", "tar", "tgz", "tar.gz", "tar.bz2", "tar.xz", "tar.zst", "kmz", "gz", "bz2", "xz", "zst", "lz4")


def r_archive(path, ext, choice, notes, name):
    import bz2, lzma, gzip as gz
    if ext in ("gz", "bz2", "xz", "zst", "lz4"):
        inner = name.rsplit(".", 1)[0]
        raw = open(path, "rb").read()
        if ext == "gz": data = gz.decompress(raw)
        elif ext == "bz2": data = bz2.decompress(raw)
        elif ext == "xz": data = lzma.decompress(raw)
        elif ext == "zst":
            import zstandard; data = zstandard.ZstdDecompressor().decompressobj().decompress(raw)
        else:
            import lz4.frame; data = lz4.frame.decompress(raw)
        out = "/tmp/_member/" + os.path.basename(inner); os.makedirs("/tmp/_member", exist_ok=True); open(out, "wb").write(data)
        return {"format": f"{ext} compressed file", "member": out, "member_name": inner, "notes": notes + [f"Unpacked from {ext}."]}
    members = []
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        members = [i.filename for i in z.infolist() if not i.is_dir() and not os.path.basename(i.filename).startswith(".") and "__MACOSX" not in i.filename]
        read = lambda m: z.read(m); kind = "zip archive"
        exts = {_ext(m) for m in members}
        if "shp" in exts:                                                  # a zipped shapefile (or several): read with GDAL
            for m in members:
                tgt = "/tmp/_shp/" + os.path.basename(m); os.makedirs("/tmp/_shp", exist_ok=True); open(tgt, "wb").write(z.read(m))
            shp = sorted(m for m in members if m.lower().endswith(".shp"))
            return r_vector_many(["/tmp/_shp/" + os.path.basename(s) for s in shp], choice, notes)
        if any(m.lower().endswith(".gdb/gdb") or ".gdb/" in m.lower() for m in members):
            z.extractall("/tmp/_gdb"); gdb = next(os.path.join(r, d) for r, ds, _ in os.walk("/tmp/_gdb") for d in ds if d.lower().endswith(".gdb"))
            return r_vector(gdb, choice, notes, "Esri File Geodatabase")
        if any(m.endswith("_delta_log/") or "/_delta_log/" in m or m.startswith("_delta_log/") for m in z.namelist()):
            import pandas as pd
            parts = [m for m in members if m.endswith(".parquet")]
            z.extractall("/tmp/_delta")
            df = pd.concat([pd.read_parquet("/tmp/_delta/" + m) for m in parts], ignore_index=True)
            notes.append(f"A Delta table: {len(parts)} Parquet files read together (the newest version is assumed; time travel is not applied).")
            return _multi("Delta table", {"": df}, choice, notes)
        if ext == "kmz":
            members = [m for m in members if m.lower().endswith(".kml")] or members
    else:
        t = tarfile.open(path)
        members = [m.name for m in t.getmembers() if m.isfile() and not os.path.basename(m.name).startswith(".")]
        read = lambda m: t.extractfile(m).read(); kind = "tar archive"
    if not members:
        raise Unreadable("The archive is empty.")
    junk = {"thumbs.db", "desktop.ini", "icon\r"}
    members = [m for m in members if os.path.basename(m).lower() not in junk] or members
    DATA = ("csv", "tsv", "tab", "xlsx", "xls", "xlsm", "ods", "parquet", "sav", "dta", "sas7bdat", "xpt", "rds", "feather", "arrow", "sqlite", "sqlite3", "db",
            "json", "jsonl", "ndjson", "geojson", "gpkg", "shp", "nc", "h5", "hdf5", "h5ad", "kml", "avro", "orc")
    DOCS = ("pdf", "docx", "doc", "pptx", "odt", "rtf", "md", "html", "htm")
    sizes = {}
    try:
        if zipfile.is_zipfile(path): sizes = {i.filename: i.file_size for i in zipfile.ZipFile(path).infolist()}
        else: sizes = {m.name: m.size for m in tarfile.open(path).getmembers()}
    except Exception: sizes = {}
    def rank(m):                                                          # data files first, largest first; then documents; READMEs and notes last
        e, base = _ext(m), os.path.basename(m).lower()
        aside = re.match(r"(readme|license|licence|changelog|notes?|manifest|metadata)\b", base) is not None
        tier = 3 if aside else 0 if e in DATA else 1 if e in DOCS else 2
        return (tier, -sizes.get(m, 0), m)
    ordered = sorted(members, key=rank)
    pick = choice if choice in members else ordered[0]
    out = "/tmp/_member/" + os.path.basename(pick); os.makedirs("/tmp/_member", exist_ok=True); open(out, "wb").write(read(pick))
    return {"format": kind, "tables": ordered if len(ordered) > 1 else [], "table": pick, "member": out, "member_name": os.path.basename(pick),
            "notes": notes + ([f"{len(members)} files in this archive; opened {pick}."] if len(members) > 1 else [f"Opened {pick} from the archive."])}


def r_vector_many(paths, choice, notes):
    if len(paths) == 1:
        return r_vector(paths[0], choice, notes, "Shapefile")
    import geopandas as gpd
    names = [os.path.basename(p) for p in paths]
    pick = choice if choice in names else names[0]
    out = r_vector(paths[names.index(pick)], None, notes, "Shapefile")
    out["tables"], out["table"] = names, pick
    return out


# ---------------------------------------------------------------- SAS transport (XPORT), versions 5 and 8, read directly
def _ibm(b):
    """an IBM 370 floating point number (as SAS stores numbers in XPORT) -> float; SAS missing values -> None"""
    if len(b) < 8:
        b = b + bytes(8 - len(b))
    if b[1:] == bytes(7) and (b[0:1] in (b".", b"_") or 65 <= b[0] <= 90):
        return None
    hi, lo = int.from_bytes(b[:4], "big"), int.from_bytes(b[4:], "big")
    if hi == 0 and lo == 0:
        return 0.0
    sign = -1.0 if hi & 0x80000000 else 1.0
    exp = ((hi >> 24) & 0x7F) - 64
    frac = ((hi & 0x00FFFFFF) * 4294967296 + lo) / float(1 << 56)
    return sign * frac * 16.0 ** exp


def r_xport(path, choice, notes):
    import pandas as pd
    data = open(path, "rb").read()
    rec = lambda i: data[i * 80:(i + 1) * 80]
    if not data.startswith(b"HEADER RECORD*******LIB"):
        raise Unreadable("This is not a SAS transport (XPORT) file.")
    v8 = data[20:25] == b"LIBV8"
    members, i = {}, 3
    while i * 80 < len(data):
        r = rec(i)
        if not (r.startswith(b"HEADER RECORD*******MEMB")):
            i += 1
            continue
        nslen = int(r[74:78] or b"140")
        name_rec = rec(i + 2)
        mname = (name_rec[8:40] if v8 else name_rec[8:16]).decode("latin-1").strip() or f"member {len(members) + 1}"
        i += 4                                                     # member header, descriptor header, two member records
        nh = rec(i)
        if not nh.startswith(b"HEADER RECORD*******NAM"):
            raise Unreadable("The XPORT file's variable list could not be found.")
        nvar = int(nh[54:58])
        start = (i + 1) * 80
        names, lens, kinds, labels = [], [], [], []
        for k in range(nvar):
            ns = data[start + k * nslen: start + (k + 1) * nslen]
            ntype, nlng = int.from_bytes(ns[0:2], "big"), int.from_bytes(ns[4:6], "big")
            short, label = ns[8:16].decode("latin-1").strip(), ns[16:56].decode("latin-1").strip()
            longname = ns[88:120].decode("latin-1").strip() if v8 and len(ns) >= 120 else ""
            names.append(longname or short); lens.append(nlng); kinds.append(ntype); labels.append(label)
        end = start + nvar * nslen
        end += (-end) % 80
        j = end // 80
        while j * 80 < len(data) and not rec(j).startswith(b"HEADER RECORD*******OBS"):
            j += 1                                                 # long labels (LABELV8 / LABELV9) are skipped
        obs_start = (j + 1) * 80
        nxt = data.find(b"HEADER RECORD*******MEMB", obs_start)
        obs_end = nxt if nxt >= 0 else len(data)
        width = sum(lens)
        rows = []
        if width:
            body = data[obs_start:obs_end]
            n = len(body) // width
            for k in range(n):
                o = body[k * width:(k + 1) * width]
                if o.strip(b" ") == b"" and k >= n - 80 // max(width, 1) - 1:
                    break                                          # padding at the end
                row, p = [], 0
                for ln, kd in zip(lens, kinds):
                    piece = o[p:p + ln]; p += ln
                    row.append(_ibm(piece) if kd == 1 else piece.decode("latin-1").rstrip())
                rows.append(row)
                if len(rows) >= MAX_ROWS:
                    break
        df = pd.DataFrame(rows, columns=names)
        members[mname] = df
        if any(labels):
            notes.append("Labels: " + "; ".join(f"{n} = {l}" for n, l in zip(names, labels) if l)[:600] + ".")
        i = obs_end // 80
        if nxt < 0:
            break
    if not members:
        raise Unreadable("No data set was found in the XPORT file.")
    return _multi(f"SAS transport (XPORT {'v8' if v8 else 'v5'})", members if len(members) > 1 else {"": next(iter(members.values()))}, choice, notes)


# ---------------------------------------------------------------- BSON and CBOR, decoded here
def _bson_doc(b, i=0):
    import struct, datetime
    size = struct.unpack_from("<i", b, i)[0]
    end, i, out = i + size - 1, i + 4, {}
    while i < end:
        t = b[i]; i += 1
        j = b.index(0, i); key = b[i:j].decode("utf-8", "replace"); i = j + 1
        if t == 0x01: v = struct.unpack_from("<d", b, i)[0]; i += 8
        elif t in (0x02, 0x0D, 0x0E): n = struct.unpack_from("<i", b, i)[0]; v = b[i + 4:i + 3 + n].decode("utf-8", "replace"); i += 4 + n
        elif t in (0x03, 0x04): v, n = _bson_doc(b, i); i += n; v = list(v.values()) if t == 0x04 else v
        elif t == 0x05: n = struct.unpack_from("<i", b, i)[0]; v = f"(binary, {n} bytes)"; i += 5 + n
        elif t == 0x07: v = b[i:i + 12].hex(); i += 12
        elif t == 0x08: v = bool(b[i]); i += 1
        elif t == 0x09: ms = struct.unpack_from("<q", b, i)[0]; v = (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=ms)).isoformat(); i += 8
        elif t in (0x0A, 0x06, 0x7F, 0xFF): v = None
        elif t == 0x0B: j = b.index(0, i); k2 = b.index(0, j + 1); v = "/" + b[i:j].decode() + "/"; i = k2 + 1
        elif t == 0x10: v = struct.unpack_from("<i", b, i)[0]; i += 4
        elif t == 0x11: v = struct.unpack_from("<Q", b, i)[0]; i += 8
        elif t == 0x12: v = struct.unpack_from("<q", b, i)[0]; i += 8
        elif t == 0x13: v = f"(decimal128 {b[i:i + 16].hex()})"; i += 16
        else: raise Unreadable(f"Unknown BSON type {t:#x}.")
        out[key] = v
    return out, size


def r_bson(path, choice, notes):
    import struct
    b = open(path, "rb").read()
    docs, i = [], 0
    while i + 5 <= len(b) and len(docs) < MAX_ROWS:
        d, n = _bson_doc(b, i); docs.append(d); i += n
    notes.append(f"{len(docs):,} BSON documents (a mongodump file holds one per row).")
    return _multi("BSON", {"": _records(docs)}, choice, notes)


def _cbor(b, i=0):
    import struct
    ib = b[i]; mt, ai = ib >> 5, ib & 31; i += 1
    def arg(ai, i):
        if ai < 24: return ai, i
        n = {24: 1, 25: 2, 26: 4, 27: 8}.get(ai)
        if n is None: return None, i
        return int.from_bytes(b[i:i + n], "big"), i + n
    if mt == 7:
        if ai == 20: return False, i
        if ai == 21: return True, i
        if ai in (22, 23): return None, i
        if ai == 25:
            return struct.unpack(">e", b[i:i + 2])[0], i + 2
        if ai == 26: return struct.unpack(">f", b[i:i + 4])[0], i + 4
        if ai == 27: return struct.unpack(">d", b[i:i + 8])[0], i + 8
        return None, i
    n, i = arg(ai, i)
    if mt == 0: return n, i
    if mt == 1: return -1 - n, i
    if mt in (2, 3):
        if n is None:                                              # indefinite length: chunks until 0xff
            parts = []
            while b[i] != 0xFF: v, i = _cbor(b, i); parts.append(v)
            i += 1
            return ("".join(parts) if mt == 3 else f"(binary, {sum(len(p) for p in parts)} bytes)"), i
        raw = b[i:i + n]
        return (raw.decode("utf-8", "replace") if mt == 3 else f"(binary, {n} bytes)"), i + n
    if mt == 4:
        out = []
        if n is None:
            while b[i] != 0xFF: v, i = _cbor(b, i); out.append(v)
            return out, i + 1
        for _ in range(n): v, i = _cbor(b, i); out.append(v)
        return out, i
    if mt == 5:
        out = {}
        if n is None:
            while b[i] != 0xFF: k, i = _cbor(b, i); v, i = _cbor(b, i); out[str(k)] = v
            return out, i + 1
        for _ in range(n): k, i = _cbor(b, i); v, i = _cbor(b, i); out[str(k)] = v
        return out, i
    if mt == 6:
        v, i = _cbor(b, i)
        return v, i
    raise Unreadable("This CBOR file could not be decoded.")


def r_cbor(path, choice, notes):
    b = open(path, "rb").read()
    items, i = [], 0
    while i < len(b) and len(items) < MAX_ROWS:
        v, i = _cbor(b, i); items.append(v)
    obj = items[0] if len(items) == 1 else items
    return _multi("CBOR", _object(obj, notes), choice, notes)


def _records(docs):
    import pandas as pd
    flat = pd.json_normalize(docs, max_level=2)
    return flat


# ---------------------------------------------------------------- DICOM (medical images): the header, and the image's numbers
def r_dicom(path, choice, notes):
    import pandas as pd
    import pydicom
    ds = pydicom.dcmread(path, force=True)
    rows = []
    for el in ds.iterall():
        if el.tag == (0x7FE0, 0x0010):
            continue
        v = el.value
        if isinstance(v, (bytes, bytearray)):
            v = f"({len(v)} bytes)"
        elif isinstance(v, pydicom.sequence.Sequence):
            v = f"(sequence of {len(v)})"
        rows.append({"tag": f"({el.tag.group:04X},{el.tag.element:04X})", "name": el.name, "vr": el.VR, "value": str(v)[:300]})
    tables = {"header": pd.DataFrame(rows)}
    if "PixelData" in ds:
        try:
            import numpy as np
            a = ds.pixel_array.astype("float64")
            if a.ndim == 2:
                h, w = a.shape
                step = max(1, int((h * w / 250000) ** 0.5))
                ys, xs = np.mgrid[0:h:step, 0:w:step]
                tables["pixels (x, y, value)"] = pd.DataFrame({"x": xs.ravel(), "y": ys.ravel(), "value": a[::step, ::step].ravel()})
                notes.append(f"A {w} × {h} image" + (f", every {step}th pixel in the pixels table." if step > 1 else "."))
            tables["pixels (summary)"] = pd.DataFrame([{"shape": " × ".join(map(str, a.shape)), "min": float(a.min()), "max": float(a.max()), "mean": float(a.mean()), "std": float(a.std())}])
        except Exception as e:
            notes.append(f"The image itself is compressed in a way that cannot be decoded here ({type(e).__name__}); the header is complete.")
    notes.append("DICOM files can hold patient details. They stay on this device.")
    return _multi("DICOM", tables, choice, notes)


# ---------------------------------------------------------------- dispatch
GEO = {"gpkg": "GeoPackage", "fgb": "FlatGeobuf", "gpx": "GPX track", "topojson": "TopoJSON", "gml": "GML", "geojson": "GeoJSON"}
RASTER = ("tif", "tiff", "geotiff", "img", "jp2", "vrt", "dem", "grib", "grb", "grb2", "grib2", "hgt", "bil", "nc_raster")


def read_any(path, name, choice=None):
    ext = _ext(name); notes = []
    head = open(path, "rb").read(16)
    if ext in ARCH or head[:4] == b"PK\x03\x04" and ext not in ("xlsx", "xlsm", "docx", "pptx", "keras", "pt", "pth", "npz", "ods", "numbers", "jar"):
        if ext in ("pt", "pth"): return r_torch(path, choice, notes)
        return r_archive(path, ext if ext in ARCH else "zip", choice, notes, name)
    if ext in ("pkl", "pickle", "pck", "pcl"): return r_pickle(path, choice, notes)
    if ext == "joblib": return r_pickle(path, choice, notes, joblib_=True)
    if ext in ("npy", "npz"): return r_numpy(path, choice, notes)
    if ext == "mat": return r_mat(path, choice, notes)
    if ext == "mtx": return r_mtx(path, choice, notes)
    if ext == "kml": return r_kml(path, choice, notes)
    if ext == "gpkg": return r_gpkg(path, choice, notes)
    if ext == "gpx": return r_gpx(path, choice, notes)
    if ext in GEO: return r_vector(path, choice, notes, GEO[ext])
    if ext in ("nc", "nc4", "cdf", "netcdf"): return r_netcdf(path, choice, notes, ext)
    if ext in ("sqlite", "sqlite3", "db", "db3", "s3db", "sl3") or head.startswith(b"SQLite format 3"): return r_sqlite(path, choice, notes)
    if ext == "sql": return r_sqldump(path, choice, notes)
    if ext == "orc": return r_columnar(path, "orc", choice, notes)
    if ext in ("feather", "arrow", "ipc", "arrows"): return r_columnar(path, ext, choice, notes)
    if ext == "avro": return r_avro(path, choice, notes)
    if ext == "xpt" or head.startswith(b"HEADER RECORD*******LIB"):
        return r_xport(path, choice, notes)
    if ext == "sas7bdat":
        import pandas as pd
        return _multi("SAS data", {"": pd.read_sas(path, format="sas7bdat", encoding="latin-1")}, choice, notes)
    if ext == "bson": return r_bson(path, choice, notes)
    if ext == "cbor": return r_cbor(path, choice, notes)
    if ext in ("dcm", "dicom") or open(path, "rb").read(132)[128:132] == b"DICM": return r_dicom(path, choice, notes)
    if ext in ("rds", "rda", "rdata"):
        import rdata
        conv = rdata.conversion.convert(rdata.parser.parse_file(path), default_encoding="utf-8")
        obj = conv if ext == "rds" else conv
        return _multi("R data (.rds)" if ext == "rds" else "R workspace (.RData)", _object(obj, notes), choice, notes)
    if ext == "h5ad": return r_h5ad(path, choice, notes)
    if ext in ("h5", "hdf5", "he5", "hdf", "loom", "h5mu", "nwb") or head[:8] == b"\x89HDF\r\n\x1a\n":
        if ext == "hdf" and not head.startswith(b"\x89HDF"):
            return r_raster(path, choice, notes, "HDF4 (via GDAL)")
        return r_hdf5(path, choice, notes, fmt={"loom": "Loom (single-cell)", "he5": "HDF-EOS5"}.get(ext, "HDF5"))
    if ext in ("nc", "nc4", "cdf", "netcdf"): return r_netcdf(path, choice, notes, ext)
    if ext == "fits" or ext == "fit" or ext == "fts": return r_fits(path, choice, notes)
    if ext == "gpkg": return r_gpkg(path, choice, notes)
    if ext == "gpx": return r_gpx(path, choice, notes)
    if ext in GEO: return r_vector(path, choice, notes, GEO[ext])
    if ext == "shp": return r_shp_alone(path, choice, notes)
    if ext == "asc": return r_ascgrid(path, choice, notes)
    if ext in RASTER: return r_raster(path, choice, notes, "GRIB (weather and climate)" if ext.startswith(("gr", "grib")) else "Raster (GeoTIFF and others)")
    if ext in ("fasta", "fa", "fna", "faa", "fastq", "fq", "vcf", "bcf", "sam", "bam", "cram", "bed", "gff", "gff3", "gtf", "pdb", "cif", "mmcif"): return r_bio(path, ext, choice, notes)
    if ext in ("mzml", "mzxml"): return r_xml(path, choice, notes, "Mass spectrometry (mzML/mzXML)")
    if ext in ("ofx", "qfx", "qbo"): return r_ofx(path, choice, notes)
    if ext in ("xml", "rss", "atom", "xbrl", "pmml", "svg", "kml_xml", "xsd", "plist", "rdf", "gexf", "graphml"):
        return r_xml(path, choice, notes, {"rss": "RSS feed", "atom": "Atom feed", "xbrl": "XBRL report", "pmml": "PMML model", "svg": "SVG drawing", "graphml": "GraphML network"}.get(ext, "XML"))
    if ext in ("html", "htm", "xhtml"): return r_html(path, choice, notes)
    if ext in ("yaml", "yml"):
        import yaml
        return _structured(yaml.safe_load(open(path, encoding="utf-8")), notes, "YAML", choice)
    if ext == "toml":
        import tomllib
        return _structured(tomllib.load(open(path, "rb")), notes, "TOML", choice)
    if ext == "msgpack" or ext == "mpk": return r_msgpack(path, choice, notes)
    if ext == "ics": return r_ics(path, choice, notes)
    if ext == "edi" or ext == "x12": return r_edi(path, choice, notes)
    if ext in ("pcap", "cap"): return r_pcap(path, choice, notes)
    if ext == "las": return r_las(path, choice, notes)
    if ext == "edf": return r_edf(path, choice, notes)
    if ext in ("nii", "nii.gz"): return r_nifti(path, choice, notes)
    if ext == "onnx": return r_onnx(path, choice, notes)
    if ext == "safetensors": return r_safetensors(path, choice, notes)
    if ext == "gguf": return r_gguf(path, choice, notes)
    if ext in ("pt", "pth", "ckpt"): return r_torch(path, choice, notes)
    if ext == "keras": return r_keras(path, choice, notes)
    if ext in ("tfrecord", "tfrecords"): return r_tfrecord(path, choice, notes)
    raise Unreadable("This file type cannot be read here yet.")


def read_json(path, name, choice=None):
    """read_any, as JSON text for the worker (with a clean message for errors that are ours)"""
    try:
        out = read_any(path, name, choice)
        out.setdefault("tables", []); out.setdefault("notes", [])
        return json.dumps({"ok": True, **out}, default=str, allow_nan=False)
    except Unreadable as e:
        return json.dumps({"ok": False, "error": str(e)})
    except ModuleNotFoundError as e:                                       # the worker loads the missing package and asks again
        return json.dumps({"ok": False, "missing": (e.name or "").split(".")[0], "error": f"A reader for this file needs {e.name}."})
    except Exception as e:                                                 # a library could not read it: say which file type, plainly
        msg = str(e).strip().split("\n")[-1][:240]
        return json.dumps({"ok": False, "error": f"This {_ext(name) or 'file'} file could not be read ({type(e).__name__}: {msg}). It may be damaged, or a variant this reader does not know.", "detail": type(e).__name__})
