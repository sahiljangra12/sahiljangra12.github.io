#!/usr/bin/env python3
"""Builds the division, standards and plan pages from the registry.

  python3 lab/build_site.py                 writes docs/divisions/
  python3 lab/build_site.py --preview DIR   writes a self-contained copy for review

Nothing here is typed twice: projects, claims, plans and corrections come from lab/registry/, and charts from the
projects' own data. The pages stay out of search engines and the sitemap until lab/registry/site.json says "live": true."""
import argparse, hashlib, html, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from labops import gate, registry, stats

DOCS = os.path.join(HERE, '..', 'docs')
SITE = 'https://sahillab.com'
e = lambda s: html.escape(str(s), quote=True)
MONTHS = 'January February March April May June July August September October November December'.split()
THUMB = {'social-shortfall-climate-overshoot': 'planetary-pathways', 'planetary-boundaries': 'thesis', 'street-trees': 'baltimore-tree-cooling',
         'krishi-mitra-haryana': 'haryana-krishi-mitra', 'medbio-research-assistant': 'medbio-ai', 'policy-audit': 'policyaudit',
         'energy-transition': 'energy-transition-analysis', 'search-adversarial-agent': 'ai-search-adversarial-agent'}
INTRO = {
    'theoremdrive': ('How sure can a study be?', 'Mathematics and statistics: how to design a study, measure uncertainty and know when a method fails.'),
    'tensorignition': ('AI that shows its working', 'AI tools for data, built on one rule: a language model may plan and explain, but every number comes from code that ran.'),
    'stratadynamo': ('Reading a changing planet', 'Climate, heat, air and land, from the whole Pacific down to one street in Baltimore.'),
    'bodhfoundry': ('Learn it by moving it', 'Free lessons and labs in statistics, data science and AI, where you change something and see what happens.'),
    'vitalparallax': ('Forecasts, scored in public', 'Population health from public, aggregated data. Nothing here is a diagnosis or medical advice.'),
    'asankhorbit': ('The economy, read from open data', 'Energy, prices, cities and development, from official public sources.'),
    'proofgravity': ('Every claim, traced and re-checked', 'The lab’s quality control. It recomputes published numbers from their source data and keeps the list of what is wrong.'),
    'naadforge': ('Research you can watch', 'Short films and visual explainers that carry a finding from the data to the public.')}


def long_date(s):
    y, m, d = s.split('-')
    return '%d %s %s' % (int(d), MONTHS[int(m) - 1], y)


