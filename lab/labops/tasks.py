"""The scheduled jobs. Each takes a context and returns (ok, summary, details); none of them publishes anything."""
import csv, datetime as dt, io, json, re, socket, ssl, time, urllib.error, urllib.parse, urllib.request
from . import gate, registry, schedule, stats

SITE = 'https://sahillab.com'
UA = 'SahilLab-ResearchOps/1.0 (+https://sahillab.com)'
OWNER = 'sahiljangra12'
HOSTS = ['sahillab.com', 'learn.sahillab.com', 'studio.sahillab.com', 'sustainability.sahillab.com', 'medbio.sahillab.com']
WATCHED = {'sahiljangra12.github.io': 1, 'Baltimore-air': 1, 'charm-city-pulse': 1, 'nasa-open-data': 1,
           'data-ai-studio': 1, 'stats-you-can-see': 1, 'open-data-company': 1, 'grid-data-centers': 1,
           'global-sustainability-explorer': 1, 'haryana-krishi-mitra': 1, 'jhu-sustainability-app': 1,
           'replicaudit': 1, 'Thesis': 1, 'planetary-pathways': 1}
FEEDS = [  # name, repository, file, where the date is, most days it may be behind
    ('El Niño tracker', 'sahiljangra12.github.io', 'docs/elnino-2026/data/enso.json', ['updated'], 3),
    ('Grid results', 'grid-data-centers', 'docs/data/results.json', ['meta', 'data_end'], 16),
    ('CDC flu ranking', 'flu-forecast', 'docs/data/cdc_rank.json', ['report_date'], 24)]


def fetch(url, timeout=25, tries=2, headers=None):
    last = None
    for n in range(tries):
        if n:
            time.sleep(min(20, wait))
        wait = 4
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                return e.code, b''
            last = e
            hint = e.headers.get('Retry-After', '') if e.headers else ''
            wait = int(hint) if hint.isdigit() else 8
        except (OSError, ssl.SSLError) as e:
            last = e
    raise ConnectionError('%s: %s' % (url.split('?')[0], last))


def raw(repo, path):
    code, body = fetch('https://raw.githubusercontent.com/%s/%s/main/%s' % (OWNER, repo, path))
    if code != 200:
        raise ConnectionError('%s/%s answered %d' % (repo, path, code))
    return body


