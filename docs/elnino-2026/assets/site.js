/* El Niño 2026 — Sahil Lab. Loads NOAA indices (refreshed daily by a GitHub Action) and draws every live number and chart. */
(function () {
  'use strict';
  var ROOT = '/elnino-2026/';
  var SEAS = ['DJF', 'JFM', 'FMA', 'MAM', 'AMJ', 'MJJ', 'JJA', 'JAS', 'ASO', 'SON', 'OND', 'NDJ'];
  var SEAS_LONG = { DJF: 'Dec–Feb', JFM: 'Jan–Mar', FMA: 'Feb–Apr', MAM: 'Mar–May', AMJ: 'Apr–Jun', MJJ: 'May–Jul', JJA: 'Jun–Aug', JAS: 'Jul–Sep', ASO: 'Aug–Oct', SON: 'Sep–Nov', OND: 'Oct–Dec', NDJ: 'Nov–Jan' };
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var C = { red: '#ff5a3c', blue: '#60a8ff', ink: '#e8ecf5', mute: '#9aa4b8', line: '#243049', e82: '#b9a2f5', e97: '#60a8ff', e15: '#3fd3a6', now: '#ff5a3c' };

  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function sgn(v, d) { if (v == null || isNaN(v)) return '–'; d = d == null ? 1 : d; return (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d); }
  function ordinal(n) { var s = ['th', 'st', 'nd', 'rd'], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); }
  function fmtDate(iso) { var p = iso.split('-'); return parseInt(p[2], 10) + ' ' + MON[parseInt(p[1], 10) - 1] + ' ' + p[0]; }
  function set(sel, txt) { $$(sel).forEach(function (e) { if (e.tagName !== 'BUTTON') e.textContent = txt; }); }
  function seasLabel(r) {   // NOAA files label a season by the year of its middle month, except Nov–Jan which carries its starting year
    if (r.s === 'DJF') return 'Dec ' + (r.y - 1) + '–Feb ' + r.y;
    if (r.s === 'NDJ') return 'Nov ' + r.y + '–Jan ' + (r.y + 1);
    return SEAS_LONG[r.s] + ' ' + r.y;
  }
  function gapFmt(v) { return (v < 0 ? '−' : '') + Math.abs(v).toFixed(2); }

  /* ---------- data ---------- */
  var cache = null;
  function load() {
    if (!cache) {
      cache = fetch(ROOT + 'data/enso.json', { cache: 'no-cache' }).then(function (r) {
        if (!r.ok) throw new Error('data ' + r.status); return r.json();
      }).then(prep);
    }
    return cache;
  }
  /* Give every seasonal row an event tag. An "event year" runs from the Feb–Apr season of year 0 to the Jan–Mar season of year +1. */
  function prep(d) {
    var s = d.series || {};
    ['oni', 'roni'].forEach(function (k) {
      (s[k] || []).forEach(function (r) { r.i = SEAS.indexOf(r.s); r.t = r.y + r.i / 12; });
    });
    d.oni = s.oni || []; d.roni = s.roni || []; d.weekly = s.weekly || []; d.monthly = s.monthly_psl || [];
    d.latest = {
      oni: d.oni[d.oni.length - 1], roni: d.roni[d.roni.length - 1], week: d.weekly[d.weekly.length - 1],
      week4: d.weekly[d.weekly.length - 5], oniPrev: d.oni[d.oni.length - 2], month: d.monthly[d.monthly.length - 1]
    };
    return d;
  }
  /* seasons of one event: from JFM of y0 (index 1) through NDJ of y0+1 → 23 points, position p = 0..22 */
  function eventTrack(rows, y0) {
    var out = [];
    for (var p = 0; p < 23; p++) {
      var y = y0 + Math.floor((p + 1) / 12), i = (p + 1) % 12;
      var hit = null;
      for (var k = 0; k < rows.length; k++) if (rows[k].y === y && rows[k].i === i) { hit = rows[k]; break; }
      out.push(hit ? hit.a : null);
    }
    return out;
  }
  function eventPeak(rows, y0) {
    var best = null;
    rows.forEach(function (r) { if (r.t >= y0 + 5 / 12 && r.t <= y0 + 1 + 4 / 12) { if (!best || r.a > best.a) best = r; } });
    return best;
  }
  function rankOf(rows, row) { var n = 1; rows.forEach(function (r) { if (r.a > row.a) n++; }); return n; }
  /* highest value of any earlier event (before year y) */
  function priorRecord(rows, y) { var b = null; rows.forEach(function (r) { if (r.y < y && (!b || r.a > b.a)) b = r; }); return b; }
  function at(rows, y, s) { for (var k = 0; k < rows.length; k++) if (rows[k].y === y && rows[k].s === s) return rows[k]; return null; }

  /* ---------- chart ---------- */
  function line(el, cfg) {
    if (typeof el === 'string') el = $(el);
    if (!el) return;
    function draw() {
      var W = Math.max(280, el.clientWidth), H = cfg.height || Math.round(Math.max(250, Math.min(420, W * 0.5)));
      var small = W < 520, m = { l: small ? 38 : 48, r: small ? 10 : 18, t: 12, b: 34 };
      var n = cfg.x.length, iw = W - m.l - m.r, ih = H - m.t - m.b;
      var lo = cfg.yMin, hi = cfg.yMax;
      if (lo == null || hi == null) {
        var all = []; cfg.series.forEach(function (s) { s.data.forEach(function (v) { if (v != null) all.push(v); }); });
        var mn = Math.min.apply(null, all), mx = Math.max.apply(null, all);
        if (lo == null) lo = Math.floor(mn * 2 - 0.2) / 2; if (hi == null) hi = Math.ceil(mx * 2 + 0.2) / 2;
      }
      function X(i) { return m.l + (n <= 1 ? 0 : i / (n - 1) * iw); }
      function Y(v) { return m.t + (hi - v) / (hi - lo) * ih; }
      var h = '<svg width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + (cfg.label || 'Chart') + '">';
      (cfg.bands || []).forEach(function (b) {
        var y0 = Y(Math.min(hi, b.to)), y1 = Y(Math.max(lo, b.from));
        if (y1 > y0) h += '<rect x="' + m.l + '" y="' + y0 + '" width="' + iw + '" height="' + (y1 - y0) + '" fill="' + b.color + '"/>';
      });
      var step = cfg.yStep || ((hi - lo) > 4 ? 1 : 0.5);
      for (var v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) {
        var yy = Y(v), zero = Math.abs(v) < 1e-9;
        h += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + yy + '" y2="' + yy + '" stroke="' + (zero ? '#6b7791' : C.line) + '" stroke-width="' + (zero ? 1.5 : 1) + '"/>';
        h += '<text x="' + (m.l - 8) + '" y="' + (yy + 4) + '" text-anchor="end" font-size="12" fill="' + C.mute + '">' + (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(step < 1 ? 1 : 0) + '</text>';
      }
      (cfg.hlines || []).forEach(function (l) {
        if (l.v < lo || l.v > hi) return;
        h += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + Y(l.v) + '" y2="' + Y(l.v) + '" stroke="' + (l.color || C.mute) + '" stroke-width="1" stroke-dasharray="4 4"/>';
        if (l.text && !small) h += '<text x="' + (W - m.r - 4) + '" y="' + (Y(l.v) - 5) + '" text-anchor="end" font-size="11" fill="' + (l.color || C.mute) + '">' + l.text + '</text>';
      });
      var want = small ? 5 : 9, every = Math.max(1, Math.round(n / want)), last = -1e9;
      cfg.x.forEach(function (lab, i) {
        var show = cfg.xTicks ? cfg.xTicks(i, lab) : (i % every === 0);
        if (!show) return;
        var xx = X(i); if (xx - last < (small ? 46 : 58)) return; last = xx;
        h += '<text x="' + xx + '" y="' + (H - 10) + '" text-anchor="middle" font-size="12" fill="' + C.mute + '">' + (cfg.xShort ? cfg.xShort(i, lab) : lab) + '</text>';
        h += '<line x1="' + xx + '" x2="' + xx + '" y1="' + (H - m.b) + '" y2="' + (H - m.b + 5) + '" stroke="' + C.line + '"/>';
      });
      cfg.series.forEach(function (s) {
        var d = '', pen = false;
        s.data.forEach(function (v, i) { if (v == null) { pen = false; return; } d += (pen ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1); pen = true; });
        h += '<path d="' + d + '" fill="none" stroke="' + s.color + '" stroke-width="' + (s.width || 2) + '" stroke-linejoin="round" stroke-linecap="round"' + (s.dash ? ' stroke-dasharray="' + s.dash + '"' : '') + ' opacity="' + (s.opacity || 1) + '"/>';
        if (s.dot) { var li = -1; s.data.forEach(function (v, i) { if (v != null) li = i; }); if (li >= 0) h += '<circle cx="' + X(li) + '" cy="' + Y(s.data[li]) + '" r="5" fill="' + s.color + '" stroke="#05070d" stroke-width="2"/>'; }
      });
      h += '<line class="cur" x1="0" x2="0" y1="' + m.t + '" y2="' + (H - m.b) + '" stroke="#ffffff" stroke-width="1" opacity="0"/></svg><div class="tip" role="status"></div>';
      el.innerHTML = h;
      var cur = $('.cur', el), tip = $('.tip', el);
      function move(ev) {
        var r = el.getBoundingClientRect(), px = (ev.touches ? ev.touches[0].clientX : ev.clientX) - r.left;
        var i = Math.max(0, Math.min(n - 1, Math.round((px - m.l) / iw * (n - 1))));
        var rows = cfg.series.filter(function (s) { return s.data[i] != null && !s.noTip; }).map(function (s) { return '<span style="color:#4a5468">' + s.name + ':</span> <b>' + sgn(s.data[i], cfg.dec == null ? 2 : cfg.dec) + (cfg.unit || ' °C') + '</b>'; });
        if (!rows.length) { hide(); return; }
        cur.setAttribute('x1', X(i)); cur.setAttribute('x2', X(i)); cur.setAttribute('opacity', '.35');
        tip.innerHTML = '<div style="opacity:.75">' + (cfg.xLong ? cfg.xLong(i, cfg.x[i]) : cfg.x[i]) + '</div>' + rows.join('<br>');
        var top = Infinity; cfg.series.forEach(function (s) { if (s.data[i] != null) top = Math.min(top, Y(s.data[i])); });
        tip.style.left = Math.max(80, Math.min(W - 80, X(i))) + 'px'; tip.style.top = Math.max(60, top) + 'px'; tip.style.opacity = 1;
      }
      function hide() { cur.setAttribute('opacity', '0'); tip.style.opacity = 0; }
      el.onpointermove = move; el.onpointerdown = move; el.onpointerleave = hide;
    }
    draw();
    if (el._ro) el._ro.disconnect();
    var t, w0 = el.clientWidth; if (window.ResizeObserver) { el._ro = new ResizeObserver(function () { if (el.clientWidth === w0) return; w0 = el.clientWidth; clearTimeout(t); t = setTimeout(draw, 120); }); el._ro.observe(el); }
  }
  function legend(sel, items) {
    var el = $(sel); if (!el) return;
    el.innerHTML = items.map(function (i) { return '<span><i style="background:' + i[1] + (i[2] ? ';height:2px;border-top:2px dashed ' + i[1] + ';background:none' : '') + '"></i>' + i[0] + '</span>'; }).join('');
  }

  function labelTables() {
    $$('table').forEach(function (t) {
      var heads = $$('thead th', t).map(function (h) { return h.textContent; });
      if (!heads.length) return; t.classList.add('stack');
      $$('tbody tr', t).forEach(function (tr) { $$('td', tr).forEach(function (td, i) { if (heads[i] && !td.hasAttribute('colspan')) td.setAttribute('data-label', heads[i]); }); });
    });
  }
  function seg(sel, fn) {   // segmented buttons: one pressed at a time
    var box = $(sel); if (!box) return;
    $$('button', box).forEach(function (b) { b.addEventListener('click', function () { $$('button', box).forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); fn(b.dataset.v); }); });
  }
  function toast(msg) { var t = $('.toast'); if (!t) { t = document.createElement('div'); t.className = 'toast'; t.setAttribute('role', 'status'); document.body.appendChild(t); } t.textContent = msg; t.classList.add('on'); clearTimeout(t._t); t._t = setTimeout(function () { t.classList.remove('on'); }, 2200); }
  function share() {
    var d = { title: document.title, text: 'El Niño 2026: live tracker and plain-language guide', url: location.href };
    if (navigator.share) { navigator.share(d).catch(function () {}); return; }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(location.href).then(function () { toast('Link copied'); }, function () { toast(location.href); });
    else toast(location.href);
  }
  function lerp(a, b, t) { return a + (b - a) * t; }

  /* ---------- how El Niño works: one slider from a normal year to El Niño ---------- */
  function mech() {
    var box = $('#mech'); if (!box) return;
    var sl = $('input', box), cur = 0, raf;
    function draw(t) {
      cur = t;
      var yL = lerp(232, 204, t), yR = lerp(172, 204, t);
      $('#m-warm', box).setAttribute('d', 'M0 150 L400 150 L400 ' + yR + ' Q200 ' + (lerp(yL, yR, .5) + lerp(10, 0, t)) + ' 0 ' + yL + ' Z');
      var pool = $('#m-pool', box); pool.setAttribute('cx', lerp(92, 262, t)); pool.setAttribute('rx', lerp(74, 118, t));
      $('#m-cloud', box).setAttribute('transform', 'translate(' + lerp(58, 228, t) + ' 0)');
      $('#m-up', box).setAttribute('opacity', Math.max(0, 1 - t * 1.6));
      $('#m-cold', box).setAttribute('opacity', Math.max(0, 1 - t * 1.4));
      var g = $('#m-wind', box), h = '';
      [52, 122, 192, 262, 332].forEach(function (x, i) {
        var d = i < 3 ? lerp(-1, 1, Math.min(1, t * (1.5 - i * 0.2))) : lerp(-1, -0.3, t);
        var len = 46 * Math.abs(d), col = d > 0 ? '#ff7a59' : '#e8eefc', x0 = x + len / 2 * (d > 0 ? -1 : 1), x1 = x + len / 2 * (d > 0 ? 1 : -1), hd = d > 0 ? -1 : 1;
        if (len < 5) { h += '<circle cx="' + x + '" cy="112" r="3" fill="#8b94a6"/>'; return; }
        h += '<path d="M' + x0 + ' 112 L' + x1 + ' 112 M' + (x1 + hd * 9) + ' 105 L' + x1 + ' 112 L' + (x1 + hd * 9) + ' 119" stroke="' + col + '" stroke-width="3.2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>';
      });
      g.innerHTML = h;
      var el = t > 0.6, mid = t > 0.25 && !el;
      $('#m-r1', box).textContent = el ? 'Weak, and reversed in the west' : mid ? 'Weakening' : 'Strong, east to west';
      $('#m-r2', box).textContent = el ? 'Spread across to the east' : mid ? 'Sliding east' : 'Piled up in the west';
      $('#m-r3', box).textContent = el ? 'Shifted to the central Pacific' : mid ? 'Moving east' : 'Over Indonesia and Australia';
      $$('.seg button', box).forEach(function (b) { b.setAttribute('aria-pressed', (b.dataset.v === '1') === (t > 0.5) ? 'true' : 'false'); });
    }
    function go(to) {
      cancelAnimationFrame(raf);
      if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) { sl.value = to * 100; draw(to); return; }
      var from = cur, t0 = null;
      raf = requestAnimationFrame(function step(ts) { if (!t0) t0 = ts; var k = Math.min(1, (ts - t0) / 1100), e = k * k * (3 - 2 * k), v = lerp(from, to, e); sl.value = v * 100; draw(v); if (k < 1) raf = requestAnimationFrame(step); });
    }
    sl.addEventListener('input', function () { cancelAnimationFrame(raf); draw(sl.value / 100); });
    $$('.seg button', box).forEach(function (b) { b.addEventListener('click', function () { go(+b.dataset.v); }); });
    draw(0);
  }

  /* ---------- quiz ---------- */
  var QUIZ = [
    ['During El Niño, the Pacific trade winds…', ['Weaken, and can reverse', 'Blow harder than usual', 'Stop blowing all over the world'], 0, 'The trades weaken, and in a strong event they reverse in the west. That lets warm water slide east.'],
    ['A very strong El Niño means your region will definitely…', ['Flood', 'Have a drought', 'Neither. It shifts the odds'], 2, 'El Niño tilts the chances. NOAA says the expected impacts are more likely with a strong event, not guaranteed.'],
    ['Which index gives NOAA\'s headline three-month strength?', ['The Air Quality Index', 'The Oceanic Niño Index (ONI)', 'The Richter scale'], 1, 'The ONI is the three-month average of how far the Niño-3.4 patch is from normal.'],
    ['Why is the Relative ONI lower than the ONI right now?', ['It measures a different ocean', 'It removes warmth shared with the whole tropics', 'It is a mistake in the data'], 1, 'The relative index subtracts the average warmth of the tropical oceans, leaving only the contrast.'],
    ['Which crop tends to gain, on global average, in El Niño years?', ['Rice', 'Wheat', 'Soybean'], 2, 'One global study found soybean yields up 2.1 to 5.4% on average, while maize, rice and wheat mostly fell.']
  ];
  function quiz() {
    var box = $('#quiz'); if (!box) return; var i = 0, score = 0;
    function show() {
      if (i >= QUIZ.length) { box.innerHTML = '<div class="bar"><i style="width:100%"></i></div><p class="q">You got ' + score + ' of ' + QUIZ.length + '.</p><p class="why">' + (score === QUIZ.length ? 'Full marks. You can explain El Niño to someone else now.' : score >= 3 ? 'Solid. The pages above cover the ones you missed.' : 'Worth another look at the pages above, then try again.') + '</p><div class="btns"><button class="btn line" id="quiz-again">Try again</button></div>'; $('#quiz-again').onclick = function () { i = 0; score = 0; show(); }; return; }
      var q = QUIZ[i];
      box.innerHTML = '<div class="bar"><i style="width:' + (i / QUIZ.length * 100) + '%"></i></div><p class="basis" style="margin:12px 0 0">Question ' + (i + 1) + ' of ' + QUIZ.length + '</p><p class="q">' + q[0] + '</p><div class="opts">' + q[1].map(function (o, k) { return '<button data-k="' + k + '">' + o + '</button>'; }).join('') + '</div><div class="after" aria-live="polite"></div>';
      $$('.opts button', box).forEach(function (b) {
        b.onclick = function () {
          var k = +b.dataset.k, ok = k === q[2]; if (ok) score++;
          $$('.opts button', box).forEach(function (x) { x.disabled = true; if (+x.dataset.k === q[2]) x.classList.add('ok'); }); if (!ok) b.classList.add('no');
          $('.after', box).innerHTML = '<p class="why"><b>' + (ok ? 'Correct. ' : 'Not quite. ') + '</b>' + q[3] + '</p><div class="btns"><button class="btn line" id="quiz-next">' + (i === QUIZ.length - 1 ? 'See my score' : 'Next question') + '</button></div>';
          $('#quiz-next').onclick = function () { i++; show(); }; $('#quiz-next').focus();
        };
      });
    }
    show();
  }

  /* ---------- shared live text ---------- */
  function fillCommon(d) {
    var L = d.latest, w = L.week, o = L.oni, r = L.roni;
    if (w) { set('[data-v=week]', sgn(w.nino34) + ' °C'); set('[data-v=week-date]', fmtDate(w.d)); }
    if (o) {
      set('[data-v=oni]', sgn(o.a, 2) + ' °C'); set('[data-v=oni-season]', seasLabel(o));
      var rk = rankOf(d.oni, o); set('[data-v=oni-rank]', rk === 1 ? 'the highest' : 'the ' + ordinal(rk) + ' highest');
      set('[data-v=oni-rank-short]', rk === 1 ? '#1' : '#' + rk);
      set('[data-v=oni-count]', String(d.oni.length));
    }
    if (r) {
      set('[data-v=roni]', sgn(r.a, 2) + ' °C'); set('[data-v=roni-season]', seasLabel(r));
      var rr = rankOf(d.roni, r); set('[data-v=roni-rank]', rr === 1 ? 'the highest' : 'the ' + ordinal(rr) + ' highest'); set('[data-v=roni-rank-short]', '#' + rr);
    }
    if (o && r && o.y === r.y && o.s === r.s) set('[data-v=gap]', (o.a - r.a).toFixed(2) + ' °C');
    if (d.updated) { var u = new Date(d.updated); set('[data-v=updated]', u.getUTCDate() + ' ' + MON[u.getUTCMonth()] + ' ' + u.getUTCFullYear() + ', ' + ('0' + u.getUTCHours()).slice(-2) + ':' + ('0' + u.getUTCMinutes()).slice(-2) + ' UTC'); }
    $$('[data-oni]').forEach(function (e) { var p = e.dataset.oni.split('-'), r = p[0] === 'latest' ? o : at(d.oni, +p[1], p[0]); e.textContent = r ? sgn(r.a, 2) + ' °C (' + seasLabel(r) + ')' : 'not published yet'; });
    $$('[data-live]').forEach(function (e) { e.hidden = false; });
  }
  function fail(e) {
    $$('[data-v]').forEach(function (x) { if (!x.textContent || x.textContent === '…') x.textContent = '–'; });
    $$('.chart').forEach(function (c) { c.innerHTML = '<p style="color:#9aa4b8;padding:24px 0">The live data could not be loaded just now. Please reload in a moment.</p>'; });
    if (window.console) console.error(e);
  }

  /* ---------- pages ---------- */
  var EVENTS = [[1982, '1982–83', C.e82], [1997, '1997–98', C.e97], [2015, '2015–16', C.e15]];
  var POS = (function () { var a = []; for (var p = 0; p < 23; p++) a.push(SEAS[(p + 1) % 12] + (p >= 11 ? ' +1' : '')); return a; })();

  var pages = {
    home: function (d) {
      var w = d.weekly.slice(-104);
      line('#c-home', { label: 'Weekly Niño-3.4 anomaly, last two years', x: w.map(function (r) { return r.d; }), series: [{ name: 'Niño-3.4', color: C.red, width: 2.5, data: w.map(function (r) { return r.nino34; }), dot: true }],
        bands: [{ from: 0.5, to: 99, color: 'rgba(255,90,60,.09)' }, { from: -99, to: -0.5, color: 'rgba(96,168,255,.09)' }], hlines: [{ v: 0.5, text: 'El Niño threshold', color: C.red }, { v: -0.5, text: 'La Niña threshold', color: C.blue }],
        xShort: function (i, l) { return MON[+l.slice(5, 7) - 1] + ' ' + l.slice(2, 4); }, xLong: function (i, l) { return 'Week of ' + fmtDate(l); }, dec: 1 });
    },
    tracker: function (d) {
      var L = d.latest, REGS = [['nino34', 'Niño-3.4', C.red], ['nino12', 'Niño-1+2', '#ffb347'], ['nino3', 'Niño-3', '#b9a2f5'], ['nino4', 'Niño-4', C.blue]];
      var ws = { n: 104, on: { nino34: true } };
      function drawWeekly() {
        var w = d.weekly.slice(-ws.n);
        line('#c-weekly', { label: 'Weekly Niño indices', x: w.map(function (r) { return r.d; }), series: REGS.filter(function (g) { return ws.on[g[0]]; }).map(function (g) { return { name: g[1], color: g[2], tipColor: g[0] === 'nino34' ? '#ff8f7a' : g[2] === C.blue ? '#8fc0ff' : '#d9c8ff', width: g[0] === 'nino34' ? 2.8 : 2, data: w.map(function (r) { return r[g[0]]; }), dot: true }; }),
          bands: [{ from: 0.5, to: 99, color: 'rgba(255,90,60,.09)' }, { from: -99, to: -0.5, color: 'rgba(96,168,255,.09)' }], hlines: [{ v: 0.5, text: 'El Niño threshold', color: C.red }, { v: -0.5, text: 'La Niña threshold', color: C.blue }],
          xShort: function (i, l) { return MON[+l.slice(5, 7) - 1] + ' ' + l.slice(2, 4); }, xLong: function (i, l) { return 'Week of ' + fmtDate(l); }, dec: 1 });
      }
      drawWeekly();
      seg('#s-weekly', function (v) { ws.n = +v; drawWeekly(); });
      $$('#g-weekly .tog').forEach(function (b) { b.addEventListener('click', function () { var k = b.dataset.v, on = b.getAttribute('aria-pressed') !== 'true'; if (!on && Object.keys(ws.on).filter(function (x) { return ws.on[x]; }).length === 1) return; b.setAttribute('aria-pressed', on ? 'true' : 'false'); ws.on[k] = on; drawWeekly(); }); });
      function drawOni(from) {
        var o = d.oni.filter(function (r) { return r.y >= from; }), stepY = from <= 1950 ? 10 : from <= 1980 ? 5 : 2;
        line('#c-oni', { label: 'Oceanic Niño Index', x: o.map(seasLabel), series: [{ name: 'ONI', color: C.ink, width: 1.6, data: o.map(function (r) { return r.a; }), dot: true }],
          bands: [{ from: 0.5, to: 99, color: 'rgba(255,90,60,.09)' }, { from: -99, to: -0.5, color: 'rgba(96,168,255,.09)' }], hlines: [{ v: 2.0, text: 'Very strong', color: C.red }],
          xTicks: function (i) { return o[i].s === 'DJF' && o[i].y % stepY === 0; }, xShort: function (i) { return o[i].y; } });
      }
      drawOni(1950); seg('#s-oni', function (v) { drawOni(+v); });
      // strength meter: 0.5 to 3.5 on a scale with wider top band
      var mt = $('#meter');
      if (mt && L.oni) {
        var pos = function (v) { v = Math.max(0.5, Math.min(3.5, v)); return v <= 2.5 ? (v - 0.5) / 2 * (4 / 6) * 100 : (4 / 6 + (v - 2.5) / 1 * (2 / 6)) * 100; };
        var hh = '<div class="now" style="left:' + pos(L.oni.a) + '%">Now ' + sgn(L.oni.a, 2) + ' °C</div><div class="bar"><span></span><span></span><span></span><span></span><span></span></div><div class="labs"><span>Weak</span><span>Moderate</span><span>Strong</span><span>Very strong</span><span>2.5 and up</span></div>';
        var pks = [];
        EVENTS.forEach(function (e) { var pk = eventPeak(d.oni, e[0]); if (pk) { hh += '<div class="past" style="left:' + pos(pk.a) + '%" title="' + e[1] + '"></div>'; pks.push(e[1] + ' ' + sgn(pk.a, 2) + ' °C'); } });
        mt.innerHTML = hh + '<p class="peaks"><span></span>Earlier peaks (white marks): ' + pks.join(' · ') + '</p>';
      }
      var o = d.oni;
      // four regions, this week
      var w4 = L.week4, tb = $('#t-regions'), wk = L.week;
      if (tb && wk) {
        var rows = [['Niño-1+2', 'Far east, off Peru and Ecuador', 'nino12'], ['Niño-3', 'Eastern Pacific', 'nino3'], ['Niño-3.4', 'Central Pacific (the headline index)', 'nino34'], ['Niño-4', 'Western-central Pacific', 'nino4']];
        tb.innerHTML = rows.map(function (r) { var ch = w4 ? wk[r[2]] - w4[r[2]] : null; return '<tr' + (r[2] === 'nino34' ? ' class="now"' : '') + '><td>' + r[0] + '</td><td>' + r[1] + '</td><td class="num">' + sgn(wk[r[2]]) + ' °C</td><td class="num">' + (ch == null ? '–' : sgn(ch)) + ' °C</td></tr>'; }).join('');
      }
      // what changed
      var el = $('#changed');
      if (el && wk && w4 && L.oni && L.oniPrev) {
        var dw = wk.nino34 - w4.nino34, dOni = L.oni.a - L.oniPrev.a;
        var dirW = Math.abs(dw) < 0.05 ? 'is unchanged from' : dw > 0 ? 'is up ' + Math.abs(dw).toFixed(1) + ' °C from' : 'is down ' + Math.abs(dw).toFixed(1) + ' °C from';
        var dirO = Math.abs(dOni) < 0.005 ? 'unchanged from' : dOni > 0 ? 'up ' + Math.abs(dOni).toFixed(2) + ' °C from' : 'down ' + Math.abs(dOni).toFixed(2) + ' °C from';
        el.innerHTML = '<li>The weekly Niño-3.4 reading (' + sgn(wk.nino34) + ' °C, week of ' + fmtDate(wk.d) + ') ' + dirW + ' four weeks earlier.</li>' +
          '<li>The three-month ONI for ' + seasLabel(L.oni) + ' is ' + sgn(L.oni.a, 2) + ' °C, ' + dirO + ' the previous season (' + seasLabel(L.oniPrev) + ').</li>' +
          (function () { var X = L.roni || L.oni, nm = L.roni ? 'RONI, NOAA\'s official index' : 'ONI'; return '<li>Status by NOAA\'s thresholds: <b>' + (X.a >= 2 ? 'very strong El Niño' : X.a >= 1.5 ? 'strong El Niño' : X.a >= 1 ? 'moderate El Niño' : X.a >= 0.5 ? 'weak El Niño' : X.a <= -0.5 ? 'La Niña' : 'neutral') + '</b> (' + nm + ', ' + sgn(X.a, 2) + ' °C for ' + seasLabel(X) + ').</li>'; })();
      }
      var st = $('#feed');
      if (st && d.status) {
        var names = { oni: 'ONI (three-month, ERSSTv5)', roni: 'Relative ONI', weekly: 'Weekly indices (OISST)', monthly_psl: 'Monthly Niño-3.4 (HadISST1, NOAA PSL)', monthly: 'Monthly indices (ERSSTv5)' };
        st.innerHTML = Object.keys(names).map(function (k) { var s = d.status[k]; if (!s) return ''; var last = s.last || {}; var when = last.d ? fmtDate(last.d) : last.s ? seasLabel(last) : last.m ? MON[last.m - 1] + ' ' + last.y : '–';
          var stale = last.y && last.m && !last.d && !last.s && ((new Date().getFullYear() - last.y) * 12 + (new Date().getMonth() + 1 - last.m) > 3);
          return '<tr><td>' + names[k] + '</td><td>' + (!s.ok ? 'Not read today, last good copy kept' : stale ? 'Read, but NOAA has not updated this file since then (not used on this site)' : 'Read') + '</td><td>' + when + '</td><td><a href="' + d.sources[k] + '" rel="noopener">NOAA file</a></td></tr>'; }).join('');
      }
    },
    numbers: function (d) {
      var dm = $('#demo');
      if (dm && d.latest.oni) {
        var patch = d.latest.oni.a, sl = $('input', dm), realGap = d.latest.roni ? patch - d.latest.roni.a : 0.5;
        var upd = function () { var tr = sl.value / 100, c = patch - tr, mx = Math.max(3, patch);
          $('#d-p', dm).style.setProperty('--w', patch / mx * 100 + '%'); $('#d-t', dm).style.setProperty('--w', tr / mx * 100 + '%'); $('#d-c', dm).style.setProperty('--w', Math.max(0, c) / mx * 100 + '%');
          $('#d-pv', dm).textContent = sgn(patch, 2) + ' °C'; $('#d-tv', dm).textContent = sgn(tr, 2) + ' °C'; $('#d-cv', dm).textContent = sgn(c, 2) + ' °C'; };
        sl.value = Math.round(realGap * 100); sl.addEventListener('input', upd); upd();
        set('#d-gap', realGap.toFixed(2) + ' °C');
        var rs = $('#d-reset'); if (rs) rs.onclick = function () { sl.value = Math.round(realGap * 100); upd(); };
      }
      var o = d.oni.filter(function (r) { return r.y >= 1980; }), map = {};
      d.roni.forEach(function (r) { map[r.y + r.s] = r.a; });
      line('#c-two', { label: 'ONI and Relative ONI since 1980', x: o.map(seasLabel), series: [
        { name: 'ONI', color: C.ink, width: 2, data: o.map(function (r) { return r.a; }), dot: true },
        { name: 'Relative ONI', color: C.red, tipColor: '#ff8f7a', width: 2, data: o.map(function (r) { var v = map[r.y + r.s]; return v == null ? null : v; }), dot: true }],
        hlines: [{ v: 2.0, text: 'Very strong', color: C.mute }], xTicks: function (i) { return o[i].s === 'DJF' && o[i].y % 5 === 0; }, xShort: function (i) { return o[i].y; } });
      legend('#l-two', [['ONI', C.ink], ['Relative ONI (RONI)', C.red]]);
      var L = d.latest, tb = $('#t-two');
      if (tb && L.oni && L.roni) {
        var y = L.oni.y, po = priorRecord(d.oni, y - 1), pr = priorRecord(d.roni, y - 1);
        tb.innerHTML = '<tr><td>ONI</td><td class="num">' + sgn(L.oni.a, 2) + ' °C</td><td>' + seasLabel(L.oni) + '</td><td class="num">' + sgn(po.a, 2) + ' °C</td><td>' + seasLabel(po) + '</td><td>' + (L.oni.a > po.a ? '<b>Yes</b>' : 'No') + '</td></tr>' +
          '<tr><td>Relative ONI</td><td class="num">' + sgn(L.roni.a, 2) + ' °C</td><td>' + seasLabel(L.roni) + '</td><td class="num">' + sgn(pr.a, 2) + ' °C</td><td>' + seasLabel(pr) + '</td><td>' + (L.roni.a > pr.a ? '<b>Yes</b>' : 'No') + '</td></tr>';
        var v = $('#verdict');
        if (v) v.innerHTML = (L.oni.a > po.a ? 'On the ONI, this event has already passed the old record (' + sgn(po.a, 2) + ' °C in ' + seasLabel(po) + '). ' : 'On the ONI, this event has not passed the old record (' + sgn(po.a, 2) + ' °C in ' + seasLabel(po) + '). ') +
          (L.roni.a > pr.a ? 'On the Relative ONI it has passed the old record too (' + sgn(pr.a, 2) + ' °C in ' + seasLabel(pr) + ').' : 'On the Relative ONI it has not: the old record is ' + sgn(pr.a, 2) + ' °C (' + seasLabel(pr) + '), and the latest value is ' + (pr.a - L.roni.a).toFixed(2) + ' °C below it.') +
          ' Same ocean, two rulers, two different answers.';
      }
    },
    analysis: function (d) {
      var y0 = d.latest.oni ? (d.latest.oni.i >= 1 || d.latest.oni.y > 2026 ? 2026 : 2026) : 2026;
      var st = { ruler: 'oni', on: { 1982: true, 1997: true, 2015: true }, extra: 0 };
      function drawEvents() {
        var rows = d[st.ruler], series = EVENTS.filter(function (e) { return st.on[e[0]]; }).map(function (e) { return { name: e[1], color: e[2], tipColor: '#cfd6e4', width: 2, data: eventTrack(rows, e[0]) }; });
        if (st.extra) series.push({ name: st.extra + '–' + String(st.extra + 1).slice(2), color: '#c9d0dd', tipColor: '#cfd6e4', width: 2, dash: '5 4', data: eventTrack(rows, st.extra) });
        series.push({ name: '2026–27', color: C.now, tipColor: '#ff8f7a', width: 3.5, data: eventTrack(rows, y0), dot: true });
        line('#c-events', { label: 'Index through the two years of each El Niño', x: POS, series: series, hlines: [{ v: 2.0, text: 'Very strong', color: C.mute }, { v: 0.5, text: 'El Niño threshold', color: C.mute }],
          xTicks: function (i) { return i % 3 === 1; }, xShort: function (i) { return MON[(i + 1) % 12] + (i >= 11 ? ' +1' : ''); }, xLong: function (i, l) { return SEAS_LONG[l.slice(0, 3)] + (i >= 11 ? ', following year' : ', onset year'); } });
        legend('#l-events', EVENTS.filter(function (e) { return st.on[e[0]]; }).map(function (e) { return [e[1], e[2]]; }).concat(st.extra ? [[st.extra + '–' + String(st.extra + 1).slice(2), '#c9d0dd', true]] : []).concat([['2026–27 (so far)', C.now]]));
        set('#ruler-name', st.ruler === 'oni' ? 'ONI' : 'Relative ONI');
      }
      drawEvents();
      seg('#s-ruler', function (v) { st.ruler = v; drawEvents(); });
      $$('#g-events .tog').forEach(function (b) { b.addEventListener('click', function () { var on = b.getAttribute('aria-pressed') !== 'true'; b.setAttribute('aria-pressed', on ? 'true' : 'false'); st.on[+b.dataset.v] = on; drawEvents(); }); });
      var pick = $('#pick-year');
      if (pick) {
        var opts = '<option value="0">None</option>', lastEv = -9;
        for (var yy = 1951; yy <= 2024; yy++) { if ([1982, 1997, 2015].indexOf(yy) >= 0) continue; var pk0 = eventPeak(d.oni, yy); if (pk0 && pk0.a >= 1.0 && pk0.t >= yy + 7 / 12 && pk0.t <= yy + 1 + 2 / 12 && yy - lastEv > 1) { opts += '<option value="' + yy + '">' + yy + '–' + String(yy + 1).slice(2) + ' (peak ' + sgn(pk0.a, 1) + ')</option>'; lastEv = yy; } }
        pick.innerHTML = opts; pick.addEventListener('change', function () { st.extra = +pick.value; drawEvents(); });
      }
      // table of peaks, growth and aftermath
      var tb = $('#t-events');
      if (tb) {
        var rowsH = EVENTS.concat([[y0, '2026–27', C.now]]).map(function (e) {
          var pk = eventPeak(d.oni, e[0]), pr = eventPeak(d.roni, e[0]);
          var a = at(d.oni, e[0], 'MAM'), b = at(d.oni, e[0], 'SON'), after = pk ? at(d.oni, pk.i === 0 ? pk.y + 1 : pk.y + 1, pk.s) : null;
          var cur = e[0] === y0;
          return '<tr' + (cur ? ' class="now"' : '') + '><td>' + e[1] + (cur ? ' (so far)' : '') + '</td><td class="num">' + (pk ? sgn(pk.a, 2) : '–') + '</td><td>' + (pk ? seasLabel(pk) : '–') + '</td><td class="num">' + (pr ? sgn(pr.a, 2) : '–') + '</td><td class="num">' + (pk && pr ? gapFmt(pk.a - pr.a) : '–') + '</td><td class="num">' + (a && b ? sgn(b.a - a.a, 2) : '–') + '</td><td class="num">' + (after ? sgn(after.a, 2) : cur ? 'not yet known' : '–') + '</td></tr>';
        });
        tb.innerHTML = rowsH.join('');
      }
      // findings, written from the numbers
      var f = $('#findings');
      if (f) {
        var now = d.latest.oni, rk = rankOf(d.oni, now), prev = priorRecord(d.oni, y0), items = [];
        items.push('The latest ONI (' + sgn(now.a, 2) + ' °C, ' + seasLabel(now) + ') is ' + (rk === 1 ? 'the highest' : 'the ' + ordinal(rk) + ' highest') + ' of ' + d.oni.length + ' three-month values since 1950. The highest before this event was ' + sgn(prev.a, 2) + ' °C (' + seasLabel(prev) + ').');
        var same = EVENTS.map(function (e) { var r = at(d.oni, e[0], now.s); return r ? e[1] + ' was at ' + sgn(r.a, 2) + ' °C' : null; }).filter(Boolean);
        if (now.y === y0 && same.length) items.push('At the same point in the calendar (' + SEAS_LONG[now.s] + ' of the onset year), ' + same.join(', ') + '. This event is at ' + sgn(now.a, 2) + ' °C.');
        var g = EVENTS.concat([[y0, '2026–27']]).map(function (e) { var a = at(d.oni, e[0], 'MAM'), b = at(d.oni, e[0], 'SON'); return a && b ? [e[1], b.a - a.a] : null; }).filter(Boolean);
        if (g.length === 4) { var fastest = g.slice().sort(function (p, q) { return q[1] - p[1]; })[0]; items.push('From March–May to September–November the ONI rose by ' + g.map(function (x) { return x[1].toFixed(2) + ' °C in ' + x[0]; }).join(', ') + '. The fastest rise of the four was ' + fastest[0] + '.'); }
        var r = d.latest.roni; if (r && r.s === now.s && r.y === now.y) {
          var gaps = EVENTS.map(function (e) { var pk = eventPeak(d.oni, e[0]), q = pk ? at(d.roni, pk.y, pk.s) : null; return q ? [e[1], pk.a - q.a] : null; }).filter(Boolean);
          items.push('The gap between the ONI and the Relative ONI is ' + (now.a - r.a).toFixed(2) + ' °C now. At the peaks of the earlier events it was ' + gaps.map(function (x) { return gapFmt(x[1]) + ' °C (' + x[0] + ')'; }).join(', ') + '. A larger gap means more of the warmth is shared with the rest of the tropics.');
        }
        var aft = EVENTS.map(function (e) { var pk = eventPeak(d.oni, e[0]), q = pk ? at(d.oni, pk.y + 1, pk.s) : null; return q ? [e[1], q.a] : null; }).filter(Boolean);
        if (aft.length) items.push('One year after each earlier peak the ONI stood at ' + aft.map(function (x) { return sgn(x[1], 2) + ' °C (' + x[0] + ')'; }).join(', ') + '. ' + (aft.every(function (x) { return x[1] < 0; }) ? 'All three had swung to the cool side of zero.' : 'Not all had swung to the cool side.') + ' Three cases are too few to call a rule.');
        f.innerHTML = items.map(function (t) { return '<li>' + t + '</li>'; }).join('');
      }
      // top ten table
      var top = $('#t-top');
      if (top) {
        var sorted = d.oni.slice().sort(function (a, b) { return b.a - a.a; }).slice(0, 10);
        top.innerHTML = sorted.map(function (r, i) { return '<tr' + (r.y >= y0 ? ' class="now"' : '') + '><td class="num">' + (i + 1) + '</td><td>' + seasLabel(r) + '</td><td class="num">' + sgn(r.a, 2) + ' °C</td></tr>'; }).join('');
      }
    },
    where: function () {
      var chips = $$('.chip'), cards = $$('.region');
      var sc = $('.map-scroll'); if (sc && sc.scrollWidth > sc.clientWidth) sc.scrollLeft = sc.scrollWidth * 0.12;
      $$('.pin').forEach(function (p) {
        p.addEventListener('click', function () {
          chips.forEach(function (x) { x.setAttribute('aria-pressed', x.dataset.f === 'all' ? 'true' : 'false'); }); cards.forEach(function (r) { r.hidden = false; r.classList.remove('hit'); });
          $$('.pin').forEach(function (x) { x.classList.toggle('on', x === p); });
          var c = document.getElementById(p.dataset.to); if (c) { c.classList.add('hit'); c.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
        });
      });
      chips.forEach(function (c) {
        c.addEventListener('click', function () {
          chips.forEach(function (x) { x.setAttribute('aria-pressed', x === c ? 'true' : 'false'); });
          var f = c.dataset.f; cards.forEach(function (r) { r.hidden = !(f === 'all' || r.dataset.g.split(' ').indexOf(f) >= 0); });
        });
      });
    }
  };

  /* ---------- boot ---------- */
  document.addEventListener('DOMContentLoaded', function () {
    var page = document.body.dataset.page;
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }); }, { rootMargin: '0px 0px -8% 0px' });
      $$('.reveal').forEach(function (e) { io.observe(e); });
    } else $$('.reveal').forEach(function (e) { e.classList.add('in'); });
    var cur = $('.nav a[aria-current=page]'), nav = $('.nav'); if (nav) { var fit = function () { nav.classList.toggle('more', nav.scrollWidth > nav.clientWidth + 2); }; fit(); window.addEventListener('resize', fit); }
    if (cur && nav) { var off = cur.getBoundingClientRect().left - nav.getBoundingClientRect().left; if (off + cur.offsetWidth > nav.clientWidth - 40) nav.scrollLeft = off - 16; }
    var more = $('#more'), bg = $('.sheet-bg');
    function sheet(open) { document.body.classList.toggle('sheet-open', open); if (more) more.setAttribute('aria-expanded', open ? 'true' : 'false'); }
    if (more) more.addEventListener('click', function () { sheet(!document.body.classList.contains('sheet-open')); });
    if (bg) bg.addEventListener('click', function () { sheet(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') sheet(false); });
    $$('[data-share]').forEach(function (b) { b.addEventListener('click', function () { sheet(false); share(); }); });
    mech(); quiz(); labelTables();
    if (page === 'where') pages.where();
    if (document.querySelector('[data-v],.chart')) {
      load().then(function (d) { fillCommon(d); if (pages[page] && page !== 'where') pages[page](d); labelTables(); }).catch(fail);
    }
    if (window.renderMathInElement) renderMathInElement(document.body, { delimiters: [{ left: '$$', right: '$$', display: true }, { left: '\\(', right: '\\)', display: false }] });
  });
})();
