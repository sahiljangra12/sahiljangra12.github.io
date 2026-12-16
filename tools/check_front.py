"""Run after build_pages.py to check internal links and the search index."""
import json
from pathlib import Path
from urllib.parse import urlsplit
from bs4 import BeautifulSoup

root = Path(__file__).resolve().parents[1] / 'docs'
errors = []
for route in ('/', '/lab/', '/research/'):
    page = BeautifulSoup((root / route.strip('/') / 'index.html').read_bytes(), 'lxml')
    assert urlsplit(page.select_one('link[rel=canonical]')['href']).path == route
    for el in page.select('a[href],img[src],script[src],link[rel=stylesheet]'):
        url = urlsplit(el.get('href') or el['src'])
        if url.netloc or not url.path:
            continue
        dest = root / url.path.lstrip('/')
        if dest.is_dir():
            dest /= 'index.html'
        if not dest.is_file():
            errors.append(str(dest))
    if route == '/research/':
        rows = {a['href'] for a in page.select('a.row')}
        data = json.loads((root / 'assets/directory.json').read_text(encoding='utf-8'))
        assert rows == {p['url'] for p in data if p['url'].startswith('/research/')}
        assert len(rows) == len(page.select('a.row'))
assert not errors, errors
print('Checked front pages and search entries.')
