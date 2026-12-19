/* Data AI Studio: the Python analysis engine, in a web worker so the page never freezes.

   Loads Pyodide (CPython compiled to WebAssembly) with pandas and numpy from ../vendor/pyodide, then engine.py. scipy,
   statsmodels and scikit-learn are fetched the first time some code imports them. The open table arrives from the page as
   column arrays and becomes the DataFrame `df`; the AI's code runs on it here, in the visitor's browser.

   No network: once the engine has started, fetch answers only for the engine's own package files, and the other ways out
   of a worker (XMLHttpRequest, WebSocket, nested workers and so on) are removed. engine.py also refuses code that imports
   anything but the analysis libraries. This is defence in depth for the visitor's data, not a formal sandbox.

   Messages in: { id, op: "boot" | "load" | "run" | "undo" | "bytes", ... }.  Out: { id, ok, ... } and { status } notes. */
import { loadPyodide } from "../vendor/pyodide/pyodide.mjs";
const BASE = new URL("../vendor/pyodide/", import.meta.url).href;
let py = null, booting = null;
const note = text => postMessage({ status: text });

function lockDown() {
  const real = self.fetch.bind(self);
  const guarded = (input, init) => { let u = ""; try { u = new URL(typeof Request === "function" && input instanceof Request ? input.url : String(input), self.location.href).href; } catch (e) { /* refused below */ } return u.startsWith(BASE) ? real(input, init) : Promise.reject(new TypeError("The analysis engine has no network access.")); };
  Object.defineProperty(self, "fetch", { value: guarded, writable: false, configurable: false });
  for (const k of ["XMLHttpRequest", "WebSocket", "EventSource", "Worker", "SharedWorker", "BroadcastChannel", "WebTransport", "RTCPeerConnection", "RTCDataChannel", "importScripts"]) {
    try { Object.defineProperty(self, k, { value: undefined, writable: false, configurable: false }); } catch (e) { /* not present in this browser */ }
  }
}
function boot() {
  return booting || (booting = (async () => {
    note("Starting the Python engine");
    const source = await (await fetch(new URL("engine.py", import.meta.url))).text();
    const stataSource = await (await fetch(new URL("stata.py", import.meta.url))).text();   // Stata commands (the Code tab), run in the same namespace
    py = await loadPyodide({ indexURL: BASE, stdout() {}, stderr() {} });
    note("Loading pandas");
    await py.loadPackage(["numpy", "pandas"], { messageCallback() {}, errorCallback() {} });
    lockDown();
    py.runPython(source);
    py.globals.set("_stata_src", stataSource);                          // in a module of its own, so its helpers never replace the engine's
    py.runPython("import types as _t\n_stata = _t.ModuleType('stata')\n_stata.__dict__.update(NS=NS, STATE=STATE, _finger=_finger, _tidy=_tidy)\nexec(compile(_stata_src, 'stata.py', 'exec'), _stata.__dict__)\nstata_run = _stata.stata_run\ndel _stata_src, _t");
    return true;
  })());
}
const fn = name => py.globals.get(name);
function table() {                                                      // the DataFrame as transferable columns
  const cols = fn("export_table")().toJs({ create_proxies: false }), transfer = [];
  const out = cols.map(([name, kind, v]) => { if (ArrayBuffer.isView(v)) { const a = Float64Array.from(v); transfer.push(a.buffer); return { name, kind, v: a }; } return { name, kind, v: Array.from(v, x => (typeof x === "string" ? x : null)) }; });
  return { out, transfer };
}
const HANDLERS = {
  boot: async () => ({}),
  load: async m => ({ shape: fn("load")(m.names, m.kinds, m.cols, m.name).toJs() }),
  run: async m => {
    try { await py.loadPackagesFromImports(m.code, { messageCallback: t => { const names = /^Loading (.+)$/.exec(t), big = names ? names[1].split(", ").filter(n => /^(scipy|statsmodels|scikit-learn)$/.test(n)) : []; if (big.length) note("Loading " + big.join(", ")); }, errorCallback() {} }); } catch (e) { /* an unknown module: engine.py reports it */ }
    note("Running the analysis");
    const t0 = performance.now(), r = JSON.parse(fn("run")(m.code)); r.ms = Math.round(performance.now() - t0);
    if (r.table_changed) { const t = table(); r.table = t.out; return { r, transfer: t.transfer }; }
    return { r };
  },
  stata: async m => {                                                     // Stata commands from the Code tab
    if (/\b(reg\w*|xtreg|areg|logi\w*|prob\w*|pois\w*|anova|oneway|ttest|pwcorr|test|predict)\b|,\s*(d|de|det|deta|detai|detail)\b|chi2|normal\(|ttail|summ?\w*\s.*,\s*d/.test(m.code)) {
      note("Loading the statistics library"); await py.loadPackage(["scipy", "statsmodels"], { messageCallback() {}, errorCallback() {} });
    }
    note("Running");
    const r = JSON.parse(fn("stata_run")(m.code));
    if (r.table_changed) { const t = table(); r.table = t.out; return { r, transfer: t.transfer }; }
    return { r };
  },
  undo: async () => { if (!fn("undo")()) return { r: null }; const t = table(); return { r: { table: t.out }, transfer: t.transfer }; },
  bytes: async m => { const b = fn("export_bytes")(m.fmt).toJs(); const u8 = Uint8Array.from(b); return { bytes: u8, transfer: [u8.buffer] }; },
};
onmessage = async e => {
  const m = e.data;
  try { await boot(); const { transfer, ...res } = await HANDLERS[m.op](m); postMessage({ id: m.id, ok: true, ...res }, transfer || []); }
  catch (err) { postMessage({ id: m.id, ok: false, error: String((err && err.message) || err).split("\n").slice(-3).join(" ").slice(0, 600) }); }
};
