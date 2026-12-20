/* Professional reports: the open table and the conversation about it, typeset as a PDF with Typst, in the browser.

   Typst (vendor/typst/, typst.ts 0.7 with Typst 0.14) compiles in WebAssembly with New Computer Modern, the LaTeX font, so
   the PDF reads like a LaTeX article: a title block and abstract, numbered sections, booktabs tables and numbered,
   captioned figures and tables. The report is written from what is on screen: the table's columns and quality, then each
   question with its answer, charts and tables, then an appendix with how each figure was computed (SQL, Python, tool calls).
   Everything stays on the device. The engine (about 8 MB over the wire) and fonts load the first time a report is made.

   The title, authors, abstract and sections can be edited in the panel; the Typst source can be edited directly too, and
   downloaded as one self-contained .typ file that compiles in Typst anywhere (typst.app, the typst command).
   Needs core.js ($, el), analyse.js (T, sig, dateText, saveBlob), chat.js (FileChat). Sets Report. */
const Report = (() => {
  const V = new URL("vendor/typst/", document.baseURI).href;
  const FONTS = ["NewCM10-Regular.otf", "NewCM10-Bold.otf", "NewCM10-Italic.otf", "NewCM10-BoldItalic.otf", "NewCMMath-Regular.otf", "DejaVuSansMono.ttf", "DejaVuSansMono-Bold.ttf"];
  let boot = null;
  function engine() {
    if (boot) return boot;
    boot = (async () => {
      const m = await import("../vendor/typst/typst.min.mjs");
      const [fonts, template, logo] = await Promise.all([
        Promise.all(FONTS.map(f => fetch(V + "fonts/" + f).then(r => { if (!r.ok) throw new Error("font"); return r.arrayBuffer(); }).then(b => new Uint8Array(b)))),
        fetch(new URL("assets/report.typ", document.baseURI)).then(r => r.text()),
        fetch(new URL("img/sahil-lab-logo-ink.png", document.baseURI)).then(r => r.arrayBuffer()).then(b => new Uint8Array(b)).catch(() => null)]);
      const c = m.createTypstCompiler();
      await c.init({ beforeBuild: [m.disableDefaultFontAssets(), m.loadFonts(fonts)], getModule: () => V + "typst_ts_web_compiler_bg.wasm" });
      return { m, c, template, logo };
    })();
    boot.catch(() => { boot = null; });
    return boot;
  }

  /* ---------- writing Typst ---------- */
  const esc = s => String(s == null ? "" : s).replace(/[\\#$*_`<>@\[\]~\/]/g, "\\$&").replace(/^(\s*)([=+\-]|\d+\.(?=\s))/gm, (m, a, b) => a + "\\" + b);
  const str = s => '"' + String(s == null ? "" : s).replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\r?\n/g, "\\n") + '"';
  const cell = s => "[" + esc(s) + "]";
  function math(tex, m, display) {
    try { const t = m.texToTypst(tex.trim()).value.replace(/(\d)\. (\d)/g, "$1.$2"); return display ? `$ ${t} $` : `$${t}$`; }
    catch (e) { return "`" + tex.replace(/`/g, "'") + "`"; }
  }
  /* inline Markdown (bold, italic, code, links, maths) to Typst markup */
  function inline(text, m) {
    const RE = /`([^`]+)`|\\\((.+?)\\\)|\$\$(.+?)\$\$|\$([^$\n]+?)\$|\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)|\*\*(.+?)\*\*|__(.+?)__|(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)|(?<![\w])_(?!\s)(.+?)(?<!\s)_(?![\w])/g;
    let out = "", at = 0, x;
    while ((x = RE.exec(text))) {
      out += esc(text.slice(at, x.index)); at = RE.lastIndex;
      if (x[1] !== undefined) out += "`" + x[1] + "`";
      else if (x[2] !== undefined) out += math(x[2], m);
      else if (x[3] !== undefined) out += math(x[3], m);
      else if (x[4] !== undefined) out += /[\\^_{}=]/.test(x[4]) && !/^\d/.test(x[4]) ? math(x[4], m) : esc("$" + x[4] + "$");
      else if (x[5] !== undefined) out += `#link(${str(x[6])})[${inline(x[5], m)}]`;
      else if (x[7] !== undefined || x[8] !== undefined) out += "*" + inline(x[7] !== undefined ? x[7] : x[8], m) + "*";
      else out += "_" + inline(x[9] !== undefined ? x[9] : x[10], m) + "_";
    }
    return out + esc(text.slice(at));
  }
  /* Markdown blocks (paragraphs, lists, tables, code, quotes, headings, display maths) to Typst */
  function markdown(md, m) {
    const lines = String(md || "").replace(/\r/g, "").split("\n"), out = [];
    let i = 0, para = [];
    const flush = () => { if (para.length) { out.push(inline(para.join(" "), m)); out.push(""); para = []; } };
    while (i < lines.length) {
      const l = lines[i];
      if (/^\s*```/.test(l)) { flush(); const lang = l.trim().slice(3).trim().replace(/[^\w+-]/g, ""); const body = []; i++; while (i < lines.length && !/^\s*```/.test(lines[i])) body.push(lines[i++]); i++; const fence = "`".repeat(Math.max(3, ...body.join("\n").match(/`+/g)?.map(s => s.length + 1) || [3])); out.push(fence + lang, ...body, fence, ""); continue; }
      if (/^\s*\$\$/.test(l)) { flush(); let tex = l.replace(/^\s*\$\$/, ""); if (/\$\$\s*$/.test(tex)) tex = tex.replace(/\$\$\s*$/, ""); else { i++; while (i < lines.length && !/\$\$\s*$/.test(lines[i])) tex += "\n" + lines[i++]; if (i < lines.length) tex += "\n" + lines[i].replace(/\$\$\s*$/, ""); } i++; out.push(math(tex, m, true), ""); continue; }
      if (/^\s*\|.*\|\s*$/.test(l)) {
        flush(); const rows = []; while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) rows.push(lines[i++]);
        const cells = r => r.trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim()), body = rows.filter(r => !/^\s*\|?\s*:?-{2,}/.test(r)).map(cells);
        if (body.length) { const head = body[0], rest = body.slice(1), num = head.map((_, j) => rest.length && rest.every(r => /^[-+$€£₹]?\s*[\d,.]+%?$|^$/.test(r[j] || "")));
          out.push(`#align(center, btable(columns: ${head.length}, align-cols: (${num.map(n => (n ? "right" : "left")).join(", ")},), header: (${head.map(c => "[" + inline(c, m) + "]").join(", ")},), rows: (${rest.map(r => "(" + head.map((_, j) => "[" + inline(r[j] || "", m) + "]").join(", ") + ",)").join(", ")},)))`, ""); }
        continue;
      }
      const h = /^(#{1,6})\s+(.*)$/.exec(l);
      if (h) { flush(); out.push(`#heading(level: 3, numbering: none, outlined: false)[${inline(h[2].replace(/#+\s*$/, ""), m)}]`, ""); i++; continue; }
      if (/^\s*>/.test(l)) { flush(); const q = []; while (i < lines.length && /^\s*>/.test(lines[i])) q.push(lines[i++].replace(/^\s*>\s?/, "")); out.push(`#note[${markdown(q.join("\n"), m).trim()}]`, ""); continue; }
      const li = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/.exec(l);
      if (li) { flush(); while (i < lines.length) { const y = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/.exec(lines[i]); if (!y) { if (lines[i].trim() && /^\s{2,}/.test(lines[i]) && out.length) { out[out.length - 1] += " " + inline(lines[i].trim(), m); i++; continue; } break; } const depth = Math.min(4, Math.floor(y[1].replace(/\t/g, "  ").length / 2)); out.push("  ".repeat(depth) + (/\d/.test(y[2]) ? "+ " : "- ") + inline(y[3], m)); i++; } out.push(""); continue; }
      if (/^\s*([-*_]\s*){3,}$/.test(l)) { flush(); i++; continue; }
      if (!l.trim()) { flush(); i++; continue; }
      para.push(l.trim()); i++;
    }
    flush();
    return out.join("\n");
  }

  /* ---------- what goes in the report, read from the page ---------- */
  const typeName = { num: "Number", date: "Date", cat: "Category", text: "Text" };
  function columnRows() {
    return T.cols.slice(0, 60).map(c => {
      const p = c.p || {}, filled = (c.n || 0) - (c.missing || 0);
      const sum = !p.n ? "No values" : c.kind === "num" ? `mean ${sig(p.mean)}, SD ${sig(p.sd)}; ${sig(p.min)} to ${sig(p.max)}` : c.kind === "date" ? `${dateText(p.min)} to ${dateText(p.max)}` : (p.top || []).slice(0, 3).map(([k, n]) => `${String(k).slice(0, 24)} (${n.toLocaleString("en-US")})`).join(", ");
      return [c.name, typeName[c.kind] || c.kind, filled.toLocaleString("en-US"), (c.missing || 0).toLocaleString("en-US"), (p.unique || 0).toLocaleString("en-US"), sum];
    });
  }
  async function turns() {
    const S = FileChat.S, log = [...(S.log || [])], out = [], msgs = [...document.querySelectorAll("#fc-thread .msg")];
    for (let k = 0; k < msgs.length; k++) {
      const u = msgs[k]; if (!u.classList.contains("user")) continue;
      const q = (u.querySelector(".you") || u).textContent.trim(), ai = msgs.slice(k + 1).find(x => x.classList.contains("ai")); if (!ai) continue;
      const at = log.findIndex(t => t.q === q); if (at < 0) continue; const t = log.splice(at, 1)[0];
      const visuals = [];
      for (const f of ai.querySelectorAll(".bubble figure.viz, .bubble figure.tcard")) {
        const title = (f.querySelector("h4") || {}).textContent || "", cap = (f.querySelector(".cap") || {}).textContent || "";
        if (f.classList.contains("tcard")) {
          const head = [...f.querySelectorAll("thead th")].map(x => x.textContent.trim()), rows = [...f.querySelectorAll("tbody tr")].slice(0, 30).map(r => [...r.children].map(x => x.textContent.trim()));
          if (head.length && rows.length) visuals.push({ kind: "table", title, cap, head, rows, num: head.map((_, j) => rows.every(r => /^[-+]?[\d,.]+%?$|^$/.test(r[j] || ""))) });
          continue;
        }
        const host = f.querySelector(".fig");
        if (host && host.querySelector("svg")) {
          try { const svg = (typeof VL !== "undefined" && await VL.printSVG(host).catch(() => null)) || await (await FileChat.chartFile(host, "svg")).text(); visuals.push({ kind: "chart", title, cap, svg, host }); continue; }
          catch (e) { /* drawn without an SVG */ } }
        const bars = host ? [...host.querySelectorAll(".barrow")] : [];
        if (bars.length) visuals.push({ kind: "table", title, cap, head: ["Group", "Value"], rows: bars.slice(0, 30).map(b => [(b.querySelector(".name") || {}).textContent || "", (b.querySelector(".val") || {}).textContent || ""]), num: [false, true] });
      }
      const sqlQ = typeof SQL !== "undefined" && SQL.looksLike(q) ? (() => { try { return SQL.clean(q); } catch (e) { return q.replace(/^\s*sql\s*:\s*/i, ""); } })() : null;
      out.push({ q, sql: sqlQ, a: tidy(t.a || ""), how: t.how, steps: t.steps || [], code: t.code || [], note: [...ai.querySelectorAll(".ainote")].map(n => n.textContent.trim()).filter(Boolean).pop() || "", visuals });
    }
    /* a report holds findings, not the conversation: small talk, questions that were not answered, answers with no figure,
       table or chart, and an earlier ask of a question that was asked again start unticked. The panel can tick them back. */
    out.forEach((t, i) => { t.title = heading(t); t.skip = !useful(t) || out.slice(i + 1).some(u => u.q.trim().toLowerCase() === t.q.trim().toLowerCase() && useful(u)); });
    return out;
  }
  const tidy = a => a.replace(/\n*_Read "[^_]*as you taught me\._\s*$/, "").replace(/\n*_These are the document's own sentences[^_]*_\s*$/, "").trim();
  function useful(t) {
    if (t.sql || t.visuals.length) return true;
    if (!t.how || t.how === "none" || t.how === "instant" || t.how === "general") return false;                     // not answered, or an everyday answer that is not about the file
    const a = t.a;
    if (/^(hi|hello|hey|thanks|thank you|ok|okay|great|nice|cool|bye|good (morning|afternoon|evening))\b[\s!.]*$/i.test(t.q.trim())) return false;
    if (/needs an AI model|couldn.t (calculate|work|verify|answer)|can.t work this one out|could not (answer|find)|No passage|Try asking|Analysis paused|is unavailable right now/i.test(a)) return false;
    return /\d/.test(a) && a.length >= 40;                                                                          // says something measurable
  }
  /* a section title that reads as a finding: the chart's or table's own title, else the question without its "show me" */
  function heading(t) {
    const v = t.visuals.find(x => x.title && x.title.length > 3);
    if (v) return v.title;
    const q = t.q.trim().replace(/^(please\s+)?(can|could|would) you\s+/i, "").replace(/^(please\s+)?(show|give|tell|plot|draw|chart|graph|list|find|get|calculate|compute)( me| us)?\s+(the\s+|a\s+|an\s+)?/i, "").replace(/^(what|which|who) (is|are|was|were) (the\s+)?/i, "").replace(/[?.!\s]+$/, "");
    return q ? q[0].toUpperCase() + q.slice(1) : t.q;
  }

  function defaults() {
    let who = ""; try { who = (JSON.parse(localStorage.getItem("studio-profile-v1") || "{}").name || "").trim(); } catch (e) { /* none */ }
    const name = T ? T.name : "your data";
    return { title: `Analysis of ${name}`, subtitle: "", authors: who, affiliation: "", date: new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }),
      abstract: "", keywords: "", paper: "us-letter", data: true, methods: true, skip: new Set() };
  }
  function autoAbstract(list) {
    const name = T.name, qs = list.filter(t => !t.skip);
    return `This report examines ${name}, a table of ${T.n.toLocaleString("en-US")} rows and ${T.cols.length} columns. ` +
      (qs.length ? `Section 1 describes the data and its quality; Section 2 reports ${qs.length === 1 ? "one finding" : qs.length + " findings"}${qs.length <= 3 ? ": " + qs.map(t => (t.title || t.q).replace(/[?.!\s]+$/, "")).join("; ") : ""}. ` : "It describes the data and its quality. ") +
      "Every figure was computed on the reader's device with Data AI Studio; the appendix shows how.";
  }

  /* a readable name for a query: the columns it returns ("channel, orders and revenue"), from its SELECT list */
  function sqlTitle(q) {
    const m = /^\s*(?:with\b[\s\S]*?\)\s*)?select\s+(?:distinct\s+)?([\s\S]+?)\s+from\s+([\w".]+)/i.exec(q);
    if (!m) return /^\s*summarize/i.test(q) ? "summary of every column" : "custom query";
    const parts = []; let depth = 0, cur = "";
    for (const ch of m[1]) { if (ch === "(") depth++; if (ch === ")") depth--; if (ch === "," && !depth) { parts.push(cur); cur = ""; } else cur += ch; }
    parts.push(cur);
    const names = parts.map(p => { const a = /\bas\s+("?)([^"]+)\1\s*$/i.exec(p.trim()); return (a ? a[2] : p.trim().replace(/^.*\./, "")).replace(/"/g, ""); }).filter(n => n && n.length < 40);
    const list = names.length > 4 ? names.slice(0, 3).concat("more") : names, from = m[2].replace(/"/g, "");
    return (names[0] === "*" ? "all columns" : list.length > 1 ? list.slice(0, -1).join(", ") + " and " + list[list.length - 1] : list[0] || "columns") + (from !== "data" ? ` from ${from}` : "");
  }
  /* the main.typ for the current choices. files: "map" (images as shadow files) or "inline" (one self-contained file) */
  function source(o, list, m, files, template) {
    const head = files === "inline" ? template.replace(/^\/\/.*$/gm, "").trim() + "\n\n" : `#import "/template.typ": *\n\n`;
    const fig = [], tabs = []; let n = 0;
    const authors = o.authors.split(/\s*[,;]\s*/).filter(Boolean);
    let s = head + `#show: report.with(\n  title: ${str(o.title || "Report")},\n` + (o.subtitle ? `  subtitle: ${str(o.subtitle)},\n` : "") +
      `  authors: (${authors.map(str).join(", ")}${authors.length === 1 ? "," : ""}),\n` + (o.affiliation ? `  affiliation: ${str(o.affiliation)},\n` : "") + (o.date ? `  date: ${str(o.date)},\n` : "") +
      `  short-title: ${str((o.title || "Report").slice(0, 70))},\n  brand: "Data AI Studio · Sahil Lab",\n  paper: ${str(o.paper)},\n` +
      (files === "inline" ? "" : `  logo: "/logo.png",\n`) +
      `  abstract: [${markdown(o.abstract || autoAbstract(list), m).trim()}],\n` + (o.keywords ? `  keywords: (${o.keywords.split(/\s*[,;]\s*/).filter(Boolean).map(str).join(", ")},),\n` : "") + `)\n\n`;
    const files_ = {};
    if (o.data) {
      const missing = T.cols.reduce((a, c) => a + (c.missing || 0), 0), cells = T.n * T.cols.length;
      s += `= Data <sec-data>\n${esc(T.name)}${T.format ? ` (${esc(T.format)})` : ""} holds *${T.n.toLocaleString("en-US")} rows* and *${T.cols.length} columns*. ` +
        `${cells ? `${(missing / cells * 100).toFixed(missing && missing / cells < 0.001 ? 2 : 1)}% of cells are empty` : "It is empty"}` + `${typeof T.dup === "number" ? `, and ${T.dup ? T.dup.toLocaleString("en-US") + " rows repeat another row exactly" : "no row repeats another"}` : ""}. ` +
        `@tab-columns describes each column${T.cols.length > 60 ? " (the first 60 of " + T.cols.length + ")" : ""}.\n\n`;
      const notes = T.cols.flatMap(c => (c.notes || []).map(x => `${c.name}: ${x}`)).concat(T.notes || []).slice(0, 8);
      s += `#figure(kind: table, caption: [The columns of the table, as read by Data AI Studio.],\n  btable(columns: (auto, auto, auto, auto, auto, 1fr), align-cols: (left, left, right, right, right, left), size: 8.4pt,\n    header: ([Column], [Type], [Filled], [Empty], [Distinct], [Summary]),\n    rows: (${columnRows().map(r => "(" + r.map(cell).join(", ") + ")").join(",\n      ")},))) <tab-columns>\n\n`;
      if (notes.length) s += "Notes on reading the file:\n" + notes.map(x => "- " + esc(x)).join("\n") + "\n\n";
    }
    const chosen = list.filter(t => !t.skip);
    if (chosen.length) {
      s += `= Findings <sec-findings>\n`;
      chosen.forEach((t, k) => {
        s += t.sql ? `== Query ${k + 1}: ${esc(sqlTitle(t.sql))} <q${k + 1}>\n\`\`\`sql\n${t.sql}\n\`\`\`\n${markdown(t.a.replace(/open \*\*Explore → SQL\*\*[^.]*\./, ""), m)}\n` : `== ${inline(t.title || t.q, m)} <q${k + 1}>\n${markdown(t.a, m)}\n`;
        t.visuals.forEach(v => {
          n++;
          if (v.kind === "chart") {
            const name = `/fig-${n}.svg`; files_[name] = v.svg; fig.push(n);
            const img = files === "inline" ? `image(bytes(${str(v.svg)}), format: "svg", width: 100%)` : `image(${str(name)}, width: 100%)`;
            s += `\n#figure(${img},\n  caption: [${inline(v.title || "Chart", m)}${v.cap ? ". " + inline(v.cap, m) : ""}]) <fig-${n}>\n\n`;
          } else {
            const wide = v.head.length > 5;
            s += `\n#figure(kind: table, caption: [${inline(v.title || "Result", m)}${v.cap ? ". " + inline(v.cap, m) : ""}],\n  btable(align-cols: (${v.num.map(x => (x ? "right" : "left")).join(", ")},), size: ${wide ? "7.6pt" : "8.8pt"},\n    header: (${v.head.map(cell).join(", ")},),\n    rows: (${v.rows.map(r => "(" + v.head.map((_, j) => cell(r[j] || "")).join(", ") + ",)").join(",\n      ")},))) <tab-${n}>\n\n`;
          }
        });
        if (t.note && !/^Read straight from|Nothing left this device|no AI/i.test(t.note)) s += `#text(size: 8.6pt, fill: luma(110))[_${esc(t.note)}_]\n\n`;      // how it was read is in the appendix, once
      });
    }
    if (o.methods && chosen.length) {
      s += `#pagebreak(weak: true)\n#set heading(numbering: "A.1")\n#counter(heading).update(0)\n= Methods and reproducibility <sec-methods>\n` +
        `Each answer above was worked out in the browser from the file itself; nothing was uploaded. This appendix lists the steps behind each one, so every figure can be checked or recomputed.\n\n`;
      const plain = chosen.map((t, k) => [t, k]).filter(([t]) => !t.steps.some(x => x && x.name && x.name !== "remember")), list = a => a.length === 1 ? a[0] : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
      const byReader = plain.filter(([t]) => t.how !== "study").map(([, k]) => `@q${k + 1}`), byStudy = plain.filter(([t]) => t.how === "study").map(([, k]) => `@q${k + 1}`);
      if (byReader.length) s += `The answers in ${list(byReader)} were read straight from the file by Data AI Studio's built-in reader (counts, totals, averages, grouped figures, correlations and Mann–Kendall trend tests), with no AI involved.${byStudy.length ? "" : "\n\n"}`;
      if (byStudy.length) s += ` The analyses in ${list(byStudy)} were computed by Data AI Studio's local analysis; their models, checks and validation are described with them.\n\n`; else if (byReader.length) s += "";
      chosen.forEach((t, k) => {
        const steps = t.steps.filter(x => x && x.name && x.name !== "remember"); if (!steps.length) return;
        s += t.sql ? `== Query ${k + 1} (@q${k + 1})\n` : `== ${inline(t.title || t.q, m)} (@q${k + 1})\n`;
        steps.forEach(x => {
          if (x.name === "run_sql") s += "SQL, run with DuckDB:\n```sql\n" + (() => { try { return SQL.clean(x.args && x.args.sql); } catch (e) { return String((x.args && x.args.sql) || "").trim(); } })() + "\n```\n";
          else if (x.name === "run_python") s += "Python (pandas, statsmodels), run with Pyodide:\n```python\n" + String((x.args && x.args.code) || "").trim() + "\n```\n";
          else s += `- \`${x.name}\` ${esc(JSON.stringify(x.args || {}).slice(0, 300))}\n`;
        });
        s += "\n";
      });
      s += `== Software\nData AI Studio by Sahil Lab (sahiljangra12.github.io/data-ai-studio), running in the reader's browser: DuckDB-WASM for SQL, Pyodide (Python 3.14 with pandas, statsmodels and scikit-learn) for analysis, Vega-Lite for charts, and Typst for this document. Report made on ${esc(o.date || new Date().toISOString().slice(0, 10))}.\n`;
    }
    return { src: s, files: files_ };
  }

  /* ---------- the panel ---------- */
  let ui = null, list = [], opts = null, custom = null, timer = 0, lastPdf = null, seq = 0;
  function build() {
    const d = el("dialog", "report-dialog"); d.setAttribute("aria-label", "Report");
    d.innerHTML = `<div class="rp-head"><b>Report</b><span class="rp-sub">Typeset PDF · LaTeX style · made on this device</span><button type="button" class="rp-x" aria-label="Close">✕</button></div>
      <div class="rp-body"><form class="rp-form" autocomplete="off">
        <label>Title<input name="title"></label><label>Subtitle<input name="subtitle" placeholder="Optional"></label>
        <label>Authors<input name="authors" placeholder="Separate names with commas"></label><label>Affiliation<input name="affiliation" placeholder="e.g. Johns Hopkins University"></label>
        <div class="rp-two"><label>Date<input name="date"></label><label>Paper<select name="paper"><option value="us-letter">US Letter</option><option value="a4">A4</option></select></label></div>
        <label>Abstract<textarea name="abstract" rows="5" placeholder="Written for you from the table and the questions. Type to replace it."></textarea></label>
        <label>Keywords<input name="keywords" placeholder="Comma-separated, optional"></label>
        <fieldset><legend>Sections</legend><label class="rp-tick"><input type="checkbox" name="data" checked> 1 Data: the columns and their quality</label>
          <div class="rp-qs"></div><label class="rp-tick"><input type="checkbox" name="methods" checked> Appendix: methods and code</label></fieldset>
        <details class="rp-src"><summary>Typst source</summary><p class="rp-hint">Edit the document directly. Changes here replace the fields above until you reset.</p><textarea name="src" rows="12" spellcheck="false"></textarea><button type="button" class="rp-reset">Reset to the generated source</button></details>
      </form>
      <div class="rp-view"><div class="rp-status" role="status"></div><div class="rp-pages" aria-label="Preview"></div></div></div>
      <div class="rp-foot"><button type="button" class="rp-pdf">Download PDF</button><button type="button" class="rp-typ">Typst source (.typ)</button></div>`;
    document.body.append(d);
    const f = d.querySelector("form");
    f.addEventListener("input", e => { if (e.target.name === "src") { custom = e.target.value; } else readForm(); schedule(); });
    f.addEventListener("submit", e => e.preventDefault());
    d.querySelector(".rp-x").onclick = () => d.close();
    d.addEventListener("click", e => { if (e.target === d) d.close(); });
    d.querySelector(".rp-reset").onclick = () => { custom = null; d.querySelector("textarea[name=src]").value = ""; schedule(0); };
    d.querySelector(".rp-pdf").onclick = () => { if (lastPdf) saveBlob(new Blob([lastPdf], { type: "application/pdf" }), slug(opts.title) + ".pdf"); };
    d.querySelector(".rp-typ").onclick = async () => { const e = await engine(); const text = custom || source(opts, list, e.m, "inline", e.template).src; saveBlob(new Blob([text], { type: "text/plain" }), slug(opts.title) + ".typ"); };
    return d;
  }
  const slug = t => String(t || "report").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 70) || "report";
  function readForm() {
    const f = ui.querySelector("form"), v = n => f.elements[n].value.trim();
    Object.assign(opts, { title: v("title"), subtitle: v("subtitle"), authors: v("authors"), affiliation: v("affiliation"), date: v("date"), abstract: f.elements.abstract.value.trim(), keywords: v("keywords"), paper: v("paper"), data: f.elements.data.checked, methods: f.elements.methods.checked });
    list.forEach((t, i) => { const c = f.querySelector(`input[data-q="${i}"]`); t.skip = c && !c.checked; });
  }
  function fillForm() {
    const f = ui.querySelector("form");
    ["title", "subtitle", "authors", "affiliation", "date", "keywords", "paper"].forEach(n => { f.elements[n].value = opts[n] || ""; });
    f.elements.abstract.value = opts.abstract; f.elements.data.checked = opts.data; f.elements.methods.checked = opts.methods;
    const qs = ui.querySelector(".rp-qs"); qs.replaceChildren();
    if (list.length) { qs.append(el("p", "rp-hint", "2 Findings to include (small talk and unanswered questions start unticked)")); list.forEach((t, i) => { const l = el("label", "rp-tick"), c = el("input"); c.type = "checkbox"; c.checked = !t.skip; c.dataset.q = i; l.append(c, document.createTextNode(" " + (t.q.length > 80 ? t.q.slice(0, 79) + "…" : t.q))); qs.append(l); }); }
    else qs.append(el("p", "rp-hint", "Ask questions in the chat and they appear here as sections, with their charts and tables."));
  }
  function schedule(ms = 450) { clearTimeout(timer); seq++; const st = ui && ui.querySelector(".rp-status"); if (st) { st.classList.remove("bad"); st.textContent = "Typesetting…"; } timer = setTimeout(render, ms); }
  async function render() {
    const my = ++seq, status = ui.querySelector(".rp-status"), pages = ui.querySelector(".rp-pages"), pdfB = ui.querySelector(".rp-pdf");
    status.classList.remove("bad"); status.textContent = boot ? "Typesetting…" : "Loading the typesetter (first time only)…";
    try {
      const e = await engine(); if (my !== seq) return;
      const { src, files } = source(opts, list, e.m, "map", e.template), text = custom || src;
      const area = ui.querySelector("textarea[name=src]"); if (!custom && document.activeElement !== area) area.value = src;
      e.c.addSource("/template.typ", e.template); e.c.addSource("/main.typ", text);
      if (e.logo) e.c.mapShadow("/logo.png", e.logo);
      const enc = new TextEncoder(); Object.entries(files).forEach(([p, svg]) => e.c.mapShadow(p, enc.encode(svg)));
      const t0 = performance.now(), r = await e.c.compile({ mainFilePath: "/main.typ", format: 1, diagnostics: "full" });
      if (my !== seq) return;
      const errs = (r.diagnostics || []).filter(x => x.severity === "error");
      if (!r.result || errs.length) { status.textContent = "The document has an error: " + (errs[0] ? `${errs[0].message} (line ${String(errs[0].range || "").split(":")[0] * 1 + 1 || "?"})` : "it could not be typeset."); status.classList.add("bad"); return; }
      lastPdf = r.result; pdfB.disabled = false;
      await preview(r.result, pages, my);
      if (my === seq) status.textContent = `${ui.querySelectorAll(".rp-pages canvas").length} pages · typeset in ${Math.round(performance.now() - t0)} ms`;
    } catch (err) { console.warn("report", err); status.textContent = "The report could not be made just now. Check the connection (the typesetter downloads the first time) and try again."; status.classList.add("bad"); }
  }
  async function preview(bytes, box, my) {
    const pdfjs = await import("../vendor/pdf.min.mjs"); pdfjs.GlobalWorkerOptions.workerSrc = new URL("assets/pdf-worker.mjs", document.baseURI).href;
    const task = pdfjs.getDocument({ data: bytes.slice(), isEvalSupported: false }), doc = await task.promise, out = [], done = () => task.destroy().catch(() => {});
    const W = Math.min(820, Math.max(260, box.clientWidth - 24)), dpr = Math.min(2, devicePixelRatio || 1);
    for (let p = 1; p <= doc.numPages; p++) {
      if (my !== seq) { done(); return; }
      const page = await doc.getPage(p), vp0 = page.getViewport({ scale: 1 }), vp = page.getViewport({ scale: W / vp0.width * dpr }), c = el("canvas");
      c.width = Math.round(vp.width); c.height = Math.round(vp.height); c.style.width = W + "px"; c.setAttribute("aria-label", `Page ${p}`);
      await page.render({ canvas: c, canvasContext: c.getContext("2d"), viewport: vp }).promise; out.push(c);
    }
    done();
    if (my === seq) box.replaceChildren(...out);
  }
  async function open() {
    if (typeof T === "undefined" || !T) return;
    ui = ui || build(); opts = defaults(); custom = null; lastPdf = null;
    ui.querySelector(".rp-pdf").disabled = true; ui.querySelector(".rp-pages").replaceChildren(); ui.querySelector(".rp-src").open = false;
    const st = ui.querySelector(".rp-status"); st.classList.remove("bad"); st.textContent = "Typesetting…";
    list = await turns(); fillForm();
    if (!ui.open) ui.showModal();
    schedule(0);
  }
  return { open, engine, markdown: (md, m) => markdown(md, m), source, turns, esc };
})();
