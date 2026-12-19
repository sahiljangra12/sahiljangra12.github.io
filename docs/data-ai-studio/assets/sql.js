/* SQL on this device: DuckDB (WebAssembly) inside the visitor's browser.

   The open table is copied into DuckDB as `data`, with its columns typed the way the studio read them (numbers, dates,
   text). Extra CSV, TSV, Parquet or JSON files can be added beside it as their own tables, read by DuckDB straight from the
   file, so they can be joined to `data` and can be far larger than the studio's own reader handles comfortably.
   Nothing is uploaded: DuckDB runs in a worker on this page. The engine (about 36 MB) is downloaded the first time SQL is
   used and kept by the browser after that.

   Only reading statements run (SELECT, WITH, FROM, SUMMARIZE, DESCRIBE, SHOW, PIVOT, UNPIVOT, VALUES, EXPLAIN), one at a
   time. Results are capped at LIMIT rows for the page; the full count is reported.
   Needs analyse.js (T, dateText). */
const SQL = (() => {
  const LIMIT = 1000, BASE = new URL("vendor/duckdb/", document.baseURI).href;
  let boot = null, loadedFor = null, loading = null;
  const extras = new Map();                                                 // table name -> { file, rows, format }

  function init() {
    if (boot) return boot;
    boot = (async () => {
      const m = await import("../vendor/duckdb/duckdb.min.mjs");
      const worker = new Worker(BASE + "duckdb-browser-eh.worker.js");
      const db = new m.AsyncDuckDB(new m.ConsoleLogger(m.LogLevel.WARNING), worker);
      await db.instantiate(BASE + "duckdb-eh.wasm");
      const conn = await db.connect();
      return { m, db, conn };
    })();
    boot.catch(() => { boot = null; });
    return boot;
  }
  const ready = () => !!boot;
  const q = name => '"' + String(name).replace(/"/g, '""') + '"';

  /* the open table, as DuckDB's `data` */
  async function syncTable() {
    if (!T) throw new Error("Open a table first.");
    if (loadedFor === T) return;
    if (loading && loading.t === T) return loading.p;
    const t = T, p = (async () => {
      const { m, conn } = await init();
      const used = new Set(), vectors = {}, fix = [];
      for (const c of t.cols) {
        let name = c.name || "column", k = 2; while (used.has(name.toLowerCase())) name = `${c.name}_${k++}`; used.add(name.toLowerCase());
        if (c.kind === "num" || c.kind === "date") {
          const xs = new Array(t.n); for (let i = 0; i < t.n; i++) xs[i] = isNaN(c.v[i]) ? null : c.v[i];
          vectors[name] = m.vectorFromArray(xs, new m.Float64());
          if (c.kind === "date") fix.push(`epoch_ms(CAST(${q(name)} AS BIGINT)) AS ${q(name)}`);
          else if (c.p && c.p.ints && c.p.n && Math.max(Math.abs(c.p.min), Math.abs(c.p.max)) < 9e15) fix.push(`CAST(${q(name)} AS BIGINT) AS ${q(name)}`);
        } else vectors[name] = m.vectorFromArray(Array.from(c.v, v => (v === null || v === undefined ? null : String(v))), new m.Utf8());
      }
      await conn.query("DROP TABLE IF EXISTS _studio_raw; DROP TABLE IF EXISTS data");
      await conn.insertArrowTable(new m.Table(vectors), { name: "_studio_raw", create: true });
      await conn.query(`CREATE TABLE data AS SELECT * ${fix.length ? `REPLACE (${fix.join(", ")})` : ""} FROM _studio_raw; DROP TABLE _studio_raw`);
      loadedFor = t;
    })();
    loading = { t, p }; p.finally(() => { if (loading && loading.p === p) loading = null; });
    return p;
  }

  /* another file beside `data`, read by DuckDB itself */
  const READERS = { csv: "read_csv_auto", tsv: "read_csv_auto", txt: "read_csv_auto", parquet: "read_parquet", json: "read_json_auto", ndjson: "read_json_auto", jsonl: "read_json_auto" };
  function tableName(fileName) {
    let n = String(fileName || "table").replace(/\.[a-z0-9]+$/i, "").toLowerCase().replace(/[^a-z0-9_]+/g, "_").replace(/^_+|_+$/g, "") || "table";
    if (/^\d/.test(n)) n = "t_" + n;
    if (["data", "select", "from", "where", "table", "order", "group"].includes(n)) n += "_2";
    let k = 2, out = n; while (extras.has(out)) out = `${n}_${k++}`;
    return out;
  }
  async function addFile(file) {
    const ext = ((file.name || "").match(/\.([a-z0-9]+)$/i) || [, ""])[1].toLowerCase();
    if (!READERS[ext]) throw new Error("SQL can add CSV, TSV, Parquet or JSON files. Save other formats as CSV first.");
    const { db, conn } = await init(), name = tableName(file.name), virt = `studio_${name}.${ext}`;
    await db.registerFileBuffer(virt, new Uint8Array(await file.arrayBuffer()));
    const opts = ext === "tsv" ? ", delim='\\t'" : "";
    await conn.query(`CREATE OR REPLACE TABLE ${q(name)} AS SELECT * FROM ${READERS[ext]}('${virt}'${opts})`);
    const n = Number((await conn.query(`SELECT count(*) AS n FROM ${q(name)}`)).toArray()[0].n);
    extras.set(name, { file: file.name, rows: n, virt });
    return { name, rows: n };
  }
  /* a file too big to read whole into the page: DuckDB reads it from the disk as needed (the view full_file), and the
     first rows become the open table */
  async function bigFile(file, cap = 500000) {
    const ext = ((file.name || "").match(/\.([a-z0-9]+)$/i) || [, ""])[1].toLowerCase();
    const { m, db, conn } = await init(), virt = `studio_big_${Date.now()}.${ext}`;
    await db.registerFileHandle(virt, file, m.DuckDBDataProtocol.BROWSER_FILEREADER, true);
    const opts = ext === "tsv" ? ", delim='\\t'" : "";
    if (extras.has("full_file")) await dropTable("full_file");
    await conn.query(`CREATE OR REPLACE VIEW full_file AS SELECT * FROM ${READERS[ext]}('${virt}'${opts})`);
    const n = Number((await conn.query("SELECT count(*) AS n FROM full_file")).toArray()[0].n);
    extras.set("full_file", { file: file.name, rows: n, virt, view: true });
    const r = await run(`SELECT * FROM full_file LIMIT ${cap}`, cap, true);
    return { columns: r.columns, rows: r.rows, total: n };
  }
  const canBig = name => !!READERS[((name || "").match(/\.([a-z0-9]+)$/i) || [, ""])[1].toLowerCase()];
  async function dropTable(name) {
    const x = extras.get(name); if (!x) return;
    const { db, conn } = await init();
    await conn.query(x.view ? `DROP VIEW IF EXISTS ${q(name)}` : `DROP TABLE IF EXISTS ${q(name)}`); try { await db.dropFile(x.virt); } catch (e) { /* already gone */ }
    extras.delete(name);
  }
  const tables = () => [...(T ? [{ name: "data", rows: T.n, file: T.name, main: true }] : []), ...[...extras].map(([name, x]) => ({ name, rows: x.rows, file: x.file }))];

  /* only reading statements */
  const READS = /^(select|with|from|summarize|describe|show|pivot|unpivot|values|explain|table)\b/i;
  function clean(sql) {
    let s = String(sql || "").replace(/^\s*sql\s*:\s*/i, "").replace(/^```(?:sql)?\s*|\s*```$/gi, "");
    s = s.replace(/--[^\n]*/g, " ").replace(/\/\*[\s\S]*?\*\//g, " ").trim().replace(/;+\s*$/, "");
    if (!s) throw new Error("Write a SQL query first, for example: SELECT * FROM data LIMIT 10");
    if (/;/.test(s.replace(/'(?:[^']|'')*'|"(?:[^"]|"")*"/g, ""))) throw new Error("Run one statement at a time.");
    if (!READS.test(s)) throw new Error("Only reading queries run here (SELECT, WITH, SUMMARIZE, DESCRIBE, PIVOT…). Your table is never changed by SQL.");
    if (/\b(read_\w+|glob|httpfs)\s*\(\s*'(https?|s3|gs|az|hf):/i.test(s)) throw new Error("SQL here reads only your own tables, not files on the internet.");
    return s;
  }
  const looksLike = text => /^\s*sql\s*:/i.test(text) || (/^\s*(select|with|summarize|describe)\b/i.test(text) && /\b(from|data|summarize|describe)\b/i.test(text) && !/\?\s*$/.test(text));

  function cell(v, type) {
    if (v === null || v === undefined) return null;
    if (typeof v === "bigint") return v <= BigInt(Number.MAX_SAFE_INTEGER) && v >= -BigInt(Number.MAX_SAFE_INTEGER) ? Number(v) : v.toString();
    if (/^Timestamp|^Date/.test(type)) return dateText(typeof v === "number" ? v : +v);
    if (typeof v === "number") return isFinite(v) ? v : null;
    if (v instanceof Uint8Array) return `(${v.length} bytes)`;
    if (typeof v === "object" && /Int|Decimal/.test(type) && isFinite(+v)) return +v;
    if (typeof v === "object") { try { return JSON.stringify(v, (k, x) => (typeof x === "bigint" ? x.toString() : x)); } catch (e) { return String(v); } }
    return v;
  }
  async function run(sql, limit = LIMIT, own = false) {                 // own: a query on an attached file, with no open table to copy in
    const s = clean(sql);
    if (!own) await syncTable();
    const { conn } = await init(), t0 = performance.now();
    const wrap = /^(select|with|from|values|table|pivot|unpivot)\b/i.test(s);
    let total = null;
    let sel = "*";
    if (wrap) {                                                            // 128-bit integers and decimals do not survive the trip to JavaScript: make them plain numbers first
      const desc = (await conn.query(`DESCRIBE SELECT * FROM (${s}) AS studio_q`)).toArray().map(r => ({ name: String(r.column_name), type: String(r.column_type) }));
      if (desc.some(d => /^(U?HUGEINT|DECIMAL|UBIGINT)/i.test(d.type))) sel = desc.map(d => (/^(U?HUGEINT|DECIMAL|UBIGINT)/i.test(d.type) ? `CAST(${q(d.name)} AS DOUBLE) AS ${q(d.name)}` : q(d.name))).join(", ");
    }
    const res = await conn.query(wrap ? `SELECT ${sel} FROM (${s}) AS studio_q LIMIT ${limit + 1}` : s);
    const fields = res.schema.fields, columns = fields.map(f => f.name), types = fields.map(f => String(f.type)), arr = res.toArray();
    const rows = arr.slice(0, limit).map(r => columns.map((c, j) => cell(r[c], types[j])));
    if (wrap && arr.length > limit) total = Number((await conn.query(`SELECT count(*) AS n FROM (${s}) AS studio_q`)).toArray()[0].n);
    return { sql: s, columns, types, rows, total: total === null ? arr.length : total, ms: Math.round(performance.now() - t0) };
  }

  /* starting points built from the open table's columns */
  function examples() {
    if (!T) return [];
    const idName = /(^|[_ ])(id|no|nr|num|key|code|index|serial|zip|postcode)$/i, rank = c => { const i = ["revenue", "sales", "amount", "profit", "income", "spend", "cost", "total", "price", "value", "gdp", "population", "emission", "score", "units", "count"].findIndex(w => c.name.toLowerCase().includes(w)); return i < 0 ? 99 : i; };
    const num = T.cols.filter(c => c.kind === "num" && c.p.n && !c.p.idLike && !c.p.yearLike && !idName.test(c.name)).sort((x, y) => rank(x) - rank(y)), cat = T.cols.filter(c => c.kind === "cat" && c.p.unique >= 2), date = T.cols.find(c => c.kind === "date" && c.p.n), out = [];
    out.push(["Summary of every column", "SUMMARIZE data"]);
    if (cat[0] && num[0]) out.push([`${num[0].name} by ${cat[0].name}`, `SELECT ${q(cat[0].name)}, count(*) AS rows, round(avg(${q(num[0].name)}), 2) AS avg_${num[0].name.replace(/\W+/g, "_").toLowerCase()}, round(sum(${q(num[0].name)}), 2) AS total\nFROM data\nGROUP BY 1\nORDER BY total DESC`]);
    if (date && num[0]) out.push([`${num[0].name} by month`, `SELECT date_trunc('month', ${q(date.name)}) AS month, round(sum(${q(num[0].name)}), 2) AS total\nFROM data\nGROUP BY 1\nORDER BY 1`]);
    if (num[0]) out.push([`Top 10 by ${num[0].name}`, `SELECT *\nFROM data\nORDER BY ${q(num[0].name)} DESC\nLIMIT 10`]);
    if (cat[0] && cat[1]) out.push([`${cat[0].name} × ${cat[1].name}`, `PIVOT data ON ${q(cat[1].name)} USING count(*) GROUP BY ${q(cat[0].name)}`]);
    return out;
  }

  /* a .duckdb file: attached read-only under its own name, so its tables can be listed and one opened */
  async function attach(fname, u8, want) {
    const { db, conn } = await init(), virt = "studio_attached_" + Date.now() + ".duckdb";
    await db.registerFileBuffer(virt, u8);
    try {
      await conn.query(`ATTACH '${virt}' AS studio_file (READ_ONLY)`);
      const tables = (await conn.query("SELECT schema_name, table_name, estimated_size FROM duckdb_tables() WHERE database_name = 'studio_file' ORDER BY estimated_size DESC, table_name")).toArray()
        .map(r => (String(r.schema_name) === "main" ? "" : String(r.schema_name) + ".") + String(r.table_name));
      if (!tables.length) throw new Error("This DuckDB database holds no tables.");
      const table = tables.includes(want) ? want : tables[0], ref = "studio_file." + table.split(".").map(q).join(".");
      const r = await run(`SELECT * FROM ${ref}`, 500000, true);
      return { tables, table, columns: r.columns, rows: r.rows, total: r.total };
    } finally { try { await conn.query("DETACH studio_file"); } catch (e) { /* not attached */ } try { await db.dropFile(virt); } catch (e) { /* gone */ } }
  }
  /* a trusted query written by the page itself (dashboards): no guard, no wrapping, rows as arrays */
  async function raw(sql) {
    await syncTable(); const { conn } = await init(), res = await conn.query(sql), names = res.schema.fields.map(f => f.name), cols = names.map(n => res.getChild(n).toArray()), n = res.numRows, out = new Array(n);
    for (let i = 0; i < n; i++) { const r = new Array(cols.length); for (let j = 0; j < cols.length; j++) { const v = cols[j][i]; r[j] = typeof v === "bigint" ? Number(v) : v; } out[i] = r; }
    return out;
  }
  return { raw, attach, bigFile, canBig, run, addFile, dropTable, tables, examples, looksLike, clean, ready, syncTable, LIMIT, quote: q };
})();

/* the SQL tab in Explore */
(() => {
  const tab = $('#ptabs button[data-t="pane-sql"]'), box = $("#sql-text"), runBtn = $("#sql-run"), note = $("#sql-note"), out = $("#sql-out");
  if (!tab || !box) return;
  let last = null, busy = false;
  const fmtN = n => Number(n).toLocaleString("en-US");
  const btn = (cls, text, fn) => { const b = el("button", cls, text); b.type = "button"; b.onclick = fn; return b; };

  function drawTables() {
    const wrap = $("#sql-tables"); wrap.replaceChildren();
    for (const t of SQL.tables()) {
      const chip = el("span", "sql-chip" + (t.main ? " main" : ""));
      chip.append(el("code", "", t.name), el("span", "", fmtN(t.rows) + " rows"));
      chip.title = t.file || t.name;
      if (!t.main) chip.append(btn("sql-x", "×", async () => { await SQL.dropTable(t.name); drawTables(); }));
      wrap.append(chip);
    }
    const add = el("label", "sql-add"), input = el("input");
    input.type = "file"; input.accept = ".csv,.tsv,.txt,.parquet,.json,.ndjson,.jsonl"; input.hidden = true;
    input.onchange = async () => {
      const f = input.files && input.files[0]; input.value = ""; if (!f) return;
      note.textContent = `Adding ${f.name}…`; note.classList.remove("bad");
      try { const r = await SQL.addFile(f); note.textContent = `Added ${f.name} as ${r.name} (${fmtN(r.rows)} rows). Join it to data with JOIN ${r.name} USING (…).`; drawTables(); }
      catch (e) { note.textContent = e.message || "That file could not be added."; note.classList.add("bad"); }
    };
    add.append(el("span", "", "+ Add a table"), input); add.title = "Add a CSV, TSV, Parquet or JSON file to join with data"; wrap.append(add);
  }
  function drawExamples() {
    const wrap = $("#sql-examples"); wrap.replaceChildren();
    SQL.examples().forEach(([label, sql]) => wrap.append(btn("sql-ex", label, () => { box.value = sql; box.focus(); run(); })));
  }
  function refresh() { drawTables(); drawExamples(); if (!box.value.trim() && T) box.value = "SELECT *\nFROM data\nLIMIT 20"; }

  function show(r) {
    out.replaceChildren();
    const head = el("div", "sql-head");
    head.append(el("span", "", `${fmtN(r.total)} ${r.total === 1 ? "row" : "rows"} · ${r.ms < 1000 ? r.ms + " ms" : (r.ms / 1000).toFixed(1) + " s"}${r.total > r.rows.length ? ` · first ${fmtN(r.rows.length)} shown` : ""}`));
    const name = "sql-result";
    head.append(btn("sql-act", "CSV", () => saveRows(r.columns, r.rows, name, "csv")), btn("sql-act", "Excel", () => saveRows(r.columns, r.rows, name, "xlsx")));
    if (r.rows.length && r.total <= r.rows.length) head.append(btn("sql-act", "Open as table", async () => { await open({ name: "SQL result", size: 0 }, { table: { columns: r.columns, rows: r.rows, name: "SQL result", format: "SQL result (DuckDB)", notes: ["Made with SQL from " + (T ? T.name : "your table") + ": " + r.sql.replace(/\s+/g, " ").slice(0, 300)], labels: {} } }); const v = $("#v-chat"); if (v && T && T.name === "SQL result") v.click(); }));
    out.append(head);
    if (!r.columns.length) return;
    const wrap = el("div", "tablewrap"), t = el("table", "sql-table"), hr = t.createTHead().insertRow();
    wrap.tabIndex = 0; wrap.setAttribute("role", "region"); wrap.setAttribute("aria-label", "SQL result");
    const numeric = r.columns.map((_, j) => r.rows.some(x => typeof x[j] === "number") && r.rows.every(x => x[j] === null || typeof x[j] === "number"));
    r.columns.forEach((c, j) => hr.append(el("th", numeric[j] ? "num" : "", c)));
    const body = t.createTBody();
    r.rows.slice(0, 500).forEach(row => { const tr = body.insertRow(); row.forEach((v, j) => { const td = el("td", numeric[j] ? "num" : "", v === null ? "—" : typeof v === "number" ? (Number.isInteger(v) ? (/year|yr/i.test(r.columns[j]) ? String(v) : v.toLocaleString("en-US")) : String(+v.toPrecision(8))) : String(v)); if (v === null) td.classList.add("missing"); tr.append(td); }); });
    wrap.append(t); out.append(wrap);
  }
  async function run() {
    if (busy || !T) return;
    busy = true; runBtn.disabled = true; note.classList.remove("bad");
    note.textContent = SQL.ready() ? "Running…" : "Starting the SQL engine (first time only, about 36 MB)…";
    try { last = await SQL.run(box.value); note.textContent = ""; show(last); drawTables(); }
    catch (e) { note.textContent = (e && e.message ? e.message : "That query could not run.").replace(/^(Binder|Parser|Catalog|Conversion|Invalid Input) Error: /, "").slice(0, 400); note.classList.add("bad"); }
    finally { busy = false; runBtn.disabled = false; }
  }
  runBtn.onclick = run;
  box.addEventListener("keydown", e => { if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); run(); } });
  tab.addEventListener("click", refresh);
})();