def cert_days(host, now):
    with socket.create_connection((host, 443), timeout=15) as s:
        with ssl.create_default_context().wrap_socket(s, server_hostname=host) as t:
            end = ssl.cert_time_to_seconds(t.getpeercert()['notAfter'])
    return int((end - now.timestamp()) // 86400)


def health(ctx):
    bad, seen = [], []
    urls = ['https://%s/' % h for h in HOSTS] + [SITE + p['page'] for p in ctx.reg['projects']]
    for u in urls:
        try:
            code, body = ctx.fetch(u)
            ok = code == 200 and len(body) > 500
        except ConnectionError:
            code, ok = 0, False
        seen.append({'url': u, 'code': code, 'ok': ok})
        if not ok:
            bad.append('%s answered %s' % (u, code or 'nothing'))
    for h in HOSTS:
        try:
            d = ctx.cert_days(h, ctx.now)
            if d < 14:
                bad.append('%s: certificate ends in %d days' % (h, d))
        except (OSError, ssl.SSLError) as e:
            bad.append('%s: certificate check failed (%s)' % (h, type(e).__name__))
    flows = []
    for repo in WATCHED:
        try:
            code, body = ctx.fetch('https://api.github.com/repos/%s/%s/actions/runs?branch=main&status=completed&per_page=40'
                                   % (OWNER, repo), headers=ctx.gh)
            if code != 200:
                raise ConnectionError('answered %d' % code)
            latest = {}
            for r in json.loads(body)['workflow_runs']:
                latest.setdefault(r['name'], r)
            for name, r in latest.items():
                flows.append({'repo': repo, 'name': name, 'result': r['conclusion'], 'at': r['updated_at']})
                if r['conclusion'] in ('failure', 'timed_out', 'startup_failure'):
                    bad.append('%s: "%s" last ended in %s' % (repo, name, r['conclusion']))
        except (ConnectionError, ValueError, KeyError) as e:
            bad.append('%s: workflows could not be read (%s)' % (repo, e))
    return not bad, '%d of %d addresses up, %d problems' % (sum(s['ok'] for s in seen), len(seen), len(bad)), \
        {'problems': bad, 'addresses': seen, 'workflows': flows}


def data(ctx):
    bad, seen = [], []
    for name, repo, path, keys, limit in FEEDS:
        try:
            v = json.loads(ctx.raw(repo, path))
            for k in keys:
                v = v[k]
            age = (ctx.today - dt.date.fromisoformat(str(v)[:10])).days
            seen.append({'name': name, 'date': str(v)[:10], 'age_days': age})
            if age > limit or age < 0:
                bad.append('%s: latest date is %s (%d days)' % (name, str(v)[:10], age))
        except (ConnectionError, ValueError, KeyError, TypeError) as e:
            bad.append('%s could not be checked (%s)' % (name, e))
    return not bad, '%d of %d feeds current' % (len(FEEDS) - len(bad), len(FEEDS)), {'problems': bad, 'feeds': seen}


def near(name, got, want, tol):
    return None if abs(got - want) <= tol else '%s is %.4g, the site says %.4g' % (name, got, want)


def email_welch(ctx, c):
    g = {}
    n = 0
    for r in csv.DictReader(io.StringIO(ctx.raw('hillstrom-email-experiment', 'data/hillstrom.csv').decode())):
        g.setdefault(r['segment'], []).append(float(r['spend']))
        n += 1
    w, e = stats.welch(g['Mens E-Mail'], g['No E-Mail']), c['expect']
    bad = [near(k, w[k], e[k], .005) for k in ('diff', 'lo', 'hi')] + [near('rows', n, e['n'], 0)]
    return [b for b in bad if b], {**{k: round(w[k], 4) for k in ('diff', 'lo', 'hi')}, 'p': float('%.3g' % w['p']), 'n': n}


def grid_aep(ctx, c):
    r = json.loads(ctx.raw('grid-data-centers', 'docs/data/results.json'))
    gw = r['headline']['since_2023']['by_zone_mw']['AEP'] / 1000
    p = r['synthetic_control']['AEP']['levels']['placebo_p_value']
    bad = [near('the AEP gap in GW', gw, c['expect']['gw'], .05)]
    if p > c['expect']['max_p']:
        bad.append('the placebo p value rose to %.3f' % p)
    return [b for b in bad if b], {'gw': gw, 'p': p, 'window': r['headline']['window']}


def trees(ctx, c):
    r = json.loads(ctx.raw('baltimore-tree-cooling', 'outputs/results.json'))
    m, q, e = r['main_2022_25_vs_2006_09_per_tree']['y15'], r['placebo_not_suitable_sites'], c['expect']
    bad = [near(k, m[k], e[k], .0005) for k in ('b', 'lo', 'hi')]
    if not q['hi'] < 0:
        bad.append('the placebo sites no longer cool, so the wording needs another look')
    return [b for b in bad if b], {'b': round(m['b'], 4), 'placebo': q['b']}


def flu_rank(ctx, c):
    s = json.loads(ctx.raw('flu-forecast', 'docs/data/cdc_rank.json'))
    v, b = s['season'], []
    if not 0 < v['rel_wis'] < c['expect']['max_rel_wis']:
        b.append('relative error is now %s' % v['rel_wis'])
    if v['ensemble']['rel_wis'] >= v['rel_wis']:
        b.append('the ensemble no longer scores better, so the caveat is out of date')
    return b, {'rel_wis': v['rel_wis'], 'rank': v['rank'], 'models': v['models'], 'report': s['report_date'],
               'weeks_scored': v['weeks_scored']}


CHECKS = {'email_welch': email_welch, 'grid_aep': grid_aep, 'trees': trees, 'flu_rank': flu_rank}


def claims(ctx):
    res, bad = ctx.state.setdefault('claims', {}), []
    for c in ctx.reg['claims']:
        try:
            why, got = CHECKS[c['check']](ctx, c)
        except Exception as e:                        # any surprise counts as a failed check
            why, got = ['could not be checked: %s: %s' % (type(e).__name__, e)], {}
        res[c['id']] = {'ok': not why, 'date': ctx.today.isoformat(), 'why': why, 'got': got}
        bad += ['%s: %s' % (c['id'], w) for w in why]
    return not bad, '%d of %d claims confirmed' % (sum(res[c['id']]['ok'] for c in ctx.reg['claims']),
                                                  len(ctx.reg['claims'])), {'problems': bad}


def literature(ctx):
    """New papers for this month's and next month's topics, from Crossref and Europe PMC. Titles and links only."""
    have = ctx.state.setdefault('papers', {})
    months = {ctx.today.strftime('%Y-%m'), (ctx.today.replace(day=28) + dt.timedelta(days=5)).strftime('%Y-%m')}
    topics = [r for r in ctx.reg['research'] if r['month'] in months]
    since = (ctx.today - dt.timedelta(days=30)).isoformat()
    new, log, bad = 0, [], []
    for r in topics:
        q = r['search']
        jobs = [('Crossref', 'https://api.crossref.org/works?' + urllib.parse.urlencode(
                    {'query.bibliographic': q, 'filter': 'from-pub-date:%s,type:journal-article' % since, 'rows': 15,
                     'select': 'DOI,title,container-title,issued'})),
                ('Europe PMC', 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?' + urllib.parse.urlencode(
                    {'query': '(%s) AND FIRST_PDATE:[%s TO %s]' % (q, since, ctx.today), 'format': 'json', 'pageSize': 15}))]
        for db, url in jobs:
            try:
                code, body = ctx.fetch(url)
                if code != 200:
                    raise ConnectionError('answered %d' % code)
                j = json.loads(body)
                if db == 'Crossref':
                    rows = [(i.get('DOI'), (i.get('title') or [''])[0], (i.get('container-title') or [''])[0]) for i in j['message']['items']]
                else:
                    rows = [(i.get('doi'), i.get('title', ''), i.get('journalTitle', '')) for i in j['resultList']['result']]
            except (ConnectionError, ValueError, KeyError) as e:
                bad.append('%s could not be searched (%s)' % (db, e))
                continue
            added = 0
            for doi, title, where in rows:
                key = (doi or '').lower()
                if not key or not title or key in have:
                    continue
                have[key] = {'title': re.sub(r'<[^>]+>|\s+', ' ', title).strip()[:300], 'where': where, 'for': r['id'], 'found': ctx.today.isoformat(),
                             'read': False}
                added += 1
            new += added
            log.append({'database': db, 'query': q, 'for': r['id'], 'date': ctx.today.isoformat(), 'since': since,
                        'returned': len(rows), 'added': added})
    ctx.state.setdefault('search_log', []).extend(log)
    ctx.state['search_log'] = ctx.state['search_log'][-400:]
    for k in sorted(have, key=lambda k: have[k]['found'])[:-600]:
        del have[k]
    if not topics:
        return True, 'No topic is scheduled for this month or next', {'problems': []}
    return not bad, '%d new papers to screen; none has been read' % new, {'problems': bad, 'log': log}


