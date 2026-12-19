"""Checks that protocol.py still matches the studio, in a real browser.

Made-up tables (tables.py) are written to CSV and opened in Data AI Studio. A stand-in for the Data AI service, inside
this script, asks the page to run every table tool with many arguments, and records the brief and every result the page
sends back. Each is compared with what protocol.py computes for the same table. If the studio's code changes and the
training data would no longer match what the model sees, this fails.

Use from the repository root (needs playwright with chromium, numpy, scipy):
    python3 tools/sahil-lab-data-ai/check_protocol.py
"""
from __future__ import annotations

import http.server
import json
import math
import os
import sys
import tempfile
import threading
from functools import partial

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import protocol as P  # noqa: E402
from tables import DOMAINS, make_table  # noqa: E402
import real_tables as R  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SITE = os.path.join(ROOT, "docs", "data-ai-studio")
PORT = 8776
fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" | " + str(detail)[:400]) if detail and not ok else ""))
    if not ok:
        fails.append(name)


def csv_text(T):
    def cell(c, i):
        v = P.shown(c, i)
        s = P._js_str(v) if not isinstance(v, str) else v
        return f'"{s}"' if any(ch in s for ch in ',"\n') else s
    head = ",".join(c.name if "," not in c.name else f'"{c.name}"' for c in T.cols)
    return head + "\n" + "\n".join(",".join(cell(c, i) for c in T.cols) for i in range(T.n)) + "\n"


def calls_for(T):
    nums = [c for c in T.cols if c.kind == "num" and not c.id_like and not c.year_like]
    cats = [c for c in T.cols if c.kind == "cat" and 2 <= len({x for x in c.v if x is not None}) <= 30]
    tcol = next((c for c in T.cols if c.kind == "date" or (c.kind == "num" and c.year_like)), None)
    out = [("aggregate", {"stat": "count"})]
    for c in nums[:3]:
        for s in ("sum", "mean", "median", "min", "max"):
            out.append(("aggregate", {"stat": s, "measure": c.name}))
        out.append(("get_rows", {"sort_by": c.name, "order": "top", "n": 5}))
        out.append(("get_rows", {"sort_by": c.name, "order": "bottom", "n": 3, "columns": [T.cols[0].name, c.name]}))
        out.append(("show_chart", {"kind": "histogram", "y": c.name}))
    for g in cats[:2]:
        out.append(("aggregate", {"stat": "count", "group_by": g.name}))
        if nums:
            out.append(("aggregate", {"stat": "mean", "measure": nums[0].name, "group_by": g.name}))
            out.append(("run_test", {"test": "compare_groups", "y": nums[0].name, "x": g.name}))
            out.append(("show_chart", {"kind": "bar", "group_by": g.name, "y": nums[0].name, "stat": "sum"}))
    if len(nums) >= 2:
        out.append(("run_test", {"test": "relationship", "y": nums[0].name, "x": nums[1].name}))
        out.append(("show_chart", {"kind": "scatter", "y": nums[0].name, "x": nums[1].name}))
    if tcol and nums:
        out.append(("run_test", {"test": "trend", "y": nums[0].name, "x": tcol.name}))
        out.append(("show_chart", {"kind": "line", "x": tcol.name, "y": nums[0].name, "stat": "mean"}))
        out.append(("aggregate", {"stat": "mean", "measure": nums[0].name, "group_by": tcol.name}))
    out.append(("aggregate", {"stat": "mean", "measure": "no_such_column"}))
    return out


