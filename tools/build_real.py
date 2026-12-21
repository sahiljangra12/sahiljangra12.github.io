#!/usr/bin/env python3
"""Build the site as real pages, one per address, from the single app document docs/portfolio.html.

Each address (/, /education/, /research/, /research/<project>/, /writing/ ...) gets its own HTML page that
  * contains only the part of the app that address shows (its main section, its project block or its
    full-screen page), so a visitor downloads a fraction of the app,
  * shares one cached stylesheet (/app/site.<hash>.css) built from every style the app uses, in order,
  * links to other addresses with ordinary links, and
  * carries that page's own title, description and link-preview tags.

The app's own scripts still run on every page: a small script at the top of each page gives the app the
view it expects (the old #hash), and any in-app jump to another view opens that view's own page instead.

Run after changing docs/portfolio.html:   python3 tools/build_pages.py   (it calls this file at the end)
docs/portfolio.html stays the single source; never edit the generated pages by hand.
"""
import hashlib, html, json, os, re, sys
from bs4 import BeautifulSoup, Tag

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# full-screen sub-pages (class "page" in the app) that get an address of their own
EXTRA_OVERLAYS = {'about-me': '/about/more/', 'resume': '/resume/', 'thesis': '/research/planetary-boundaries/study/',
                  'climate-study': '/research/social-shortfall-climate-overshoot/study/'}
EXTRA_TITLES = {'about-me': ('More about me', 'Research experience, internships, fieldwork, skills, certificates and letters of recommendation for Sahil.'),
                'resume': ('Résumé', "Sahil's résumé: data science, sustainability and social research."),
                'thesis': ('Planetary Boundary Transgressions and Divergent Socio-Economic Pathways', "Sahil's undergraduate thesis at TISS: planetary pressure and human development across countries, 1990-2023."),
                'climate-study': ('Social shortfall and climate overshoot', 'Can basic needs be met within the climate boundary? A country-year panel, 1990-2022.')}
# the main section(s) each view shows
VIEW_SECTIONS = {'home': ['home-intro'], 'education': ['education'], 'research': ['research', 'data-credits'], 'about': ['about'],
                 'contact': ['contact'], 'videos': ['videos'], 'collaborate': ['collaborate'], 'commentary': ['commentary']}
KEEP_TAGS = {'script', 'style', 'link', 'noscript', 'template', 'svg', 'meta'}


def view_of(h, paths):
    if h == 'top':
        return 'home'
    if h in VIEW_SECTIONS:
        return h
    if h == 'sustainability-explorer' or h.startswith('s-'):
        return 'research'
    return None  # a full-screen page


def bundle_css(soup):
    """Move every stylesheet (local files and inline <style>) into one file, in document order."""
    parts, first = [], None
    for el in list(soup.find_all(['style', 'link'])):
        if el.name == 'link':
            if 'stylesheet' not in (el.get('rel') or []):
                continue
            href = el.get('href', '')
            if not href.startswith('/') or href.startswith('//'):
                continue  # fonts and other outside stylesheets stay as they are
            p = os.path.join(ROOT, href.split('?')[0].lstrip('/'))
            parts.append('/* %s */\n%s' % (href.split('?')[0], open(p, encoding='utf-8').read()))
        else:
            if el.get('type') not in (None, '', 'text/css') or el.get('media'):
                continue
            parts.append(el.string or ''.join(str(x) for x in el.contents))
        if first is None and el.find_parent('head') is not None:
            first = soup.new_tag('link', rel='stylesheet', href='')
            el.insert_before(first)
        el.decompose()
    css = '\n'.join(parts)
    h = hashlib.md5(css.encode('utf-8')).hexdigest()[:10]
    os.makedirs(os.path.join(ROOT, 'app'), exist_ok=True)
    for old in os.listdir(os.path.join(ROOT, 'app')):
        if old.startswith('site.') and old.endswith('.css') and old != 'site.%s.css' % h:
            os.remove(os.path.join(ROOT, 'app', old))
    open(os.path.join(ROOT, 'app', 'site.%s.css' % h), 'w', encoding='utf-8').write(css)
    first['href'] = '/app/site.%s.css' % h
    return h


def research_groups(wrap):
    """Split the research section into its index (everything before the first project) and one group per project."""
    kids = [c for c in wrap.children if isinstance(c, Tag)]
    index, groups, cur = [], {}, None
    for c in kids:
        cls = c.get('class') or []
        if c.name == 'p' and 'study-tag' in cls and c.get('id'):
            cur = c['id']
        elif c.get('id') == 'sustainability-explorer':
            cur = 'sustainability-explorer'
        if cur is None:
            index.append(c)
        else:
            groups.setdefault(cur, []).append(c)
    return index, groups


