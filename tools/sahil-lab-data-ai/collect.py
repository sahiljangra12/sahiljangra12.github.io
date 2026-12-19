"""Collect a finished training run from Kaggle, publish the model, update the studio's scorecard.

Run by .github/workflows/sahil-lab-model-collect.yml every few hours. It does nothing until a run has finished that has
not been collected yet. Then:

  1. downloads the run's output (exams, training log, the browser-format model)
  2. applies the graduation rule (scorecard.py)
  3. if at least one skill graduated and HF_TOKEN is set: uploads the model to Hugging Face under a new version
     (a branch named after the run, so visitors' browsers fetch the new weights instead of an old cached copy)
  4. writes docs/data-ai-studio/model/scorecard.json and keeps the exams in tools/sahil-lab-data-ai/results/

Environment: KAGGLE_USERNAME and KAGGLE_KEY (or KAGGLE_API_TOKEN), HF_TOKEN.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CARD = ROOT / "docs" / "data-ai-studio" / "model" / "scorecard.json"
RESULTS = HERE / "results"
SLUG = "sahil-lab-data-ai-training"
sys.path.insert(0, str(HERE))
import scorecard  # noqa: E402


def kaggle(*args, check=True):
    r = subprocess.run(["kaggle", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"kaggle {' '.join(args)} failed: {r.stderr or r.stdout}")
    return (r.stdout or "") + (r.stderr or "")


def model_card(cfg, m, entry, hf_user):
    g = entry["graduated"]
    rows = "\n".join(f"| {v['name']} | {v['tests']} | {v['accuracy']:.0%} | {'' if v['base_accuracy'] is None else format(v['base_accuracy'], '.0%')} | {'yes' if v['graduated'] else 'not yet'} |"
                     for v in entry["skills"].values())
    return f"""---
license: apache-2.0
base_model: {m['base']}
tags: [sahil-lab, data-analysis, webllm, mlc-llm, tool-use]
---

# {m['label']}

{cfg['about']}

