"""The exam: how well a model does Data AI Studio's job, skill by skill.

Each test question is played out exactly as the studio plays it (chat.js, localTurn): the model writes CALL lines, the
tools run on the table (protocol.py, the same results the browser gives), the RESULT goes back, and the answer must pass
the studio's figure check, with two chances to correct it. A question is passed when

  - the model asked for the right tool with the right columns and settings (or asked nothing, when the table has no
    such column), and
  - its answer passed the figure check and states the key figures of the right answer.

The test set holds tables and wordings that training never saw, and a third of it is kinds of table training never saw.

    python evaluate.py --model runs/1.5b/merged --data data --out runs/1.5b/exam.json
    python evaluate.py --model Qwen/Qwen2.5-1.5B-Instruct --data data --out runs/1.5b/exam_base.json   # the untrained model
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import numpy as np
import torch

import protocol as P
from tables import make_table

DEFAULTS = {"aggregate": {"stat": "count"}, "get_rows": {"order": "top", "n": 10}, "show_chart": {}}
KEYS = {"aggregate": ["stat", "measure", "group_by"], "get_rows": ["sort_by", "order", "n"], "run_test": ["test", "y", "x"],
        "show_chart": ["kind", "y", "x", "group_by", "stat"]}


def norm_call(c):
    tool, args = c.get("tool"), dict(c.get("args") or {})
    for k, v in DEFAULTS.get(tool, {}).items():
        args.setdefault(k, v)
    if tool == "show_chart":
        kind = args.get("kind")
        if kind == "bar":
            args["group_by"] = args.get("group_by") or args.pop("x", None)
            args.pop("x", None)
            args.setdefault("stat", "sum" if args.get("y") else "count")
        elif kind == "line":
            args.setdefault("stat", "mean" if args.get("y") else "count")
            args.pop("group_by", None)
        else:
            args.pop("stat", None)
            args.pop("group_by", None)
            if kind == "histogram":
                args.pop("x", None)
    out = {}
    for k in KEYS.get(tool, []):
        v = args.get(k)
        out[k] = v.strip().lower() if isinstance(v, str) else v
    if tool == "run_test" and out.get("test") == "relationship":     # a correlation is the same whichever column is y
        out["y"], out["x"] = sorted([out.get("y") or "", out.get("x") or ""])
    return tool, out


def calls_match(made, gold):
    if len(made) < len(gold):
        return False
    if not gold:
        return not made
    g = [norm_call(c) for c in gold]
    m = [norm_call(c) for c in made]
    return all(x in m for x in g)                     # every needed call was made (an extra look is allowed)


def has_figures(text, figures):
    got = [x for x, _ in P.numbers(text)]                # the studio reads figures without their sign, so the sign is checked apart
    for f in figures:
        if isinstance(f, str):
            if f.lower() not in text.lower():
                return False
            continue
        a = abs(f)
        if not any(abs(g - a) <= max(1e-9, a * 5e-4) for g in got):
            return False
        if f < 0 and not __import__("re").search(r"-\s?" + __import__("re").escape(P.js_json(a)).split("\\.")[0], text):
            return False
    return True


class Runner:
    """Greedy generation in batches, with the model's chat template."""

    def __init__(self, path, batch=8, max_new=360, four_bit=False):
        from transformers import AutoModelForCausalLM, AutoTokenizer
        if path == "tiny":
            import train
            self.model, self.tok = train.tiny_model_and_tokenizer()
        else:
            self.tok = AutoTokenizer.from_pretrained(path)
            cuda = torch.cuda.is_available()
            kw = {"dtype": torch.float16 if cuda else torch.float32, "device_map": {"": 0} if cuda else None}
            if four_bit and cuda:                       # a 7B model does not fit a 16 GB card in 16-bit; the browser runs it in 4-bit too
                from transformers import BitsAndBytesConfig
                kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16)
            self.model = AutoModelForCausalLM.from_pretrained(path, **kw)
        self.model.eval()
        self.tok.padding_side = "left"
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        self.batch, self.max_new = batch, max_new

    @torch.no_grad()
    def generate(self, convs):
        outs = []
        for k in range(0, len(convs), self.batch):
            part = convs[k:k + self.batch]
            texts = [self.tok.apply_chat_template(c, tokenize=False, add_generation_prompt=True) for c in part]
            enc = self.tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(self.model.device)
            gen = self.model.generate(**enc, max_new_tokens=self.max_new, do_sample=False, pad_token_id=self.tok.pad_token_id,
                                      eos_token_id=self.tok.convert_tokens_to_ids("<|im_end|>") if "<|im_end|>" in self.tok.get_vocab() else self.tok.eos_token_id)
            for j in range(len(part)):
                outs.append(self.tok.decode(gen[j, enc["input_ids"].shape[1]:], skip_special_tokens=True))
        return [o.replace("<think>", "").strip() for o in outs]


