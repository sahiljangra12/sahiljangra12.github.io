"""One training run of Sahil Lab Data AI, on a free Kaggle GPU (T4).

GitHub Actions (.github/workflows/sahil-lab-model-train.yml) pushes this file to Kaggle with MODEL_KEY filled in, and
Kaggle runs it from top to bottom. It needs no keys: the base model comes from Hugging Face, which is public, and the
code from this repository, which is public. What it leaves in /kaggle/working is collected afterwards by
.github/workflows/sahil-lab-model-collect.yml, which publishes the model and updates the studio's scorecard.

    1. get the code and the libraries
    2. make fresh training data (new tables every run) and the exam
    3. take the base model's exam, once per base model (later runs reuse it)
    4. train, then take the exam again
    5. convert the trained model for the browser (WebLLM)
"""
import json
import os
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

MODEL_KEY = "1.5b"                                   # filled in by the workflow
MODEL_KEY = os.environ.get("SL_MODEL", MODEL_KEY)    # on Colab the notebook sets these three
REPO = "https://github.com/sahiljangra12/sahiljangra12.github.io"
OUT = Path(os.environ.get("SL_OUT", "/kaggle/working"))
TMP = Path(os.environ.get("SL_TMP", "/kaggle/temp" if Path("/kaggle/temp").exists() else "/tmp/sl"))
OUT.mkdir(parents=True, exist_ok=True)
VERSION = "v" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
t0 = time.time()
status = {"model": MODEL_KEY, "version": VERSION, "where": "colab" if os.environ.get("SL_OUT") else "kaggle", "started": datetime.now(timezone.utc).isoformat(), "steps": []}


def step(name):
    status["steps"].append({"step": name, "minute": round((time.time() - t0) / 60, 1)})
    (OUT / "run.json").write_text(json.dumps(status, indent=1))
    print(f"\n===== {name} ({round((time.time() - t0) / 60, 1)} min) =====", flush=True)


def sh(cmd, cwd=None):
    """Run a command, showing its output as it goes; if it fails, keep its last lines in run.json."""
    print("$", cmd, flush=True)
    tail = []
    p = subprocess.Popen(cmd, shell=True, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in p.stdout:
        print(line, end="", flush=True)
        tail = (tail + [line.rstrip()])[-40:]
    if p.wait():
        status["error_tail"] = tail
        raise RuntimeError(f"{cmd.split()[1] if len(cmd.split()) > 1 else cmd} failed: " + (next((l for l in reversed(tail) if "Error" in l), tail[-1] if tail else "")))


try:
    TMP.mkdir(parents=True, exist_ok=True)
    step("getting the code")
    src = TMP / "repo"
    if src.exists():
        shutil.rmtree(src)
    sh(f"git clone --depth 1 {REPO} {src}")
    here = src / "tools" / "sahil-lab-data-ai"
    status["commit"] = subprocess.run("git rev-parse HEAD", shell=True, cwd=src, capture_output=True, text=True).stdout.strip()
    sh(f"{sys.executable} -m pip install --quiet -r requirements-train.txt", cwd=here)
    # an old torchao preinstalled on Kaggle and Colab makes peft refuse to load; nothing here uses it
    subprocess.run(f"{sys.executable} -m pip uninstall --quiet -y torchao", shell=True)
    cfg = json.loads((here / "config.json").read_text())
    m = next(x for x in cfg["models"] if x["key"] == MODEL_KEY)

    step("making data")
    # new tables every run, from seeds far away from the exam's (config.json data.seed and the next three)
    seed = int(datetime.now(timezone.utc).strftime("%Y%m%d")) * 1000 + 101
    data = TMP / "data"
    sh(f"{sys.executable} make_data.py --out {data} --train {cfg['data']['train']} --val {cfg['data']['val']} --test 0 --seed {seed}", cwd=here)
    sh(f"{sys.executable} make_data.py --out {TMP / 'exam'} --train 0 --val 0 --test {cfg['data']['test']} --seed {cfg['data']['seed']}", cwd=here)
    shutil.copy(TMP / "exam" / "test.jsonl", data / "test.jsonl")

    step("quick check: two training steps on the real model, so a problem shows in minutes, not hours")
    sh(f"{sys.executable} train.py --model {MODEL_KEY} --data {data} --out {TMP / 'check'} --max-steps 2", cwd=here)
    shutil.rmtree(TMP / "check", ignore_errors=True)

    base_exam = here / "results" / MODEL_KEY / "exam_base.json"
    if (OUT / "exam_base.json").exists() and json.loads((OUT / "exam_base.json").read_text()).get("summary", {}).get("model") == m["base"]:
        step("base model exam: reusing the one taken earlier in this session")
    elif base_exam.exists():
        step("base model exam: reusing the saved one")
        shutil.copy(base_exam, OUT / "exam_base.json")
    else:
        step("base model exam")
        # the untrained model is only the reference line, so 300 questions are enough (and save half an hour)
        sh(f"{sys.executable} evaluate.py --model {m['base']} --data {data} --out {OUT / 'exam_base.json'} --limit {min(300, m['eval_limit'])}", cwd=here)

    step("training")
    run = TMP / "run"
    # Kaggle stops a run at 11.5 hours: training gets what is left after keeping 100 minutes for merging, the exam and conversion
    budget = max(30, 690 - (time.time() - t0) / 60 - 100)
    status["training_budget_minutes"] = round(budget)
    sh(f"{sys.executable} train.py --model {MODEL_KEY} --data {data} --out {run} --max-minutes {budget:.0f}", cwd=here)
    shutil.copy(run / "train_log.json", OUT / "train_log.json")

    step("exam after training")
    sh(f"{sys.executable} evaluate.py --model {run / 'merged'} --data {data} --out {OUT / 'exam.json'} --limit {m['eval_limit']}", cwd=here)

    # the learned weights are small (the LoRA adapter): keep them, so a failed conversion never costs a retraining
    shutil.copytree(run / "adapter", OUT / "adapter", dirs_exist_ok=True)

    step("converting for the browser")
    sh(f"{sys.executable} export_webllm.py --model {run / 'merged'} --base {m['webllm_base']} --out {OUT / 'mlc'}", cwd=here)
    status["ok"] = True
except Exception as e:                                              # the collector reads this and reports it
    status["ok"] = False
    status["error"] = str(e)[:2000]
    print("\nFAILED:", e, flush=True)
    if status.get("error_tail"):
        print("The last lines before it failed:\n" + "\n".join(status["error_tail"][-25:]), flush=True)
finally:
    status["finished"] = datetime.now(timezone.utc).isoformat()
    status["minutes"] = round((time.time() - t0) / 60, 1)
    (OUT / "run.json").write_text(json.dumps(status, indent=1))
    print(json.dumps(status, indent=1))
