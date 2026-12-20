/* Data AI Studio: the Sheet tab, a spreadsheet over the open table.

   Every cell can be typed over or given a formula (formula.js: =SUM(B:B), =IF(…), =VLOOKUP(…), =[price]*[units]).
   Columns can be added, renamed, removed, sorted and filtered; a formula fills down a whole column in one step and is kept
   as one formula for the column, so a 500,000-row table stays quick. Only the rows on screen are drawn. Copy and paste
   work with Excel and Google Sheets (tab-separated text). Undo and redo, a pivot table, CSV and Excel downloads (Excel
   keeps the formulas), and "Use as the table" hands the result to the chat and the other tabs.
   Needs core.js ($, el), analyse.js (T, open, shown, saveRows, status) and formula.js. Sets Sheet. */
const Sheet = (() => {
  const RH = 28, CW = 132, RW = 64, MAXUNDO = 40;
  let src = null;                       // the T this sheet was made from
  let names = [], vals = [], colF = [], cells = new Map(), widths = [];
  let memo = new Map(), colDone = [], evalStack = new Set();
  let view = null;                      // row order shown (filters), or null for all rows in order
  let filters = [], showFilters = false;
  let sel = { r: 0, c: 0, r2: 0, c2: 0 }, editing = null, dirty = false;
  const undos = [], redos = [];
  const k = (r, c) => r + ":" + c;
  const nRows = () => (vals[0] ? vals[0].length : 0), nCols = () => names.length;
  const L = Formula.letters;

  /* ---------------- the model ---------------- */
  function load() {
    src = T; names = T.cols.map(c => c.name); widths = names.map(n => Math.max(96, Math.min(220, 40 + n.length * 7.5)));
    vals = T.cols.map(c => { const a = new Array(T.n); for (let i = 0; i < T.n; i++) { const v = c.kind === "num" ? c.v[i] : c.kind === "date" ? c.v[i] : c.v[i]; a[i] = c.kind === "num" ? (isNaN(v) ? null : v) : c.kind === "date" ? (isNaN(v) ? null : dateText(v)) : v; } return a; });
    colF = names.map(() => null); cells = new Map(); filters = names.map(() => ""); view = null;
    undos.length = 0; redos.length = 0; dirty = false; sel = { r: 0, c: 0, r2: 0, c2: 0 }; invalidate();
  }
  const colIndex = name => { const s = String(name).trim().toLowerCase(); let i = names.findIndex(n => n.toLowerCase() === s); if (i < 0) i = names.findIndex(n => n.toLowerCase().replace(/[^a-z0-9]+/g, "_") === s.replace(/[^a-z0-9]+/g, "_")); return i; };
  function invalidate() { memo = new Map(); colDone = names.map(() => -1); }
  const ctx = { get: (r, c) => value(r, c), rows: nRows, cols: nCols, colIndex };
  function value(r, c) {
    if (r < 0 || c < 0 || r >= nRows() || c >= nCols()) return null;
    const key = k(r, c), own = cells.get(key);
    const tree = own ? own.tree : colF[c] ? colF[c].tree : null;
    if (!tree) return vals[c][r];
    if (memo.has(key)) return memo.get(key);
    if (!own && colF[c] && colDone[c] < r - 1) { for (let i = colDone[c] + 1; i < r; i++) value(i, c); }   // a filled column runs top down, so running totals do not recurse deep
    if (evalStack.has(key)) return Formula.E.circ;
    evalStack.add(key);
    let v; try { v = Formula.evaluate(tree, r, c, ctx); } finally { evalStack.delete(key); }
    memo.set(key, v); if (!own && colF[c] && r === colDone[c] + 1) colDone[c] = r;
    return v;
  }
  const formulaAt = (r, c) => { const own = cells.get(k(r, c)); const f = own || colF[c]; return f ? Formula.text(f.tree, r, c) : null; };
  function parseInput(text) {
    const s = String(text);
    if (s.trim() === "") return { v: null };
    if (/^=/.test(s.trim()) && s.trim().length > 1) return { f: s.trim() };
    const t = s.trim().replace(/,(?=\d{3}\b)/g, "");
    if (/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t) && !/^[-+]?0\d/.test(t)) return { v: parseFloat(t) };
    if (/^[-+]?(\d+\.?\d*|\.\d+)%$/.test(t)) return { v: parseFloat(t) / 100 };
    if (/^(true|false)$/i.test(t)) return { v: /^true$/i.test(t) };
    return { v: s };
  }
  /* one cell as it stands, for undo */
  const snapCell = (r, c) => ({ r, c, v: vals[c][r], own: cells.get(k(r, c)) || null });
  function putCell(r, c, input) {
    const p = parseInput(input);
    if (p.f) { const tree = Formula.parse(p.f, r, c, colIndex); cells.set(k(r, c), { tree }); }
    else { cells.delete(k(r, c)); vals[c][r] = p.v; if (colF[c]) cells.set(k(r, c), { tree: { k: p.v === null ? "blank" : typeof p.v === "number" ? "num" : typeof p.v === "boolean" ? "bool" : "str", v: p.v } }); }
  }
  function restoreCell(s) { vals[s.c][s.r] = s.v; if (s.own) cells.set(k(s.r, s.c), s.own); else cells.delete(k(s.r, s.c)); }
  const snapAll = () => ({ names: names.slice(), widths: widths.slice(), vals: vals.map(a => a.slice()), colF: colF.slice(), cells: new Map(cells), filters: filters.slice(), view: view && view.slice() });
  function restoreAll(s) { names = s.names; widths = s.widths; vals = s.vals; colF = s.colF; cells = s.cells; filters = s.filters; view = s.view; }
  function record(op) { undos.push(op); if (undos.length > MAXUNDO) undos.shift(); redos.length = 0; dirty = true; }
  function change(fn, label) {                                           // a change to many cells or to the layout: saved whole for undo
    const before = snapAll();
    try { fn(); } catch (e) { restoreAll(before); throw e; }
    record({ kind: "all", before, after: null, label }); invalidate(); applyFilters(); draw();
  }
  function changeCells(list, fn, label) {
    const before = list.map(([r, c]) => snapCell(r, c));
    try { fn(); } catch (e) { before.forEach(restoreCell); throw e; }
    record({ kind: "cells", before, after: list.map(([r, c]) => snapCell(r, c)), label }); invalidate(); applyFilters(); draw();
  }
  function undo() { const op = undos.pop(); if (!op) return; if (op.kind === "all") { op.after = snapAll(); restoreAll(op.before); } else op.before.forEach(restoreCell); redos.push(op); invalidate(); applyFilters(); draw(); say(`Undone: ${op.label}.`); }
  function redo() { const op = redos.pop(); if (!op) return; if (op.kind === "all") { op.before = snapAll(); restoreAll(op.after); } else op.after.forEach(restoreCell); undos.push(op); invalidate(); applyFilters(); draw(); say(`Redone: ${op.label}.`); }

  /* ---------------- filters ---------------- */
  /* ">100", "<=5", "=East", "<>East", "East" (contains), "a*" (wildcard), "empty", "not empty" */
  function test(spec) {
    const s = spec.trim(); if (!s) return null;
    if (/^empty$/i.test(s)) return v => v === null || v === "";
    if (/^not empty$/i.test(s)) return v => !(v === null || v === "");
    const m = /^(<=|>=|<>|!=|=|<|>)\s*(.*)$/.exec(s);
    if (m) { const op = m[1] === "!=" ? "<>" : m[1], rhs = m[2], n = Formula.num(rhs), isN = rhs !== "" && !Formula.isErr(n);
      return v => { if (v === null || v === "") return op === "<>" ? rhs !== "" : rhs === "" && op === "="; const x = isN ? Formula.num(v) : Formula.str(v).toLowerCase(), y = isN ? n : rhs.toLowerCase(); if (Formula.isErr(x)) return op === "<>"; return op === "=" ? x === y : op === "<>" ? x !== y : op === "<" ? x < y : op === ">" ? x > y : op === "<=" ? x <= y : x >= y; }; }
    if (/[*?]/.test(s)) { const re = new RegExp("^" + s.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".") + "$", "i"); return v => re.test(Formula.str(v)); }
    const low = s.toLowerCase(); return v => Formula.str(v).toLowerCase().includes(low);
  }
  function applyFilters() {
    const tests = filters.map(test), on = tests.map((t, c) => [t, c]).filter(([t]) => t);
    if (!on.length) { view = null; return; }
    const keep = []; for (let r = 0; r < nRows(); r++) { let ok = true; for (const [t, c] of on) if (!t(display(value(r, c)))) { ok = false; break; } if (ok) keep.push(r); }
    view = keep;
  }
  const display = v => (Formula.isErr(v) ? v.code : v);
  const shownRows = () => (view ? view.length : nRows());
  const rowAt = i => (view ? view[i] : i);

  /* ---------------- drawing (only the rows on screen) ---------------- */
  let root, grid, body, head, inner, nameBox, fx, foot, msg, filterRow;
  const fmtCell = v => { if (v === null || v === undefined) return ""; if (Formula.isErr(v)) return v.code; if (typeof v === "number") return Formula.fmt(v); if (typeof v === "boolean") return v ? "TRUE" : "FALSE"; return String(v); };
  function draw() {
    if (!root || root.hidden) return;
    const W = widths.reduce((s, w) => s + w, RW);
    inner.style.height = (shownRows() * RH + RH * (showFilters ? 2 : 1)) + "px"; inner.style.width = W + "px";
    head.replaceChildren(); const hr = el("div", "sh-hrow"); hr.style.width = W + "px";
    const corner = el("div", "sh-corner"); corner.title = "Select all"; corner.onclick = () => { sel = { r: 0, c: 0, r2: shownRows() - 1, c2: nCols() - 1 }; draw(); grid.focus(); }; hr.append(corner);
    names.forEach((n, c) => {
      const h = el("div", "sh-h" + (c >= Math.min(sel.c, sel.c2) && c <= Math.max(sel.c, sel.c2) ? " on" : "") + (colF[c] ? " calc" : ""));
      h.style.width = widths[c] + "px"; h.dataset.c = c;
      h.append(el("span", "sh-l", L(c)), el("span", "sh-n", n)); h.title = `${L(c)} · ${n}${colF[c] ? " · " + formulaAt(0, c) + " (whole column)" : ""}`;
      h.onclick = e => { if (e.target.closest(".sh-grip")) return; sel = e.shiftKey ? { ...sel, r: 0, r2: shownRows() - 1, c2: c } : { r: 0, c, r2: shownRows() - 1, c2: c }; draw(); grid.focus(); };
      h.ondblclick = () => rename(c);
      const grip = el("span", "sh-grip"); grip.onpointerdown = e => resize(e, c); h.append(grip);
      hr.append(h);
    });
    head.append(hr);
    if (showFilters) {
      const fr = el("div", "sh-frow"); fr.style.width = W + "px"; fr.append(el("div", "sh-corner f", "Filter"));
      names.forEach((n, c) => { const i = el("input", "sh-f"); i.style.width = widths[c] + "px"; i.value = filters[c] || ""; i.placeholder = "filter"; i.setAttribute("aria-label", `Filter ${n}`); i.title = 'Examples: >100, <=5, =East, <>East, East (contains), A* , empty'; i.oninput = () => { filters[c] = i.value; clearTimeout(i._t); i._t = setTimeout(() => { applyFilters(); sel.r = Math.min(sel.r, Math.max(0, shownRows() - 1)); sel.r2 = sel.r; draw(); }, 180); }; i.onkeydown = e => e.stopPropagation(); fr.append(i); });
      head.append(fr); filterRow = fr;
      const active = document.activeElement && document.activeElement.classList.contains("sh-f") ? [...document.querySelectorAll(".sh-f")].indexOf(document.activeElement) : -1;
      if (active >= 0) requestAnimationFrame(() => { const x = fr.querySelectorAll(".sh-f")[active]; if (x) { x.focus(); x.setSelectionRange(x.value.length, x.value.length); } });
    }
    const top = grid.scrollTop, hH = RH * (showFilters ? 2 : 1), first = Math.max(0, Math.floor(top / RH) - 4), last = Math.min(shownRows(), Math.ceil((top + grid.clientHeight) / RH) + 4);
    body.style.top = (hH + first * RH) + "px"; body.style.width = W + "px";
    const r1 = Math.min(sel.r, sel.r2), r2 = Math.max(sel.r, sel.r2), c1 = Math.min(sel.c, sel.c2), c2 = Math.max(sel.c, sel.c2);
    const frag = document.createDocumentFragment();
    for (let i = first; i < last; i++) {
      const r = rowAt(i), row = el("div", "sh-row"); row.style.height = RH + "px";
      const rh = el("div", "sh-rh" + (i >= r1 && i <= r2 ? " on" : ""), String(r + 1)); rh.onclick = e => { sel = e.shiftKey ? { ...sel, c: 0, r2: i, c2: nCols() - 1 } : { r: i, c: 0, r2: i, c2: nCols() - 1 }; draw(); grid.focus(); }; row.append(rh);
      for (let c = 0; c < nCols(); c++) {
        const v = value(r, c), d = el("div", "sh-c"); d.style.width = widths[c] + "px";
        d.textContent = fmtCell(v);
        if (typeof v === "number") d.classList.add("num"); if (Formula.isErr(v)) { d.classList.add("err"); d.title = v.why || v.code; }
        if (cells.has(k(r, c)) || colF[c]) d.classList.add("f");
        if (i >= r1 && i <= r2 && c >= c1 && c <= c2) d.classList.add("in");
        if (i === sel.r && c === sel.c) d.classList.add("cur");
        d.dataset.i = i; d.dataset.c = c; row.append(d);
      }
      frag.append(row);
    }
    body.replaceChildren(frag);
    // name box, formula bar and the totals of the selection
    const r = rowAt(sel.r);
    nameBox.value = sel.r === sel.r2 && sel.c === sel.c2 ? `${L(sel.c)}${r + 1}` : `${L(c1)}${rowAt(r1) + 1}:${L(c2)}${rowAt(r2) + 1}`;
    if (document.activeElement !== fx) { const f = r !== undefined ? formulaAt(r, sel.c) : null; fx.value = f || (r !== undefined ? fmtCell(vals[sel.c] ? (cells.get(k(r, sel.c)) ? value(r, sel.c) : vals[sel.c][r]) : "") : ""); }
    totals(r1, r2, c1, c2);
    $("#sh-undo").disabled = !undos.length; $("#sh-redo").disabled = !redos.length;
    $("#sh-apply").disabled = !dirty;
    $("#sh-count").textContent = `${shownRows().toLocaleString("en-US")}${view ? " of " + nRows().toLocaleString("en-US") : ""} rows · ${nCols()} columns${dirty ? " · changed" : ""}`;
  }
  function totals(r1, r2, c1, c2) {
    const cellsN = (r2 - r1 + 1) * (c2 - c1 + 1);
    if (cellsN < 2) { foot.textContent = ""; return; }
    let s = 0, n = 0, cnt = 0, lo = Infinity, hi = -Infinity; const cap = 2e6;
    if (cellsN > cap) { foot.textContent = `${cellsN.toLocaleString("en-US")} cells selected`; return; }
    for (let i = r1; i <= r2; i++) for (let c = c1; c <= c2; c++) { const v = value(rowAt(i), c); if (v !== null && v !== "") cnt++; if (typeof v === "number" && isFinite(v)) { s += v; n++; if (v < lo) lo = v; if (v > hi) hi = v; } }
    foot.textContent = n ? `Sum ${Formula.fmt(s)} · Average ${Formula.fmt(s / n)} · Count ${cnt.toLocaleString("en-US")} · Min ${Formula.fmt(lo)} · Max ${Formula.fmt(hi)}` : `Count ${cnt.toLocaleString("en-US")}`;
  }
  let sayT = 0; function say(t, bad) { msg.textContent = t || ""; msg.classList.toggle("bad", !!bad); clearTimeout(sayT); if (t && !bad) sayT = setTimeout(() => { msg.textContent = ""; }, 6000); }
  function scrollTo(i, c) {
    const hH = RH * (showFilters ? 2 : 1), y = i * RH, x = widths.slice(0, c).reduce((s, w) => s + w, 0);
    if (y < grid.scrollTop) grid.scrollTop = y; else if (y + RH > grid.scrollTop + grid.clientHeight - hH) grid.scrollTop = y + RH - grid.clientHeight + hH;
    if (x < grid.scrollLeft) grid.scrollLeft = x; else if (x + widths[c] + RW > grid.scrollLeft + grid.clientWidth) grid.scrollLeft = x + widths[c] + RW - grid.clientWidth;
  }
  function resize(e, c) {
    e.preventDefault(); e.stopPropagation(); const x0 = e.clientX, w0 = widths[c];
    const mv = ev => { widths[c] = Math.max(48, Math.min(600, w0 + ev.clientX - x0)); draw(); };
    const up = () => { removeEventListener("pointermove", mv); removeEventListener("pointerup", up); };
    addEventListener("pointermove", mv); addEventListener("pointerup", up);
  }

  /* ---------------- editing ---------------- */
  function startEdit(initial) {
    if (!shownRows()) return;
    const r = rowAt(sel.r), c = sel.c; scrollTo(sel.r, sel.c); draw();
    const cell = body.querySelector(`.sh-c[data-i="${sel.r}"][data-c="${c}"]`); if (!cell) return;
    const box = el("input", "sh-edit"); box.value = initial !== undefined ? initial : formulaAt(r, c) || fmtCell(cells.get(k(r, c)) ? value(r, c) : vals[c][r]);
    const rect = cell.getBoundingClientRect(), host = grid.getBoundingClientRect();
    Object.assign(box.style, { left: (rect.left - host.left + grid.scrollLeft) + "px", top: (rect.top - host.top + grid.scrollTop) + "px", width: Math.max(rect.width, 160) + "px", height: RH + "px" });
    inner.append(box); box.focus(); if (initial === undefined) box.select();
    editing = { box, r, c };
    box.onkeydown = e => {
      if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); if (commit(box.value)) move(e.key === "Tab" ? 0 : e.shiftKey ? -1 : 1, e.key === "Tab" ? (e.shiftKey ? -1 : 1) : 0); }
      else if (e.key === "Escape") { e.preventDefault(); cancel(); }
      e.stopPropagation();
    };
    box.onblur = () => { if (editing && editing.box === box) commit(box.value); };
  }
  function cancel() { if (!editing) return; const b = editing.box; editing = null; b.remove(); grid.focus(); draw(); }
  function commit(text) {
    if (!editing) return true;
    const { box, r, c } = editing;
    const before = formulaAt(r, c) || fmtCell(cells.get(k(r, c)) ? value(r, c) : vals[c][r]);
    if (text === before) { cancel(); return true; }
    try { changeCells([[r, c]], () => putCell(r, c, text), `${L(c)}${r + 1}`); }
    catch (e) { say(e.message || "That formula could not be read.", true); box.focus(); return false; }
    editing = null; box.remove(); grid.focus(); say(""); return true;
  }
  function move(dr, dc, extend) {
    const R = shownRows() - 1, C = nCols() - 1;
    if (extend) { sel.r2 = Math.max(0, Math.min(R, sel.r2 + dr)); sel.c2 = Math.max(0, Math.min(C, sel.c2 + dc)); scrollTo(sel.r2, sel.c2); }
    else { sel.r = Math.max(0, Math.min(R, sel.r + dr)); sel.c = Math.max(0, Math.min(C, sel.c + dc)); sel.r2 = sel.r; sel.c2 = sel.c; scrollTo(sel.r, sel.c); }
    draw();
  }
  const range = () => ({ r1: Math.min(sel.r, sel.r2), r2: Math.max(sel.r, sel.r2), c1: Math.min(sel.c, sel.c2), c2: Math.max(sel.c, sel.c2) });
  function clearSel() {
    const { r1, r2, c1, c2 } = range(), list = [];
    for (let i = r1; i <= r2; i++) for (let c = c1; c <= c2; c++) list.push([rowAt(i), c]);
    if (list.length > 200000) return change(() => list.forEach(([r, c]) => putCell(r, c, "")), "clear");
    changeCells(list, () => list.forEach(([r, c]) => putCell(r, c, "")), "clear");
  }
  function copyText() {
    const { r1, r2, c1, c2 } = range(), lines = [];
    if ((r2 - r1 + 1) * (c2 - c1 + 1) > 2e6) { say("That is too many cells to copy at once. Use Download instead.", true); return null; }
    for (let i = r1; i <= r2; i++) { const row = []; for (let c = c1; c <= c2; c++) { const s = fmtCell(value(rowAt(i), c)); row.push(/[\t\n"]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s); } lines.push(row.join("\t")); }
    return lines.join("\n");
  }
  function parseTSV(t) { const rows = []; let row = [], cur = "", q = false; for (let i = 0; i < t.length; i++) { const ch = t[i]; if (q) { if (ch === '"') { if (t[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += ch; } else if (ch === '"' && cur === "") q = true; else if (ch === "\t") { row.push(cur); cur = ""; } else if (ch === "\n" || ch === "\r") { if (ch === "\r" && t[i + 1] === "\n") i++; row.push(cur); rows.push(row); row = []; cur = ""; } else cur += ch; } if (cur !== "" || row.length) { row.push(cur); rows.push(row); } return rows; }
  function paste(text) {
    const rows = parseTSV(text.replace(/\n$/, "")); if (!rows.length) return;
    const r0 = sel.r, c0 = sel.c, need = r0 + rows.length - shownRows(), wide = Math.max(...rows.map(r => r.length));
    change(() => {
      if (need > 0 && !view) for (let j = 0; j < nCols(); j++) for (let n = 0; n < need; n++) vals[j].push(null);
      for (let n = nCols(); n < c0 + wide; n++) addColumnRaw(uniqueName("Column " + L(n)));
      rows.forEach((row, i) => { if (r0 + i >= shownRows()) return; row.forEach((t, j) => putCell(rowAt(r0 + i), c0 + j, t)); });
    }, "paste");
    sel.r2 = Math.min(shownRows() - 1, r0 + rows.length - 1); sel.c2 = Math.min(nCols() - 1, c0 + wide - 1); draw();
    say(`Pasted ${rows.length.toLocaleString("en-US")} × ${wide} cells.`);
  }

  /* ---------------- columns and rows ---------------- */
  function uniqueName(base) { let n = base, i = 2; while (names.some(x => x.toLowerCase() === n.toLowerCase())) n = `${base} ${i++}`; return n; }
  function addColumnRaw(name, at = nCols()) { names.splice(at, 0, name); widths.splice(at, 0, CW); vals.splice(at, 0, new Array(nRows()).fill(null)); colF.splice(at, 0, null); filters.splice(at, 0, "");
    if (at < nCols() - 1) { const moved = new Map(); for (const [key, x] of cells) { const [r, c] = key.split(":").map(Number); moved.set(k(r, c >= at ? c + 1 : c), x); } cells = moved; } }
  function addColumn() {
    const name = prompt("Name of the new column:", uniqueName("New column")); if (name === null) return;
    const f = prompt('Formula for every row (optional), for example  =[price]*[units]  or  =IF(B1>100,"high","low"). Leave empty for a blank column.', "");
    if (f === null) return;
    try {
      change(() => { const at = Math.max(sel.c, sel.c2) + 1; addColumnRaw(uniqueName(name.trim() || "New column"), at); if (f.trim()) colF[at] = { tree: Formula.parse(f.trim().startsWith("=") ? f.trim() : "=" + f.trim(), 0, at, colIndex) }; sel = { r: 0, c: at, r2: 0, c2: at }; }, "add column");
      say(f.trim() ? `Added ${names[sel.c]}: ${formulaAt(0, sel.c)} in every row.` : `Added ${names[sel.c]}.`);
    } catch (e) { say(e.message, true); }
  }
  function rename(c) { const n = prompt("Rename column " + L(c) + ":", names[c]); if (n === null || !n.trim() || n.trim() === names[c]) return; if (names.some((x, i) => i !== c && x.toLowerCase() === n.trim().toLowerCase())) return say(`There is already a column called ${n.trim()}.`, true); change(() => { names[c] = n.trim(); }, "rename"); }
  function deleteColumns() {
    const { c1, c2 } = range(); if (!confirm(`Delete ${c2 > c1 ? `columns ${L(c1)} to ${L(c2)}` : `column ${L(c1)} (${names[c1]})`}? Formulas that use ${c2 > c1 ? "them" : "it"} will show #REF!.`)) return;
    change(() => {
      const gone = c2 - c1 + 1; names.splice(c1, gone); widths.splice(c1, gone); vals.splice(c1, gone); colF.splice(c1, gone); filters.splice(c1, gone);
      const moved = new Map(); for (const [key, x] of cells) { const [r, c] = key.split(":").map(Number); if (c < c1) moved.set(key, x); else if (c > c2) moved.set(k(r, c - gone), x); } cells = moved;
      sel = { r: sel.r, c: Math.min(c1, nCols() - 1), r2: sel.r, c2: Math.min(c1, nCols() - 1) };
    }, "delete column");
  }
  function addRow() { change(() => { for (const a of vals) a.push(null); filters = filters.map(() => ""); view = null; }, "add row"); sel = { r: nRows() - 1, c: 0, r2: nRows() - 1, c2: 0 }; scrollTo(sel.r, 0); draw(); }
  function deleteRows() {
    const { r1, r2 } = range(), rows = new Set(); for (let i = r1; i <= r2; i++) rows.add(rowAt(i));
    if (!confirm(`Delete ${rows.size.toLocaleString("en-US")} row${rows.size > 1 ? "s" : ""}?`)) return;
    change(() => { materialise(); const keep = []; for (let r = 0; r < nRows(); r++) if (!rows.has(r)) keep.push(r); permute(keep); }, "delete rows");
    sel = { r: Math.min(r1, shownRows() - 1), c: sel.c, r2: Math.min(r1, shownRows() - 1), c2: sel.c }; draw();
  }
  /* rows in a new order (sorting, deleting): per-cell formulas are turned into values first, as their references would move */
  function materialise() { for (const [key, x] of [...cells]) { const [r, c] = key.split(":").map(Number); const v = value(r, c); vals[c][r] = Formula.isErr(v) ? v.code : v; cells.delete(key); } }
  function permute(order) { vals = vals.map(a => order.map(r => a[r])); invalidate(); }
  function sort(desc) {
    const c = sel.c; const col = []; for (let r = 0; r < nRows(); r++) col.push(value(r, c));
    const hadCells = cells.size > 0;
    change(() => {
      for (let j = 0; j < nCols(); j++) if (colF[j] && Formula.refsRow(colF[j].tree).some(x => !x.rabs && x.r !== 0)) { for (let r = 0; r < nRows(); r++) { const v = value(r, j); vals[j][r] = Formula.isErr(v) ? v.code : v; } colF[j] = null; }   // a running total depends on row order: keep its values
      materialise();
      const idx = col.map((_, i) => i), key = v => (v === null || v === "" || Formula.isErr(v) ? null : v);
      idx.sort((a, b) => { const x = key(col[a]), y = key(col[b]); if (x === null) return y === null ? a - b : 1; if (y === null) return -1; const nx = typeof x === "number", ny = typeof y === "number"; let d = nx && ny ? x - y : nx ? -1 : ny ? 1 : String(x).localeCompare(String(y), undefined, { numeric: true, sensitivity: "base" }); if (desc) d = -d; return d || a - b; });
      permute(idx);
    }, "sort");
    say(`Sorted by ${names[c]}, ${desc ? "largest or Z first" : "smallest or A first"}.${hadCells ? " Single-cell formulas were kept as values." : ""}`);
  }
  function fillDown() {
    const { r1, r2, c1, c2 } = range(); const whole = r1 === 0 && r2 === shownRows() - 1 && !view;
    const cols = []; for (let c = c1; c <= c2; c++) cols.push(c);
    const srcR = rowAt(r1);
    change(() => {
      for (const c of cols) {
        const own = cells.get(k(srcR, c)), f = own ? own.tree : colF[c] ? colF[c].tree : null;
        if (whole && f) { colF[c] = { tree: f }; for (const key of [...cells.keys()]) if (key.endsWith(":" + c)) cells.delete(key); continue; }
        for (let i = r1 + 1; i <= r2; i++) { const r = rowAt(i); if (f) cells.set(k(r, c), { tree: f }); else { cells.delete(k(r, c)); vals[c][r] = vals[c][srcR]; } }
      }
    }, "fill down");
    say(whole ? `Filled ${cols.map(c => L(c)).join(", ")} down all ${nRows().toLocaleString("en-US")} rows.` : `Filled down ${r2 - r1} rows.`);
  }
  function findNext() {
    const q = prompt("Find:", findNext.last || ""); if (!q) return; findNext.last = q; const low = q.toLowerCase();
    const start = sel.r * nCols() + sel.c + 1, total = shownRows() * nCols();
    for (let s = 0; s < total; s++) { const p = (start + s) % total, i = Math.floor(p / nCols()), c = p % nCols(); if (fmtCell(value(rowAt(i), c)).toLowerCase().includes(low)) { sel = { r: i, c, r2: i, c2: c }; scrollTo(i, c); draw(); return; } }
    say(`"${q}" was not found.`, true);
  }

  /* ---------------- the result ---------------- */
  function table(all = true) {
    const rows = []; const n = all ? nRows() : shownRows();
    for (let i = 0; i < n; i++) { const r = all ? i : rowAt(i), row = new Array(nCols()); for (let c = 0; c < nCols(); c++) { const v = value(r, c); row[c] = Formula.isErr(v) ? null : v === "" ? null : v; } rows.push(row); }
    return { columns: names.slice(), rows };
  }
  async function apply() {
    const t = table(true), errs = countErrors();
    await open({ name: src.name, size: src.bytes || 0 }, { table: { ...t, name: src.name, format: src.format, notes: [`Edited in the Sheet tab${errs ? `; ${errs} cell${errs > 1 ? "s" : ""} with an error became empty` : ""}.`], labels: {} }, edited: true, keepChat: true });
    if (typeof Py !== "undefined" && Py.adopt) { /* the Python engine reloads the new table on its next run */ }
    src = T; dirty = false; load(); draw(); say("The chat, Explore and SQL now use this version of the table.");
  }
  function countErrors() { let n = 0; for (let c = 0; c < nCols(); c++) if (colF[c] || [...cells.keys()].some(x => x.endsWith(":" + c))) for (let r = 0; r < nRows(); r++) if (Formula.isErr(value(r, c))) n++; return n; }
  async function download(kind) {
    const base = (src.name || "sheet").replace(/\.[^.]+$/, "") + "-sheet";
    if (kind !== "xlsx") { const t = table(false); return saveRows(t.columns, t.rows, base, kind); }
    if (typeof XLSX === "undefined") await new Promise((ok, no) => { const s = document.createElement("script"); s.src = "vendor/xlsx.full.min.js"; s.onload = ok; s.onerror = () => no(new Error("The Excel writer could not be loaded.")); document.head.append(s); });
    const aoa = [names.slice()], n = nRows();
    if (n > 1048575) return say("Excel sheets hold at most 1,048,575 rows. Download CSV instead.", true);
    for (let r = 0; r < n; r++) { const row = []; for (let c = 0; c < nCols(); c++) { const v = value(r, c); row.push(Formula.isErr(v) ? null : v); } aoa.push(row); }
    const ws = XLSX.utils.aoa_to_sheet(aoa);
    for (let r = 0; r < n; r++) for (let c = 0; c < nCols(); c++) {                 // keep the formulas: Excel's row 1 holds the names, so rows shift by one
      const own = cells.get(k(r, c)), f = own ? own.tree : colF[c] ? colF[c].tree : null;
      if (!f || ["num", "str", "bool", "blank"].includes(f.k)) continue;
      const addr = XLSX.utils.encode_cell({ r: r + 1, c }), cell = ws[addr] || (ws[addr] = { t: "n" }); cell.f = Formula.text(f, r, c, 1).slice(1);
    }
    const wb = XLSX.utils.book_new(); XLSX.utils.book_append_sheet(wb, ws, "Sheet1");
    XLSX.writeFile(wb, base + ".xlsx", { compression: true });
  }

  /* ---------------- pivot table ---------------- */
  const AGG = { sum: "Sum", mean: "Average", count: "Count", min: "Min", max: "Max", median: "Median", distinct: "Distinct count" };
  function pivot(rowsBy, colsBy, valueCol, how) {
    const groups = new Map(), colKeys = new Set(), label = v => (v === null || v === "" ? "(empty)" : Formula.isErr(v) ? v.code : fmtCell(v));
    const n = shownRows();
    for (let i = 0; i < n; i++) {
      const r = rowAt(i), a = label(value(r, rowsBy)), b = colsBy >= 0 ? label(value(r, colsBy)) : "All", v = valueCol >= 0 ? value(r, valueCol) : null;
      colKeys.add(b); let g = groups.get(a); if (!g) groups.set(a, g = new Map()); let cell = g.get(b); if (!cell) g.set(b, cell = []); cell.push(v);
    }
    const agg = list => {
      if (how === "count") return list.filter(v => valueCol < 0 || !(v === null || v === "")).length;
      if (how === "distinct") return new Set(list.filter(v => !(v === null || v === "")).map(String)).size;
      const x = list.filter(v => typeof v === "number" && isFinite(v)); if (!x.length) return null;
      if (how === "sum") return x.reduce((s, v) => s + v, 0); if (how === "mean") return x.reduce((s, v) => s + v, 0) / x.length;
      if (how === "min") return Math.min(...x); if (how === "max") return Math.max(...x);
      const s = Float64Array.from(x).sort(), h = (s.length - 1) / 2; return (s[Math.floor(h)] + s[Math.ceil(h)]) / 2;
    };
    const ks = [...colKeys].sort((a, b) => a.localeCompare(b, undefined, { numeric: true })), rk = [...groups.keys()].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
    const head = [names[rowsBy], ...(colsBy >= 0 ? ks : [`${AGG[how]} of ${valueCol >= 0 ? names[valueCol] : "rows"}`])];
    const rows = rk.map(a => [a, ...(colsBy >= 0 ? ks : ["All"]).map(b => { const l = groups.get(a).get(b); return l ? agg(l) : null; })]);
    if (colsBy >= 0 && how !== "distinct" && how !== "median") { head.push("Total"); rows.forEach(row => { const all = []; ks.forEach(b => { const l = groups.get(row[0]).get(b); if (l) all.push(...l); }); row.push(agg(all)); }); }
    return { columns: head, rows };
  }
  function pivotPanel() {
    const box = $("#sh-pivot"); box.hidden = !box.hidden; if (box.hidden) return;
    const opts = (sel, withNone) => { sel.replaceChildren(...(withNone ? [new Option("(none)", "-1")] : []), ...names.map((n, i) => new Option(`${L(i)} · ${n}`, i))); };
    const R = $("#pv-rows"), C = $("#pv-cols"), V = $("#pv-val"), H = $("#pv-how");
    opts(R); opts(C, true); opts(V, true); H.replaceChildren(...Object.entries(AGG).map(([k2, v]) => new Option(v, k2)));
    const few = c => { const seen = new Set(), n = Math.min(nRows(), 2000); for (let r = 0; r < n; r++) { seen.add(String(value(r, c))); if (seen.size > 60) return Infinity; } return seen.size; };     // group by a column with few different values
    const cats = names.map((_, c) => (typeof value(0, c) === "string" ? [c, few(c)] : null)).filter(x => x && x[1] > 1).sort((a, b) => a[1] - b[1]);
    const firstCat = cats.length ? cats[0][0] : names.findIndex((_, c) => typeof value(0, c) === "string"), firstNum = names.findIndex((_, c) => typeof value(0, c) === "number" && c !== firstCat);
    R.value = String(Math.max(0, firstCat)); V.value = String(firstNum); H.value = firstNum >= 0 ? "sum" : "count";
    const run = () => {
      const p = pivot(+R.value, +C.value, +V.value, H.value), out = $("#pv-out"); out.replaceChildren();
      const t = el("table", "sh-pt"), hr = t.createTHead().insertRow(); p.columns.forEach((h, j) => hr.append(el("th", j ? "num" : "", String(h))));
      const b = t.createTBody(); p.rows.slice(0, 1000).forEach(row => { const tr = b.insertRow(); row.forEach((v, j) => tr.append(el(j ? "td" : "th", j ? "num" : "", v === null ? "—" : typeof v === "number" ? (Number.isInteger(v) ? v.toLocaleString("en-US") : v.toLocaleString("en-US", { maximumFractionDigits: 4 })) : String(v)))); });
      const wrap = el("div", "tablewrap"); wrap.append(t); out.append(wrap);
      if (p.rows.length > 1000) out.append(el("p", "hint", `The first 1,000 of ${p.rows.length.toLocaleString("en-US")} groups are shown; the downloads have them all.`));
      const bar = el("div", "sh-pvbar"), b2 = (t2, fn) => { const x = el("button", "ghost", t2); x.type = "button"; x.onclick = fn; bar.append(x); };
      b2("CSV", () => saveRows(p.columns, p.rows, "pivot", "csv")); b2("Excel", () => saveRows(p.columns, p.rows, "pivot", "xlsx"));
      b2("Open as table", () => open({ name: "Pivot table", size: 0 }, { table: { ...p, name: "Pivot table", format: "Pivot table", notes: [`Pivot of ${src.name}.`], labels: {} } }));
      out.append(bar);
    };
    [R, C, V, H].forEach(s => { s.onchange = run; }); run();
  }

  /* ---------------- the tab ---------------- */
  function build() {
    root = $("#pane-sheet"); if (!root || root.dataset.built) return; root.dataset.built = "1";
    root.innerHTML = `
<div class="sh-bar" role="toolbar" aria-label="Sheet">
  <button type="button" id="sh-undo" title="Undo (Ctrl+Z)" aria-label="Undo">↶</button><button type="button" id="sh-redo" title="Redo (Ctrl+Y)" aria-label="Redo">↷</button>
  <span class="sh-sep"></span>
  <button type="button" id="sh-addcol" title="Add a column, with a formula for every row if you like">+ Column</button><button type="button" id="sh-addrow">+ Row</button>
  <button type="button" id="sh-fill" title="Copy the top cell's value or formula down the selection (Ctrl+D). Select the whole column to fill every row.">Fill down</button>
  <span class="sh-sep"></span>
  <button type="button" id="sh-asc" title="Sort the table by this column, A to Z or smallest first">Sort ↑</button><button type="button" id="sh-desc" title="Sort Z to A or largest first">Sort ↓</button>
  <button type="button" id="sh-filter" aria-pressed="false" title="Show a filter box above every column">Filter</button><button type="button" id="sh-find" title="Find (Ctrl+F)">Find</button>
  <button type="button" id="sh-pv" title="Group and total: rows by one column, optional columns by another">Pivot table</button>
  <span class="sh-sep"></span>
  <button type="button" id="sh-delcol" title="Delete the selected columns">Delete column</button><button type="button" id="sh-delrow" title="Delete the selected rows">Delete rows</button>
  <span class="sh-grow"></span>
  <button type="button" id="sh-csv">CSV</button><button type="button" id="sh-xlsx" title="Excel, with your formulas">Excel</button>
  <button type="button" id="sh-apply" class="primary" title="Use this version of the table in the chat, Explore and SQL">Use as the table</button>
</div>
<div class="sh-fx"><input id="sh-name" aria-label="Cell" readonly><span class="sh-fxl" aria-hidden="true">fx</span><input id="sh-fxin" aria-label="Value or formula of the selected cell" placeholder="Type a value or a formula such as =SUM(B:B) or =[price]*[units]" autocomplete="off" spellcheck="false"></div>
<div id="sh-pivot" class="sh-pivot" hidden><div class="sh-pvrow"><label>Rows<select id="pv-rows"></select></label><label>Columns<select id="pv-cols"></select></label><label>Values<select id="pv-val"></select></label><label>Show<select id="pv-how"></select></label></div><div id="pv-out"></div></div>
<div class="sh-grid" id="sh-grid" tabindex="0" role="grid" aria-label="Sheet"><div class="sh-inner" id="sh-inner"><div class="sh-head" id="sh-head"></div><div class="sh-body" id="sh-body"></div></div></div>
<div class="sh-foot"><span id="sh-count"></span><span id="sh-msg" role="status"></span><span id="sh-sum"></span></div>`;
    grid = $("#sh-grid"); inner = $("#sh-inner"); head = $("#sh-head"); body = $("#sh-body"); nameBox = $("#sh-name"); fx = $("#sh-fxin"); foot = $("#sh-sum"); msg = $("#sh-msg");
    const on = (id, fn) => { $(id).onclick = () => { try { fn(); } catch (e) { say(e.message || "That did not work.", true); } }; };
    on("#sh-undo", undo); on("#sh-redo", redo); on("#sh-addcol", addColumn); on("#sh-addrow", addRow); on("#sh-fill", fillDown);
    on("#sh-asc", () => sort(false)); on("#sh-desc", () => sort(true)); on("#sh-find", findNext); on("#sh-pv", pivotPanel);
    on("#sh-filter", () => { showFilters = !showFilters; $("#sh-filter").setAttribute("aria-pressed", String(showFilters)); if (!showFilters) { filters = filters.map(() => ""); view = null; } draw(); });
    on("#sh-delcol", deleteColumns); on("#sh-delrow", deleteRows); on("#sh-csv", () => download("csv")); on("#sh-xlsx", () => download("xlsx"));
    $("#sh-apply").onclick = () => apply().catch(e => say(e.message || "The table could not be updated.", true));
    let raf = 0; grid.addEventListener("scroll", () => { if (editing) commit(editing.box.value); cancelAnimationFrame(raf); raf = requestAnimationFrame(draw); });
    // mouse: click, shift-click and drag select
    let dragging = false;
    body.addEventListener("pointerdown", e => {
      const d = e.target.closest(".sh-c");
      if (!d || e.button !== 0) return;
      // draw() replaces the clicked cell. Prevent the subsequent mouse event
      // from moving keyboard focus away from the grid to the detached cell.
      if (e.pointerType === "mouse") e.preventDefault();
      if (editing && !commit(editing.box.value)) return;
      const i = +d.dataset.i, c = +d.dataset.c;
      if (e.shiftKey) { sel.r2 = i; sel.c2 = c; }
      else sel = { r: i, c, r2: i, c2: c };
      dragging = true;
      draw();
      grid.focus({ preventScroll: true });
    });
    body.addEventListener("pointerover", e => {                         // drag to select (the cells are redrawn under the pointer, so check the button)
      if (!dragging || !(e.buttons & 1)) { dragging = false; return; }
      const d = e.target.closest(".sh-c"); if (!d) return; const i = +d.dataset.i, c = +d.dataset.c;
      if (i === sel.r2 && c === sel.c2) return; sel.r2 = i; sel.c2 = c; draw();
    });
    addEventListener("pointerup", () => { dragging = false; });
    body.addEventListener("dblclick", e => { if (e.target.closest(".sh-c")) startEdit(); });
    grid.addEventListener("keydown", e => {
      if (editing) return;
      const mod = e.ctrlKey || e.metaKey, K = e.key;
      const arrows = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };
      if (arrows[K]) { e.preventDefault(); const [dr, dc] = arrows[K]; if (mod) { const R = shownRows() - 1, C = nCols() - 1; move(dr ? (dr > 0 ? R - (e.shiftKey ? sel.r2 : sel.r) : -(e.shiftKey ? sel.r2 : sel.r)) : 0, dc ? (dc > 0 ? C - (e.shiftKey ? sel.c2 : sel.c) : -(e.shiftKey ? sel.c2 : sel.c)) : 0, e.shiftKey); } else move(dr, dc, e.shiftKey); return; }
      if (K === "PageDown" || K === "PageUp") { e.preventDefault(); move((K === "PageDown" ? 1 : -1) * Math.floor(grid.clientHeight / RH), 0, e.shiftKey); return; }
      if (K === "Home") { e.preventDefault(); move(mod ? -sel.r : 0, -sel.c); return; }
      if (K === "Enter" || K === "F2") { e.preventDefault(); startEdit(); return; }
      if (K === "Tab") { e.preventDefault(); move(0, e.shiftKey ? -1 : 1); return; }
      if (K === "Delete" || K === "Backspace") { e.preventDefault(); try { clearSel(); } catch (x) { say(x.message, true); } return; }
      if (mod && /^z$/i.test(K)) { e.preventDefault(); e.shiftKey ? redo() : undo(); return; }
      if (mod && /^y$/i.test(K)) { e.preventDefault(); redo(); return; }
      if (mod && /^d$/i.test(K)) { e.preventDefault(); try { fillDown(); } catch (x) { say(x.message, true); } return; }
      if (mod && /^f$/i.test(K)) { e.preventDefault(); findNext(); return; }
      if (mod && /^a$/i.test(K)) { e.preventDefault(); sel = { r: 0, c: 0, r2: shownRows() - 1, c2: nCols() - 1 }; draw(); return; }
      if (!mod && !e.altKey && K.length === 1) { e.preventDefault(); startEdit(K); }
    });
    grid.addEventListener("copy", e => { if (editing) return; const t = copyText(); if (t === null) return; e.clipboardData.setData("text/plain", t); e.preventDefault(); say("Copied."); });
    grid.addEventListener("cut", e => { if (editing) return; const t = copyText(); if (t === null) return; e.clipboardData.setData("text/plain", t); e.preventDefault(); clearSel(); });
    grid.addEventListener("paste", e => { if (editing) return; const t = e.clipboardData.getData("text/plain"); if (!t) return; e.preventDefault(); try { paste(t); } catch (x) { say(x.message, true); } });
    fx.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); const r = rowAt(sel.r), c = sel.c; try { changeCells([[r, c]], () => putCell(r, c, fx.value), `${L(c)}${r + 1}`); say(""); move(1, 0); grid.focus(); } catch (x) { say(x.message, true); } } else if (e.key === "Escape") { fx.blur(); draw(); grid.focus(); } });
    new ResizeObserver(() => draw()).observe(grid);
  }
  function show() { build(); if (!T) return; if (src !== T) load(); draw(); }
  const tab = () => $('#ptabs button[data-t="pane-sheet"]');
  (function wire() { const t = tab(); if (t) t.addEventListener("click", () => requestAnimationFrame(show)); })();
  return { show, value: (r, c) => value(r, c), put: (r, c, text) => changeCells([[r, c]], () => putCell(r, c, text), "edit"), table, pivot, undo, redo, apply, names: () => names.slice(), formulaAt, sort: d => sort(d), fill: fillDown, select: (r, c, r2 = r, c2 = c) => { sel = { r, c, r2, c2 }; draw(); }, isDirty: () => dirty, load };
})();
