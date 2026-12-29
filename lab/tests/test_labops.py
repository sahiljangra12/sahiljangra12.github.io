import copy, datetime as dt, json, math, os, random, sys
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from labops import gate, registry, run, schedule, stats, tasks

UTC = dt.timezone.utc
U = lambda *a: dt.datetime(*a, tzinfo=UTC)
GO = {'paused': False, 'disabled': []}


# ---------- statistics: against worked examples and scipy ----------
def test_t_distribution_against_published_table():
    for df, want in ((1, 12.706), (10, 2.228), (30, 2.042), (120, 1.980)):
        assert abs(stats.t_critical(df) - want) < 6e-4


def test_welch_by_hand():
    w = stats.welch([1, 2, 3, 4, 5], [2, 4, 6, 8, 10])
    assert w['diff'] == -3 and math.isclose(w['se'], math.sqrt(2.5 / 5 + 10 / 5)) and math.isclose(w['df'], 2.5 ** 2 / (.25 / 4 + 4 / 4))


def test_against_scipy():
    sp = pytest.importorskip('scipy.stats')
    rnd = random.Random(7)
    for _ in range(60):
        a = [rnd.gauss(0, rnd.uniform(.5, 5)) for _ in range(rnd.randint(3, 80))]
        b = [rnd.gauss(.4, 2) for _ in range(rnd.randint(3, 80))]
        w, s = stats.welch(a, b), sp.ttest_ind(a, b, equal_var=False)
        ci = s.confidence_interval(.95)
        assert math.isclose(w['p'], s.pvalue, rel_tol=1e-9, abs_tol=1e-12)
        assert abs(w['lo'] - ci.low) < 1e-9 and abs(w['hi'] - ci.high) < 1e-9


def test_interval_really_covers_95_percent():
    rnd, hit = random.Random(11), 0
    for _ in range(2000):
        w = stats.welch([rnd.gauss(3, 1) for _ in range(12)], [rnd.gauss(1, 4) for _ in range(20)])
        hit += w['lo'] <= 2 <= w['hi']
    assert .935 < hit / 2000 < .965


@pytest.mark.parametrize('a,b', [([1], [1, 2]), ([2, 2, 2], [2, 2]), ([], [])])
def test_impossible_inputs_are_refused(a, b):
    with pytest.raises(ValueError):
        stats.welch(a, b)


# ---------- registry ----------
def reg():
    r = registry.load_all()
    r['releases'] = registry.load('releases')
    return r


def test_registry_is_valid():
    r = reg()
    assert registry.validate(r) == [] and len(r['research']) == 12 and len(r['projects']) == 31
    assert {d['code'] for d in r['divisions']} == {p['division'] for p in r['projects']} | {'NF'}


@pytest.mark.parametrize('break_it,word', [
    (lambda r: r['research'].append(copy.deepcopy(r['research'][0])), 'used twice'),
    (lambda r: r['research'][0].update(status='DONE'), 'unknown status'),
    (lambda r: r['research'][0].update(id='SL-XX-2027-001'), 'does not match'),
    (lambda r: r['research'][0].pop('limits'), 'limits is missing'),
    (lambda r: r['claims'][0].update(category='fact'), 'unknown category'),
    (lambda r: r['claims'][0].update(project='nope'), 'unknown project'),
    (lambda r: r['divisions'].pop(), 'eight divisions')])
def test_registry_refuses_bad_records(break_it, word):
    r = reg()
    break_it(r)
    assert any(word in p for p in registry.validate(r))


# ---------- release gate: one good request, then every way it can be bad ----------
TODAY = dt.date(2027, 1, 10)


def good():
    return dict(id='R1', title='A test', text='A small drop was seen.', status='COMPUTATIONALLY REPRODUCED', author='Sahil',
                kinds=['descriptive'], claims=['CL-1'], limitations=['One city'],
                evidence={c: 'reviews/r1.md' for c in gate.CHECKS}, authorization={'by': 'Sahil', 'date': '2027-01-09'})


OKAY = {'CL-1': {'ok': True, 'date': '2027-01-09'}}


def judge(item, results=OKAY):
    return gate.evaluate(item, {'CL-1': {}}, results, TODAY)


