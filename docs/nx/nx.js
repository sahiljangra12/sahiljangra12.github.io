/* Sahil Lab — "Mission" design: the mission briefing, project index and small touches.
   Runs when html.nx is set by the gate in the page head. */
(function () {
  var R = document.documentElement;
  if (!R.classList.contains('nx')) return;
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // remember the chosen theme
  new MutationObserver(function () { try { localStorage.setItem('nx-theme', R.dataset.theme); } catch (e) {} })
    .observe(R, { attributes: true, attributeFilter: ['data-theme'] });

  function ready(fn) { if (document.readyState !== 'loading') fn(); else document.addEventListener('DOMContentLoaded', fn); }

  ready(function () {
    var nav = document.getElementById('nav');
    function navH() { var h = nav ? nav.getBoundingClientRect().height : 64; R.style.setProperty('--nav-h', Math.round(h) + 'px'); return h; }
    navH(); addEventListener('resize', navH);
    var home = (R.dataset.view || 'home') === 'home' && document.getElementById('home-intro');

    /* ---------- original logo film stays; the top bar reads light-on-dark over it ---------- */
    if (home) {
      var intro = document.querySelector('.logo-intro'), top = document.getElementById('top');
      if (intro && 'IntersectionObserver' in window) {
        new IntersectionObserver(function (e) { R.classList.toggle('nx-onhero', e[0].isIntersecting); }, { rootMargin: '-' + Math.round(navH()) + 'px 0px 0px 0px', threshold: 0 }).observe(intro);
        var chk = function () { var r = intro.getBoundingClientRect(); R.classList.toggle('nx-onhero', r.bottom > navH() && r.top < innerHeight); }; chk(); addEventListener('scroll', chk, { passive: true }); addEventListener('resize', chk);
      }
      /* ---------- mission briefing ---------- */
      if (top) {
        var body = top.querySelector('.cine-body'), link = top.querySelector('.cine-link');
        var flags = document.querySelector('section.flagships');
        if (flags && !flags.id) flags.id = 'flagships';
        if (link) {
          var act = el('div', 'nx-actions');
          link.parentNode.insertBefore(act, link); act.appendChild(link);
          if (flags) { var b2 = el('a', 'nx-btn', 'Flagship work <span aria-hidden="true">↓</span>'); b2.href = '#flagships'; act.appendChild(b2);
            b2.addEventListener('click', function (e) { e.preventDefault(); scrollTo({ top: flags.getBoundingClientRect().top + scrollY - navH() - 24, behavior: reduce ? 'auto' : 'smooth' }); }); }
        }
        // index of flagship and newest projects, read from the project tiles already on the page
        var kinds = {}, kindName = { study: 'Study', dash: 'Dashboard', tool: 'Tool', lab: 'Learning lab' };
        var heads = [].slice.call(document.querySelectorAll('#home-intro h3.kind-head'));
        heads.forEach(function (h) {
          var k = (h.dataset.k || h.getAttribute('data-kind') || h.textContent).toLowerCase();
          var key = /stud/.test(k) ? 'study' : /dash/.test(k) ? 'dash' : /tool/.test(k) ? 'tool' : /lab/.test(k) ? 'lab' : null;
          var ol = h.nextElementSibling; while (ol && ol.tagName !== 'OL') ol = ol.nextElementSibling;
          if (ol && key) [].forEach.call(ol.querySelectorAll(':scope > li > a'), function (a) { kinds[a.getAttribute('href')] = key; });
        });
        function info(a) {
          var t = a.querySelector('.pi-title, .fl-body b'), sm = a.querySelector('small');
          var c = (a.getAttribute('style') || '').replace(/.*--c:\s*([^;"]+).*/, '$1');
          return { href: a.getAttribute('href'), name: (t ? t.textContent : a.getAttribute('aria-label') || '').trim(), tag: sm ? sm.textContent.trim() : '', c: c || 'var(--accent)' };
        }
        var flagItems = [].map.call(document.querySelectorAll('.flag-grid > li > a'), info);
        var seen = {}; flagItems.forEach(function (i) { seen[i.href] = 1; });
        var newItems = [].map.call(document.querySelectorAll('#home-intro .home-posters > li > a'), info)
          .filter(function (i) { if (!/^New\b/i.test(i.tag) || seen[i.href]) return false; seen[i.href] = 1; return true; });
        var n = 0;
        function row(i) { n++; var k = kindName[kinds[i.href]] || 'Project';
          return '<li><a href="' + esc(i.href) + '"><span class="n">' + (n < 10 ? '0' : '') + n + '</span><span class="p">' + esc(i.name) + '</span>' +
            '<span class="f" style="--fc:' + esc(i.c) + '"><i aria-hidden="true"></i>' + esc(k) + '</span><span class="go" aria-hidden="true">→</span></a></li>'; }
        var total = (document.querySelector('.kind-filter [data-k="all"] b') || {}).textContent || '';
        var panel = el('aside', 'nx-index');
        panel.setAttribute('aria-label', 'Project index');
        panel.innerHTML = '<header><span>Project index</span><b>' + (total ? esc(total) + ' projects' : '') + '</b></header><ol>' +
          (flagItems.length ? '<li class="sep">Flagship work</li>' + flagItems.map(row).join('') : '') +
          (newItems.length ? '<li class="sep">Newest</li>' + newItems.map(row).join('') : '') +
          '</ol><footer><span>Studies · dashboards · tools · labs</span><a href="#nx-all">See all →</a></footer>';
        top.appendChild(panel);
        // counts strip
        var stats = el('div', 'nx-stats'); stats.setAttribute('aria-label', 'Projects by kind');
        var labels = { all: 'Projects', study: 'Studies', dash: 'Dashboards', tool: 'Tools', lab: 'Learning labs' };
        [].forEach.call(document.querySelectorAll('.kind-filter button[data-k]'), function (b) {
          var k = b.dataset.k, v = (b.querySelector('b') || {}).textContent || '';
          var a = el('a', '', '<b>' + esc(v) + '</b><small>' + esc(labels[k] || b.textContent) + '</small>'); a.href = '#nx-all';
          a.addEventListener('click', function (e) { e.preventDefault(); if (window.nxFolder) window.nxFolder(k === 'all' ? null : k, true); });
          stats.appendChild(a);
        });
        if (stats.children.length) top.appendChild(stats);
        panel.querySelector('footer a').addEventListener('click', function (e) { e.preventDefault(); if (window.nxFolder) window.nxFolder(null, true); });
      }
    }

    /* ---------- project folders: one folder per kind; open a folder to see its projects ---------- */
    (function () {
      var route = R.getAttribute('data-route') || 'top';
      var scope = route === 'top' ? document.getElementById('home-intro') : route === 'research' ? document.getElementById('research') : null;
      if (!scope) return;
      var heads = [].slice.call(scope.querySelectorAll('h3.kind-head'));
      if (!heads.length) return;
      var KEY = { study: 'studies', dash: 'dashboards', tool: 'tools', lab: 'labs' };
      var groups = heads.map(function (h) {
        var t = h.textContent.toLowerCase(), k = /stud/.test(t) ? 'study' : /dash/.test(t) ? 'dash' : /tool/.test(t) ? 'tool' : 'lab';
        var sub = h.nextElementSibling && h.nextElementSibling.classList.contains('kind-sub') ? h.nextElementSibling : null;
        var ol = h.nextElementSibling; while (ol && ol.tagName !== 'OL') ol = ol.nextElementSibling;
        var n = ol ? ol.querySelectorAll(':scope > li').length : 0;
        var name = (h.childNodes[0] && h.childNodes[0].nodeType === 3 ? h.childNodes[0].textContent : h.textContent.replace(/\d+\s*$/, '')).trim();
        var imgs = ol ? [].slice.call(ol.querySelectorAll('.pi-art img')).slice(0, 3).map(function (i) { return i.getAttribute('src'); }) : [];
        return { k: k, slug: KEY[k], h: h, sub: sub, ol: ol, n: n, name: name, desc: sub ? sub.textContent.trim() : '', imgs: imgs };
      }).filter(function (g) { return g.ol; });
      var filter = scope.querySelector('.kind-filter');
      var first = filter || heads[0];
      var wrap = el('div', 'nx-fold'); wrap.id = 'nx-all';
      var grid = el('div', 'nx-folders'); grid.setAttribute('role', 'list');
      groups.forEach(function (g) {
        var b = el('button', 'nx-folder nx-k-' + g.k); b.type = 'button'; b.setAttribute('role', 'listitem');
        b.setAttribute('aria-label', 'Open the ' + g.name + ' folder, ' + g.n + ' projects');
        b.innerHTML = '<span class="nx-tab" aria-hidden="true"><i></i>' + esc(g.name) + '</span>' +
          '<span class="nx-stack" aria-hidden="true">' + g.imgs.map(function (src, i) { return '<img src="' + esc(src) + '" alt="" loading="lazy" decoding="async" style="--i:' + i + '">'; }).join('') + '</span>' +
          '<span class="nx-fmeta"><b>' + esc(g.name) + '</b><em>' + g.n + (g.n === 1 ? ' project' : ' projects') + '</em></span>' +
          '<span class="nx-fdesc">' + esc(g.desc) + '</span><span class="nx-fgo">Open folder <span aria-hidden="true">→</span></span>';
        b.addEventListener('click', function () { open(g.k, true); });
        grid.appendChild(b);
      });
      var view = el('div', 'nx-fview'); view.hidden = true;
      view.innerHTML = '<div class="nx-fbar"><button class="nx-btn nx-back" type="button"><span aria-hidden="true">←</span> All folders</button>' +
        '<div class="nx-fpills" role="tablist" aria-label="Folders">' + groups.map(function (g) { return '<button type="button" role="tab" data-k="' + g.k + '">' + esc(g.name) + ' <b>' + g.n + '</b></button>'; }).join('') + '</div></div>' +
        '<div class="nx-fhead"><h3></h3><p></p></div><div class="nx-flist"></div>';
      var head0 = el('div', 'nx-foldhead', '<h3>Projects by kind</h3><p>Four folders. Open one to see its projects.</p>');
      wrap.appendChild(head0); wrap.appendChild(grid); wrap.appendChild(view);
      first.parentNode.insertBefore(wrap, first);
      if (filter) filter.classList.add('nx-gone');
      groups.forEach(function (g) { g.h.classList.add('nx-gone'); if (g.sub) g.sub.classList.add('nx-gone'); g.ol.classList.add('nx-gone'); });
      var list = view.querySelector('.nx-flist');
      view.querySelector('.nx-back').addEventListener('click', function () { open(null, true); });
      [].forEach.call(view.querySelectorAll('.nx-fpills button'), function (b) { b.addEventListener('click', function () { open(b.dataset.k, true, true); }); });
      function jump(t) { scrollTo({ top: t.getBoundingClientRect().top + scrollY - navH() - 20, behavior: reduce ? 'auto' : 'smooth' }); }
      function open(k, push, keepScroll) {
        var g = groups.filter(function (x) { return x.k === k; })[0];
        if (push) { var u = new URL(location.href); if (g) u.searchParams.set('folder', g.slug); else u.searchParams.delete('folder'); history.pushState({ nxFolder: g ? g.k : null }, '', u.pathname + u.search + u.hash); }
        if (!g) { view.hidden = true; grid.hidden = false; head0.hidden = false; groups.forEach(function (x) { x.ol.classList.add('nx-gone'); }); if (push) jump(wrap); return; }
        groups.forEach(function (x) { x.ol.classList.toggle('nx-gone', x !== g); });
        list.appendChild(g.ol);
        view.querySelector('.nx-fhead h3').innerHTML = esc(g.name) + ' <span class="kind-n">' + (g.n < 10 ? '0' : '') + g.n + '</span>';
        view.querySelector('.nx-fhead p').textContent = g.desc;
        [].forEach.call(view.querySelectorAll('.nx-fpills button'), function (b) { var on = b.dataset.k === k; b.setAttribute('aria-selected', on ? 'true' : 'false'); if (on) { var pl = b.parentNode; pl.scrollLeft = b.offsetLeft - (pl.clientWidth - b.offsetWidth) / 2; } });
        grid.hidden = true; head0.hidden = true; view.hidden = false;
        [].forEach.call(g.ol.querySelectorAll('.nx-rv'), function (x) { x.classList.add('nx-in'); });
        if (push && !keepScroll) jump(wrap);
        if (push) { var bk = view.querySelector('.nx-back'); try { bk.focus({ preventScroll: true }); } catch (e) {} }
      }
      function fromUrl(scroll) { var f = new URLSearchParams(location.search).get('folder'), k = null; for (var x in KEY) if (KEY[x] === f) k = x; open(k, false); if (scroll && k) setTimeout(function () { jump(wrap); }, 60); }
      addEventListener('popstate', function () { fromUrl(false); });
      window.nxFolder = function (k, push) { open(k, push); if (!k) jump(wrap); };
      fromUrl(true);
    })();

    /* ---------- project pages: video first, then the visit button ---------- */
    (function () {
      var route = R.getAttribute('data-route') || '';
      if (route.indexOf('s-') !== 0) return;
      var sec = document.getElementById('research'); if (!sec) return;
      var tag = sec.querySelector('p.study-tag'); if (!tag) return;
      var vid = sec.querySelector('figure.project-video');
      var poster = sec.querySelector('figure.clean-project-preview');
      var media = vid || poster; if (!media) return;
      var stage = el('div', 'nx-stage');
      tag.parentNode.insertBefore(stage, tag.nextSibling);
      stage.appendChild(media);
      if (vid && poster) poster.classList.add('nx-gone');
      var main = sec.querySelector('.research-preview-copy .hero-actions a[href]') || sec.querySelector('.hero-actions a[href]');
      if (main) {
        var href = main.getAttribute('href'), ext = /^https?:/.test(href), gh = /github\.com/.test(href);
        var tc = tag.cloneNode(true); [].forEach.call(tc.querySelectorAll('.new-badge'), function (x) { x.remove(); }); var name = (tc.textContent || '').replace(/\s+/g, ' ').trim() || 'project';
        var shown = href.replace(/^https?:\/\//, '').replace(/\/$/, '');
        if (!ext) shown = 'sahillab.com' + href.replace(/\/$/, '').replace(/#.*$/, '');
        var bar = el('div', 'nx-visit');
        var long = name.length > 20; var a = el('a', 'nx-btn primary', (gh ? (long ? 'View on GitHub' : 'View ' + esc(name) + ' on GitHub') : (long ? 'Visit the live site' : 'Visit ' + esc(name))) + ' <span aria-hidden="true">↗</span>'); a.setAttribute('aria-label', (gh ? 'View ' : 'Visit ') + name + (gh ? ' on GitHub' : ' live site'));
        a.href = href; if (ext) { a.target = '_blank'; a.rel = 'noopener'; }
        var u = el('span', 'nx-url', esc(shown));
        var more = el('a', 'nx-btn', 'About the project <span aria-hidden="true">↓</span>'); more.href = '#nx-about';
        var copy = sec.querySelector('.research-preview') || sec.querySelector('.research-preview-copy');
        if (copy && !copy.id) copy.id = 'nx-about';
        more.addEventListener('click', function (e) { var t = document.getElementById('nx-about'); if (!t) return; e.preventDefault(); scrollTo({ top: t.getBoundingClientRect().top + scrollY - navH() - 20, behavior: reduce ? 'auto' : 'smooth' }); });
        bar.appendChild(a); if (copy) bar.appendChild(more); bar.appendChild(u);
        stage.appendChild(bar);
      }
    })();

    /* ---------- touch feel: press-in, ripple from the touch point, light haptic on phones ---------- */
    (function () {
      var SEL = 'button, .button, .nx-btn, .cine-link, .nav-apply, .icon-button, .pi-open, .poster-index > li > a, .flag-grid > li > a, .nx-folder, .nx-index li a, .nx-stats a, .page-links a, .home-link, .kind-filter button, .nx-fpills button, .cs-item, .cl, .vd-open, .cp-view, .study-links a, .back-link, #navlinks a, .edu-card a, .teaser-card';
      var still = matchMedia('(prefers-reduced-motion: reduce)');
      function press(t, x, y) {
        t.classList.add('nx-press');
        t._nxAt = performance.now();
        if (still.matches) return;
        var cs = getComputedStyle(t);
        if (cs.position === 'static') t.style.position = 'relative';
        var layer = t.querySelector(':scope > .nx-rlayer');
        if (!layer) { layer = document.createElement('span'); layer.className = 'nx-rlayer'; layer.setAttribute('aria-hidden', 'true'); t.appendChild(layer); }
        var r = t.getBoundingClientRect();
        var px = x == null ? r.width / 2 : x - r.left, py = y == null ? r.height / 2 : y - r.top;
        var d = 2 * Math.max(Math.hypot(px, py), Math.hypot(r.width - px, py), Math.hypot(px, r.height - py), Math.hypot(r.width - px, r.height - py));
        var rp = document.createElement('i'); rp.className = 'nx-ripple';
        rp.style.width = rp.style.height = d + 'px'; rp.style.left = (px - d / 2) + 'px'; rp.style.top = (py - d / 2) + 'px';
        layer.appendChild(rp);
        setTimeout(function () { rp.classList.add('out'); setTimeout(function () { rp.remove(); }, 420); }, 260);
      }
      function release(t) {
        if (!t) return;
        var left = 130 - (performance.now() - (t._nxAt || 0));
        setTimeout(function () { t.classList.remove('nx-press'); }, Math.max(0, left));
      }
      var cur = null;
      document.addEventListener('pointerdown', function (e) {
        if (e.button > 0) return;
        var t = e.target.closest && e.target.closest(SEL); if (!t || t.disabled) return;
        cur = t; press(t, e.clientX, e.clientY);
        if (e.pointerType === 'touch' && navigator.vibrate) { try { navigator.vibrate(8); } catch (x) {} }
      }, { passive: true });
      ['pointerup', 'pointercancel', 'dragstart'].forEach(function (ev) { document.addEventListener(ev, function () { release(cur); cur = null; }, { passive: true }); });
      document.addEventListener('pointerleave', function () { release(cur); cur = null; }, true);
      document.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        var t = document.activeElement && document.activeElement.closest && document.activeElement.closest(SEL); if (!t) return;
        press(t, null, null); setTimeout(function () { release(t); }, 140);
      });
    })();

    /* ---------- footer coordinates ---------- */
    [].forEach.call(document.querySelectorAll('footer.wrap'), function (f) {
      if (f.querySelector('.nx-coord')) return;
      var c = el('span', 'nx-coord', 'Sahil Lab · Baltimore, Maryland · 39.33° N 76.62° W'); c.setAttribute('aria-hidden', 'true'); f.appendChild(c);
    });

    /* ---------- quiet reveal for tiles and cards ---------- */
    if (!reduce && 'IntersectionObserver' in window) {
      var rv = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('nx-in'); rv.unobserve(e.target); } }); }, { rootMargin: '0px 0px -6% 0px' });
      [].forEach.call(document.querySelectorAll('.poster-index > li, .flag-grid > li, .nx-index, .nx-stats, .edu-card, .vd-card, .cp-card, .teaser-card, .writing-entry'), function (x, i) {
        var r = x.getBoundingClientRect(); if (r.top < innerHeight && r.bottom > 0) return; // already on screen: leave it
        x.classList.add('nx-rv'); x.style.transitionDelay = ((i % 4) * 60) + 'ms'; rv.observe(x);
      });
    }

  });
})();