def editorial(ctx):
    """Drafts one short post per confirmed claim, from the ledger's own words. Never sends or publishes."""
    drafts, made = ctx.state.setdefault('drafts', {}), 0
    for c in ctx.reg['claims']:
        r = ctx.state.get('claims', {}).get(c['id'], {})
        if not r.get('ok') or gate.flagged_phrases(c['text']):
            drafts.pop(c['id'], None)
            continue
        p = next(p for p in ctx.reg['projects'] if p['id'] == c['project'])
        text = '%s\n\nHow we know: %s.\nWhat could make it wrong: %s.\nLimits: %s.\n\n%s%s' % (
            c['text'], c['strength'], c['against'], c['limits'], SITE, p['page'])
        if drafts.get(c['id'], {}).get('text') != text:
            drafts[c['id']] = {'text': text, 'claim': c['id'], 'made': ctx.today.isoformat(), 'status': 'REVIEW REQUIRED'}
            made += 1
    return True, '%d drafts waiting for review, %d new' % (len(drafts), made), {'problems': []}


def run_gate(ctx):
    ledger = {c['id']: c for c in ctx.reg['claims']}
    out = [{'id': i.get('id'), 'blocked_by': gate.evaluate(i, ledger, ctx.state.get('claims', {}), ctx.today)}
           for i in ctx.reg['releases']]
    ctx.state['gate'] = out
    ready = [i['id'] for i in out if not i['blocked_by']]
    return True, '%d release requests, %d ready' % (len(out), len(ready)), {'problems': [], 'requests': out}


