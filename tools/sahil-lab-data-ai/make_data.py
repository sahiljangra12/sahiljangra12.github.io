"""Make the training, validation and test sets for Sahil Lab Data AI.

Every example is a whole conversation in the studio's on-device protocol (protocol.py):

    system     the studio's prompt, ending with the brief of a made-up table
    user       a question, worded the way people word them ("average revenue", not "Revenue (USD)")
    assistant  CALL {"tool": ..., "args": ...}               <- the right tool, worked out by code
    user       RESULT {...}                                  <- what the browser's tool returns, computed by protocol.py
    assistant  the answer, with every figure copied from RESULT

The labels are computed, not written by another AI, so every one is right, and no visitor data is used.

The test set is built to be honest: a third of it uses kinds of tables that never appear in training
(tables.TEST_ONLY_DOMAINS) and every skill keeps one way of asking that training never sees.

    python make_data.py --out data --train 8000 --val 400 --test 900
"""
from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

import numpy as np

import protocol as P
from tables import DOMAINS, TEST_ONLY_DOMAINS, TRAIN_DOMAINS, make_table
import real_tables

STAT_WORDS = {"sum": ["total", "sum of", "overall"], "mean": ["average", "mean"], "median": ["median", "middle value of"],
              "min": ["lowest", "smallest", "minimum"], "max": ["highest", "largest", "maximum", "biggest"]}
STAT_NAME = {"sum": "total", "mean": "average", "median": "median", "min": "lowest", "max": "highest", "count": "number of rows"}


def spoken(name: str, rng) -> str:
    """How a person refers to a column: 'Revenue (USD)' -> 'revenue', 'wait_minutes' -> 'wait minutes'."""
    if rng.random() < 0.35:
        return name
    s = re.sub(r"\s*\([^)]*\)", "", name).replace("_", " ").strip()
    s = re.sub(r"\b(pct|usd|kwh|mm|ppb|ugm3|ha|t ha|kg ha|mgl|cfu)\b", lambda m: {"pct": "percent", "usd": "", "kwh": "kWh"}.get(m.group(0), m.group(0)), s).strip()
    s = re.sub(r"\s+", " ", s)
    return (s.lower() if rng.random() < 0.8 else s) or name


def num_cols(T):
    return [c for c in T.cols if c.kind == "num" and not c.id_like and not c.year_like]


def cat_cols(T, lo=2, hi=40):
    out = []
    for c in T.cols:
        if c.kind == "cat":
            u = len({x for x in c.v if x is not None})
            if lo <= u <= hi:
                out.append(c)
    return out


def time_col(T):
    return next((c for c in T.cols if c.kind == "date" or (c.kind == "num" and c.year_like)), None)


def label_col(T):
    return next((c for c in T.cols if c.kind == "text"), None) or next((c for c in T.cols if c.kind == "cat" and len(set(c.v)) > 10), None) \
        or next((c for c in T.cols if c.kind == "cat"), None)


def f(v):
    """A figure exactly as it reads in RESULT."""
    return P.js_json(v) if not isinstance(v, str) else v


def bold(v):
    return f"**{f(v)}**"


def strength(r):
    a = abs(r)
    return "very weak" if a < 0.1 else "weak" if a < 0.3 else "moderate" if a < 0.5 else "strong" if a < 0.7 else "very strong"


def p_words(p):
    if isinstance(p, str) or p < 0.05:
        return f"p {p if isinstance(p, str) else '= ' + f(p)}, so it is unlikely to be chance"
    return f"p = {f(p)}, so it could well be chance"


# ---------------------------------------------------------------- the skills
# Each skill returns (question, [(tool, args)], answer_fn) or None when the table does not suit it.
# answer_fn(results) writes the final answer from the RESULTs, and returns (text, key_figures).
# The LAST wording in each list is kept for the test set only.

