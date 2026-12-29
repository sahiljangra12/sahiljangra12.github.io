# Operating the research system

**Stop everything:** set `"paused": true` in `lab/control.json` on `main`. A missing or damaged file also stops it.
**Stop one job:** add its name to `disabled` in the same file.
**Run now:** Actions, "Research operations", Run workflow. Leave the box empty for whatever is due, or type names such as `claims,health`.
**Results:** the `lab-state` branch. `BRIEFING.md` is the daily summary and `state.json` the full record.

| Job | New York time | What it does |
|---|---|---|
| health | 02:00 | Opens every address, checks certificates and the last result of each workflow |
| data | 03:00 | Checks that three data feeds are current |
| literature | 04:30 | Lists new papers on this month's and next month's topics. It does not read them |
| claims | 06:00 | Recomputes every claim in the ledger from its source. A failure turns the run red |
| briefing | 08:00 | Writes the summary and the decisions waiting |
| editorial | 12:00 | Drafts a post for each confirmed claim. Never sends it |
| gate | 18:00 | Judges release requests. Never publishes |
| report | 22:00 | Lists the day's jobs and records a restore point for 14 repositories |
| integrity | Sunday 09:00 | Checks the registry, the claims and open corrections |

These are the earliest times. GitHub often starts jobs hours late; each job then runs once, and a failed one is tried at most three times.

**Restore a site:** find the commit in `restore_points` in `state.json`, then `git revert` back to it. Restore points are commit ids, not copies. Restoring from one has not been rehearsed.

**Change the pages:** edit `lab/registry/` or `lab/build_site.py`, then run `python3 lab/build_site.py`. Never edit `docs/divisions/` by hand.
**Add a claim:** add it to `lab/registry/claims.json` with a check in `lab/labops/tasks.py`. Without a check it counts as failed.
