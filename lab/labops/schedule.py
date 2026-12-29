"""Works out which jobs are due in New York time, daylight saving included. Pure functions, no clock and no network."""
import datetime as dt
from zoneinfo import ZoneInfo

NY = ZoneInfo('America/New_York')
UTC = dt.timezone.utc
JOBS = [  # name, hour, minute, weekday (None = every day, Monday = 0)
    ('health', 2, 0, None), ('data', 3, 0, None), ('literature', 4, 30, None), ('claims', 6, 0, None),
    ('briefing', 8, 0, None), ('editorial', 12, 0, None), ('gate', 18, 0, None), ('report', 22, 0, None),
    ('integrity', 9, 0, 6)]
ORDER = ['health', 'data', 'literature', 'claims', 'editorial', 'gate', 'integrity', 'briefing', 'report']  # each may use the ones before it
FOCUS = {0: ['TD'], 1: ['TI'], 2: ['SD'], 3: ['AO'], 4: ['VP'], 5: ['BF', 'NF'], 6: ['PG']}
MAX_TRIES = 3


def slot(job, now):
    """The latest scheduled start at or before now, as an aware UTC time. A start time that the spring clock
    change skips runs at the moment the clock jumps; one that happens twice in autumn runs the first time."""
    _, h, m, wd = job
    day = now.astimezone(NY).date()
    for back in range(0, 9):
        d = day - dt.timedelta(days=back)
        if wd is not None and d.weekday() != wd:
            continue
        s = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=NY).astimezone(UTC)
        if s <= now:
            return s
    raise ValueError('no start time found')


def slot_key(job, now):
    return '%s@%s' % (job[0], slot(job, now).astimezone(NY).date().isoformat())


def due(now, runs, control):
    """Jobs to run now, in order. A missed job is caught up once, for its latest start time only."""
    if control.get('paused', True) is not False:      # unreadable or missing control file means stop
        return []
    out = []
    for job in sorted(JOBS, key=lambda j: ORDER.index(j[0])):
        if job[0] in control.get('disabled', []):
            continue
        r = runs.get(slot_key(job, now), {})
        if not r.get('ok') and r.get('tries', 0) < MAX_TRIES:
            out.append(job)
    return out
