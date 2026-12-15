/* Data AI Studio — particle universe (Sahil Lab).
   One canvas fixed behind the page draws three things:
   - a star field that drifts and twinkles, with a faint constellation of linked points, like a graph of data;
   - a spiral galaxy of particles turning slowly above the greeting, which leans a little towards the pointer;
   - nothing else once a file is open: the galaxy fades away so the conversation stays easy to read.
   It follows the light and dark themes, stops while the tab is hidden, and draws a single still frame when the visitor
   has asked for reduced motion. No library; about 30 frames a second. */
(function () {
  "use strict";
  var c = document.getElementById("universe"); if (!c || !c.getContext) return;
  var x = c.getContext("2d"), root = document.documentElement, studio = document.getElementById("filechat"), greet = document.querySelector(".greet");
  var GALAXY = false, REDUCE = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var PHONE = Math.min(window.innerWidth, window.innerHeight) < 600, DPR = Math.min(window.devicePixelRatio || 1, PHONE ? 1.5 : 2);
  var W = 0, H = 0, stars = [], nodes = [], gal = [], run = true, last = 0, sy = 0, px = 0, py = 0, tx = 0, ty = 0, show = 1, dark = true;
  var kick = document.querySelector(".kicker"), at = null;              // where the galaxy sits, kept while it fades out
  var rnd = Math.random, TAU = Math.PI * 2;
  function gauss() { return (rnd() + rnd() + rnd() + rnd() - 2) / 2; }

  function build() {
    W = window.innerWidth; H = window.innerHeight; c.width = Math.round(W * DPR); c.height = Math.round(H * DPR); x.setTransform(DPR, 0, 0, DPR, 0, 0);
    var n = Math.round(W * H / (PHONE ? 4600 : 2800)), i; stars = []; nodes = [];
    for (i = 0; i < n; i++) { var z = Math.pow(rnd(), 2.2) * 0.9 + 0.1; stars.push({ x: rnd() * W, y: rnd() * H, z: z, p: rnd() * TAU, s: 0.5 + rnd() * 1.5, h: rnd() }); }
    for (i = 0; i < (PHONE ? 14 : 34); i++) nodes.push({ x: rnd() * W, y: rnd() * H, vx: (rnd() - 0.5) * 5, vy: (rnd() - 0.5) * 5, p: rnd() * TAU });
    /* the galaxy: three arms, denser and warmer towards the core */
    var N = PHONE ? 3400 : 8200, ARMS = 3; gal = [];
    for (i = 0; i < N; i++) {
      var core = rnd() < 0.22, r = core ? Math.abs(gauss()) * 0.2 : 0.08 + Math.pow(rnd(), 0.72) * 0.92;
      var arm = Math.floor(rnd() * ARMS), th = arm * TAU / ARMS + r * 4.6 + gauss() * (core ? 3 : 0.34 + 0.2 * (1 - r));
      gal.push({ r: r, th: th, y: gauss() * (core ? 0.05 : 0.018 + 0.02 * (1 - r)), w: 0.05 + 0.11 / (0.18 + r), k: rnd(), core: core });
    }
  }
  function theme() { dark = root.dataset.theme === "dark"; var m = document.querySelector('meta[name="theme-color"]'); if (m) m.content = dark ? "#0e0f17" : "#f8f7f4"; }

  function draw(t) {
    x.clearRect(0, 0, W, H);
    var i, s, a;
    /* stars */
    for (i = 0; i < stars.length; i++) {
      s = stars[i]; var yy = (s.y - sy * 0.1 * s.z) % H; if (yy < 0) yy += H;
      var xx = (s.x + t * 0.0011 * s.z * 6) % W, tw = 0.55 + 0.45 * Math.sin(t * 0.0012 * (0.4 + s.z) + s.p), r = s.s * (0.5 + s.z);
      a = (0.16 + 0.84 * s.z) * tw;
      if (dark) x.fillStyle = s.h > 0.9 ? "rgba(255,170,150," + a + ")" : s.h > 0.75 ? "rgba(140,232,220," + a + ")" : s.h > 0.5 ? "rgba(196,190,255," + a + ")" : "rgba(238,238,250," + a + ")";   // white, lavender, teal and coral
      else x.fillStyle = s.h > 0.9 ? "rgba(255,111,78," + a * 0.38 + ")" : s.h > 0.72 ? "rgba(15,165,150," + a * 0.34 + ")" : "rgba(88,80,236," + a * 0.3 + ")";
      x.fillRect(xx, yy, r, r);
      if (dark && s.z > 0.9) { x.fillStyle = "rgba(210,206,255," + a * 0.1 + ")"; x.beginPath(); x.arc(xx + r / 2, yy + r / 2, r * 2.6, 0, TAU); x.fill(); }   // a soft round glow on the nearest stars
    }
    /* a constellation: points that drift, joined when near, like a graph of data */
    var D = PHONE ? 150 : 210; x.lineWidth = 1;
    for (i = 0; i < nodes.length; i++) { var p = nodes[i]; p.x += p.vx * 0.016; p.y += p.vy * 0.016; if (p.x < -20) p.x = W + 20; if (p.x > W + 20) p.x = -20; if (p.y < -20) p.y = H + 20; if (p.y > H + 20) p.y = -20; }
    for (i = 0; i < nodes.length; i++) for (var j = i + 1; j < nodes.length; j++) {
      var dx = nodes[i].x - nodes[j].x, dy = nodes[i].y - nodes[j].y, d = Math.sqrt(dx * dx + dy * dy);
      if (d < D) { x.strokeStyle = (dark ? "rgba(170,165,255," : "rgba(88,80,236,") + (1 - d / D) * (dark ? 0.13 : 0.1) + ")"; x.beginPath(); x.moveTo(nodes[i].x, nodes[i].y); x.lineTo(nodes[j].x, nodes[j].y); x.stroke(); }
    }
    for (i = 0; i < nodes.length; i++) { a = 0.35 + 0.25 * Math.sin(t * 0.0015 + nodes[i].p); x.fillStyle = (dark ? "rgba(190,186,255," : "rgba(88,80,236,") + a * (dark ? 1 : 0.6) + ")"; x.beginPath(); x.arc(nodes[i].x, nodes[i].y, 1.5, 0, TAU); x.fill(); }

    /* the galaxy, only on the opening screen */
    if (!GALAXY) return;                                                   // the app keeps the stars and the constellation; the galaxy is for the lab's films
    var want = studio && studio.classList.contains("has-file") ? 0 : 1; show += (want - show) * (want ? 0.08 : 0.16); if (show < 0.01 || !greet) return;
    if (want) {
      var g = (kick || greet).getBoundingClientRect(), g2 = greet.getBoundingClientRect(), nav = 64, room = g.top - nav;
      if (g.height) at = { cx: g2.left + g2.width / 2, cy: Math.max(nav + 46, g.top - Math.max(40, Math.min(92, room * 0.52))), R: Math.min(Math.max(g2.width, 300) * (PHONE ? 0.66 : 0.6), W * 0.5, 520), dim: room < 70 ? 0.6 : 1, y0: g.top - 34, y1: g.top + 10, sy: sy };
    }
    if (!at || at.cy < -200 || at.cy > H + 200) return;
    var R = at.R, cx = at.cx, cy = at.cy - (sy - at.sy), alpha = show * at.dim * (dark ? 1 : 0.6), y0 = at.y0, y1 = at.y1;
    px += (tx - px) * 0.04; py += (ty - py) * 0.04;
    var tilt = (74 + py * 5) * Math.PI / 180, ct = Math.cos(tilt), st = Math.sin(tilt), roll = (-9 + px * 5) * Math.PI / 180, cr = Math.cos(roll), sr = Math.sin(roll), spin = t * 0.00006;
    var glow = x.createRadialGradient(cx, cy, 0, cx, cy, R * 0.42);
    if (dark) { glow.addColorStop(0, "rgba(255,245,250," + 0.3 * alpha + ")"); glow.addColorStop(0.16, "rgba(150,140,255," + 0.14 * alpha + ")"); glow.addColorStop(1, "rgba(60,180,170,0)"); }
    else { glow.addColorStop(0, "rgba(139,92,246," + 0.16 * alpha + ")"); glow.addColorStop(1, "rgba(88,80,236,0)"); }
    x.save(); x.translate(cx, cy); x.scale(1, 0.42); x.fillStyle = glow; x.beginPath(); x.arc(0, 0, R * 0.42, 0, TAU); x.fill(); x.restore();
    if (dark) x.globalCompositeOperation = "lighter";
    for (i = 0; i < gal.length; i++) {
      var q = gal[i], ang = q.th + spin * q.w * 60, X = Math.cos(ang) * q.r, Z = Math.sin(ang) * q.r, Y = q.y;
      var Y2 = Y * st - Z * ct, Z2 = Y * ct + Z * st;                    // tip the disc towards the viewer
      var X3 = X * cr - Y2 * sr, Y3 = X * sr + Y2 * cr, depth = 0.72 + 0.28 * (Z2 + 1) / 2;
      var fade = q.core ? 1 : Math.pow(1 - q.r, 0.8), tw2 = 0.75 + 0.25 * Math.sin(t * 0.002 + q.k * 40);
      var sy2 = cy + Y3 * R, veil = sy2 <= y0 ? 1 : sy2 >= y1 ? 0.16 : 1 - 0.84 * (sy2 - y0) / (y1 - y0);   // dimmed behind the words, so nothing fights the text
      a = alpha * depth * tw2 * veil * (q.core ? 0.85 : 0.16 + 0.74 * fade);
      var sz = (q.core ? 1.25 : 0.9 + q.k * 0.9) * (0.7 + 0.5 * depth) * (R / 520 + 0.25);
      if (dark) x.fillStyle = q.core ? "rgba(255,244,248," + a + ")" : q.k > 0.88 ? "rgba(255,150,125," + a + ")" : q.r < 0.45 ? "rgba(185,178,255," + a + ")" : "rgba(95,220,205," + a + ")";
      else x.fillStyle = q.core ? "rgba(88,80,236," + a + ")" : q.k > 0.88 ? "rgba(255,111,78," + a + ")" : q.r < 0.45 ? "rgba(139,92,246," + a + ")" : "rgba(15,165,150," + a + ")";
      x.fillRect(cx + X3 * R, sy2, sz, sz);
    }
    x.globalCompositeOperation = "source-over";
  }
  function loop(t) { if (!run) return; if (t - last > 32) { last = t; draw(t); } requestAnimationFrame(loop); }
  function still() { draw(40000); }

  theme(); build();
  window.addEventListener("resize", function () { var w = window.innerWidth; if (Math.abs(w - W) > 2 || Math.abs(window.innerHeight - H) > 120) build(); if (REDUCE) still(); });
  window.addEventListener("scroll", function () { sy = window.scrollY || 0; if (REDUCE) still(); }, { passive: true });
  window.addEventListener("pointermove", function (e) { if (e.pointerType === "touch") return; tx = (e.clientX / W - 0.5) * 2; ty = (e.clientY / H - 0.5) * 2; }, { passive: true });
  document.addEventListener("themechange", function () { theme(); if (REDUCE) still(); });
  document.addEventListener("visibilitychange", function () { run = !document.hidden; if (run && !REDUCE) requestAnimationFrame(loop); });
  if (REDUCE) { still(); if (studio && window.MutationObserver) new MutationObserver(function () { show = studio.classList.contains("has-file") ? 0 : 1; still(); }).observe(studio, { attributes: true, attributeFilter: ["class"] }); }
  else requestAnimationFrame(loop);
})();
