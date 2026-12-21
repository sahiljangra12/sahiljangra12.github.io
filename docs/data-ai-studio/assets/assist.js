/* Data AI Studio: plain English in the Stata, SPSS, R and Python console.
   "regress income on female head controlling for village with robust errors" becomes code that fits the open table, in
   the console's language, written from the table's real column names; it is shown, run, explained and followed by the next
   analyses worth running. SPSS syntax is translated to the studio's Stata engine to run. Requests the rules here do not
   cover go to the cloud AI, which is asked for code only. Needs core.js (T). Sets CodeAssist. */
const CodeAssist = (() => {
  const ENDPOINT = "https://open-data-ai.netlify.app/api/data-ai";
  const norm = s => String(s ?? "").toLowerCase().replace(/[_.\-/]+/g, " ").replace(/[^\p{L}\p{N} ]+/gu, " ").replace(/\s+/g, " ").trim();
  const STATA_CMDS = new Set("describe summarize summ sum su tabulate tab tab1 tab2 list count generate gen replace egen drop keep rename sort gsort order label destring tostring encode decode recode collapse duplicates sample preserve restore set display di regress reg logit logistic probit poisson xtset xtreg areg reghdfe merge predict test ttest correlate corr pwcorr tabstat oneway anova histogram hist scatter line twoway tw graph help codebook margins stset sts stcox mixed svyset svy lroc coefplot use clear bysort by quietly qui capture estimates est esttab outreg2 xi if in format append reshape lowess kdensity graph".split(" "));
  const SPSS_CMDS = /^(descriptives|frequencies|crosstabs|correlations|regression|logistic|t-test|oneway|means|compute|select|graph|examine|sort|recode|nonpar|unianova|glm|factor|reliability|get|save|data|dataset|execute|filter|weight|split|aggregate|missing|variable|value|if|do|string|numeric|list)\b/i;
  const STOP = /\b(on|of|the|with|for|and|controlling|control|controls|show|make|plot|draw|give|what|how|please|me|my|effect|impact|between|against|whether|does|is|are|run|create|find|compare|from|using|i|want|predict|explain|relationship|association|across|each|per)\b/i;
  /* is this a request in words rather than code? */
  function isEnglish(text, mode) {
    const t = String(text).trim(); if (!t || t.includes("\n") && !/^[a-z ,.'?!]+$/i.test(t.split("\n")[0])) return false;
    const first = t.split(/[\s,(]/)[0].toLowerCase(), words = t.split(/\s+/);
    if (mode === "stata") return !STATA_CMDS.has(first) ? words.length >= 2 || STOP.test(t) : words.length >= 4 && STOP.test(t.replace(/^\S+\s/, "")) && !/,\s*(robust|vce|r\b|detail|by\()/.test(t) && /\b(on|of|for|controlling|control|with|between|against|the)\b/.test(t);
    if (mode === "spss") { const syntax = /^[A-Z][A-Z-]{2,}\b/.test(t) || /[=\/]/.test(t) || /\.\s*$/.test(t); return words.length >= 2 && (!syntax || !SPSS_CMDS.test(t)); }
    if (mode === "r") return !/[()<\-$~=]/.test(t) && words.length >= 3 && STOP.test(t);
    return !/[()=\[\].]/.test(t.replace(/[.?!]$/, "")) && words.length >= 3 && STOP.test(t);
  }

  /* a phrase -> the table's column it names ("female head" -> female_head, "income" -> income_usd) */
  function lev(a, b) { if (Math.abs(a.length - b.length) > 2) return 9; const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]); for (let j = 1; j <= b.length; j++) d[0][j] = j; for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); return d[a.length][b.length]; }
  function col(t, phrase) {
    const p = norm(phrase).replace(/^(the|a|an|their|its|log of|logged)\s+/, "").replace(/\s+(variable|column|values?|levels?|dummies|dummy|fixed effects?|effects?|fe)$/, "").trim(); if (!p) return null;
    const cs = t.cols, names = cs.map(c => ({ c, n: norm(c.name), l: norm(c.label || c.desc || "") }));
    return (names.find(x => x.n === p) || names.find(x => x.n.replace(/\s/g, "") === p.replace(/\s/g, "")) || names.find(x => x.l && x.l === p)
      || names.find(x => x.n.split(" ").every(w => p.split(" ").includes(w))) || names.find(x => p.split(" ").every(w => x.n.split(" ").includes(w) || x.n.split(" ").some(v => (v.startsWith(w) && w.length >= 3) || (w.startsWith(v) && v.length >= 4))))
      || names.find(x => x.l && p.split(" ").every(w => x.l.includes(w)))
      || names.map(x => ({ x, d: lev(x.n.replace(/\s/g, ""), p.replace(/\s/g, "")) })).filter(o => o.d <= (p.length >= 6 ? 2 : 1)).sort((a, b) => a.d - b.d).map(o => o.x)[0] || {}).c || null;
  }
  const list = (t, s) => String(s || "").split(/\s*(?:,|\band\b|&|\bplus\b|\+)\s*/).map(x => col(t, x)).filter(Boolean);
  const binary = c => c && c.kind === "num" && c.p && c.p.unique === 2 && c.p.min === 0 && c.p.max === 1;

  /* words -> a request: {kind, y, xs, fe, cluster, robust, logit, ...} */
  function parse(t, text) {
    const q = " " + String(text).toLowerCase().replace(/[?!]+$/, "").replace(/\s+/g, " ").trim() + " ";
    const fe = [...q.matchAll(/\b([\w ]+?)\s+(?:fixed effects?|fe|dummies)\b/g)].map(m => col(t, m[1].split(/\bwith\b|\band\b|,/).pop())).filter(Boolean);
    const clM = /\bcluster(?:ed|ing)?(?: standard errors| errors| ses?)?\s+(?:by|at|on)?\s*(?:the\s+)?([\w ]+?)(?:\s+level)?(?=[,.]|\s+and\b|\s+with\b|\s*$)/.exec(q), cluster = clM ? col(t, clM[1]) : null;
    const robust = /\brobust\b|\bheteroskedastic|\bhuber|\bwhite\b/.test(q) && !cluster;
    const ctlM = /\b(?:controlling for|control(?:s)? for|controls?|adjust(?:ing|ed)? for|holding)\s+(.+?)(?=\s+(?:with|using|and robust|robust|clustered|cluster|,\s*robust|fixed)\b|\s*$)/.exec(q);
    const keepM = /\b(?:keep(?:ing)?|hold(?:ing)?)\s+(.+?)\s+(?:controlled|constant|fixed|as controls?)\b/.exec(q);
    let controls = [...(ctlM ? list(t, ctlM[1].replace(/\s+(?:constant|fixed)$/, "")) : []), ...(keepM ? list(t, keepM[1]) : [])];
    let m, kind = null, y = null, xs = [];
    if ((m = /\b(?:regress|regression of|run (?:a |an )?(?:ols |linear |logit |logistic )?regression of|ols of|model)\s+(?:the\s+)?(.+?)\s+on\s+(.+?)(?=\s+(?:controlling|control|controls|adjust|with|using|and robust|robust|clustered|cluster|holding|and keep|keeping|and hold)\b|\s*$)/.exec(q))) { kind = "reg"; y = col(t, m[1]); xs = list(t, m[2]); }
    else if ((m = /\b(?:effect|impact|influence)\s+of\s+(.+?)\s+on\s+(.+?)(?=\s+(?:controlling|control|controls|adjust|with|using|robust|clustered|cluster|holding)\b|\s*$)/.exec(q))) { kind = "reg"; xs = list(t, m[1]); y = col(t, m[2]); }
    else if ((m = /\b(?:does|do|did|is)\s+(.+?)\s+(?:affect|impact|predict|influence|explain|drive|change|raise|lower|increase|reduce)\s+(.+?)(?=\s+(?:controlling|control|controls|adjust|with|using|robust|clustered|cluster|holding)\b|\s*$)/.exec(q))) { kind = "reg"; xs = list(t, m[1]); y = col(t, m[2]); }
    else if ((m = /\bpredict\s+(.+?)\s+(?:from|using|with|by)\s+(.+?)(?=\s+(?:controlling|control|controls|adjust|robust|clustered|cluster)\b|\s*$)/.exec(q))) { kind = "reg"; y = col(t, m[1]); xs = list(t, m[2]); }
    else if ((m = /\b(?:logit|logistic regression|probit)\s+(?:of\s+)?(.+?)\s+on\s+(.+?)(?=\s+(?:controlling|control|with|robust|cluster)\b|\s*$)/.exec(q))) { kind = "reg"; y = col(t, m[1]); xs = list(t, m[2]); }
    if (kind === "reg") {
      if (!y || !xs.length) return { kind: "unclear", need: !y ? "the outcome" : "the explanatory variable" };
      controls = controls.filter(c => c !== y && !xs.includes(c) && !fe.includes(c));
      const cats = [...xs, ...controls].filter(c => c.kind !== "num" || (c.p && c.p.unique <= 12 && !binary(c) && c.p.unique > 2 && Number.isInteger(c.p.min)));
      return { kind, y, xs, controls, fe: fe.filter(c => c !== y), cats, cluster, robust, logit: /\blogit|logistic\b/.test(q) || (binary(y) && !/\bols|linear\b/.test(q)), probit: /\bprobit\b/.test(q), log: /\blog of\b|\blogged\b|\bln\b/.test(q) };
    }
    if ((m = /\b(?:compare|difference in|differences in|test (?:whether|if)?|does)\s+(?:the\s+)?(?:mean\s+|average\s+)?(.+?)\s+(?:between|across|by|differ(?:s)? (?:by|between|across)|for each)\s+(.+?)(?:\s+groups?)?\s*$/.exec(q)) && col(t, m[1]) && col(t, m[2])) {
      const g = col(t, m[2]); return { kind: g.p && g.p.unique === 2 ? "ttest" : "anova", y: col(t, m[1]), g };
    }
    if ((m = /\b(?:correlation|correlations|correlate|association|relationship)\s+(?:between|of|among)?\s*(.+)$/.exec(q))) { const vs = list(t, m[1].replace(/\s+(?:and|with)\s+/g, ",")); if (vs.length >= 2) return { kind: "corr", vs }; if (!vs.length && /\ball\b/.test(m[1])) return { kind: "corr", vs: t.cols.filter(c => c.kind === "num").slice(0, 8) }; }
    if ((m = /\b(?:scatter(?:\s*plot)?|plot)\s+(?:of\s+)?(.+?)\s+(?:against|vs|versus|by|on)\s+(.+?)\s*$/.exec(q)) && col(t, m[1]) && col(t, m[2]) && col(t, m[2]).kind === "num") return { kind: "scatter", y: col(t, m[1]), x: col(t, m[2]) };
    if ((m = /\b(?:histogram|distribution|density)\s+(?:of\s+)?(.+?)\s*$/.exec(q)) && col(t, m[1])) return { kind: "hist", y: col(t, m[1]) };
    if ((m = /\b(?:bar (?:chart|graph|plot)|graph|chart|plot)\s+(?:of\s+)?(?:the\s+)?(?:mean\s+|average\s+)?(.+?)\s+(?:by|across|for each|over)\s+(.+?)\s*$/.exec(q)) && col(t, m[1]) && col(t, m[2])) return { kind: "bar", y: col(t, m[1]), g: col(t, m[2]) };
    if ((m = /\b(?:tabulate|tab|frequenc(?:y|ies)|counts?|crosstab(?:ulate)?|cross tab)\s+(?:of\s+)?(.+?)(?:\s+(?:by|and|against|with)\s+(.+?))?\s*$/.exec(q)) && col(t, m[1])) return { kind: "tab", a: col(t, m[1]), b: m[2] ? col(t, m[2]) : null };
    if ((m = /\b(?:summar(?:y|ize|ise)|describe|statistics|stats|mean of|average of|descriptives?)\s*(?:statistics\s*)?(?:of|for)?\s*(.*)$/.exec(q))) { const vs = list(t, m[1]); return { kind: "sum", vs, detail: /\bdetail|median|percentile|skew/.test(q) }; }
    if ((m = /\b(?:create|generate|make|add)\s+(?:a\s+)?(?:new\s+)?(?:variable\s+|column\s+)?(?:for\s+)?(?:the\s+)?(log|square|squared|natural log)\s+(?:of\s+)?(.+?)\s*$/.exec(q)) && col(t, m[2])) return { kind: "gen", fn: /sq/.test(m[1]) ? "sq" : "log", x: col(t, m[2]) };
    if ((m = /\b(?:drop|remove|delete)\s+(?:the\s+)?(?:rows|observations|obs|cases)\s+(?:where|with|that have)\s+(?:missing|no|blank)\s+(.+?)\s*$/.exec(q)) && col(t, m[1])) return { kind: "dropmiss", x: col(t, m[1]) };
    return null;
  }

  /* a request -> code in each language, with the table's real names */
  const vn = c => c.name, rq = n => (/^[A-Za-z.][A-Za-z0-9._]*$/.test(n) ? n : "`" + n + "`"), pq = n => (/^[A-Za-z_][A-Za-z0-9_]*$/.test(n) ? n : `Q("${n}")`);
  function write(r, mode) {
    if (!r || r.kind === "unclear") return null;
    if (r.kind === "reg") {
      const y = r.y, isCat = c => r.cats.includes(c) || r.fe.includes(c), xs = [...r.xs, ...r.controls];
      if (mode === "stata" || mode === "spss_run") {
        const pre = r.log ? `generate ln_${vn(y)} = ln(${vn(y)})\n` : "", yy = r.log ? "ln_" + vn(y) : vn(y);
        const terms = [...xs.map(c => (isCat(c) ? "i." : "") + vn(c)), ...r.fe.map(c => "i." + vn(c))].join(" ");
        return pre + `${r.probit ? "probit" : r.logit ? "logit" : "regress"} ${yy} ${terms}${r.cluster ? `, vce(cluster ${vn(r.cluster)})` : r.robust ? ", vce(robust)" : ""}`;
      }
      if (mode === "spss") return `${r.logit ? "LOGISTIC REGRESSION VARIABLES " + vn(y) + "\n  /METHOD=ENTER " + xs.map(vn).join(" ") + (r.cats.length ? "\n  /CATEGORICAL=" + r.cats.map(vn).join(" ") : "") : "REGRESSION\n  /STATISTICS COEFF OUTS CI(95) R ANOVA\n  /DEPENDENT " + vn(y) + "\n  /METHOD=ENTER " + [...xs, ...r.fe].map(vn).join(" ")}.`;
      if (mode === "r") { const f = `${r.log ? "log(" + rq(vn(y)) + ")" : rq(vn(y))} ~ ${[...xs.map(c => (isCat(c) ? `factor(${rq(vn(c))})` : rq(vn(c)))), ...r.fe.map(c => `factor(${rq(vn(c))})`)].join(" + ")}`;
        return r.logit ? `fit <- glm(${f}, data = data, family = binomial)\nsummary(fit)` : `fit <- lm(${f}, data = data)\nsummary(fit)${r.robust || r.cluster ? "\n# robust/clustered errors: lmtest::coeftest(fit, vcov = sandwich::vcov" + (r.cluster ? `CL, cluster = ~${rq(vn(r.cluster))})` : "HC(fit, type = \"HC1\"))") : ""}`; }
      const f = `${r.log ? `np.log(${pq(vn(y))})` : pq(vn(y))} ~ ${[...xs.map(c => (isCat(c) ? `C(${pq(vn(c))})` : pq(vn(c)))), ...r.fe.map(c => `C(${pq(vn(c))})`)].join(" + ")}`;
      const fit = r.cluster ? `.fit(cov_type="cluster", cov_kwds={"groups": df[${JSON.stringify(vn(r.cluster))}]})` : r.robust ? `.fit(cov_type="HC1")` : ".fit()";
      return `import statsmodels.formula.api as smf${r.log ? "\nimport numpy as np" : ""}\nmodel = smf.${r.logit ? "logit" : "ols"}(${JSON.stringify(f)}, data=df)${fit}\nprint(model.summary())`;
    }
    const S = { sum: () => ({ stata: `summarize ${r.vs.map(vn).join(" ")}${r.detail ? ", detail" : ""}`.trim(), spss: `DESCRIPTIVES VARIABLES=${r.vs.length ? r.vs.map(vn).join(" ") : "ALL"}\n  /STATISTICS=MEAN STDDEV MIN MAX.`, r: r.vs.length ? `summary(data[c(${r.vs.map(c => JSON.stringify(vn(c))).join(", ")})])` : "summary(data)", python: r.vs.length ? `df[${JSON.stringify(r.vs.map(vn))}].describe()` : "df.describe(include='all')" }),
      tab: () => ({ stata: `tabulate ${vn(r.a)}${r.b ? " " + vn(r.b) + ", chi2" : ""}`, spss: r.b ? `CROSSTABS /TABLES=${vn(r.a)} BY ${vn(r.b)}\n  /STATISTICS=CHISQ.` : `FREQUENCIES VARIABLES=${vn(r.a)}.`, r: r.b ? `tab <- table(data$${rq(vn(r.a))}, data$${rq(vn(r.b))})\ntab\nchisq.test(tab)` : `table(data$${rq(vn(r.a))})`, python: r.b ? `pd.crosstab(df[${JSON.stringify(vn(r.a))}], df[${JSON.stringify(vn(r.b))}], margins=True)` : `df[${JSON.stringify(vn(r.a))}].value_counts()` }),
      corr: () => ({ stata: `pwcorr ${r.vs.map(vn).join(" ")}, sig obs`, spss: `CORRELATIONS /VARIABLES=${r.vs.map(vn).join(" ")}\n  /PRINT=TWOTAIL.`, r: `cor(data[c(${r.vs.map(c => JSON.stringify(vn(c))).join(", ")})], use = "pairwise.complete.obs")`, python: `df[${JSON.stringify(r.vs.map(vn))}].corr()` }),
      ttest: () => ({ stata: `ttest ${vn(r.y)}, by(${vn(r.g)})`, spss: `T-TEST GROUPS=${vn(r.g)}\n  /VARIABLES=${vn(r.y)}.`, r: `t.test(${rq(vn(r.y))} ~ ${rq(vn(r.g))}, data = data)`, python: `from scipy import stats\na, b = [g[${JSON.stringify(vn(r.y))}].dropna() for _, g in df.groupby(${JSON.stringify(vn(r.g))})]\nstats.ttest_ind(a, b, equal_var=False)` }),
      anova: () => ({ stata: `oneway ${vn(r.y)} ${vn(r.g)}, tabulate`, spss: `ONEWAY ${vn(r.y)} BY ${vn(r.g)}\n  /STATISTICS DESCRIPTIVES.`, r: `summary(aov(${rq(vn(r.y))} ~ factor(${rq(vn(r.g))}), data = data))`, python: `import statsmodels.formula.api as smf\nimport statsmodels.api as sm\nsm.stats.anova_lm(smf.ols(${JSON.stringify(pq(vn(r.y)) + " ~ C(" + pq(vn(r.g)) + ")")}, data=df).fit())` }),
      scatter: () => ({ stata: `twoway (scatter ${vn(r.y)} ${vn(r.x)}) (lfit ${vn(r.y)} ${vn(r.x)})`, spss: `GRAPH /SCATTERPLOT(BIVAR)=${vn(r.x)} WITH ${vn(r.y)}.`, r: `plot(data$${rq(vn(r.x))}, data$${rq(vn(r.y))}, pch = 19, xlab = "${vn(r.x)}", ylab = "${vn(r.y)}")\nabline(lm(${rq(vn(r.y))} ~ ${rq(vn(r.x))}, data = data), col = "red")`, python: `import matplotlib.pyplot as plt\ndf.plot.scatter(x=${JSON.stringify(vn(r.x))}, y=${JSON.stringify(vn(r.y))})\nplt.show()` }),
      hist: () => ({ stata: `histogram ${vn(r.y)}`, spss: `GRAPH /HISTOGRAM=${vn(r.y)}.`, r: `hist(data$${rq(vn(r.y))}, main = "${vn(r.y)}", col = "steelblue")`, python: `import matplotlib.pyplot as plt\ndf[${JSON.stringify(vn(r.y))}].plot.hist(bins=20)\nplt.show()` }),
      bar: () => ({ stata: `graph bar (mean) ${vn(r.y)}, over(${vn(r.g)})`, spss: `GRAPH /BAR(SIMPLE)=MEAN(${vn(r.y)}) BY ${vn(r.g)}.`, r: `barplot(tapply(data$${rq(vn(r.y))}, data$${rq(vn(r.g))}, mean, na.rm = TRUE), main = "Mean ${vn(r.y)} by ${vn(r.g)}")`, python: `import matplotlib.pyplot as plt\ndf.groupby(${JSON.stringify(vn(r.g))})[${JSON.stringify(vn(r.y))}].mean().plot.bar()\nplt.show()` }),
      gen: () => { const nm = (r.fn === "log" ? "ln_" : "") + vn(r.x) + (r.fn === "sq" ? "_sq" : ""); return { stata: `generate ${nm} = ${r.fn === "log" ? `ln(${vn(r.x)})` : `${vn(r.x)}^2`}`, spss: `COMPUTE ${nm} = ${r.fn === "log" ? `LN(${vn(r.x)})` : `${vn(r.x)}**2`}.\nEXECUTE.`, r: `data$${nm} <- ${r.fn === "log" ? `log(data$${rq(vn(r.x))})` : `data$${rq(vn(r.x))}^2`}`, python: `df[${JSON.stringify(nm)}] = ${r.fn === "log" ? `np.log(df[${JSON.stringify(vn(r.x))}])` : `df[${JSON.stringify(vn(r.x))}] ** 2`}` }; },
      dropmiss: () => ({ stata: `drop if missing(${vn(r.x)})`, spss: `SELECT IF NOT MISSING(${vn(r.x)}).\nEXECUTE.`, r: `data <- data[!is.na(data$${rq(vn(r.x))}), ]`, python: `df = df.dropna(subset=[${JSON.stringify(vn(r.x))}])` }),
    }[r.kind]; if (!S) return null; const o = S(); return mode === "spss_run" ? o.stata : o[mode];
  }

  /* SPSS syntax -> the Stata engine's commands (column names in the table's own case) */
  function spssToStata(t, code) {
    const name = w => { const c = t.cols.find(c => c.name.toLowerCase() === String(w).toLowerCase()); return c ? c.name : w; };
    const names = s => String(s).trim().split(/[\s,]+/).filter(w => w && !/^(with|by|to)$/i.test(w)).map(name);
    const allNum = () => t.cols.filter(c => c.kind === "num").map(c => c.name);
    const cmds = String(code).replace(/\*[^\n]*\./g, "").split(/\.\s*(?:\n|$)/).map(s => s.replace(/\s+/g, " ").trim()).filter(Boolean), out = [], skipped = [];
    for (const c of cmds) {
      let m; const u = c.toUpperCase();
      if ((m = /^DESCRIPTIVES\s+(?:VARIABLES\s*=\s*)?(.+?)(?:\s*\/.*)?$/i.exec(c))) out.push(`summarize ${/^all$/i.test(m[1].trim()) ? allNum().join(" ") : names(m[1]).join(" ")}`);
      else if ((m = /^FREQUENCIES\s+(?:VARIABLES\s*=\s*)?(.+?)(?:\s*\/.*)?$/i.exec(c))) names(m[1]).forEach(v => out.push(`tabulate ${v}`));
      else if ((m = /^CROSSTABS\s+\/?TABLES\s*=\s*(.+?)\s+BY\s+(.+?)(?:\s*\/.*)?$/i.exec(c))) out.push(`tabulate ${names(m[1])[0]} ${names(m[2])[0]}${/CHISQ/i.test(c) ? ", chi2" : ""}`);
      else if ((m = /^CORRELATIONS\s+\/?VARIABLES\s*=\s*(.+?)(?:\s*\/.*)?$/i.exec(c))) out.push(`pwcorr ${names(m[1]).join(" ")}, sig obs`);
      else if (/^REGRESSION\b/i.test(c)) { const y = /\/DEPENDENT\s+(\S+)/i.exec(c), x = /\/METHOD\s*=\s*(?:ENTER|STEPWISE|FORWARD|BACKWARD)\s+(.+?)(?:\s*\/|$)/i.exec(c); if (y && x) out.push(`regress ${name(y[1])} ${names(x[1]).join(" ")}`); else skipped.push(c); }
      else if (/^LOGISTIC REGRESSION\b/i.test(c)) { const y = /VARIABLES\s*=?\s*(\S+)/i.exec(c), x = /\/METHOD\s*=\s*ENTER\s+(.+?)(?:\s*\/|$)/i.exec(c), cat = /\/CATEGORICAL\s*=\s*(.+?)(?:\s*\/|$)/i.exec(c), cs = cat ? names(cat[1]) : []; if (y && x) out.push(`logit ${name(y[1])} ${names(x[1]).map(v => (cs.includes(v) ? "i." : "") + v).join(" ")}`); else skipped.push(c); }
      else if ((m = /^T-TEST\s+GROUPS\s*=\s*(\S+?)(?:\s*\(.*?\))?\s*\/\s*VARIABLES\s*=\s*(.+?)(?:\s*\/.*)?$/i.exec(c))) names(m[2]).forEach(v => out.push(`ttest ${v}, by(${name(m[1])})`));
      else if ((m = /^ONEWAY\s+(.+?)\s+BY\s+(\S+)/i.exec(c))) names(m[1]).forEach(v => out.push(`oneway ${v} ${name(m[2])}, tabulate`));
      else if ((m = /^MEANS\s+(?:TABLES\s*=\s*)?(.+?)\s+BY\s+(\S+)/i.exec(c))) out.push(`tabstat ${names(m[1]).join(" ")}, by(${name(m[2])}) stat(mean sd n)`);
      else if ((m = /^EXAMINE\s+VARIABLES\s*=\s*(.+?)(?:\s+BY\s+(\S+))?(?:\s*\/.*)?$/i.exec(c))) out.push(`tabstat ${names(m[1]).join(" ")}${m[2] ? `, by(${name(m[2])})` : ","} stat(mean sd median min max n)`);
      else if ((m = /^COMPUTE\s+(\S+)\s*=\s*(.+)$/i.exec(c))) out.push(`generate ${m[1]} = ${m[2].replace(/\bLN\(/gi, "ln(").replace(/\bLG10\(/gi, "log10(").replace(/\bSQRT\(/gi, "sqrt(").replace(/\bABS\(/gi, "abs(").replace(/\*\*/g, "^").replace(/\b[A-Za-z_]\w*\b/g, w => name(w))}`);
      else if ((m = /^SELECT IF\s*\(?(.+?)\)?$/i.exec(c))) out.push(`keep if ${m[1].replace(/\bNOT MISSING\((\w+)\)/gi, (x, v) => `!missing(${name(v)})`).replace(/\bMISSING\((\w+)\)/gi, (x, v) => `missing(${name(v)})`).replace(/\s=\s/g, " == ").replace(/\bAND\b/gi, "&").replace(/\bOR\b/gi, "|").replace(/\bNE\b|~=/gi, "!=").replace(/\bGE\b/gi, ">=").replace(/\bLE\b/gi, "<=").replace(/\bGT\b/gi, ">").replace(/\bLT\b/gi, "<")}`);
      else if ((m = /^SORT CASES\s+BY\s+(.+)$/i.exec(c))) out.push(`sort ${names(m[1].replace(/\([AD]\)/gi, "")).join(" ")}`);
      else if ((m = /^GRAPH\s+\/SCATTERPLOT(?:\(BIVAR\))?\s*=\s*(\S+)\s+WITH\s+(\S+)/i.exec(c))) out.push(`twoway (scatter ${name(m[2])} ${name(m[1])}) (lfit ${name(m[2])} ${name(m[1])})`);
      else if ((m = /^GRAPH\s+\/HISTOGRAM(?:\(NORMAL\))?\s*=\s*(\S+)/i.exec(c))) out.push(`histogram ${name(m[1])}`);
      else if ((m = /^GRAPH\s+\/BAR(?:\(SIMPLE\))?\s*=\s*(?:MEAN|SUM|COUNT)\((\S+?)\)\s+BY\s+(\S+)/i.exec(c))) out.push(`graph bar (${/SUM/i.test(c) ? "sum" : "mean"}) ${name(m[1])}, over(${name(m[2])})`);
      else if (/^(EXECUTE|DATASET|GET|SAVE|OUTPUT|SET|TITLE|NEW FILE)\b/i.test(u)) continue;
      else skipped.push(c);
    }
    return { stata: out.join("\n"), skipped };
  }

  /* reading the output: what a fitted model says, in words, and what to run next */
  function explain(r, outText, mode, t) {
    const out = String(outText || ""), tips = [], lines = [];
    if (r && r.kind === "reg") {
      const n = /Number of obs\s*=\s*([\d,]+)/i.exec(out) || /(\d+)\s+observations? (?:used|deleted)/i.exec(out), r2 = /R-squared\s*=\s*([\d.]+)/i.exec(out) || /Multiple R-squared:\s*([\d.]+)/i.exec(out) || /R-squared:\s*([\d.]+)/i.exec(out), pr2 = /Pseudo R2\s*=\s*([\d.]+)/i.exec(out);
      if (n || r2 || pr2) lines.push(`The model uses ${n ? n[1] + " rows" : "the complete rows"}${r2 ? ` and explains ${(+r2[1] * 100).toFixed(1)}% of the variation in ${r.y.name}` : pr2 ? ` (pseudo R² ${pr2[1]})` : ""}.`);
      for (const x of r.xs) {
        const re = new RegExp("^\\s*" + x.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\|?\\s+(-?[\\d.]+(?:e-?\\d+)?)\\s+([\\d.]+(?:e-?\\d+)?)\\s+(-?[\\d.]+)\\s+([\\d.]+(?:e-?\\d+)?)", "mi"), m = re.exec(out);
        if (m) { const b = +m[1], p = +m[4], sig = p < 0.05;
          lines.push(`**${x.name}**: ${r.logit ? `log-odds ${b >= 0 ? "up" : "down"} by ${Math.abs(b).toPrecision(3)}` : `${b >= 0 ? "+" : "−"}${Math.abs(b).toPrecision(3)} in ${r.y.name} per one-unit ${x.p && x.p.unique === 2 ? "difference (1 against 0)" : "increase"}`}${r.controls.length || r.fe.length ? ", holding the other variables fixed" : ""} (p = ${p < 0.001 ? "< 0.001" : p.toFixed(3)}) — ${sig ? "unlikely to be chance alone" : "could well be chance"}.`); }
      }
      if (!r.robust && !r.cluster) tips.push(mode === "stata" ? "Same model with robust standard errors" : "Same model with robust errors");
      const grp = t.cols.find(c => c !== r.y && !r.xs.includes(c) && !r.controls.includes(c) && (c.kind === "cat" || c.kind === "text") && c.p && c.p.unique > 2 && c.p.unique < Math.max(10, t.n / 5));
      if (grp && !r.cluster) tips.push(`Cluster the errors by ${grp.name}`);
      const extra = t.cols.find(c => c !== r.y && !r.xs.includes(c) && !r.controls.includes(c) && !r.fe.includes(c) && c.kind === "num" && c.p && !c.p.idLike && !/\bid\b/.test(norm(c.name)));
      if (extra) tips.push(`Add ${extra.name} as a control`);
      tips.push(`Histogram of ${r.y.name}`);
      lines.push("This shows association in this data; it does not prove cause unless the design does.");
    } else if (r && (r.kind === "ttest" || r.kind === "anova")) {
      const p = /Pr\(\|T\| > \|t\|\)\s*=\s*([\d.]+)/.exec(out) || /Prob > F\s*=?\s*([\d.]+)/.exec(out) || /Prob > F\s+([\d.]+)/.exec(out) || /p-value\s*[=<]\s*([\d.e-]+)/.exec(out);
      if (p) lines.push(`${r.y.name} ${+p[1] < 0.05 ? "differs" : "does not clearly differ"} across ${r.g.name} (p = ${(+p[1]).toFixed(3)}).`);
      tips.push(`Graph of mean ${r.y.name} by ${r.g.name}`, `Regress ${r.y.name} on ${r.g.name}`);
    } else if (r && r.kind === "sum") { const v = (r.vs[0] || t.cols.find(c => c.kind === "num")); if (v) tips.push(`Histogram of ${v.name}`, `Summarize ${v.name} in detail`); }
    else if (r && r.kind === "corr" && r.vs.length >= 2) tips.push(`Scatter ${r.vs[0].name} against ${r.vs[1].name}`, `Regress ${r.vs[0].name} on ${r.vs.slice(1).map(c => c.name).join(" and ")}`);
    else if (r && r.kind === "tab" && r.a) { const y = t.cols.find(c => c.kind === "num" && !c.p.idLike); if (y) tips.push(`Compare ${y.name} across ${r.a.name}`); }
    return { text: lines.join("\n\n"), next: tips.slice(0, 3) };
  }

  /* a request the rules do not cover: the cloud AI writes the code, from the column names and types only */
  async function cloud(text, mode, t, signal) {
    const lang = { stata: "Stata", spss: "SPSS syntax", r: "R (the data frame is `data`)", python: "Python with pandas (the DataFrame is `df`; statsmodels and scipy are available)" }[mode];
    const brief = `Write ${lang} code for the request. Reply with one fenced code block only, using the exact variable names below, no tools, no explanation.\n${t.n} rows. Variables:\n` + t.cols.slice(0, 80).map(c => `${c.name} (${c.kind}${c.p && c.p.unique <= 12 && c.kind !== "num" ? ": " + (c.p.top || []).slice(0, 6).map(x => x[0]).join(", ") : ""}${c.label ? "; " + c.label : ""})`).join("\n");
    const r = await fetch(ENDPOINT, { method: "POST", headers: { "Content-Type": "application/json" }, credentials: "omit", signal: AbortSignal.any([signal, AbortSignal.timeout(75000)]),
      body: JSON.stringify({ mode: "file", file: { kind: "table", name: "Dataset", brief }, messages: [{ role: "user", content: text }], stream: false, options: { deep: false, research: false } }) });
    const j = await r.json().catch(() => ({})); if (!r.ok || !j.ok) throw new Error(j.message || "The AI could not answer just now.");
    const said = (j.content || []).filter(b => b.type === "text").map(b => b.text).join("\n"), m = /```[a-zA-Z]*\n([\s\S]*?)```/.exec(said);
    const code = (m ? m[1] : said).trim(); if (!code || /^(sorry|i can|i cannot)/i.test(code)) throw new Error("The AI did not return code.");
    return code;
  }
  return { isEnglish, parse, write, spssToStata, explain, cloud, col };
})();
