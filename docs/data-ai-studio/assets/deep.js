/* Data AI Studio: a deep analysis of a table, on its own, on the device. No form to fill in: it picks the main measure,
   checks the data, looks at the measure's shape, its trend if there is a date, how it differs across every grouping (with
   the right test), what moves with it, and a model of what explains it; then ranks the findings and says what to do next.
   Every figure is computed from every row (models on up to 50,000). Needs core.js, stats.js (Stats), charts.js. Sets Deep. */
const Deep = (() => {
  const norm = s => String(s ?? "").toLowerCase().replace(/[_.\-/]+/g, " ").trim();
  const ok = v => v !== null && v !== undefined && v !== "" && Number.isFinite(v);
  const f = v => (!Number.isFinite(v) ? "—" : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("en-US") : Math.abs(v) >= 10 ? (+v.toFixed(1)).toLocaleString("en-US") : (+v.toPrecision(3)).toString());
  const pf = p => (p < 0.001 ? "p < 0.001" : `p = ${p.toFixed(3)}`);
  const mn = a => { let m = Infinity; for (const x of a) if (x < m) m = x; return m; }, mx = a => { let m = -Infinity; for (const x of a) if (x > m) m = x; return m; };   // no spread: fine for millions of values
  const pctf = v => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}%`;
  const OUTCOME = /\b(revenue|sales|income|profit|price|cost|amount|spend|salary|wage|score|marks?|grade|gdp|growth|yield|output|value|total|rate|outcome|y|target|temperature|temp|aqi|pm25|emissions?|count|units)\b/;
  function measures(t) { return t.cols.filter(c => c.kind === "num" && c.p && c.p.n > 5 && c.p.unique > 2 && !c.p.idLike && !c.p.yearLike && !/\b(id|code|zip|phone|lat|latitude|lon|lng|longitude)\b/.test(norm(c.name))); }
  function groupings(t) { return t.cols.filter(c => (c.kind === "cat" || c.kind === "bool" || (c.kind === "num" && c.p && c.p.unique >= 2 && c.p.unique <= 8 && Number.isInteger(c.p.min))) && c.p && c.p.unique >= 2 && c.p.unique <= 15 && c.p.n >= 10); }
  function main(t) {
    const ms = measures(t); if (!ms.length) return null;
    const named = ms.filter(c => OUTCOME.test(norm(c.name)) && !/\b(unit|per)\b/.test(norm(c.name)));
    const pick = named.find(c => /\b(revenue|sales|income|profit|gdp|score|yield|output)\b/.test(norm(c.name))) || named[0];
    return pick || ms.slice().sort((a, b) => (b.p.sd / (Math.abs(b.p.mean) || 1)) - (a.p.sd / (Math.abs(a.p.mean) || 1)))[0];
  }
  function quality(t) {
    const out = [];
    const miss = t.cols.filter(c => c.missing).sort((a, b) => b.missing - a.missing);
    if (miss.length) out.push(`Missing values in ${miss.slice(0, 4).map(c => `${c.name} (${(c.missing / t.n * 100).toFixed(1)}%)`).join(", ")}${miss.length > 4 ? ` and ${miss.length - 4} more` : ""}.`);
    if (t.dup) out.push(`${t.dup.toLocaleString("en-US")} rows are exact duplicates of another row.`);
    for (const c of measures(t)) { const v = Array.from(c.v).filter(ok); if (v.length < 20) continue; const q1 = Stats.quantile(v, 0.25), q3 = Stats.quantile(v, 0.75), iqr = q3 - q1; if (!iqr) continue; const far = v.filter(x => x < q1 - 3 * iqr || x > q3 + 3 * iqr).length; if (far) out.push(`${c.name}: ${far} extreme value${far > 1 ? "s" : ""} (beyond 3× the interquartile range).`); }
    const ids = t.cols.filter(c => c.p && c.p.idLike); if (ids.length) out.push(`${ids.map(c => c.name).join(", ")} ${ids.length > 1 ? "are identifiers" : "is an identifier"}: left out of the analysis.`);
    return out;
  }
  function run(t, box, figure) {
    const y = main(t); if (!y) return null;
    const findings = [], sections = [], todo = [];
    const yv = Array.from(y.v), N = t.n;
    // 1. data
    const q = quality(t);
    sections.push(`## The data\n${N.toLocaleString("en-US")} rows × ${t.cols.length} columns. Main measure: **${y.name}**.\n${q.length ? q.map(x => "- " + x).join("\n") : "- No missing values, duplicates or extreme values worth flagging."}`);
    if (q.some(x => /Missing/.test(x))) todo.push("Decide how to treat the missing values before modelling (drop, or fill and flag).");
    // 2. shape
    const v = yv.filter(ok), mean = Stats.mean(v), med = Stats.median(v), sk = Stats.skewness(v);
    sections.push(`## ${y.name}\nAverage ${f(mean)}, median ${f(med)}, from ${f(mn(v))} to ${f(mx(v))} (sd ${f(Stats.sd(v))}).${Math.abs(sk) > 1 ? ` The values are ${sk > 0 ? "right" : "left"}-skewed (skew ${sk.toFixed(2)}), so the median describes a typical row better than the mean${sk > 0 && mn(v) > 0 ? ", and a log scale suits models" : ""}.` : ""}`);
    try { Charts.hist(figure(box, `Distribution of ${y.name}`, ""), { values: v, label: y.name }); } catch (e) { /* no chart */ }
    // 3. trend
    const d = t.cols.find(c => c.kind === "date" && c.p && c.p.n > 10);
    if (d) {
      const additive = /\b(revenue|sales|units?|count|amount|cost|income|profit|quantity|qty|spend|orders?|visits?|cases|deaths|births|emissions|volume|total)\b/.test(norm(y.name)), stat = additive ? "total" : "average";
      const byM = new Map(); for (let i = 0; i < N; i++) { if (!ok(yv[i]) || !Number.isFinite(d.v[i])) continue; const dt = new Date(d.v[i]), k = Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), 1), o = byM.get(k) || byM.set(k, { s: 0, n: 0 }).get(k); o.s += yv[i]; o.n++; }
      const pts = [...byM].map(([k, o]) => [k, additive ? o.s : o.s / o.n]).sort((a, b) => a[0] - b[0]);
      if (pts.length >= 6) {
        const mk = Stats.mannKendall(pts.map(p => p[1])), first = pts[0][1], last = pts[pts.length - 1][1], sig = mk.p < 0.05;
        const top = pts.slice().sort((a, b) => b[1] - a[1])[0], low = pts.slice().sort((a, b) => a[1] - b[1])[0], mo = k => new Date(k).toLocaleString("en-US", { month: "short", year: "numeric", timeZone: "UTC" });
        sections.push(`## Over time\nMonthly ${stat} ${y.name} ${sig ? (mk.tau > 0 ? "rises" : "falls") : "shows no clear trend"} across ${pts.length} months (Mann–Kendall ${pf(mk.p)}). Highest: ${mo(top[0])} (${f(top[1])}); lowest: ${mo(low[0])} (${f(low[1])}). First to last month: ${pctf((last - first) / Math.abs(first || 1) * 100)}.`);
        if (sig) findings.push({ w: 3, t: `${y.name} ${mk.tau > 0 ? "rises" : "falls"} over time (Mann–Kendall ${pf(mk.p)}).` });
        try { Charts.line(figure(box, `Monthly ${stat} ${y.name}`, ""), { series: [{ name: y.name, pts: pts.map(p => [p[0], p[1]]) }], x: "date", label: `Monthly ${y.name}` }); } catch (e) { /* no chart */ }
        todo.push(`Forecast ${y.name} for the next months (ask "forecast ${y.name}").`);
      }
    }
    // 4. groups
    const gs = groupings(t).filter(g => g !== y), gres = [];
    for (const g of gs) {
      const m = new Map(); for (let i = 0; i < N; i++) { const k = g.v[i]; if (k === null || k === undefined || k === "" || !ok(yv[i])) continue; (m.get(k) || m.set(k, []).get(k)).push(yv[i]); }
      const groups = [...m].filter(([, a]) => a.length >= 3); if (groups.length < 2) continue;
      const a = Stats.anova(groups.map(x => x[1])), kw = Stats.kruskal(groups.map(x => x[1])), skewed = Math.abs(sk) > 1, p = skewed ? kw.p : a.p;
      const means = groups.map(([k, arr]) => ({ k, m: Stats.mean(arr), n: arr.length })).sort((x, z) => z.m - x.m);
      gres.push({ g, p, eta: a.eta2, means, test: skewed ? "Kruskal–Wallis" : "ANOVA" });
    }
    gres.sort((a, b) => a.p - b.p || b.eta - a.eta);
    for (let i = gres.length - 1; i > 0; i--) if (gres.slice(0, i).some(o => Math.abs(o.eta - gres[i].eta) < 1e-9 && o.means.length === gres[i].means.length)) gres.splice(i, 1);   // the same split under another name (a price per product)
    if (gres.length) {
      const lines = gres.slice(0, 5).map(r => `- **${r.g.name}**: ${r.p < 0.05 ? "differs" : "no clear difference"} (${r.test} ${pf(r.p)}, explains ${(r.eta * 100).toFixed(1)}% of the variation). Highest ${r.means[0].k} (${f(r.means[0].m)}), lowest ${r.means[r.means.length - 1].k} (${f(r.means[r.means.length - 1].m)}).`);
      sections.push(`## Differences across groups (average ${y.name})\n${lines.join("\n")}`);
      const best = gres[0];
      try { Charts.bars(figure(box, `Average ${y.name} by ${best.g.name}`, ""), { xLabel: y.name, label: best.g.name, rows: best.means.map(x => ({ label: String(x.k), value: x.m, sub: x.n + " rows" })) }); } catch (e) { /* no chart */ }
      gres.filter(r => r.p < 0.05).slice(0, 2).forEach(r => findings.push({ w: 2 + r.eta * 5, t: `${y.name} differs by ${r.g.name}: ${r.means[0].k} highest (${f(r.means[0].m)}) and ${r.means[r.means.length - 1].k} lowest (${f(r.means[r.means.length - 1].m)}), ${r.test} ${pf(r.p)}.` }));
      if (!gres.some(r => r.p < 0.05)) findings.push({ w: 1, t: `${y.name} is about the same across ${gres.slice(0, 3).map(r => r.g.name).join(", ")}: none of the differences is larger than chance.` });
    }
    // 5. relationships
    const others = measures(t).filter(c => c !== y), rel = [];
    for (const c of others) { const a = [], b = []; for (let i = 0; i < N; i++) if (ok(yv[i]) && ok(c.v[i])) { a.push(yv[i]); b.push(c.v[i]); } if (a.length < 10) continue; const s = Stats.spearman(a, b); if (Number.isFinite(s.rho)) rel.push({ c, rho: s.rho, p: s.p, n: a.length }); }
    rel.sort((a, b) => Math.abs(b.rho) - Math.abs(a.rho));
    if (rel.length) {
      sections.push(`## What moves with ${y.name}\n${rel.slice(0, 5).map(r => `- **${r.c.name}**: Spearman ρ = ${r.rho.toFixed(2)} (${pf(r.p)}, ${r.n} rows) — ${Math.abs(r.rho) >= 0.5 ? "strong" : Math.abs(r.rho) >= 0.3 ? "moderate" : Math.abs(r.rho) >= 0.1 ? "weak" : "no"} ${r.rho >= 0 ? "positive" : "negative"} link.`).join("\n")}`);
      const top = rel[0]; if (Math.abs(top.rho) >= 0.3 && top.p < 0.05) findings.push({ w: 2 + Math.abs(top.rho) * 3, t: `${y.name} goes ${top.rho > 0 ? "up" : "down"} with ${top.c.name} (ρ = ${top.rho.toFixed(2)}).` });
      if (Math.abs(top.rho) >= 0.3) try { const pts = []; for (let i = 0; i < Math.min(N, 3000); i++) if (ok(yv[i]) && ok(top.c.v[i])) pts.push({ x: top.c.v[i], y: yv[i] }); Charts.scatter(figure(box, `${y.name} against ${top.c.name}`, ""), { pts, xLabel: top.c.name, yLabel: y.name, label: `${y.name} against ${top.c.name}` }); } catch (e) { /* no chart */ }
    }
    // 6. model: what explains it, together (numeric inputs and the strongest grouping as dummies)
    try {
      let nums = rel.filter(r => Math.abs(r.rho) < 0.97).slice(0, 6).map(r => r.c); const left = [];
      const corr = (a, b) => { const x = [], z = []; for (let i = 0; i < Math.min(N, 20000); i++) if (ok(a[i]) && ok(b[i])) { x.push(a[i]); z.push(b[i]); } return x.length > 10 ? Stats.pearson(x, z).r : 0; };
      for (let i = 0; i < nums.length; i++) for (let j = i + 1; j < nums.length; j++) {                // y = a × b or a ÷ b: arithmetic, not an explanation
        const a = nums[i].v, b = nums[j].v, prod = Array.from(a, (v, k) => (ok(v) && ok(b[k]) ? v * b[k] : null)), quot = Array.from(a, (v, k) => (ok(v) && ok(b[k]) && b[k] ? v / b[k] : null));
        if (Math.abs(corr(yv, prod)) > 0.995 || Math.abs(corr(yv, quot)) > 0.995) left.push(nums[i], nums[j]); }
      nums = nums.filter(c => !left.includes(c));
      let g = gres[0] && gres[0].g; if (g && nums.some(c => { const m = new Map(); for (let i = 0; i < Math.min(N, 20000); i++) { const k = g.v[i]; if (k == null || !ok(c.v[i])) continue; if (!m.has(k)) m.set(k, new Set()); m.get(k).add(c.v[i]); } return [...m.values()].every(x => x.size === 1); })) g = null;   // a number fixed within each group says the same as the group
      const levels = g ? gres[0].means.map(x => x.k).slice(1) : [];
      if (left.length) sections.push(`_${y.name} is ${[...new Set(left.map(c => c.name))].join(" × ")} (or a ratio of them) by arithmetic, so those columns are left out of the model: they would explain it perfectly without saying why it varies._`);
      if (nums.length || levels.length) {
        const rows = []; const lim = Math.min(N, 50000);
        for (let i = 0; i < lim; i++) { if (!ok(yv[i]) || nums.some(c => !ok(c.v[i])) || (g && (g.v[i] === null || g.v[i] === undefined || g.v[i] === ""))) continue; rows.push(i); }
        if (rows.length > nums.length + levels.length + 10) {
          const X = [...nums.map(c => Float64Array.from(rows, i => c.v[i])), ...levels.map(l => Float64Array.from(rows, i => (g.v[i] === l ? 1 : 0)))];
          let fit; try { fit = Stats.ols(Float64Array.from(rows, i => yv[i]), X, { names: [...nums.map(c => c.name), ...levels.map(l => `${g.name} = ${l}`)] }); }
          catch (e) { if (!nums.length) throw e; fit = Stats.ols(Float64Array.from(rows, i => yv[i]), X.slice(0, nums.length), { names: nums.map(c => c.name) }); g = null; }
          const sigc = fit.coef.slice(1).filter(c => c.p < 0.05).sort((a, b) => Math.abs(b.t) - Math.abs(a.t));
          sections.push(`## What explains ${y.name}, together\nA linear model with ${nums.map(c => c.name).join(", ")}${g ? `${nums.length ? " and " : ""}${g.name} (against ${gres[0].means[0].k})` : ""} explains **${(fit.r2 * 100).toFixed(1)}%** of the variation (${fit.n.toLocaleString("en-US")} rows).\n${sigc.length ? sigc.slice(0, 5).map(c => `- **${c.name}**: ${c.b >= 0 ? "+" : "−"}${f(Math.abs(c.b))} in ${y.name}${/ = /.test(c.name) ? "" : " per one-unit increase"}, holding the others fixed (${pf(c.p)}).`).join("\n") : "- No input stands out once the others are held fixed."}`);
          if (fit.r2 >= 0.3) findings.push({ w: 2 + fit.r2 * 3, t: `Together, the inputs explain ${(fit.r2 * 100).toFixed(0)}% of ${y.name}; the strongest is ${sigc[0] ? sigc[0].name : "none"}.` });
          else if (left.length) findings.push({ w: 2.5, t: `${y.name} is ${[...new Set(left.map(c => c.name))].join(" × ")} by arithmetic; beyond that, ${sigc[0] ? sigc[0].name.replace(/ = .*/, "") : "no other column"} matters most (${(fit.r2 * 100).toFixed(0)}% of the variation).` });
          else findings.push({ w: 1.2, t: `The columns here explain only ${(fit.r2 * 100).toFixed(0)}% of ${y.name}: most of what drives it is not in the table.` });
          todo.push(`Check the model's assumptions, and test it on rows it has not seen (ask "predict ${y.name}").`);
        }
      }
    } catch (e) { console.warn("deep model", e); }
    findings.sort((a, b) => b.w - a.w);
    if (gres[0] && gres[0].p < 0.05) todo.push(`Look at why ${gres[0].means[gres[0].means.length - 1].k} is lowest on ${y.name}: compare it with ${gres[0].means[0].k} (ask "why is ${gres[0].means[gres[0].means.length - 1].k} ${y.name} lower").`);
    const text = `## Key findings\n${(findings.length ? findings : [{ t: `No strong pattern in ${y.name} stands out in this table.` }]).slice(0, 5).map((x, i) => `${i + 1}. ${x.t}`).join("\n")}\n\n${sections.join("\n\n")}\n\n## What to do next\n${todo.slice(0, 4).map(x => "- " + x).join("\n") || "- Ask about any column or group for a closer look."}\n\n_Associations, not proof of cause. Every figure was computed from your table on this device._`;
    const next = [gres[0] ? `Why is ${gres[0].means[gres[0].means.length - 1].k} ${y.name} lower?` : null, d ? `Forecast ${y.name}` : null, `Predict ${y.name}`].filter(Boolean).slice(0, 3);
    return { text, next, outcome: y.name };
  }
  return { run, main };
})();
