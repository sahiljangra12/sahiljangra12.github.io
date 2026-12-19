/* Data AI Studio: learning on this device. The studio gets better for the person using it, and nothing is sent anywhere:
   everything here lives in this browser's storage and can be seen and erased under Memory.

   - Words it is taught: "income" means the column revenue. Asked "average income by region" on any table with a revenue
     column, it now reads it as "average revenue by region". When a question cannot be answered, it offers its best guess
     at such a word (by meaning, with the on-device search model in embed.js) or lets the person pick.
   - Answers rated with thumbs up or down, and how often each question is asked on tables with the same columns:
     liked and often-asked questions come back as suggestions; disliked ones do not.
   Needs core.js. Uses Embed (embed.js) when it is there. Sets Learn. */
const Learn = (() => {
  const KEY = "studio-learn-v1";
  const blank = () => ({ alias: {}, asked: {}, votes: 0 });
  let state = null;
  const load = () => { if (state) return state; try { const s = JSON.parse(localStorage.getItem(KEY) || "null"); state = s && typeof s === "object" ? Object.assign(blank(), s) : blank(); } catch (e) { state = blank(); } return state; };
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* storage off or full: learned for this visit only */ } paint(); };
  const norm = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const stem = w => (w.length > 4 ? w.replace(/(ies)$/, "y").replace(/(es|s)$/, "") : w);
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const sig = table => table.cols.map(c => norm(c.name)).sort().join("|").slice(0, 400);
  const colOf = (table, name) => table.cols.find(c => norm(c.name) === norm(name));

  /* ---------- taught words ---------- */
  function teach(phrase, column) { const p = norm(phrase); if (!p || !column) return; load().alias[p] = String(column); save(); }
  function forget(phrase) { delete load().alias[norm(phrase)]; save(); }
  /* the question with taught words swapped for this table's columns: { q, used: [[phrase, column]…] } */
  function rewrite(q, table) {
    const alias = load().alias, used = []; let out = String(q);
    for (const p of Object.keys(alias).sort((a, b) => b.length - a.length)) {
      const col = colOf(table, alias[p]); if (!col || colOf(table, p)) continue;          // not in this table, or the word is itself a column here
      const re = new RegExp("(^|[^A-Za-z0-9])" + esc(p).replace(/ /g, "[\\s_-]+") + "(e?s)?(?=$|[^A-Za-z0-9])", "i");
      if (re.test(out) && !new RegExp("(^|[^A-Za-z0-9])" + esc(norm(col.name)).replace(/ /g, "[\\s_-]+") + "(?=$|[^A-Za-z0-9])", "i").test(out)) { out = out.replace(re, (m, a) => a + col.name); used.push([p, col.name]); }
    }
    return { q: out, used };
  }
  /* words in the question that are neither everyday question words nor part of a column name */
  const COMMON = new Set(("a an the of in on at for to from by with and or not is are was were be been do does did what which who whom whose when where why how many much show me give tell list find get make draw plot chart graph table " +
    "average mean median total sum count number max maximum min minimum highest lowest largest smallest biggest most least top bottom best worst per each every all any across between over under above below than vs versus compare comparison " +
    "trend change growth increase decrease rise fall month monthly year yearly week weekly day daily time date group grouped split breakdown distribution histogram correlation relationship related predict forecast model regression " +
    "data dataset file column columns row rows value values please can could would should i we you my our it its this that these those there here have has had will about into out up down more less only also just like as if then so").split(" "));
  function unknown(q, table) {
    const parts = new Set(); table.cols.forEach(c => norm(c.name).split(" ").forEach(w => parts.add(stem(w))));
    const cats = new Set(); table.cols.forEach(c => { if (c.kind === "cat" && c.p && c.p.top) c.p.top.slice(0, 40).forEach(t => norm(t[0] ?? t).split(" ").forEach(w => cats.add(stem(w)))); });
    return [...new Set(norm(q).split(" ").filter(w => w.length > 2 && !/^\d+$/.test(w) && !COMMON.has(w) && !COMMON.has(stem(w)) && !parts.has(stem(w)) && !cats.has(stem(w))))].slice(0, 6);
  }
  /* the likeliest (word, column) pair by meaning, or null: { phrase, column, score } */
  async function guess(q, table) {
    const words = unknown(q, table); if (!words.length || typeof Embed === "undefined" || !Embed.supported()) return null;
    const cols = table.cols.slice(0, 200), texts = words.concat(cols.map(c => c.name.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/[_\-.]+/g, " ")));
    let v; try { v = await Promise.race([Embed.vectors(texts), new Promise((_, no) => setTimeout(() => no(new Error("slow")), 12000))]); } catch (e) { return null; }
    let best = null; const d = v.dim;
    words.forEach((w, i) => cols.forEach((c, j) => { let s = 0; const a = i * d, b = (words.length + j) * d; for (let k = 0; k < d; k++) s += v.vectors[a + k] * v.vectors[b + k]; if (!best || s > best.score) best = { phrase: w, column: c.name, score: s }; }));
    return best && best.score >= 0.42 ? best : null;
  }

  /* ---------- what was asked, and how it was rated ---------- */
  function asked(q, table) {
    const s = load(), k = sig(table), key = String(q).trim(); if (!key || key.length > 200) return;
    const m = s.asked[k] || (s.asked[k] = {}), e = m[key] || (m[key] = { n: 0, up: 0, t: 0 }); e.n++; e.t = Date.now();
    const keys = Object.keys(m); if (keys.length > 40) keys.sort((a, b) => m[a].t - m[b].t).slice(0, keys.length - 40).forEach(x => delete m[x]);       // the 40 latest per kind of table
    const sigs = Object.keys(s.asked); if (sigs.length > 60) sigs.sort((a, b) => Math.max(...Object.values(s.asked[a]).map(x => x.t)) - Math.max(...Object.values(s.asked[b]).map(x => x.t))).slice(0, sigs.length - 60).forEach(x => delete s.asked[x]);
    save();
  }
  function vote(q, table, up) {
    const s = load(); s.votes = (s.votes || 0) + 1;
    if (table) { const k = sig(table), m = s.asked[k] || (s.asked[k] = {}), e = m[String(q).trim()] || (m[String(q).trim()] = { n: 1, up: 0, t: Date.now() }); e.up = up ? 1 : -1; }
    save();
  }
  /* questions worth offering again on a table with these columns: liked first, then asked more than once */
  function suggest(table, n = 2) {
    const m = load().asked[sig(table)]; if (!m) return [];
    return Object.entries(m).filter(([, e]) => e.up > 0 || (e.up === 0 && e.n >= 2)).sort((a, b) => b[1].up - a[1].up || b[1].n - a[1].n || b[1].t - a[1].t).slice(0, n).map(([q]) => q);
  }
  const summary = () => { const s = load(); return { words: Object.entries(s.alias), questions: Object.values(s.asked).reduce((t, m) => t + Object.keys(m).length, 0), votes: s.votes || 0 }; };
  function clear() { state = blank(); save(); }

  /* ---------- shown under Memory ---------- */
  function paint() {
    const box = document.getElementById("learn-box"); if (!box) return;
    const s = summary(); box.replaceChildren();
    const h = document.createElement("h3"); h.textContent = "What I have learned from you"; box.append(h);
    const p = document.createElement("p"); p.className = "hint";
    p.textContent = s.words.length || s.questions ? `${s.words.length} word${s.words.length === 1 ? "" : "s"} taught, ${s.questions} question${s.questions === 1 ? "" : "s"} remembered for suggestions, ${s.votes} answer${s.votes === 1 ? "" : "s"} rated. Kept in this browser only; never sent anywhere.` : "Nothing yet. Rate answers with the thumbs, or teach me a word when I do not understand one. It all stays in this browser.";
    box.append(p);
    if (s.words.length) { const ul = document.createElement("ul"); ul.className = "memlist";
      s.words.forEach(([w, c]) => { const li = document.createElement("li"), t = document.createElement("span"), x = document.createElement("button"); t.textContent = `"${w}" means the column ${c}`; x.type = "button"; x.className = "ghost"; x.textContent = "✕"; x.setAttribute("aria-label", `Forget that ${w} means ${c}`); x.onclick = () => forget(w); li.append(t, x); ul.append(li); });
      box.append(ul); }
    if (s.words.length || s.questions || s.votes) { const b = document.createElement("button"); b.type = "button"; b.className = "linkish"; b.id = "learn-clear"; b.textContent = "Forget what you learned"; b.onclick = clear; const f = document.createElement("p"); f.className = "memfoot"; f.append(b); box.append(f); }
  }
  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", paint);
  return { teach, forget, rewrite, unknown, guess, asked, vote, suggest, summary, clear, paint };
})();
