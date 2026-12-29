"""Runs every job that is due. Usage: python -m labops.run --state DIR [--only claims,health] [--now 2027-01-01T12:00:00Z]"""
import argparse, datetime as dt, json, os, sys
from . import registry, schedule, tasks


class Context:
    def __init__(self, now, reg, state, fetch=None, raw=None, cert_days=None):
        self.now, self.reg, self.state, self.files = now, reg, state, {}
        self.today = now.astimezone(schedule.NY).date()
        self.fetch, self.raw, self.cert_days = fetch or tasks.fetch, raw or tasks.raw, cert_days or tasks.cert_days
        tok = os.environ.get('GITHUB_TOKEN') if os.environ.get('GITHUB_ACTIONS') else None
        self.gh = {'Authorization': 'Bearer ' + tok} if tok else {}


def execute(jobs, ctx):
    """Runs the jobs in order. One failing job never stops the others."""
    for job in jobs:
        key = schedule.slot_key(job, ctx.now)
        r = ctx.state['runs'].setdefault(key, {'tries': 0})
        r['tries'] += 1
        try:
            ok, summary, detail = tasks.TASKS[job[0]](ctx)
        except Exception as e:
            ok, summary, detail = False, 'stopped by an error', {'problems': ['%s: %s: %s' % (job[0], type(e).__name__, e)]}
        r.update(ok=ok, summary=summary, problems=detail.get('problems', [])[:40], at=ctx.now.strftime('%Y-%m-%dT%H:%M:%SZ'))
        ctx.files['latest/%s.json' % job[0]] = json.dumps({'at': r['at'], 'ok': ok, 'summary': summary, **detail}, indent=1, ensure_ascii=False)
        print(('PASS ' if ok else 'FAIL ') + key + ': ' + summary)
        for p in r['problems']:
            print('     - ' + p)
    for k in sorted(ctx.state['runs'], key=lambda k: ctx.state['runs'][k].get('at', ''))[:-400]:
        del ctx.state['runs'][k]


def save(folder, ctx):
    for name, text in {**ctx.files, 'state.json': json.dumps(ctx.state, indent=1, ensure_ascii=False, sort_keys=True)}.items():
        path = os.path.join(folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(path + '.tmp', path)


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--state', required=True)
    a.add_argument('--only', default='')
    a.add_argument('--now', default='')
    a = a.parse_args(argv)
    now = dt.datetime.fromisoformat(a.now.replace('Z', '+00:00')) if a.now else dt.datetime.now(dt.timezone.utc)
    reg = registry.load_all()
    reg['releases'] = registry.load('releases')
    bad = registry.validate(reg)
    if bad:
        print('The registry is not valid, so nothing ran:\n- ' + '\n- '.join(bad))
        return 2
    try:
        with open(os.path.join(registry.HERE, 'control.json'), encoding='utf-8') as f:
            control = json.load(f)
    except (OSError, ValueError):
        control = {}
    path = os.path.join(a.state, 'state.json')
    state = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:      # a damaged state file stops the run instead of being replaced
            state = json.load(f)
    state.setdefault('runs', {})
    if a.only and control.get('paused', True) is False:
        want = a.only.split(',')
        unknown = [w for w in want if w not in tasks.TASKS]
        if unknown:
            print('Unknown job: ' + ', '.join(unknown))
            return 2
        jobs = [j for j in schedule.JOBS if j[0] in want and j[0] not in control.get('disabled', [])]
    else:
        jobs = schedule.due(now, state['runs'], control)
    if not jobs:
        print('Paused.' if control.get('paused', True) is not False else 'Nothing is due.')
        return 0
    ctx = Context(now, reg, state)
    execute(jobs, ctx)
    save(a.state, ctx)
    wrong = [k for k, v in state.get('claims', {}).items() if not v['ok']]
    if wrong and any(j[0] == 'claims' for j in jobs):  # a published number no longer holds: make the run fail loudly
        print('::error::Published claims no longer confirmed: ' + ', '.join(wrong))
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
