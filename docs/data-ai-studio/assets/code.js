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
    stata: { label: "Stata", ext: "do", hint: "Stata commands or a do-file. Ctrl/⌘+Enter runs the selection, or everything." },
    r: { label: "R", ext: "R", hint: "R code. The table is the data frame data. Ctrl/⌘+Enter runs the selection, or everything." },
    python: { label: "Python", ext: "py", hint: "Python with pandas. The table is df. Ctrl/⌘+Enter runs the selection, or everything." },
  };
  let mode = "stata", busy = false, built = false;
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
  function chart(into, g) {
    const kinds = { hist: "hist", scatter: "scatter", line: "line", bars: "bars", bar: "bars", strip: "strip" }, k = kinds[g.kind];
    if (!k || !Charts[k]) return;
    const box = el("figure", "cd-chart"); if (g.title) box.append(el("figcaption", "", g.title));
    const host = el("div", "chart"); box.append(host); into.append(box);
    try { Charts[k](host, k === "line" ? { ...g, x: g.x || "num" } : g); } catch (e) { host.textContent = "The graph could not be drawn."; }
  }
  function image(into, d) { const f = el("figure", "cd-fig"), i = el("img"); i.src = "data:image/png;base64," + d.png; i.alt = d.title || "Figure"; f.append(i); const a = el("a", "", "Save picture"); a.href = i.src; a.download = (d.title || "figure").replace(/[^\w -]+/g, "").trim().slice(0, 60) + ".png"; f.append(a); into.append(f); }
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
  /* ---------- Python ---------- */
  async function runPython(code, into) {
    const r = await Py.run(code, s => { note.textContent = s + "…"; });
    if (r.stdout) text(into, r.stdout);
    if (r.error) { text(into, r.error, "err"); return; }
    if (r.result !== undefined && r.result !== null) { if (r.result && r.result.columns) table(into, r.result); else text(into, typeof r.result === "string" ? r.result : JSON.stringify(r.result, null, 1)); }
    (r.display || []).forEach(d => d.type === "image" ? image(into, d) : (d.type === "chart" ? chart(into, { ...d, kind: d.kind === "bar" ? "bars" : d.kind }) : table(into, d, d.title)));
    if (!r.stdout && (r.result === undefined || r.result === null) && !(r.display || []).length && !r.table_changed) text(into, "(done)", "quiet");
    await adopt(into, r);
  }
  /* ---------- R (webR) ---------- */
  let R = null, rReady = null, rTable = null;
  function webR() {
    return rReady || (rReady = (async () => {
      note.textContent = "Starting R (first time only, about 25 MB)…";
      const { WebR, ChannelType } = await import("../vendor/webr/webr.mjs");
      R = new WebR({ baseUrl: new URL("vendor/webr/", document.baseURI).href, repoUrl: "https://repo.r-wasm.org/", channelType: ChannelType.PostMessage, interactive: false });
      await R.init();
      await R.evalRVoid('options(width = 100, digits = 7, warn = 1); Sys.setenv(LANG = "en")');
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
    await webR(); await sendTable();
    note.textContent = "Running…";
    const sh = await new R.Shelter();
    try {
      const w = Math.min(900, Math.max(480, log.clientWidth - 40));
      const res = await sh.captureR(code, { withAutoprint: true, captureStreams: true, captureConditions: false, captureGraphics: { width: w, height: Math.round(w * 0.6), bg: "white" } });
      let buf = "", err = false;
      const flush = () => { if (buf) text(into, buf.replace(/\n$/, ""), err ? "err" : ""); buf = ""; };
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
    const into = entry(mode === "stata" ? null : s.trim()); const t0 = performance.now();
    try {
      if (mode === "stata") await runStata(s, into); else if (mode === "r") await runR(s, into); else await runPython(s, into);
      note.textContent = `Done in ${((performance.now() - t0) / 1000).toFixed(1)} s.`;
    } catch (e) { text(into, e.message || String(e), "err"); note.textContent = ""; }
    finally { busy = false; runBtn.disabled = false; log.scrollTop = log.scrollHeight; }
  }
  function setMode(m) {
    scripts[mode] = box.value; mode = m; box.value = scripts[m];
    $$("#cd-modes button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.m === m)));
    box.placeholder = MODES[m].hint; $("#cd-lead").textContent = lead(); drawChips(); box.focus();
    if (m === "r" && !rReady) note.textContent = "R starts the first time you run something (about 25 MB, then kept by the browser).";
  }
  const lead = () => mode === "stata" ? "Stata commands run on the open table in this browser: summarize, tabulate, regress, logit, ttest, generate, egen, collapse, graphs and more (type help)." : mode === "r" ? "Real R, running in this browser (webR). The open table is the data frame data. Plots appear below." : "Python with pandas, statsmodels and scikit-learn. The open table is df; change df to change the table.";
  function saveLog() {
    const t = [...log.querySelectorAll("pre")].map(p => (p.classList.contains("cd-cmd") ? (mode === "stata" ? ". " : "> ") + p.textContent : p.textContent)).join("\n\n");
    const a = el("a"); a.href = URL.createObjectURL(new Blob([t], { type: "text/plain" })); a.download = `${(T && T.name || "session").replace(/\.[^.]+$/, "")}-${mode}.log`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }
  function saveScript() { const a = el("a"); a.href = URL.createObjectURL(new Blob([box.value], { type: "text/plain" })); a.download = `script.${MODES[mode].ext}`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }
  function build() {
    const root = $("#pane-code"); if (!root || built) return; built = true;
    root.innerHTML = `
<div class="cd-top"><div id="cd-modes" class="cd-modes" role="group" aria-label="Language">${Object.entries(MODES).map(([k, v]) => `<button type="button" data-m="${k}" aria-pressed="${k === mode}">${v.label}</button>`).join("")}</div>
<p id="cd-lead" class="cd-lead"></p></div>
<div class="cd-log" id="cd-log" aria-live="polite" tabindex="0" role="log" aria-label="Output"></div>
<div class="cd-chips" id="cd-chips" aria-label="Examples"></div>
<div class="cd-editor"><textarea id="cd-box" rows="5" spellcheck="false" autocomplete="off" autocapitalize="off" aria-label="Code"></textarea>
<div class="cd-bar"><span id="cd-note" role="status"></span><label class="cd-open" title="Open a .do, .R or .py file into the editor">Open script<input type="file" accept=".do,.ado,.r,.R,.py,.txt,.ipynb" hidden id="cd-file"></label><button type="button" id="cd-savescript">Save script</button><button type="button" id="cd-savelog">Save log</button><button type="button" id="cd-clear">Clear</button><kbd>⌘/Ctrl + Enter</kbd><button type="button" id="cd-run" class="primary">Run</button></div></div>`;
    log = $("#cd-log"); box = $("#cd-box"); runBtn = $("#cd-run"); note = $("#cd-note"); chips = $("#cd-chips");
    $$("#cd-modes button").forEach(b => { b.onclick = () => setMode(b.dataset.m); });
    runBtn.onclick = () => run(box.value);
    $("#cd-clear").onclick = () => log.replaceChildren(); $("#cd-savelog").onclick = saveLog; $("#cd-savescript").onclick = saveScript;
    $("#cd-file").onchange = async e => { const f = e.target.files[0]; e.target.value = ""; if (!f) return; let t = await f.text(); if (/\.ipynb$/i.test(f.name)) { try { t = JSON.parse(t).cells.filter(c => c.cell_type === "code").map(c => (Array.isArray(c.source) ? c.source.join("") : c.source)).join("\n\n"); } catch (x) { /* as text */ } } const m = /\.(do|ado)$/i.test(f.name) ? "stata" : /\.r$/i.test(f.name) ? "r" : /\.(py|ipynb)$/i.test(f.name) ? "python" : mode; setMode(m); box.value = t; note.textContent = `Opened ${f.name}. Run it with Run.`; };
    $("#cd-file").setAttribute("accept", ".do,.ado,.r,.R,.py,.txt,.ipynb,text/x-python,text/x-python-script,text/plain,application/x-ipynb+json,application/json,application/octet-stream");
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
    if (/\.ipynb$/i.test(f.name)) { try { t = JSON.parse(t).cells.filter(c => c.cell_type === "code").map(c => (Array.isArray(c.source) ? c.source.join("") : c.source)).filter(c => c.trim()).map(c => c.split("\n").filter(l => !/^\s*[%!]/.test(l)).join("\n")).join("\n\n"); } catch (x) { /* shown as text */ } }
    setMode(/\.(do|ado)$/i.test(f.name) ? "stata" : /\.(r|rmd)$/i.test(f.name) ? "r" : "python"); box.value = t; note.textContent = `Running ${f.name} on ${T.name}…`;
    return run(t);
  }
  return { show, openFile, run: (code, m) => { build(); if (m) setMode(m); box.value = code; return run(code); }, mode: () => mode, setMode: m => { build(); setMode(m); } };
})();
