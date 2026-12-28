/* Sahil Lab — "Mission" design (preview). Builds the space hero, the mission briefing and small touches.
   Runs only when html.nx is set by the preview gate in the page head. */
(function () {
  var R = document.documentElement;
  if (!R.classList.contains('nx')) return;
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // remember the theme chosen while previewing
  new MutationObserver(function () { try { localStorage.setItem('nx-theme', R.dataset.theme); } catch (e) {} })
    .observe(R, { attributes: true, attributeFilter: ['data-theme'] });

  function ready(fn) { if (document.readyState !== 'loading') fn(); else document.addEventListener('DOMContentLoaded', fn); }

  ready(function () {
    var nav = document.getElementById('nav');
    function navH() { var h = nav ? nav.getBoundingClientRect().height : 64; R.style.setProperty('--nav-h', Math.round(h) + 'px'); return h; }
    navH(); addEventListener('resize', navH);
    var home = (R.dataset.view || 'home') === 'home' && document.getElementById('home-intro');

    /* ---------- hero ---------- */
    if (home) {
      var intro = document.querySelector('.logo-intro'), top = document.getElementById('top');
      var hero = el('section', '', '');
      hero.id = 'nx-hero'; hero.setAttribute('aria-label', 'Sahil Lab — data, statistics and AI');
      hero.innerHTML =
        '<img class="nx-poster" alt="" src="/nx/hero-still.webp" decoding="async">' +
        '<canvas class="nx-gl" aria-hidden="true"></canvas><canvas class="nx-fx" aria-hidden="true"></canvas>' +
        '<i class="nx-shade" aria-hidden="true"></i>' +
        '<p class="nx-tag">Data <span aria-hidden="true">·</span> Statistics <span aria-hidden="true">·</span> AI<small>New evidence, simply explained</small></p>' +
        '<div class="nx-hud">' +
          '<span class="nx-tl" aria-hidden="true">Sahil Lab<b>/</b>Research in data, statistics &amp; AI</span>' +
          '<span class="nx-tr"><i aria-hidden="true"></i><span>UTC <time class="nx-utc">--:--:--</time></span></span>' +
          '<span class="nx-bl" aria-hidden="true">39.33° N<b>·</b>76.62° W<b>/</b>Baltimore, Maryland</span>' +
          '<span class="nx-br" aria-hidden="true">Earth · NASA Blue Marble</span>' +
          '<a class="nx-cue" href="#top">Scroll</a>' +
        '</div>' +
        '<button class="nx-skip" type="button">Skip intro</button>';
      (intro || top).parentNode.insertBefore(hero, intro || top);
      function lift() { hero.style.marginTop = '0px'; var y = hero.getBoundingClientRect().top + scrollY; hero.style.marginTop = (y > 0 ? -y : 0) + 'px'; }
      lift(); addEventListener('resize', lift); addEventListener('load', lift);
      hero.querySelector('.nx-skip').addEventListener('click', function () {
        try { sessionStorage.setItem('nx-film', '1'); } catch (e) {} location.reload();
      });
      hero.querySelector('.nx-cue').addEventListener('click', function (e) {
        e.preventDefault(); var t = document.getElementById('top'); if (t) scrollTo({ top: t.getBoundingClientRect().top + scrollY - navH() + 1, behavior: reduce ? 'auto' : 'smooth' });
      });
      // UTC clock
      var utc = hero.querySelector('.nx-utc');
      (function tick() { var d = new Date(); utc.textContent = d.toISOString().slice(11, 19); setTimeout(tick, 1000 - d.getMilliseconds()); })();
      // the 3D scene
      var gl = !!(function () { try { var c = document.createElement('canvas'); return c.getContext('webgl2') || c.getContext('webgl'); } catch (e) { return null; } })();
      if (gl) { var m = document.createElement('script'); m.type = 'module'; m.src = '/nx/nx-hero.js?v=1'; document.body.appendChild(m); }
      else { hero.classList.add('nx-nogl', 'nx-live', 'nx-done'); }
      // top bar reads light-on-dark while it sits over the hero
      if ('IntersectionObserver' in window) {
        var io = new IntersectionObserver(function (e) { R.classList.toggle('nx-onhero', e[0].isIntersecting); }, { rootMargin: '-' + Math.round(navH()) + 'px 0px 0px 0px', threshold: 0 });
        io.observe(hero);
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
          a.addEventListener('click', function (e) { e.preventDefault(); b.click(); var f = document.querySelector('.kind-filter'); if (f) scrollTo({ top: f.getBoundingClientRect().top + scrollY - navH() - 24, behavior: reduce ? 'auto' : 'smooth' }); });
          stats.appendChild(a);
        });
        if (stats.children.length) top.appendChild(stats);
        panel.querySelector('footer a').addEventListener('click', function (e) { e.preventDefault(); var f = document.querySelector('.kind-filter'); if (f) scrollTo({ top: f.getBoundingClientRect().top + scrollY - navH() - 24, behavior: reduce ? 'auto' : 'smooth' }); });
      }
    }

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

    /* ---------- preview badge ---------- */
    var bd = el('div', 'nx-badge', '<i aria-hidden="true"></i><span>Preview · new design</span><a href="?preview=off">Exit</a>');
    document.body.appendChild(bd);
    bd.querySelector('a').addEventListener('click', function (e) { e.preventDefault(); try { sessionStorage.removeItem('nx'); } catch (x) {} location.href = location.pathname; });
  });
})();