class AnswerKey:
    """A stand-in model that replays the right answers: the exam's own check (it should pass nearly everything)."""

    def __init__(self, cases, silent=False):
        self.key = {(c["messages"][0]["content"], c["question"]): [m["content"] for m in c["messages"] if m["role"] == "assistant"] for c in cases}
        self.silent = silent

    def generate(self, convs):
        outs = []
        for c in convs:
            said = sum(1 for m in c if m["role"] == "assistant")
            key = self.key[(c[0]["content"], c[1]["content"])]
            outs.append("I am not sure." if self.silent else key[min(said, len(key) - 1)])
        return outs


def play(runner, cases):
    """Every case through the studio's turn loop at once: up to 8 model turns, 4 CALLs and 2 corrections each."""
    st = []
    for ex in cases:
        T = make_table(ex["domain"], np.random.default_rng(ex["table_seed"]))
        st.append({"ex": ex, "T": T, "msgs": [dict(m) for m in ex["messages"][:2]], "calls": [], "reads": [], "fixes": 2,
                   "answer": None, "failed": None, "steps": 0})
    for step in range(8):
        live = [s for s in st if s["answer"] is None and not s["failed"]]
        if not live:
            break
        outs = runner.generate([s["msgs"] for s in live])
        for s, text in zip(live, outs):
            s["steps"] += 1
            call = P.parse_call(text)
            if call:
                if len(s["calls"]) >= 4:
                    s["msgs"] += [{"role": "assistant", "content": text[:300]}, {"role": "user", "content": "No more CALL lines. Answer now from the RESULT lines."}]
                    continue
                s["calls"].append(call)
                res = P.run_tool(s["T"], call["tool"], call["args"])
                js = P.js_json(res)
                if "error" not in res:
                    s["reads"].append(js)
                s["msgs"] += [{"role": "assistant", "content": P.call_text(call["tool"], call["args"])}, {"role": "user", "content": P.result_message(res)}]
                continue
            text = text.strip().strip("`").strip()
            if not text:
                s["failed"] = "empty"
                continue
            q = s["ex"]["question"]
            if s["reads"]:
                loose = P.ungrounded(text, q + " " + " ".join(s["reads"]) + " " + P.brief(s["T"]))
            else:
                loose = ["?"] if any(not P.plain(n) for n in P.numbers(text)) else []
            if not loose:
                s["answer"] = text
                continue
            if s["fixes"] <= 0:
                s["failed"] = "figures"
                continue
            s["fixes"] -= 1
            s["msgs"] += [{"role": "assistant", "content": text},
                          {"role": "user", "content": f"These figures match nothing in the RESULT lines: {', '.join(loose)}. Write the answer again, copying figures from RESULT."
                           if s["reads"] else "You gave figures without reading the file. Reply with one CALL line now."}]
    for s in st:
        if s["answer"] is None and not s["failed"]:
            s["failed"] = "no answer"
    return st


