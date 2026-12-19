/* Data AI Studio: the spreadsheet's formula language, Excel-style.

   =SUM(B1:B20), =IF(C1>100,"big","small"), =VLOOKUP(A1,D:E,2,FALSE), =[price]*[units] (a column by name, same row).
   Rows are counted from the first data row (row 1 is the first row under the column names); columns are A, B, C… as shown.
   A formula is parsed once into a tree whose cell references are kept as offsets from the cell it sits in (as Excel's R1C1
   does), so the same tree serves a whole column after Fill down, and the text is written back in A1 form for any cell.

   Formula.parse(text, r, c, names) -> tree (or throws), Formula.text(tree, r, c, rowShift) -> "=…",
   Formula.evaluate(tree, r, c, ctx) where ctx = { get(r, c), rows(), cols(), colIndex(name) }. Errors are Formula.Err values. */
const Formula = (() => {
  class Err { constructor(code, why) { this.code = code; this.why = why || ""; } toString() { return this.code; } }
  const E = { div: new Err("#DIV/0!"), val: new Err("#VALUE!"), ref: new Err("#REF!"), name: new Err("#NAME?"), na: new Err("#N/A"), num: new Err("#NUM!"), circ: new Err("#CIRC!", "This formula refers to itself") };
  const isErr = v => v instanceof Err;

  /* ---------- column letters ---------- */
  const letters = c => { let s = ""; c++; while (c > 0) { const m = (c - 1) % 26; s = String.fromCharCode(65 + m) + s; c = Math.floor((c - 1) / 26); } return s; };
  const colNum = s => { let n = 0; for (const ch of s.toUpperCase()) n = n * 26 + (ch.charCodeAt(0) - 64); return n - 1; };

  /* ---------- tokens ---------- */
  function tokens(src) {
    const out = []; let i = 0;
    const push = (t, v, extra) => out.push(Object.assign({ t, v }, extra || {}));
    while (i < src.length) {
      const ch = src[i];
      if (/\s/.test(ch)) { i++; continue; }
      if (ch === '"') { let s = ""; i++; while (i < src.length) { if (src[i] === '"') { if (src[i + 1] === '"') { s += '"'; i += 2; continue; } break; } s += src[i++]; } if (src[i] !== '"') throw new Error("A piece of text is missing its closing quote."); i++; push("str", s); continue; }
      if (ch === "[") { const j = src.indexOf("]", i); if (j < 0) throw new Error("A column name in [ ] is missing its closing bracket."); push("colname", src.slice(i + 1, j).trim()); i = j + 1; continue; }
      if (ch === "'") { const j = src.indexOf("'", i + 1); if (j < 0) throw new Error("A quoted name is missing its closing quote."); push("colname", src.slice(i + 1, j)); i = j + 1; continue; }
      let m = /^(\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)/.exec(src.slice(i));
      if (m) { push("num", parseFloat(m[1])); i += m[1].length; continue; }
      m = /^(\$?)([A-Za-z]{1,3})(\$?)(\d+)(?![\w(.])/.exec(src.slice(i));
      if (m) { push("cell", null, { cabs: !!m[1], c: colNum(m[2]), rabs: !!m[3], r: parseInt(m[4], 10) - 1 }); i += m[0].length; continue; }
      m = /^(\$?)([A-Za-z]{1,3})\s*:\s*(\$?)([A-Za-z]{1,3})(?![\w(])/.exec(src.slice(i));
      if (m) { push("cols", null, { a: colNum(m[2]), aabs: !!m[1], b: colNum(m[4]), babs: !!m[3] }); i += m[0].length; continue; }
      m = /^[A-Za-z_][A-Za-z0-9_.]*/.exec(src.slice(i));
      if (m) { push("name", m[0]); i += m[0].length; continue; }
      const two = src.slice(i, i + 2);
      if (["<=", ">=", "<>", "!="].includes(two)) { push("op", two === "!=" ? "<>" : two); i += 2; continue; }
      if ("+-*/^&=<>%(),;:".includes(ch)) { push(ch === ";" ? "," : "+-*/^&=<>%".includes(ch) ? "op" : ch, ch === ";" ? "," : ch); i++; continue; }
      throw new Error(`"${ch}" is not understood in a formula.`);
    }
    return out;
  }

  /* ---------- parser: precedence = (lowest) comparison, &, + -, * /, ^, unary, % ---------- */
  function parse(text, r0, c0, colIndex) {
    const src = String(text).replace(/^=/, ""), tk = tokens(src); let p = 0;
    const peek = () => tk[p], next = () => tk[p++], is = (t, v) => tk[p] && tk[p].t === t && (v === undefined || tk[p].v === v);
    const expect = (t, v, what) => { if (!is(t, v)) throw new Error(what); return next(); };
    const ref = t => ({ k: "ref", r: t.rabs ? t.r : t.r - r0, c: t.cabs ? t.c : t.c - c0, rabs: t.rabs, cabs: t.cabs });
    function cmp() { let a = cat(); while (is("op") && ["=", "<>", "<", ">", "<=", ">="].includes(peek().v)) { const op = next().v; a = { k: "bin", op, a, b: cat() }; } return a; }
    function cat() { let a = add(); while (is("op", "&")) { next(); a = { k: "bin", op: "&", a, b: add() }; } return a; }
    function add() { let a = mul(); while (is("op", "+") || is("op", "-")) { const op = next().v; a = { k: "bin", op, a, b: mul() }; } return a; }
    function mul() { let a = pow(); while (is("op", "*") || is("op", "/")) { const op = next().v; a = { k: "bin", op, a, b: pow() }; } return a; }
    function pow() { let a = unary(); while (is("op", "^")) { next(); a = { k: "bin", op: "^", a, b: unary() }; } return a; }
    function unary() { if (is("op", "-")) { next(); return { k: "neg", a: unary() }; } if (is("op", "+")) { next(); return unary(); } let a = atom(); while (is("op", "%")) { next(); a = { k: "pct", a }; } return a; }
    function atom() {
      const t = next(); if (!t) throw new Error("The formula ends too early.");
      if (t.t === "num") return { k: "num", v: t.v };
      if (t.t === "str") return { k: "str", v: t.v };
      if (t.t === "(") { const e = cmp(); expect(")", undefined, "A bracket is not closed."); return e; }
      if (t.t === "colname") {
        const c = colIndex ? colIndex(t.v) : -1; if (c < 0) throw new Error(`There is no column called "${t.v}".`);
        return { k: "ref", r: 0, c: c - c0, rabs: false, cabs: false };
      }
      if (t.t === "cols") return { k: "range", a: { r: 0, rabs: true, c: t.aabs ? t.a : t.a - c0, cabs: t.aabs }, b: { r: Infinity, rabs: true, c: t.babs ? t.b : t.b - c0, cabs: t.babs }, whole: true };
      if (t.t === "cell") {
        const a = ref(t);
        if (is(":")) { next(); const u = next(); if (!u || u.t !== "cell") throw new Error("A range needs two cells, like A1:B10."); return { k: "range", a, b: ref(u) }; }
        return a;
      }
      if (t.t === "name") {
        const up = t.v.toUpperCase();
        if (is("(")) {
          next(); const args = [];
          if (!is(")")) { do { if (is(",") || is(")")) args.push({ k: "blank" }); else args.push(cmp()); } while (is(",") && next()); }
          expect(")", undefined, `${up}( is missing its closing bracket.`);
          if (!FN[up]) throw new Error(`${up} is not a function this sheet knows.`);
          return { k: "fn", name: up, args };
        }
        if (up === "TRUE" || up === "FALSE") return { k: "bool", v: up === "TRUE" };
        const c = colIndex ? colIndex(t.v) : -1;                       // a bare column name, same row
        if (c >= 0) return { k: "ref", r: 0, c: c - c0, rabs: false, cabs: false };
        throw new Error(`"${t.v}" is not a function, cell or column name.`);
      }
      throw new Error(`"${t.v}" is in the wrong place.`);
    }
    const tree = cmp(); if (p < tk.length) throw new Error(`"${tk[p].v ?? tk[p].t}" is in the wrong place.`);
    return tree;
  }

  /* ---------- back to text, for a given cell ---------- */
  function text(n, r0, c0, rowShift = 0) {
    const cell = x => `${x.cabs ? "$" : ""}${letters(x.cabs ? x.c : x.c + c0)}${x.rabs ? "$" : ""}${(x.rabs ? x.r : x.r + r0) + 1 + rowShift}`;
    const go = n => {
      switch (n.k) {
        case "num": return String(n.v);
        case "str": return '"' + n.v.replace(/"/g, '""') + '"';
        case "bool": return n.v ? "TRUE" : "FALSE";
        case "blank": return "";
        case "ref": return cell(n);
        case "range": return n.whole ? `${n.a.cabs ? "$" : ""}${letters(n.a.cabs ? n.a.c : n.a.c + c0)}:${n.b.cabs ? "$" : ""}${letters(n.b.cabs ? n.b.c : n.b.c + c0)}` : `${cell(n.a)}:${cell(n.b)}`;
        case "neg": return "-" + go(n.a);
        case "pct": return go(n.a) + "%";
        case "fn": return `${n.name}(${n.args.map(go).join(",")})`;
        case "bin": { const w = x => (x.k === "bin" && PREC[x.op] < PREC[n.op] ? `(${go(x)})` : go(x)); return w(n.a) + n.op + (n.b.k === "bin" && PREC[n.b.op] <= PREC[n.op] ? `(${go(n.b)})` : go(n.b)); }
      }
      return "";
    };
    return "=" + go(n);
  }
  const PREC = { "=": 1, "<>": 1, "<": 1, ">": 1, "<=": 1, ">=": 1, "&": 2, "+": 3, "-": 3, "*": 4, "/": 4, "^": 5 };
  const key = n => JSON.stringify(n);                                    // the same tree for every cell of a filled column
  const refsRow = (n, out = []) => { if (!n || typeof n !== "object") return out; if (n.k === "ref") out.push(n); for (const v of Object.values(n)) if (v && typeof v === "object") refsRow(v, out); return out; };

  /* ---------- values ---------- */
  const DATE = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$/;
  const EPOCH = Date.UTC(1899, 11, 30), DAY = 86400000;
  const toSerial = s => { const m = DATE.exec(String(s).trim()); if (!m) return NaN; return (Date.UTC(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0)) - EPOCH) / DAY; };
  const fromSerial = n => { const d = new Date(EPOCH + Math.round(n * DAY)); return d.toISOString().slice(0, 10); };
  function num(v) {
    if (isErr(v)) return v;
    if (v === null || v === undefined || v === "") return 0;
    if (typeof v === "number") return v;
    if (typeof v === "boolean") return v ? 1 : 0;
    const s = String(v).trim().replace(/,/g, "");
    if (/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?%$/i.test(s)) return parseFloat(s) / 100;
    if (/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(s)) return parseFloat(s);
    const d = toSerial(s); if (!isNaN(d)) return d;
    return E.val;
  }
  const str = v => (v === null || v === undefined ? "" : typeof v === "boolean" ? (v ? "TRUE" : "FALSE") : typeof v === "number" ? fmt(v) : String(v));
  const fmt = v => (Number.isInteger(v) ? String(v) : Math.abs(v) >= 1e15 || (Math.abs(v) < 1e-6 && v !== 0) ? v.toExponential(6).replace(/\.?0+e/, "e") : String(+v.toPrecision(12)));
  const bool = v => (isErr(v) ? v : typeof v === "boolean" ? v : typeof v === "number" ? v !== 0 : typeof v === "string" ? (/^true$/i.test(v) ? true : /^false$/i.test(v) ? false : E.val) : false);
  const blank = v => v === null || v === undefined || v === "";

  /* a range or a value -> a flat list of cell values (ranges stay lazy until a function asks) */
  class Range { constructor(r1, c1, r2, c2, ctx) { this.r1 = r1; this.c1 = c1; this.r2 = r2; this.c2 = c2; this.ctx = ctx; }
    get h() { return this.r2 - this.r1 + 1; } get w() { return this.c2 - this.c1 + 1; }
    at(i, j) { return this.ctx.get(this.r1 + i, this.c1 + j); }
    *each() { for (let r = this.r1; r <= this.r2; r++) for (let c = this.c1; c <= this.c2; c++) yield this.ctx.get(r, c); } }
  const flat = args => { const out = []; for (const a of args) { if (a instanceof Range) for (const v of a.each()) out.push({ v, ref: true }); else out.push({ v: a, ref: false }); } return out; };
  /* numbers for SUM and friends: numbers in ranges (text and blanks skipped), any value typed straight in */
  function nums(args) { const out = []; for (const x of flat(args)) { if (isErr(x.v)) return x.v; if (x.ref) { if (typeof x.v === "number" && isFinite(x.v)) out.push(x.v); } else { if (blank(x.v)) continue; const n = num(x.v); if (isErr(n)) return n; out.push(n); } } return out; }
  const scalar = v => (v instanceof Range ? (v.h === 1 && v.w === 1 ? v.at(0, 0) : E.val) : v);

  /* criteria as in COUNTIF: 5, ">5", "<>East", "East", "a*" */
  function crit(c) {
    if (typeof c === "number") return v => typeof v === "number" ? v === c : num(v) === c;
    const s = str(c), m = /^(<=|>=|<>|=|<|>)?(.*)$/s.exec(s), op = m[1] || "=", rhs = m[2], n = num(rhs), isN = rhs !== "" && !isErr(n);
    const wild = op === "=" || op === "<>" ? (/[*?]/.test(rhs) ? new RegExp("^" + rhs.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".") + "$", "i") : null) : null;
    return v => {
      if (isErr(v)) return false;
      if (op === "=" || op === "<>") {
        let hit; if (rhs === "") hit = blank(v); else if (wild) hit = wild.test(str(v)); else if (isN && !blank(v) && !isErr(num(v))) hit = num(v) === n; else hit = str(v).toLowerCase() === rhs.toLowerCase();
        return op === "=" ? hit : !hit;
      }
      if (blank(v)) return false;
      const a = isN ? num(v) : str(v).toLowerCase(), b = isN ? n : rhs.toLowerCase(); if (isErr(a)) return false;
      return op === "<" ? a < b : op === ">" ? a > b : op === "<=" ? a <= b : a >= b;
    };
  }
  const ifs = (rangeArgs, k) => { const sets = []; for (let i = 0; i < rangeArgs.length; i += 2) sets.push([rangeArgs[i], crit(scalar(rangeArgs[i + 1]))]); return sets; };
  function maskIfs(sets) {
    const first = sets[0][0]; if (!(first instanceof Range)) return E.val;
    const h = first.h, w = first.w, keep = [];
    for (let i = 0; i < h; i++) for (let j = 0; j < w; j++) { let ok = true; for (const [rg, f] of sets) { if (!(rg instanceof Range) || rg.h !== h || rg.w !== w) return E.val; if (!f(rg.at(i, j))) { ok = false; break; } } keep.push(ok); }
    return keep;
  }
  const pick = (range, mask) => { const out = []; let k = 0; for (let i = 0; i < range.h; i++) for (let j = 0; j < range.w; j++, k++) if (mask[k]) { const v = range.at(i, j); if (typeof v === "number") out.push(v); } return out; };
  const mean = a => a.reduce((s, x) => s + x, 0) / a.length;
  const variance = (a, pop) => { if (a.length < (pop ? 1 : 2)) return E.div; const m = mean(a); return a.reduce((s, x) => s + (x - m) ** 2, 0) / (a.length - (pop ? 0 : 1)); };
  const sorted = a => Float64Array.from(a).sort();
  const quant = (a, p) => { if (!a.length) return E.num; const s = sorted(a), h = (s.length - 1) * p, lo = Math.floor(h); return s[lo] + (h - lo) * ((s[Math.min(lo + 1, s.length - 1)]) - s[lo]); };
  const roundTo = (x, d, mode) => { const f = 10 ** d, y = x * f; const r = mode === "up" ? Math.sign(y) * Math.ceil(Math.abs(y) - 1e-9) : mode === "down" ? Math.trunc(y) : Math.sign(y) * Math.round(Math.abs(y) + 1e-9); return r / f; };
  const lookupEq = (a, b) => (typeof a === "number" || typeof b === "number" ? num(a) === num(b) : str(a).toLowerCase() === str(b).toLowerCase());
  function approxIndex(list, x) { let best = -1; for (let i = 0; i < list.length; i++) { const v = list[i]; if (blank(v)) continue; const less = typeof x === "number" ? num(v) <= x : str(v).toLowerCase() <= str(x).toLowerCase(); if (less) best = i; else break; } return best; }

  /* every function gets its arguments evaluated (ranges as Range), except the lazy ones */
  const LAZY = new Set(["IF", "IFERROR", "IFNA", "IFS", "AND", "OR", "CHOOSE", "SWITCH"]);
  const need = (n, a, b = n) => args => (args.length < n || args.length > b ? new Err("#VALUE!", `takes ${n === b ? n : `${n} to ${b}`} values`) : null);
  const N1 = f => args => { const x = num(scalar(args[0])); return isErr(x) ? x : f(x); };
  const S1 = f => args => { const x = scalar(args[0]); return isErr(x) ? x : f(str(x)); };
  const FN = {
    SUM: a => { const x = nums(a); return isErr(x) ? x : x.reduce((s, v) => s + v, 0); },
    AVERAGE: a => { const x = nums(a); return isErr(x) ? x : x.length ? mean(x) : E.div; },
    MIN: a => { const x = nums(a); return isErr(x) ? x : x.length ? Math.min(...x) : 0; },
    MAX: a => { const x = nums(a); return isErr(x) ? x : x.length ? Math.max(...x) : 0; },
    COUNT: a => flat(a).filter(x => (x.ref ? typeof x.v === "number" : !isErr(num(x.v)) && !blank(x.v))).length,
    COUNTA: a => flat(a).filter(x => !blank(x.v)).length,
    COUNTBLANK: a => flat(a).filter(x => blank(x.v)).length,
    PRODUCT: a => { const x = nums(a); return isErr(x) ? x : x.reduce((s, v) => s * v, 1); },
    MEDIAN: a => { const x = nums(a); return isErr(x) ? x : quant(x, 0.5); },
    MODE: a => { const x = nums(a); if (isErr(x)) return x; const m = new Map(); let best = E.na, bn = 1; for (const v of x) { const k = (m.get(v) || 0) + 1; m.set(v, k); if (k > bn) { bn = k; best = v; } } return best; },
    STDEV: a => { const x = nums(a); if (isErr(x)) return x; const v = variance(x); return isErr(v) ? v : Math.sqrt(v); },
    "STDEV.S": a => FN.STDEV(a), "STDEV.P": a => { const x = nums(a); if (isErr(x)) return x; const v = variance(x, true); return isErr(v) ? v : Math.sqrt(v); }, STDEVP: a => FN["STDEV.P"](a),
    VAR: a => { const x = nums(a); return isErr(x) ? x : variance(x); }, "VAR.S": a => FN.VAR(a), "VAR.P": a => { const x = nums(a); return isErr(x) ? x : variance(x, true); }, VARP: a => FN["VAR.P"](a),
    PERCENTILE: a => { const x = nums([a[0]]), p = num(scalar(a[1])); if (isErr(x)) return x; if (isErr(p) || p < 0 || p > 1) return E.num; return quant(x, p); },
    "PERCENTILE.INC": a => FN.PERCENTILE(a),
    QUARTILE: a => { const x = nums([a[0]]), q = num(scalar(a[1])); if (isErr(x)) return x; if (isErr(q) || q < 0 || q > 4) return E.num; return quant(x, Math.floor(q) / 4); },
    LARGE: a => { const x = nums([a[0]]), k = num(scalar(a[1])); if (isErr(x)) return x; const s = sorted(x); return k >= 1 && k <= s.length ? s[s.length - Math.floor(k)] : E.num; },
    SMALL: a => { const x = nums([a[0]]), k = num(scalar(a[1])); if (isErr(x)) return x; const s = sorted(x); return k >= 1 && k <= s.length ? s[Math.floor(k) - 1] : E.num; },
    RANK: a => { const v = num(scalar(a[0])), x = nums([a[1]]), asc = a[2] !== undefined && num(scalar(a[2])) !== 0; if (isErr(v)) return v; if (isErr(x)) return x; if (!x.includes(v)) return E.na; return 1 + x.filter(y => (asc ? y < v : y > v)).length; },
    "RANK.EQ": a => FN.RANK(a),
    CORREL: a => { const [p, q] = a; if (!(p instanceof Range && q instanceof Range) || p.h * p.w !== q.h * q.w) return E.na; const X = [], Y = []; const pv = [...p.each()], qv = [...q.each()]; for (let i = 0; i < pv.length; i++) if (typeof pv[i] === "number" && typeof qv[i] === "number") { X.push(pv[i]); Y.push(qv[i]); } if (X.length < 2) return E.div; const mx = mean(X), my = mean(Y); let sxy = 0, sx = 0, sy = 0; for (let i = 0; i < X.length; i++) { sxy += (X[i] - mx) * (Y[i] - my); sx += (X[i] - mx) ** 2; sy += (Y[i] - my) ** 2; } return sx && sy ? sxy / Math.sqrt(sx * sy) : E.div; },
    SUMPRODUCT: a => { if (!a.every(x => x instanceof Range)) return E.val; const n = a[0].h * a[0].w; if (a.some(x => x.h * x.w !== n)) return E.val; const L = a.map(x => [...x.each()]); let s = 0; for (let i = 0; i < n; i++) { let p = 1; for (const l of L) { const v = l[i]; if (isErr(v)) return v; p *= typeof v === "number" ? v : 0; } s += p; } return s; },
    COUNTIF: a => { if (!(a[0] instanceof Range)) return E.val; const f = crit(scalar(a[1])); let n = 0; for (const v of a[0].each()) if (f(v)) n++; return n; },
    COUNTIFS: a => { const m = maskIfs(ifs(a)); return isErr(m) ? m : m.filter(Boolean).length; },
    SUMIF: a => { if (!(a[0] instanceof Range)) return E.val; const f = crit(scalar(a[1])), s = a[2] instanceof Range ? a[2] : a[0]; let t = 0; for (let i = 0; i < a[0].h; i++) for (let j = 0; j < a[0].w; j++) if (f(a[0].at(i, j))) { const v = s.at(i, j); if (typeof v === "number") t += v; } return t; },
    SUMIFS: a => { if (!(a[0] instanceof Range)) return E.val; const m = maskIfs(ifs(a.slice(1))); return isErr(m) ? m : pick(a[0], m).reduce((s, v) => s + v, 0); },
    AVERAGEIF: a => { if (!(a[0] instanceof Range)) return E.val; const f = crit(scalar(a[1])), s = a[2] instanceof Range ? a[2] : a[0], vals = []; for (let i = 0; i < a[0].h; i++) for (let j = 0; j < a[0].w; j++) if (f(a[0].at(i, j))) { const v = s.at(i, j); if (typeof v === "number") vals.push(v); } return vals.length ? mean(vals) : E.div; },
    AVERAGEIFS: a => { const m = maskIfs(ifs(a.slice(1))); if (isErr(m)) return m; const v = pick(a[0], m); return v.length ? mean(v) : E.div; },
    MAXIFS: a => { const m = maskIfs(ifs(a.slice(1))); if (isErr(m)) return m; const v = pick(a[0], m); return v.length ? Math.max(...v) : 0; },
    MINIFS: a => { const m = maskIfs(ifs(a.slice(1))); if (isErr(m)) return m; const v = pick(a[0], m); return v.length ? Math.min(...v) : 0; },
    ROUND: a => { const x = num(scalar(a[0])), d = a[1] === undefined ? 0 : num(scalar(a[1])); return isErr(x) ? x : isErr(d) ? d : roundTo(x, Math.trunc(d)); },
    ROUNDUP: a => { const x = num(scalar(a[0])), d = a[1] === undefined ? 0 : num(scalar(a[1])); return isErr(x) ? x : roundTo(x, Math.trunc(d), "up"); },
    ROUNDDOWN: a => { const x = num(scalar(a[0])), d = a[1] === undefined ? 0 : num(scalar(a[1])); return isErr(x) ? x : roundTo(x, Math.trunc(d), "down"); },
    INT: N1(Math.floor), ABS: N1(Math.abs), SIGN: N1(Math.sign), EXP: N1(Math.exp),
    SQRT: N1(x => (x < 0 ? E.num : Math.sqrt(x))), LN: N1(x => (x <= 0 ? E.num : Math.log(x))), LOG10: N1(x => (x <= 0 ? E.num : Math.log10(x))),
    LOG: a => { const x = num(scalar(a[0])), b = a[1] === undefined ? 10 : num(scalar(a[1])); if (isErr(x)) return x; if (isErr(b)) return b; return x <= 0 || b <= 0 || b === 1 ? E.num : Math.log(x) / Math.log(b); },
    POWER: a => { const x = num(scalar(a[0])), y = num(scalar(a[1])); return isErr(x) ? x : isErr(y) ? y : x ** y; },
    MOD: a => { const x = num(scalar(a[0])), y = num(scalar(a[1])); if (isErr(x)) return x; if (isErr(y)) return y; return y === 0 ? E.div : x - y * Math.floor(x / y); },
    CEILING: a => { const x = num(scalar(a[0])), s = a[1] === undefined ? 1 : num(scalar(a[1])); return isErr(x) ? x : s === 0 ? 0 : Math.ceil(x / s - 1e-12) * s; },
    FLOOR: a => { const x = num(scalar(a[0])), s = a[1] === undefined ? 1 : num(scalar(a[1])); return isErr(x) ? x : s === 0 ? E.div : Math.floor(x / s + 1e-12) * s; },
    PI: () => Math.PI, RAND: () => Math.random(),
    RANDBETWEEN: a => { const lo = Math.ceil(num(scalar(a[0]))), hi = Math.floor(num(scalar(a[1]))); return lo + Math.floor(Math.random() * (hi - lo + 1)); },
    NOT: a => { const b = bool(scalar(a[0])); return isErr(b) ? b : !b; },
    XOR: a => { let n = 0; for (const x of flat(a)) { if (blank(x.v)) continue; const b = bool(x.v); if (isErr(b)) return b; if (b) n++; } return n % 2 === 1; },
    ISBLANK: a => blank(scalar(a[0])), ISNUMBER: a => typeof scalar(a[0]) === "number", ISTEXT: a => typeof scalar(a[0]) === "string" && scalar(a[0]) !== "",
    ISERROR: a => isErr(scalar(a[0])), ISERR: a => isErr(scalar(a[0])) && scalar(a[0]).code !== "#N/A", ISNA: a => isErr(scalar(a[0])) && scalar(a[0]).code === "#N/A",
    NA: () => E.na,
    VLOOKUP: a => {
      const x = scalar(a[0]), t = a[1], col = num(scalar(a[2])), exact = a[3] !== undefined && !bool(scalar(a[3]));
      if (isErr(x)) return x; if (!(t instanceof Range)) return E.val; if (isErr(col) || col < 1 || col > t.w) return E.ref;
      const keys = []; for (let i = 0; i < t.h; i++) keys.push(t.at(i, 0));
      let i = exact || a[3] === undefined ? keys.findIndex(k => lookupEq(k, x)) : approxIndex(keys, x);
      if (i < 0 && a[3] === undefined) i = approxIndex(keys, x);
      return i < 0 ? E.na : t.at(i, col - 1);
    },
    HLOOKUP: a => {
      const x = scalar(a[0]), t = a[1], row = num(scalar(a[2])), exact = a[3] !== undefined && !bool(scalar(a[3]));
      if (!(t instanceof Range)) return E.val; if (isErr(row) || row < 1 || row > t.h) return E.ref;
      const keys = []; for (let j = 0; j < t.w; j++) keys.push(t.at(0, j));
      const j = exact ? keys.findIndex(k => lookupEq(k, x)) : approxIndex(keys, x); return j < 0 ? E.na : t.at(row - 1, j);
    },
    XLOOKUP: a => {
      const x = scalar(a[0]), look = a[1], ret = a[2]; if (!(look instanceof Range) || !(ret instanceof Range)) return E.val;
      const vals = [...look.each()], i = vals.findIndex(k => lookupEq(k, x));
      if (i < 0) return a[3] !== undefined ? scalar(a[3]) : E.na;
      return look.w === 1 ? (ret.w === 1 ? ret.at(i, 0) : ret.at(i, 0)) : ret.at(0, i);
    },
    MATCH: a => {
      const x = scalar(a[0]), look = a[1], type = a[2] === undefined ? 1 : num(scalar(a[2])); if (!(look instanceof Range)) return E.na;
      const vals = [...look.each()]; let i;
      if (type === 0) { const f = typeof x === "string" && /[*?]/.test(x) ? crit(x) : v => lookupEq(v, x); i = vals.findIndex(f); }
      else if (type > 0) i = approxIndex(vals, x);
      else { i = -1; for (let k = 0; k < vals.length; k++) if (num(vals[k]) >= num(x)) i = k; else break; }
      return i < 0 ? E.na : i + 1;
    },
    INDEX: a => { const t = a[0]; if (!(t instanceof Range)) return scalar(t); let r = num(scalar(a[1] ?? 1)), c = a[2] === undefined ? 1 : num(scalar(a[2])); if (t.h === 1 && a[2] === undefined) { c = r; r = 1; } if (r < 1 || c < 1 || r > t.h || c > t.w) return E.ref; return t.at(r - 1, c - 1); },
    CHOOSE_: null,
    ROW: (a, ctx, r) => (a[0] instanceof Range ? a[0].r1 + 1 : a[0] && a[0].__row !== undefined ? a[0].__row + 1 : r + 1),
    COLUMN: (a, ctx, r, c) => (a[0] instanceof Range ? a[0].c1 + 1 : c + 1),
    ROWS: a => (a[0] instanceof Range ? a[0].h : 1), COLUMNS: a => (a[0] instanceof Range ? a[0].w : 1),
    CONCAT: a => flat(a).map(x => str(x.v)).join(""), CONCATENATE: a => flat(a).map(x => str(x.v)).join(""),
    TEXTJOIN: a => { const sep = str(scalar(a[0])), skip = bool(scalar(a[1])); return flat(a.slice(2)).map(x => x.v).filter(v => !(skip && blank(v))).map(str).join(sep); },
    LEFT: a => { const s = str(scalar(a[0])), n = a[1] === undefined ? 1 : num(scalar(a[1])); return s.slice(0, Math.max(0, n)); },
    RIGHT: a => { const s = str(scalar(a[0])), n = a[1] === undefined ? 1 : num(scalar(a[1])); return n <= 0 ? "" : s.slice(-n); },
    MID: a => { const s = str(scalar(a[0])), st = num(scalar(a[1])), n = num(scalar(a[2])); return st < 1 || n < 0 ? E.val : s.substr(st - 1, n); },
    LEN: S1(s => s.length), UPPER: S1(s => s.toUpperCase()), LOWER: S1(s => s.toLowerCase()), TRIM: S1(s => s.trim().replace(/\s+/g, " ")),
    PROPER: S1(s => s.toLowerCase().replace(/(^|[^a-z])([a-z])/g, (m, p, l) => p + l.toUpperCase())),
    SUBSTITUTE: a => { const s = str(scalar(a[0])), o = str(scalar(a[1])), n = str(scalar(a[2])); if (!o) return s; if (a[3] === undefined) return s.split(o).join(n); let k = num(scalar(a[3])), i = -1; while (k-- > 0) { i = s.indexOf(o, i + 1); if (i < 0) return s; } return s.slice(0, i) + n + s.slice(i + o.length); },
    REPLACE: a => { const s = str(scalar(a[0])), st = num(scalar(a[1])), n = num(scalar(a[2])); return s.slice(0, st - 1) + str(scalar(a[3])) + s.slice(st - 1 + n); },
    FIND: a => { const i = str(scalar(a[1])).indexOf(str(scalar(a[0])), (a[2] === undefined ? 1 : num(scalar(a[2]))) - 1); return i < 0 ? E.val : i + 1; },
    SEARCH: a => { const i = str(scalar(a[1])).toLowerCase().indexOf(str(scalar(a[0])).toLowerCase(), (a[2] === undefined ? 1 : num(scalar(a[2]))) - 1); return i < 0 ? E.val : i + 1; },
    REPT: a => str(scalar(a[0])).repeat(Math.max(0, Math.min(10000, num(scalar(a[1]))))),
    EXACT: a => str(scalar(a[0])) === str(scalar(a[1])),
    VALUE: a => num(scalar(a[0])),
    TEXT: a => { const v = scalar(a[0]), f = str(scalar(a[1])); const x = num(v); if (isErr(x)) return str(v);
      if (/[yd]/i.test(f) && /m/i.test(f)) { const d = fromSerial(typeof v === "number" ? v : x); const [Y, M, D] = d.split("-"); return f.replace(/yyyy/i, Y).replace(/yy/i, Y.slice(2)).replace(/mm/i, M).replace(/dd/i, D); }
      if (/%$/.test(f)) { const dec = (/\.(0+)/.exec(f) || [, ""])[1].length; return (x * 100).toFixed(dec) + "%"; }
      const dec = (/\.(0+)/.exec(f) || [, ""])[1].length; const s = x.toFixed(dec); return /,/.test(f) ? Number(s).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) : s; },
    DATE: a => { const y = num(scalar(a[0])), m = num(scalar(a[1])), d = num(scalar(a[2])); return (Date.UTC(y, m - 1, d) - EPOCH) / DAY; },
    YEAR: a => { const x = num(scalar(a[0])); return isErr(x) ? x : +fromSerial(x).slice(0, 4); },
    MONTH: a => { const x = num(scalar(a[0])); return isErr(x) ? x : +fromSerial(x).slice(5, 7); },
    DAY: a => { const x = num(scalar(a[0])); return isErr(x) ? x : +fromSerial(x).slice(8, 10); },
    WEEKDAY: a => { const x = num(scalar(a[0])); return isErr(x) ? x : new Date(EPOCH + Math.round(x * DAY)).getUTCDay() + 1; },
    TODAY: () => Math.floor((Date.now() - new Date().getTimezoneOffset() * 60000 - EPOCH) / DAY),
    NOW: () => (Date.now() - new Date().getTimezoneOffset() * 60000 - EPOCH) / DAY,
    DAYS: a => { const e = num(scalar(a[0])), s = num(scalar(a[1])); return isErr(e) ? e : isErr(s) ? s : Math.round(e - s); },
    DATEDIF: a => { const s = num(scalar(a[0])), e = num(scalar(a[1])), u = str(scalar(a[2])).toUpperCase(); if (isErr(s) || isErr(e) || e < s) return E.num; if (u === "D") return Math.floor(e - s); const [y1, m1, d1] = fromSerial(s).split("-").map(Number), [y2, m2, d2] = fromSerial(e).split("-").map(Number); const months = (y2 - y1) * 12 + (m2 - m1) - (d2 < d1 ? 1 : 0); return u === "M" ? months : u === "Y" ? Math.floor(months / 12) : E.num; },
    EDATE: a => { const s = num(scalar(a[0])), m = num(scalar(a[1])); const [y, mo, d] = fromSerial(s).split("-").map(Number); return (Date.UTC(y, mo - 1 + m, d) - EPOCH) / DAY; },
  };
  delete FN.CHOOSE_;
  for (const k of ["IF", "IFERROR", "IFNA", "IFS", "AND", "OR", "CHOOSE", "SWITCH"]) FN[k] = true;    // lazy: handled in evaluate
  const NAMES = Object.keys(FN).sort();

  /* ---------- evaluation ---------- */
  function evaluate(n, r, c, ctx) {
    const cellOf = x => [x.rabs ? x.r : x.r + r, x.cabs ? x.c : x.c + c];
    const val = x => { const v = go(x); return v instanceof Range ? scalar(v) : v; };
    const ARITH = { "+": (a, b) => a + b, "-": (a, b) => a - b, "*": (a, b) => a * b, "/": (a, b) => (b === 0 ? E.div : a / b), "^": (a, b) => { const v = a ** b; return isNaN(v) ? E.num : v; } };
    function go(n) {
      switch (n.k) {
        case "num": case "str": case "bool": return n.v;
        case "blank": return null;
        case "ref": { const [rr, cc] = cellOf(n); if (rr < 0 || cc < 0 || cc >= ctx.cols() || rr >= ctx.rows()) return E.ref; return ctx.get(rr, cc); }
        case "range": {
          let [r1, c1] = n.whole ? [0, n.a.cabs ? n.a.c : n.a.c + c] : cellOf(n.a), [r2, c2] = n.whole ? [ctx.rows() - 1, n.b.cabs ? n.b.c : n.b.c + c] : cellOf(n.b);
          if (r1 > r2) [r1, r2] = [r2, r1]; if (c1 > c2) [c1, c2] = [c2, c1];
          if (r1 < 0 || c1 < 0 || c2 >= ctx.cols()) return E.ref; r2 = Math.min(r2, ctx.rows() - 1);
          return new Range(r1, c1, r2, c2, ctx);
        }
        case "neg": { const v = num(val(n.a)); return isErr(v) ? v : -v; }
        case "pct": { const v = num(val(n.a)); return isErr(v) ? v : v / 100; }
        case "bin": {
          const a = val(n.a), b = val(n.b);
          if (isErr(a)) return a; if (isErr(b)) return b;
          if (n.op === "&") return str(a) + str(b);
          if (ARITH[n.op]) { const x = num(a), y = num(b); if (isErr(x)) return x; if (isErr(y)) return y; return ARITH[n.op](x, y); }
          let cmp;
          if ((typeof a === "number" || blank(a)) && (typeof b === "number" || blank(b))) cmp = num(a) - num(b);
          else if (typeof a === "boolean" || typeof b === "boolean") cmp = (a === true) - (b === true);
          else if (typeof a === "number" || typeof b === "number") { const x = num(a), y = num(b); cmp = !isErr(x) && !isErr(y) ? x - y : typeof a === "number" ? -1 : 1; }
          else { const x = str(a).toLowerCase(), y = str(b).toLowerCase(); cmp = x < y ? -1 : x > y ? 1 : 0; }
          return { "=": cmp === 0, "<>": cmp !== 0, "<": cmp < 0, ">": cmp > 0, "<=": cmp <= 0, ">=": cmp >= 0 }[n.op];
        }
        case "fn": {
          const A = n.args;
          switch (n.name) {
            case "IF": { const t = bool(val(A[0])); if (isErr(t)) return t; return t ? (A[1] ? val(A[1]) : true) : A[2] ? val(A[2]) : false; }
            case "IFERROR": { const v = val(A[0]); return isErr(v) ? val(A[1]) : v; }
            case "IFNA": { const v = val(A[0]); return isErr(v) && v.code === "#N/A" ? val(A[1]) : v; }
            case "IFS": { for (let i = 0; i + 1 < A.length; i += 2) { const t = bool(val(A[i])); if (isErr(t)) return t; if (t) return val(A[i + 1]); } return E.na; }
            case "SWITCH": { const x = val(A[0]); for (let i = 1; i + 1 < A.length; i += 2) if (lookupEq(val(A[i]), x)) return val(A[i + 1]); return A.length % 2 === 0 ? val(A[A.length - 1]) : E.na; }
            case "CHOOSE": { const k = num(val(A[0])); return k >= 1 && k < A.length ? val(A[Math.floor(k)]) : E.val; }
            case "AND": case "OR": { let any = false, all = true, seen = false; for (const x of flat(A.map(go))) { if (blank(x.v)) continue; const b = bool(x.v); if (isErr(b)) { if (x.ref) continue; return b; } seen = true; any = any || b; all = all && b; } return seen ? (n.name === "AND" ? all : any) : E.val; }
          }
          const args = A.map(go); for (const v of args) if (isErr(v) && !["ISERROR", "ISERR", "ISNA", "ISBLANK", "ISNUMBER", "ISTEXT", "COUNTA", "COUNT"].includes(n.name)) return v;
          try { const out = FN[n.name](args, ctx, r, c); return out === undefined || (typeof out === "number" && !isFinite(out)) ? E.num : out; } catch (e) { return E.val; }
        }
      }
      return E.val;
    }
    const v = go(n);
    return v instanceof Range ? (v.h === 1 && v.w === 1 ? v.at(0, 0) : E.val) : v;
  }
  return { parse, text, evaluate, key, Err, isErr, letters, colNum, num, str, fmt, refsRow, NAMES, toSerial, fromSerial, E };
})();
