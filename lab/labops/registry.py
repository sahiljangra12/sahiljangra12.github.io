"""Loads the registry and refuses anything malformed. Used by the scheduler, the gate and the page builder."""
import datetime as dt, json, os, re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(HERE, 'registry')
STATUSES = ['PROPOSED', 'PROTOCOL DRAFTED', 'PROTOCOL APPROVED', 'DATA VALIDATED', 'ANALYSIS IN PROGRESS',
            'ANALYSIS COMPLETED', 'INTERNAL REVIEW', 'COMPUTATIONALLY REPRODUCED', 'PUBLIC WORKING PAPER',
            'INDEPENDENTLY REPLICATED', 'PEER-REVIEWED', 'CORRECTED', 'WITHDRAWN']
CATEGORIES = ['directly observed', 'independently calculated', 'previously published', 'model estimated', 'forecast',
              'hypothesis', 'interpretation', 'expert opinion', 'speculation']
RESEARCH_FIELDS = ['id', 'division', 'title', 'question', 'motivation', 'design', 'data', 'ethics', 'validation',
                   'review', 'status', 'month', 'owner', 'next_action', 'limits']
CLAIM_FIELDS = ['id', 'project', 'text', 'category', 'source', 'check', 'strength', 'against', 'limits', 'high_impact']


def load(name, folder=REG):
    with open(os.path.join(folder, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def load_all(folder=REG):
    return {n: load(n, folder) for n in ('divisions', 'projects', 'research', 'claims', 'corrections')}


def validate(reg):
    """Returns a list of problems; an empty list means the registry is usable."""
    bad = []
    codes = {d['code']: d for d in reg['divisions']}
    if len(reg['divisions']) != 8 or len(codes) != 8:
        bad.append('there must be exactly eight divisions with different codes')
    for kind in ('projects', 'research', 'claims', 'corrections'):
        ids = [r.get('id') for r in reg[kind]]
        for i in {i for i in ids if ids.count(i) > 1}:
            bad.append('%s: id %s is used twice' % (kind, i))
    pids = {p['id'] for p in reg['projects']}
    for p in reg['projects']:
        if p.get('division') not in codes:
            bad.append('project %s has no valid division' % p.get('id'))
        if not str(p.get('page', '')).startswith('/'):
            bad.append('project %s has no page' % p.get('id'))
    for r in reg['research']:
        rid = r.get('id')
        bad += ['%s: %s is missing' % (rid, k) for k in RESEARCH_FIELDS if not r.get(k)]
        if r.get('status') not in STATUSES:
            bad.append('%s: unknown status %r' % (rid, r.get('status')))
        m = re.fullmatch(r'SL-([A-Z]{2})-(\d{4})-(\d{3})', rid or '')
        if not m or m[1] != r.get('division') or m[1] not in codes:
            bad.append('%s: id does not match its division' % rid)
    for c in reg['claims']:
        cid = c.get('id')
        bad += ['%s: %s is missing' % (cid, k) for k in CLAIM_FIELDS if c.get(k) in (None, '')]
        if c.get('category') not in CATEGORIES:
            bad.append('%s: unknown category %r' % (cid, c.get('category')))
        if c.get('project') not in pids:
            bad.append('%s: unknown project %r' % (cid, c.get('project')))
    for c in reg['corrections']:
        for k in ('found', 'corrected'):
            if c.get(k):
                dt.date.fromisoformat(c[k])
    return bad
