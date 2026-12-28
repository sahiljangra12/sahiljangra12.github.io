/* Sahil Lab — opening film and live hero.
   A sunrise over the Earth's limb from orbit (NASA Blue Marble texture), then a satellite draws the
   Sahil Lab logo's arc and the logo resolves. The logo art itself is never altered: it is only revealed.
   Plays once per session; afterwards the scene opens straight to its final, slowly moving state. */
import * as THREE from '/vendor/three.module.js';

const host = document.getElementById('nx-hero');
if (host) start(host);

function start(host) {
  const gl = host.querySelector('.nx-gl');
  const fx = host.querySelector('.nx-fx');
  const R = document.documentElement;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const params = new URLSearchParams(location.search);
  const Q = (k, d) => params.has(k) ? parseFloat(params.get(k)) : d;
  const FILM = params.has('nxframe') ? parseFloat(params.get('nxframe')) : null; // test hook: render one moment
  let seen = false;
  try { seen = sessionStorage.getItem('nx-film') === '1'; } catch (e) {}
  const playFilm = FILM === null && !reduce && !seen;
  const T_END = 6.2;               // length of the opening, seconds
  let t0 = performance.now() - (playFilm ? 0 : T_END * 1000);
  if (FILM !== null) t0 = performance.now() - FILM * 1000;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas: gl, antialias: true, alpha: false, powerPreference: 'high-performance', preserveDrawingBuffer: FILM !== null });
  } catch (e) { host.classList.add('nx-nogl'); finish(); return; }
  const small = Math.min(innerWidth, innerHeight) < 700;
  const DPR = Math.min(devicePixelRatio || 1, small ? 2 : 2);
  renderer.setPixelRatio(DPR);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.setClearColor(0x000000, 1);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.01, 400);

  /* ---------- stars ---------- */
  const N = small ? 1400 : 2600, pos = new Float32Array(N * 3), mag = new Float32Array(N), ph = new Float32Array(N);
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < N; i++) {
    const u = rnd() * 2 - 1, th = rnd() * Math.PI * 2, r = Math.sqrt(1 - u * u);
    pos.set([r * Math.cos(th) * 150, u * 150, r * Math.sin(th) * 150], i * 3);
    mag[i] = Math.pow(rnd(), 5.0); ph[i] = rnd() * 6.283;
  }
  const sg = new THREE.BufferGeometry();
  sg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  sg.setAttribute('mag', new THREE.BufferAttribute(mag, 1));
  sg.setAttribute('ph', new THREE.BufferAttribute(ph, 1));
  const starMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uT: { value: 0 }, uA: { value: 0 }, uPx: { value: DPR } },
    vertexShader: `attribute float mag; attribute float ph; uniform float uT; uniform float uPx; varying float vA;
      void main(){ vec4 mv=modelViewMatrix*vec4(position,1.); gl_Position=projectionMatrix*mv;
        float tw=.75+.25*sin(uT*(.6+ph*.35)+ph*7.);
        vA=(.30+.90*mag)*tw; gl_PointSize=(1.2+mag*2.8)*uPx; }`,
    fragmentShader: `uniform float uA; varying float vA;
      void main(){ vec2 d=gl_PointCoord-.5; float r=dot(d,d); float a=smoothstep(.25,0.,r);
        gl_FragColor=vec4(vec3(.86,.9,1.)*a*vA*uA,1.); }`
  });
  scene.add(new THREE.Points(sg, starMat));

  /* ---------- Earth ---------- */
  const tex = new THREE.TextureLoader().load(small ? '/nx/earth-2k.webp' : '/nx/earth-4k.webp', () => { texReady = true; });
  let texReady = false;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const sun = new THREE.Vector3();
  const earthMat = new THREE.ShaderMaterial({
    uniforms: { uDay: { value: tex }, uSun: { value: sun }, uCam: { value: camera.position }, uSunPx: { value: new THREE.Vector2() }, uRise: { value: 0 }, uScale: { value: 1000 } },
    vertexShader: `varying vec2 vUv; varying vec3 vN; varying vec3 vW;
      void main(){ vUv=uv; vN=normalize(mat3(modelMatrix)*normal); vec4 w=modelMatrix*vec4(position,1.); vW=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }`,
    fragmentShader: `uniform sampler2D uDay; uniform vec3 uSun; uniform vec3 uCam; uniform vec2 uSunPx; uniform float uRise; uniform float uScale; varying vec2 vUv; varying vec3 vN; varying vec3 vW;
      void main(){ vec3 n=normalize(vN); vec3 v=normalize(uCam-vW); float d=dot(n,uSun);
        vec3 day=texture2D(uDay,vUv).rgb; day=pow(day,vec3(1.18))*1.06;
        float lit=smoothstep(-.12,.32,d);
        vec3 c=day*(.06+1.15*max(d,0.))*lit;
        c+=vec3(1.,.42,.16)*.07*exp(-pow((d-.03)*7.,2.))*smoothstep(-.2,.1,d);   // warm terminator
        vec3 h=normalize(uSun+v); float sp=pow(max(dot(n,h),0.),60.)*lit; float ocean=step(day.b,day.r*.8+.06)<.5?1.:0.;
        c+=vec3(1.,.93,.82)*sp*.35*ocean;
        float rim=pow(1.-max(dot(n,v),0.),3.2);
        c+=vec3(.30,.56,1.)*rim*(.06+.95*smoothstep(-.35,.4,d));
        c+=vec3(.012,.02,.04)*(1.-lit);                                             // faint earthshine on the night side
        float dd=length(gl_FragCoord.xy-uSunPx)/uScale; c+=vec3(1.,.55,.25)*.22*exp(-dd*14.)*uRise; c+=vec3(.25,.45,1.)*.035*exp(-dd*4.)*uRise;
        gl_FragColor=vec4(c,1.); }`
  });
  const earth = new THREE.Mesh(new THREE.SphereGeometry(1, 160, 120), earthMat);
  scene.add(earth);
  const atmMat = new THREE.ShaderMaterial({
    side: THREE.BackSide, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uSun: { value: sun }, uGain: { value: 1 }, uSunPx: { value: new THREE.Vector2() }, uRise: { value: 0 }, uScale: { value: 1000 } },
    vertexShader: `varying vec3 vNv; varying vec3 vNw; void main(){ vNv=normalize(normalMatrix*normal); vNw=normalize(mat3(modelMatrix)*normal); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `uniform vec3 uSun; uniform float uGain; uniform vec2 uSunPx; uniform float uRise; uniform float uScale; varying vec3 vNv; varying vec3 vNw;
      void main(){ float i=pow(max(0.,0.62-dot(vNv,vec3(0.,0.,1.))),6.0);
        float s=smoothstep(-.5,.45,dot(vNw,uSun));
        float dd=length(gl_FragCoord.xy-uSunPx)/uScale; float near=exp(-dd*7.)*uRise;
        vec3 col=mix(vec3(.20,.45,1.),vec3(.55,.76,1.),s); col=mix(col,vec3(1.,.62,.32),near*.75);
        gl_FragColor=vec4(col*i*(.14+1.05*s+3.4*near)*uGain,1.); }`
  });
  const atm = new THREE.Mesh(new THREE.SphereGeometry(1.009, 160, 120), atmMat);
  scene.add(atm);

  /* ---------- 2D layer: sun flare, satellite, logo ---------- */
  const ctx = fx.getContext('2d');
  const logo = new Image(); let logoReady = false;
  logo.onload = () => { logoReady = true; }; logo.src = '/assets/lab/sahil-lab-logo-tight.png';
  const LW = 1442, LH = 347, STAR = [1386, 55];
  const swoosh = x => 0.00045536 * x * x - 1.356928 * x + 1067.527;   // centre line of the logo's arc (fitted to the art)
  let W = 0, H = 0;

  function size() {
    const r = host.getBoundingClientRect(); W = Math.max(1, r.width); H = Math.max(1, r.height);
    renderer.setSize(W, H, false); fx.width = Math.round(W * DPR); fx.height = Math.round(H * DPR);
    camera.aspect = W / H; camera.updateProjectionMatrix();
  }
  size(); addEventListener('resize', size);

  const ease = x => x <= 0 ? 0 : x >= 1 ? 1 : 1 - Math.pow(1 - x, 3);
  const inout = x => x <= 0 ? 0 : x >= 1 ? 1 : x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  const seg = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));

  function layout() { // where the logo sits, in CSS px
    const portrait = H > W * 1.05;
    const lw = Math.min(W * (portrait ? .84 : .5), 860), lh = lw * LH / LW;
    return { x: (W - lw) / 2, y: H * (portrait ? .36 : .38) - lh / 2, w: lw, h: lh, portrait };
  }

  function frame(now) {
    const t = (now - t0) / 1000;
    const L = layout();
    // camera: low orbit; the view tilts up from the planet to the horizon
    const k = inout(seg(t, 0, 4.2));
    const dist = L.portrait ? 1.34 : 1.22;
    const rad = Math.asin(1 / dist);                       // angular radius of the planet
    const half = camera.fov * Math.PI / 360;
    const want = (L.portrait ? Q('hp',0.20) : Q('hl',0.46)) * half;          // horizon this far below the centre of frame
    const tiltEnd = rad + want, tiltStart = rad - half * 1.25;
    const tilt = tiltStart + (tiltEnd - tiltStart) * k;
    camera.position.set(0, 0, dist);
    camera.lookAt(0, Math.sin(tilt) * 10, dist - Math.cos(tilt) * 10);
    camera.updateMatrixWorld();
    // sunrise point: a spot on the horizon right of centre; the sun rises just behind it
    const rise = ease(seg(t, 0.9, 4.8));
    const SXP = W * (L.portrait ? 0.70 : 0.665);
    const ly0 = limbAt(SXP);
    const sunPx = [SXP, ly0 === null ? H * 0.7 : ly0];
    {
      const rc = new THREE.Raycaster(); rc.setFromCamera(new THREE.Vector2(SXP / W * 2 - 1, -(sunPx[1] / H * 2 - 1)), camera);
      const d = rc.ray.direction.clone().normalize(), o = rc.ray.origin;
      const tP = -o.dot(d); const P = o.clone().addScaledVector(d, tP).normalize();        // tangent point on the planet
      const e = -0.10 + 0.17 * rise;                                                     // sun elevation over the horizon
      sun.copy(d).multiplyScalar(Math.cos(e)).addScaledVector(P, Math.sin(e)).addScaledVector(d, -Q('lat', 0.0)).normalize();
      sun.addScaledVector(new THREE.Vector3(0, 0, 1), Q('fwd', 0.16)).normalize();       // a little light on the near side
    }
    earthMat.uniforms.uSunPx.value.set(sunPx[0] * DPR, (H - sunPx[1]) * DPR);
    atmMat.uniforms.uSunPx.value.set(sunPx[0] * DPR, (H - sunPx[1]) * DPR);
    earthMat.uniforms.uRise.value = rise; atmMat.uniforms.uRise.value = rise;
    earthMat.uniforms.uScale.value = atmMat.uniforms.uScale.value = Math.max(W, H) * DPR;
    earth.rotation.set(Q('rx',0.55), Q('ry',-1.2) + t * 0.010, 0.0);   // Atlantic and the Americas near the limb
    atmMat.uniforms.uGain.value = 0.35 + 0.65 * ease(seg(t, 0.6, 3.6));
    starMat.uniforms.uT.value = t; starMat.uniforms.uA.value = ease(seg(t, 0.0, 1.4));
    renderer.render(scene, camera);

    // 2D effects
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0); ctx.clearRect(0, 0, W, H);
    // sun: a bright point resting on the horizon, with a thin streak along it
    const fl = ease(seg(t, 1.5, 3.4)) * (1 - 0.30 * ease(seg(t, 3.8, 5.8))) * (0.95 + 0.05 * Math.sin(t * 1.3));
    if (fl > 0.002) flare(sunPx[0], sunPx[1] - 1 - 3 * rise, fl);

    // satellite: travels along the logo's arc and becomes the logo's star
    const lx = L.x, ly = L.y, sc = L.w / LW;
    const p = inout(seg(t, 2.7, 4.3));
    const reveal = ease(seg(t, 3.9, 5.2));
    if (logoReady) {
      if (reveal >= 1) { ctx.globalAlpha = 1; ctx.drawImage(logo, lx, ly, L.w, L.h); }
      else if (reveal > 0 || p > 0) drawLogoReveal(lx, ly, L.w, L.h, sc, p, reveal);
    }
    if (p > 0 && p < 1.0001 && t < 4.9) {
      const x0 = 1040, x1 = STAR[0];
      const xa = x0 + (x1 - x0) * p, ya = p > .985 ? STAR[1] : swoosh(xa);
      const gx = lx + xa * sc, gy = ly + ya * sc;
      // trail
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      const n = 26; let prev = null;
      for (let i = 0; i <= n; i++) {
        const q = Math.max(0, p - i * 0.012), xb = x0 + (x1 - x0) * q, yb = swoosh(xb);
        const pt = [lx + xb * sc, ly + yb * sc];
        if (prev) { ctx.strokeStyle = `rgba(210,228,255,${0.55 * (1 - i / n)})`; ctx.lineWidth = Math.max(0.6, 2.2 * sc * 2 * (1 - i / n)); ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(pt[0], pt[1]); ctx.stroke(); }
        prev = pt;
      }
      glint(gx, gy, 1, sc);
      ctx.restore();
    }
    // star flash when the satellite arrives
    const fla = seg(t, 4.25, 4.45) * (1 - seg(t, 4.45, 5.4));
    if (fla > 0) { ctx.save(); ctx.globalCompositeOperation = 'lighter'; glint(lx + STAR[0] * sc, ly + STAR[1] * sc, 1.8 * fla, sc); ctx.restore(); }

    if (t >= T_END && !host.classList.contains('nx-done')) finish();
    if (FILM !== null) { host.classList.toggle('nx-done', t >= T_END - 1.0); return; }
    if (running) raf = requestAnimationFrame(frame);
  }

  function limbAt(x) { // screen-space y of the horizon at column x (search down the column)
    const ndcX = x / W * 2 - 1; const ray = new THREE.Raycaster();
    let lo = 0, hi = H, hit = false;
    const test = y => { ray.setFromCamera(new THREE.Vector2(ndcX, -(y / H * 2 - 1)), camera); const o = ray.ray.origin, d = ray.ray.direction; const b = o.dot(d), c = o.dot(o) - 1; return b * b - c > 0 && -b - Math.sqrt(Math.max(0, b * b - c)) > 0; };
    if (!test(H - 1)) return null;
    for (let i = 0; i < 22; i++) { const m = (lo + hi) / 2; if (test(m)) { hi = m; hit = true; } else lo = m; }
    return hit ? hi : null;
  }

  function flare(x, y, a) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const R1 = Math.max(W, H);
    let g = ctx.createRadialGradient(x, y, 0, x, y, R1 * .30);
    g.addColorStop(0, `rgba(255,246,226,${.95 * a})`); g.addColorStop(.06, `rgba(255,214,160,${.45 * a})`);
    g.addColorStop(.3, `rgba(120,170,255,${.10 * a})`); g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    // anamorphic streak along the horizon
    const len = W * .62 * a;
    g = ctx.createLinearGradient(x - len, 0, x + len, 0);
    g.addColorStop(0, 'rgba(140,190,255,0)'); g.addColorStop(.5, `rgba(235,244,255,${.75 * a})`); g.addColorStop(1, 'rgba(140,190,255,0)');
    ctx.fillStyle = g; ctx.fillRect(x - len, y - 1.1, len * 2, 2.2);
    ctx.globalAlpha = .35 * a; ctx.fillRect(x - len * .6, y - 3.5, len * 1.2, 7); ctx.globalAlpha = 1;
    // core
    g = ctx.createRadialGradient(x, y, 0, x, y, 26);
    g.addColorStop(0, `rgba(255,255,255,${a})`); g.addColorStop(1, 'rgba(255,240,220,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, 26, 0, 6.3); ctx.fill();
    ctx.restore();
  }

  function glint(x, y, a, sc) {
    const r = Math.max(10, 70 * sc) * a;
    let g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, `rgba(255,255,255,${Math.min(1, a)})`); g.addColorStop(.25, `rgba(210,228,255,${.35 * Math.min(1, a)})`); g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.3); ctx.fill();
    ctx.fillStyle = `rgba(255,255,255,${.8 * Math.min(1, a)})`;
    ctx.fillRect(x - r * 1.6, y - .6, r * 3.2, 1.2); ctx.fillRect(x - .6, y - r * 1.1, 1.2, r * 2.2);
  }

  const off = document.createElement('canvas'), octx = off.getContext('2d');
  function drawLogoReveal(x, y, w, h, sc, p, reveal) {
    off.width = Math.round(w * DPR); off.height = Math.round(h * DPR);
    octx.setTransform(1, 0, 0, 1, 0, 0); octx.clearRect(0, 0, off.width, off.height);
    octx.globalCompositeOperation = 'source-over'; octx.drawImage(logo, 0, 0, off.width, off.height);
    // mask: the arc and star appear behind the satellite; the letters wipe in left to right
    octx.globalCompositeOperation = 'destination-in';
    const s = off.width / LW, edge = 90 * s;
    const fx2 = (-120 + (LW + 240) * reveal) * s;
    const g = octx.createLinearGradient(fx2 - edge, 0, fx2 + edge, 0);
    g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    octx.fillStyle = g; octx.fillRect(0, 0, off.width, off.height);
    const blur = (1 - reveal) * 6;
    ctx.save();
    if (reveal > 0) { if (blur > .3 && 'filter' in ctx) ctx.filter = `blur(${blur.toFixed(2)}px)`; ctx.drawImage(off, x, y, w, h); ctx.filter = 'none'; }
    // the arc and star appear crisp behind the satellite
    if (p > 0) {
      const xa = 1040 + (STAR[0] - 1040) * p;
      ctx.beginPath();
      const band = 10;
      for (let X = 1040; X <= xa; X += 8) { const Y = swoosh(X); if (X === 1040) ctx.moveTo(x + X * sc, y + (Y - band) * sc); else ctx.lineTo(x + X * sc, y + (Y - band) * sc); }
      for (let X = Math.floor(xa / 8) * 8; X >= 1040; X -= 8) ctx.lineTo(x + X * sc, y + (swoosh(X) + band) * sc);
      ctx.closePath();
      if (p > .97) ctx.rect(x + (STAR[0] - 70) * sc, y, 140 * sc, 115 * sc);
      ctx.clip(); ctx.globalAlpha = .96; ctx.drawImage(logo, x, y, w, h);
    }
    ctx.restore();
  }

  let running = true, raf = 0, visible = true;
  function finish() {
    host.classList.add('nx-done'); R.classList.add('nx-film-done');
    try { sessionStorage.setItem('nx-film', '1'); } catch (e) {}
  }
  function go() { if (!raf && running && visible && !document.hidden) raf = requestAnimationFrame(t => { raf = 0; frame(t); }); }
  // wrap frame so raf bookkeeping stays right
  const _frame = frame;
  frame = function (now) { raf = 0; _frame(now); };

  if (FILM !== null) { const wait = () => (texReady && logoReady) ? frame(performance.now()) & (host.dataset.ready = '1') : setTimeout(wait, 50); wait(); return; }
  if (reduce) { const once = () => (texReady && logoReady) ? frame(performance.now()) : setTimeout(once, 60); finish(); once(); return; }
  // start the clock once the texture and logo have loaded, so nobody sees a blank planet
  const begin = () => { if (!(texReady && logoReady)) return setTimeout(begin, 40); if (playFilm) t0 = performance.now(); host.classList.add('nx-live'); go(); };
  begin();
  new IntersectionObserver(e => { visible = e[0].isIntersecting; if (visible) go(); }).observe(host);
  document.addEventListener('visibilitychange', go);
}