def sk_stat(T, rng):
    cs = num_cols(T)
    if not cs:
        return None
    c = cs[int(rng.integers(len(cs)))]
    stat = str(rng.choice(["sum", "mean", "mean", "median", "min", "max"]))
    w, s = str(rng.choice(STAT_WORDS[stat])), spoken(c.name, rng)
    qs = [f"What is the {w} {s}?", f"{w.capitalize()} {s}", f"Give me the {w} of {s}", f"what's the {w} {s} in this data", f"Can you tell me the {w} {s} across all rows?"]
    call = ("aggregate", {"stat": stat, "measure": c.name})

    def ans(rs):
        r = rs[0]
        return (f"The {STAT_NAME[stat]} of {c.name} is {bold(r['value'])}, over {f(r['rows_matched'])} rows (empty cells left out).", [r["value"]])
    return qs, [call], ans


def sk_group_stat(T, rng):
    cs, gs = num_cols(T), cat_cols(T)
    if not cs or not gs:
        return None
    c, g = cs[int(rng.integers(len(cs)))], gs[int(rng.integers(len(gs)))]
    stat = str(rng.choice(["sum", "mean", "mean", "median", "max"]))
    w, s, gw = str(rng.choice(STAT_WORDS[stat])), spoken(c.name, rng), spoken(g.name, rng)
    qs = [f"{w.capitalize()} {s} by {gw}", f"What is the {w} {s} for each {gw}?", f"Which {gw} has the highest {w} {s}?",
          f"Break down {w} {s} by {gw}", f"Compare the {w} {s} across {gw}s — which one leads?"]
    call = ("aggregate", {"stat": stat, "measure": c.name, "group_by": g.name})

    def ans(rs):
        r = rs[0]
        gr = r["groups"]
        top, low = gr[0], gr[-1]
        lines = [f"{bold(top['group'])} has the highest {STAT_NAME[stat]} {c.name}, at {bold(top['value'])}."]
        if len(gr) > 1:
            lines.append(f"The lowest is {low['group']} at {bold(low['value'])}.")
        others = ", ".join(f"{x['group']} {f(x['value'])}" for x in gr[1:6] if x is not low)
        if others:
            lines.append(f"In between: {others}.")
        if r["groups_total"] > len(gr):
            lines.append(f"({f(r['groups_total'])} groups in all; the top {len(gr)} are shown.)")
        return " ".join(lines), [top["value"], low["value"]]
    return qs, [call], ans


def sk_count(T, rng):
    gs = cat_cols(T)
    if gs and rng.random() < 0.6:
        g = gs[int(rng.integers(len(gs)))]
        gw = spoken(g.name, rng)
        qs = [f"How many rows are there for each {gw}?", f"Count by {gw}", f"Which {gw} appears most often?", f"Number of records per {gw}",
              f"How many rows have each {gw}?", f"Frequency of each {gw}", f"Tally the rows by {gw}", f"How often does each {gw} occur?",
              f"Show the count of rows per {gw}", f"How many entries does each {gw} have?", f"What is the distribution of rows across {gw} values?",
              f"How are the rows split across {gw}?"]
        call = ("aggregate", {"stat": "count", "group_by": g.name})

        def ans(rs):
            r = rs[0]
            gr = r["groups"]
            rest = ", ".join(f"{x['group']} {f(x['value'])}" for x in gr[1:6])
            return (f"{bold(gr[0]['group'])} is the most common {g.name}, with {bold(gr[0]['value'])} of {f(r['rows_matched'])} rows." + (f" Then {rest}." if rest else ""), [gr[0]["value"]])
        return qs, [call], ans
    qs = ["How many rows are in this table?", "How many records do I have?", "Count the rows", "how big is this dataset — how many entries?", "What's the total number of observations here?"]
    call = ("aggregate", {"stat": "count"})

    def ans(rs):
        return (f"The table has {bold(rs[0]['value'])} rows.", [rs[0]["value"]])
    return qs, [call], ans


