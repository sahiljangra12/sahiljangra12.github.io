/* Data AI Studio: the Code tab, a console for Stata, R and Python on the open table.

   Stata: commands and do-files (stata.py in the Python engine), output in Stata's layout, graphs drawn here.
   R: real R (webR, R compiled to WebAssembly, vendor/webr/), with the table as the data frame `data`; printed output and
   plots come back here. Base R and its recommended packages are included; install.packages() fetches more from the
   webR package repository (repo.r-wasm.org).
   Python: pandas on the table as `df`, through the same engine the chat uses.
   Stata and Python change the open table when a command changes the data (with Undo); in R, "Use data as the table"
   does it. The script can be opened from or saved as a .do, .R or .py file, and the log saved as text.
   Needs core.js, analyse.js (T, open, saveRows), pyengine.js (Py) and charts.js. Sets Code. */
const Code = (() => {
  const MODES = {
    stata: { label: "Stata", ext: "do", hint: "A Stata command, a do-file, or plain English (\"regress income on female_head controlling for village\"). Ctrl/⌘+Enter runs it." },
    spss: { label: "SPSS", ext: "sps", hint: "SPSS syntax (DESCRIPTIVES, FREQUENCIES, CROSSTABS, REGRESSION, T-TEST…) or plain English. Ctrl/⌘+Enter runs it." },
    r: { label: "R", ext: "R", hint: "R code (the table is the data frame data) or plain English. Ctrl/⌘+Enter runs it." },
    python: { label: "Python", ext: "py", hint: "Python with pandas (the table is df) or plain English. Ctrl/⌘+Enter runs it." },
  };
  let mode = "stata", busy = false, built = false, scriptName = "";
  const scripts = { stata: "", r: "", python: "" }, history = [];
  let log, box, runBtn, note, chips;

  /* ---------- examples made from the open table's columns ---------- */
  function cols() {
    const nums = T ? T.cols.filter(c => c.kind === "num").map(c => c.name) : [], cats = T ? T.cols.filter(c => c.kind === "cat" || (c.kind !== "num" && c.kind !== "date" && c.p && c.p.unique <= 30)).map(c => c.name) : [];
    const ok = n => /^[A-Za-z_][A-Za-z0-9_]*$/.test(n);
    return { nums: nums.filter(ok), cats: cats.filter(ok), allNums: nums, allCats: cats };
  }
  function examples() {
    const { nums, cats } = cols(), y = nums[0], x = nums[1], g = cats[0];
    const rq = n => (/^[A-Za-z.][A-Za-z0-9._]*$/.test(n) ? n : "`" + n + "`");
    const all = cols(), ry = all.allNums[0], rx = all.allNums[1], rg = all.allCats[0];
    if (mode === "stata") return [
      ["describe", "describe"], ["summarize", "summarize"], y && ["detail", `summarize ${y}, detail`], g && ["tabulate", `tabulate ${g}`],
      y && x && ["regress", `regress ${y} ${x}${g ? ` i.${g}` : ""}, robust`], y && g && ["by group", `tabstat ${y}, by(${g}) stat(mean sd n)`],
      y && ["histogram", `histogram ${y}`], y && x && ["scatter + fit", `twoway (scatter ${y} ${x}) (lfit ${y} ${x})`], ["help", "help"]].filter(Boolean);
    if (mode === "spss") return [
      ["descriptives", "DESCRIPTIVES VARIABLES=ALL."], g && ["frequencies", `FREQUENCIES VARIABLES=${g}.`], y && x && ["regression", `REGRESSION\n  /DEPENDENT ${y}\n  /METHOD=ENTER ${x}${g ? " " + g : ""}.`],
      y && g && ["means", `MEANS TABLES=${y} BY ${g}.`], y && x && ["correlations", `CORRELATIONS /VARIABLES=${y} ${x}.`], y && ["histogram", `GRAPH /HISTOGRAM=${y}.`]].filter(Boolean);
    if (mode === "r") return [
      ["str", "str(data)"], ["summary", "summary(data)"], ry && rx && ["lm", `fit <- lm(${rq(ry)} ~ ${rq(rx)}${rg ? ` + ${rq(rg)}` : ""}, data = data)\nsummary(fit)`],
      ry && rg && ["aggregate", `aggregate(${rq(ry)} ~ ${rq(rg)}, data = data, FUN = mean)`], ry && ["hist", `hist(data$${rq(ry)}, main = "${ry}", col = "steelblue")`],
      ry && rx && ["plot", `plot(data$${rq(rx)}, data$${rq(ry)}, pch = 19)\nabline(lm(${rq(ry)} ~ ${rq(rx)}, data = data), col = "red")`], rg && ["table", `table(data$${rq(rg)})`]].filter(Boolean);
    return [["info", "df.info()"], ["describe", "df.describe()"], all.allCats[0] && all.allNums[0] && ["groupby", `df.groupby(${JSON.stringify(all.allCats[0])})[${JSON.stringify(all.allNums[0])}].agg(["mean", "count"])`],
      all.allNums[1] && ["ols", `import statsmodels.formula.api as smf\nprint(smf.ols("Q('${all.allNums[0]}') ~ Q('${all.allNums[1]}')", data=df).fit().summary())`]].filter(Boolean);
  }
  function drawChips() { chips.replaceChildren(...examples().map(([label, code]) => { const b = el("button", "cd-chip", label); b.type = "button"; b.title = code; b.onclick = () => { box.value = code; box.focus(); run(); }; return b; })); }

  /* ---------- output ---------- */
  function entry(cmd) { const e = el("div", "cd-entry"); if (cmd) { const p = el("pre", "cd-cmd"); p.textContent = cmd; e.append(p); } log.append(e); log.scrollTop = log.scrollHeight; return e; }
  function text(into, s, cls) { if (!s) return; const p = el("pre", "cd-out" + (cls ? " " + cls : "")); p.textContent = s; into.append(p); }
  function forest(into, g) {                                            // coefplot: estimates with 95% intervals, one row each
    const box = el("figure", "cd-chart"); if (g.title) box.append(el("figcaption", "", g.title));
    const host = el("div", "chart"); box.append(host); into.append(box);
    const rows = g.rows.map((r, i) => ({ ...r, i })), css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
    const y = { field: "name", type: "nominal", sort: { field: "i" }, title: null, axis: { labelLimit: 200 } }, x = { field: "b", type: "quantitative", title: g.label || "Estimate", scale: { zero: false, nice: true } };
    const spec = { $schema: "https://vega.github.io/schema/vega-lite/v6.json", width: Math.max(260, host.clientWidth || 560), autosize: { type: "fit-x", contains: "padding" }, config: VL.theme(), height: { step: 28 }, data: { values: rows }, layer: [
      { data: { values: [{ ref: g.ref || 0 }] }, mark: { type: "rule", strokeDash: [4, 3], color: css("--ink3") }, encoding: { x: { field: "ref", type: "quantitative" } } },
      { mark: { type: "rule", strokeWidth: 2, color: css("--s1") }, encoding: { y, x: { field: "lo", type: "quantitative", title: g.label || "Estimate" }, x2: { field: "hi" } } },
      { mark: { type: "point", filled: true, size: 70, color: css("--s1") }, encoding: { y, x, tooltip: [{ field: "name", title: " " }, { field: "b", title: "Estimate", format: ",.4~r" }, { field: "lo", title: "95% low", format: ",.4~r" }, { field: "hi", title: "95% high", format: ",.4~r" }] } }] };
    VL.load().then(v => v.embed(host, spec, { actions: false, renderer: "svg", mode: "vega-lite" })).catch(() => { host.textContent = "The plot could not be drawn."; });
  }
  function chart(into, g) {
    if (g.kind === "forest") return forest(into, g);
    const kinds = { hist: "hist", scatter: "scatter", line: "line", bars: "bars", bar: "bars", strip: "strip" }, k = kinds[g.kind];
    if (!k || !Charts[k]) return;
    const box = el("figure", "cd-chart"); if (g.title) box.append(el("figcaption", "", g.title));
    const host = el("div", "chart"); box.append(host); into.append(box);
    try { Charts[k](host, k === "line" ? { ...g, x: g.x || "num" } : g); } catch (e) { host.textContent = "The graph could not be drawn."; }
  }
  function image(into, d) { const f = el("figure", "cd-fig"), i = el("img"); i.src = "data:image/png;base64," + d.png; i.alt = d.title || "Figure"; f.append(i); const a = el("a", "", "Save picture"); a.href = i.src; a.download = (d.title || "figure").replace(/[^\w -]+/g, "").trim().slice(0, 60) + ".png"; f.append(a); into.append(f); }
  /* a file the script wrote: there is no disk for it to land on, so it is offered here */
  function fileOut(into, d) {
    const row = el("p", "cd-file"), kb = d.size < 1024 ? `${d.size} bytes` : d.size < 1048576 ? `${(d.size / 1024).toFixed(1)} KB` : `${(d.size / 1048576).toFixed(1)} MB`;
    if (!d.b64) { row.textContent = `The script wrote ${d.name} (${kb}), which is too large to hand over here.`; into.append(row); return; }
    const bin = atob(d.b64), bytes = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const a = el("a", "", `Save ${d.name}`); a.href = URL.createObjectURL(new Blob([bytes])); a.download = d.name.split("/").pop();
    row.append(document.createTextNode("The script wrote a file: "), a, document.createTextNode(` (${kb})`)); into.append(row);
  }
  function table(into, t, title) {
    const wrap = el("div", "tablewrap cd-table"), tb = el("table"), hr = tb.createTHead().insertRow();
    if (title) into.append(el("p", "cd-cap", title));
    t.columns.forEach(c => hr.append(el("th", "", String(c))));
    const b = tb.createTBody(); t.rows.slice(0, 200).forEach(r => { const tr = b.insertRow(); r.forEach(v => tr.append(el("td", typeof v === "number" ? "num" : "", v === null ? "—" : typeof v === "number" ? (Number.isInteger(v) ? String(v) : String(+v.toPrecision(7))) : String(v)))); });
    wrap.append(tb); into.append(wrap);
    if (t.rows_total > t.rows.length) into.append(el("p", "cd-cap", `${t.rows.length} of ${t.rows_total.toLocaleString("en-US")} rows shown.`));
  }
  async function adopt(into, r) {                                     // Stata or Python changed the table
    const ch = r.table_changed; if (!ch || !r.table) return;
    await open({ name: T.name, size: 0 }, { table: { ...Py.raw(r.table), name: T.name, format: T.format, notes: [], labels: {} }, keepChat: true, edited: true });
    Py.adopt();
    const p = el("p", "cd-changed"); p.append(el("b", "", "Table updated "), document.createTextNode(`${ch.rows.toLocaleString("en-US")} rows × ${ch.columns} columns (was ${ch.rows_before.toLocaleString("en-US")} × ${ch.columns_before})${ch.added && ch.added.length ? " · added " + ch.added.join(", ") : ""}${ch.removed && ch.removed.length ? " · removed " + ch.removed.join(", ") : ""}. `));
    if (ch.can_undo) { const u = el("button", "linkish", "Undo"); u.type = "button"; u.onclick = async () => { u.disabled = true; const x = await Py.undo(); if (x && x.table) { await open({ name: T.name, size: 0 }, { table: { ...Py.raw(x.table), name: T.name, format: T.format, notes: [], labels: {} }, keepChat: true, edited: true }); Py.adopt(); p.replaceChildren(el("b", "", "Undone. "), document.createTextNode("The table is back as it was.")); } }; p.append(u); }
    into.append(p);
  }

  /* ---------- Stata ---------- */
  async function runStata(code, into) {
    const r = await Py.stata(code, s => { note.textContent = s + "…"; });
    text(into, r.out.replace(/\n+$/, ""), r.error ? "err-tail" : "");
    (r.graphs || []).forEach(g => chart(into, g));
    await adopt(into, r);
  }
  /* ---------- SPSS: syntax translated to the Stata engine ---------- */
  async function runSpss(code, into) {
    if (into && !into.querySelector(".cd-cmd")) { const p = el("pre", "cd-cmd"); p.textContent = code.trim(); into.prepend(p); }
    const r = CodeAssist.spssToStata(T, code);
    if (r.skipped.length) text(into, `Not run (not available in the studio's SPSS yet): ${r.skipped.map(x => x.split(" ")[0].toUpperCase()).join(", ")}. Ask in plain English instead.`, "err soft");
    if (!r.stata) return;
    const how = el("details", "cd-how"); how.append(el("summary", "", "Run as"), Object.assign(el("pre", "cd-out quiet"), { textContent: r.stata })); into.append(how);
    await runStata(r.stata, into);
  }
  /* ---------- plain English: code written for the open table, run, explained, with next steps ---------- */
  let lastReq = null;
  async function assisted(said) {
    const into = entry(null); into.dataset.mode = mode;
    const q = el("p", "cd-ask"); q.textContent = said; into.append(q);
    let r = null, m;
    if (lastReq && /^same model\b.*\brobust/i.test(said)) r = { ...lastReq, robust: true, cluster: null };
    else if (lastReq && (m = /^cluster(?: the errors)? by (.+)$/i.exec(said)) && CodeAssist.col(T, m[1])) r = { ...lastReq, cluster: CodeAssist.col(T, m[1]), robust: false };
    else if (lastReq && (m = /^add (.+?) as (?:a )?control$/i.exec(said)) && CodeAssist.col(T, m[1])) r = { ...lastReq, controls: [...lastReq.controls, CodeAssist.col(T, m[1])] };
    else if ((m = /^summarize (\S+) in detail$/i.exec(said))) r = CodeAssist.parse(T, `summarize ${m[1]} detail`);
    else if ((m = /^compare (\S+) across (\S+)$/i.exec(said))) r = CodeAssist.parse(T, `compare ${m[1]} by ${m[2]}`);
    else if ((m = /^graph of mean (\S+) by (\S+)$/i.exec(said))) r = CodeAssist.parse(T, `bar chart of ${m[1]} by ${m[2]}`);
    else r = CodeAssist.parse(T, said);
    if (r && r.kind === "unclear") { text(into, `I could not tell ${r.need} from that. Name the column as it is in the table, for example: regress ${(T.cols.find(c => c.kind === "num") || T.cols[0]).name} on ${(T.cols.filter(c => c.kind === "num")[1] || T.cols[1] || T.cols[0]).name}.`, "err soft"); return; }
    let code = r ? CodeAssist.write(r, mode) : null;
    if (!code) {
      note.textContent = "Writing the code with the AI…";
      try { code = await CodeAssist.cloud(said, mode, T, new AbortController().signal); }
      catch (e) { text(into, `I could not turn that into ${MODES[mode].label} code here: ${e.message} Try naming the command (regress, tabulate, summarize, ttest…) or the columns.`, "err soft"); return; }
    }
    if (r && r.kind === "reg") lastReq = r;
    const lab = el("p", "cd-label", `${MODES[mode].label} code for this, using your columns:`); const pre = el("pre", "cd-cmd cd-gen"); pre.textContent = code; into.append(lab, pre); into._code = code;
    if (mode === "stata") await runStata(code, into); else if (mode === "spss") { const t = CodeAssist.spssToStata(T, code); if (t.stata) await runStata(t.stata, into); else text(into, "That SPSS code has no command the studio runs yet.", "err soft"); } else if (mode === "r") await runR(code, into); else await runPython(code, into);
    box.value = code;                                                   // the code stays in the editor, to change and run again
    if (into.querySelector(".cd-out.err:not(.soft)")) return;
    const ex = CodeAssist.explain(r, [...into.querySelectorAll("pre.cd-out")].map(p => p.textContent).join("\n"), mode, T);
    if (ex.text) { const d = el("div", "cd-explain"); d.append(typeof Markdown !== "undefined" ? Markdown.render(ex.text) : document.createTextNode(ex.text)); into.append(d); }
    if (ex.next.length) { const row = el("div", "cd-next"); ex.next.forEach(tip => { const b = el("button", "cd-chip", tip); b.type = "button"; b.onclick = () => { box.value = tip; run(tip); }; row.append(b); }); into.append(row); }
  }
  /* ---------- Python ---------- */
  async function runPython(code, into) {
    const r = await Py.run(code, s => { note.textContent = s + "…"; });
    if (r.stdout) text(into, r.stdout);
    if (r.error) { text(into, r.error, "err"); return; }
    if (r.result !== undefined && r.result !== null) { if (r.result && r.result.columns) table(into, r.result); else text(into, typeof r.result === "string" ? r.result : JSON.stringify(r.result, null, 1)); }
    (r.display || []).forEach(d => d.type === "file" ? fileOut(into, d) : d.type === "image" ? image(into, d) : (d.type === "chart" ? chart(into, { ...d, kind: d.kind === "bar" ? "bars" : d.kind }) : table(into, d, d.title)));
    if (!r.stdout && (r.result === undefined || r.result === null) && !(r.display || []).length && !r.table_changed) text(into, "(done)", "quiet");
    await adopt(into, r);
  }
  /* ---------- R (webR) ---------- */
  let R = null, rReady = null, rTable = null;
  /* a script written for a desk says read.csv("sales.csv"): that file is not inside the studio's R, and the open table
     (data) is, so the usual readers hand that over and say so. Defined in the global environment, which R looks in
     before any package, so read_csv, read_excel, read_dta and fread are covered once their packages are attached too. */
  const R_READERS = `
.studio_reader <- function(pkg, name) function(file, ...) {
  if (is.character(file) && length(file) == 1 && !grepl("://", file, fixed = TRUE) && !file.exists(file) && exists("data", envir = globalenv(), inherits = FALSE)) {
    message(sprintf("[%s is not inside the studio's R, so the open table was used instead]", basename(file)))
    return(get("data", envir = globalenv()))
  }
  getExportedValue(pkg, name)(file, ...)
}
for (.f in c("read.csv", "read.csv2", "read.table", "read.delim")) assign(.f, .studio_reader("utils", .f), envir = globalenv())
readRDS <- .studio_reader("base", "readRDS")
for (.f in c("read_csv", "read_tsv", "read_delim")) assign(.f, .studio_reader("readr", .f), envir = globalenv())
for (.f in c("read_excel", "read_xlsx", "read_xls")) assign(.f, .studio_reader("readxl", .f), envir = globalenv())
for (.f in c("read_dta", "read_sav", "read_sas")) assign(.f, .studio_reader("haven", .f), envir = globalenv())
fread <- .studio_reader("data.table", "fread")
rm(.f)
`;
  const BASE_R = new Set(["base", "stats", "utils", "graphics", "grDevices", "methods", "datasets", "tools", "parallel", "compiler", "grid", "splines", "stats4", "tcltk"]);
  /* the packages a script asks for (library(x), require(x), x::f) that R does not have yet are fetched from the webR
     package repository. Only the package names go out; the data stays here. */
  async function rPackages(code, into) {
    const want = new Set(); let m;
    const a = /(?:library|require|requireNamespace|loadNamespace)\s*\(\s*["']?([A-Za-z][\w.]*)["']?/g, b = /\b([A-Za-z][\w.]*):{2,3}[A-Za-z.]/g;
    while ((m = a.exec(code))) want.add(m[1]); while ((m = b.exec(code))) want.add(m[1]);
    const names = [...want].filter(n => !BASE_R.has(n) && /^[A-Za-z][\w.]*$/.test(n)); if (!names.length) return;
    const missing = (await R.evalRString(`paste(setdiff(c(${names.map(n => JSON.stringify(n)).join(",")}), rownames(installed.packages())), collapse = ",")`)).split(",").filter(Boolean);
    if (!missing.length) return;
    note.textContent = `Getting ${missing.join(", ")} from the R package repository…`;
    try { await R.installPackages(missing, { quiet: true }); } catch (e) { /* reported below */ }
    const still = (await R.evalRString(`paste(setdiff(c(${missing.map(n => JSON.stringify(n)).join(",")}), rownames(installed.packages())), collapse = ",")`)).split(",").filter(Boolean);
    if (still.length) text(into, `${still.join(", ")} could not be downloaded from the R package repository (repo.r-wasm.org). Check the connection, or the package may not be built for R in the browser.`, "err");
    else text(into, `(${missing.join(", ")} downloaded from the R package repository; only the package names were sent)`, "quiet");
  }
  function webR() {
    return rReady || (rReady = (async () => {
      note.textContent = "Starting R (first time only, about 25 MB)…";
      const { WebR, ChannelType } = await import("../vendor/webr/webr.mjs");
      R = new WebR({ baseUrl: new URL("vendor/webr/", document.baseURI).href, repoUrl: "https://repo.r-wasm.org/", channelType: ChannelType.PostMessage, interactive: false });
      await R.init();
      await R.evalRVoid('options(width = 100, digits = 7, warn = 1); Sys.setenv(LANG = "en")');
      await R.evalRVoid(R_READERS);
      return R;
    })().catch(e => { rReady = null; throw e; }));
  }
  async function sendTable() {
    if (rTable === T) return;
    note.textContent = "Sending the table to R…";
    const sh = await new R.Shelter();
    try {
      const env = await new sh.REnvironment();
      const names = [];
      for (const [j, c] of T.cols.entries()) {
        const nm = "c" + j; names.push(c.name);
        if (c.kind === "num") await env.bind(nm, await new sh.RDouble(Array.from(c.v, v => (isNaN(v) ? null : v))));
        else if (c.kind === "date") await env.bind(nm, await new sh.RCharacter(Array.from(c.v, v => (isNaN(v) ? null : dateText(v)))));
        else await env.bind(nm, await new sh.RCharacter(Array.from(c.v, v => (v === null ? null : String(v)))));
      }
      await env.bind(".nm", await new sh.RCharacter(names));
      const kinds = T.cols.map(c => c.kind);
      await env.bind(".kd", await new sh.RCharacter(kinds));
      await R.evalRVoid(`
        .cols <- mget(paste0("c", seq_along(.nm) - 1), envir = environment())
        for (.i in seq_along(.cols)) if (.kd[.i] == "date") { .v <- .cols[[.i]]; .cols[[.i]] <- if (any(nchar(.v[!is.na(.v)]) > 10)) as.POSIXct(.v, tz = "UTC") else as.Date(substr(.v, 1, 10)) }
        names(.cols) <- .nm
        assign("data", as.data.frame(.cols, stringsAsFactors = FALSE, check.names = FALSE), envir = globalenv())`, { env });
      rTable = T;
    } finally { await sh.purge(); }
  }
  async function runR(code, into) {
    await webR(); await sendTable(); await rPackages(code, into);
    note.textContent = "Running…";
    const sh = await new R.Shelter();
    try {
      const w = Math.min(900, Math.max(480, log.clientWidth - 40));
      const res = await sh.captureR(code, { withAutoprint: true, captureStreams: true, captureConditions: false, captureGraphics: { width: w, height: Math.round(w * 0.6), bg: "white" } });
      let buf = "", err = false;
      const flush = () => { if (buf) text(into, buf.replace(/\n$/, ""), err ? "err soft" : ""); buf = ""; };
      for (const o of res.output) { const e2 = o.type === "stderr"; if (e2 !== err) { flush(); err = e2; } buf += o.data + "\n"; }
      flush();
      for (const img of res.images || []) { const c = el("canvas", "cd-plot"); c.width = img.width; c.height = img.height; c.getContext("2d").drawImage(img, 0, 0); into.append(c); }
      const back = el("button", "linkish cd-use", "Use data as the table"); back.type = "button"; back.title = "Open R's data frame `data` as the studio's table";
      back.onclick = () => useR(back).catch(e => { back.textContent = e.message || "That did not work."; });
      into.append(back);
    } catch (e) { text(into, String(e.message || e).replace(/^Error: /, "Error: "), "err"); }
    finally { await sh.purge(); }
  }
  async function useR(btn) {
    btn.disabled = true; btn.textContent = "Reading data from R…";
    const sh = await new R.Shelter();
    try {
      const obj = await sh.evalR(`local({ d <- data; if (!is.data.frame(d)) d <- as.data.frame(d); list(names = names(d), cols = lapply(d, function(v) if (is.numeric(v) || is.logical(v)) as.double(v) else if (inherits(v, c("Date", "POSIXt"))) format(v) else as.character(v))) })`);
      const js = await obj.toJs(), names = js.values[0].values, cols = js.values[1].values.map(v => v.values);
      const n = cols.length ? cols[0].length : 0, rows = new Array(n);
      for (let i = 0; i < n; i++) rows[i] = cols.map(c => (c[i] === undefined ? null : c[i]));
      await open({ name: T.name, size: 0 }, { table: { columns: names, rows, name: T.name, format: T.format, notes: ["Changed in R."], labels: {} }, keepChat: true, edited: true });
      rTable = T; btn.textContent = `The table is now R's data: ${n.toLocaleString("en-US")} rows × ${names.length} columns.`;
    } finally { await sh.purge(); }
  }

  /* ---------- running ---------- */
  async function run(selection) {
    if (busy) return;
    if (!T) { note.textContent = "Open a table first."; return; }
    const all = box.value, s = selection !== undefined ? selection : box.selectionStart !== box.selectionEnd ? all.slice(box.selectionStart, box.selectionEnd) : all;
    if (!s.trim()) { note.textContent = "Type a command first."; return; }
    busy = true; runBtn.disabled = true; note.classList.remove("bad");
    history.push(s); if (history.length > 50) history.shift();
    const t0 = performance.now(); let into = null;
    try {
      if (typeof CodeAssist !== "undefined" && (CodeAssist.isEnglish(s, mode) || /^\s*(same model|cluster the errors|add \S+ as a control|histogram of|graph of mean|compare \S+ across|regress \S+ on|scatter \S+ against|summarize \S+ in detail)\b/i.test(s))) { await assisted(s.trim()); note.textContent = `Done in ${((performance.now() - t0) / 1000).toFixed(1)} s.`; return; }
      for (const part of cellsOf(s, mode)) {
        into = entry(mode === "stata" ? null : part.trim()); into.dataset.mode = mode; into._code = part.trim();
        if (mode === "stata") await runStata(part, into); else if (mode === "spss") await runSpss(part, into); else if (mode === "r") await runR(part, into); else await runPython(part, into);
        if (into.querySelector(".cd-out.err:not(.soft)")) break;                    // a cell that failed stops the run, as a notebook does
      }
      note.textContent = `Done in ${((performance.now() - t0) / 1000).toFixed(1)} s.`;
    } catch (e) { text(into || entry(null), e.message || String(e), "err"); note.textContent = ""; }
    finally { busy = false; runBtn.disabled = false; log.scrollTop = log.scrollHeight; }
  }
  function setMode(m) {
    scripts[mode] = box.value; mode = m; box.value = scripts[m];
    $$("#cd-modes button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.m === m)));
    box.placeholder = MODES[m].hint; $("#cd-lead").textContent = lead(); drawChips(); box.focus();
    if (m === "r" && !rReady) note.textContent = "R starts the first time you run something (about 25 MB, then kept by the browser).";
  }
  const lead = () => mode === "spss" ? "SPSS syntax and plain-English requests run on the open table in this browser: DESCRIPTIVES, FREQUENCIES, CROSSTABS, CORRELATIONS, REGRESSION, LOGISTIC REGRESSION, T-TEST, ONEWAY, MEANS, EXAMINE, COMPUTE, SELECT IF and GRAPH are translated to the studio's Stata-compatible engine (shown under Run as). Confirm key models in licensed SPSS for published work." : mode === "stata" ? "Stata commands run on the open table in this browser by the studio's own Stata-compatible interpreter, not StataCorp's Stata: summarize, tabulate, regress, logit, ttest, generate, egen, collapse, graphs and more (type help). For published work, confirm key models in licensed Stata; Save script gives you the .do file." : mode === "r" ? "Real R, running in this browser (webR). The open table is the data frame data. Plots appear below." : "Python with pandas, statsmodels and scikit-learn. The open table is df; change df to change the table.";
  /* "# %%" (the cell marker VS Code, Spyder and Jupytext use) splits Python and R code into cells */
  const CELL = /^[ \t]*#[ \t]*%%.*$/m;
  const cellsOf = (code, m) => (m === "stata" || !CELL.test(code) ? [code] : code.split(new RegExp(CELL.source, "gm")).map(c => c.replace(/^\n+|\s+$/g, "")).filter(c => c.trim()));
  const base = () => (T && T.name || "analysis").replace(/\.[^.]+$/, "");
  /* ---------- a notebook of this session: every run is a cell, with its output ---------- */
  function notebook(m = mode) {
    const src = t => { const l = t.split("\n"); return l.map((x, i) => (i < l.length - 1 ? x + "\n" : x)); };
    const entries = [...log.querySelectorAll(".cd-entry")].filter(e => e.dataset.mode === m && e._code);
    const data = `${base()}.csv`, hasRead = entries.some(e => /read[._](csv|table|excel|dta|delim)|read_parquet|import\s+delimited|\buse\s+"/.test(e._code));
    const load = { python: `import pandas as pd\n\ndf = pd.read_csv(${JSON.stringify(data)})`, r: `data <- read.csv(${JSON.stringify(data)})`, stata: `import delimited ${JSON.stringify(data)}, clear`, spss: `GET DATA /TYPE=TXT /FILE=${JSON.stringify(data)} /DELIMITERS="," /FIRSTCASE=2.` }[m];
    const cells = [{ cell_type: "markdown", metadata: {}, source: src(`# Analysis of ${T ? T.name : "a table"}\n\nMade in Data AI Studio. To run it elsewhere, save the table as CSV from the studio (Save, then CSV) and put \`${data}\` beside this notebook.${hasRead ? "" : " In the studio the open table is already loaded; the first cell loads it for you everywhere else."}`) }];
    let n = 0; const code = (text, outputs) => cells.push({ cell_type: "code", execution_count: outputs ? ++n : null, metadata: {}, outputs: outputs || [], source: src(text) });
    if (!hasRead) code(load, null);
    for (const e of entries) {
      const outs = [];
      for (const k of e.children) {
        if (k.classList.contains("cd-cmd")) continue;
        if (k.matches("pre.cd-out")) { const t = k.textContent + "\n", bad = k.classList.contains("err"); const last = outs[outs.length - 1]; if (last && last.output_type === "stream" && last.name === (bad ? "stderr" : "stdout")) last.text.push(...src(t)); else outs.push({ output_type: "stream", name: bad ? "stderr" : "stdout", text: src(t) }); }
        else if (k.matches("figure.cd-fig")) { const i = k.querySelector("img"); if (i) outs.push({ output_type: "display_data", metadata: {}, data: { "image/png": i.src.split(",")[1], "text/plain": [i.alt || "figure"] } }); }
        else if (k.matches("canvas")) { try { outs.push({ output_type: "display_data", metadata: {}, data: { "image/png": k.toDataURL("image/png").split(",")[1], "text/plain": ["plot"] } }); } catch (x) { /* not readable */ } }
        else if (k.querySelector && k.querySelector("table")) { const t = k.querySelector("table"); outs.push({ output_type: "display_data", metadata: {}, data: { "text/html": src(t.outerHTML), "text/plain": src([...t.rows].map(r => [...r.cells].map(c => c.textContent).join("\t")).join("\n")) } }); }
        else if (k.querySelector && k.querySelector("svg")) { const g = k.querySelector("svg"); outs.push({ output_type: "display_data", metadata: {}, data: { "image/svg+xml": src(new XMLSerializer().serializeToString(g)), "text/plain": [(k.querySelector("figcaption") || {}).textContent || "graph"] } }); }
      }
      code(e._code, outs);
    }
    const kernel = { python: { kernelspec: { display_name: "Python 3", language: "python", name: "python3" }, language_info: { name: "python", file_extension: ".py", mimetype: "text/x-python" } },
      r: { kernelspec: { display_name: "R", language: "R", name: "ir" }, language_info: { name: "R", file_extension: ".r", mimetype: "text/x-r-source" } },
      stata: { kernelspec: { display_name: "Stata", language: "stata", name: "stata" }, language_info: { name: "stata", file_extension: ".do", mimetype: "text/x-stata" } },
      spss: { kernelspec: { display_name: "SPSS", language: "spss", name: "spss" }, language_info: { name: "spss", file_extension: ".sps", mimetype: "text/x-spss" } } }[m];
    return { cells, metadata: kernel, nbformat: 4, nbformat_minor: 5 };
  }
  function saveNotebook() {
    const nb = notebook(), ran = nb.cells.filter(c => c.cell_type === "code" && c.execution_count).length;
    if (!ran) { note.textContent = `Run something in ${MODES[mode].label} first; each run becomes a cell of the notebook.`; return; }
    const a = el("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(nb, null, 1)], { type: "application/x-ipynb+json" })); a.download = `${base()}-${mode}.ipynb`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    note.textContent = `Saved a notebook of ${ran} cell${ran === 1 ? "" : "s"} with their output.`;
  }
  function saveLog() {
    const t = [...log.querySelectorAll("pre")].map(p => (p.classList.contains("cd-cmd") ? (mode === "stata" ? ". " : "> ") + p.textContent : p.textContent)).join("\n\n");
    const a = el("a"); a.href = URL.createObjectURL(new Blob([t], { type: "text/plain" })); a.download = `${(T && T.name || "session").replace(/\.[^.]+$/, "")}-${mode}.log`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }
  function saveScript() { const a = el("a"); a.href = URL.createObjectURL(new Blob([box.value], { type: "text/plain" })); a.download = `${scriptName || base() + "-script"}.${MODES[mode].ext}`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }
  function build() {
    const root = $("#pane-code"); if (!root || built) return; built = true;
    root.innerHTML = `
<div class="cd-top"><div id="cd-modes" class="cd-modes" role="group" aria-label="Language">${Object.entries(MODES).map(([k, v]) => `<button type="button" data-m="${k}" aria-pressed="${k === mode}">${v.label}</button>`).join("")}</div>
<p id="cd-lead" class="cd-lead"></p></div>
<div class="cd-log" id="cd-log" aria-live="polite" tabindex="0" role="log" aria-label="Output"></div>
<div class="cd-chips" id="cd-chips" aria-label="Examples"></div>
<div class="cd-editor"><textarea id="cd-box" rows="5" spellcheck="false" autocomplete="off" autocapitalize="off" aria-label="Code"></textarea>
<div class="cd-bar"><span id="cd-note" role="status"></span><label class="cd-open" title="Open a .do, .sps, .R or .py file into the editor">Open script<input type="file" accept=".do,.ado,.sps,.r,.R,.py,.txt,.ipynb" hidden id="cd-file"></label><button type="button" id="cd-savescript" title="The code in the editor, as a .py, .R or .do file">Save script</button><button type="button" id="cd-savenb" title="Every run of this session as a Jupyter notebook, with its output">Save notebook</button><button type="button" id="cd-savelog">Save log</button><button type="button" id="cd-clear">Clear</button><kbd>⌘/Ctrl + Enter</kbd><button type="button" id="cd-run" class="primary">Run</button></div></div>`;
    log = $("#cd-log"); box = $("#cd-box"); runBtn = $("#cd-run"); note = $("#cd-note"); chips = $("#cd-chips");
    $$("#cd-modes button").forEach(b => { b.onclick = () => setMode(b.dataset.m); });
    runBtn.onclick = () => run(box.value);
    $("#cd-clear").onclick = () => log.replaceChildren(); $("#cd-savelog").onclick = saveLog; $("#cd-savescript").onclick = saveScript; $("#cd-savenb").onclick = saveNotebook;
    $("#cd-file").onchange = async e => { const f = e.target.files[0]; e.target.value = ""; if (!f) return; let t = await f.text(); if (/\.ipynb$/i.test(f.name)) { try { t = JSON.parse(t).cells.filter(c => c.cell_type === "code").map(c => (Array.isArray(c.source) ? c.source.join("") : c.source)).filter(c => c.trim()).join("\n\n# %%\n"); } catch (x) { /* as text */ } } const m = /\.(do|ado)$/i.test(f.name) ? "stata" : /\.sps$/i.test(f.name) ? "spss" : /\.r$/i.test(f.name) ? "r" : /\.(py|ipynb)$/i.test(f.name) ? "python" : mode; scriptName = f.name.replace(/\.[^.]+$/, ""); setMode(m); box.value = t; note.textContent = `Opened ${f.name}. Run it with Run.`; };
    $("#cd-file").setAttribute("accept", ".do,.ado,.sps,.r,.R,.py,.txt,.ipynb,text/x-python,text/x-python-script,text/plain,application/x-ipynb+json,application/json,application/octet-stream");
    let hi = -1;
    box.addEventListener("keydown", e => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); run(); return; }
      if (e.key === "ArrowUp" && !box.value.includes("\n") && history.length && box.selectionStart === 0) { e.preventDefault(); hi = hi < 0 ? history.length - 1 : Math.max(0, hi - 1); box.value = history[hi]; }
      else if (e.key === "ArrowDown" && hi >= 0 && !box.value.includes("\n")) { e.preventDefault(); hi = Math.min(history.length, hi + 1); box.value = hi >= history.length ? "" : history[hi]; if (hi >= history.length) hi = -1; }
      else if (e.key === "Tab" && !e.shiftKey) { e.preventDefault(); const s = box.selectionStart; box.setRangeText("  ", s, box.selectionEnd, "end"); }
    });
    setMode(mode);
  }
  const show = () => { build(); drawChips(); $("#cd-lead").textContent = lead(); };
  (function wire() { const t = $('#ptabs button[data-t="pane-code"]'); if (t) t.addEventListener("click", () => requestAnimationFrame(show)); })();
  /* a script file opened from the page while a table is open: into the editor, in its language, and run */
  async function openFile(f) {
    build(); let t = await f.text();
    if (/\.ipynb$/i.test(f.name)) { try { t = JSON.parse(t).cells.filter(c => c.cell_type === "code").map(c => (Array.isArray(c.source) ? c.source.join("") : String(c.source || ""))).map(c => c.split("\n").filter(l => !/^\s*[%!]/.test(l)).join("\n")).filter(c => c.trim()).join("\n\n# %%\n"); } catch (x) { /* shown as text */ } }
    scriptName = (f.name || "").replace(/\.[^.]+$/, "");
    setMode(/\.(do|ado)$/i.test(f.name) ? "stata" : /\.sps$/i.test(f.name) ? "spss" : /\.(r|rmd)$/i.test(f.name) ? "r" : "python"); box.value = t;
    /* an uploaded script is never run by itself: it waits in the editor until the person presses Run */
    note.textContent = `${f.name} is loaded and has not run. Read it, then press Run to run it on ${T.name} in this browser's sandbox (no internet, no files on your computer).`;
    runBtn.classList.add("cd-attention"); runBtn.focus({ preventScroll: true }); runBtn.addEventListener("click", () => runBtn.classList.remove("cd-attention"), { once: true });
  }
  return { show, openFile, notebook, cells: cellsOf, run: (code, m) => { build(); if (m) setMode(m); box.value = code; return run(code); }, mode: () => mode, setMode: m => { build(); setMode(m); } };
})();
