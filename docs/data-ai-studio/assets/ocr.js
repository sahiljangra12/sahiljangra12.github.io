/* Reading text in pictures, on this device: OCR with Tesseract (vendor/tesseract, Apache-2.0).

   A photo, screenshot or scanned PDF page is read in the browser, in a Web Worker, with Tesseract's LSTM engine and its
   compact models (best_int): English, the languages the browser is set to, and any of 15 more the visitor picks. Nothing is
   sent anywhere. The engine and English (about 7 MB) load the first time they are needed, each other language (0.7 to 2 MB)
   when it is first used; the browser keeps them.

   OCR.read(image)   the text, with its confidence and the position of every word
   OCR.table(words)  a table rebuilt from the word positions (rows from lines, columns from the gaps that line up from row to
                     row), or null when the words are not laid out as one
   OCR.csv(table)    that table as CSV text, to open like any uploaded file

   Sets OCR. */
const OCR = (() => {
  let ready = null, listener = null, loaded = "eng";
  /* languages it can read, besides English; each model (0.7 to 2 MB) loads only when it is first needed */
  const LANGS = { hin: "Hindi", mar: "Marathi", ben: "Bengali", guj: "Gujarati", pan: "Punjabi", tam: "Tamil", tel: "Telugu", urd: "Urdu",
    spa: "Spanish", fra: "French", deu: "German", por: "Portuguese", ara: "Arabic", chi_sim: "Chinese (simplified)", jpn: "Japanese" };
  const BROWSER = { hi: "hin", mr: "mar", bn: "ben", gu: "guj", pa: "pan", ta: "tam", te: "tel", ur: "urd", es: "spa", fr: "fra", de: "deu", pt: "por", ar: "ara", zh: "chi_sim", ja: "jpn" };
  /* English, and the languages this browser is set to (up to two), so a Hindi or Spanish speaker's pictures are read too */
  function defaults() {
    const extra = [...new Set((navigator.languages || [navigator.language || ""]).map(l => BROWSER[String(l).toLowerCase().split("-")[0]]).filter(Boolean))].slice(0, 2);
    return ["eng", ...extra].join("+");
  }
  const named = langs => langs.split("+").map(k => (k === "eng" ? "English" : LANGS[k] || k));
  const base = () => new URL("vendor/tesseract/", document.baseURI).href;

  function loadLib() {
    if (typeof Tesseract !== "undefined") return Promise.resolve();
    return new Promise((ok, no) => {
      const s = document.createElement("script"); s.src = "vendor/tesseract/tesseract.min.js";
      s.onload = ok; s.onerror = () => no(new Error("The text reader could not be loaded. Check the connection and try again."));
      document.head.append(s);
    });
  }
  async function worker(langs) {
    if (ready) {                                       // the engine stays; only the language models change
      const w = await ready;
      if (langs !== loaded) { await w.reinitialize(langs, Tesseract.OEM.LSTM_ONLY); loaded = langs; }
      return w;
    }
    loaded = langs;
    ready = loadLib().then(() => Tesseract.createWorker(langs, Tesseract.OEM.LSTM_ONLY, {
      workerPath: base() + "worker.min.js", corePath: base() + "core", langPath: base() + "lang", gzip: true, workerBlobURL: false,
      logger: m => { if (listener) listener(m); }
    })).catch(e => { ready = null; throw e; });
    return ready;
  }
  const STAGE = { "loading tesseract core": "Loading the text reader", "initializing tesseract": "Starting the text reader", "loading language traineddata": "Loading the language model", "initializing api": "Starting the text reader", "recognizing text": "Reading the text" };
  const say = (m, onStep, prefix) => { if (!onStep || !m || !m.status) return; const what = STAGE[m.status] || "Reading the text"; onStep(`${prefix || ""}${what}${m.progress > 0 && m.progress < 1 ? ` (${Math.round(m.progress * 100)}%)` : ""}, on this device.`); };

  /* The text of one picture (an <img>, <canvas>, Blob or File), with the words and their boxes. */
  async function read(source, onStep, prefix, langs) {
    langs = langs || defaults();
    listener = m => say(m, onStep, prefix);
    try {
      const w = await worker(langs);
      const { data } = await w.recognize(source, {}, { text: true, blocks: true });
      const words = [], lines = [];
      for (const b of data.blocks || []) for (const p of b.paragraphs || []) for (const l of p.lines || []) {
        const ws = (l.words || []).filter(x => x.text && x.text.trim()).map(x => ({ text: tidy(x.text.trim()), conf: x.confidence, x0: x.bbox.x0, y0: x.bbox.y0, x1: x.bbox.x1, y1: x.bbox.y1 }));
        if (!ws.length) continue;
        words.push(...ws); lines.push({ text: ws.map(x => x.text).join(" "), conf: l.confidence, y0: Math.min(...ws.map(x => x.y0)), y1: Math.max(...ws.map(x => x.y1)) });
      }
      const text = tidy(data.text || "").replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
      return { text, confidence: Math.round(data.confidence || 0), words, lines, langs, languages: named(langs) };
    } finally { listener = null; }
  }

  /* Tesseract writes a zero-width joiner after the virama in Indian scripts (दिल्\u200dली); it is invisible but stops a search
     for the word as typed (दिल्ली), so it goes. Joiners elsewhere (Urdu, Arabic) mean something and stay. */
  const tidy = t => String(t).replace(/([\u094D\u09CD\u0A4D\u0ACD\u0BCD\u0C4D\u0CCD\u0D4D])\u200D/g, "$1");
  const median = a => { if (!a.length) return 0; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };

  /* A table from word positions. Returns { rows: [[cell, …], …], columns } or null. */
  function table(words) {
    const ws = (words || []).filter(w => w.conf >= 20 && /\S/.test(w.text)).map(w => ({ ...w, yc: (w.y0 + w.y1) / 2, h: w.y1 - w.y0 }));
    if (ws.length < 6) return null;
    const H = median(ws.map(w => w.h)) || 10;
    // rows: words whose vertical centres are within about half a line of each other
    ws.sort((a, b) => a.yc - b.yc);
    const rows = [];
    for (const w of ws) { const r = rows[rows.length - 1]; if (r && Math.abs(w.yc - r.yc) < H * 0.6) { r.words.push(w); r.yc = r.words.reduce((s, x) => s + x.yc, 0) / r.words.length; } else rows.push({ yc: w.yc, words: [w] }); }
    // cells: neighbouring words in a row with a gap no wider than about one character height
    for (const r of rows) {
      r.words.sort((a, b) => a.x0 - b.x0); r.cells = [];
      for (const w of r.words) { const c = r.cells[r.cells.length - 1]; if (c && w.x0 - c.x1 < H * 0.9) { c.text += " " + w.text; c.x1 = Math.max(c.x1, w.x1); } else r.cells.push({ text: w.text, x0: w.x0, x1: w.x1 }); }
    }
    const multi = rows.filter(r => r.cells.length >= 2);
    if (multi.length < 3 || multi.length < rows.length * 0.5) return null;
    // columns: the stretches of x that some cell covers, merged; the gaps between them separate the columns
    const spans = multi.flatMap(r => r.cells.map(c => [c.x0, c.x1])).sort((a, b) => a[0] - b[0]);
    const cols = [];
    for (const [a, b] of spans) { const c = cols[cols.length - 1]; if (c && a <= c[1] + H * 0.4) c[1] = Math.max(c[1], b); else cols.push([a, b]); }
    if (cols.length < 2 || cols.length > 40) return null;
    const colOf = c => { const mid = (c.x0 + c.x1) / 2; let best = 0, d = Infinity; cols.forEach(([a, b], i) => { const dd = mid < a ? a - mid : mid > b ? mid - b : 0; if (dd < d) { d = dd; best = i; } }); return best; };
    const grid = rows.map(r => { const out = Array(cols.length).fill(""); r.cells.forEach(c => { const i = colOf(c); out[i] = out[i] ? out[i] + " " + c.text : c.text; }); return out; });
    // a table: most rows fill most columns
    const full = grid.filter(g => g.filter(Boolean).length >= Math.max(2, Math.ceil(cols.length * 0.6))).length;
    if (full < 3 || full < grid.length * 0.6) return null;
    const keep = grid.filter(g => g.some(Boolean));
    // tidy numbers that OCR splits or decorates: "1 234" stays text, "12.5%" and "$1,200" keep their marks for the reader to parse
    return { rows: keep.map(g => g.map(t => t.replace(/\s+/g, " ").trim())), columns: cols.length };
  }

  function csv(t) {
    const q = v => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
    const head = t.rows[0], numeric = s => /^[-+$€£₹(]?\d[\d,.]*%?\)?$/.test(s.replace(/\s/g, ""));
    // the first row is a header when it holds words where the rows below hold numbers
    const isHead = head.some(Boolean) && head.filter(numeric).length < head.filter(Boolean).length / 2 && t.rows.slice(1).some(r => r.some(numeric));
    const rows = isHead ? t.rows : [head.map((_, i) => `Column ${i + 1}`), ...t.rows];
    const names = rows[0].map((h, i) => h || `Column ${i + 1}`);
    return [names, ...rows.slice(1)].map(r => r.map(q).join(",")).join("\n") + "\n";
  }

  async function close() { if (ready) { try { (await ready).terminate(); } catch (e) { /* already gone */ } ready = null; } }
  return { read, table, csv, close, defaults, named, LANGS };
})();
