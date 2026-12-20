// Checks the Python analysis engine (docs/data-ai-studio/assets/engine.py) by running it in Pyodide under Node, the same
// build the browser loads from docs/data-ai-studio/vendor/pyodide.   node tools/data-ai-studio/check_engine.mjs
import fs from "node:fs";
import { loadPyodide } from "../../docs/data-ai-studio/vendor/pyodide/pyodide.mjs";
const quiet = { messageCallback() {}, errorCallback() {} };
const py = await loadPyodide(); await py.loadPackage(["numpy", "pandas"], quiet);
py.runPython(fs.readFileSync(new URL("../../docs/data-ai-studio/assets/engine.py", import.meta.url), "utf8"));
const g = n => py.globals.get(n);
const run = async code => { await py.loadPackagesFromImports(code, quiet); return JSON.parse(g("run")(code)); };
let pass = 0, fail = 0;
const check = (name, ok, detail) => { if (ok) pass++; else fail++; console.log((ok ? "ok   " : "FAIL ") + name + (ok || detail === undefined ? "" : " | " + JSON.stringify(detail).slice(0, 300))); };

/* a table as the page sends it: numbers and dates as Float64Array (dates in milliseconds), text as arrays with null */
const n = 1000, date = new Float64Array(n), sales = new Float64Array(n), units = new Float64Array(n), region = [], note = [];
for (let i = 0; i < n; i++) { date[i] = Date.UTC(2024, 0, 1) + i * 864e5; sales[i] = i % 5 ? 100 + (i % 37) * 3.5 : NaN; units[i] = (i % 9) + 1; region.push(["North", "South", "East", null][i % 4]); note.push("n" + i); }
const shape = g("load")(["date", "sales", "units", "region", "note"], ["date", "num", "num", "text", "text"], [date, sales, units, region, note], "sales.csv").toJs();
check("the table arrives whole", shape[0] === 1000 && shape[1] === 5, shape);
let r = await run("df.dtypes.astype(str).to_dict()");
check("types: dates are datetimes, whole numbers are integers, text is text", /datetime64/.test(r.result.date) && r.result.sales === "float64" && r.result.units === "int64" && r.result.region === "str", r.result);
r = await run("[int(df['sales'].isna().sum()), int(df['region'].isna().sum()), sorted(df['region'].dropna().unique())]");
check("missing values stay missing (no 'jsnull' or 'None' text)", r.result[0] === 200 && r.result[1] === 250 && r.result[2].join() === "East,North,South", r.result);

/* figures against the same sums done here in JavaScript */
let total = 0, byMonth = {}; for (let i = 0; i < n; i++) if (!isNaN(sales[i])) { total += sales[i]; const k = new Date(date[i]).toISOString().slice(0, 7); byMonth[k] = (byMonth[k] || 0) + sales[i]; }
r = await run("float(df['sales'].sum())"); check("a total matches", Math.abs(r.result - total) < 1e-6, [r.result, total]);
r = await run("m = df.groupby(df['date'].dt.to_period('M'))['sales'].sum()\nchart(m, kind='line', title='Monthly sales')\nshow(m, 'By month')\nm.pct_change().round(4).tail(2)");
const line = r.display[0], tab = r.display[1];
check("chart(): a line over dates, one point a month, the month's own total", line.kind === "line" && line.x === "date" && line.series[0].pts.length === Object.keys(byMonth).length && Math.abs(line.series[0].pts[0][1] - byMonth["2024-01"]) < 0.01 && line.series[0].pts[0][0] === Date.UTC(2024, 0, 1), line.series[0].pts[0]);
check("show(): a table with the index as its first column", tab.type === "table" && tab.columns.join() === "date,sales" && tab.rows[0][0] === "2024-01" && tab.rows_total === Object.keys(byMonth).length, tab.columns);
check("the last line comes back as the result; the model is told what was shown", r.result.columns.join() === "date,sales" && r.result.rows.length === 2 && r.displayed.length === 2, r.displayed);
r = await run("chart(df, kind='scatter', x='units', y='sales', label='note')\nchart(df, kind='hist', y='sales')\nchart(df.groupby('region')['sales'].mean(), kind='bar')\nchart(df.groupby('region')['sales'].mean(), kind='line')");
check("chart(): scatter, histogram, bars; a line over labels becomes bars", r.display.map(d => d.kind).join() === "scatter,hist,bar,bar" && r.display[0].pts.length === 800 && r.display[1].values.length === 800 && r.display[2].rows.length === 3, r.display.map(d => d.kind));
r = await run("chart(df, kind='pie')"); check("chart(): an unknown kind is a readable error", !r.ok && /kind must be/.test(r.error), r);

/* the libraries */
r = await run("import statsmodels.formula.api as smf\nfit = smf.ols('sales ~ units', data=df).fit()\nprint(fit.params.round(4).to_dict())\nround(float(fit.rsquared), 6)");
check("statsmodels: a regression runs and prints", r.ok && typeof r.result === "number" && /Intercept/.test(r.stdout), r);
r = await run("from scipy import stats\na = df.loc[df['region']=='North','sales'].dropna(); b = df.loc[df['region']=='South','sales'].dropna()\nt = stats.ttest_ind(a, b, equal_var=False)\n[round(float(t.statistic), 4), round(float(t.pvalue), 4)]");
check("scipy: a Welch t-test", r.ok && r.result.length === 2 && r.result[1] >= 0 && r.result[1] <= 1, r);
r = await run("from sklearn.cluster import KMeans\nkm = KMeans(3, n_init=5, random_state=0).fit(df[['sales','units']].dropna())\nint(len(set(km.labels_)))");
check("scikit-learn: clustering", r.result === 3, r);

