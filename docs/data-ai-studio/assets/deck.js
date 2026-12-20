/* Save → Slides and Save → LaTeX: the findings of a conversation as an editable PowerPoint deck, or as a LaTeX article
   (a .zip with main.tex and its figures). Both are written from the same findings as the typeset report (report.js:
   small talk and unanswered questions are left out) and from the computed results only; nothing is invented.

   PowerPoint: PptxGenJS (vendor/pptxgenjs/, MIT), loaded the first time. Charts are native PowerPoint charts made from
   the chart's own data (bars, lines, scatter, histogram), so they can be restyled and their data edited in PowerPoint;
   anything else is a picture. Tables are real tables. The full answer is in each slide's speaker notes.
   LaTeX: article class, booktabs tables, figures as PNG (drawn by Vega-Lite at 3×), a methods appendix with the code
   that produced each figure. Compiles with pdflatex, xelatex or Overleaf as it is.
   Needs core.js (el), analyse.js (T, saveBlob), report.js (Report), vl.js (VL), overview.js (Overview), chat.js (FileChat). */
const Deck = (() => {
  const INK = "1F2328", INK2 = "57606A", LINE = "D0D7DE", SERIES = ["2A78D6", "EB6834", "1BAF7A", "EDA100", "E87BA4", "008300", "6250D6", "E34948"];
  let lib = null;
  const loadLib = () => lib || (lib = new Promise((ok, no) => {
    if (window.PptxGenJS) return ok(window.PptxGenJS);
    const s = document.createElement("script"); s.src = new URL("vendor/pptxgenjs/pptxgen.bundle.js", document.baseURI).href;
    s.onload = () => (window.PptxGenJS ? ok(window.PptxGenJS) : no(new Error("PowerPoint writer did not load")));
    s.onerror = () => { lib = null; no(new Error("PowerPoint writer could not be downloaded")); }; document.head.append(s);
  }));

  /* ---------- the findings ---------- */
  const plain = md => String(md || "").replace(/```[\s\S]*?```/g, "").replace(/^\s*\|.*\|\s*$/gm, "").replace(/!\[[^\]]*\]\([^)]*\)/g, "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/\*\*([^*]+)\*\*/g, "$1").replace(/(^|[^*])\*([^*\n]+)\*/g, "$1$2").replace(/`([^`]+)`/g, "$1").replace(/^#+\s*/gm, "").replace(/\$\$?([^$]+)\$\$?/g, "$1").replace(/\n{3,}/g, "\n\n").trim();
  function bullets(md, max = 4) {
    const lines = plain(md).split(/\n+/).map(l => l.replace(/^\s*[-*•]\s+|^\s*\d+[.)]\s+/, "").trim()).filter(l => l && !/^(Checked|Based on|Read straight|Worked for|Built-in answer)/i.test(l));
    const out = [];
    for (const l of lines) { for (const s of l.split(/(?<=[.!?])\s+(?=[A-Z0-9])/)) { if (s.length > 3) out.push(s.length > 190 ? s.slice(0, 187).replace(/\s+\S*$/, "") + "…" : s); if (out.length >= max) return out; } }
    return out;
  }
  async function findings() {
    if (typeof Report === "undefined") throw new Error("The report module is not loaded.");
    return (await Report.turns()).filter(t => !t.skip);
  }
  const who = () => { try { return (JSON.parse(localStorage.getItem("studio-profile-v1") || "{}").name || "").trim(); } catch (e) { return ""; } };
  const today = () => new Date().toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" });
  const nameOf = () => (typeof T !== "undefined" && T ? T.name : FileChat.fileName());
  const baseName = () => String(nameOf() || "analysis").replace(/\.[a-z0-9.]+$/i, "").replace(/[^\w .-]+/g, " ").trim() || "analysis";

  /* a chart's own numbers, from the drawing's inputs, for a native PowerPoint chart */
  function chartData(host) {
    const x = host && typeof VL !== "undefined" && VL.live.get(host); if (!x) return null; const o = x.o || {};
    if (x.kind === "bars") {
      const R = (o.rows || []).filter(r => isFinite(r.value)); if (!R.length) return null;
      if (o.series && o.series.length) { const labels = [...new Set(R.map(r => r.label))]; return { type: "bar", horizontal: true, data: o.series.map(s => ({ name: s, labels, values: labels.map(l => { const r = R.find(z => z.label === l && z.s === s); return r ? r.value : null; }) })), xTitle: o.xLabel || "" }; }
      return { type: "bar", horizontal: true, data: [{ name: o.xLabel || o.unit || "Value", labels: R.map(r => String(r.label)), values: R.map(r => r.value) }], xTitle: o.xLabel || "" };
    }
    if (x.kind === "line") {
      const S = o.series || [], toX = v => (o.x === "date" ? (typeof v === "number" ? v : Date.parse(v)) : +v);
      const xs = [...new Set(S.flatMap(s => (s.pts || []).map(p => toX(p[0])).filter(isFinite)))].sort((a, b) => a - b).slice(0, 400); if (xs.length < 2) return null;
      const monthly = o.x === "date" && xs.every(v => new Date(v).getUTCDate() === 1), M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
      const lab = v => (o.x === "date" ? (monthly ? `${M[new Date(v).getUTCMonth()]} ${new Date(v).getUTCFullYear()}` : new Date(v).toISOString().slice(0, 10)) : String(+(+v).toPrecision(10)));
      return { type: "line", data: S.map(s => { const m = new Map((s.pts || []).map(p => [toX(p[0]), +p[1]])); return { name: s.name || "Value", labels: xs.map(lab), values: xs.map(v => (m.has(v) ? m.get(v) : null)) }; }), yTitle: o.yLabel || "" };
    }
    if (x.kind === "scatter") {
      const P = (o.pts || []).filter(p => isFinite(p.x) && isFinite(p.y)), step = Math.max(1, Math.ceil(P.length / 1500)), Q = P.filter((_, i) => i % step === 0); if (Q.length < 2) return null;
      return { type: "scatter", data: [{ name: "X", values: Q.map(p => p.x) }, { name: o.yLabel || "y", values: Q.map(p => p.y) }], xTitle: o.xLabel || "", yTitle: o.yLabel || "" };
    }
    if (x.kind === "hist") {
      const v = (o.values || []).filter(isFinite); if (v.length < 2) return null;
      const lo = Math.min(...v), hi = Math.max(...v), k = Math.max(6, Math.min(30, Math.ceil(Math.log2(v.length) + 1))), w = (hi - lo) / k || 1, c = new Array(k).fill(0);
      v.forEach(z => c[Math.min(k - 1, Math.floor((z - lo) / w))]++);
      const f = z => String(+z.toPrecision(3));
      return { type: "bar", horizontal: false, data: [{ name: "Rows", labels: c.map((_, i) => `${f(lo + i * w)}–${f(lo + (i + 1) * w)}`), values: c }], xTitle: o.xLabel || "", yTitle: "Rows", gap: 15 };
    }
    return null;
  }
  async function picture(host) {
    if (!host) return null;
    try { const p = typeof VL !== "undefined" && await VL.printPNG(host, 900, 2); if (p) return { data: await blobURL(p.blob), w: p.w, h: p.h }; } catch (e) { /* fall back to the screen drawing */ }
    try { const b = await FileChat.chartFile(host, "png"), im = await bitmap(b); return { data: await blobURL(b), w: im.width, h: im.height }; } catch (e) { return null; }
  }
  const blobURL = b => new Promise(ok => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(b); });
  const bitmap = b => new Promise((ok, no) => { const im = new Image(), u = URL.createObjectURL(b); im.onload = () => { URL.revokeObjectURL(u); ok(im); }; im.onerror = no; im.src = u; });

  /* ---------- PowerPoint ---------- */
  async function slides() {
    const P = await loadLib(), list = await findings(), pres = new P();
    pres.layout = "LAYOUT_WIDE"; pres.author = who() || "Data AI Studio"; pres.company = "Sahil Lab"; pres.title = `Analysis of ${nameOf()}`;
    const W = 13.333, FONT = "Calibri";
    pres.defineSlideMaster({ title: "STUDIO", background: { color: "FFFFFF" }, objects: [
      { line: { x: 0.6, y: 6.95, w: W - 1.2, h: 0, line: { color: LINE, width: 0.75 } } },
      { text: { text: `Data AI Studio · Sahil Lab   |   ${nameOf()}`, options: { x: 0.6, y: 7.0, w: 9, h: 0.3, fontFace: FONT, fontSize: 9, color: INK2 } } }],
      slideNumber: { x: W - 1.1, y: 7.0, w: 0.5, h: 0.3, fontFace: FONT, fontSize: 9, color: INK2, align: "right" } });
    const head = (s, t, sub) => { s.addText(t, { x: 0.6, y: 0.35, w: W - 1.2, h: 0.75, fontFace: FONT, fontSize: 26, bold: true, color: INK, fit: "shrink", valign: "top" }); if (sub) s.addText(sub, { x: 0.6, y: 1.05, w: W - 1.2, h: 0.35, fontFace: FONT, fontSize: 13, color: INK2 }); };
    // title
    let s = pres.addSlide();
    s.background = { color: "0E1116" };
    s.addText(`Analysis of ${nameOf()}`, { x: 0.8, y: 2.1, w: W - 1.6, h: 1.3, fontFace: FONT, fontSize: 40, bold: true, color: "FFFFFF", fit: "shrink" });
    s.addText(`${T.n.toLocaleString("en-US")} observations · ${T.cols.length} variables · ${list.length} finding${list.length === 1 ? "" : "s"}`, { x: 0.8, y: 3.45, w: W - 1.6, h: 0.5, fontFace: FONT, fontSize: 18, color: "B6BEC9" });
    s.addText([who(), today()].filter(Boolean).join("   ·   "), { x: 0.8, y: 4.1, w: W - 1.6, h: 0.4, fontFace: FONT, fontSize: 14, color: "8B949E" });
    s.addText("Data AI Studio · A product of Sahil Lab", { x: 0.8, y: 6.6, w: W - 1.6, h: 0.4, fontFace: FONT, fontSize: 11, color: "8B949E" });
    // the data
    s = pres.addSlide({ masterName: "STUDIO" }); head(s, "The data", "Computed on the device from the whole table");
    const o = typeof Overview !== "undefined" ? Overview.compute(T) : null;
    const k = [["Observations", T.n.toLocaleString("en-US")], ["Variables", String(T.cols.length)], ...(o ? [["Missing cells", (o.cells ? (100 * o.miss / o.cells).toFixed(1) : "0") + "%"], ["Duplicate rows", o.dup.count.toLocaleString("en-US")]] : [])];
    k.forEach(([a, b], i) => { const x = 0.6 + i * 3.08; s.addShape(pres.ShapeType.roundRect, { x, y: 1.6, w: 2.9, h: 1.15, fill: { color: "F6F8FA" }, line: { color: LINE, width: 0.75 }, rectRadius: 0.08 }); s.addText(a, { x: x + 0.2, y: 1.7, w: 2.5, h: 0.35, fontFace: FONT, fontSize: 12, color: INK2 }); s.addText(b, { x: x + 0.2, y: 2.05, w: 2.5, h: 0.6, fontFace: FONT, fontSize: 26, bold: true, color: INK }); });
    const vars = T.cols.slice(0, 10).map(c => [c.name, ({ num: "Number", date: "Date", cat: "Category", text: "Text" })[c.kind] || c.kind, (typeof Overview !== "undefined" && Overview.descFor(T, c.name)) || c.label || (typeof Overview !== "undefined" ? Overview.semantic(c) + " (inferred)" : ""), T.n ? (100 * c.missing / T.n).toFixed(1) + "%" : "0%"]);
    s.addTable([["Variable", "Type", "Meaning", "Missing"].map(t => ({ text: t, options: { bold: true, color: INK2, fill: { color: "F6F8FA" } } })), ...vars], { x: 0.6, y: 3.0, w: W - 1.2, colW: [3.0, 1.6, 5.9, 1.63], fontFace: FONT, fontSize: 11, color: INK, border: { type: "solid", pt: 0.5, color: LINE }, rowH: 0.3, autoPage: false });
    if (T.cols.length > 10) s.addText(`and ${T.cols.length - 10} more variables`, { x: 0.6, y: 6.55, w: 6, h: 0.3, fontFace: FONT, fontSize: 10, color: INK2, italic: true });
    // findings
    for (const t of list) {
      const vis = t.visuals.length ? t.visuals : [null];
      for (let vi = 0; vi < vis.length; vi++) {
        const v = vis[vi]; s = pres.addSlide({ masterName: "STUDIO" });
        head(s, vi ? (v && v.title) || t.title : t.title, vi ? "" : t.q !== t.title ? `Question: ${t.q.slice(0, 140)}` : "");
        const pts = vi ? [] : bullets(t.a), textW = v ? 4.6 : W - 1.2;
        if (pts.length) s.addText(pts.map(p => ({ text: p, options: { bullet: { code: "25AA" }, paraSpaceAfter: 8 } })), { x: 0.6, y: 1.6, w: textW, h: 5.1, fontFace: FONT, fontSize: v ? 15 : 18, color: INK, valign: "top", fit: "shrink" });
        const vx = pts.length ? 5.5 : 0.6, vw = W - 0.6 - vx, vy = 1.6, vh = 5.1;
        if (v && v.kind === "table") {
          const rows = [v.head.map(h => ({ text: h, options: { bold: true, color: INK2, fill: { color: "F6F8FA" } } })), ...v.rows.slice(0, 14).map(r => r.map((c, j) => ({ text: String(c), options: { align: v.num[j] ? "right" : "left" } })))];
          s.addTable(rows, { x: vx, y: vy, w: vw, fontFace: FONT, fontSize: v.rows.length > 10 ? 10 : 12, color: INK, border: { type: "solid", pt: 0.5, color: LINE }, autoPage: false });
          if (v.rows.length > 14) s.addText(`First 14 of ${v.rows.length} rows`, { x: vx, y: 6.55, w: vw, h: 0.3, fontFace: FONT, fontSize: 10, color: INK2, italic: true });
        } else if (v && v.kind === "chart") {
          const d = chartData(v.host);
          if (d) {
            const T2 = d.type === "line" ? pres.ChartType.line : d.type === "scatter" ? pres.ChartType.scatter : pres.ChartType.bar;
            const opt = { x: vx, y: vy, w: vw, h: vh, chartColors: SERIES.slice(0, Math.max(1, d.data.length)), showLegend: d.data.length > 1 && d.type !== "scatter", legendPos: "t", legendFontFace: FONT,
              catAxisLabelFontFace: FONT, valAxisLabelFontFace: FONT, catAxisLabelFontSize: 11, valAxisLabelFontSize: 11, catAxisLabelColor: INK2, valAxisLabelColor: INK2,
              valGridLine: { color: "E5E7EB", size: 0.5 }, catGridLine: { style: "none" }, valAxisLineShow: false };
            const allPos = d.data.every(z => z.values.every(v => v === null || v >= 0));
            if (d.type === "bar" && allPos) opt.valAxisMinVal = 0;            // bars start at zero: a cut axis exaggerates gaps
            if (d.type === "bar") Object.assign(opt, { barDir: d.horizontal ? "bar" : "col", barGapWidthPct: d.gap || 60, catAxisOrientation: d.horizontal ? "maxMin" : "minMax", showValue: d.data[0].labels.length <= 15 && d.data.length === 1, dataLabelFontSize: 10, dataLabelColor: INK, dataLabelFormatCode: "#,##0.##" });
            if (d.type === "line") Object.assign(opt, { lineSize: 2, lineDataSymbol: d.data[0].labels.length > 40 ? "none" : "circle", lineDataSymbolSize: 5 });
            if (d.type === "scatter") Object.assign(opt, { lineSize: 0, lineDataSymbol: "circle", lineDataSymbolSize: 5 });
            if (d.xTitle) Object.assign(opt, d.type === "bar" && d.horizontal ? { showValAxisTitle: true, valAxisTitle: d.xTitle } : { showCatAxisTitle: true, catAxisTitle: d.xTitle });
            if (d.yTitle) Object.assign(opt, { showValAxisTitle: true, valAxisTitle: d.yTitle });
            Object.assign(opt, { valAxisTitleFontSize: 11, catAxisTitleFontSize: 11, valAxisTitleColor: INK2, catAxisTitleColor: INK2 });
            s.addChart(T2, d.data, opt);
          } else {
            const p = await picture(v.host);
            if (p) { const r = Math.min(vw / p.w, vh / p.h); s.addImage({ data: p.data, x: vx + (vw - p.w * r) / 2, y: vy, w: p.w * r, h: p.h * r }); }
          }
          if (v.cap) s.addText(v.cap, { x: vx, y: 6.55, w: vw, h: 0.3, fontFace: FONT, fontSize: 10, color: INK2, italic: true, fit: "shrink" });
        }
        s.addNotes(`${t.q}\n\n${plain(t.a)}${t.note ? "\n\n" + t.note : ""}`);
      }
    }
    // method
    s = pres.addSlide({ masterName: "STUDIO" }); head(s, "How this was worked out");
    const langs = new Set(); list.forEach(t => { if (t.sql) langs.add("SQL (DuckDB)"); (t.steps || []).forEach(x => { if (!x || !x.name) return; langs.add(x.name === "run_sql" ? "SQL (DuckDB)" : x.name === "run_python" ? "Python (pandas, statsmodels)" : "the studio's built-in statistics"); }); });
    s.addText([`Every number on these slides was computed from ${nameOf()} on the analyst's own device with Data AI Studio${langs.size ? ", using " + [...langs].join(", ") : ""}.`,
      "Charts are native PowerPoint charts built from the computed values: click one and choose Edit Data to see them.",
      "Associations shown here are not evidence of cause unless a design for that was used.",
      "The full answer to each question is in the speaker notes."].map(p => ({ text: p, options: { bullet: { code: "25AA" }, paraSpaceAfter: 10 } })),
      { x: 0.6, y: 1.5, w: W - 1.2, h: 4.8, fontFace: FONT, fontSize: 17, color: INK, valign: "top" });
    const blob = await pres.write({ outputType: "blob" });
    saveBlob(blob, `${baseName()}-slides.pptx`);
    return { slides: pres.slides.length, findings: list.length };
  }

  /* ---------- LaTeX ---------- */
  const tex = s => String(s == null ? "" : s).replace(/\\/g, "\\textbackslash{}").replace(/([#$%&_{}])/g, "\\$1").replace(/~/g, "\\textasciitilde{}").replace(/\^/g, "\\textasciicircum{}")
    .replace(/[−–]/g, "--").replace(/—/g, "---").replace(/≥/g, "$\\geq$").replace(/≤/g, "$\\leq$").replace(/×/g, "$\\times$").replace(/±/g, "$\\pm$").replace(/ρ/g, "$\\rho$").replace(/²/g, "$^2$").replace(/[“”]/g, '"').replace(/[‘’]/g, "'").replace(/…/g, "\\ldots{}").replace(/°/g, "\\textdegree{}");
  function texInline(md) {                                         // bold, italic and code from Markdown; everything else escaped
    const parts = []; let rest = plainKeep(md), m; const re = /\*\*([^*]+)\*\*|`([^`]+)`|(^|[^*])\*([^*\n]+)\*/;
    while ((m = re.exec(rest))) { parts.push(tex(rest.slice(0, m.index) + (m[3] || ""))); parts.push(m[1] ? `\\textbf{${tex(m[1])}}` : m[2] ? `\\texttt{${tex(m[2])}}` : `\\emph{${tex(m[4])}}`); rest = rest.slice(m.index + m[0].length); }
    return parts.join("") + tex(rest);
  }
  const plainKeep = md => String(md || "").replace(/!\[[^\]]*\]\([^)]*\)/g, "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").replace(/\$\$?([^$]+)\$\$?/g, "$1");
  function texBody(md) {
    const out = []; let list = null;
    for (const raw of String(md || "").replace(/```[\s\S]*?```/g, "").split("\n")) {
      const l = raw.trim();
      if (/^\|.*\|$/.test(l) || /^(Checked|Based on|Read straight|Worked for)/i.test(l)) continue;
      const b = /^[-*•]\s+(.*)|^\d+[.)]\s+(.*)/.exec(l);
      if (b) { if (!list) { list = []; } list.push(`  \\item ${texInline(b[1] || b[2])}`); continue; }
      if (list) { out.push("\\begin{itemize}", ...list, "\\end{itemize}"); list = null; }
      if (/^#+\s/.test(l)) out.push(`\\paragraph{${texInline(l.replace(/^#+\s*/, ""))}}`); else if (l) out.push(texInline(l) + "\n"); else out.push("");
    }
    if (list) out.push("\\begin{itemize}", ...list, "\\end{itemize}");
    return out.join("\n").replace(/\n{3,}/g, "\n\n").trim();
  }
  function texTable(v, label) {
    const cols = v.head.map((_, j) => (v.num[j] ? "r" : "l")).join(""), rows = v.rows.slice(0, 40);
    return [`\\begin{table}[htbp]\n\\centering\n\\small`, v.title ? `\\caption{${tex(v.title)}}` : "", `\\label{${label}}`, `\\begin{tabular}{${cols}}`, "\\toprule",
      v.head.map(h => `\\textbf{${tex(h)}}`).join(" & ") + " \\\\", "\\midrule", ...rows.map(r => r.map(c => tex(c)).join(" & ") + " \\\\"), "\\bottomrule", "\\end{tabular}",
      v.cap || v.rows.length > 40 ? `\\par\\smallskip\\footnotesize ${tex(v.cap || "")}${v.rows.length > 40 ? ` First 40 of ${v.rows.length} rows.` : ""}` : "", "\\end{table}"].filter(Boolean).join("\n");
  }
  async function latex() {
    const list = await findings(), files = [], fig = { n: 0 }, tab = { n: 0 };
    const o = typeof Overview !== "undefined" ? Overview.compute(T) : null, author = who();
    const varRows = T.cols.slice(0, 40).map(c => [c.name, ({ num: "number", date: "date", cat: "category", text: "text" })[c.kind] || c.kind, (typeof Overview !== "undefined" && Overview.descFor(T, c.name)) || c.label || (typeof Overview !== "undefined" ? Overview.semantic(c) + " (inferred)" : ""), T.n ? (100 * c.missing / T.n).toFixed(1) + "\\%" : "0\\%"]);
    const L = [];
    L.push("% Written by Data AI Studio (Sahil Lab). Compiles with pdflatex, xelatex or on Overleaf.", "\\documentclass[11pt]{article}", "\\usepackage[margin=1in]{geometry}", "\\usepackage[T1]{fontenc}", "\\usepackage[utf8]{inputenc}", "\\usepackage{lmodern}",
      "\\usepackage{booktabs}", "\\usepackage{graphicx}", "\\usepackage{float}", "\\usepackage{caption}", "\\usepackage{listings}", "\\usepackage{xcolor}", "\\usepackage{textcomp}", "\\usepackage[hidelinks]{hyperref}",
      "\\lstset{basicstyle=\\ttfamily\\footnotesize,breaklines=true,columns=fullflexible,frame=single,rulecolor=\\color{black!25},upquote=true}", "\\setlength{\\parskip}{0.5em}\\setlength{\\parindent}{0pt}", "",
      `\\title{Analysis of ${tex(nameOf())}}`, `\\author{${tex(author || "")}}`, `\\date{${tex(today())}}`, "", "\\begin{document}", "\\maketitle", "",
      "\\begin{abstract}", tex(`This article examines ${nameOf()}, a table of ${T.n.toLocaleString("en-US")} observations and ${T.cols.length} variables, and reports ${list.length === 1 ? "one finding" : list.length + " findings"}. Every figure was computed from the data on the analyst's device with Data AI Studio; the appendix gives the code behind each result.`), "\\end{abstract}", "",
      "\\section{Data}", tex(`The table has ${T.n.toLocaleString("en-US")} observations and ${T.cols.length} variables.`) + (o ? ` ${(o.cells ? (100 * o.miss / o.cells).toFixed(1) : "0")}\\% of cells are empty and ${o.dup.count.toLocaleString("en-US")} rows exactly repeat an earlier row.` : ""), "",
      "\\begin{table}[htbp]\n\\centering\n\\small", "\\caption{Variables}", "\\label{tab:vars}", "\\begin{tabular}{llp{0.45\\linewidth}r}", "\\toprule", "\\textbf{Variable} & \\textbf{Type} & \\textbf{Meaning} & \\textbf{Missing} \\\\", "\\midrule",
      ...varRows.map(r => [tex(r[0]), tex(r[1]), tex(r[2]), r[3]].join(" & ") + " \\\\"), "\\bottomrule", "\\end{tabular}", T.cols.length > 40 ? `\\par\\footnotesize First 40 of ${T.cols.length} variables.` : "", "\\end{table}", "");
    if (o && o.warn.length) L.push("\\paragraph{Data quality.}", "\\begin{itemize}", ...o.warn.slice(0, 10).map(w => `  \\item ${tex(w[1])}`), "\\end{itemize}", "");
    L.push("\\section{Results}", "");
    for (const t of list) {
      L.push(`\\subsection{${tex(t.title)}}`, t.q !== t.title ? `\\emph{Question: ${tex(t.q)}}\n` : "", texBody(t.a), "");
      for (const v of t.visuals) {
        if (v.kind === "table") { tab.n++; L.push(texTable(v, `tab:r${tab.n}`), ""); continue; }
        const host = v.host; let png = null;
        try { png = typeof VL !== "undefined" && host ? await VL.printPNG(host, 760, 3) : null; } catch (e) { png = null; }
        if (!png && host) { try { const b = await FileChat.chartFile(host, "png"); png = { blob: b }; } catch (e) { png = null; } }
        if (!png) continue;
        fig.n++; const name = `figures/figure${fig.n}.png`; files.push([name, new Uint8Array(await png.blob.arrayBuffer())]);
        L.push("\\begin{figure}[htbp]", "\\centering", `\\includegraphics[width=0.92\\linewidth]{${name}}`, `\\caption{${tex(v.title || t.title)}${v.cap ? ". " + tex(v.cap) : ""}}`, `\\label{fig:${fig.n}}`, "\\end{figure}", "");
      }
    }
    L.push("\\section{Limitations}", "Results describe the data as given. Associations are not evidence of cause unless the design supports it. Values the studio inferred (variable meanings marked inferred) should be checked against the data's documentation.", "");
    const stepsOf = t => (t.steps || []).filter(x => x && x.name && x.name !== "remember");
    const code = list.filter(t => t.sql || stepsOf(t).length);
    const lst = (lang, src) => [`\\begin{lstlisting}[language=${lang}]`, String(src || "").trim().replace(/\\end\{lstlisting\}/g, ""), "\\end{lstlisting}"];
    if (code.length) {
      L.push("\\appendix", "\\section{How each result was computed}", "Each result was computed in the browser from the file itself. The steps below reproduce it.", "");
      for (const t of code) {
        L.push(`\\subsection*{${tex(t.title)}}`);
        const steps = stepsOf(t);
        if (t.sql && !steps.some(x => x.name === "run_sql")) L.push(...lst("SQL", t.sql));
        for (const x of steps) {
          if (x.name === "run_sql") L.push("SQL, run with DuckDB:", ...lst("SQL", x.args && x.args.sql));
          else if (x.name === "run_python") L.push("Python (pandas, statsmodels), run with Pyodide:", ...lst("Python", x.args && x.args.code));
          else L.push(`\\texttt{${tex(x.name)}}: \\texttt{${tex(JSON.stringify(x.args || {}).slice(0, 300))}}\\par`);
        }
        L.push("");
      }
    }
    L.push("\\end{document}", "");
    const main = L.join("\n");
    files.unshift(["main.tex", new TextEncoder().encode(main)]);
    files.push(["README.txt", new TextEncoder().encode(`Analysis of ${nameOf()}, written by Data AI Studio (Sahil Lab) on ${today()}.\n\nCompile: pdflatex main.tex   (or upload this folder to Overleaf).\nThe figures are in figures/. Every number was computed from the data; the appendix holds the code.\n`)]);
    saveBlob(new Blob([zip(files)], { type: "application/zip" }), `${baseName()}-latex.zip`);
    return { tex: main, figures: fig.n, tables: tab.n + 1 };
  }

  /* ---------- a small zip writer (stored, no compression; enough for a .tex and PNGs) ---------- */
  const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  const crc32 = b => { let c = 0xFFFFFFFF; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
  function zip(files) {
    const enc = new TextEncoder(), parts = [], dir = []; let off = 0;
    const d = new Date(), time = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1), date = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
    for (const [name, data] of files) {
      const n = enc.encode(name), c = crc32(data), h = new DataView(new ArrayBuffer(30));
      h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint16(8, 0, true); h.setUint16(10, time, true); h.setUint16(12, date, true);
      h.setUint32(14, c, true); h.setUint32(18, data.length, true); h.setUint32(22, data.length, true); h.setUint16(26, n.length, true); h.setUint16(28, 0, true);
      parts.push(new Uint8Array(h.buffer), n, data);
      const e = new DataView(new ArrayBuffer(46));
      e.setUint32(0, 0x02014b50, true); e.setUint16(4, 20, true); e.setUint16(6, 20, true); e.setUint16(8, 0x0800, true); e.setUint16(10, 0, true); e.setUint16(12, time, true); e.setUint16(14, date, true);
      e.setUint32(16, c, true); e.setUint32(20, data.length, true); e.setUint32(24, data.length, true); e.setUint16(28, n.length, true); e.setUint32(42, off, true);
      dir.push(new Uint8Array(e.buffer), n); off += 30 + n.length + data.length;
    }
    const size = dir.reduce((s, x) => s + x.length, 0), end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true); end.setUint32(12, size, true); end.setUint32(16, off, true);
    return new Blob([...parts, ...dir, new Uint8Array(end.buffer)]);
  }
  /* ---------- one chart as a PDF page: the print drawing (white, 3×) as a JPEG inside a minimal PDF ---------- */
  async function chartPDF(host, title) {
    let blob = null;
    try { const p = typeof VL !== "undefined" && await VL.printPNG(host, 900, 3); if (p) blob = p.blob; } catch (e) { blob = null; }
    if (!blob) blob = await FileChat.chartFile(host, "png");
    const im = await bitmap(blob), cv = document.createElement("canvas"); cv.width = im.width; cv.height = im.height;
    const g = cv.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, cv.width, cv.height); g.drawImage(im, 0, 0);
    const jpg = new Uint8Array(await (await new Promise(ok => cv.toBlob(ok, "image/jpeg", 0.95))).arrayBuffer());
    const W = 792, H = 612, m = 40, head = title ? 34 : 0, r = Math.min((W - 2 * m) / im.width, (H - 2 * m - head) / im.height), iw = im.width * r, ih = im.height * r, ix = (W - iw) / 2, iy = H - m - head - ih;
    const esc = t => String(t || "").replace(/[\\()]/g, "\\$&").replace(/[^\x20-\x7e]/g, "?");
    const content = `${title ? `BT /F1 15 Tf ${m} ${H - m - 16} Td (${esc(title)}) Tj ET\n` : ""}q ${iw.toFixed(2)} 0 0 ${ih.toFixed(2)} ${ix.toFixed(2)} ${iy.toFixed(2)} cm /Im0 Do Q\nBT /F1 8 Tf ${m} 22 Td (Data AI Studio - Sahil Lab) Tj ET\n`;
    const enc = new TextEncoder(), parts = [], offs = []; let len = 0;
    const put = x => { const b = typeof x === "string" ? enc.encode(x) : x; parts.push(b); len += b.length; };
    const obj = (n, body) => { offs[n] = len; put(`${n} 0 obj\n`); body(); put("\nendobj\n"); };
    put("%PDF-1.4\n%\xff\xff\n");
    obj(1, () => put("<< /Type /Catalog /Pages 2 0 R >>"));
    obj(2, () => put("<< /Type /Pages /Kids [3 0 R] /Count 1 >>"));
    obj(3, () => put(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Resources << /XObject << /Im0 4 0 R >> /Font << /F1 6 0 R >> >> /Contents 5 0 R >>`));
    obj(4, () => { put(`<< /Type /XObject /Subtype /Image /Width ${im.width} /Height ${im.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpg.length} >>\nstream\n`); put(jpg); put("\nendstream"); });
    obj(5, () => put(`<< /Length ${enc.encode(content).length} >>\nstream\n${content}endstream`));
    obj(6, () => put("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"));
    const xref = len; put(`xref\n0 7\n0000000000 65535 f \n${offs.slice(1).map(o => String(o).padStart(10, "0") + " 00000 n \n").join("")}trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
    return new Blob(parts, { type: "application/pdf" });
  }
  return { slides, latex, chartData, texBody, zip, chartPDF };
})();