def sk_top_rows(T, rng):
    cs = num_cols(T)
    if not cs:
        return None
    c = cs[int(rng.integers(len(cs)))]
    order = "top" if rng.random() < 0.7 else "bottom"
    n = int(rng.choice([3, 5, 5, 10]))
    lab = label_col(T)
    s = spoken(c.name, rng)
    hi = "highest" if order == "top" else "lowest"
    qs = [f"Show the {n} rows with the {hi} {s}", f"Top {n} by {s}" if order == "top" else f"Bottom {n} by {s}", f"Which {n} entries have the {hi} {s}?",
          f"List the {n} {hi} {s} values", f"I want to see the {n} records where {s} is {hi}"]
    args = {"sort_by": c.name, "order": order, "n": n}
    if lab:
        args["columns"] = [lab.name, c.name]
    call = ("get_rows", args)

    def ans(rs):
        rows = rs[0]["rows"]
        def one(r):
            return f"row {r['row']}" + (f" ({r[lab.name]})" if lab and r.get(lab.name) is not None else "") + f": {bold(r[c.name])}"
        return (f"The {len(rows)} {hi} {c.name} values are " + "; ".join(one(r) for r in rows) + ".", [rows[0][c.name], rows[-1][c.name]])
    return qs, [call], ans


def sk_relationship(T, rng):
    cs = num_cols(T)
    if len(cs) < 2:
        return None
    i, j = rng.choice(len(cs), 2, replace=False)
    y, x = cs[int(i)], cs[int(j)]
    ys, xs = spoken(y.name, rng), spoken(x.name, rng)
    qs = [f"Is {ys} related to {xs}?", f"Does {xs} affect {ys}?", f"Correlation between {ys} and {xs}", f"How strongly does {ys} move with {xs}?", f"Is there any link between {xs} and {ys} here?"]
    call = ("run_test", {"test": "relationship", "y": y.name, "x": x.name})

    def ans(rs):
        r = rs[0]
        if "error" in r:
            return (f"There are not enough rows with both {y.name} and {x.name} to test that.", [])
        d = "together" if r["pearson_r"] > 0 else "in opposite directions"
        return (f"{y.name} and {x.name} move {d}: the link is {strength(r['pearson_r'])}, Pearson r = {bold(r['pearson_r'])} "
                f"({p_words(r['pearson_p'])}), over {f(r['rows_used'])} rows. Each 1 more of {x.name} goes with {bold(r['slope'])} "
                f"{'more' if r['slope'] >= 0 else 'change in'} {y.name}. A link is not proof that one causes the other.", [r["pearson_r"], r["slope"]])
    return qs, [call], ans


def sk_compare(T, rng):
    cs, gs = num_cols(T), cat_cols(T, 2, 30)
    if not cs or not gs:
        return None
    c, g = cs[int(rng.integers(len(cs)))], gs[int(rng.integers(len(gs)))]
    s, gw = spoken(c.name, rng), spoken(g.name, rng)
    qs = [f"Does {s} differ between {gw} groups?", f"Is the difference in {s} across {gw} significant?", f"Compare {s} between {gw}s with a test",
          f"Test whether {gw} makes a difference to {s}", f"Are the {gw} groups really different in {s}, statistically?"]
    call = ("run_test", {"test": "compare_groups", "y": c.name, "x": g.name})

    def ans(rs):
        r = rs[0]
        if "error" in r:
            return (f"That comparison could not be made: {r['error']}", [])
        gr = r["groups"]
        if "welch_p" in r:
            a, b = gr[0], gr[1]
            return (f"{a['group']} averages {bold(a['mean'])} and {b['group']} {bold(b['mean'])}, a difference of {bold(r['difference_in_means'])} "
                    f"(95% range {f(r['diff_95_range'][0])} to {f(r['diff_95_range'][1])}). Welch test: {p_words(r['welch_p'])}.", [a["mean"], b["mean"], r["difference_in_means"]])
        # the tool lists groups from the highest median down: say what the list shows, first and last
        hi, lo = gr[0], gr[-1]
        shown = f" (of the {len(gr)} shown)" if r["groups_total"] > len(gr) else ""
        return (f"Across {f(r['groups_total'])} {g.name} groups, {hi['group']} has the highest median {c.name} ({bold(hi['median'])}, average {f(hi['mean'])}) and "
                f"{lo['group']} the lowest{shown} ({bold(lo['median'])}, average {f(lo['mean'])}). ANOVA: {p_words(r['anova_p'])}.", [hi["median"], lo["median"]])
    return qs, [call], ans


