/* El Niño 2026 — particle universe: a drifting star field behind every page and a live particle Earth in the hero. */
(function () {
  'use strict';
  var REDUCE = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var PHONE = Math.min(window.innerWidth, window.innerHeight) < 600;
  var DPR = Math.min(window.devicePixelRatio || 1, PHONE ? 1.5 : 2);

  /* ---------- star field, fixed behind the page ---------- */
  function field() {
    var c = document.getElementById('universe'); if (!c) return;
    var x = c.getContext('2d'), W, H, stars = [], dust = [], run = true, last = 0, sy = 0;
    function size() {
      W = window.innerWidth; H = window.innerHeight; c.width = W * DPR; c.height = H * DPR; x.setTransform(DPR, 0, 0, DPR, 0, 0);
      var n = Math.round(W * H / (PHONE ? 4200 : 2600)); stars = [];
      for (var i = 0; i < n; i++) { var z = Math.pow(Math.random(), 2.2) * 0.9 + 0.1; stars.push({ x: Math.random() * W, y: Math.random() * H, z: z, p: Math.random() * 6.28, s: 0.4 + Math.random() * 1.5, h: Math.random() }); }
      dust = []; var m = PHONE ? 26 : 60;
      for (var j = 0; j < m; j++) dust.push({ x: Math.random() * W, y: Math.random() * H, v: 6 + Math.random() * 22, a: 0.12 + Math.random() * 0.3, l: 14 + Math.random() * 46, w: Math.random() * 6.28 });
    }
    function draw(t) {
      x.clearRect(0, 0, W, H);
      for (var i = 0; i < stars.length; i++) {
        var s = stars[i], yy = (s.y - sy * 0.12 * s.z) % H; if (yy < 0) yy += H;
        var xx = (s.x + t * 0.0016 * s.z * 6) % W, tw = 0.55 + 0.45 * Math.sin(t * 0.0012 * (0.4 + s.z) + s.p), a = (0.18 + 0.82 * s.z) * tw, r = s.s * (0.5 + s.z);
        x.fillStyle = s.h > 0.92 ? 'rgba(255,150,120,' + a + ')' : s.h > 0.78 ? 'rgba(150,190,255,' + a + ')' : 'rgba(235,240,255,' + a + ')';
        x.fillRect(xx, yy, r, r);
        if (s.z > 0.86) { x.fillStyle = 'rgba(200,220,255,' + a * 0.12 + ')'; x.fillRect(xx - r * 2, yy - r * 2, r * 5, r * 5); }
      }
      // slow streaks drifting west to east: the reversed wind
      x.lineCap = 'round';
      for (var j = 0; j < dust.length; j++) {
        var d = dust[j]; d.x += d.v * 0.016; if (d.x - d.l > W) { d.x = -10; d.y = Math.random() * H; }
        var dy = Math.sin(t * 0.0004 + d.w) * 10, y0 = (d.y - sy * 0.2) % H; if (y0 < 0) y0 += H;
        var g = x.createLinearGradient(d.x - d.l, 0, d.x, 0); g.addColorStop(0, 'rgba(255,90,60,0)'); g.addColorStop(1, 'rgba(255,120,80,' + d.a + ')');
        x.strokeStyle = g; x.lineWidth = 1.2; x.beginPath(); x.moveTo(d.x - d.l, y0 + dy); x.lineTo(d.x, y0 + dy); x.stroke();
      }
    }
    function loop(t) { if (!run) return; if (t - last > 30) { last = t; draw(t); } requestAnimationFrame(loop); }
    size(); window.addEventListener('resize', function () { var w = window.innerWidth; if (Math.abs(w - W) > 2 || Math.abs(window.innerHeight - H) > 120) size(); if (REDUCE) draw(0); });
    window.addEventListener('scroll', function () { sy = window.scrollY || 0; if (REDUCE) draw(0); }, { passive: true });
    document.addEventListener('visibilitychange', function () { run = !document.hidden; if (run && !REDUCE) requestAnimationFrame(loop); });
    if (REDUCE) draw(0); else requestAnimationFrame(loop);
  }

  /* ---------- particle Earth ---------- */
  var MASK = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAHwAP+AAAAAAAAAAAAAAAAAAAAAAAAf/////8AAAAAAAABAAAAAAAAAAAAAAf8P///wAA8AAAAAAQAAAAAAAAAAAAAD4f///wAAAAAAAAAGAAAAAAAAAAAEANwAf//wAAAAADAAP/wAGAAAAAAAD4i38AP//gAAAAAEBB///cBAAAABAAAfwz/AH//gAAAAAEDf///+/8gAAP/7//xZjwD/+AAAH/AA/f////////4P//////h+H/gAAAf/y//f////////Mf/////9B4D8AeAA++P///////////AP/////wAYB4AAAD5////////////+Af///3/gHgA4AAAH57//////////DwAHgH///gHkAAAAAH4/////////+AIAAAAB///4D+AAAAGAx/////////4A4AAAAA////H/AAAAKCD/////////wA4AAAAAf/9/n/wAAAbH//////////+AwAAAAAP/////wAAADf//////////9AAAAAAAH////4YAAAB///////////9AAAAAAAD//9/8AAAAB///////////4AAAAAAAD//9P8AAAAB/f4fO//////wAAAAAAAD//9/gAAAAPxnwPP//////hAAAAAAAD///+AAAAAPgT3/n/////+AAAAAAAAD///+AAAAAfADf/n////+ECAAAAAAAB///8AAAAAGCAP/n/////mEAAAAAAAA///8AAAAAH+AA///////E4AAAAAAAAf//wAAAAAP/AA///////BAAAAAAAAAP//gAAAAAf/7////////gAAAAAAAAAD/AAAAAAAf////f/////gAAAAAAAAAF+AQAAAAB///+/n/////AAAAAAAAAAA+AAAAAAB///+f0H///+AAAAAAAAAAAeAAAAAAD////f/D///8AAAAAAAAAAAeEEAAAAD////v+B/j/AAAAAAAAAAAAPMAgAAAD////n+A/B+AAAAAAAAAAAAD8AAAAAD////n4AeB/AgAAAAAAAAAAAPAAAAAD////3gAcAfAgAAAAAAAAAAADAAAAAD////8AAcAXgAAAAAAAAAAAABBwAAAB////8gAMADAAAAAAAAAAAAAAj/AAAB/////gAIAQAIAAAAAAAAAAAAH/gAAA/////gACAAAIAAAAAAAAAAAAH/8AAAIH///AAAAsGAAAAAAAAAAAAAH/+AAAAB//+AAAAUOAAAAAAAAAAAAAP/+AAAAB//8AAAAceAAAAAAAAAAAAAP//gAAAB/94AAAAMcAgAAAAAAAAAAAP//8AAAB//wAAAAGMg+AAAAAAAAAAAf///AAAA//wAAAACAAHgAAAAAAAAAAP///gAAA//wAAAABwAHwAAAAAAAAAAH///AAAAf/wAAAAAAAAQAAAAAAAAAAH//+AAAAf/wAAAAAAAAAAAAAAAAAAAD//+AAAA//wgAAAAABxAAAAAAAAAAAD//8AAAA//wgAAAAAHxAAAAAAAAAAAA//8AAAA//jgAAAAAf7gAAAAAAAAAAAf/8AAAA//DgAAAAAf/gAAAAAAAAAAAf/8AAAAf+DAAAAAD//4AAAAAAAAAAAf/wAAAAf/DAAAAAH//4AAAAAAAAAAAf/AAAAAf+CAAAAAH//8AAAAAAAAAAAf/AAAAAP8AAAAAAH//+AAAAAAAAAAA/+AAAAAP8AAAAAAH//+AAAAAAAAAAA/8AAAAAH4AAAAAAD//8AAAAAAAAAAA/4AAAAAHwAAAAAADwf8AAAAAAAAAAA/gAAAAAAAAAAAAAAAH4AAAAAAAAAAB/gAAAAAAAAAAAAAAAD4AAAAAAAAAAB+AAAAAAAAAAAAAAAAAAAGAAAAAAAAB8AAAAAAAAAAAAAAAAAAAIAAAAAAAAB8AAAAAAAAAAAAAAAAAQAYAAAAAAAAB4AAAAAAAAAAAAAAAAAAAgAAAAAAAAB4AAAAAAAAAAAAAAAAAAAAAAAAAAAADwAAAAAAAAAAAAAAAAAAAAAAAAAAAABwAAAAAAAAAAAAAAAAAAAAAAAAAAAABwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADAAAAAAAAAAAAAAAAAAAAAAAAAAAAAHAAAAAAAAAeAB//8//AAAAAAAAAAAAvAAAAAAACP//n//////AAAAAAAAAAB/AAAAf//////////////AAAAAAAH+P/AAAP///////////////AAAAH/+H///AAA///////////////8AAAP///////8AP///////////////8A////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////', MW = 180, MH = 90, bits = null;
  function isLand(lon, lat) {
    if (!bits) { var b = atob(MASK); bits = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) bits[i] = b.charCodeAt(i); }
    var cx = Math.min(MW - 1, Math.max(0, Math.floor((lon + 180) / 360 * MW))), cy = Math.min(MH - 1, Math.max(0, Math.floor((90 - lat) / 180 * MH))), k = cy * MW + cx;
    return (bits[k >> 3] >> (7 - (k & 7))) & 1;
  }
  function earth() {
    var c = document.getElementById('earth'); if (!c) return;
    var x = c.getContext('2d'), S, pts = [], belt = [], run = false, last = 0, px = 0, py = 0, tx = 0, ty = 0;
    var N = PHONE ? 9000 : 20000, NB = PHONE ? 420 : 900, RAD = Math.PI / 180;
    for (var i = 0; i < N; i++) {   // even spread of points over the sphere
      var y = 1 - (i + 0.5) / N * 2 + (Math.random() - 0.5) * 0.012; y = Math.max(-1, Math.min(1, y));
      var r = Math.sqrt(1 - y * y), th = i * 2.399963229728653 + (Math.random() - 0.5) * 0.05, lat = Math.asin(y) / RAD, lon = (((th / RAD) % 360) + 360) % 360 - 180;
      var land = isLand(lon, lat);
      if (!land && Math.random() > 0.2) continue;
      pts.push([Math.sin(th) * r, y, Math.cos(th) * r, land, Math.random()]);   // th = longitude + 180°
    }
    for (var j = 0; j < NB; j++) belt.push({ lon: 150 + Math.random() * 130, lat: (Math.random() + Math.random() + Math.random() - 1.5) * 7, v: 8 + Math.random() * 14, p: Math.random() });
    function size() { S = c.clientWidth; c.width = S * DPR; c.height = S * DPR; x.setTransform(DPR, 0, 0, DPR, 0, 0); }
    function draw(t) {
      px += (tx - px) * 0.05; py += (ty - py) * 0.05;
      var R = S * 0.43, cx = S / 2, cy = S / 2, rot = (-150 + 180 + Math.sin(t * 0.00011) * 30 + px * 14) * RAD, tilt = (10 + py * 8) * RAD;   // centred on the Pacific
      var cr = Math.cos(rot), sr = Math.sin(rot), ct = Math.cos(tilt), st = Math.sin(tilt);
      x.clearRect(0, 0, S, S);
      var g = x.createRadialGradient(cx, cy, R * 0.86, cx, cy, R * 1.22); g.addColorStop(0, 'rgba(60,120,255,0)'); g.addColorStop(0.42, 'rgba(70,130,255,.26)'); g.addColorStop(1, 'rgba(60,120,255,0)');
      x.fillStyle = g; x.fillRect(0, 0, S, S);
      x.globalCompositeOperation = 'lighter';
      for (var i = 0; i < pts.length; i++) {
        var p = pts[i], X = p[0] * cr - p[2] * sr, Z = p[2] * cr + p[0] * sr, Y = p[1] * ct - Z * st; Z = p[1] * st + Z * ct;
        if (Z < -0.05) continue;
        var d = 0.3 + 0.7 * Math.max(0, Z), tw = 0.78 + 0.22 * Math.sin(t * 0.002 + p[4] * 40), sz = (p[3] ? 1.9 : 1.2) * (0.55 + 0.6 * Z) * (S / 760 + 0.3);
        x.fillStyle = p[3] ? 'rgba(170,215,255,' + (0.95 * d * tw) + ')' : 'rgba(50,105,235,' + (0.5 * d) + ')';
        x.fillRect(cx + X * R, cy - Y * R, sz, sz);
      }
      for (var j = 0; j < belt.length; j++) {   // warm water and westerly wind along the equator (schematic)
        var b = belt[j]; b.lon += b.v * 0.016; if (b.lon > 282) { b.lon = 148; b.lat = (Math.random() + Math.random() + Math.random() - 1.5) * 7; }
        var la = b.lat * RAD, lo = (b.lon + 180) * RAD, x0 = Math.cos(la) * Math.sin(lo), y0 = Math.sin(la), z0 = Math.cos(la) * Math.cos(lo);
        var X2 = x0 * cr - z0 * sr, Z2 = z0 * cr + x0 * sr, Y2 = y0 * ct - Z2 * st; Z2 = y0 * st + Z2 * ct;
        if (Z2 < 0) continue;
        var edge = Math.min(1, (b.lon - 148) / 18) * Math.min(1, (282 - b.lon) / 18), hot = 1 - Math.abs(b.lat) / 11;
        x.fillStyle = 'rgba(255,' + Math.round(70 + 110 * b.p) + ',' + Math.round(40 + 30 * b.p) + ',' + (0.9 * edge * (0.4 + 0.6 * Z2) * hot) + ')';
        var s2 = (1.6 + b.p * 1.6) * (S / 760 + 0.35);
        x.fillRect(cx + X2 * R - s2 * 2.2, cy - Y2 * R, s2 * 3.2, s2 * 0.9);
      }
      x.globalCompositeOperation = 'source-over';
    }
    function loop(t) { if (!run) return; if (t - last > 28) { last = t; draw(t); } requestAnimationFrame(loop); }
    size(); window.addEventListener('resize', function () { if (c.clientWidth !== S) { size(); if (REDUCE || !run) draw(performance.now()); } });
    window.addEventListener('pointermove', function (e) { tx = e.clientX / window.innerWidth - 0.5; ty = e.clientY / window.innerHeight - 0.5; }, { passive: true });
    if (REDUCE) { draw(0); return; }
    if ('IntersectionObserver' in window) new IntersectionObserver(function (es) { var on = es[0].isIntersecting && !document.hidden; if (on && !run) { run = true; requestAnimationFrame(loop); } else if (!on) run = false; }).observe(c);
    else { run = true; requestAnimationFrame(loop); }
    document.addEventListener('visibilitychange', function () { if (document.hidden) run = false; else if (!run) { var r = c.getBoundingClientRect(); if (r.bottom > 0 && r.top < window.innerHeight) { run = true; requestAnimationFrame(loop); } } });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { field(); earth(); }); else { field(); earth(); }
})();
