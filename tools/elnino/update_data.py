#!/usr/bin/env python3
"""Pull NOAA's El Nino indices and write docs/elnino-2026/data/enso.json.

Run by .github/workflows/elnino-data.yml every day. Each source is optional:
if one is down the others are still written, and the file keeps the last good
copy of anything that could not be refreshed. Nothing is estimated or filled in.
"""
import json, re, sys, os, urllib.request, datetime

OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'docs', 'elnino-2026', 'data', 'enso.json')
UA = {'User-Agent': 'sahil-lab-elnino-tracker (https://sahiljangra12.github.io/elnino-2026/)'}
SRC = {
    'monthly': 'https://www.cpc.ncep.noaa.gov/data/indices/ersst5.nino.mth.91-20.ascii',
    'oni': 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt',
    'weekly': 'https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for',
    'roni': 'https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt',
    'monthly_psl': 'https://psl.noaa.gov/data/correlation/nina34.anom.data',
}
NUM = r'-?\d+(?:\.\d+)?'
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}


def get(url):
    last = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:  # noqa
            last = e
    raise last


def parse_monthly(txt):
    """YR MON NINO1+2 ANOM NINO3 ANOM NINO4 ANOM NINO3.4 ANOM"""
    rows = []
    for line in txt.splitlines():
        p = line.split()
        if len(p) == 10 and re.fullmatch(r'\d{4}', p[0]) and re.fullmatch(r'\d{1,2}', p[1]):
            v = [float(x) for x in p[2:]]
            if any(abs(x) > 90 for x in v):
                continue
            rows.append({'y': int(p[0]), 'm': int(p[1]), 'nino12': v[1], 'nino3': v[3], 'nino4': v[5], 'nino34': v[7], 'sst34': v[6]})
    return rows


def parse_seasonal(txt, ncol):
    """SEAS YR [TOTAL] ANOM"""
    rows = []
    for line in txt.splitlines():
        p = line.split()
        if len(p) == ncol and re.fullmatch(r'[A-Z]{3}', p[0]) and re.fullmatch(r'\d{4}', p[1]):
            a = float(p[-1])
            if abs(a) < 90:
                rows.append({'s': p[0], 'y': int(p[1]), 'a': a})
    return rows


def parse_weekly(txt):
    """ 03SEP1981     21.2-0.2     25.2 0.1     26.7 0.0     28.5 0.0   (Nino1+2, Nino3, Nino34, Nino4)"""
    rows = []
    pat = re.compile(r'^\s*(\d{2})([A-Z]{3})(\d{4})' + (r'\s+(\d+\.\d)\s*(-?\d+\.\d)') * 4)
    for line in txt.splitlines():
        m = pat.match(line)
        if m:
            g = m.groups()
            rows.append({'d': f'{g[2]}-{MON[g[1]]:02d}-{g[0]}', 'nino12': float(g[4]), 'nino3': float(g[6]), 'nino34': float(g[8]), 'nino4': float(g[10])})
    return rows


def parse_psl(txt):
    rows = []
    for line in txt.splitlines():
        p = line.split()
        if len(p) == 13 and re.fullmatch(r'\d{4}', p[0]):
            for i, x in enumerate(p[1:]):
                v = float(x)
                if v > -90:
                    rows.append({'y': int(p[0]), 'm': i + 1, 'nino34': round(v, 2)})
    return rows


def main():
    try:
        old = json.load(open(OUT))
    except Exception:
        old = {}
    out = {'series': dict(old.get('series', {})), 'status': {}, 'sources': SRC}
    jobs = [('monthly', parse_monthly, 400), ('oni', lambda t: parse_seasonal(t, 4), 800), ('weekly', parse_weekly, 1500),
            ('roni', lambda t: parse_seasonal(t, 3), 800), ('monthly_psl', parse_psl, 800)]
    ok = 0
    for key, fn, need in jobs:
        try:
            rows = fn(get(SRC[key]))
            if len(rows) < need:
                raise ValueError(f'only {len(rows)} rows parsed, expected at least {need}')
            out['series'][key] = rows[-260:] if key == 'weekly' else rows
            out['status'][key] = {'ok': True, 'rows': len(rows), 'last': rows[-1]}
            ok += 1
        except Exception as e:  # noqa
            out['status'][key] = {'ok': False, 'error': str(e)[:200], 'kept_previous': key in out['series']}
        print(key, out['status'][key], flush=True)
    if not ({'monthly', 'monthly_psl'} & {k for k, v in out['status'].items() if v['ok']}):
        print('No monthly Nino-3.4 series could be read. Keeping the previous file.')
        sys.exit(1)
    out['updated'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, 'w'), separators=(',', ':'))
    print('wrote', OUT, os.path.getsize(OUT), 'bytes;', ok, 'of', len(jobs), 'sources ok')


if __name__ == '__main__':
    main()