def test_gate_passes_a_complete_request():
    assert judge(good()) == []


@pytest.mark.parametrize('change,word', [
    (dict(status='ANALYSIS COMPLETED'), 'only at'), (dict(status=None), 'missing or unknown'), (dict(status='WITHDRAWN'), 'withdrawn'),
    (dict(status='PEER-REVIEWED'), 'link to the journal'), (dict(status='INDEPENDENTLY REPLICATED'), 'without a link'),
    (dict(evidence={}), 'no evidence recorded'), (dict(evidence={c: True for c in gate.CHECKS}), 'no evidence recorded'),
    (dict(limitations=[]), 'no limitations'), (dict(claims=[]), 'no claims'), (dict(claims=['CL-9']), 'not in the ledger'),
    (dict(text='This is scientifically proven.'), 'unsupported phrase'), (dict(text='The World\u2019s First model'), 'unsupported phrase'),
    (dict(kinds=[]), 'not declared'), (dict(kinds=['medical']), 'qualified person'), (dict(authorization={}), 'owner has not authorized'),
    (dict(kinds=['novel causal'], human_review=dict(name='Claude', date='2027-01-02', outcome='approved')), 'automated review'),
    (dict(kinds=['policy'], human_review=dict(name='sahil', date='2027-01-02', outcome='approved')), 'author cannot'),
    (dict(open_issues=[dict(severity='P1', text='wrong units')]), 'wrong units'), (dict(open_issues=[dict(text='x')]), 'unresolved')])
def test_gate_blocks(change, word):
    assert any(word in w for w in judge({**good(), **change}))


@pytest.mark.parametrize('res,word', [({}, 'never been checked'), ({'CL-1': {'ok': False, 'date': '2027-01-09'}}, 'failed'),
                                      ({'CL-1': {'ok': True, 'date': '2026-10-01'}}, 'days ago'), ({'CL-1': {'ok': 'yes', 'date': '2027-01-09'}}, 'failed')])
def test_gate_blocks_on_bad_check_results(res, word):
    assert any(word in w for w in judge(good(), res))


def test_empty_request_is_blocked():
    assert len(judge({})) >= 10


# ---------- schedule ----------
job = {j[0]: j for j in schedule.JOBS}


def test_new_york_time_in_winter_and_summer():
    assert schedule.slot(job['claims'], U(2027, 1, 15, 20)) == U(2027, 1, 15, 11)
    assert schedule.slot(job['claims'], U(2027, 7, 15, 20)) == U(2027, 7, 15, 10)


def test_every_job_has_one_start_on_each_clock_change_day():
    for day in ((2027, 3, 14), (2027, 11, 7)):
        t, seen = U(*day, 0), {}
        while t < U(*day, 0) + dt.timedelta(hours=36):
            for j in schedule.JOBS:
                k = schedule.slot_key(j, t)
                seen.setdefault(k, set()).add(schedule.slot(j, t))
            t += dt.timedelta(minutes=10)
        assert all(len(v) == 1 for v in seen.values())
        assert 'health@%04d-%02d-%02d' % day in seen


def test_a_year_of_half_hourly_runs_does_each_job_exactly_once():
    runs, count, t = {}, {}, U(2027, 1, 1, 12)
    while t < U(2028, 1, 1, 12):
        for j in schedule.due(t, runs, GO):
            k = schedule.slot_key(j, t)
            runs[k] = {'ok': True, 'tries': 1}
            count[k] = count.get(k, 0) + 1
        t += dt.timedelta(minutes=30)
    assert set(count.values()) == {1}
    n = lambda name: sum(k.startswith(name + '@') for k in count)
    assert n('claims') == 366 and n('integrity') in (52, 53)


def test_missed_jobs_are_caught_up_once_and_retries_stop():
    now, runs = U(2027, 1, 20, 15), {}
    first = schedule.due(now, runs, GO)
    assert len(first) == len(schedule.JOBS)
    for j in first:
        runs[schedule.slot_key(j, now)] = {'ok': False, 'tries': 3}
    assert schedule.due(now, runs, GO) == []