def same(a, b, path="", tol=2e-4):
    """Deep equality, with numbers equal to 4 significant figures (p-values and confidence ranges come from different
    statistics libraries) and exact for everything else."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return f"{path}: keys {sorted(set(a) ^ set(b))}"
        for k in a:
            r = same(a[k], b[k], f"{path}.{k}", tol)
            if r:
                return r
        return ""
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{path}: length {len(a)} vs {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            r = same(x, y, f"{path}[{i}]", tol)
            if r:
                return r
        return ""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if a == b or (math.isfinite(a) and math.isfinite(b) and abs(a - b) <= tol * max(1e-9, abs(a), abs(b))):
            return ""
        return f"{path}: {a} vs {b}"
    return "" if a == b else f"{path}: {a!r} vs {b!r}"


def check_prompt():
    """The system prompt in protocol.py, line by line, against the template in chat.js."""
    src = open(os.path.join(SITE, "assets", "chat.js"), encoding="utf-8").read()
    T = make_table("shop_sales", np.random.default_rng(1))
    prompt = P.LOCAL_SYSTEM(T).split("Table: ")[0]
    missing = []
    for line in prompt.splitlines():
        line = line.strip()
        if not line or T.name in line:
            continue
        if line not in src:
            missing.append(line)
    check("system prompt matches chat.js", not missing, missing[:3])
    check("RESULT line matches chat.js", "If this is enough, write the answer now. Otherwise send one more CALL line." in src and "RESULT ${js.slice(0, 1800)}" in src)


def main():
    from playwright.sync_api import sync_playwright
    check_prompt()
    tmp = tempfile.mkdtemp()
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), partial(Quiet, directory=SITE))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    rng = np.random.default_rng(7)
    seen = {"briefs": [], "results": []}
    plan = {"calls": []}

    def service(route):
        req = route.request
        head = {"access-control-allow-origin": "*", "access-control-allow-headers": "content-type"}
        if req.method == "OPTIONS":
            return route.fulfill(status=204, headers=head)
        if req.method == "GET":
            return route.fulfill(status=200, headers=head, content_type="application/json",
                                 body=json.dumps({"ok": True, "ai": True, "file_chat": True, "python": True, "images": True, "stream": False}))
        j = json.loads(req.post_data or "{}")
        seen["briefs"].append((j.get("file") or {}).get("brief", ""))
        res = [b for m in j.get("messages", []) if isinstance(m.get("content"), list) for b in m["content"] if b.get("type") == "tool_result"]
        if res:
            seen["results"] = [json.loads(b["content"]) for b in res]
            body = {"ok": True, "content": [{"type": "text", "text": "Done."}], "stop_reason": "end_turn", "usage": {"usd": 0}}
        else:
            body = {"ok": True, "content": [{"type": "tool_use", "id": f"t{k}", "name": n, "input": a} for k, (n, a) in enumerate(plan["calls"])],
                    "stop_reason": "tool_use", "usage": {"usd": 0}}
        route.fulfill(status=200, headers=head, content_type="application/json", body=json.dumps(body))

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(service_workers="block")
        ctx.route("https://open-data-ai.netlify.app/api/data-ai", service)
        # the studio runs with the hosted service off by default; switch it on here, pointing at the stand-in above
        ctx.route("**/assets/core.js*", lambda r: r.fulfill(response=(res := r.fetch()), body=res.text().replace(
            'const DATA_AI_URL = "";', 'const DATA_AI_URL = "https://open-data-ai.netlify.app/api/data-ai";')))
        p = ctx.new_page()
        errs = []
        p.on("pageerror", lambda e: errs.append(str(e)))
        p.goto(f"http://127.0.0.1:{PORT}/")
        p.click("#profile-skip")
        p.wait_for_function("() => !!document.querySelector('#file')")
        def compare(T, path, domain, k):
            p.set_input_files("#file", path)
            p.wait_for_function("n => document.querySelector('#fc-file') && document.querySelector('#fc-file').textContent === n && document.querySelector('#filechat').classList.contains('has-file')", arg=T.name, timeout=30000)
            plan["calls"] = calls_for(T)
            seen["results"] = []
            n0 = p.locator("#fc-thread .msg.ai").count()
            p.fill("#fc-q", "check the tools")
            p.click("#fc-go")
            p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n0, timeout=60000)
            js_brief = seen["briefs"][-1]
            py_brief = P.brief(T)
            check(f"{domain} #{k}: brief", js_brief == py_brief, "\n".join(f"JS: {a}\nPY: {b}" for a, b in zip(js_brief.splitlines(), py_brief.splitlines()) if a != b)[:600])
            bad = []
            for (name, args), got in zip(plan["calls"], seen["results"]):
                want = json.loads(P.js_json(P.run_tool(T, name, args)))
                if "error" in want and "error" in got:
                    if want["error"] != got["error"] and not want["error"].startswith("That could not"):
                        bad.append(f"{name} {args}: error {got['error']!r} vs {want['error']!r}")
                    continue
                d = same(got, want)
                if d:
                    bad.append(f"{name} {json.dumps(args)}{d}")
            check(f"{domain} #{k}: {len(plan['calls'])} tool results", len(seen["results"]) == len(plan["calls"]) and not bad, "; ".join(bad[:3]))
        for k, domain in enumerate(list(DOMAINS) * 2):
            T = make_table(domain, np.random.default_rng(int(rng.integers(1 << 31))))
            T.name = f"check_{k}_{domain}.csv"
            T.format = "CSV"
            path = os.path.join(tmp, T.name)
            open(path, "w").write(csv_text(T))
            compare(T, path, domain, k)
        # real public tables (real_tables.py): messier than made-up ones, so the likeliest place for the two to differ
        for k, key in enumerate(R.keys("train") + R.keys("test")):
            T = R.load(key)
            compare(T, str(R.OUT / key / T.name), "real " + key, k)
        check("no page errors", not errs, errs[:3])
        b.close()
    srv.shutdown()
    print(f"\n{len(fails)} failed" if fails else "\nall passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
