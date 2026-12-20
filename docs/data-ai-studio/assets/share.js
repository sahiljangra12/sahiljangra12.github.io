/* Data AI Studio: share an analysis as a link, with no server.

   The link's fragment (the part after #, which browsers never send to any server) carries the questions asked of the
   open table and its dashboard, compressed. For a small table the person can choose to put the data in the link too;
   then the link opens the whole analysis anywhere. Without the data, the other person opens their own copy of the file
   and runs the questions with one tap.

   A link is something a stranger can write, so what it carries is treated as data: questions are shown before they run on
   the reader's own file, SQL and code questions are never carried or run, and only dashboard fields the studio knows are kept.
   Needs core.js ($, el), analyse.js (T, open, shown), chat.js (FileChat). Uses Dash and SQL when they are there. Sets Share. */
const Share = (() => {
  const MAX_DATA = 7000;                                                // characters of link a table may take; longer links break in chats and mail
  const MAX_Q = 12, CARD_KEYS = ["type", "x", "y", "agg", "color", "title", "wide", "sort", "top", "unit", "stack", "hue", "labels", "bins"];
  const b64 = bytes => { let s = ""; for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000)); return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
  const unb64 = t => { const s = atob(t.replace(/-/g, "+").replace(/_/g, "/")); const out = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i); return out; };
  const pipe = async (bytes, stream) => new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer());
  async function pack(obj) {
    const raw = new TextEncoder().encode(JSON.stringify(obj));
    if (typeof CompressionStream === "undefined") return "j" + b64(raw);
    return "z" + b64(await pipe(raw, new CompressionStream("deflate-raw")));
  }
  async function unpack(code) {
    const kind = code[0], bytes = unb64(code.slice(1));
    if (bytes.length > 400000) throw new Error("too long");
    const raw = kind === "z" ? await pipe(bytes, new DecompressionStream("deflate-raw")) : bytes;
    if (raw.length > 4e6) throw new Error("too long");
    return JSON.parse(new TextDecoder().decode(raw));
  }
  const isCode = q => /^\s*(sql|python|py|r|stata)\s*:/i.test(q) || (typeof SQL !== "undefined" && SQL.looksLike && SQL.looksLike(q));
  const questions = () => { const seen = new Set(), out = []; for (const t of (FileChat.S.log || [])) { const q = String(t.q || "").trim(), k = q.toLowerCase(); if (!q || q.length > 200 || t.how === "none" || t.how === "instant" || isCode(q) || seen.has(k)) continue; seen.add(k); out.push(q); } return out.slice(-MAX_Q); };
  const card = c => { const o = {}; CARD_KEYS.forEach(k => { if (c[k] !== undefined && c[k] !== null && c[k] !== "" && ["string", "number", "boolean"].includes(typeof c[k])) o[k] = typeof c[k] === "string" ? c[k].slice(0, 200) : c[k]; }); return o; };
  const dashboard = () => (typeof Dash !== "undefined" && Dash.cards ? Dash.cards().slice(0, 16).map(card) : []);
  function csv() {
    const q = v => (v === null || v === undefined || v === "" ? "" : /[",\n\r]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
    const lines = [T.cols.map(c => q(c.name)).join(",")]; for (let i = 0; i < T.n; i++) lines.push(T.cols.map(c => q(shown(c, i))).join(","));
    return lines.join("\n");
  }
  const here = () => location.origin + location.pathname;
  async function build(withData) {
    const o = { v: 1, name: String(T.name || "table").slice(0, 120), cols: T.cols.map(c => c.name), q: questions(), dash: dashboard() };
    if (withData) o.csv = csv();
    return `${here()}#s=${await pack(o)}`;
  }

  /* ---------- making a link ---------- */
  let dlg = null;
  async function show() {
    if (typeof T === "undefined" || !T || !T.cols) return;
    if (!dlg) { dlg = el("dialog", "memdlg sharedlg"); dlg.setAttribute("aria-labelledby", "share-h"); document.body.append(dlg); dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); }); }
    const nq = questions().length, nc = dashboard().length;
    const head = el("form", "memhead"); head.method = "dialog"; const h = el("h2", "", "Share this analysis"); h.id = "share-h"; const x = el("button", "ghost", "✕"); x.value = "close"; x.setAttribute("aria-label", "Close"); head.append(h, x);
    const what = el("p", "hint", `The link carries ${nq ? `${nq} question${nq === 1 ? "" : "s"}` : "no questions yet"}${nc ? ` and a dashboard of ${nc} chart${nc === 1 ? "" : "s"}` : ""}. It is made on this device and nothing is uploaded; anyone who has the link can read what it carries.`);
    const pick = el("div", "share-pick"), mk = (v, t, sub) => { const l = el("label", "share-opt"), r = el("input"); r.type = "radio"; r.name = "share-mode"; r.value = v; const s = el("span"); s.append(el("b", "", t), el("small", "", sub)); l.append(r, s); pick.append(l); return r; };
    const rq = mk("q", "Questions and dashboard", "The other person opens their own copy of the file, then runs them with one tap."), rd = mk("d", "Include the data", "Checking the size…"); rq.checked = true; rd.disabled = true;
    const row = el("div", "share-row"), box = el("input"); box.readOnly = true; box.id = "share-link"; box.setAttribute("aria-label", "The link"); const copy = el("button", "primary", "Copy link"); copy.type = "button"; row.append(box, copy);
    const send = el("button", "ghost", "Share…"); send.type = "button"; send.hidden = !navigator.share; row.append(send);
    const note = el("p", "hint share-note", "");
    dlg.replaceChildren(head, what, pick, row, note);
    let links = {}, cur = "";
    const use = async () => { const m = rd.checked ? "d" : "q"; if (!links[m]) links[m] = await build(m === "d"); cur = links[m]; box.value = cur; note.textContent = `${cur.length.toLocaleString("en-US")} characters.${m === "d" ? ` The ${T.n.toLocaleString("en-US")} rows of ${T.name} travel inside this link.` : " The data stays with you."}`; };
    rq.onchange = rd.onchange = use;
    copy.onclick = async () => { try { await navigator.clipboard.writeText(cur); copy.textContent = "Copied"; } catch (e) { box.focus(); box.select(); copy.textContent = "Select and copy"; } setTimeout(() => { copy.textContent = "Copy link"; }, 1600); };
    send.onclick = () => navigator.share({ title: `Analysis of ${T.name}`, url: cur }).catch(() => {});
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", "");
    await use();
    const sub = rd.parentNode.querySelector("small");
    if (T.n * T.cols.length > 60000) sub.textContent = "This table is too large to fit in a link. Send the file itself with the first link.";
    else { links.d = await build(true); const n = links.d.length - here().length; if (n <= MAX_DATA) { rd.disabled = false; sub.textContent = `The ${T.n.toLocaleString("en-US")} rows travel inside the link, so it opens the whole analysis anywhere.`; } else { delete links.d; sub.textContent = `This table is too large to fit in a link (it would be ${n.toLocaleString("en-US")} characters). Send the file itself with the first link.`; } }
  }

  /* ---------- opening a link ---------- */
  const clean = o => {
    if (!o || o.v !== 1) throw new Error("not a studio link");
    const str = (v, n) => String(v === undefined || v === null ? "" : v).slice(0, n);
    return { name: str(o.name, 120) || "table", cols: (Array.isArray(o.cols) ? o.cols : []).slice(0, 400).map(c => str(c, 200)),
      q: (Array.isArray(o.q) ? o.q : []).map(q => str(q, 200).trim()).filter(q => q && !isCode(q)).slice(0, MAX_Q),
      dash: (Array.isArray(o.dash) ? o.dash : []).slice(0, 16).map(c => card(c && typeof c === "object" ? c : {})).filter(c => c.type),
      csv: typeof o.csv === "string" ? o.csv : null };
  };
  const tableReady = () => typeof T !== "undefined" && T && T.cols && T.cols.length;
  const wait = (ok, ms = 30000) => new Promise((yes, no) => { const t0 = Date.now(), tick = () => (ok() ? yes() : Date.now() - t0 > ms ? no(new Error("timeout")) : setTimeout(tick, 120)); tick(); });
  function putDash(p) {                                                 // where the Dashboard tab looks for this table's saved charts
    if (!p.dash.length || !tableReady()) return;
    const have = new Set(T.cols.map(c => c.name)), cards = p.dash.filter(c => (!c.x || have.has(c.x)) && (!c.y || have.has(c.y)) && (!c.color || have.has(c.color))).map((c, i) => ({ id: "c" + (i + 1), ...c }));
    if (!cards.length) return;
    try { localStorage.setItem(`studio-dash:${T.name}:${T.cols.map(c => c.name).join("|").slice(0, 300)}`, JSON.stringify({ cards, filters: [] })); } catch (e) { /* storage off: the questions still run */ }
  }
  async function run(p, say) {
    putDash(p);
    for (let i = 0; i < p.q.length; i++) { if (say) say(`Running question ${i + 1} of ${p.q.length}`); try { await wait(() => !FileChat.S.busy, 120000); await FileChat.ask(p.q[i]); } catch (e) { console.warn("shared question", e); } }
  }
  function banner(text, actions) {
    document.querySelectorAll(".sharebar").forEach(b => b.remove());
    const bar = el("div", "sharebar"); bar.setAttribute("role", "status"); const t = el("span", "", text); bar.append(t);
    (actions || []).forEach(([label, go, main]) => { const b = el("button", main ? "primary" : "", label); b.type = "button"; b.onclick = () => go(bar, t); bar.append(b); });
    document.body.append(bar); return { bar, say: s => { t.textContent = s; } };
  }
  const list = p => [p.q.length ? `${p.q.length} question${p.q.length === 1 ? "" : "s"}` : "", p.dash.length ? `a dashboard of ${p.dash.length} chart${p.dash.length === 1 ? "" : "s"}` : ""].filter(Boolean).join(" and ") || "no questions";
  async function boot() {
    const m = /^#s=([A-Za-z0-9_-]{8,})$/.exec(location.hash); if (!m) return;
    try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { /* the hash stays */ }
    let p; try { p = clean(await unpack(m[1])); } catch (e) { banner("That shared link could not be read. It may have been cut short when it was copied.", [["Close", b => b.remove()]]); return; }
    if (p.csv !== null) {                                               // the data came with the link: open it and run everything
      const b = banner(`Opening a shared analysis of ${p.name}: ${list(p)}.`);
      try { await wait(() => typeof open === "function" && typeof FileChat !== "undefined", 15000);
        await open(new File(["\ufeff" + p.csv], p.name.replace(/\.[a-z0-9.]+$/i, "") + ".csv", { type: "text/csv" })); await wait(tableReady); await run(p, b.say);
        b.say(`Shared analysis of ${p.name}: ${list(p)}. Everything was worked out again on this device.`); b.bar.append(Object.assign(el("button", "", "Close"), { type: "button", onclick: () => b.bar.remove() }));
      } catch (e) { console.warn(e); b.say("The shared data could not be opened."); }
      return;
    }
    const cols = p.cols.slice(0, 6).join(", ") + (p.cols.length > 6 ? ", …" : "");
    const b = banner(`A shared analysis of ${p.name} (${list(p)}). Open your copy of the file to run it. Its columns: ${cols}.`, [["Close", bar => { stop = true; bar.remove(); }]]);
    let stop = false, seen = tableReady() ? T : null;
    const watch = () => { if (stop) return; if (tableReady() && T !== seen) { seen = T;
        const have = new Set(T.cols.map(c => c.name.toLowerCase())), hit = p.cols.filter(c => have.has(c.toLowerCase())).length;
        const b2 = banner(`${T.name} is open${hit < p.cols.length ? ` (${hit} of the ${p.cols.length} shared columns are in it)` : ""}. The shared questions: ${p.q.slice(0, 3).map(q => `"${q}"`).join(", ")}${p.q.length > 3 ? `, and ${p.q.length - 3} more` : ""}.`,
          [[`Run ${list(p)}`, async (bar, t) => { stop = true; bar.querySelectorAll("button").forEach(x => x.remove()); await run(p, s => { t.textContent = s; }); bar.remove(); }, true], ["Not now", bar => { stop = true; bar.remove(); }]]);
        void b2; return; }
      setTimeout(watch, 400); };
    watch(); void b;
  }
  if (typeof document !== "undefined") (document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", boot) : boot());
  return { show, build, questions, pack, unpack, clean, boot };
})();