class Site:
    def __init__(self, preview):
        self.preview, self.used = preview, set()
        self.reg = registry.load_all()
        bad = registry.validate(self.reg)
        if bad:
            sys.exit('The registry is not valid:\n- ' + '\n- '.join(bad))
        self.logos = json.load(open(os.path.join(HERE, 'site', 'logos.json')))
        self.divs = self.reg['divisions']
        self.by = {d['code']: d for d in self.divs}
        self.live = registry.load('site').get('live') is True
        self.uid = 0

    # ---------- addresses ----------
    def page(self, slug, frm):
        """Address of one of these pages ('' = the overview), seen from another."""
        if self.preview:
            return (slug or 'index') + '.html'
        up = '../' if frm else ''
        return up + (slug + '/' if slug else '') or './'

    def asset(self, path, frm):
        if self.preview:
            self.used.add(path)
            return path
        return ('../../' if frm else '../') + path

    def logo(self, slug, kind):
        L, self.uid = self.logos[slug][kind], self.uid + 1
        body = re.sub(r'(id="|url\(#)([\w-]+)', lambda m: '%s%s-%d' % (m[1], m[2], self.uid), L['body'])
        name = next(d['name'] for d in self.divs if d['slug'] == slug)
        return '<svg class="%s" viewBox="%s" %s>%s</svg>' % ('mk' if kind == 'mark' else 'wd', L['box'],
               'aria-hidden="true"' if kind == 'mark' else 'role="img" aria-label="%s"' % e(name), body)

    # ---------- shell ----------
    def shell(self, slug, title, desc, body, div=None):
        logo = self.asset('assets/lab/sahil-lab-logo-tight.png', slug)
        style = '--ad:%s;--al:%s' % (div['dark'], div['light']) if div else ''
        opts = '<option value="">Divisions</option>' + ''.join('<option value="%s"%s>%s</option>' % (
            e(self.page(d['slug'], slug)), ' selected' if d['slug'] == slug else '', d['name']) for d in self.divs)
        nav = ''.join('<a href="%s"%s>%s</a>' % (self.page(s, slug), ' aria-current="page"' if s == slug else '', t)
                      for s, t in (('', 'All divisions'), ('standards', 'Standards'), ('plan', '2027 plan')))
        css, js = (self.asset('divisions/' + n, slug) if self.preview else ('../' if slug else '') + n for n in self.files)
        meta = '' if self.live else '<meta name="robots" content="noindex">'
        note = '' if self.live else '<div class="note"><div class="w">Preview. The division names are still being checked and these pages are not public yet.</div></div>'
        url = '%s/divisions/%s' % (SITE, slug + '/' if slug else '')
        return '''<!DOCTYPE html>
<html lang="en" data-theme="dark" style="%s"><head><meta charset="utf-8"><title>%s</title>
<meta name="claude:search" content="%s">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="%s">%s
<link rel="canonical" href="%s"><meta property="og:title" content="%s"><meta property="og:description" content="%s"><meta property="og:url" content="%s">
<script>try{var t=localStorage.getItem('nx-theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}catch(e){}</script>
<link rel="stylesheet" href="%s"></head><body>
<a class="skip" href="#main">Skip to content</a>%s
<header class="top"><div class="w"><a class="home" href="%s/" aria-label="Sahil Lab home"><span class="lab" style="-webkit-mask-image:url(%s);mask-image:url(%s)"></span></a><nav aria-label="Lab">%s</nav>
<select class="sw" id="switch" aria-label="Go to a division">%s</select>
<button class="btn" id="theme" aria-label="Switch between light and dark"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 010 18z" fill="currentColor"/></svg></button></div></header>
<main id="main">%s</main>
<footer><div class="w"><nav aria-label="Footer">%s<a href="%s/collaborate/">Collaborate</a><a href="%s/about/">About Sahil</a><a href="%s/contact/">Contact</a></nav>
<p>Sahil Lab is an independent project by Sahil, a graduate student at Johns Hopkins University. It is not a unit of the university, and its divisions are not separate organizations.</p></div></footer>
<script src="%s"></script></body></html>
''' % (e(style), e(title), e(desc), e(desc), meta, url, e(title), e(desc), url, css, note, SITE, logo, logo, nav, opts, body, nav, SITE, SITE, SITE, js)

    # ---------- pieces ----------
    def projects(self, code, frm):
        out = []
        for p in (p for p in self.reg['projects'] if p['division'] == code):
            img = self.asset('assets/posters/thumbs/%s-poster-thumb.webp' % THUMB.get(p['id'], p['id']), frm)
            out.append('<li><a href="%s%s"><img src="%s" alt="" loading="lazy" width="640" height="360"><h3>%s</h3><p>%s</p></a></li>'
                       % (SITE, p['page'], img, e(p['title']), e(p['description'])))
        return '<ul class="pj">%s</ul>' % ''.join(out) if out else ''

    def plan_rows(self, rows, frm, with_div):
        return '<ul class="rows">%s</ul>' % ''.join(
            '<li id="%s"><div><h3>%s</h3><p class="m sm">%s%s</p></div><div><h3>%s</h3><p class="meas">%s</p><dl><dt>Design</dt><dd>%s</dd><dt>Data</dt><dd>%s</dd><dt>Known limits</dt><dd>%s</dd><dt>Ethics</dt><dd>%s</dd></dl></div><span class="st no">%s</span></li>'
            % (r['id'], MONTHS[int(r['month'][5:]) - 1] + ' ' + r['month'][:4], r['id'],
               '<br>' + self.by[r['division']]['name'] if with_div else '', e(r['title']), e(r['question']), e(r['design']), e(r['data']),
               e(r['limits']), e(r['ethics']), r['status'].capitalize()) for r in rows)

    def ledger(self, claims):
        name = {p['id']: p for p in self.reg['projects']}
        state = {k: json.load(open(os.path.join(HERE, 'registry', 'checked.json'))).get(k) for k in [c['id'] for c in claims]}
        out = []
        for c in claims:
            r = state[c['id']]
            st = ('<span class="st ok">Confirmed %s</span>' % long_date(r['date']) if r['ok'] else '<span class="st bad">Failed %s</span>' % long_date(r['date'])) if r else '<span class="st no">Not checked</span>'
            p = name[c['project']]
            out.append('<li id="%s"><div><h3><a href="%s%s">%s</a></h3><p class="m sm">%s<br>%s</p></div><div><p class="meas">%s</p><dl><dt>Why believe it</dt><dd>%s</dd><dt>What cuts against it</dt><dd>%s</dd><dt>Limits</dt><dd>%s</dd><dt>Source file</dt><dd><a href="%s">%s</a></dd></dl></div>%s</li>'
                       % (c['id'], SITE, p['page'], e(p['title']), c['id'], c['category'].capitalize(), e(c['text']), e(c['strength']), e(c['against']),
                          e(c['limits']), e(c['source'].replace('raw.githubusercontent.com', 'github.com').replace('/main/', '/blob/main/')), e(c['source'].split('/')[-1]), st))
        return '<ul class="rows">%s</ul>' % ''.join(out)

    def corrections(self):
        name = {p['id']: p['title'] for p in self.reg['projects']}
        return '<ul class="rows">%s</ul>' % ''.join(
            '<li><div><h3>%s</h3><p class="m sm">%s<br>Found %s</p></div><div><p class="meas">%s</p><dl><dt>Cause</dt><dd>%s</dd><dt>Effect</dt><dd>%s</dd><dt>Fix</dt><dd>%s</dd></dl></div><span class="st %s">%s</span></li>'
            % (e(name[c['project']]), c['id'], long_date(c['found']), e(c['issue']), e(c['cause']), e(c['effect']), e(c['fix']),
               'warn' if c['status'] == 'OPEN' else 'ok', c['status'].capitalize()) for c in self.reg['corrections'])

    # ---------- figures, one per division, all from real data ----------
    def fig_theoremdrive(self, frm):
        t = {n: round(stats.t_critical(n - 1), 6) for n in (3, 5, 10, 20, 50, 100, 200)}
        return '''<h2>What “95%% confident” means</h2><p class="m sm">Each bar is one study of the same thing. The line is the truth, which a real study never sees. Red bars missed it.</p>
<canvas id="ci" role="img" data-t='%s' style="color:var(--a)"></canvas>
<div class="big"><div><b id="now"></b><span>intervals caught the truth this time</span></div><div><b id="all"></b><span id="tot"></span></div></div>
<div class="ctl"><label for="n">People in each study: <strong id="nv"></strong><input type="range" id="n" min="0" max="6" value="2"></label>
<div class="sm">Shape of the population<div class="seg"><button data-shape="bell" aria-pressed="true">Even</button><button data-shape="skew" aria-pressed="false">Lopsided</button></div></div></div>
<div class="acts" style="margin-top:14px"><button class="btn p" id="run">Run 100 studies</button><button class="btn" id="many">Run 5,000</button></div>
<p class="cap">Try it: with a lopsided population and small studies, fewer than 95%% of the intervals are right, because the formula assumes a bell shape or a large sample.</p>''' % json.dumps(t)

    def fig_tensorignition(self, frm):
        r = json.load(open(os.path.join(HERE, 'registry', 'checked.json')))['CL-0001']['got']
        rows = [('Question', 'Did the men’s email raise spending?', 0), ('Data', 'Hillstrom email trial, %s customers' % format(r['n'], ','), 0),
                ('Plan', 'Compare two group averages without assuming equal spread', 0),
                ('Code runs', 'Welch test: difference %.4f, interval %.4f to %.4f' % (r['diff'], r['lo'], r['hi']), 1),
                ('Second check', 'A separate program gives the same three numbers', 1),
                ('In words', '$%.2f more per customer, and between $%.2f and $%.2f is plausible' % (r['diff'], r['lo'], r['hi']), 0),
                ('Export', 'The answer keeps its code and its source file', 0)]
        return '<h2>How a question becomes a number</h2><p class="m sm">A real example from the lab’s email study. The steps in colour are done by code, never by a language model.</p><ol class="steps">%s</ol>' % ''.join(
            '<li%s><b>%s</b><span>%s</span></li>' % (' class="x"' if x else '', a, e(b)) for a, b, x in rows)

    def fig_stratadynamo(self, frm):
        d = json.load(open(os.path.join(DOCS, 'elnino-2026', 'data', 'enso.json')))
        s = [x for x in d['series']['oni'] if x['y'] >= 1980]
        last, W, H, m = s[-1], 660, 300, 3.0
        y = lambda v: 140 - v / m * 125
        bw = (W - 54) / len(s)
        bars = ''.join('<rect x="%.2f" y="%.1f" width="%.2f" height="%.1f" fill="%s"/>' % (
            54 + i * bw, min(y(x['a']), y(0)), bw * .86, abs(y(x['a']) - y(0)), '#ff6b57' if x['a'] > 0 else '#4aa3ff') for i, x in enumerate(s))
        yrs = ''.join('<text x="%.1f" y="%d">%d</text>' % (54 + next(i for i, x in enumerate(s) if x['y'] == t) * bw, H - 4, t) for t in (1980, 1990, 2000, 2010, 2020))
        peak = max(s[:-1], key=lambda x: x['a'] if x['y'] < 2026 else -9)
        px = 54 + s.index(peak) * bw
        return '''<h2>The central Pacific is %.1f&nbsp;°C warmer than normal</h2><p class="m sm">Three-month sea surface temperature against normal there. Red is El Niño, blue is La Niña.</p>
<svg class="ch" viewBox="0 0 %d %d" role="img" aria-label="Oceanic Niño Index from 1980. The latest value is %.2f degrees above normal. The highest value before 2026 was %.2f in %d.">
%s%s%s<text class="hi" x="%d" y="%.1f" text-anchor="end">Latest: +%.2f</text><text class="old" x="%.1f" y="%.1f" text-anchor="end">%d: +%.2f</text></svg>
<p class="cap">NOAA Oceanic Niño Index, September to November %d. <a href="%s/elnino-2026/">Open the live tracker</a></p>''' % (
            last['a'], W, H, last['a'], peak['a'], peak['y'],
            ''.join('<text x="46" y="%.1f" text-anchor="end">%s</text><path d="M54 %.1fH%d" stroke="var(--line)"/>' % (y(v) + 4, ('+' if v > 0 else '−' if v < 0 else '') + str(abs(v)), y(v), W) for v in (2, 1, 0, -1, -2)),
            bars, yrs, W, y(last['a']) - 9, last['a'], px + 8, y(peak['a']) - 9, peak['y'], peak['a'], last['y'], SITE)

    def fig_bodhfoundry(self, frm):
        ch = [('Describing data', 1, 4), ('Chance', 5, 9), ('From sample to truth', 10, 14), ('Testing claims', 15, 17),
              ('Learning from evidence', 18, 19), ('Relationships', 20, 23), ('Prediction', 24, 29)]
        return '<h2>Datawise: 29 short films in seven chapters</h2><p class="m sm">From your first average to a neural network. Nothing is locked.</p><ol class="steps">%s</ol><p class="cap">Free, with no account. Your progress stays in your browser.</p>' % ''.join(
            '<li class="x"><b>Films %d to %d</b><span><a href="https://learn.sahillab.com/curriculum/#part-%d">%s</a></span></li>' % (a, b, i + 1, t) for i, (t, a, b) in enumerate(ch))

    def fig_vitalparallax(self, frm):
        d = json.load(open(os.path.join(HERE, 'registry', 'checked.json')))['CL-0004']['got']
        v = json.load(open(os.path.join(HERE, 'registry', 'flu_season.json')))
        bars = [('CDC baseline', v['baseline'], 0), ('Trio, this lab', d['rel_wis'], 1), ('CDC ensemble of all teams', v['ensemble'], 0), ('Best single model', v['best'], 0)]
        rows = ''.join('<text x="0" y="%d"%s>%s</text><rect x="0" y="%d" width="%.1f" height="22" rx="4" fill="%s"/><text class="hi" x="%.1f" y="%d">%.2f</text>' % (
            16 + i * 64, ' class="hi"' if me else '', n, 25 + i * 64, 530 * x, 'var(--a)' if me else 'var(--mute)', 530 * x + 10, 41 + i * 64, x) for i, (n, x, me) in enumerate(bars))
        return '''<h2>Flu forecasts with %d%% less error than the baseline</h2><p class="m sm">Forecast error this season, relative to the CDC hub’s baseline model. Shorter is better.</p>
<svg class="ch" viewBox="0 0 620 250" role="img" aria-label="Relative error: %s">%s</svg>
<p class="cap">Scored by the CDC FluSight team, report of %s. Trio ranks %d of %d. Only %d of its weeks have been scored, so this will move. <a href="%s/flu-forecast/">See every forecast</a></p>''' % (
            round(100 * (1 - d['rel_wis'])), e(', '.join('%s %.2f' % (n, x) for n, x, _ in bars)), rows, long_date(d['report']), d['rank'], d['models'], d['weeks_scored'], SITE)

    def fig_asankhorbit(self, frm):
        g = json.load(open(os.path.join(HERE, 'registry', 'grid_series.json')))
        a, b, mo = g['actual'], g['synthetic'], g['months']
        roll = lambda z: [sum(z[i - 11:i + 1]) / 12 for i in range(11, len(z))]
        A, B, mm = roll(a), roll(b), mo[11:]
        W, H, lo, hi = 660, 300, 92, 118
        x = lambda i: 54 + i * (W - 54) / (len(A) - 1)
        y = lambda v: 14 + (hi - v) / (hi - lo) * (H - 44)
        line = lambda z: 'M' + 'L'.join('%.1f %.1f' % (x(i), y(v)) for i, v in enumerate(z))
        s = mm.index('2023-01')
        return '''<h2>One grid zone broke away in 2023</h2><p class="m sm">Electricity demand in the AEP zone (Ohio and Appalachia), and what similar zones suggest it would have been. 12-month average; 100 is the average for 2019 to 2022.</p>
<svg class="ch" viewBox="0 0 %d %d" role="img" aria-label="Actual demand follows the comparison until 2023, then rises well above it.">%s
<path d="M%.1f 14V%d" stroke="var(--mute)" stroke-dasharray="4 5"/><path d="%s" fill="none" stroke="var(--mute)" stroke-width="2.5"/><path d="%s" fill="none" stroke="var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<text class="hi" x="%.1f" y="%.1f" text-anchor="end">Actual</text><text x="%.1f" y="%.1f" text-anchor="end">Similar zones</text>%s</svg>
<p class="cap">The gap is about 2.3 GW. Zone data cannot show how much of it is data centers. Source: EIA Form 930. <a href="%s/grid-data-centers/">Open the study</a></p>''' % (
            W, H, ''.join('<path d="M54 %.1fH%d" stroke="var(--line)"/><text x="46" y="%.1f" text-anchor="end">%d</text>' % (y(v), W, y(v) + 4, v) for v in (95, 100, 105, 110, 115)),
            x(s), H - 30, line(B), line(A), W - 74, y(A[-1]) + 4, W, y(B[-1]) + 34,
            ''.join('<text x="%.1f" y="%d" text-anchor="middle">%s</text>' % (x(mm.index(t + '-01')), H - 6, t) for t in ('2020', '2021', '2022', '2023', '2024', '2025', '2026')), SITE)

    def fig_proofgravity(self, frm):
        got = json.load(open(os.path.join(HERE, 'registry', 'checked.json')))
        n, ok = len(self.reg['claims']), sum(got.get(c['id'], {}).get('ok') is True for c in self.reg['claims'])
        opened = sum(c['status'] == 'OPEN' for c in self.reg['corrections'])
        name = {p['id']: p['title'] for p in self.reg['projects']}
        return '<h2>What we have checked so far</h2><div class="big"><div><b>%d of %d</b><span>ledger claims confirmed from source</span></div><div><b>%d</b><span>correction%s open</span></div></div><ol class="steps">%s</ol><p class="cap">Only four headline claims are in the ledger. The rest of the site has not been through it yet. These are the lab’s own checks, not outside peer review.</p>' % (
            ok, n, opened, '' if opened == 1 else 's', ''.join('<li class="x"><b>%s</b><span><a href="#%s">%s</a></span></li>' % (
                'Confirmed' if got.get(c['id'], {}).get('ok') else 'Not confirmed', c['id'], e(name[c['project']])) for c in self.reg['claims']))

    def fig_naadforge(self, frm):
        v = [('grid-data-centers', 'Grid / Data Centers'), ('baltimore-tree-cooling', 'Street trees'), ('flu-forecast', 'Flu forecast'), ('planetary-pathways', 'Climate overshoot')]
        import glob
        have = {os.path.basename(p)[:-14] for p in glob.glob(os.path.join(DOCS, 'assets', 'videos', '*-explainer.jpg'))}
        v += [(s, s.replace('-', ' ')) for s in sorted(have) if s not in {a for a, _ in v}]
        v = [x for x in v if x[0] in have][:9]
        return '<h2>90-second films from the projects</h2><p class="m sm">Each covers the question, the data, the method and the result.</p><div class="films">%s</div><p class="cap"><a href="%s/videos/">Watch all the films</a></p>' % (
            ''.join('<a href="%s/videos/"><img src="%s" alt="Film: %s" loading="lazy"></a>' % (SITE, self.asset('assets/videos/%s-explainer.jpg' % s, frm), e(t)) for s, t in v), SITE)

    # ---------- pages ----------
    def division(self, d):
        s, (title, lead) = d['slug'], INTRO[d['slug']]
        plan = [r for r in self.reg['research'] if r['division'] == d['code']]
        body = '<section class="hero"><div class="w"><div class="g"><div><div class="id">%s%s</div><h1>%s</h1><p class="m meas">%s</p><div class="acts">%s</div></div><div class="fig">%s</div></div></div></section>' % (
            self.logo(s, 'mark'), self.logo(s, 'word'), e(title), e(lead),
            {'PG': '<a class="btn p" href="#ledger">See the claims</a><a class="btn" href="%s">Release rules</a>' % self.page('standards', s),
             'NF': '<a class="btn p" href="%s/videos/">Watch the films</a>' % SITE}.get(d['code'], '<a class="btn p" href="#projects">See the projects</a>' + ('<a class="btn" href="#plan">Planned research</a>' if plan else '')),
            getattr(self, 'fig_' + s)(s))
        if d['code'] == 'PG':
            body += '<section class="sec" id="ledger"><div class="w"><h2>The evidence ledger</h2><p class="m meas">Each claim is recomputed from its source file. If the number moves or the file cannot be read, the claim is marked as failed.</p>%s</div></section>' % self.ledger(self.reg['claims'])
            body += '<section class="sec" id="corrections"><div class="w"><h2>Corrections</h2><p class="m meas">Problems found in published work stay listed here after they are fixed.</p>%s</div></section>' % self.corrections()
        pj = self.projects(d['code'], s)
        if pj:
            body += '<section class="sec" id="projects"><div class="w"><h2>Projects</h2>%s</div></section>' % pj
        if plan:
            body += '<section class="sec" id="plan"><div class="w"><h2>Planned for 2027</h2><p class="m meas">These are questions, not findings. None has started.</p>%s</div></section>' % self.plan_rows(plan, s, False)
        mine = {p['id'] for p in self.reg['projects'] if p['division'] == d['code']}
        cl = [c for c in self.reg['claims'] if c['project'] in mine]
        if cl and d['code'] != 'PG':
            body += '<section class="sec" id="evidence"><div class="w"><h2>Claims we have checked</h2>%s</div></section>' % self.ledger(cl)
        return self.shell(s, d['name'] + ' · Sahil Lab', '%s, a division of Sahil Lab. %s' % (d['name'], lead), body, d)

    def overview(self):
        rows = ''.join('<li style="--ad:%s;--al:%s"><a style="--a:var(--x%s)" href="%s">%s<span>%s</span><span class="m">%s</span><span class="go" aria-hidden="true">→</span></a></li>' % (
            d['dark'], d['light'], d['code'], self.page(d['slug'], ''), self.logo(d['slug'], 'mark'), self.logo(d['slug'], 'word'), e(INTRO[d['slug']][1])) for d in self.divs)
        name = lambda c: self.by[c]['name']
        idx = [dict(t=p['title'], d=p['description'], v=name(p['division']), k='Project', u=SITE + p['page']) for p in self.reg['projects']]
        idx += [dict(t=r['title'], d=r['question'], v=name(r['division']), k='Planned research', u=self.page('plan', '') + '#' + r['id']) for r in self.reg['research']]
        pd = {p['id']: p for p in self.reg['projects']}
        idx += [dict(t=pd[c['project']]['title'] + ': checked claim', d=c['text'], v='ProofGravity', k='Claim', u=self.page('proofgravity', '') + '#' + c['id']) for c in self.reg['claims']]
        idx += [dict(t='Correction ' + c['id'], d=c['issue'], v='ProofGravity', k='Correction', u=self.page('proofgravity', '') + '#corrections') for c in self.reg['corrections']]
        idx += [dict(t=t, d=x, v='Sahil Lab', k='Method', u=self.page('standards', '') + '#' + a) for t, x, a in (
            ('Research status', 'The thirteen steps from proposed to peer-reviewed', 'status'), ('Release gate', 'What must be true before anything is published', 'gate'))]
        colours = '<style>:root{%s}:root[data-theme=light]{%s}</style>' % (';'.join('--x%s:%s' % (d['code'], d['dark']) for d in self.divs), ';'.join('--x%s:%s' % (d['code'], d['light']) for d in self.divs))
        body = colours + '''<section class="hero"><div class="w"><h1>Eight divisions, one standard of evidence</h1>
<p class="m meas">Sahil Lab studies climate, energy, health, cities and AI with open data. Each division covers one field, and all of them publish under the same rules.</p>
<div class="srch" role="search"><input id="q" type="search" placeholder="Search projects, claims and plans" aria-label="Search projects, claims and plans" autocomplete="off"><button class="btn" id="clear">Clear</button></div>
<p class="m sm" id="count" role="status" style="margin-top:12px"></p><ul class="rows" id="res" style="border:0"></ul></div></section>
<section style="padding-bottom:clamp(40px,5vw,72px)"><div class="w"><ul class="dv">%s</ul></div></section>
<script type="application/json" id="index">%s</script>''' % (rows, json.dumps(idx, ensure_ascii=False).replace('<', '\\u003c'))
        return self.shell('', 'Divisions · Sahil Lab', 'The eight divisions of Sahil Lab, with a search across its projects, planned research, checked claims and corrections.', body)

    def standards(self):
        doc = {'PROPOSED': 'A question worth asking', 'PROTOCOL DRAFTED': 'The method is written down', 'PROTOCOL APPROVED': 'The plan is frozen before results are seen',
               'DATA VALIDATED': 'Source, units and gaps are checked', 'ANALYSIS IN PROGRESS': 'Work is under way', 'ANALYSIS COMPLETED': 'Results exist but are unreviewed',
               'INTERNAL REVIEW': 'The lab is looking for faults', 'COMPUTATIONALLY REPRODUCED': 'A clean rebuild gives the same numbers', 'PUBLIC WORKING PAPER': 'Released, not peer-reviewed',
               'INDEPENDENTLY REPLICATED': 'Someone outside the lab found the same', 'PEER-REVIEWED': 'Accepted by a journal', 'CORRECTED': 'Changed after release, with the reason', 'WITHDRAWN': 'No longer supported'}
        body = '''<section class="hero"><div class="w"><h1>What has to be true before we publish</h1><p class="m meas">A program applies these rules to every release request. If anything is missing, out of date or unknown, the answer is no.</p></div></section>
<section class="sec" id="gate"><div class="w"><h2>The release gate</h2><div class="two" style="margin-top:26px"><div><h3>Every release needs</h3><ul>%s<li>Stated limitations</li><li>Every claim confirmed from its source in the last %d days</li><li>No serious open problem</li><li>Sahil’s dated approval</li></ul></div>
<div><h3>A qualified person must also approve</h3><ul><li>New claims that one thing causes another</li><li>Medical claims</li><li>Research with participants or personal data</li><li>Policy conclusions</li><li>Journal submissions</li></ul><p class="m sm" style="margin-top:14px">An AI system cannot be that person, and neither can the author.</p>
<h3 style="margin-top:28px">Words that stop a release</h3><p class="m" style="margin-top:8px">%s.</p></div></div></div></section>
<section class="sec" id="status"><div class="w"><h2>Research status</h2><p class="m meas">Each project carries one of thirteen labels. The later ones need proof from outside the lab.</p><ol class="lad">%s</ol></div></section>
<section class="sec"><div class="w"><h2>Twelve questions every result must answer</h2><ol class="lad">%s</ol></div></section>''' % (
            ''.join('<li>%s</li>' % c.replace('_', ' ').capitalize() for c in gate.CHECKS), gate.MAX_AGE_DAYS, e(', '.join(p.capitalize() if i == 0 else p for i, p in enumerate(gate.FLAGGED))),
            ''.join('<li><strong>%s</strong><br><span class="m sm">%s</span></li>' % (s.capitalize(), doc[s]) for s in registry.STATUSES),
            ''.join('<li>%s</li>' % q for q in ('What question are we answering?', 'Why does it matter?', 'What evidence supports the answer?', 'Where did the data come from?', 'How was the analysis done?', 'Can another qualified researcher reproduce it?', 'What did we assume?', 'What could make the conclusion wrong?', 'What else could explain it?', 'How much uncertainty remains?', 'What has really been verified?', 'What is still unknown?')))
        return self.shell('standards', 'Research standards · Sahil Lab', 'The rules Sahil Lab applies before publishing: the release gate, research status labels and twelve questions every result must answer.', body)

    def plan(self):
        body = '<section class="hero"><div class="w"><h1>The questions for 2027</h1><p class="m meas">One investigation a month. These are proposals: none has a protocol or a result yet, and the order can change with the evidence.</p></div></section><section class="sec" style="border:0;padding-top:0"><div class="w">%s</div></section>' % self.plan_rows(self.reg['research'], 'plan', True)
        return self.shell('plan', '2027 research plan · Sahil Lab', 'Twelve proposed Sahil Lab investigations for 2027, one a month, each with its question, design, data, limits and ethics.', body)

    def write(self, out):
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(out)
        self.files = []
        for n in ('site.css', 'site.js'):
            b = open(os.path.join(HERE, 'site', n), 'rb').read()
            f = n.replace('.', '.%s.' % hashlib.sha256(b).hexdigest()[:8])
            self.files.append(f)
            os.makedirs(os.path.join(out, 'divisions') if self.preview else out, exist_ok=True)
            open(os.path.join(out, 'divisions', f) if self.preview else os.path.join(out, f), 'wb').write(b)
        pages = {'': self.overview(), 'standards': self.standards(), 'plan': self.plan(), **{d['slug']: self.division(d) for d in self.divs}}
        for slug, text in pages.items():
            path = os.path.join(out, (slug or 'index') + '.html') if self.preview else os.path.join(out, slug, 'index.html')
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, 'w', encoding='utf-8').write(text)
        for a in self.used:
            if a.startswith('assets/'):
                os.makedirs(os.path.dirname(os.path.join(out, a)), exist_ok=True)
                shutil.copy(os.path.join(DOCS, a), os.path.join(out, a))
        print('%d pages written to %s' % (len(pages), os.path.relpath(out)))


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--preview')
    a = a.parse_args()
    Site(bool(a.preview)).write(a.preview or os.path.join(DOCS, 'divisions'))