Made by [Sahil Lab](https://sahiljangra12.github.io/) for [Data AI Studio](https://sahiljangra12.github.io/data-ai-studio/), where it runs
inside the visitor's browser with [WebLLM](https://github.com/mlc-ai/web-llm): the visitor's file never leaves their device.

- Base model: [{m['base']}](https://huggingface.co/{m['base']}) (Apache 2.0), fine-tuned with LoRA, then quantised to 4 bits (q4f16_1) for WebGPU.
- Version: `{entry['version']}`, trained {entry['trained']} on {entry['trained_on']} made-up conversations.
- It answers by asking the studio's tools for figures (aggregate, get_rows, run_test, show_chart) and copying them; the studio checks
  every figure in its answer against what the tools returned.

## Exam

{entry['exam']['tests']} questions on tables and wordings it never saw in training, a third of them on kinds of table it never saw.
Passed: **{entry['exam']['accuracy']:.0%}** (the untrained base model: {'' if entry['exam']['base_accuracy'] is None else format(entry['exam']['base_accuracy'], '.0%')}).

| Skill | Tests | Passed | Base model | Used in the studio |
|---|---|---|---|---|
{rows}

{cfg['graduation']['explain']}

Code and data generator: https://github.com/sahiljangra12/sahiljangra12.github.io/tree/main/tools/sahil-lab-data-ai
"""


def publish(m, entry, mlc: Path, cfg):
    from huggingface_hub import HfApi
    api = HfApi(token=os.environ["HF_TOKEN"])
    user = api.whoami()["name"]
    repo = f"{user}/{m['hf_repo']}"
    api.create_repo(repo, repo_type="model", exist_ok=True, private=False)
    entry_for_card = dict(entry, model_url=f"https://huggingface.co/{repo}/resolve/{entry['version']}/")
    (mlc / "README.md").write_text(model_card(cfg, m, entry_for_card, user))
    api.upload_folder(repo_id=repo, folder_path=str(mlc), commit_message=f"{m['label']} {entry['version']}")
    api.create_branch(repo, branch=entry["version"], exist_ok=True)      # the version the studio loads; main always has the newest
    return user


RUN_FILES = ("run.json", "exam.json", "exam_base.json", "train_log.json", "gguf.json")


def seen_versions():
    f = RESULTS / "collected.json"
    return set(json.loads(f.read_text()).get("versions", [])) if f.exists() else set()


def mark_seen(version, run):
    RESULTS.mkdir(exist_ok=True)
    f = RESULTS / "collected.json"
    d = json.loads(f.read_text()) if f.exists() else {"versions": []}
    if version not in d["versions"]:
        d["versions"].append(version)
    d["last"] = {k: run.get(k) for k in ("model", "version", "where", "ok", "minutes", "commit", "error")}
    f.write_text(json.dumps(d, indent=1) + "\n")


def convert_from_adapter(m, adapter: Path, dest: Path):
    """Merge a run's LoRA adapter into the base model on this machine's CPU and write the browser version."""
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer
    import export_webllm
    base = AutoModelForCausalLM.from_pretrained(m["base"], dtype=torch.float32)
    merged = PeftModel.from_pretrained(base, str(adapter)).merge_and_unload()
    W = {k: v.detach().float().numpy() for k, v in merged.state_dict().items()}
    if "lm_head.weight" in W and getattr(merged.config, "tie_word_embeddings", False):
        del W["lm_head.weight"]
    del merged, base
    base_dir = export_webllm.fetch_base(m["webllm_base"], Path("/tmp/webllm-base"))
    export_webllm.write(W, base_dir, dest)
    print(f"converted on the collector: {dest}")


def save_progress(m, out: Path, run):
    """A big model learns over several runs. Keep this run's adapter in progress/ of the model's public Hugging Face
    repository; the next run downloads it and carries on (kaggle_job.py)."""
    adapter, log = out / "adapter", out / "train_log.json"
    if not (m.get("continue") and (adapter / "adapter_config.json").exists() and log.exists() and os.environ.get("HF_TOKEN")):
        return
    from huggingface_hub import HfApi
    api = HfApi(token=os.environ["HF_TOKEN"])
    repo = f"{api.whoami()['name']}/{m['hf_repo']}"
    api.create_repo(repo, repo_type="model", exist_ok=True, private=False)
    learned = json.loads(log.read_text()).get("examples") or 0
    state = {"examples_total": int(run.get("examples_before", 0)) + int(learned), "runs": int(run.get("runs_before", 0)) + 1,
             "last_version": run.get("version")}
    (adapter / "state.json").write_text(json.dumps(state, indent=1))
    api.upload_folder(repo_id=repo, folder_path=str(adapter), path_in_repo="progress",
                      commit_message=f"{m['label']}: training so far ({state['examples_total']} examples over {state['runs']} runs)")
    print(f"Saved the training so far to {repo}/progress: {state['examples_total']} examples over {state['runs']} runs.")


def process_run(out: Path, cfg, may_publish: bool, already_published_by: str = ""):
    """One finished run in a folder (run.json, the exams, the training log, mlc/): publish it if it graduated (unless it
    was published where it ran), keep its exams, and update the studio's scorecard."""
    run = json.loads((out / "run.json").read_text())
    key = run.get("model")
    m = next((x for x in cfg["models"] if x["key"] == key), None)
    mark_seen(run.get("version"), run)
    if m:
        try:
            save_progress(m, out, run)
        except Exception as e:                            # never lose the scorecard update over this
            print("Could not save the training so far:", repr(e)[:400])
    if m and not run.get("ok") and (out / "exam.json").exists() and (out / "adapter").exists() and m["method"] == "lora":
        try:                                              # training and the exam finished; only the conversion failed: redo it here
            print(f"The run stopped at the conversion ({run.get('error')}); converting here from its adapter.")
            convert_from_adapter(m, out / "adapter", out / "mlc")
            run.update(ok=True, error=None, converted_by="collector")
            (out / "run.json").write_text(json.dumps(run, indent=1))
        except Exception as e:
            print("Converting here failed too:", repr(e)[:500])
    if not m or not run.get("ok") or not (out / "exam.json").exists():
        print(f"The run {run.get('version')} did not finish: {run.get('error') or 'no exam'}")
        if m:                                             # keep how far it got, and the base model's exam for the next run
            dest = RESULTS / key
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy(out / "run.json", dest / "last_unfinished_run.json")
            for f in ("exam.json", "train_log.json"):          # an exam taken before a later step failed is still worth keeping
                if (out / f).exists():
                    shutil.copy(out / f, dest / f"last_unfinished_{f}")
            eid = lambda f: json.loads(f.read_text()).get("summary", {}).get("exam_id") if f.exists() else None
            if (out / "exam_base.json").exists() and eid(out / "exam_base.json") != eid(dest / "exam_base.json"):
                shutil.copy(out / "exam_base.json", dest / "exam_base.json")
                print("Kept the base model's exam, so the next run can skip it.")
            for s in run.get("steps", []):
                print(f"  {s['minute']:>6} min  {s['step']}")
        return None
    dest = RESULTS / key
    dest.mkdir(parents=True, exist_ok=True)
    for f in RUN_FILES:
        if (out / f).exists():
            shutil.copy(out / f, dest / f)
    rd = lambda f: json.loads((out / f).read_text()) if (out / f).exists() else None
    exam, base, log = rd("exam.json"), rd("exam_base.json"), rd("train_log.json")
    entry = scorecard.build(cfg, m, exam, base, log, run["version"], "", False)
    hf_user, published = already_published_by, bool(already_published_by)
    if not published and entry["graduated"] and may_publish and os.environ.get("HF_TOKEN") and (out / "mlc" / "mlc-chat-config.json").exists():
        hf_user = publish(m, entry, out / "mlc", cfg)
        published = True
    elif not entry["graduated"]:
        print("No skill reached the graduation rule yet, so this version is not published; the studio keeps what it had.")
    gf = next((f for f in (out / "mlc" / "gguf.json", out / "gguf.json") if f.exists()), None)        # Kaggle: in mlc/; Colab: beside the exams
    gguf = json.loads(gf.read_text()) if gf and published else None
    entry = scorecard.build(cfg, m, exam, base, log, run["version"], hf_user, published, gguf)
    if published or not CARD.exists() or not any(x.get("key") == key and x.get("published") for x in json.loads(CARD.read_text()).get("models", [])):
        scorecard.merge(CARD, cfg, entry)
    print(f"{m['label']} {run['version']} ({run.get('where', 'kaggle')}): {entry['exam']['accuracy']} overall; "
          f"graduated: {', '.join(entry['graduated']) or 'none yet'}; published: {published}")
    return entry


def from_kaggle(cfg):
    user = os.environ.get("KAGGLE_USERNAME") or ""
    if not user or not (os.environ.get("KAGGLE_KEY") or os.environ.get("KAGGLE_API_TOKEN")):
        print("Kaggle: no account set up (KAGGLE_USERNAME / KAGGLE_KEY).")
        return
    kernel = f"{user}/{SLUG}"
    st = kaggle("kernels", "status", kernel, check=False)
    print("Kaggle:", st.strip()[:300])
    if re.search(r"not found|404|denied", st, re.I):
        print("Kaggle: no training run has been started yet.")
        return
    if not re.search(r"complete|error|cancel", st, re.I):
        print("Kaggle: the run is still going.")
        return
    out = Path("/tmp/sl-collect")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    kaggle("kernels", "output", kernel, "-p", str(out))
    if not (out / "run.json").exists():
        print("Kaggle: the run left no run.json.")
        return
    version = json.loads((out / "run.json").read_text()).get("version")
    if version in seen_versions():
        print(f"Kaggle: run {version} was collected already.")
        return
    process_run(out, cfg, may_publish=True)


def from_colab(cfg):
    """Runs made in the Colab notebook: it publishes the model itself and leaves the run's files in runs/<version>/
    of the model's Hugging Face repository."""
    if not os.environ.get("HF_TOKEN"):
        print("Hugging Face: no HF_TOKEN, so Colab runs cannot be read.")
        return
    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi(token=os.environ["HF_TOKEN"])
    user = api.whoami()["name"]
    for m in cfg["models"]:
        repo = f"{user}/{m['hf_repo']}"
        try:
            files = api.list_repo_files(repo)
        except Exception:
            continue
        versions = sorted({f.split("/")[1] for f in files if f.startswith("runs/") and f.endswith("/run.json")})
        for v in [x for x in versions if x not in seen_versions()]:
            out = Path("/tmp/sl-colab") / v
            out.mkdir(parents=True, exist_ok=True)
            for f in RUN_FILES:
                if f"runs/{v}/{f}" in files:
                    shutil.copy(hf_hub_download(repo, f"runs/{v}/{f}", token=os.environ["HF_TOKEN"]), out / f)
            run = json.loads((out / "run.json").read_text())
            print(f"Hugging Face: found the Colab run {v}")
            process_run(out, cfg, may_publish=False, already_published_by=user if run.get("published") else "")


def main():
    cfg = json.loads((HERE / "config.json").read_text())
    from_kaggle(cfg)
    from_colab(cfg)


if __name__ == "__main__":
    main()
