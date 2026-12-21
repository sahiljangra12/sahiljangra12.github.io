/* Charts drawn with Vega-Lite (vendor/vega/), on top of the chart kit in charts.js.

   Charts.line, bars, hist and scatter keep their inputs and still draw at once with charts.js. As soon as Vega-Lite has
   loaded (once, about 300 KB over the wire, kept by the browser), each chart is redrawn as a Vega-Lite chart with the same
   data: a readout on hover, zoom and pan on line and scatter charts (drag, wheel or pinch; double-click resets), and an
   SVG that the page's PNG and SVG buttons save, bar charts included. Colours, type and grid come from the page's theme and
   follow the light and dark switch. If Vega-Lite cannot load, the charts.js drawing simply stays.
   Needs charts.js (Charts) and core.js (el). Sets VL. */
const VL = (() => {
  let lib = null;
  const live = new Map();                                               // host -> { spec(), view, w }
  const load = () => lib || (lib = import("../vendor/vega/vega.min.mjs").catch(e => { lib = null; throw e; }));
  let palette = null;                                                  // set while drawing for print (report.js): fixed light colours and the report's font
  const css = n => (palette && n in palette ? palette[n] : getComputedStyle(document.documentElement).getPropertyValue(n).trim());
  const PRINT = { "--body": "New Computer Modern", "--ink": "#111114", "--ink2": "#3d3d44", "--ink3": "#5c5c64", "--grid": "#e4e4e8", "--line": "#dcdce0", "--line2": "#a9a9b0", "--bg": "#ffffff",
    "--s1": "#2a78d6", "--s2": "#eb6834", "--s3": "#1baf7a", "--s4": "#eda100", "--s5": "#e87ba4", "--s6": "#008300", "--s7": "#6250d6", "--s8": "#e34948" };      // the page's light palette

  function theme() {
    const font = (css("--body") || "Inter, system-ui, sans-serif").replace(/"/g, "'"), ink = css("--ink"), ink2 = css("--ink2"), ink3 = css("--ink3"), grid = css("--grid") || css("--line"), line2 = css("--line2");
    const series = [1, 2, 3, 4, 5, 6, 7, 8].map(i => css(`--s${i}`)).filter(Boolean);
    return {
      background: null, font, padding: { top: 6, right: 8, bottom: 4, left: 2 }, view: { stroke: null },
      axis: { domain: false, ticks: false, grid: true, gridColor: grid, labelColor: ink3, titleColor: ink2, labelFont: font, titleFont: font, labelFontSize: 12, titleFontSize: 12, titleFontWeight: 500, labelPadding: 7, titlePadding: 10, labelFlush: true, labelOverlap: true },
      axisX: { grid: false, domain: true, domainColor: line2, ticks: true, tickColor: line2, tickSize: 5 },
      axisBand: { grid: false, labelColor: ink2, labelFontSize: 13, labelLimit: 220 },
      legend: { labelColor: ink2, labelFont: font, labelFontSize: 13, titleColor: ink2, orient: "top", direction: "horizontal", symbolType: "stroke", symbolStrokeWidth: 3, symbolSize: 160, columnPadding: 18, padding: 0, offset: 10 },
      range: { category: series, ordinal: series }, mark: { color: series[0] }, line: { strokeWidth: 2, strokeCap: "round", strokeJoin: "round" },
      text: { font, color: ink }, rule: { color: ink2 }, point: { filled: true }, bar: { color: series[0], cornerRadiusEnd: 3 },
      numberFormat: ",.4~r", timeFormat: "%b %d, %Y", locale: { number: { decimal: ".", thousands: ",", grouping: [3], currency: ["$", ""] } }
    };
  }
  const NUM = "abs(datum.value) >= 10000 ? replace(format(datum.value, '.3~s'), 'G', 'B') : format(datum.value, ',.4~r')";
  const valFmt = rows => rows.every(r => !Number.isFinite(r.value) || Math.abs(r.value) >= 100) ? ",.0f" : ",.4~r";   // labels match the numbers written in the answer
  const tipNum = f => ({ field: f, type: "quantitative", format: ",.6~r" });

  /* ---------- the four charts, as Vega-Lite specs (or null: keep the charts.js drawing) ---------- */
  function lineSpec(o, w) {
    const X = v => (o.x === "date" ? (typeof v === "number" ? v : Date.parse(v)) : +v), rows = [];
    (o.series || []).forEach((s, i) => (s.pts || []).forEach(p => { const x = X(p[0]), y = +p[1]; if (isFinite(x) && isFinite(y)) rows.push({ s: s.name || "Value", i, x, y }); }));
    if (rows.length < 2) return null;
    const names = [...new Set(rows.map(r => r.s))], multi = names.length > 1, xType = o.x === "date" ? "temporal" : "quantitative";
    const ys = rows.map(r => r.y), zero = o.zero !== false && Math.min(...ys) >= 0, H = Math.round(Math.max(240, Math.min(400, w * 0.46)));
    const xAxis = o.x === "date" ? { title: null, format: "%b %Y", labelOverlap: "greedy", tickCount: w < 520 ? 4 : 8 } : { title: null, format: o.x === "year" ? "d" : "~s", tickCount: w < 520 ? 4 : 8 };
    const x = { field: "x", type: xType, axis: xAxis, scale: { nice: false, padding: 10 } }, y = { field: "y", type: "quantitative", title: o.yLabel || null, scale: { zero }, axis: { labelExpr: NUM, tickCount: 5 } };
    const color = multi ? { field: "s", type: "nominal", title: null, scale: { domain: names }, legend: names.length <= 10 ? {} : null } : { value: css("--s1") };
    const xTip = o.x === "date" ? { field: "x", type: "temporal", title: o.xLabel || "Date", format: "%b %d, %Y" } : { field: "x", type: "quantitative", title: o.xLabel || "x", format: o.x === "year" ? "d" : ",.6~r" };
    const layers = [
      { mark: { type: "line", interpolate: "linear" }, encoding: { x, y, color }, params: [{ name: "zoom", select: { type: "interval", encodings: ["x"] }, bind: "scales" }] },
      { transform: [{ joinaggregate: [{ op: "max", field: "x", as: "last" }], groupby: ["s"] }, { filter: "datum.x === datum.last" }],
        mark: { type: "point", size: 70, filled: true, stroke: css("--bg"), strokeWidth: 2, opacity: 1 }, encoding: { x, y, color } },
      { mark: { type: "rule", strokeDash: [3, 3] }, params: [{ name: "hover", select: { type: "point", encodings: ["x"], nearest: true, on: "pointermove", clear: "pointerleave" } }],
        encoding: { x, opacity: { condition: { param: "hover", empty: false, value: 0.7 }, value: 0 },
          tooltip: multi ? [xTip, ...names.slice(0, 12).map(n => ({ field: n.replace(/([.\[\]\\])/g, "\\$1"), title: n, type: "quantitative", format: ",.6~r" }))] : [xTip, { ...tipNum("y"), title: o.yLabel || (names[0] !== "Value" ? names[0] : "") || o.label || "Value" }] },
        ...(multi ? { transform: [{ pivot: "s", value: "y", groupby: ["x"] }] } : {}) },
      { transform: [{ filter: { param: "hover", empty: false } }], mark: { type: "point", size: 60, filled: true, stroke: css("--bg"), strokeWidth: 2 }, encoding: { x, y, color } }
    ];
    if (!multi) {
      const last = rows.reduce((a, b) => (b.x > a.x ? b : a));
      layers.push({ data: { values: [last] }, mark: { type: "text", align: "right", dx: -2, dy: -14, fontWeight: 600, fontSize: 14 }, encoding: { x, y, text: { field: "y", type: "quantitative", format: Math.abs(last.y) >= 100 ? ",.0f" : ",.4~r" } } });
    }
    if (o.fit && o.fit.length === 2) layers.push({ data: { values: [{ x: X(o.fit[0][0]), y: o.fit[0][1], x2: X(o.fit[1][0]), y2: o.fit[1][1] }] }, mark: { type: "rule", strokeDash: [6, 4], color: css("--ink2"), strokeWidth: 1.5 }, encoding: { x, y, x2: { field: "x2" }, y2: { field: "y2" } } });
    return { data: { values: rows }, height: H, padding: { top: 18, right: multi ? 10 : 22, bottom: 4, left: 2 }, layer: layers };
  }

  function histSpec(o, w) {
    const v = (o.values || []).filter(isFinite); if (v.length < 2) return null;
    const lo = Math.min(...v), hi = Math.max(...v), want = Math.max(6, Math.min(40, Math.ceil(Math.log2(v.length) + 1) * 2)), xs = Charts.scale(lo, hi, want);
    const n = Math.max(1, Math.round((xs.hi - xs.lo) / xs.step)), counts = new Array(n).fill(0);
    v.forEach(x => counts[Math.min(n - 1, Math.max(0, Math.floor((x - xs.lo) / xs.step)))]++);
    const rows = counts.map((c, i) => ({ a: +(xs.lo + i * xs.step).toPrecision(12), b: +(xs.lo + (i + 1) * xs.step).toPrecision(12), c }));
    const x = { field: "a", type: "quantitative", title: o.xLabel || null, scale: { domain: [xs.lo, xs.hi], nice: false, zero: false }, axis: { labelExpr: NUM, tickCount: w < 520 ? 4 : 8 } };
    const layers = [{ mark: { type: "bar", cornerRadiusTopLeft: 3, cornerRadiusTopRight: 3, binSpacing: 2 },
      params: [{ name: "hover", select: { type: "point", on: "pointerover", clear: "pointerout" } }],
      encoding: { x, x2: { field: "b" }, y: { field: "c", type: "quantitative", title: "Rows", scale: { zero: true }, axis: { tickCount: 4, labelExpr: NUM } }, y2: { datum: 0 },
        opacity: { condition: { param: "hover", empty: false, value: 1 }, value: 0.85 },
        tooltip: [{ field: "a", title: "From", format: ",.6~r" }, { field: "b", title: "To", format: ",.6~r" }, { field: "c", title: "Rows", format: "," }] } }];
    const marks = (o.marks || []).filter(k => isFinite(k.at));
    if (marks.length) layers.push({ data: { values: marks.map(k => ({ at: k.at, name: k.name || "" })) }, layer: [
      { mark: { type: "rule", strokeDash: [4, 3], color: css("--ink2") }, encoding: { x: { field: "at", type: "quantitative" } } },
      { mark: { type: "text", align: "left", dx: 5, baseline: "top", y: 2, color: css("--ink2"), fontSize: 12 }, encoding: { x: { field: "at", type: "quantitative" }, text: { field: "name" } } }] });
    return { data: { values: rows }, height: o.height || 240, layer: layers };
  }

  function scatterSpec(o, w) {
    const ok = v => isFinite(v) && v !== null; let pts = (o.pts || []).filter(p => ok(p.x) && ok(p.y) && (!o.logX || p.x > 0) && (!o.logY || p.y > 0));
    const total = pts.length, CAP = 4000; if (!total) return null;
    if (total > CAP) { const step = total / CAP; pts = Array.from({ length: CAP }, (_, i) => pts[Math.floor(i * step)]); }
    const rows = pts.map(p => ({ x: p.x, y: p.y, label: p.label || "" })), many = total > 800, H = Math.round(Math.max(280, Math.min(440, w * 0.6)));
    const x = { field: "x", type: "quantitative", title: (o.xLabel || "") + (o.logX ? " (log scale)" : ""), scale: { type: o.logX ? "log" : "linear", zero: false, nice: true }, axis: { labelExpr: NUM, tickCount: w < 520 ? 4 : 7 } };
    const y = { field: "y", type: "quantitative", title: (o.yLabel || "") + (o.logY ? " (log scale)" : ""), scale: { type: o.logY ? "log" : "linear", zero: false, nice: true }, axis: { labelExpr: NUM, tickCount: 6 } };
    const tip = [...(rows.some(r => r.label) ? [{ field: "label", title: " " }] : []), { ...tipNum("x"), title: o.xLabel || "x" }, { ...tipNum("y"), title: o.yLabel || "y" }];
    const layers = [{ mark: { type: "circle", size: many ? 14 : 46, opacity: many ? 0.4 : 0.7, stroke: many ? null : css("--bg"), strokeWidth: many ? 0 : 1 },
      params: [{ name: "zoom", select: "interval", bind: "scales" }, { name: "hover", select: { type: "point", nearest: true, on: "pointermove", clear: "pointerleave" } }],
      encoding: { x, y, size: { condition: { param: "hover", empty: false, value: many ? 60 : 110 }, value: many ? 14 : 46 }, tooltip: tip } }];
    if (o.fit && isFinite(o.fit.a) && isFinite(o.fit.b)) {
      const xsAll = rows.map(r => r.x), a = Math.min(...xsAll), b = Math.max(...xsAll), at = X => o.fit.a + o.fit.b * (o.logX ? Math.log10(X) : X), f = v => (o.logY ? Math.pow(10, v) : v);
      layers.push({ data: { values: [{ x: a, y: f(at(a)), x2: b, y2: f(at(b)) }] }, mark: { type: "rule", color: css("--s2"), strokeWidth: 2 }, encoding: { x, y, x2: { field: "x2" }, y2: { field: "y2" } } });
    }
    return { data: { values: rows }, height: H, layer: layers, note: total > CAP ? `Showing ${CAP.toLocaleString("en-US")} evenly spaced rows of ${total.toLocaleString("en-US")}. The numbers above use all of them.` : "" };
  }

  function barsSpec(o, w) {
    const R = (o.rows || []).filter(r => isFinite(r.value)); if (!R.length || R.some(r => r.href)) return null;           // links in bars: keep the charts.js list
    const rows = R.map((r, i) => ({ i, label: r.label, sub: r.sub || "", s: r.s || "", value: r.value, mark: !!r.mark })), neg = rows.some(r => r.value < 0);
    const names = o.series && o.series.length ? o.series : null, order = [...new Set(rows.map(r => r.label))];
    const y = { field: "label", type: "nominal", sort: names ? order : { field: "i" }, title: null, axis: { labelLimit: Math.max(90, Math.min(240, w * 0.34)), labelPadding: 10 } };
    const x = { field: "value", type: "quantitative", title: o.xLabel || null, scale: { zero: true, nice: true }, axis: { labelExpr: NUM, tickCount: w < 520 ? 3 : 5, grid: true } };
    const tip = [{ field: "label", title: o.label || " " }, ...(names ? [{ field: "s", title: o.sLabel || "Series" }] : []), { field: "value", title: o.xLabel || o.unit || "Value", format: ",.6~r" }, ...(rows.some(r => r.sub) ? [{ field: "sub", title: "From" }] : [])];
    const hover = [{ name: "hover", select: { type: "point", on: "pointerover", clear: "pointerout" } }], dim = { condition: { param: "hover", empty: false, value: 1 }, value: 0.9 };
    if (names) {                                                        // two groupings: one bar per series inside each group, coloured by series, named in a legend
      const off = { field: "s", type: "nominal", sort: names, scale: { paddingInner: 0.12 } }, color = { field: "s", type: "nominal", title: null, scale: { domain: names }, legend: { symbolType: "square", symbolSize: 110, symbolStrokeWidth: 0 } };
      return { data: { values: rows }, height: { step: Math.max(30, names.length * (w < 520 ? 13 : 15) + 14), for: "position" }, layer: [
        { mark: { type: "bar", cornerRadiusEnd: 2 }, params: hover, encoding: { y, yOffset: off, x, color, opacity: dim, tooltip: tip } },
        ...(order.length * names.length <= 24 ? [{ mark: { type: "text", align: "left", dx: 4, fontSize: 11, fontWeight: 500, color: css("--ink2") }, encoding: { y, yOffset: off, x, text: { field: "value", type: "quantitative", format: valFmt(rows) } } }] : [])
      ] };
    }
    const color = { condition: [{ test: "datum.mark", value: css("--s4") }, { test: "datum.value < 0", value: css("--s2") }], value: css("--s1") };
    return { data: { values: rows }, height: { step: rows.length > 20 ? 22 : 30 }, layer: [
      { mark: { type: "bar", cornerRadiusEnd: 3, height: { band: 0.68 } }, params: hover, encoding: { y, x, color, opacity: dim, tooltip: tip } },
      { mark: { type: "text", align: "left", dx: 6, fontSize: 12.5, fontWeight: 600, color: css("--ink") }, encoding: { y, x, text: { field: "value", type: "quantitative", format: valFmt(rows) }, ...(neg ? { opacity: { condition: { test: "datum.value < 0", value: 0 }, value: 1 } } : {}) } }
    ] };
  }

  const SPEC = { line: lineSpec, hist: histSpec, scatter: scatterSpec, bars: barsSpec };

  /* ---------- drawing: rendered off the page at the host's width, then swapped in at once ---------- */
  const frame = () => new Promise(r => requestAnimationFrame(() => r()));
  async function draw(host, kind, o) {
    const v = await load();
    for (let i = 0; i < 30 && !host.isConnected; i++) await new Promise(r => setTimeout(r, 50));      // a chart built before its panel is placed
    if (!host.isConnected) { live.delete(host); return; }
    await frame();
    const w = Math.max(280, host.clientWidth || 720), made = SPEC[kind](o, w); if (!made) return;
    const { note, ...spec } = made, box = el("div", "vl");
    const full = { $schema: "https://vega.github.io/schema/vega-lite/v6.json", width: w, autosize: { type: "fit-x", contains: "padding" }, config: theme(), description: o.label || "Chart", ...spec };
    const r = await v.embed(box, full, { actions: false, renderer: "svg", tooltip: { theme: "custom", offsetX: 14, offsetY: 12 }, ast: false, mode: "vega-lite", downloadFileName: "chart" });
    if (!host.isConnected) { r.finalize(); live.delete(host); return; }
    const svg = box.querySelector("svg"); if (svg) { svg.setAttribute("role", "img"); svg.setAttribute("aria-label", o.label || "Chart"); }
    const old = live.get(host); if (old && old.view) try { old.view.finalize(); } catch (e) { /* gone */ }
    Charts.forget(host);
    host.replaceChildren(box, ...(note ? [el("p", "cap", note)] : []));
    if (kind !== "bars" && kind !== "hist") host.append(el("p", "vl-hint", "Drag or scroll to zoom · double-click to reset"));
    live.set(host, { kind, o, view: r.view, w });
  }
  function queue(host, kind, o) {
    if (!host || (typeof window !== "undefined" && window.VL_OFF)) return;
    live.set(host, { kind, o, view: null, w: 0 });
    draw(host, kind, o).catch(e => { console.warn("Vega-Lite chart not drawn; the simple chart stays", e); live.delete(host); });
  }
  const redraw = () => live.forEach((x, h) => { if (!h.isConnected) { live.delete(h); return; } draw(h, x.kind, x.o).catch(() => {}); });
  let t = 0;
  addEventListener("resize", () => { clearTimeout(t); t = setTimeout(() => live.forEach((x, h) => { if (h.isConnected && Math.abs((h.clientWidth || 0) - x.w) > 24) draw(h, x.kind, x.o).catch(() => {}); }), 200); });
  new MutationObserver(redraw).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

  const base = { line: Charts.line, bars: Charts.bars, hist: Charts.hist, scatter: Charts.scatter };
  for (const k of Object.keys(base)) Charts[k] = (host, o) => { const out = base[k](host, o); queue(host, k, o); return out; };
  /* a chart again, for a printed page: white, the report's font, at a set width; returns SVG text, or null */
  let printFont = null;
  const fontFor = () => printFont || (printFont = Promise.all([["NewCM10-Regular.otf", "normal"], ["NewCM10-Bold.otf", "bold"]].map(([f, w]) =>
    new FontFace("New Computer Modern", `url(${new URL("vendor/typst/fonts/" + f, document.baseURI).href})`, { weight: w }).load().then(ff => document.fonts.add(ff)))).catch(() => null));   // so the chart is laid out with the font the PDF uses
  async function printSVG(host, width = 620) {
    const x = live.get(host); if (!x || !SPEC[x.kind]) return null;
    const v = await load(); await fontFor(); palette = PRINT;
    try {
      const made = SPEC[x.kind](x.o, width); if (!made) return null;
      const { note, ...spec } = made, box = el("div"), t = theme();
      t.axis.labelFontSize = 10; t.axis.titleFontSize = 10; t.legend.labelFontSize = 10; t.axisBand.labelFontSize = 10; t.padding = { top: 6, right: 10, bottom: 4, left: x.kind === "bars" ? 34 : 12 };
      const full = { $schema: "https://vega.github.io/schema/vega-lite/v6.json", width, autosize: { type: "fit-x", contains: "padding" }, config: t, ...spec, ...(spec.height && typeof spec.height === "number" ? { height: Math.round(Math.min(spec.height, width * 0.5)) } : {}) };
      const r = await v.embed(box, full, { actions: false, renderer: "svg", tooltip: false, mode: "vega-lite" });
      const svg = await r.view.toSVG(); r.finalize(); return svg;
    } finally { palette = null; }
  }
  /* the print drawing as a PNG (Vega's own canvas, so the page's fonts are used), for slides and LaTeX */
  async function printPNG(host, width = 760, scale = 3) {
    const x = live.get(host); if (!x || !SPEC[x.kind]) return null;
    const v = await load(); await fontFor(); palette = PRINT;
    try {
      const made = SPEC[x.kind](x.o, width); if (!made) return null;
      const { note, ...spec } = made, box = el("div"), t = theme();
      t.axis.labelFontSize = 12; t.axis.titleFontSize = 12; t.legend.labelFontSize = 12; t.axisBand.labelFontSize = 12; t.padding = { top: 8, right: 14, bottom: 6, left: x.kind === "bars" ? 34 : 12 }; t.background = "#ffffff";
      const full = { $schema: "https://vega.github.io/schema/vega-lite/v6.json", width, autosize: { type: "fit-x", contains: "padding" }, config: t, ...spec, ...(spec.height && typeof spec.height === "number" ? { height: Math.round(Math.min(spec.height, width * 0.55)) } : {}) };
      const r = await v.embed(box, full, { actions: false, renderer: "canvas", tooltip: false, mode: "vega-lite" });
      const c = await r.view.toCanvas(scale); r.finalize();
      const blob = await new Promise(ok => c.toBlob(ok, "image/png"));
      return blob ? { blob, w: c.width, h: c.height } : null;
    } finally { palette = null; }
  }
  const idle = () => Promise.all([...live.values()].map(() => load().catch(() => null))).then(() => new Promise(r => setTimeout(r, 30)));
  return { load, theme, live, idle, specs: SPEC, printSVG, printPNG };
})();
