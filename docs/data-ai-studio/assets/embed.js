/* Data AI Studio: the page's side of meaning search (embed-worker.js).
   Embed.vectors(texts) -> { dim, vectors }, Embed.rank(queryVec, vectors, dim) -> [[index, score]…], Embed.warm().
   The model loads the first time it is needed (about 37 MB from this site, then kept by the browser). Sets Embed. */
const Embed = (() => {
  let w = null, seq = 0, state = "idle"; const pending = new Map();
  const supported = () => typeof Worker === "function" && typeof WebAssembly === "object" && !(typeof window !== "undefined" && window.EMBED_OFF);
  function worker() {
    if (w) return w;
    w = new Worker(new URL("assets/embed-worker.js", document.baseURI), { type: "module" });
    w.onmessage = e => { const m = e.data, p = pending.get(m.id); if (!p) return; if (m.progress !== undefined) { if (p.onProgress) p.onProgress(m.progress); return; } pending.delete(m.id); m.ok ? p.ok(m) : p.no(new Error(m.error || "The search model could not run.")); };
    w.onerror = e => { if (e && e.preventDefault) e.preventDefault(); state = "failed"; pending.forEach(p => p.no(new Error("The search model could not start in this browser."))); pending.clear(); w = null; };
    return w;
  }
  const call = (msg, onProgress) => new Promise((ok, no) => { if (!supported() || state === "failed") return no(new Error("Meaning search is not available in this browser.")); const id = ++seq; pending.set(id, { ok, no, onProgress }); worker().postMessage({ id, ...msg }); });
  let warming = null;
  const warm = () => warming || (state = "loading", warming = call({ op: "warm" }).then(() => { state = "ready"; return true; }).catch(e => { state = "failed"; warming = null; throw e; }));
  async function vectors(texts, onProgress) { await warm(); const m = await call({ texts }, onProgress); return { dim: m.dim, vectors: m.vectors }; }
  function rank(q, vecs, dim, n = 5) {
    const N = vecs.length / dim, out = [];
    for (let i = 0; i < N; i++) { let s = 0; const o = i * dim; for (let j = 0; j < dim; j++) s += q[j] * vecs[o + j]; out.push([i, s]); }
    return out.sort((a, b) => b[1] - a[1]).slice(0, n);
  }
  return { supported, warm, vectors, rank, state: () => state };
})();