def integrity(ctx):
    bad = registry.validate(ctx.reg)
    bad += ['%s: "%s" needs evidence' % (c['id'], p) for c in ctx.reg['claims'] for p in gate.flagged_phrases(c['text'])]
    bad += ['%s is open: %s' % (c['id'], c['issue']) for c in ctx.reg['corrections'] if c['status'] == 'OPEN']
    for c in ctx.reg['claims']:
        r = ctx.state.get('claims', {}).get(c['id'])
        if not r or not r['ok']:
            bad.append('%s is not confirmed' % c['id'])
    return not bad, '%d integrity problems' % len(bad), {'problems': bad}


def briefing(ctx):
    runs, day = ctx.state['runs'], ctx.now.astimezone(schedule.NY)
    focus = [d['name'] for d in ctx.reg['divisions'] if d['code'] in schedule.FOCUS[day.weekday()]]
    last = {}
    for k in sorted((k for k in runs if 'ok' in runs[k]), key=lambda k: runs[k].get('at', '')):
        last[k.split('@')[0]] = runs[k]
    lines = ['# Research briefing, %s' % day.strftime('%A %d %B %Y'), '', 'Today\u2019s division: ' + ' and '.join(focus), '',
             '## Checks', '']
    for j in schedule.JOBS:
        r = last.get(j[0])
        lines.append('- **%s**: %s' % (j[0], (('' if r['ok'] else 'FAILED. ') + r['summary']) if r else 'has not run yet'))
    probs = [p for r in last.values() for p in r.get('problems', [])]
    lines += ['', '## Problems', ''] + (['- ' + p for p in dict.fromkeys(probs)] or ['None found.'])
    lines += ['', '## Decisions waiting for the owner', '']
    lines += ['- %s: %s Proposed fix: %s' % (c['id'], c['issue'], c['fix']) for c in ctx.reg['corrections'] if c['status'] == 'OPEN'] or ['None.']
    up = sorted((r for r in ctx.reg['research'] if r['month'] >= ctx.today.strftime('%Y-%m')), key=lambda r: r['month'])[:3]
    lines += ['', '## Next investigations', ''] + ['- %s, %s: %s (%s)' % (r['month'], r['id'], r['question'], r['status']) for r in up]
    ctx.files['BRIEFING.md'] = '\n'.join(lines) + '\n'
    return True, 'Briefing written, %d problems listed' % len(set(probs)), {'problems': []}


def report(ctx):
    today = [(k, r) for k, r in ctx.state['runs'].items() if 'ok' in r and r.get('at', '')[:10] >= (ctx.today - dt.timedelta(days=1)).isoformat()]
    heads, bad = {}, []
    for repo in WATCHED:                              # a restore point for every monitored repository
        try:
            code, body = ctx.fetch('https://api.github.com/repos/%s/%s/commits/main' % (OWNER, repo),
                                   headers={**ctx.gh, 'Accept': 'application/vnd.github.sha'})
            if code != 200:
                raise ConnectionError('answered %d' % code)
            heads[repo] = body.decode().strip()
        except ConnectionError as e:
            bad.append('%s: restore point not recorded (%s)' % (repo, e))
    ctx.state.setdefault('restore_points', {})[ctx.today.isoformat()] = heads
    for k in sorted(ctx.state['restore_points'])[:-60]:
        del ctx.state['restore_points'][k]
    ctx.files['REPORT.md'] = '# Daily report, %s\n\n' % ctx.today + '\n'.join(
        '- %s: %s (%s)' % (k, r['summary'], 'passed' if r['ok'] else 'failed, try %d' % r['tries']) for k, r in sorted(today)) + '\n'
    return not bad, '%d jobs in the last day, %d restore points' % (len(today), len(heads)), {'problems': bad}


TASKS = {'health': health, 'data': data, 'literature': literature, 'claims': claims, 'briefing': briefing,
         'editorial': editorial, 'gate': run_gate, 'report': report, 'integrity': integrity}