def sk_trend(T, rng):
    cs, t = num_cols(T), time_col(T)
    if not cs or not t:
        return None
    c = cs[int(rng.integers(len(cs)))]
    s, tw = spoken(c.name, rng), spoken(t.name, rng)
    qs = [f"Is {s} going up over time?", f"What is the trend in {s} over {tw}?", f"Has {s} changed over the years?", f"Trend of {s}", f"Is {s} rising or falling across {tw}?"]
    call = ("run_test", {"test": "trend", "y": c.name, "x": t.name})

    def ans(rs):
        r = rs[0]
        if "error" in r:
            return (f"There are too few rows with both {c.name} and {t.name} to judge a trend.", [])
        d = r["direction"]
        head = f"{c.name} is {d} over {t.name}" if d != "no clear trend" else f"There is no clear trend in {c.name} over {t.name}"
        return (f"{head} (Mann-Kendall p {r['p'] if isinstance(r['p'], str) else '= ' + f(r['p'])}). The typical change is {bold(r['slope'])} per {r['slope_per']}, "
                f"from {bold(r['first'])} in the first row to {bold(r['last'])} in the last.", [r["slope"]])
    return qs, [call], ans


def sk_chart(T, rng):
    cs, gs, t = num_cols(T), cat_cols(T), time_col(T)
    if not cs:
        return None
    c = cs[int(rng.integers(len(cs)))]
    s = spoken(c.name, rng)
    opts = ["histogram"] + (["bar"] if gs else []) + (["line"] if t else []) + (["scatter"] if len(cs) > 1 else [])
    kind = str(rng.choice(opts))
    if kind == "bar":
        g = gs[int(rng.integers(len(gs)))]
        stat = str(rng.choice(["mean", "sum"]))
        gw = spoken(g.name, rng)
        qs = [f"Make a bar chart of {STAT_NAME[stat]} {s} by {gw}", f"Chart {STAT_NAME[stat]} {s} per {gw}", f"Plot {s} by {gw} ({STAT_NAME[stat]})", f"Show me a bar graph: {STAT_NAME[stat]} {s} for each {gw}", f"Visualise the {STAT_NAME[stat]} {s} across {gw}"]
        call = ("show_chart", {"kind": "bar", "group_by": g.name, "y": c.name, "stat": stat})

        def ans(rs):
            gr = rs[0]["groups"]
            return (f"Here is the {STAT_NAME[stat]} of {c.name} by {g.name}. {gr[0]['group']} is highest at {bold(gr[0]['value'])}"
                    + (f"; {gr[-1]['group']} is lowest at {bold(gr[-1]['value'])}." if len(gr) > 1 else "."), [gr[0]["value"]])
    elif kind == "line":
        tw = spoken(t.name, rng)
        qs = [f"Plot {s} over time", f"Line chart of {s} by {tw}", f"Show how {s} changes over {tw} in a chart", f"Graph {s} across {tw}", f"Draw {s} through time"]
        call = ("show_chart", {"kind": "line", "x": t.name, "y": c.name, "stat": "mean"})

        def ans(rs):
            r = rs[0]
            return (f"Here is the average {c.name} over {t.name}, {f(r['periods'])} periods. It peaks at {bold(r['highest']['value'])} in {r['highest']['group']} "
                    f"and is lowest at {bold(r['lowest']['value'])} in {r['lowest']['group']}.", [r["highest"]["value"], r["lowest"]["value"]])
    elif kind == "scatter":
        x = [k for k in cs if k is not c][int(rng.integers(len(cs) - 1))]
        xs = spoken(x.name, rng)
        qs = [f"Scatter plot of {s} against {xs}", f"Plot {s} vs {xs}", f"Show {s} and {xs} on a scatter chart", f"Chart {xs} against {s} as dots", f"Can I see {s} versus {xs} plotted?"]
        call = ("show_chart", {"kind": "scatter", "y": c.name, "x": x.name})

        def ans(rs):
            r = rs[0]
            if "r" not in r:
                return (f"Here is {c.name} against {x.name}, {f(r['rows'])} rows.", [])
            return (f"Here is {c.name} against {x.name}: {f(r['rows'])} rows, with a {strength(r['r'])} {'positive' if r['r'] > 0 else 'negative'} pattern (r = {bold(r['r'])}). "
                    f"The fitted line rises {bold(r['slope'])} for each 1 more of {x.name}." if r["slope"] >= 0 else
                    f"Here is {c.name} against {x.name}: {f(r['rows'])} rows, with a {strength(r['r'])} {'positive' if r['r'] > 0 else 'negative'} pattern (r = {bold(r['r'])}). "
                    f"The fitted line changes by {bold(r['slope'])} for each 1 more of {x.name}.", [r["r"]])
    else:
        qs = [f"Histogram of {s}", f"Show the distribution of {s}", f"How is {s} spread out? Draw it", f"Plot the spread of {s}", f"Chart how {s} values are distributed"]
        call = ("show_chart", {"kind": "histogram", "y": c.name})

        def ans(rs):
            r = rs[0]
            return (f"Here is the spread of {c.name} across {f(r['values'])} values: from {bold(r['min'])} to {bold(r['max'])}, with a middle value of {bold(r['median'])}.", [r["median"]])
    return qs, [call], ans


