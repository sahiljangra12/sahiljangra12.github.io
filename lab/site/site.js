/* Shared behaviour: theme, division switcher, search, and the sampling experiment. */
{
const root = document.documentElement, $ = id => document.getElementById(id);
$('theme').onclick = () => {
  root.dataset.theme = root.dataset.theme === 'light' ? 'dark' : 'light';
  try { localStorage.setItem('nx-theme', root.dataset.theme); } catch (e) {}
  dispatchEvent(new Event('themechange'));
};
$('switch').onchange = e => { if (e.target.value) location.href = e.target.value; };

const q = $('q');
if (q) {
  const data = JSON.parse($('index').textContent), out = $('res');
  const norm = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[’']/g, '');
  for (const d of data) d.n = norm([d.t, d.d, d.v, d.k].join(' '));
  const show = () => {
    const words = norm(q.value).split(/\s+/).filter(Boolean);
    out.replaceChildren();
    if (!words.length) { $('count').textContent = ''; return; }
    const hit = data.filter(d => words.every(w => d.n.includes(w)))
      .sort((a, b) => words.every(w => norm(b.t).includes(w)) - words.every(w => norm(a.t).includes(w)));
    $('count').textContent = hit.length ? hit.length + (hit.length === 1 ? ' result' : ' results') : 'Nothing matches. Try one word, such as heat, flu or energy.';
    for (const d of hit.slice(0, 40)) {
      const li = document.createElement('li'), k = document.createElement('span'), b = document.createElement('div'),
        h = document.createElement('h3'), a = document.createElement('a'), p = document.createElement('p');
      k.className = 'm sm'; k.textContent = d.k + ' · ' + d.v; a.href = d.u; a.textContent = d.t; p.className = 'm sm'; p.textContent = d.d;
      h.append(a); b.append(h, p); li.append(k, b); out.append(li);
    }
  };
  q.oninput = show;
  $('clear').onclick = () => { q.value = ''; show(); q.focus(); };
}

const cv = $('ci');
if (cv) {
  /* 100 studies at a time. Every interval is mean ± t × s/√n with the true mean known, so coverage can be counted. */
  const T = JSON.parse(cv.dataset.t), sizes = Object.keys(T).map(Number), c = cv.getContext('2d');
  let shape = 'bell', rows = [], total = 0, hits = 0;
  const gauss = () => Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random());
  const draw1 = () => shape === 'bell' ? gauss() : -Math.log(1 - Math.random()) - 1;   // both have true mean 0 and spread 1
  const n = () => sizes[+$('n').value];
  const interval = xs => {
    const m = xs.reduce((a, b) => a + b, 0) / xs.length, v = xs.reduce((a, b) => a + (b - m) ** 2, 0) / (xs.length - 1);
    const h = T[xs.length] * Math.sqrt(v / xs.length);
    return [m - h, m, m + h];
  };
  const study = () => {
    rows = Array.from({ length: 100 }, () => interval(Array.from({ length: n() }, draw1)));
    total += 100; hits += rows.filter(r => r[0] <= 0 && r[2] >= 0).length;
  };
  const paint = () => {
    const w = cv.clientWidth, h = cv.clientHeight, k = devicePixelRatio || 1, s = getComputedStyle(root);
    cv.width = w * k; cv.height = h * k; c.setTransform(k, 0, 0, k, 0, 0);
    const span = Math.max(.5, ...rows.flat().map(Math.abs)), y = v => h / 2 - v / span * (h / 2 - 8);
    const a = getComputedStyle(cv).color, miss = s.getPropertyValue('--bad');
    rows.forEach((r, i) => {
      const x = (i + .5) * w / 100, ok = r[0] <= 0 && r[2] >= 0;
      c.strokeStyle = ok ? a : miss; c.globalAlpha = ok ? .55 : 1; c.lineWidth = Math.max(1.5, w / 260);
      c.beginPath(); c.moveTo(x, y(r[0])); c.lineTo(x, y(r[2])); c.stroke();
    });
    c.globalAlpha = 1; c.strokeStyle = s.getPropertyValue('--ink'); c.lineWidth = 1.5; c.beginPath(); c.moveTo(0, y(0)); c.lineTo(w, y(0)); c.stroke();
    const inn = rows.filter(r => r[0] <= 0 && r[2] >= 0).length;
    $('now').textContent = inn + ' of 100'; $('all').textContent = (100 * hits / total).toFixed(1) + '%';
    $('tot').textContent = 'caught it across ' + total.toLocaleString('en-US') + ' studies';
    $('nv').textContent = n();
    cv.setAttribute('aria-label', inn + ' of 100 intervals contain the true value.');
  };
  const fresh = () => { total = hits = 0; study(); paint(); };
  $('n').oninput = fresh;
  $('run').onclick = () => { study(); paint(); };
  $('many').onclick = () => { for (let i = 0; i < 50; i++) study(); paint(); };
  for (const b of document.querySelectorAll('[data-shape]')) b.onclick = () => {
    shape = b.dataset.shape;
    for (const o of document.querySelectorAll('[data-shape]')) o.setAttribute('aria-pressed', o === b);
    fresh();
  };
  const watch = new ResizeObserver(paint); fresh(); watch.observe(cv); addEventListener('themechange', paint);
  cv.labTest = { interval, coverage: (sh, size, reps) => { const old = shape; shape = sh; let k = 0; for (let i = 0; i < reps; i++) { const r = interval(Array.from({ length: size }, draw1)); k += r[0] <= 0 && r[2] >= 0; } shape = old; return k / reps; } };
}
}
