/* Data AI Studio: saved chats and the sidebar, the way AI apps keep them.

   A chat is kept in this browser only (IndexedDB), with the file it is about, once its first question has an answer.
   Opening one again reads the file afresh and replays each answer's steps on it (the same tools and the same Python code),
   so charts, tables and any changes to the table come back exactly, with no AI call. Nothing is sent anywhere.
   Needs core.js; talks to chat.js through FileChat.fresh() and FileChat.restore(chat). */
const Chats = (() => {
  const keep = $("#keep-history"), status = $("#history-state");
  const paused = new WeakSet();
  const notice = message => {
    status.textContent = message || (keep.checked ? "Chats and files are saved in this browser." : "Chat saving is off in this tab.");
  };
  try { keep.checked = localStorage.getItem("studio-keep-chats") !== "off"; } catch { keep.checked = false; }
  notice();
  $("#privacy-open").onclick = () => $("#privacy-dialog").showModal();
  keep.onchange = () => {
    if (FileChat.S.chat) paused.add(FileChat.S.chat);
    notice();
    try { localStorage.setItem("studio-keep-chats", keep.checked ? "on" : "off"); }
    catch { notice("Saving preference applies only until reload."); }
    draw();
  };
  function shouldSave(chat) {
    if (!keep.checked) paused.add(chat);
    if (!paused.has(chat)) return true;
    if (keep.checked) notice("Start a new chat to resume saving.");
    return false;
  }
  const KEEP = 40;                                                       // the most recent chats kept
  let db = null, items = [], active = null, query = "";
  const openDb = () => new Promise((ok, no) => { const r = indexedDB.open("data-ai-studio", 1); r.onupgradeneeded = () => r.result.createObjectStore("chats", { keyPath: "id" }); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
  const run = async (mode, fn) => { db = db || await openDb(); return new Promise((ok, no) => { const t = db.transaction("chats", mode), r = fn(t.objectStore("chats")); t.oncomplete = () => ok(r && r.result); t.onerror = t.onabort = () => no(t.error); }); };
  const meta = c => ({ id: c.id, title: c.title, name: c.name, kind: c.kind, updated: c.updated, n: (c.turns || []).length });

  async function load() { try { items = ((await run("readonly", s => s.getAll())) || []).map(meta).sort((a, b) => b.updated - a.updated); } catch (e) { items = []; notice("Chat storage unavailable. Export important answers."); } draw(); }
  async function save(chat) {
    try {
      await run("readwrite", s => s.put(chat)); notice(); active = chat.id;
      items = [meta(chat), ...items.filter(c => c.id !== chat.id)].sort((a, b) => b.updated - a.updated);
      for (const old of items.slice(KEEP)) await run("readwrite", s => s.delete(old.id)); items = items.slice(0, KEEP);
    } catch (e) { notice("Could not save this chat. Export important answers."); }
    draw();
  }
  async function remove(id) { try { await run("readwrite", s => s.delete(id)); } catch (e) { notice("Could not delete this chat. Try again."); return; } items = items.filter(c => c.id !== id); if (active === id) { active = null; FileChat.fresh(); } draw(); }
  const get = id => run("readonly", s => s.get(id));
  function setActive(id) { active = id; draw(); }

  /* ---------- the list ---------- */
  const ICON = { none: "M10.5 4.5a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM15 15l4.5 4.5", table: "M4.5 5.5h15v13h-15zM4.5 10h15M4.5 14.5h15M10 5.5v13", document: "M7.5 3.5H14l4 4V19a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 6 19V5a1.5 1.5 0 0 1 1.5-1.5zM14 3.5V8h4", image: "M4.5 5.5h15v13h-15zM4.5 15.5l4.2-4.2 3.3 3.3 2.5-2.5 5 5" };
  const day = ms => { const d = new Date(ms), now = new Date(), start = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime(); return ms >= start ? "Today" : ms >= start - 864e5 ? "Yesterday" : ms >= start - 7 * 864e5 ? "This week" : "Earlier"; };
  async function reopen(id) {
    if (id === active) return closeOnPhone();
    const chat = await get(id).catch(() => null);
    if (!chat) return notice("Could not reopen this chat. Try again.");
    closeOnPhone();
    FileChat.restore(chat);
  }
  const TAGC = { xls: "#3ccf8e", xlsx: "#3ccf8e", csv: "#3ccf8e", tsv: "#3ccf8e", dta: "#a98bff", sav: "#a98bff", rds: "#a98bff", pdf: "#f0aa46", docx: "#6ea8fe", doc: "#6ea8fe" };
  function pickup() {                                                          // home: the two most recent files, each with its last question
    const wrap = $("#pickup-wrap"), box = $("#pickup"); if (!wrap || !box) return;
    const seen = new Set(), recent = !keep.checked ? [] : items.filter(c => c.kind !== "none" && c.name && !seen.has(c.name) && seen.add(c.name)).slice(0, 2);
    box.textContent = ""; wrap.hidden = !recent.length;
    for (const c of recent) {
      const ext = (c.name.split(".").pop() || "").toLowerCase().slice(0, 4), b = el("button", "pk"), tag = el("i", "tag"), text = el("span"), name = el("b"), q = el("small");
      b.type = "button"; tag.textContent = (ext.slice(0, 3) || "file").toUpperCase(); tag.style.fontStyle = "normal"; if (TAGC[ext]) tag.style.setProperty("--tagc", TAGC[ext]);
      name.textContent = c.name; q.textContent = c.title && c.title !== c.name ? c.title : "Open this file again";
      text.append(name, q); b.append(tag, text); b.onclick = () => reopen(c.id); box.append(b);
    }
  }
  function draw() {
    pickup();
    const resume = $("#resume-chat"), latest = items[0];
    resume.hidden = !keep.checked || !latest;
    if (!resume.hidden) {
      const title = latest.kind === "none" ? latest.title : latest.name;
      $("span", resume).textContent = "Resume " + (title || "last chat");
      resume.title = latest.title || title || "";
      resume.onclick = () => reopen(latest.id);
    }
    const box = $("#side-list"); if (!box) return;
    const shown = items.filter(c => !query || (c.title + " " + c.name).toLowerCase().includes(query)); box.replaceChildren();
    if (!items.length) { if (!keep.checked) return; box.append(el("p", "ns-empty", "Your chats will appear here. They are kept in this browser only.")); return; }
    if (!shown.length) { box.append(el("p", "ns-empty", "No chat matches that.")); return; }
    let group = "";
    shown.forEach(c => {
      const g = day(c.updated); if (g !== group) { group = g; box.append(el("h3", "ns-day", g)); }
      const row = el("div", "ns-item" + (c.id === active ? " on" : "")), go = el("button", "ns-go"), del = el("button", "ns-del");
      go.type = "button"; go.innerHTML = `<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="${ICON[c.kind] || ICON.table}" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
      const text = el("span"); text.append(el("b", "", c.title || "Untitled chat"), el("small", "", `${c.name || "file"} · ${c.n} ${c.n === 1 ? "question" : "questions"} · ${new Date(c.updated).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`)); go.append(text); go.title = c.title || "";
      if (c.id === active) go.setAttribute("aria-current", "true");
      go.onclick = () => reopen(c.id);
      del.type = "button"; del.setAttribute("aria-label", `Delete the chat "${c.title}"`); del.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M5 7h14M10 7V4.5h4V7M7 7l.8 12.5h8.4L17 7M10 10.5v6M14 10.5v6" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>';
      del.onclick = () => { if (row.classList.contains("ask")) return; row.classList.add("ask"); const yes = el("button", "ns-yes", "Delete"), no = el("button", "ns-no", "Keep"); yes.type = no.type = "button"; yes.onclick = () => remove(c.id); no.onclick = () => draw(); const bar = el("div", "ns-confirm"); bar.append(el("span", "", "Delete this chat?"), yes, no); row.append(bar); yes.focus(); };
      row.append(go, del); box.append(row);
    });
  }

  /* ---------- opening and closing the sidebar ---------- */
  const root = document.documentElement, wide = () => matchMedia("(min-width: 901px)").matches;
  function setSide(open) {
    root.classList.toggle("ns-off", !open); root.classList.toggle("ns-on", open);
    const b = $("#side-open"); if (b) b.setAttribute("aria-expanded", String(open));
    if (wide()) { try { localStorage.setItem("studio-side", open ? "on" : "off"); } catch (e) { /* not kept */ } }
    dispatchEvent(new Event("resize"));                                  // charts and the galaxy follow the new width
  }
  const closeOnPhone = () => { if (!wide()) setSide(false); };
  (function wire() {
    matchMedia("(min-width: 901px)").addEventListener("change", e => {
      let show = e.matches;
      try { show = show && localStorage.getItem("studio-side") !== "off"; } catch {}
      setSide(show);
    });
    let open = wide(); try { if (wide() && localStorage.getItem("studio-side") === "off") open = false; } catch (e) { /* default */ }
    root.classList.toggle("ns-off", !open); root.classList.toggle("ns-on", open);
    const o = $("#side-open"), c = $("#side-close"), n = $("#side-new"), s = $("#side-q"), scrim = $("#scrim");
    if (o) { o.setAttribute("aria-expanded", String(open)); o.onclick = () => setSide(root.classList.contains("ns-off")); }
    if (c) c.onclick = () => setSide(false); if (scrim) scrim.onclick = () => setSide(false);
    if (n) n.onclick = () => { active = null; notice(); draw(); closeOnPhone(); FileChat.fresh(); const q = $("#fc-q"); if (q && wide()) q.focus(); };
    if (s) s.oninput = () => { query = s.value.trim().toLowerCase(); draw(); };
    addEventListener("keydown", e => { if (e.key === "Escape" && !document.querySelector("dialog[open]") && !wide() && root.classList.contains("ns-on")) setSide(false); });
    load();
  })();
  /* ---------- installing it as an app ---------- */
  (function installable() {
    if ("serviceWorker" in navigator && (location.protocol === "https:" || /^(localhost|127\.0\.0\.1)$/.test(location.hostname))) addEventListener("load", () => { navigator.serviceWorker.register("sw.js").catch(() => { /* still works as a page */ }); });
    const b = $("#install"), hint = $("#install-hint"); let ask = null;
    const standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
    if (!b || standalone) return;
    addEventListener("beforeinstallprompt", e => { e.preventDefault(); ask = e; b.hidden = false; });
    addEventListener("appinstalled", () => { b.hidden = true; if (hint) hint.hidden = true; });
    if (/iPhone|iPad|iPod/.test(navigator.userAgent) && !window.MSStream) b.hidden = false;   // Safari has no install prompt: say how
    b.onclick = async () => { if (ask) { ask.prompt(); try { await ask.userChoice; } catch (e) { /* closed */ } ask = null; b.hidden = true; } else if (hint) hint.hidden = !hint.hidden; };
  })();
  return { shouldSave, save, remove, get, load, setActive, list: () => items.slice() };
})();
