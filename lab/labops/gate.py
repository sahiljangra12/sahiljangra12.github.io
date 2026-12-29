"""The release gate. It fails closed: anything missing, unknown, stale or unverified blocks publication."""
import datetime as dt, re
from .registry import STATUSES

FLAGGED = ['scientifically proven', 'guaranteed', 'revolutionary', "world's first", 'most accurate', 'completely safe',
           'universally applicable', 'unprecedented', 'eliminates all errors', 'clinically validated']
CHECKS = ['sources_verified', 'data_provenance', 'calculations_reproduced', 'figures_match_data',
          'citations_checked', 'critical_review', 'ethics_and_privacy']
NEEDS_PERSON = {'novel causal', 'medical', 'human participants', 'policy', 'personal data', 'journal submission'}
NOT_A_PERSON = re.compile(r'\b(ai|claude|gpt|chatgpt|gemini|llm|bot|automated|model)\b', re.I)
MAX_AGE_DAYS = 45


def flagged_phrases(text):
    t = (text or '').lower().replace('\u2019', "'")
    return [p for p in FLAGGED if re.search(r'(?<!\w)' + re.escape(p) + r'(?!\w)', t)]


def evaluate(item, claims, results, today):
    """item: a release request. claims: ledger by id. results: latest check result by claim id.
    Returns the reasons it may not be published; an empty list means it may."""
    why = []
    if item.get('status') not in STATUSES:
        why.append('the research status is missing or unknown')
    elif item['status'] == 'WITHDRAWN':
        why.append('the research is withdrawn')
    elif STATUSES.index(item['status']) < STATUSES.index('COMPUTATIONALLY REPRODUCED'):
        why.append('the research is only at "%s"' % item['status'])
    if item.get('status') == 'INDEPENDENTLY REPLICATED' and not item.get('replication_url'):
        why.append('independent replication is claimed without a link to it')
    if item.get('status') == 'PEER-REVIEWED' and not item.get('journal_url'):
        why.append('peer review is claimed without a link to the journal')
    ev = item.get('evidence') or {}
    for c in CHECKS:
        if not (isinstance(ev.get(c), str) and ev[c].strip()):
            why.append('no evidence recorded for: ' + c.replace('_', ' '))
    if not item.get('limitations'):
        why.append('no limitations stated')
    if not item.get('claims'):
        why.append('no claims are linked to the evidence ledger')
    for cid in item.get('claims') or []:
        r = results.get(cid)
        if cid not in claims:
            why.append('%s is not in the ledger' % cid)
        elif not r:
            why.append('%s has never been checked' % cid)
        elif r.get('ok') is not True:
            why.append('%s failed its last check' % cid)
        else:
            age = (today - dt.date.fromisoformat(r['date'])).days
            if age > MAX_AGE_DAYS or age < 0:
                why.append('%s was last checked %d days ago' % (cid, age))
    for s in item.get('open_issues') or []:
        if s.get('severity') not in ('P2', 'P3'):
            why.append('unresolved issue: %s' % s.get('text', 'no description'))
    for p in flagged_phrases(' '.join([item.get('title', ''), item.get('text', '')])):
        why.append('unsupported phrase: "%s"' % p)
    kinds = set(item.get('kinds') or ['undeclared'])
    if 'undeclared' in kinds:
        why.append('the kind of research is not declared')
    if kinds & NEEDS_PERSON:
        rv = item.get('human_review') or {}
        if not (rv.get('name') and rv.get('date') and rv.get('outcome') == 'approved'):
            why.append('needs an approved review by a qualified person')
        elif NOT_A_PERSON.search(rv['name']):
            why.append('an automated review does not count as a person')
        elif rv['name'].strip().lower() == str(item.get('author', '')).strip().lower():
            why.append('the author cannot be the reviewer')
    au = item.get('authorization') or {}
    if not (au.get('by') == 'Sahil' and au.get('date')):
        why.append('the owner has not authorized publication')
    return why