def sk_two_step(T, rng):
    cs, gs = num_cols(T), cat_cols(T)
    if not cs or not gs:
        return None
    c, g = cs[int(rng.integers(len(cs)))], gs[int(rng.integers(len(gs)))]
    s, gw = spoken(c.name, rng), spoken(g.name, rng)
    qs = [f"Which {gw} has the highest average {s}, and how does it compare with the overall average?", f"Is the best {gw} far above the overall average {s}?",
          f"Top {gw} by average {s} versus the average for everyone", f"Compare the leading {gw}'s mean {s} with the mean across all rows",
          f"How much higher is the top {gw} than the overall average {s}?"]
    calls = [("aggregate", {"stat": "mean", "measure": c.name, "group_by": g.name}), ("aggregate", {"stat": "mean", "measure": c.name})]

    def ans(rs):
        top, overall = rs[0]["groups"][0], rs[1]["value"]
        return (f"{bold(top['group'])} has the highest average {c.name}, {bold(top['value'])}, against an overall average of {bold(overall)}.", [top["value"], overall])
    return qs, calls, ans


def sk_no_column(T, rng):
    missing = [w for w in ["salary", "profit margin", "customer age", "temperature", "price", "rating", "population", "income", "distance", "weight"]
               if not any(w.split()[0] in c.name.lower() for c in T.cols)]
    if not missing:
        return None
    w = str(rng.choice(missing))
    qs = [f"What is the average {w}?", f"Show me the total {w}", f"Which rows have the highest {w}?", f"How does {w} change over time?", f"Is {w} related to anything here?"]
    names = ", ".join(c.name for c in T.cols)

    def ans(rs):
        return (f"This table has no column for {w}. Its columns are: {names}. Tell me which of these you mean and I will work it out.", [])
    return qs, [], ans


SKILLS = {"stat": sk_stat, "group_stat": sk_group_stat, "count": sk_count, "top_rows": sk_top_rows, "relationship": sk_relationship,
          "compare_groups": sk_compare, "trend": sk_trend, "chart": sk_chart, "two_step": sk_two_step, "no_column": sk_no_column}
WEIGHTS = {"stat": 1.2, "group_stat": 1.4, "count": 0.7, "top_rows": 1.0, "relationship": 1.0, "compare_groups": 1.0, "trend": 1.0, "chart": 1.3,
           "two_step": 0.9, "no_column": 0.5}


