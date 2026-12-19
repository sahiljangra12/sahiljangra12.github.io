"""Turn an exam into the scorecard Data AI Studio reads (docs/data-ai-studio/model/scorecard.json).

For each skill the trained model's pass rate is compared with the graduation rule in config.json. A skill graduates
when the trained model passes at least min_accuracy of at least min_tests questions and, if must_beat_base, does
better than the untrained base model on the same questions. The studio sends only graduated skills to Sahil Lab Data AI.

    python scorecard.py --model 1.5b --exam runs/1.5b/exam.json --base-exam runs/1.5b/exam_base.json \
        --train-log runs/1.5b/train_log.json --version v20261215 --hf-user sahiljangra12 \
        --published --into ../../docs/data-ai-studio/model/scorecard.json
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_NAMES = {"stat": "Single figures (total, average, median, lowest, highest)", "group_stat": "Figures by group",
               "count": "Counting rows", "top_rows": "Top and bottom rows", "relationship": "Is one column related to another",
               "compare_groups": "Do groups differ (t-test, ANOVA)", "trend": "Trends over time", "chart": "Charts",
               "two_step": "Two-step questions", "no_column": "Saying when a column is not there"}


def build(cfg, m, exam, base, train_log, version, hf_user, published, gguf=None):
    rule = cfg["graduation"]
    s, b = exam["summary"], (base or {}).get("summary")
    # The baseline can be a smaller sample. Compare only identical questions,
    # while still requiring the accuracy threshold across the full skill exam.
    paired = {}
    if b and b.get("model") == m["base"]:
        reference = {(r["id"], r["skill"], r["question"]): r["passed"] for r in base.get("cases", [])}
        for r in exam.get("cases", []):
            key = (r["id"], r["skill"], r["question"])
            if key in reference:
                paired.setdefault(r["skill"], {})[key] = (reference[key], r["passed"])
    skills = {}
    for k, v in s["skills"].items():
        pairs = list(paired.get(k, {}).values())
        base_acc = sum(x for x, _ in pairs) / len(pairs) if pairs else None
        matched = sum(y for _, y in pairs) / len(pairs) if pairs else None
        real_n, real_acc = v.get("real_n", 0), v.get("real_accuracy")
        real_ok = "min_real_accuracy" not in rule or (real_n >= rule.get("min_real_tests", 10) and real_acc is not None and real_acc >= rule["min_real_accuracy"])
        grad = (v["n"] >= rule["min_tests"] and v["accuracy"] is not None and v["accuracy"] >= rule["min_accuracy"] and real_ok
                and (not rule["must_beat_base"] or (len(pairs) >= rule["min_tests"] and matched > base_acc)))
        skills[k] = {"name": SKILL_NAMES.get(k, k), "tests": v["n"], "accuracy": v["accuracy"], "real_tests": real_n, "real_accuracy": real_acc,
                     "base_accuracy": base_acc, "paired_tests": len(pairs), "paired_accuracy": matched, "graduated": bool(grad)}
    entry = {
        "key": m["key"], "label": m["label"], "base": m["base"], "licence": m["licence"], "webllm_base": m["webllm_base"],
        "download": m["download"], "memory": m["memory"], "version": version,
        "model_id": f"Sahil-Lab-Data-AI-{m['key'].upper()}-{version}-q4f16_1-MLC",
        "model_url": f"https://huggingface.co/{hf_user}/{m['hf_repo']}/resolve/{version}/" if hf_user else None,
        "published": bool(published and hf_user),
        # the same model as one GGUF file (export_gguf.py), for browsers without WebGPU: run on the processor with wllama
        **({"gguf_url": f"https://huggingface.co/{hf_user}/{m['hf_repo']}/resolve/{version}/{gguf['file']}", "gguf_download": gguf.get("download", ""),
            "gguf_quant": gguf.get("quant", "")} if gguf and gguf.get("file") and hf_user else {}),
        "trained": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "trained_on": (train_log or {}).get("examples"), "training_minutes": (train_log or {}).get("minutes"),
        "exam": {"tests": s["n"], "accuracy": s["accuracy"], "right_tool": s["right_tool"], "new_kinds_of_table": s["new_kinds_of_table"],
                 "real_tables": s.get("real_tables"), "real_tests": s.get("real_tests"),
                 "base_accuracy": b["accuracy"] if b else None},
        "skills": skills,
        "graduated": [k for k, v in skills.items() if v["graduated"]],
    }
    return entry


def merge(path: Path, cfg, entry):
    card = json.loads(path.read_text()) if path.exists() else {}
    card.update(name=cfg["name"], about=cfg["about"], rule=cfg["graduation"], updated=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))
    models = [x for x in card.get("models", []) if x.get("key") != entry["key"]]
    old = next((x for x in card.get("models", []) if x.get("key") == entry["key"]), None)
    # A higher average must not silently remove an existing skill or a downloadable version.
    if old and old.get("published") and (
        not entry.get("published") or entry["exam"]["accuracy"] is None
        or entry["exam"]["accuracy"] < (old.get("exam", {}).get("accuracy") or 0)
        or not set(old["graduated"]).issubset(entry["graduated"])
    ):
        old["last_attempt"] = {"version": entry["version"], "accuracy": entry["exam"]["accuracy"], "kept_previous": True}
        models.append(old)
    else:
        models.append(entry)
    order = [m["key"] for m in cfg["models"]]
    card["models"] = sorted(models, key=lambda x: order.index(x["key"]) if x["key"] in order else 99)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(card, indent=1, ensure_ascii=False) + "\n")
    return card


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--exam", required=True)
    ap.add_argument("--base-exam")
    ap.add_argument("--train-log")
    ap.add_argument("--version", required=True)
    ap.add_argument("--hf-user", default="")
    ap.add_argument("--published", action="store_true")
    ap.add_argument("--into", required=True)
    ap.add_argument("--entry-only", help="write just this model's entry here instead of merging")
    a = ap.parse_args()
    cfg = json.loads((HERE / "config.json").read_text())
    m = next(x for x in cfg["models"] if x["key"] == a.model)
    rd = lambda p: json.loads(Path(p).read_text()) if p and Path(p).exists() else None
    entry = build(cfg, m, rd(a.exam), rd(a.base_exam), rd(a.train_log), a.version, a.hf_user, a.published)
    if a.entry_only:
        Path(a.entry_only).write_text(json.dumps(entry, indent=1))
    card = merge(Path(a.into), cfg, entry)
    e = next(x for x in card["models"] if x["key"] == a.model)
    print(f"{e['label']} {e['version']}: {e['exam']['accuracy']} overall; graduated: {', '.join(e['graduated']) or 'none yet'}")


if __name__ == "__main__":
    main()
