/* Data AI Studio: everyday table questions the built-in reader answers on the device, with no AI.
   - typo repair: "totl revenu by regon" -> "total revenue by region" (words close to a column, a value or a statistic)
   - "compare North and South revenue": two or more values of one column, side by side
   - "how many rows have no region": missing values in a column
   - "orders over $5,000", "rows where units below 3": a filter on a measure, counted, summed and listed
   - "why is West revenue lower": the gap split into how many rows and how much per row, and which group explains most of it
   Each answer is computed from every row of the open table. Needs core.js. Sets TableQuick. */
const TableQuick = (() => {
  const norm = s => String(s ?? "").toLowerCase().replace(/[_.\-/]+/g, " ").replace(/[^\p{L}\p{N}$% ]+/gu, " ").replace(/\s+/g, " ").trim();
  const isNum = c => c && c.kind === "num";
  const MONEY = /\b(revenue|sales|amount|price|cost|income|profit|spend|spent|budget|salary|wage|pay|total|value|fee|\$)\b/;
  const valid = v => v !== null && v !== undefined && v !== "" && !(typeof v === "number" && Number.isNaN(v));
  const fmt = v => (Math.abs(v) >= 100 || Number.isInteger(v) ? Math.round(v).toLocaleString("en-US") : (+v.toFixed(2)).toLocaleString("en-US"));
  const pct = (a, b) => (b ? ((a - b) / Math.abs(b)) * 100 : 0);
  const catCols = t => t.cols.filter(c => (c.kind === "cat" || c.kind === "text" || c.kind === "bool") && c.p && c.p.unique >= 2 && c.p.unique <= 60);
  const values = c => [...new Set(c.v.filter(valid))];
  const measures = t => t.cols.filter(c => isNum(c) && !(c.p && c.p.idLike) && !/\b(id|code|zip|phone|year)\b/.test(norm(c.name)));
  function lev(a, b) {
    if (Math.abs(a.length - b.length) > 2) return 9;
    const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]); for (let j = 1; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    return d[a.length][b.length];
  }
  /* ordinary words that are never typos for a column name ("predict" is not "product") */
  const COMMON = new Set("predict predicts predicted prediction predictions forecast forecasts regress regression model models modelling modeling explain explains affect affects effect effects impact impacts compare compared comparing comparison correlate correlation correlations average averages median trend trends distribution group groups using based against between across during versus percent percentage share shares rate rates ratio growth change changes increase increases decrease decreases higher lower rise rises fall falls most least best worst show list plot chart graph draw table column columns value values data dataset file sheet report summary summarise summarize analyse analyze analysis test tests significant difference differences relationship which where when there their these those could would should about totals sold sell sells selling sale made make makes earn earned bought buy each every year years month months week weeks daily monthly yearly annual quarter quarters top bottom first last next previous highest lowest biggest smallest largest more less many much number numbers count counts rows row record records people person customers customer orders order missing blank empty null filter sort rank ranking percent outlier outliers spread range minimum maximum mean means standard deviation variance chance cause causes reason reasons happen happened why what which whose whom".split(" "));
  const STATS = ["total", "average", "mean", "median", "maximum", "minimum", "count", "number", "region", "month", "year", "plot", "chart", "compare", "highest", "lowest", "missing", "correlation", "between", "against", "product", "customer", "category", "revenue", "sales", "quantity", "price"];
  /* words a letter or two away from a column name, a category value or a statistic word, put right */
  function fix(t, q) {
    const vocab = new Set(STATS);
    t.cols.forEach(c => { norm(c.name).split(" ").forEach(w => w.length >= 4 && vocab.add(w)); });
    catCols(t).forEach(c => values(c).slice(0, 60).forEach(v => norm(v).split(" ").forEach(w => w.length >= 4 && vocab.add(w))));
    const words = q.split(/(\s+)/); let changed = false;
    const out = words.map(w => {
      const k = w.toLowerCase().replace(/[^a-z]/g, ""); if (k.length < 4 || vocab.has(k) || COMMON.has(k) || vocab.has(k.replace(/e?s$/, "")) || [...vocab].some(v => v === k + "s" || v + "s" === k || v + "es" === k) || /^(orders?|rows?|items?|records?|values?|numbers?|people|years?|months?|days?|weeks?)$/.test(k) || /^(what|which|show|with|from|that|this|have|were|does|over|under|more|less|than|each|much|many|give|tell|about|after|before|into|only|per|rows|plot|graph|draw)$/.test(k)) return w;
      let best = null, bd = 9; for (const v of vocab) { const d = lev(k, v); if (d < bd || (d === bd && best && v.length > best.length)) { bd = d; best = v; } }
      if (best && (bd === 1 || (bd === 2 && k.length >= 6 && best.length >= 6))) { changed = true; return w.replace(/[A-Za-z]+/, best); }
      return w;
    }).join("");
    return changed ? out : q;
  }
  const colNamed = (t, q, list) => (list || t.cols).slice().sort((a, b) => b.name.length - a.name.length).find(c => { const n = norm(c.name), last = n.split(" ").pop(); return (" " + q + " ").includes(" " + n + " ") || (last.length > 3 && (" " + q + " ").includes(" " + last + " ")) || (" " + q + " ").includes(" " + n.replace(/s$/, "") + " "); });
  const moneyCol = t => measures(t).find(c => MONEY.test(norm(c.name)) && !/\b(unit|per|rate)\b/.test(norm(c.name))) || null;
  const measureFor = (t, q) => colNamed(t, q, measures(t)) || (/\b(sell|sold|sales|revenue|earn|money|\$)\b/.test(q) && moneyCol(t)) || null;
  const statOf = q => (/\b(average|mean|typical|per)\b/.test(q) ? "mean" : /\bmedian\b/.test(q) ? "median" : "sum");
  function agg(vals, stat) { const v = vals.filter(x => Number.isFinite(x)); if (!v.length) return NaN; if (stat === "mean") return v.reduce((a, b) => a + b, 0) / v.length; if (stat === "median") { const s = v.slice().sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; } return v.reduce((a, b) => a + b, 0); }
  function namedValues(t, q) {                                         // the category values the question names, with their column
    for (const c of catCols(t)) { const hits = values(c).filter(v => { const k = norm(v); return k.length > 1 && (" " + q + " ").includes(" " + k + " "); }); if (hits.length) return { col: c, vals: hits }; }
    return null;
  }

  function answer(t, question) {
    if (!t || !t.cols || !t.n) return null;
    const q = norm(question);
    // missing values: "how many rows have no region", "missing region", "blank emails"
    let m = /\b(?:how many|count|number of|which|show|list|any)\b.*?\b(?:no|missing|blank|empty|without(?: an?| a)?|null)\s+([\p{L}\p{N} ]+?)(?:\s+(?:values?|data|entries|filled in|given))?$/u.exec(q) || /\b(?:missing|blank|empty|null)\s+(?:values? (?:in|for) )?([\p{L}\p{N} ]+?)$/u.exec(q);
    if (m) { const c = colNamed(t, " " + m[1] + " ");
      if (c) { const n = c.v.filter(v => !valid(v)).length; return { text: `**${n.toLocaleString("en-US")}** of ${t.n.toLocaleString("en-US")} rows have no ${c.name} (${fmt(n / t.n * 100)}%).${n ? " Filter them under Rows, or ask \"fill missing " + c.name + "\"." : ""}`, next: n ? [`Which columns have missing values?`] : [] }; } }
    // a filter on a measure: "orders over $5,000", "rows where units below 3", "sales more than 1000"
    m = /\b(over|above|more than|greater than|at least|under|below|less than|at most|exceeding)\s+[$€£₹]?\s?(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|m|million)?\b/.exec(String(question).toLowerCase());
    if (m) {
      const n0 = +m[2].replace(/,/g, "") * ({ k: 1e3, thousand: 1e3, m: 1e6, million: 1e6 }[m[3]] || 1), op = /over|above|more|greater|least|exceed/.test(m[1]) ? (m[1] === "at least" ? ">=" : ">") : m[1] === "at most" ? "<=" : "<";
      const lq = String(question).toLowerCase(), before = norm(lq.slice(0, m.index)), c = colNamed(t, " " + before + " ", measures(t)) || colNamed(t, " " + norm(lq.slice(m.index)) + " ", measures(t)) || (/\$/.test(question) || /\b(orders?|sales|deals?|transactions?|purchases?|invoices?)\b/.test(q) ? moneyCol(t) : null) || measures(t)[0];
      if (c) {
        const ok = v => Number.isFinite(v) && (op === ">" ? v > n0 : op === ">=" ? v >= n0 : op === "<" ? v < n0 : v <= n0), idx = []; for (let i = 0; i < t.n; i++) if (ok(c.v[i])) idx.push(i);
        const sum = idx.reduce((a, i) => a + c.v[i], 0), what = /\border/.test(q) ? "orders" : "rows";
        const show = idx.slice(0, 8).map(i => "- " + t.cols.filter(x => x.kind !== "text" || x.p.unique < t.n).slice(0, 5).map(x => `${x.name}: ${valid(x.v[i]) ? (x.kind === "date" ? new Date(x.v[i]).toISOString().slice(0, 10) : isNum(x) ? fmt(x.v[i]) : x.v[i]) : "—"}`).join(" · ")).join("\n");
        return { text: `**${idx.length.toLocaleString("en-US")}** ${what} have ${c.name} ${op.replace(">=", "of at least").replace("<=", "of at most").replace(">", "over").replace("<", "under")} ${/\$/.test(question) ? "$" : ""}${fmt(n0)} (${fmt(idx.length / t.n * 100)}% of ${t.n.toLocaleString("en-US")}), together ${fmt(sum)} in ${c.name}.${idx.length ? `\n\n${idx.length > 8 ? "The first 8:" : "They are:"}\n${show}` : ""}`, next: idx.length ? [`Save these ${what} as Excel`] : [], filter: { column: c.name, op, value: n0 } };
      }
    }
    // comparing named values: "compare North and South revenue", "North vs South"
    if (/\b(compare|comparison|versus|vs|against|difference between|differ)\b/.test(q)) {
      const nv = namedValues(t, q);
      if (nv && nv.vals.length >= 2) {
        const mc = measureFor(t, q) || moneyCol(t) || measures(t)[0], stat = statOf(q);
        if (mc) {
          const rows = nv.vals.map(v => { const vals = []; for (let i = 0; i < t.n; i++) if (nv.col.v[i] === v) vals.push(mc.v[i]); return { label: String(v), value: agg(vals, stat), n: vals.length }; });
          const [a, b] = rows, d = a.value - b.value;
          return { text: `${stat === "mean" ? "Average" : stat === "median" ? "Median" : "Total"} ${mc.name}: ` + rows.map(r => `**${r.label} ${fmt(r.value)}** (${r.n} rows)`).join(" · ") + `.\n\n${a.label} is ${fmt(Math.abs(d))} ${d >= 0 ? "higher" : "lower"} than ${b.label} (${d >= 0 ? "+" : "−"}${fmt(Math.abs(pct(a.value, b.value)))}%).`,
            chart: { title: `${stat === "mean" ? "Average" : "Total"} ${mc.name}: ${rows.map(r => r.label).join(" vs ")}`, x: mc.name, rows: rows.map(r => ({ label: r.label, value: r.value })) },
            next: [`Is the difference between ${a.label} and ${b.label} significant?`, `Why is ${d >= 0 ? b.label : a.label} lower?`] };
        }
      }
    }
    return null;
  }

  /* "why is West revenue lower?" without the AI: is it fewer rows or less per row, and which group explains the gap */
  function why(t, question) {
    const q = norm(question); if (!/\b(why|how come|explain)\b/.test(q)) return null;
    const nv = namedValues(t, q); if (!nv) return null;
    const v = nv.vals[0], g = nv.col, mc = measureFor(t, q) || moneyCol(t) || measures(t)[0]; if (!mc) return null;
    const groups = values(g), byG = new Map(groups.map(x => [x, { n: 0, sum: 0, vals: [] }]));
    for (let i = 0; i < t.n; i++) { const k = g.v[i]; if (!byG.has(k) || !Number.isFinite(mc.v[i])) continue; const o = byG.get(k); o.n++; o.sum += mc.v[i]; o.vals.push(mc.v[i]); }
    const me = byG.get(v), others = groups.filter(x => x !== v).map(x => byG.get(x)).filter(o => o.n);
    if (!me || !me.n || !others.length) return null;
    const avgSum = others.reduce((a, o) => a + o.sum, 0) / others.length, avgN = others.reduce((a, o) => a + o.n, 0) / others.length;
    const meMean = me.sum / me.n, otherMean = others.reduce((a, o) => a + o.sum, 0) / others.reduce((a, o) => a + o.n, 0);
    const gap = me.sum - avgSum, countPart = (me.n - avgN) * otherMean, perRowPart = gap - countPart;
    // Welch t on per-row values: is the per-row difference bigger than chance?
    const rest = others.flatMap(o => o.vals), mean = a => a.reduce((x, y) => x + y, 0) / a.length, vr = (a, m) => a.reduce((x, y) => x + (y - m) ** 2, 0) / (a.length - 1);
    const tStat = (meMean - mean(rest)) / Math.sqrt(vr(me.vals, meMean) / me.vals.length + vr(rest, mean(rest)) / rest.length);
    const chance = Math.abs(tStat) < 2;
    // which other grouping explains most of the gap
    const parts = [];
    for (const c of catCols(t).filter(c => c !== g && c.p.unique <= 20)) {
      const sub = new Map();
      for (let i = 0; i < t.n; i++) { const k = c.v[i], x = mc.v[i]; if (!valid(k) || !Number.isFinite(x)) continue; const o = sub.get(k) || { me: 0, other: 0 }; if (g.v[i] === v) o.me += x; else if (byG.has(g.v[i])) o.other += x / others.length; sub.set(k, o); }
      for (const [k, o] of sub) parts.push({ col: c.name, val: k, d: o.me - o.other });
    }
    parts.sort((a, b) => (gap < 0 ? a.d - b.d : b.d - a.d));
    const lower = gap < 0, word = lower ? "lower" : "higher";
    const lines = [
      `**${v}**: ${mc.name} ${fmt(me.sum)} against an average of ${fmt(avgSum)} for the other ${g.name.toLowerCase()} values — ${fmt(Math.abs(gap))} ${word} (${gap >= 0 ? "+" : "−"}${fmt(Math.abs(pct(me.sum, avgSum)))}%).`,
      `- **How many rows:** ${me.n} against ${fmt(avgN)} on average → explains about ${fmt(Math.abs(countPart))} of the gap.`,
      `- **How much per row:** ${fmt(meMean)} against ${fmt(otherMean)} → explains about ${fmt(Math.abs(perRowPart))}.${chance ? " This per-row difference is small enough to be chance (Welch t = " + tStat.toFixed(2) + ")." : " This per-row difference is larger than chance would give (Welch t = " + tStat.toFixed(2) + ")."}`,
      ...(parts.length && Math.sign(parts[0].d) === Math.sign(gap) ? [`- **Where the gap sits:** ${parts.slice(0, 2).filter(p => Math.sign(p.d) === Math.sign(gap)).map(p => `${p.col} = ${p.val} (${p.d >= 0 ? "+" : "−"}${fmt(Math.abs(p.d))})`).join(", ")}.`] : []),
      Math.abs(pct(me.sum, avgSum)) < 5 ? `\nIn short: the gap is small (under 5%), so it may not mean much.` : `\nIn short: ${Math.abs(countPart) > Math.abs(perRowPart) ? "mostly fewer rows" : "mostly less per row"}${lower ? "" : " (more)"}${parts.length && Math.sign(parts[0].d) === Math.sign(gap) ? `, concentrated in ${parts[0].col} = ${parts[0].val}` : ""}. This describes the gap; it does not prove a cause.`,
    ];
    return { text: lines.join("\n"), chart: { title: `${mc.name} by ${g.name}`, x: mc.name, rows: groups.map(x => ({ label: String(x), value: byG.get(x).sum })).sort((a, b) => b.value - a.value) },
      next: [`Compare ${v} with ${groups.find(x => x !== v)} ${mc.name}`, `${mc.name} by ${g.name} and ${parts[0] ? parts[0].col : "month"}`] };
  }
  return { fix, answer, why, norm };
})();