def shim(route, paths):
    """First script on every page: route old #hash links to their page, and give the app the #hash it reads."""
    return ("(function(){var R=document.documentElement,P=%s,me=%s,here=location.pathname.replace(/index\\.html$/,'');"
            "R.setAttribute('data-route',me);"
            "var h=decodeURIComponent(location.hash.slice(1));"
            "if(h&&P[h]&&P[h]!==here){location.replace(P[h]);return}"
            "if(!h&&me!=='top')history.replaceState(history.state,'',location.pathname+location.search+'#'+me);"
            "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href^=\"#\"]');if(!a||e.defaultPrevented||e.metaKey||e.ctrlKey)return;var h=decodeURIComponent(a.getAttribute('href').slice(1));if(h&&P[h]&&P[h]!==here){e.preventDefault();location.assign(P[h])}},true);"
            "function cur(){var seg='/'+(here.split('/')[1]||'');seg=seg==='/'?'/':seg+'/';[].forEach.call(document.querySelectorAll('#navlinks a'),function(a){var p=a.getAttribute('href');if(p===seg||p==='#'+me)a.setAttribute('aria-current','true');else if(a.getAttribute('aria-current')==='true')a.removeAttribute('aria-current')})}"
            "document.addEventListener('DOMContentLoaded',cur);addEventListener('load',function(){setTimeout(cur,300)});"
            "addEventListener('hashchange',function(){var h=decodeURIComponent(location.hash.slice(1));"
            "if(h==='top'&&here!=='/'){location.assign('/');return}"
            "if(h&&P[h]&&P[h]!==here)location.assign(P[h])})})()") % (json.dumps(paths, separators=(',', ':')), json.dumps(route))


def rewrite_links(soup, route, paths, ids_here):
    for a in soup.find_all('a', href=True):
        href = a['href']
        if not href.startswith('#') or len(href) < 2:
            continue
        h = href[1:]
        if h == route:
            continue
        if h in paths:
            if paths[h] != paths.get(route):
                a['href'] = paths[h]
        elif h not in ids_here:
            owner = OWNER.get(h)
            if owner and owner in paths:
                a['href'] = paths[owner] + '#' + h


OWNER = {}  # element id -> the route whose page holds it
DEAD_HTML = ''
LINKS_TO = {}  # full-screen page id -> the routes whose content links to it


def page_owners(soup, h):
    return {h}


def add_stubs(soup, removed, ids_here):
    """The app's scripts look up elements by id on every page. For each element that this page left out,
    keep an empty, hidden stand-in with the same tag, id and class, so those scripts find something and do nothing."""
    box = soup.new_tag('div', id='sl-stubs', hidden='', **{'aria-hidden': 'true'})
    seen = set()
    for r in removed:
        for el in [r] + r.find_all(id=True):
            i = el.get('id')
            if not i or i in ids_here or i in seen:
                continue
            seen.add(i)
            st = soup.new_tag('div' if el.name in ('script', 'style', 'tbody', 'thead', 'tfoot', 'tr', 'td', 'th', 'caption', 'colgroup', 'col', 'option', 'optgroup', 'li', 'dt', 'dd', 'source', 'track', 'param', 'area') else el.name, id=i)
            if el.get('class'):
                st['class'] = el['class']
            box.append(st)
        r.decompose()
    if len(box.contents):
        soup.body.insert(0, box)