r = await run("import os, sys\nos.path.join('data', 'x.csv'), len(sys.argv), os.environ.get('HOME')"); check("os and sys stand-ins do what scripts use them for", r.ok && JSON.stringify(r.result) === JSON.stringify(["data/x.csv", 1, null]), r);
/* what code may not do */
for (const [name, code, want] of [["os.system (os is a stand-in with paths only)", "import os\nos.system('ls')", /has no attribute/], ["os.remove", "import os\nos.remove('x')", /has no attribute/], ["the real sys (sys is a stand-in)", "import sys\nsys.modules", /has no attribute/], ["subprocess", "import subprocess", /not available here/], ["the browser bridge", "import js\njs.fetch('https://example.com')", /not available here/], ["pyodide itself", "import pyodide\npyodide.http", /not available here/],
  ["sub-module of a banned package", "from urllib import request", /not available here/], ["dunder access", "().__class__.__bases__", /may not be used/], ["getattr", "getattr(pd, 'read_csv')", /may not be used/], ["eval", "eval('1+1')", /may not be used/],
  ["exec", "exec('import os')", /may not be used/], ["open", "open('/etc/passwd').read()", /may not be used/], ["__import__", "__import__('os')", /may not be used/], ["import hidden in a function", "def f():\n    import subprocess\n    return 1\nf()", /not available here/]]) {
  r = await run(code); check(`refused: ${name}`, !r.ok && want.test(r.error), r);
}
r = await run("def f(a):\n    return a * 2\nclass K:\n    k = 3\nimport math, re, datetime, statistics\n[f(i) for i in range(3)] + [K.k, math.floor(2.5)]");
check("ordinary Python still works: functions, classes, the standard maths modules", r.ok && r.result.join() === "0,2,4,3,2", r);

/* errors come back readable, and leave the table alone */
r = await run("df['nope'].mean()"); check("a wrong column: the error names the real columns and the line", !r.ok && /KeyError/.test(r.error) && /date, sales, units, region, note/.test(r.error) && /line 1/.test(r.error), r);
r = await run("df['x'] = 1\nraise ValueError('stop')"); const after = await run("list(df.columns)");
check("a failed run leaves the table as it was", !r.ok && after.result.join() === "date,sales,units,region,note", after.result);
r = await run("x = (1,\n"); check("a syntax error is reported with its line", !r.ok && /SyntaxError/.test(r.error), r);

/* changing the table, sending it back, undo */
r = await run("df = df.dropna(subset=['sales']).drop_duplicates()\ndf['revenue'] = df['sales'] * df['units']\nlen(df)");
check("a change to df is reported: rows and columns before and after, what was added", r.result === 800 && r.table_changed.rows === 800 && r.table_changed.rows_before === 1000 && r.table_changed.added.join() === "revenue" && r.table_changed.can_undo, r.table_changed);
let t = g("export_table")().toJs({ create_proxies: false });
check("the changed table goes back as typed columns, with no stray index column", t.map(c => c[0]).join() === "date,sales,units,region,note,revenue" && t[0][1] === "date" && t[0][2] instanceof Float64Array && t[0][2].length === 800 && t[3][1] === "text" && t[3][2].includes(null) === false && t[5][2][0] === 103.5 * 2, t.map(c => [c[0], c[1]]));
r = await run("df.groupby('region')['sales'].mean()"); check("reading the table does not count as changing it", r.ok && !r.table_changed, r.table_changed);
check("undo brings the earlier table back", g("undo")() === true && (await run("list(df.shape)")).result.join() === "1000,5" && g("undo")() === false);
r = await run("df = df.groupby('region', as_index=True)['sales'].sum()\n1"); t = g("export_table")().toJs({ create_proxies: false });
check("a grouped result kept as the table keeps its labels as a column", t.map(c => c[0]).join() === "region,sales" && t[0][2].length === 3, t.map(c => c[0]));
g("undo")();
const bytes = g("export_bytes")("dta").toJs(), headText = String.fromCharCode(...bytes.slice(0, 11));
check("Stata export: a version 118 .dta file", headText === "<stata_dta>" && bytes.length > 20000, headText);
r = await run("x = 41\n1"); r = await run("x + 1"); check("variables stay between runs", r.result === 42, r);
g("load")(["a"], ["num"], [Float64Array.from([1, 2, 3])], "small"); r = await run("'x' in dir()"); check("a new table clears the earlier variables", r.result === false, r);
r = await run("print('a' * 10000)"); check("long printed output is cut short for the model", r.stdout.length < 3100 && /more characters not shown/.test(r.stdout), r.stdout.length);

console.log(`${pass} of ${pass + fail} checks passed`); process.exit(fail ? 1 : 0);
