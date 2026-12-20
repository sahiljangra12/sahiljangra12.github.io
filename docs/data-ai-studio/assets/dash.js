/* Data AI Studio: the Dashboard tab, Power BI and Tableau style, on the open table.

   Build a chart (bar, line, area, scatter, histogram, pie, heat map, a single number, or a summary table) from the
   table's columns, pin it, and arrange the cards. Clicking a bar, slice, cell or point filters every other card to that
   value (cross-filtering); filter chips above the cards undo it, and filter boxes set any column. "Suggest" drafts a
   dashboard from the columns. Dashboards are kept in this browser per table, and leave as a PNG image or a standalone
   HTML page that still has tooltips. Charts are drawn with Vega-Lite (vl.js), themed like the rest of the page.
   The numbers can come by two roads that give the same results (test_dash.py compares them): the page's own loops over
   the rows, or DuckDB (sql.js). Measured on 300,000 rows the page's loops were the quicker (about 0.3 to 0.5 s to
   refilter ten cards, against 0.9 s for DuckDB-WASM), so they are used; the DuckDB road runs only when
   window.STUDIO_DASH_SQL is set, and is kept for dashboards over files too large to load.
   Needs core.js, analyse.js (T, shown) and vl.js (VL). Sets Dash. */
const Dash = (() => {
  const TYPES = { bar: "Bar", line: "Line", area: "Area", scatter: "Scatter", hist: "Histogram", pie: "Pie", heat: "Heat map", map: "Map (countries or US states)", sankey: "Flow (Sankey)", kpi: "Number", table: "Table" };
  const AGG = { sum: "Sum", mean: "Average", count: "Count", median: "Median", min: "Min", max: "Max", distinct: "Distinct count" };
  let cards = [], filters = [], built = false, src = null, editing = null, seq = 0;
  const views = new Map();                                              // card id -> vega view
  const key = () => `studio-dash:${src.name}:${src.cols.map(c => c.name).join("|").slice(0, 300)}`;
  const save = () => { try { localStorage.setItem(key(), JSON.stringify({ cards, filters })); } catch (e) { /* storage full or off */ } };
  function restore() { try { const s = JSON.parse(localStorage.getItem(key()) || "null"); if (s && Array.isArray(s.cards)) { cards = s.cards.filter(c => valid(c)); filters = (s.filters || []).filter(f => col(f.field)); seq = cards.reduce((m, c) => Math.max(m, +String(c.id).replace(/\D/g, "") || 0), 0); return true; } } catch (e) { /* bad copy */ } return false; }
  const col = name => (T ? T.cols.find(c => c.name === name) : null);
  const valid = c => c && TYPES[c.type] && (!c.x || col(c.x)) && (!c.y || col(c.y)) && (!c.color || col(c.color));
  const isNum = c => c && c.kind === "num", isDate = c => c && c.kind === "date", isCat = c => c && !isNum(c) && !isDate(c);
  const label = v => (v === null || v === undefined || v === "" ? "(empty)" : String(v));

  /* ---------- rows after the filters (all but the card's own cross-filter) ---------- */
  function rowsFor(card) {
    const active = filters.filter(f => f.from !== card.id), n = T.n, keep = [];
    const tests = active.map(f => { const c = col(f.field); if (!c) return () => true;
      if (f.kind === "range") return i => { const v = c.v[i]; return !isNaN(v) && v >= f.lo && v <= f.hi; };
      if (f.kind === "text") { const q = f.value.toLowerCase(); return i => String(shown(c, i)).toLowerCase().includes(q); }
      return i => label(shown(c, i)) === f.value; });
    for (let i = 0; i < n; i++) { let ok = true; for (const t of tests) if (!t(i)) { ok = false; break; } if (ok) keep.push(i); }
    return keep;
  }
  function agg(values, how) {
    if (how === "count") return values.length;
    if (how === "distinct") return new Set(values.map(String)).size;
    const x = values.filter(v => typeof v === "number" && isFinite(v)); if (!x.length) return null;
    if (how === "sum") return x.reduce((s, v) => s + v, 0);
    if (how === "mean") return x.reduce((s, v) => s + v, 0) / x.length;
    if (how === "min") return Math.min(...x); if (how === "max") return Math.max(...x);
    const s = Float64Array.from(x).sort(), h = (s.length - 1) / 2; return (s[Math.floor(h)] + s[Math.ceil(h)]) / 2;
  }
  const yv = (card, i) => { const c = col(card.y); return !c ? 1 : c.kind === "num" || c.kind === "date" ? (isNaN(c.v[i]) ? null : c.v[i]) : c.v[i]; };
  const NICE = { sum: "Total", mean: "Average", median: "Median", min: "Lowest", max: "Highest", distinct: "Distinct" };
  const yTitle = card => (card.agg === "count" || !card.y ? "Rows" : `${NICE[card.agg] || AGG[card.agg]} ${card.y}`);
  const HUES = ["Blue", "Orange", "Aqua", "Yellow", "Pink", "Green", "Violet", "Red"];                    // the page's eight chart colours, in order (--s1 … --s8)
  const cssVar = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const UNITS = { auto: "Automatic", day: "Day", week: "Week", month: "Month", quarter: "Quarter", year: "Year" };
  /* dates grouped by a period that suits their span */
  function period(rows, c) {
    let lo = Infinity, hi = -Infinity; for (const i of rows) { const v = c.v[i]; if (!isNaN(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } }
    const days = (hi - lo) / 864e5; return days > 3 * 365 ? "year" : days > 120 ? "month" : days > 21 ? "week" : "day";
  }
  function bucket(ms, unit) {
    const d = new Date(ms); if (unit === "quarter") return Date.UTC(d.getUTCFullYear(), Math.floor(d.getUTCMonth() / 3) * 3, 1); if (unit === "year") return Date.UTC(d.getUTCFullYear(), 0, 1); if (unit === "month") return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1);
    if (unit === "week") { const t = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()); return t - ((d.getUTCDay() + 6) % 7) * 864e5; }
    return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
  }
  const asCategory = (card, X) => !isDate(X) && !(isNum(X) && card.type !== "bar" && card.type !== "pie" && card.type !== "table" && card.type !== "heat");
  /* one value per x (and series): in JavaScript over the rows */
  function groupJS(card, rows) {
    const X = col(card.x), C = card.color ? col(card.color) : null, unit = isDate(X) ? (UNITS[card.unit] && card.unit !== "auto" ? card.unit : period(rows, X)) : null, cat = asCategory(card, X);
    const g = new Map();
    for (const i of rows) {
      const x = isDate(X) ? (isNaN(X.v[i]) ? null : bucket(X.v[i], unit)) : !cat ? (isNaN(X.v[i]) ? null : X.v[i]) : label(shown(X, i));
      if (x === null) continue;
      const s = C ? label(shown(C, i)) : "", k2 = x + "\u0001" + s;
      let e = g.get(k2); if (!e) g.set(k2, e = { x, s, v: [] }); e.v.push(card.agg === "count" ? 1 : yv(card, i));
    }
    return { rows: [...g.values()].map(e => ({ x: e.x, s: e.s, value: agg(e.v, card.agg) })).filter(r => r.value !== null), unit };
  }
  /* categories: the biggest, the rest as "Other" */
  function topGroups(card, out, maxGroups) {
    const X = col(card.x);
    if (isDate(X) || (isNum(X) && (card.type === "line" || card.type === "area"))) return out;
    const tot = new Map(); out.forEach(r => tot.set(r.x, (tot.get(r.x) || 0) + Math.abs(r.value)));
    const top = [...tot.entries()].sort((a, b) => b[1] - a[1]).map(e => e[0]);
    if (+card.top > 0) { const keepSet = new Set(top.slice(0, +card.top)); return out.filter(r => keepSet.has(r.x)); }       // "Top 5" means those five, with no "Other" bar
    if (top.length > maxGroups && ["sum", "count"].includes(card.agg)) {
      const keepSet = new Set(top.slice(0, maxGroups - 1)), other = new Map();
      out = out.filter(r => { if (keepSet.has(r.x)) return true; other.set(r.s, (other.get(r.s) || 0) + r.value); return false; });
      other.forEach((v, s) => out.push({ x: "Other", s, value: v }));
    } else if (top.length > maxGroups) { const keepSet = new Set(top.slice(0, maxGroups)); out = out.filter(r => keepSet.has(r.x)); }
    return out;
  }
  const maxGroupsOf = card => (+card.top > 0 ? +card.top : card.type === "pie" ? 8 : card.type === "heat" ? 30 : card.type === "table" ? 50 : card.type === "map" ? 400 : card.type === "sankey" ? 400 : 25);

  /* ---------- the same numbers from DuckDB (sql.js): grouping in the database, not in the page ---------- */
  const fast = () => typeof SQL !== "undefined" && SQL.raw && typeof window !== "undefined" && window.STUDIO_DASH_SQL === 1;
  let cache = new Map(), cacheFor = null;
  const q = n => SQL.quote(n), lit = v => "'" + String(v).replace(/'/g, "''") + "'";
  const labelSQL = c => (isNum(c) ? `CASE WHEN ${q(c.name)} IS NULL THEN '(empty)' WHEN ${q(c.name)} = floor(${q(c.name)}) AND abs(${q(c.name)}) < 1e15 THEN CAST(CAST(${q(c.name)} AS BIGINT) AS VARCHAR) ELSE CAST(${q(c.name)} AS VARCHAR) END` : isDate(c) ? `coalesce(strftime(${q(c.name)}, '%Y-%m-%d'), '(empty)')` : `coalesce(nullif(CAST(${q(c.name)} AS VARCHAR), ''), '(empty)')`);
  function whereSQL(card) {
    const parts = filters.filter(f => f.from !== card.id).map(f => { const c = col(f.field); if (!c) return null;
      if (f.kind === "range") { const e = isDate(c) ? `epoch_ms(${q(c.name)})` : q(c.name), lo = isFinite(f.lo) ? `${e} >= ${f.lo}` : null, hi = isFinite(f.hi) ? `${e} <= ${f.hi}` : null; return [`${q(c.name)} IS NOT NULL`, lo, hi].filter(Boolean).join(" AND "); }
      if (f.kind === "text") return `lower(${labelSQL(c)}) LIKE ${lit("%" + f.value.toLowerCase().replace(/[%_]/g, "") + "%")}`;
      return `${labelSQL(c)} = ${lit(f.value)}`; }).filter(Boolean);
    return parts.length ? " WHERE " + parts.map(p2 => `(${p2})`).join(" AND ") : "";
  }
  async function sql(text, limit = 200000) {
    if (cacheFor !== T) { cache = new Map(); cacheFor = T; }
    if (!cache.has(text)) { cache.set(text, SQL.raw(text)); cache.get(text).catch(() => cache.delete(text)); }
    return cache.get(text);
  }
  const aggSQL = card => { const y = card.y && col(card.y); if (card.agg === "count" || !y) return "count(*)"; if (card.agg === "distinct") return `count(DISTINCT ${q(y.name)})`; const e = isDate(y) ? `epoch_ms(${q(y.name)})` : q(y.name); return `${{ sum: "sum", mean: "avg", min: "min", max: "max", median: "median" }[card.agg]}(CAST(${e} AS DOUBLE))`; };
  async function groupSQL(card) {
    const X = col(card.x), C = card.color ? col(card.color) : null, W = whereSQL(card), cat = asCategory(card, X);
    let unit = null;
    if (isDate(X)) { const [[lo, hi]] = await sql(`SELECT min(epoch_ms(${q(X.name)})) AS lo, max(epoch_ms(${q(X.name)})) AS hi FROM data${W}`); const days = (hi - lo) / 864e5; unit = days > 3 * 365 ? "year" : days > 120 ? "month" : days > 21 ? "week" : "day"; }
    const xe = isDate(X) ? `epoch_ms(date_trunc('${unit}', ${q(X.name)}))` : cat ? labelSQL(X) : `CAST(${q(X.name)} AS DOUBLE)`;
    const rows = await sql(`SELECT ${xe} AS x, ${C ? labelSQL(C) : "''"} AS s, ${aggSQL(card)} AS value FROM data${W}${W ? " AND " : " WHERE "}${cat ? "TRUE" : `${q(X.name)} IS NOT NULL`} GROUP BY 1, 2 HAVING ${aggSQL(card)} IS NOT NULL`);
    return { rows: rows.map(([x, s2, value]) => ({ x: typeof x === "bigint" ? Number(x) : x, s: s2, value: Number(value) })), unit };
  }
  /* everything a card draws from, by either road */
  async function dataFor(card) {
    if (fast()) {
      try {
        const W = whereSQL(card), out = { fast: true };
        out.n = Number((await sql(`SELECT count(*) AS n FROM data${W}`))[0][0]);
        if (card.type === "kpi") { const one = async w => { const v = (await sql(`SELECT ${aggSQL(card)} AS v FROM data${w}`))[0][0]; return v === null ? null : Number(v); }; out.kpi = await one(W); out.all = W ? await one("") : out.kpi; }
        else if (card.type === "hist") { const X = col(card.x); out.hist = (await sql(`SELECT CAST(${isDate(X) ? `epoch_ms(${q(X.name)})` : q(X.name)} AS DOUBLE) AS v FROM data${W}${W ? " AND " : " WHERE "}${q(X.name)} IS NOT NULL LIMIT 100000`, 100000)).map(r => r[0]); }
        else if (card.type === "scatter") { const X = col(card.x), Y = col(card.y), C = card.color ? col(card.color) : null;
          out.scatter = (await sql(`SELECT CAST(${isDate(X) ? `epoch_ms(${q(X.name)})` : q(X.name)} AS DOUBLE) AS x, CAST(${q(Y.name)} AS DOUBLE) AS y, ${C ? labelSQL(C) : "''"} AS s FROM data${W}${W ? " AND " : " WHERE "}${q(X.name)} IS NOT NULL AND ${q(Y.name)} IS NOT NULL USING SAMPLE reservoir(5000 ROWS) REPEATABLE (7)`, 5000)).map(([x, y, s2]) => ({ x, y, s: s2 })); }
        else if (card.type !== "count") { const g = await groupSQL(card); out.groups = topGroups(card, g.rows, maxGroupsOf(card)); out.unit = g.unit; }
        return out;
      } catch (e) { console.warn("Dashboard: DuckDB could not answer, so the page computed it", e); }
    }
    const rows = rowsFor(card), out = { n: rows.length };
    if (card.type === "kpi") { out.kpi = agg(rows.map(i => (card.agg === "count" ? 1 : yv(card, i))), card.agg); out.all = filters.length ? agg(Array.from({ length: T.n }, (_, i) => (card.agg === "count" ? 1 : yv(card, i))), card.agg) : out.kpi; }
    else if (card.type === "hist") { const X = col(card.x); out.hist = rows.map(i => X.v[i]).filter(v => !isNaN(v)).slice(0, 100000); }
    else if (card.type === "scatter") { const X = col(card.x), Y = col(card.y), C = card.color ? col(card.color) : null, step = Math.max(1, Math.ceil(rows.length / 5000)); out.scatter = [];
      for (let k = 0; k < rows.length; k += step) { const i = rows[k], x = X.v[i], y = Y.v[i]; if (!isNaN(x) && !isNaN(y)) out.scatter.push({ x, y, s: C ? label(shown(C, i)) : "" }); } }
    else if (card.type !== "count") { const g = groupJS(card, rows); out.groups = topGroups(card, g.rows, maxGroupsOf(card)); out.unit = g.unit; }
    return out;
  }
  const units = new Map();                                              // card id -> the period its dates are grouped by

  /* ---------- Vega-Lite specs ---------- */
  const fmtN = ",.4~r";
  function spec(card, D) {
    const X = col(card.x), Y = col(card.y), C = card.color ? col(card.color) : null, H = card.wide ? 300 : 240;
    const sel = filters.find(f => f.from === card.id), hi = sel ? { condition: { test: `datum.x === ${JSON.stringify(sel.value)}`, value: 1 }, value: 0.35 } : undefined;
    const color = C ? { field: "s", type: "nominal", title: card.color, legend: { orient: "top", ...(card.type === "line" ? {} : { symbolType: "square", symbolSize: 110, symbolStrokeWidth: 0 }) } } : undefined;
    const gap = { stroke: cssVar("--bg") || "#fff", strokeWidth: 1 };                                    // a hairline of the surface between touching fills
    const own = !C && +card.hue >= 1 && +card.hue <= 8 ? cssVar(`--s${+card.hue}`) : null, paint = m => (own ? { ...m, color: own } : m);       // one series: the colour the person picked
    const tu = u => (u === "year" ? "utcyear" : u === "quarter" ? "utcyearquarter" : u === "month" ? "utcyearmonth" : "utcyearmonthdate");
    const tip = [{ field: "x", title: card.x, ...(isDate(X) ? { type: "temporal", timeUnit: undefined } : {}) }, ...(C ? [{ field: "s", title: card.color }] : []), { field: "value", title: yTitle(card), format: fmtN, type: "quantitative" }];
    if (card.type === "hist") {
      return { data: { values: D.hist.map(v => ({ v })) }, height: H, mark: paint({ type: "bar", cornerRadiusEnd: 2 }), params: [{ name: "brush", select: { type: "interval", encodings: ["x"] } }], encoding: { x: { field: "v", bin: { maxbins: card.bins || 30 }, title: card.x }, y: { aggregate: "count", title: "Rows" }, tooltip: [{ field: "v", bin: { maxbins: card.bins || 30 }, title: card.x }, { aggregate: "count", title: "Rows" }] } };
    }
    if (card.type === "scatter") {
      return { data: { values: D.scatter }, height: H, mark: paint({ type: "point", filled: true, opacity: 0.6, size: 28 }), params: [{ name: "zoom", select: "interval", bind: "scales" }],
        encoding: { x: { field: "x", type: isDate(X) ? "temporal" : "quantitative", title: card.x, scale: { zero: false } }, y: { field: "y", type: "quantitative", title: card.y, scale: { zero: false } }, ...(color ? { color } : {}), tooltip: [{ field: "x", title: card.x, type: isDate(X) ? "temporal" : "quantitative", format: isDate(X) ? undefined : fmtN }, { field: "y", title: card.y, format: fmtN }, ...(C ? [{ field: "s", title: card.color }] : [])] } };
    }
    const g = D.groups.slice(), unit = D.unit;
    if (card.type === "area" && C && ["sum", "count"].includes(card.agg)) {             // a stacked area needs every series at every x
      const xs = [...new Set(g.map(r => r.x))], ss = [...new Set(g.map(r => r.s))], have = new Set(g.map(r => r.x + "\u0001" + r.s));
      for (const x of xs) for (const s2 of ss) if (!have.has(x + "\u0001" + s2)) g.push({ x, s: s2, value: 0 });
    }
    const vals = g.map(r => ({ x: isDate(X) ? new Date(r.x).toISOString().slice(0, 10) : r.x, s: r.s, value: r.value }));
    if (card.type === "pie") return { data: { values: vals }, height: H, mark: { type: "arc", innerRadius: H * 0.22, ...gap, strokeWidth: 2 }, encoding: { theta: { field: "value", type: "quantitative", stack: true }, color: { field: "x", type: "nominal", title: card.x, sort: { field: "value", order: "descending" }, legend: { orient: "right", direction: "vertical" } }, ...(hi ? { opacity: hi } : {}), tooltip: tip } };
    if (card.type === "heat") return { data: { values: vals }, height: Math.min(420, Math.max(160, new Set(vals.map(v => v.s)).size * 26)), mark: { type: "rect", cornerRadius: 2 }, encoding: { x: { field: "x", type: "nominal", title: card.x, sort: "ascending" }, y: { field: "s", type: "nominal", title: card.color }, color: { field: "value", type: "quantitative", title: yTitle(card), scale: { range: SEQ } }, ...(hi ? { opacity: hi } : {}), tooltip: tip } };
    if (card.type === "line" || card.type === "area") {
      const xt = isDate(X) ? "temporal" : "quantitative";
      return { data: { values: vals.sort((a, b) => (a.x < b.x ? -1 : 1)) }, height: H, mark: paint(card.type === "area" ? (C ? { type: "area", opacity: 0.9, ...gap } : { type: "area", line: true, opacity: 0.35 }) : { type: "line", point: vals.length < 60, strokeWidth: 2 }),
        encoding: { x: { field: "x", type: xt, title: unit ? `${card.x} (by ${unit})` : card.x, ...(["year", "quarter", "month"].includes(unit) ? { timeUnit: tu(unit) } : {}) }, y: { field: "value", type: "quantitative", title: yTitle(card), ...(card.type === "area" && C ? { stack: card.stack === "percent" ? "normalize" : true, ...(card.stack === "percent" ? { axis: { format: "%" }, title: "Share of " + yTitle(card).toLowerCase() } : {}) } : {}) }, ...(color ? { color } : {}), tooltip: tip.map(t => (t.field === "x" && isDate(X) ? { ...t, type: "temporal", timeUnit: tu(unit) } : t)) } };
    }
    // bar: horizontal for many or long labels
    const horiz = card.horizontal !== false && !isDate(X) && (new Set(vals.map(v => v.x)).size > 6 || vals.some(v => String(v.x).length > 9));
    const order = card.sort === "label" || isDate(X) || isNum(X) ? "ascending" : { field: "value", op: "sum", order: card.sort === "asc" ? "ascending" : "descending" };
    const cat = { field: "x", type: isDate(X) ? "ordinal" : "nominal", title: isDate(X) && unit ? `${card.x} (by ${unit})` : card.x, sort: order, axis: { labelLimit: 160, labelAngle: horiz || new Set(vals.map(v => v.x)).size <= 12 ? 0 : -40, ...(isDate(X) && ["year", "quarter", "month"].includes(unit) ? { labelExpr: unit === "year" ? "utcFormat(toDate(datum.value), '%Y')" : unit === "quarter" ? "utcFormat(toDate(datum.value), 'Q%q %Y')" : "utcFormat(toDate(datum.value), '%b %Y')" } : {}) } };
    const mode = C ? card.stack || "stack" : null, pct = mode === "percent";
    const valEnc = { field: "value", type: "quantitative", title: pct ? "Share of " + yTitle(card).toLowerCase() : yTitle(card), ...(C ? { stack: mode === "group" ? null : pct ? "normalize" : true } : {}), ...(pct ? { axis: { format: "%" } } : {}) };
    const off = mode === "group" ? { [horiz ? "yOffset" : "xOffset"]: { field: "s", type: "nominal" } } : {};
    const n = new Set(vals.map(v => v.x)).size, k = mode === "group" ? new Set(vals.map(v => v.s)).size : 1;
    const enc = { [horiz ? "y" : "x"]: cat, [horiz ? "x" : "y"]: valEnc, ...off, ...(color ? { color } : {}), ...(hi ? { opacity: hi } : {}), tooltip: tip };
    const bar = { mark: paint({ type: "bar", cornerRadiusEnd: mode === "stack" || pct ? 0 : 3, ...(C ? gap : {}) }), encoding: enc };
    const labels = card.labels && !C ? [{ mark: { type: "text", ...(horiz ? { align: "left", dx: 5 } : { baseline: "bottom", dy: -4 }), fontSize: 11.5, fontWeight: 600, color: cssVar("--ink") }, encoding: { [horiz ? "y" : "x"]: cat, [horiz ? "x" : "y"]: { field: "value", type: "quantitative" }, text: { field: "value", type: "quantitative", format: fmtN } } }] : [];
    return { data: { values: vals }, height: horiz ? { step: Math.max(22, 12 * k + 8), ...(k > 1 ? { for: "position" } : {}) } : H, ...(labels.length ? { layer: [bar, ...labels], ...(horiz ? { padding: { top: 6, right: 40, bottom: 4, left: 2 } } : {}) } : bar) };
  }
  const SEQ = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"];                      // one hue, light to dark: magnitude (heat maps)


  /* ---------- maps: country or US-state names and codes matched to shapes (vendor/geo: world-atlas, us-atlas, ISO codes) ---------- */
  let geo = null;
  const loadGeo = () => geo || (geo = Promise.all(["places.json", "countries-110m.json", "states-10m.json"].map(f => fetch(new URL("vendor/geo/" + f, document.baseURI)).then(r => { if (!r.ok) throw new Error("map shapes"); return r.json(); })))
    .then(([places, world, states]) => ({ places, world, states })).catch(e => { geo = null; throw e; }));
  const placeKey = v => String(v == null ? "" : v).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  function matchPlaces(G, vals) {
    const tryOn = table => { const hit = [], miss = []; for (const r of vals) { const id = table[placeKey(r.x)]; if (id) hit.push({ id, label: String(r.x), value: r.value }); else miss.push(String(r.x)); } return { hit, miss }; };
    const c = tryOn(G.places.countries), s = tryOn(G.places.states);
    return s.hit.length > c.hit.length ? { level: "states", ...s } : { level: "countries", ...c };
  }
  async function mapSpec(card, D, w) {
    const G = await loadGeo(), vals = D.groups.filter(r => r.x !== "Other").map(r => ({ x: r.x, value: r.value })), m = matchPlaces(G, vals);
    const sum = new Map(); m.hit.forEach(h => { const e = sum.get(h.id); if (e) { e.value += h.value; e.label += ", " + h.label; } else sum.set(h.id, { ...h }); });
    const topo = m.level === "states" ? G.states : G.world, feature = m.level === "states" ? "states" : "countries";
    const H = Math.round(Math.max(220, Math.min(460, w * (m.level === "states" ? 0.62 : 0.52))));
    const spec = { height: H, projection: { type: m.level === "states" ? "albersUsa" : "equalEarth" }, layer: [
      { data: { values: topo, format: { type: "topojson", feature } }, mark: { type: "geoshape", fill: cssVar("--wash") || "#eee", stroke: cssVar("--bg") || "#fff", strokeWidth: 0.5 } },
      { data: { values: topo, format: { type: "topojson", feature } }, transform: [{ lookup: "id", from: { data: { values: [...sum.values()] }, key: "id", fields: ["value", "label"] } }, { filter: "isValid(datum.value)" }],
        mark: { type: "geoshape", stroke: cssVar("--bg") || "#fff", strokeWidth: 0.5 },
        encoding: { color: { field: "value", type: "quantitative", title: yTitle(card), scale: { range: SEQ, zero: ["sum", "count", "distinct"].includes(card.agg) && vals.every(v => v.value >= 0) }, legend: { orient: "bottom", direction: "horizontal", gradientLength: Math.min(260, w * 0.5) } },
          tooltip: [{ field: "properties.name", title: m.level === "states" ? "State" : "Country" }, { field: "value", title: yTitle(card), format: fmtN }] } }] };
    return { spec, miss: m.miss, matched: m.hit.length, level: m.level };
  }
  /* ---------- flows: a two-column Sankey diagram drawn in SVG ---------- */
  function sankey(card, D, host, w) {
    const flows = D.groups.filter(r => r.value > 0 && r.s !== "");
    if (!flows.length) { host.append(el("p", "hint", card.color ? "No flows to draw: the values must be above zero." : "Choose a To column for the flows.")); return; }
    const L = new Map(), R = new Map(); flows.forEach(f => { L.set(f.x, (L.get(f.x) || 0) + f.value); R.set(f.s, (R.get(f.s) || 0) + f.value); });
    const left = [...L].sort((a, b) => b[1] - a[1]), right = [...R].sort((a, b) => b[1] - a[1]), total = flows.reduce((t, f) => t + f.value, 0);
    const H = Math.max(220, Math.min(560, 26 * Math.max(left.length, right.length) + 40)), gap = 6, nodeW = 12, padL = Math.min(170, w * 0.28), padR = Math.min(170, w * 0.28);
    const k = (H - gap * (Math.max(left.length, right.length) - 1) - 8) / total, x0 = padL, x1 = w - padR - nodeW;
    const place = list => { let y = 4; const m = new Map(); list.forEach(([n, v]) => { m.set(n, { y, h: Math.max(1, v * k), v, used: 0 }); y += Math.max(1, v * k) + gap; }); return m; };
    const A = place(left), B = place(right), ns = "http://www.w3.org/2000/svg", svg = svgEl("svg", { viewBox: `0 0 ${w} ${H}`, width: w, height: H, class: "db-sankey", role: "img" });
    const series = i => cssVar(`--s${(i % 8) + 1}`) || "#2a78d6", colorOf = new Map(left.map(([n], i) => [n, series(i)]));
    flows.sort((a, b) => left.findIndex(l => l[0] === a.x) - left.findIndex(l => l[0] === b.x) || right.findIndex(r => r[0] === a.s) - right.findIndex(r => r[0] === b.s));
    for (const f of flows) {
      const a = A.get(f.x), b = B.get(f.s), h = Math.max(0.8, f.value * k), ya = a.y + a.used + h / 2, yb = b.y + b.used + h / 2; a.used += h; b.used += h;
      const xm = (x0 + nodeW + x1) / 2, path = svgEl("path", { d: `M${x0 + nodeW},${ya} C${xm},${ya} ${xm},${yb} ${x1},${yb}`, fill: "none", stroke: colorOf.get(f.x), "stroke-width": h, "stroke-opacity": 0.38, class: "db-flow" });
      const t = document.createElementNS(ns, "title"); t.textContent = `${f.x} → ${f.s}: ${fmt(f.value)} (${(100 * f.value / total).toFixed(1)}%)`; path.append(t);
      path.onmouseenter = () => path.setAttribute("stroke-opacity", "0.7"); path.onmouseleave = () => path.setAttribute("stroke-opacity", "0.38");
      path.onclick = () => crossFilter(card, card.x, String(f.x), card.color, String(f.s)); svg.append(path);
    }
    const node = (m, x, right2) => m.forEach((o, n) => {
      svg.append(svgEl("rect", { x, y: o.y, width: nodeW, height: o.h, rx: 2, fill: right2 ? cssVar("--ink2") || "#555" : colorOf.get(n) }));
      const t = svgEl("text", { x: right2 ? x + nodeW + 6 : x - 6, y: o.y + o.h / 2, "text-anchor": right2 ? "start" : "end", "dominant-baseline": "middle", "font-size": 12, fill: cssVar("--ink") || "#111", "font-family": cssVar("--body") || "sans-serif" });
      t.textContent = `${String(n).length > 24 ? String(n).slice(0, 23) + "…" : n}  ${fmt(o.v)}`; if (right2) t.textContent = `${fmt(o.v)}  ${String(n).length > 24 ? String(n).slice(0, 23) + "…" : n}`; svg.append(t);
    });
    node(A, x0, false); node(B, x1, true);
    svg.setAttribute("aria-label", `${card.x} to ${card.color}: ${flows.length} flows`); host.append(svg);
  }

  /* ---------- cards ---------- */
  const fmt = v => (typeof v !== "number" ? String(v) : Math.abs(v) >= 1e6 ? (v / 1e6).toLocaleString("en-US", { maximumFractionDigits: 2 }) + "M" : Math.abs(v) >= 1e4 ? Math.round(v).toLocaleString("en-US") : v.toLocaleString("en-US", { maximumFractionDigits: 3 }));
  async function drawCard(card, host) {
    const D = await dataFor(card); host.replaceChildren(); views.delete(card.id); if (D.unit) units.set(card.id, D.unit);
    if (card.type === "kpi") {
      const v = D.kpi, all = D.all;
      const big = el("div", "db-kpi", v === null ? "—" : fmt(v)); host.append(big);
      host.append(el("div", "db-kpisub", filters.length && all !== null && v !== null && card.agg !== "mean" && card.agg !== "median" ? `${all ? Math.round(100 * v / all) : 0}% of all ${fmt(all)}` : card.agg === "count" && !card.y ? (filters.length ? `of ${T.n.toLocaleString("en-US")} in the table` : "in this table") : `across ${D.n.toLocaleString("en-US")} rows`));
      return;
    }
    if (card.type === "table") {
      const g = D.groups.slice(), t = el("table", "db-table"), hr = t.createTHead().insertRow();
      hr.append(el("th", "", card.x), el("th", "num", yTitle(card)), el("th", "num", "Share"));
      const tot = g.reduce((s, r) => s + Math.abs(r.value), 0), b = t.createTBody();
      g.sort((a, b2) => b2.value - a.value).forEach(r => { const tr = b.insertRow(); const x = isDate(col(card.x)) ? new Date(r.x).toISOString().slice(0, 10) : String(r.x); const th = el("td", "db-click", x); th.onclick = () => crossFilter(card, card.x, x); tr.append(th, el("td", "num", fmt(r.value)), el("td", "num", tot ? (100 * Math.abs(r.value) / tot).toFixed(1) + "%" : "")); });
      const wrap = el("div", "db-tablewrap"); wrap.append(t); host.append(wrap); return;
    }
    if (!D.n) { host.append(el("p", "hint", "No rows match the filters.")); return; }
    if (card.type === "sankey") { sankey(card, D, host, Math.max(300, host.clientWidth || 480)); return; }
    let s, note = null;
    if (card.type === "map") {
      const m = await mapSpec(card, D, Math.max(240, host.clientWidth || 480)); s = m.spec;
      if (!m.matched) { host.append(el("p", "hint", `None of the values in ${card.x} are country or US-state names or codes, so there is nothing to place on a map.`)); return; }
      if (m.miss.length) note = `${m.miss.length} value${m.miss.length === 1 ? "" : "s"} could not be placed: ${m.miss.slice(0, 6).join(", ")}${m.miss.length > 6 ? "…" : ""}`;
    }
    const lib = await VL.load(), w = Math.max(240, host.clientWidth || 480); s = s || spec(card, D);
    const full = { $schema: "https://vega.github.io/schema/vega-lite/v6.json", width: card.type === "pie" ? Math.min(w - 120, 280) : w, autosize: { type: "fit-x", contains: "padding" }, config: VL.theme(), ...s };
    if (card.type === "pie") { full.width = Math.min(w, 420); full.autosize = { type: "fit", contains: "padding" }; }
    const r = await lib.embed(host, full, { actions: false, renderer: "svg", tooltip: { theme: "custom" }, mode: "vega-lite" });
    views.set(card.id, { view: r.view, spec: full });
    if (note) host.append(el("p", "hint db-mapnote", note));
    if (card.type === "map") r.view.addEventListener("click", (e, item) => { const d = item && item.datum; if (d && d.label) crossFilter(card, card.x, d.label.split(", ")[0]); });
    if (["bar", "pie", "heat", "line", "area"].includes(card.type)) r.view.addEventListener("click", (e, item) => {
      if (!item || !item.datum) return; const d = item.datum;
      if (card.type === "heat" && d.s !== undefined) return crossFilter(card, card.x, String(d.x), card.color, d.s);
      if (d.x !== undefined) crossFilter(card, card.x, isDate(col(card.x)) && typeof d.x === "number" ? new Date(d.x).toISOString().slice(0, 10) : String(d.x));
    });
    if (card.type === "hist") {                                           // drag across the bars to keep only that range, everywhere
      let range = null; r.view.addSignalListener("brush", (name, v) => { const a = v && Object.values(v)[0]; range = a && a.length === 2 ? [Math.min(...a), Math.max(...a)] : null; });
      host.onpointerup = () => setTimeout(() => { const had = filters.some(f => f.from === card.id); if (!range && !had) return; filters = filters.filter(f => f.from !== card.id);
        if (range) filters.push({ field: card.x, kind: "range", lo: range[0], hi: range[1], value: isDate(col(card.x)) ? `${new Date(range[0]).toISOString().slice(0, 10)} to ${new Date(range[1]).toISOString().slice(0, 10)}` : `${fmt(range[0])} to ${fmt(range[1])}`, from: card.id }); save(); render(); }, 30);
    }
    host.querySelector("svg")?.setAttribute("aria-label", card.title || defaultTitle(card));
  }
  function crossFilter(card, field, value, field2, value2) {
    const c = col(field);
    if (isDate(c)) { const unit = units.get(card.id) || period(rowsFor(card), c), t = Date.parse(value), lo = t, hi = unit === "year" ? Date.UTC(new Date(t).getUTCFullYear() + 1, 0, 1) - 1 : unit === "month" ? Date.UTC(new Date(t).getUTCFullYear(), new Date(t).getUTCMonth() + 1, 1) - 1 : unit === "week" ? t + 7 * 864e5 - 1 : t + 864e5 - 1; setFilter({ field, kind: "range", lo, hi, value: `${value}${unit !== "day" ? ` (${unit})` : ""}`, from: card.id }); }
    else if (isNum(c) && card.type !== "bar" && card.type !== "pie" && card.type !== "table") return;
    else { const was = filters.find(f => f.from === card.id && f.field === field && f.value === value); if (was) { filters = filters.filter(f => f !== was); } else setFilter({ field, kind: "eq", value, from: card.id }, true); }
    if (field2) setFilter({ field: field2, kind: "eq", value: value2, from: card.id + ":2" });
    save(); render();
  }
  function setFilter(f, replaceSame) { filters = filters.filter(x => !(x.field === f.field && (replaceSame ? x.from === f.from : true))); filters.push(f); }
  const defaultTitle = c => (c.type === "kpi" ? yTitle(c) : c.type === "hist" ? `How ${c.x} is spread` : c.type === "scatter" ? `${c.y} against ${c.x}` : `${yTitle(c)} by ${c.unit && c.unit !== "auto" && dateX(c) ? c.unit : c.x}${c.color && c.type !== "heat" ? " and " + c.color : c.color ? " and " + c.color : ""}${c.top ? `, top ${c.top}` : ""}`);
  const dateX = c => { const X = c.x && col(c.x); return !!X && isDate(X); };

  /* ---------- the page ---------- */
  let grid, bar, chipsBox;
  function render() {
    if (!grid) return;
    drawFilters();
    grid.replaceChildren(); views.clear();
    if (!cards.length) { const e = el("div", "db-empty"); e.append(el("p", "", "No charts yet."), el("p", "hint", "Choose + Chart to build one, or Suggest to draft a dashboard from your columns.")); grid.append(e); return; }
    const kpis = el("div", "db-kpis"); if (cards.some(c => c.type === "kpi")) grid.append(kpis);
    cards.forEach((card, k) => {
      const box = el("div", "db-card" + (card.wide ? " wide" : "") + (card.type === "kpi" ? " kpi" : "")); box.dataset.id = card.id; box.setAttribute("role", "region"); box.setAttribute("aria-label", card.title || defaultTitle(card));
      const head = el("header", "db-head"); head.append(el("h4", "", card.title || defaultTitle(card)));
      const tools = el("div", "db-tools");
      const b = (t, title, fn) => { const x = el("button", "", t); x.type = "button"; x.title = title; x.setAttribute("aria-label", title); x.onclick = fn; tools.append(x); };
      b("←", "Move earlier", () => { if (k) { [cards[k - 1], cards[k]] = [cards[k], cards[k - 1]]; save(); render(); } });
      b("→", "Move later", () => { if (k < cards.length - 1) { [cards[k + 1], cards[k]] = [cards[k], cards[k + 1]]; save(); render(); } });
      if (card.type !== "kpi") b(card.wide ? "▭" : "▬", card.wide ? "Make narrow" : "Make wide", () => { card.wide = !card.wide; save(); render(); });
      b("✎", "Edit", () => openBuilder(card)); b("⤓", "Download as PNG", () => cardPNG(card));
      b("×", "Remove", () => { cards = cards.filter(c => c !== card); filters = filters.filter(f => f.from !== card.id); save(); render(); });
      head.append(tools); box.append(head);
      const host = el("div", "db-body"); box.append(host); (card.type === "kpi" ? kpis : grid).append(box);
      requestAnimationFrame(() => drawCard(card, host).catch(e => { host.replaceChildren(el("p", "hint", "This chart could not be drawn: " + (e.message || e))); }));
    });
  }
  function drawFilters() {
    chipsBox.replaceChildren();
    filters.forEach(f => { const c = el("button", "db-chip"); c.type = "button"; c.title = "Remove this filter"; c.append(el("b", "", f.field + ": "), document.createTextNode(f.kind === "text" ? `contains "${f.value}"` : f.value), el("span", "", " ×")); c.onclick = () => { filters = filters.filter(x => x !== f); save(); render(); }; chipsBox.append(c); });
    if (filters.length > 1) { const x = el("button", "linkish", "Clear all"); x.type = "button"; x.onclick = () => { filters = []; save(); render(); }; chipsBox.append(x); }
    const note = $("#db-count"), show = n => { note.textContent = `${n.toLocaleString("en-US")} of ${T.n.toLocaleString("en-US")} rows${fast() ? " · fast mode (DuckDB)" : ""}`; };
    if (!filters.length) show(T.n); else dataFor({ id: "∅", type: "count" }).then(D => show(D.n)).catch(() => show(rowsFor({ id: "∅" }).length));
  }
  function addFilterBox() {
    const f = $("#db-ffield"), v = $("#db-fval");
    f.replaceChildren(new Option("Filter a column…", ""), ...T.cols.map(c => new Option(c.name, c.name)));
    f.onchange = () => {
      const c = col(f.value); v.replaceChildren(); v.hidden = !c; if (!c) return;
      if (isCat(c)) { const counts = new Map(); for (let i = 0; i < T.n; i++) { const s = label(shown(c, i)); counts.set(s, (counts.get(s) || 0) + 1); if (counts.size > 400) break; } v.append(new Option("Choose a value", ""), ...[...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 300).map(([s, n]) => new Option(`${s} (${n.toLocaleString("en-US")})`, s))); }
      else { const p = c.p || {}; v.append(new Option("Choose a range", ""), ...[["below median", -Infinity, p.median], ["above median", p.median, Infinity], ["lowest quarter", -Infinity, p.q1], ["highest quarter", p.q3, Infinity]].filter(r => r[1] !== undefined && r[2] !== undefined).map(([t, lo, hi]) => { const o = new Option(t, JSON.stringify([lo, hi])); return o; })); }
    };
    v.onchange = () => { const c = col(f.value); if (!c || !v.value) return; if (isCat(c)) setFilter({ field: c.name, kind: "eq", value: v.value, from: "box" }); else { const [lo, hi] = JSON.parse(v.value.replace(/null/g, "null")); setFilter({ field: c.name, kind: "range", lo: lo === null ? -Infinity : lo, hi: hi === null ? Infinity : hi, value: v.options[v.selectedIndex].text, from: "box:" + c.name }); } f.value = ""; v.hidden = true; save(); render(); };
  }

  /* ---------- the chart builder ---------- */
  function openBuilder(card) {
    editing = card || null;
    const d = $("#db-builder"), form = $("#db-form"), c = card ? { ...card } : guess();
    const t = $("#db-type"), x = $("#db-x"), y = $("#db-y"), a = $("#db-agg"), s = $("#db-color"), ti = $("#db-title");
    t.replaceChildren(...Object.entries(TYPES).map(([k, v]) => new Option(v, k)));
    const opts = (sel, filter, none) => { sel.replaceChildren(...(none ? [new Option(none, "")] : []), ...T.cols.filter(filter).map(cc => new Option(cc.name, cc.name))); };
    a.replaceChildren(...Object.entries(AGG).map(([k, v]) => new Option(v, k)));
    const sync = () => {
      const ty = t.value;
      opts(x, ty === "scatter" || ty === "hist" ? cc => isNum(cc) || isDate(cc) : ty === "line" || ty === "area" ? cc => isDate(cc) || isNum(cc) || isCat(cc) : () => true);
      opts(y, ty === "scatter" ? isNum : () => true, ty === "scatter" ? null : "(rows)");
      opts(s, cc => isCat(cc) && (!cc.p || cc.p.unique === undefined || cc.p.unique <= 40), ty === "heat" ? null : "(none)");
      $("#db-xl").hidden = ty === "kpi"; $("#db-yl").hidden = ty === "hist"; $("#db-al").hidden = ty === "scatter" || ty === "hist"; $("#db-cl").hidden = ty === "kpi" || ty === "hist" || ty === "table";
      if (ty === "map" || ty === "sankey") opts(x, isCat);
      if (ty === "sankey") opts(s, cc => isCat(cc) && (!cc.p || cc.p.unique === undefined || cc.p.unique <= 40), null);
      if (ty === "map") $("#db-cl").hidden = true;
      $("#db-xl span").textContent = ty === "pie" ? "Slices" : ty === "heat" ? "Columns" : ty === "map" ? "Places (countries or US states)" : ty === "sankey" ? "From" : "X axis"; $("#db-cl span").textContent = ty === "heat" ? "Rows" : ty === "sankey" ? "To" : "Colour / series";
    };
    const so = $("#db-sort"), tp = $("#db-top"), un = $("#db-unit"), sk = $("#db-stack"), hu = $("#db-hue"), sz = $("#db-size"), lb = $("#db-labels");
    un.replaceChildren(...Object.entries(UNITS).map(([k, v]) => new Option(v, k))); hu.replaceChildren(...HUES.map((h, i) => new Option(h, String(i + 1))));
    const more = () => { const ty = t.value, grouped = ["bar", "pie", "table", "heat"].includes(ty), X = col(x.value), series = !!s.value && ty !== "heat";
      $("#db-sl").hidden = ty !== "bar" || (X && (isDate(X) || isNum(X))); $("#db-tl").hidden = !grouped || (X && isDate(X)); $("#db-ul").hidden = !(X && isDate(X)) || ty === "scatter" || ty === "hist" || ty === "kpi";
      $("#db-kl").hidden = !(series && (ty === "bar" || ty === "area")); $("#db-hl").hidden = series || ["pie", "heat", "kpi", "table"].includes(ty); $("#db-ll").hidden = ty !== "bar" || series;
      [...sk.options].forEach(o => { o.hidden = ty === "area" && o.value === "group"; }); };
    t.value = c.type; sync(); x.value = c.x || x.options[0]?.value || ""; y.value = c.y || ""; a.value = c.agg || "sum"; s.value = c.color || ""; ti.value = c.title || "";
    so.value = c.sort || "desc"; tp.value = String(c.top || 0); un.value = c.unit || "auto"; sk.value = c.stack || "stack"; hu.value = String(c.hue || 1); sz.value = c.wide ? "wide" : ""; lb.checked = !!c.labels; $("#db-more").open = !!(c.sort || c.top || c.unit || c.stack || c.hue || c.labels); more();
    [so, tp, un, sk, hu, sz, lb].forEach(e2 => { e2.onchange = () => preview(); });
    t.onchange = () => { const keep = { x: x.value, y: y.value, s: s.value }; sync(); if ([...x.options].some(o => o.value === keep.x)) x.value = keep.x; if ([...y.options].some(o => o.value === keep.y)) y.value = keep.y; if ([...s.options].some(o => o.value === keep.s)) s.value = keep.s; more(); preview(); };
    [x, y, a, s].forEach(el2 => { el2.onchange = () => { more(); preview(); }; }); ti.oninput = preview;
    function read() {
      const ty = t.value, yy = y.value, cy = col(yy);
      let ag = a.value; if (!yy) ag = "count"; else if (cy && !isNum(cy) && !["count", "distinct"].includes(ag)) ag = "count";
      return { id: editing ? editing.id : "c" + ++seq, type: ty, x: ty === "kpi" ? null : x.value, y: ty === "hist" ? null : yy || null, agg: ty === "scatter" || ty === "hist" ? null : ag, color: ty === "kpi" || ty === "hist" || ty === "table" || ty === "map" ? null : s.value || null, title: ti.value.trim(), wide: sz.value === "wide" || (!editing && !sz.dataset.touched && (ty === "line" || ty === "area")),
        ...(so.value !== "desc" ? { sort: so.value } : {}), ...(+tp.value ? { top: +tp.value } : {}), ...(un.value !== "auto" ? { unit: un.value } : {}), ...(sk.value !== "stack" ? { stack: sk.value } : {}), ...(+hu.value > 1 ? { hue: +hu.value } : {}), ...(lb.checked ? { labels: true } : {}) };
    }
    function preview() { const p = read(); if (!editing) seq--; ti.placeholder = defaultTitle(p); const host = $("#db-preview"); drawCard({ ...p, id: "preview" }, host).catch(e => host.replaceChildren(el("p", "hint", e.message))); }
    sz.dataset.touched = ""; sz.addEventListener("change", () => { sz.dataset.touched = "1"; });
    form.onsubmit = e => { e.preventDefault(); const p = read(); if (editing) { ["sort", "top", "unit", "stack", "hue", "labels"].forEach(k2 => delete editing[k2]); Object.assign(editing, p); } else cards.push(p); save(); d.close(); render(); };
    $("#db-cancel").onclick = () => d.close();
    $("#db-btitle").textContent = card ? "Edit chart" : "New chart";
    d.showModal(); preview();
  }
  function guess() {
    const cat = T.cols.find(c => isCat(c) && c.p && c.p.unique > 1 && c.p.unique <= 30) || T.cols.find(isCat), num = T.cols.find(c => isNum(c) && !/(^|_)(id|code|zip|year)$/i.test(c.name)) || T.cols.find(isNum);
    return { type: "bar", x: (cat || T.cols[0]).name, y: num ? num.name : null, agg: num ? "sum" : "count", color: null };
  }
  function suggest() {
    const nums = T.cols.filter(c => isNum(c) && !c.p.idLike && !/(^|_)(id|code|zip|lat|lon|latitude|longitude)$/i.test(c.name) && c.p && c.p.unique > 2);
    const cats = T.cols.filter(c => isCat(c) && c.p && c.p.unique > 1 && c.p.unique <= 40).sort((a, b) => a.p.unique - b.p.unique);
    const date = T.cols.find(isDate), order = [/revenue|sales|turnover/i, /amount|total|profit|income|spend|expens|gdp/i, /value|cost|price|pay|salary|wage/i, /count|qty|quantity|units|volume|cases|population/i],
      measure = order.map(re => nums.find(c => re.test(c.name))).find(Boolean) || nums[0];
    const out = [], add = c => out.push({ id: "c" + ++seq, title: "", wide: false, color: null, ...c });
    add({ type: "kpi", y: null, agg: "count" });
    if (measure) { add({ type: "kpi", y: measure.name, agg: "sum" }); add({ type: "kpi", y: measure.name, agg: "mean" }); }
    if (date && measure) add({ type: cats[0] && cats[0].p.unique <= 6 ? "area" : "line", x: date.name, y: measure.name, agg: "sum", color: cats[0] && cats[0].p.unique <= 6 ? cats[0].name : null, wide: true });
    if (cats[0]) add({ type: "bar", x: cats[0].name, y: measure ? measure.name : null, agg: measure ? "sum" : "count" });
    if (cats[1]) add({ type: cats[1].p.unique <= 8 ? "pie" : "bar", x: cats[1].name, y: measure ? measure.name : null, agg: measure ? "sum" : "count" });
    if (measure) add({ type: "hist", x: measure.name });
    if (nums.length > 1) add({ type: "scatter", x: nums.find(c => c !== measure).name, y: measure.name, color: cats[0] && cats[0].p.unique <= 8 ? cats[0].name : null });
    const where = T.cols.find(c => isCat(c) && c.p && c.p.unique >= 3 && /(^|_|\b)(country|countries|nation|state|iso3?|country_code)(\b|_|$)/i.test(c.name));
    if (where) add({ type: "map", x: where.name, y: measure ? measure.name : null, agg: measure ? "sum" : "count", wide: true });
    if (cats.length > 1 && measure) add({ type: "heat", x: cats[0].name, color: cats[1].name, y: measure.name, agg: "sum", wide: true });
    if (cats[0]) add({ type: "table", x: cats[0].name, y: measure ? measure.name : null, agg: measure ? "sum" : "count" });
    return out;
  }

  /* ---------- leaving: PNG and HTML ---------- */
  async function cardPNG(card) {
    const v = views.get(card.id); if (!v) return;
    const url = await v.view.toImageURL("png", 2); const a = el("a"); a.href = url; a.download = `${(card.title || defaultTitle(card)).replace(/[^\w -]+/g, "").slice(0, 60)}.png`; a.click();
  }
  async function dashPNG() {
    const boxes = [...grid.querySelectorAll(".db-card")]; if (!boxes.length) return;
    const top = grid.getBoundingClientRect(), scale = 2, W = grid.clientWidth, Hh = grid.scrollHeight, cv = el("canvas");
    cv.width = W * scale; cv.height = (Hh + 60) * scale; const g = cv.getContext("2d"); g.scale(scale, scale);
    const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
    g.fillStyle = css("--bg") || "#fff"; g.fillRect(0, 0, W, Hh + 60);
    g.fillStyle = css("--ink") || "#111"; g.font = `600 18px ${css("--body") || "sans-serif"}`; g.fillText(`${T.name}${filters.length ? " · " + filters.map(f => `${f.field}: ${f.value}`).join(", ") : ""}`, 4, 26);
    for (const b of boxes) {
      const r = b.getBoundingClientRect(), x = r.left - top.left, y = r.top - top.top + 44, card = cards.find(c => c.id === b.dataset.id);
      g.strokeStyle = css("--line") || "#ddd"; g.lineWidth = 1; g.strokeRect(x + .5, y + .5, r.width - 1, r.height - 1);
      g.fillStyle = css("--ink2") || "#333"; g.font = `600 13px ${css("--body") || "sans-serif"}`; g.fillText(card.title || defaultTitle(card), x + 14, y + 24);
      const v = views.get(card.id);
      if (v) { const c2 = await v.view.toCanvas(scale); const body = b.querySelector(".db-body").getBoundingClientRect(); g.drawImage(c2, body.left - top.left, body.top - top.top + 44, c2.width / scale, c2.height / scale); }
      else if (b.querySelector("svg.db-sankey")) { const sv = b.querySelector("svg.db-sankey"), box = sv.getBoundingClientRect(), im = new Image(), url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(sv)], { type: "image/svg+xml" }));
        await new Promise(ok => { im.onload = ok; im.onerror = ok; im.src = url; }); try { g.drawImage(im, box.left - top.left, box.top - top.top + 44, box.width, box.height); } catch (e) { /* drawn without it */ } URL.revokeObjectURL(url); }
      else { const k = b.querySelector(".db-kpi"); if (k) { g.fillStyle = css("--ink") || "#111"; g.font = `700 34px ${css("--body") || "sans-serif"}`; g.fillText(k.textContent, x + 14, y + 72); g.font = `13px ${css("--body") || "sans-serif"}`; g.fillStyle = css("--ink3") || "#666"; g.fillText(b.querySelector(".db-kpisub").textContent, x + 14, y + 96); }
        const tb = b.querySelector(".db-table"); if (tb) { g.font = `13px ${css("--body") || "sans-serif"}`; g.fillStyle = css("--ink") || "#111"; [...tb.rows].slice(0, Math.floor((r.height - 50) / 20)).forEach((row, i) => { [...row.cells].forEach((cell, j) => { g.fillText(cell.textContent.slice(0, 28), x + 14 + j * ((r.width - 28) / 3), y + 52 + i * 20); }); }); } }
    }
    const a = el("a"); a.href = cv.toDataURL("image/png"); a.download = `${T.name.replace(/\.[^.]+$/, "")}-dashboard.png`; a.click();
  }
  function dashHTML() {
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
    const parts = cards.map(card => {
      const b = grid.querySelector(`.db-card[data-id="${card.id}"]`), v = views.get(card.id), title = esc(card.title || defaultTitle(card));
      if (v) return { html: `<section class="card${card.wide ? " wide" : ""}"><h2>${title}</h2><div class="vl" id="v${card.id}"></div></section>`, spec: { id: "v" + card.id, spec: { ...v.spec, width: "container", autosize: { type: "fit", contains: "padding" } } } };
      return { html: `<section class="card${card.wide ? " wide" : ""}${card.type === "kpi" ? " kpi" : ""}"><h2>${title}</h2>${b ? b.querySelector(".db-body").innerHTML : ""}</section>` };
    });
    const page = `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(T.name)} dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/vega@6"><\/script><script src="https://cdn.jsdelivr.net/npm/vega-lite@6"><\/script><script src="https://cdn.jsdelivr.net/npm/vega-embed@7"><\/script>
<style>body{margin:0;padding:28px;font:14px/1.5 Inter,system-ui,sans-serif;background:#f6f6f8;color:#111}h1{font-size:22px;margin:0 0 4px}p.sub{margin:0 0 20px;color:#666}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:16px}.card{background:#fff;border:1px solid #e3e3e8;border-radius:12px;padding:14px 16px}.card.wide{grid-column:span 2}
.card h2{font-size:13.5px;margin:0 0 8px;font-weight:600;color:#333}.vl{width:100%}.db-kpi{font-size:38px;font-weight:700;letter-spacing:-.02em}.db-kpisub{color:#666;font-size:13px}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:4px 8px;border-bottom:1px solid #eee;text-align:left}.num{text-align:right}@media(max-width:760px){.card.wide{grid-column:auto}}</style></head>
<body><h1>${esc(T.name)}</h1><p class="sub">${filters.length ? "Filtered: " + esc(filters.map(f => `${f.field}: ${f.value}`).join(", ")) + " · " : ""}Made with Data AI Studio, ${new Date().toISOString().slice(0, 10)}</p>
<div class="grid">${parts.map(p => p.html).join("\n")}</div>
<script>const specs=${JSON.stringify(parts.filter(p => p.spec).map(p => p.spec)).replace(/</g, "\\u003c")};const light={background:null,axis:{labelColor:"#555",titleColor:"#333",gridColor:"#eee",domainColor:"#bbb"},legend:{labelColor:"#333",titleColor:"#333"}};
specs.forEach(s=>{s.spec.config=Object.assign({},s.spec.config,light);vegaEmbed("#"+s.id,s.spec,{actions:{export:true,source:false,compiled:false,editor:false},renderer:"svg"})});<\/script></body></html>`;
    const a = el("a"); a.href = URL.createObjectURL(new Blob([page], { type: "text/html" })); a.download = `${T.name.replace(/\.[^.]+$/, "")}-dashboard.html`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }

  function build() {
    const root = $("#pane-dash"); if (!root || built) return; built = true;
    root.innerHTML = `
<div class="db-bar" role="toolbar" aria-label="Dashboard">
  <button type="button" id="db-add" class="primary">+ Chart</button><button type="button" id="db-suggest" title="Draft a dashboard from the table's columns">Suggest</button>
  <select id="db-ffield" aria-label="Filter a column"></select><select id="db-fval" aria-label="Filter value" hidden></select>
  <span class="db-grow"></span><span id="db-count" class="db-count"></span>
  <button type="button" id="db-png">PNG</button><button type="button" id="db-html" title="A standalone web page you can share or open later">HTML</button><button type="button" id="db-full" title="Full screen">Present</button><button type="button" id="db-clear" title="Remove every chart">Clear</button>
</div>
<div id="db-chips" class="db-chips" aria-live="polite"></div>
<p class="db-hint">Click a bar, slice or row to filter every other chart to it, or drag across a histogram to keep a range. Chips undo filters.</p>
<div id="db-grid" class="db-grid"></div>
<dialog id="db-builder" class="db-dialog" aria-labelledby="db-btitle"><form id="db-form" method="dialog">
  <h3 id="db-btitle">New chart</h3>
  <div class="db-fields"><label><span>Chart</span><select id="db-type"></select></label><label id="db-xl"><span>X axis</span><select id="db-x"></select></label><label id="db-yl"><span>Value</span><select id="db-y"></select></label>
  <label id="db-al"><span>As</span><select id="db-agg"></select></label><label id="db-cl"><span>Colour / series</span><select id="db-color"></select></label><label class="wide"><span>Title</span><input id="db-title" maxlength="120"></label></div>
  <details class="db-more" id="db-more"><summary>More options</summary><div class="db-fields">
    <label id="db-sl"><span>Sort</span><select id="db-sort"><option value="desc">Largest first</option><option value="asc">Smallest first</option><option value="label">A to Z</option></select></label>
    <label id="db-tl"><span>Show</span><select id="db-top"><option value="0">Automatic</option><option value="5">Top 5</option><option value="10">Top 10</option><option value="15">Top 15</option><option value="25">Top 25</option><option value="50">Top 50</option></select></label>
    <label id="db-ul"><span>Group dates by</span><select id="db-unit"></select></label>
    <label id="db-kl"><span>Series</span><select id="db-stack"><option value="stack">Stacked</option><option value="group">Side by side</option><option value="percent">Share (100%)</option></select></label>
    <label id="db-hl"><span>Colour</span><select id="db-hue"></select></label>
    <label><span>Size</span><select id="db-size"><option value="">Normal</option><option value="wide">Wide</option></select></label>
    <label id="db-ll" class="db-check"><span>Labels</span><span class="db-box"><input type="checkbox" id="db-labels"> Show values on bars</span></label>
  </div></details>
  <div id="db-preview" class="db-preview"></div>
  <div class="db-actions"><button type="button" id="db-cancel">Cancel</button><button type="submit" class="primary">Pin to dashboard</button></div>
</form></dialog>`;
    grid = $("#db-grid"); chipsBox = $("#db-chips");
    $("#db-add").onclick = () => openBuilder(null);
    $("#db-suggest").onclick = () => { if (cards.length && !confirm("Replace the charts on this dashboard with a suggested set?")) return; filters = []; cards = suggest(); save(); render(); };
    $("#db-clear").onclick = () => { if (!cards.length || !confirm("Remove every chart from this dashboard?")) return; cards = []; filters = []; save(); render(); };
    $("#db-png").onclick = () => dashPNG().catch(e => alert(e.message)); $("#db-html").onclick = dashHTML;
    $("#db-full").onclick = () => { const r = $("#pane-dash"); if (document.fullscreenElement) document.exitFullscreen(); else r.requestFullscreen?.().then(() => setTimeout(render, 120)); };
    document.addEventListener("fullscreenchange", () => { $("#pane-dash").classList.toggle("db-present", document.fullscreenElement === $("#pane-dash")); setTimeout(render, 80); });
    let t = 0; new ResizeObserver(() => { clearTimeout(t); t = setTimeout(() => { if (!$("#pane-dash").hidden) render(); }, 250); }).observe(grid);
    new MutationObserver(() => { if (!$("#pane-dash").hidden) render(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  }
  function show() {
    build(); if (!T) return;
    if (src !== T) { src = T; cards = []; filters = []; if (!restore()) cards = suggest(); }
    addFilterBox(); render();
  }
  (function wire() { const t = $('#ptabs button[data-t="pane-dash"]'); if (t) t.addEventListener("click", () => requestAnimationFrame(show)); })();
  return { show, view: id => (views.get(id) || {}).view, data: c => dataFor(c), cards: () => cards, filters: () => filters, suggest, crossFilter: (id, field, value) => { const c = cards.find(x => x.id === id); if (c) crossFilter(c, field, value); }, add: c => { cards.push({ id: "c" + ++seq, ...c }); save(); render(); }, clear: () => { cards = []; filters = []; save(); render(); } };
})();