def build(records):
    import build_pages as bp
    src = open(os.path.join(ROOT, 'portfolio.html'), encoding='utf-8').read()
    base = BeautifulSoup(src, 'html.parser')
    css_hash = bundle_css(base)
    # dead full-screen pages (nothing links to them) are dropped everywhere
    paths = dict(bp.PATHS); paths.update(bp.OVERLAY_PATHS); paths.update(EXTRA_OVERLAYS)
    linked = set(re.findall(r'href="#([\w-]+)"', src))
    overlays = {el['id']: el for el in base.body.find_all(recursive=False) if isinstance(el, Tag) and 'page' in (el.get('class') or []) and el.get('id')}
    dead = []
    for oid in list(overlays):
        if oid not in paths and oid not in linked:
            dead.append(overlays[oid].extract()); del overlays[oid]
    global DEAD_HTML
    DEAD_HTML = ''.join(str(d) for d in dead)
    # who owns which element id
    main = base.find(id='main-content')
    for sec in main.find_all(recursive=False):
        if isinstance(sec, Tag) and sec.get('id'):
            v = sec['id']
            for el in [sec] + sec.find_all(id=True):
                OWNER.setdefault(el['id'], {'home-intro': 'top', 'data-credits': 'research'}.get(v, v))
    wrap = base.find(id='research').find(recursive=False)
    index, groups = research_groups(wrap)
    for pid, els in groups.items():
        for e in els:
            for el in [e] + e.find_all(id=True):
                if el.get('id'):
                    OWNER[el['id']] = pid
    for oid, el in overlays.items():
        for x in [el] + el.find_all(id=True):
            OWNER[x['id']] = oid
    for a in base.find_all('a', href=True):
        t = a['href'][1:] if a['href'].startswith('#') else None
        if t in overlays and t not in paths:
            host = None
            for par in a.parents:
                if isinstance(par, Tag) and par.get('id') in OWNER:
                    host = OWNER[par['id']]; break
            LINKS_TO.setdefault(t, set()).add(host or 'top')
    template = str(base)
    meta = {r['path']: r for r in records}
    pages = {}
    routes = [(h, p) for h, p in paths.items()]
    for h, path in routes:
        soup = BeautifulSoup(template, 'html.parser')
        view = view_of(h, paths)
        removed = [x for x in BeautifulSoup(DEAD_HTML, 'html.parser').find_all(recursive=False) if isinstance(x, Tag)]
        body = soup.body
        # full-screen pages: keep only this route's one
        for el in list(body.find_all(recursive=False)):
            if not isinstance(el, Tag):
                continue
            cls = el.get('class') or []
            if 'page' in cls and el.get('id'):
                oid = el['id']
                if oid != h and not (oid not in paths and LINKS_TO.get(oid) and LINKS_TO[oid] & page_owners(soup, h)):
                    removed.append(el); el.extract()
            elif view != 'home' and (el.name == 'header' and el.get('id') == 'top' or 'logo-intro' in cls or 'float-logo' in cls):
                removed.append(el); el.extract()
            elif view != 'home' and el.get('id') in ('f1-ticker',):
                removed.append(el); el.extract()
        m = soup.find(id='main-content')
        keep = VIEW_SECTIONS.get(view, [])
        for sec in list(m.find_all(recursive=False)):
            if isinstance(sec, Tag) and sec.name not in KEEP_TAGS and sec.get('id') not in keep:
                removed.append(sec); sec.extract()
        rw = soup.find(id='research')
        if rw is not None:
            w = rw.find(recursive=False)
            idx, grp = research_groups(w)
            if h == 'research':
                drop = [e for els in grp.values() for e in els]
            else:
                drop = [e for e in idx if e.name not in KEEP_TAGS and 'section-head' not in (e.get('class') or [])] + \
                       [e for pid, els in grp.items() if pid != h for e in els]
            for e in drop:
                if e.name not in KEEP_TAGS:
                    removed.append(e); e.extract()
        ids_here = {el['id'] for el in soup.find_all(id=True)}
        rewrite_links(soup, h, paths, ids_here)
        add_stubs(soup, removed, ids_here)
        # head: this page's own title, description and link preview
        r = meta.get(path)
        head = soup.head
        for el in list(head.find_all(['title'])) + [x for x in head.find_all('meta') if x.get('name') in ('description', 'robots', 'theme-color', 'twitter:card', 'twitter:title', 'twitter:description', 'twitter:image', 'author') or (x.get('property') or '').startswith('og:')] + head.find_all('link', rel='canonical') + head.find_all('link', rel='icon'):
            el.decompose()
        if r:
            new_head = bp.head_tags(path, r['app_hash'], r['title'], r['desc'], r.get('jsonld'), r.get('noindex'))
        else:
            t, d = EXTRA_TITLES.get(h, (h, ''))
            new_head = bp.head_tags(path, h, t, d, None, False)
        frag = BeautifulSoup(new_head, 'html.parser')
        sc = soup.new_tag('script'); sc.string = shim(h, paths)
        head.insert(0, sc)
        anchor = sc
        for el in list(frag.contents):
            anchor.insert_after(el); anchor = el
        pages[path] = '<!doctype html>\n' + str(soup).replace('<!DOCTYPE html>', '', 1).lstrip()
    for path, doc in pages.items():
        d = os.path.join(ROOT, path.strip('/'))
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(doc)
    # unknown addresses: the home page, not indexed; old #links on it still find their page
    s404 = BeautifulSoup(pages['/'], 'html.parser')
    for c in s404.find_all('link', rel='canonical'):
        c.decompose()
    s404.head.find('script').insert_after(BeautifulSoup('<meta name="robots" content="noindex">', 'html.parser'))
    open(os.path.join(ROOT, '404.html'), 'w', encoding='utf-8').write('<!doctype html>\n' + str(s404).replace('<!doctype html>', '', 1).lstrip())
    import build_pages as bp
    urls = sorted(pages)
    open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        ''.join('  <url><loc>%s%s</loc></url>\n' % (bp.SITE, u) for u in urls) + '</urlset>\n')
    return pages, css_hash
