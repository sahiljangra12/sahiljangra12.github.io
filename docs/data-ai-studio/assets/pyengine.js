/* Data AI Studio: the page's side of the Python analysis engine (py-worker.js, engine.py).
   Py.run(code) sends the open table T to the worker once, runs the code on it and resolves to what engine.py returned.
   Py.stop() ends a run by ending the worker; the next run starts a fresh one. Needs analyse.js (T). */
const Py = (() => {
  let w = null, seq = 0, synced = null, ready = null, onStatus = null;
  const pending = new Map();
  const supported = () => typeof Worker === "function" && typeof WebAssembly === "object";
  function stop(why) {
    if (w) w.terminate(); w = null; synced = null; ready = null;
    pending.forEach(p => { clearTimeout(p.timer); p.no(Object.assign(new Error(why || "The analysis was stopped."), { stopped: true })); }); pending.clear();
  }
  function worker() {
    if (w) return w;
    w = new Worker(new URL("assets/py-worker.js", document.baseURI), { type: "module" });
    w.onmessage = e => { const m = e.data; if (m.status) { if (onStatus) onStatus(m.status); return; } const p = pending.get(m.id); if (!p) return; pending.delete(m.id); clearTimeout(p.timer); if (m.ok) p.ok(m); else p.no(new Error(m.error || "The Python engine failed.")); };
    w.onerror = e => { if (e && e.preventDefault) e.preventDefault(); stop("The Python engine could not start in this browser."); };
    return w;
  }
  const call = (op, data, transfer, ms) => new Promise((ok, no) => {
    const id = ++seq, timer = setTimeout(() => stop(op === "boot" ? "The Python engine took too long to start. Check the connection and try again." : "That took longer than a minute, so it was stopped. Try a smaller step."), ms);
    pending.set(id, { ok, no, timer });
    try { worker().postMessage({ id, op, ...(data || {}) }, transfer || []); } catch (e) { pending.delete(id); clearTimeout(timer); no(e); }
  });
  const warm = () => ready || (ready = call("boot", null, null, 180000).catch(e => { ready = null; throw e; }));
  async function sync() {
    await warm(); if (synced === T) return;
    const names = T.cols.map(c => c.name), kinds = T.cols.map(c => (c.kind === "num" ? "num" : c.kind === "date" ? "date" : "text"));
    const cols = T.cols.map(c => (c.kind === "num" || c.kind === "date" ? Float64Array.from(c.v) : c.v));
    const t = T; await call("load", { names, kinds, cols, name: T.name }, cols.filter(ArrayBuffer.isView).map(a => a.buffer), 120000); synced = t;
  }
  /* what the worker sent back as a table -> the { columns, rows } shape analyse.js opens */
  function raw(table) {
    const n = table.length ? table[0].v.length : 0, rows = new Array(n);
    for (let i = 0; i < n; i++) { const r = new Array(table.length); for (let j = 0; j < table.length; j++) { const c = table[j], v = c.v[i]; r[j] = c.kind === "date" ? (isNaN(v) ? null : new Date(v)) : c.kind === "num" ? (isNaN(v) ? null : v) : v; } rows[i] = r; }
    return { columns: table.map(c => c.name), rows };
  }
  async function run(code, status, signal) {
    if (!supported()) throw new Error("This browser cannot run the Python engine.");
    onStatus = status || null; const end = () => stop(); if (signal) signal.addEventListener("abort", end);
    try { await sync(); const m = await call("run", { code }, null, 60000); return m.r; } finally { if (signal) signal.removeEventListener("abort", end); onStatus = null; }
  }
  async function undo() { await sync(); const m = await call("undo", null, null, 60000); return m.r; }
  async function bytes(fmt) { await sync(); return (await call("bytes", { fmt }, null, 120000)).bytes; }
  /* Stata commands (stata.py) on the open table: { out, graphs, error, table_changed, table } */
  async function stata(text, status) {
    if (!supported()) throw new Error("This browser cannot run the Python engine.");
    onStatus = status || null;
    try { await sync(); const m = await call("stata", { code: text }, null, 120000); return m.r; } finally { onStatus = null; }
  }
  return { run, stata, undo, bytes, warm, stop, raw, supported, isSynced: () => synced === T, adopt: () => { synced = T; }, started: () => !!w };
})();