def build_example(T, skill, rng, held_out_wording):
    made = SKILLS[skill](T, rng)
    if not made:
        return None
    qs, calls, ans = made
    q = qs[-1] if held_out_wording else qs[int(rng.integers(len(qs) - 1))]
    if rng.random() < 0.15 and not held_out_wording:
        q = q.lower().rstrip("?")
    msgs = [{"role": "system", "content": P.LOCAL_SYSTEM(T)}, {"role": "user", "content": q}]
    results = []
    for k, (tool, args) in enumerate(calls):
        res = P.run_tool(T, tool, args)
        if "error" in res and k == 0 and skill not in ("relationship", "compare_groups", "trend"):
            return None
        results.append(res)
        msgs.append({"role": "assistant", "content": P.call_text(tool, args)})
        msgs.append({"role": "user", "content": P.result_message(res)})
    try:
        text, keys = ans(results)
    except (KeyError, IndexError, TypeError):
        return None
    evidence = q + " " + " ".join(P.js_json(r) for r in results) + " " + P.brief(T)
    if P.ungrounded(text, evidence):                       # a label must pass the studio's own figure check
        return None
    msgs.append({"role": "assistant", "content": text})
    return {"skill": skill, "question": q, "messages": msgs, "gold": {"calls": [{"tool": t, "args": a} for t, a in calls], "figures": keys}}


REAL_TRAIN = ["real:" + k for k in real_tables.keys("train")]
REAL_TEST = ["real:" + k for k in real_tables.keys("test")]          # never trained on
REAL_SHARE = 0.3                                                     # of training examples, asked of real tables


def make_split(name, n, seed, domains, held_out_share=0.0, even=False):
    """n examples. even: every skill equally often (the exam), so each has enough questions to be judged."""
    rng = np.random.default_rng(seed)
    skills, w = list(SKILLS), np.array([1.0 if even else WEIGHTS[s] for s in SKILLS])
    out, tries = [], 0
    while len(out) < n and tries < n * 8:
        tries += 1
        tseed = int(rng.integers(1 << 31))
        domain = domains[int(rng.integers(len(domains)))]
        T = make_table(domain, np.random.default_rng(tseed))
        skill = skills[int(rng.choice(len(skills), p=w / w.sum()))]
        ex = build_example(T, skill, rng, held_out_wording=rng.random() < held_out_share)
        if ex:
            ex.update(id=f"{name}-{len(out):05d}", split=name, domain=domain, table_seed=tseed)
            out.append(ex)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--train", type=int, default=8000)
    ap.add_argument("--val", type=int, default=400)
    ap.add_argument("--test", type=int, default=900)
    ap.add_argument("--test-real", type=int, default=400)
    ap.add_argument("--seed", type=int, default=20261215)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    def mixed(name, n, seed):
        """Made-up tables and, for REAL_SHARE of them, real public ones (never the exam's), shuffled together."""
        n_real = int(round(n * REAL_SHARE)) if REAL_TRAIN else 0
        rows = make_split(name, n - n_real, seed, TRAIN_DOMAINS) + make_split(name + "_real", n_real, seed + 100, REAL_TRAIN)
        order = np.random.default_rng(seed + 200).permutation(len(rows))
        return [rows[i] for i in order]
    splits = {
        "train": mixed("train", a.train, a.seed),
        "val": mixed("val", a.val, a.seed + 1),
        # the exam: familiar kinds of table (fresh ones), kinds never seen, and real public tables never trained on;
        # held-out wordings throughout, and every skill asked equally often
        "test": make_split("test", a.test * 2 // 3, a.seed + 2, TRAIN_DOMAINS, held_out_share=0.5, even=True)
                + make_split("test_new", a.test - a.test * 2 // 3, a.seed + 3, TEST_ONLY_DOMAINS, held_out_share=0.5, even=True)
                + (make_split("test_real", a.test_real, a.seed + 4, REAL_TEST, held_out_share=0.5, even=True) if a.test and REAL_TEST else []),
    }
    for k, rows in splits.items():
        with open(out / f"{k}.jsonl", "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        by = {}
        for r in rows:
            by[r["skill"]] = by.get(r["skill"], 0) + 1
        print(f"{k}: {len(rows)} examples  " + "  ".join(f"{s}={n}" for s, n in sorted(by.items())))


if __name__ == "__main__":
    main()