@pytest.mark.parametrize('c', [{}, {'paused': True}, {'paused': 'false'}, {'paused': None}])
def test_emergency_stop_and_unreadable_control(c):
    assert schedule.due(U(2027, 1, 20, 15), {}, c) == []


def test_catching_up_runs_checks_before_the_jobs_that_read_them():
    names = [j[0] for j in schedule.due(U(2027, 1, 20, 15), {}, GO)]
    assert sorted(schedule.ORDER) == sorted(j[0] for j in schedule.JOBS)
    assert names.index('claims') < names.index('integrity') < names.index('briefing')


def test_one_job_can_be_switched_off():
    assert 'literature' not in [j[0] for j in schedule.due(U(2027, 1, 20, 15), {}, {'paused': False, 'disabled': ['literature']})]


# ---------- jobs, with the network replaced ----------
def ctx(raw=None, fetch=None):
    return run.Context(U(2027, 1, 5, 15), reg(), {'runs': {}}, raw=raw, fetch=fetch or (lambda *a, **k: (200, b'x' * 900)), cert_days=lambda h, n: 60)


def test_changed_number_is_caught():
    r = {'headline': {'since_2023': {'by_zone_mw': {'AEP': 1900}}, 'window': []}, 'synthetic_control': {'AEP': {'levels': {'placebo_p_value': .056}}}}
    why, _ = tasks.grid_aep(ctx(raw=lambda *a: json.dumps(r).encode()), registry.load('claims')[1])
    assert why and '1.9' in why[0]


def test_unreachable_source_is_a_failed_claim_not_a_pass():
    def down(*a):
        raise ConnectionError('no network')
    c = ctx(raw=down)
    ok, _, d = tasks.claims(c)
    assert not ok and len(d['problems']) == 4 and not any(v['ok'] for v in c.state['claims'].values())


def test_no_draft_from_an_unconfirmed_claim():
    c = ctx()
    c.state['claims'] = {'CL-0001': {'ok': True}, 'CL-0002': {'ok': False}}
    c.state['drafts'] = {'CL-0002': {'text': 'old'}}
    tasks.editorial(c)
    assert list(c.state['drafts']) == ['CL-0001']
    before = copy.deepcopy(c.state['drafts'])
    tasks.editorial(c)
    assert c.state['drafts'] == before


def test_literature_never_lists_a_paper_twice():
    cr = {'message': {'items': [{'DOI': '10.1/A', 'title': ['One']}, {'DOI': '10.1/a', 'title': ['One again']}]}}
    ep = {'resultList': {'result': [{'doi': '10.1/A', 'title': 'One'}, {'title': 'no doi'}]}}
    c = ctx(fetch=lambda u, **k: (200, json.dumps(cr if 'crossref' in u else ep).encode()))
    tasks.literature(c)
    tasks.literature(c)
    assert list(c.state['papers']) == ['10.1/a'] and c.state['papers']['10.1/a']['read'] is False


def test_a_crashing_job_does_not_stop_the_rest(monkeypatch, tmp_path):
    monkeypatch.setitem(tasks.TASKS, 'health', lambda c: 1 / 0)
    c = ctx()
    run.execute([job['health'], job['gate'], job['briefing']], c)
    run.save(str(tmp_path), c)
    s = json.load(open(tmp_path / 'state.json'))
    assert {k.split('@')[0]: r['ok'] for k, r in s['runs'].items()} == {'health': False, 'gate': True, 'briefing': True}
    assert 'ZeroDivisionError' in open(tmp_path / 'BRIEFING.md').read()


def test_damaged_state_is_not_overwritten(tmp_path):
    (tmp_path / 'state.json').write_text('{broken')
    with pytest.raises(ValueError):
        run.main(['--state', str(tmp_path), '--only', 'gate'])
    assert (tmp_path / 'state.json').read_text() == '{broken'


def test_health_reports_a_site_that_is_down():
    c = ctx(fetch=lambda u, **k: (404, b'') if 'studio.' in u else (200, b'{"workflow_runs":[]}' + b' ' * 900))
    ok, _, d = tasks.health(c)
    assert not ok and d['problems'] == ['https://studio.sahillab.com/ answered 404']