def score(states):
    rows = []
    for s in states:
        ex = s["ex"]
        call_ok = calls_match(s["calls"], ex["gold"]["calls"])
        figures = ex["gold"]["figures"][:1] if ex["skill"] == "relationship" else ex["gold"]["figures"]   # r; the slope depends on the direction
        ans_ok = s["answer"] is not None and has_figures(s["answer"], figures)
        if ex["skill"] == "no_column":                    # it must say the column is not there, and name what is
            a_ = (s["answer"] or "").lower()
            ans_ok = bool(a_) and not s["calls"] and any(w in a_ for w in ("no column", "not in", "isn't", "is not", "does not have", "doesn't have", "no such")) \
                and sum(c.name.lower() in a_ for c in s["T"].cols) >= 2
        rows.append({"id": ex["id"], "skill": ex["skill"], "domain": ex["domain"], "new_kind": ex["split"] == "test_new", "real": ex["split"] == "test_real",
                     "passed": bool(call_ok and ans_ok), "right_tool": call_ok, "answer_ok": ans_ok, "failed": s["failed"],
                     "question": ex["question"], "calls": s["calls"], "answer": (s["answer"] or "")[:400], "steps": s["steps"]})
    return rows


def summary(rows):
    def acc(rs):
        return round(sum(r["passed"] for r in rs) / len(rs), 4) if rs else None
    skills = sorted({r["skill"] for r in rows})
    return {"n": len(rows), "accuracy": acc(rows), "right_tool": round(sum(r["right_tool"] for r in rows) / max(1, len(rows)), 4),
            "new_kinds_of_table": acc([r for r in rows if r["new_kind"]]),
            "real_tables": acc([r for r in rows if r.get("real")]), "real_tests": sum(1 for r in rows if r.get("real")),
            "skills": {k: {"n": len([r for r in rows if r["skill"] == k]), "accuracy": acc([r for r in rows if r["skill"] == k]),
                           "real_n": len([r for r in rows if r["skill"] == k and r.get("real")]),
                           "real_accuracy": acc([r for r in rows if r["skill"] == k and r.get("real")])} for k in skills}}


def exam_id(cases):
    """Which exam this is: the same questions give the same id, so a saved result can be reused only for the same exam."""
    import hashlib
    return hashlib.sha1("\n".join(f"{e['id']}|{e['question']}|{e['domain']}|{e['table_seed']}" for e in cases).encode()).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="a folder, a Hugging Face id, or 'tiny'")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--four-bit", action="store_true", help="load the model in 4 bits (for a 7B model on a 16 GB card)")
    ap.add_argument("--reuse", default="", help="a saved result: used instead of a new exam if it is the same model and the same exam")
    a = ap.parse_args()
    cases = [json.loads(l) for l in open(Path(a.data) / "test.jsonl")]
    if a.limit and a.limit < len(cases):                 # a smaller exam keeps every skill in proportion
        random.Random(5).shuffle(cases)
        cases = sorted(cases[:a.limit], key=lambda e: e["id"])
    eid = exam_id(cases)
    if a.reuse and Path(a.reuse).exists():
        old = json.loads(Path(a.reuse).read_text())
        if old.get("summary", {}).get("model") == a.model and old.get("summary", {}).get("exam_id") == eid:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(json.dumps(old, indent=1, ensure_ascii=False))
            print(f"reused {a.reuse}: same model, same exam")
            return
        print(f"{a.reuse} is for another model or exam: taking the exam")
    t0 = time.time()
    runner = AnswerKey(cases) if a.model == "answer-key" else AnswerKey(cases, silent=True) if a.model == "silent" else Runner(a.model, batch=a.batch, four_bit=a.four_bit)
    rows = score(play(runner, cases))
    s = summary(rows)
    s.update(model=a.model, minutes=round((time.time() - t0) / 60, 1), exam_id=eid)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"summary": s, "cases": rows}, indent=1, ensure_ascii=False))
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
