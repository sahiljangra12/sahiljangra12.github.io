"""The last step of a Colab run (colab_train.ipynb): publish the model if it graduated, and leave the run's results on
Hugging Face, in runs/<version>/ of the model's repository, where the GitHub collector (collect.py) reads them and
updates the studio's scorecard.

    HF_TOKEN=... python colab_finish.py /content/out
"""
import json
import shutil
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import collect  # noqa: E402
import scorecard  # noqa: E402


def main(out: Path):
    from huggingface_hub import HfApi
    cfg = json.loads((HERE / "config.json").read_text())
    run = json.loads((out / "run.json").read_text())
    if not run.get("ok"):
        print("The run did not finish, so there is nothing to publish:", run.get("error"))
        if run.get("error_tail"):
            print("\nThe last lines before it failed (paste these to Claude):\n" + "\n".join(run["error_tail"][-25:]))
        return
    m = next(x for x in cfg["models"] if x["key"] == run["model"])
    rd = lambda f: json.loads((out / f).read_text()) if (out / f).exists() else None
    entry = scorecard.build(cfg, m, rd("exam.json"), rd("exam_base.json"), rd("train_log.json"), run["version"], "", False)
    print(f"Exam: {entry['exam']['accuracy']:.1%} passed (untrained model: {entry['exam']['base_accuracy'] or 0:.1%})")
    for k, v in entry["skills"].items():
        print(f"  {v['name']:<58} {v['accuracy']:.0%}  {'graduated' if v['graduated'] else 'not yet'}")
    api = HfApi(token=os.environ["HF_TOKEN"])
    user = api.whoami()["name"]
    repo = f"{user}/{m['hf_repo']}"
    run["published"] = False
    if entry["graduated"] and (out / "mlc" / "mlc-chat-config.json").exists():
        collect.publish(m, entry, out / "mlc", cfg)
        run["published"] = True
        print(f"Published: https://huggingface.co/{repo}/tree/{run['version']}")
    else:
        api.create_repo(repo, repo_type="model", exist_ok=True, private=False)
        print("No skill reached 90% yet, so the model is not published; the studio keeps using the hosted AI.")
    (out / "run.json").write_text(json.dumps(run, indent=1))
    if (out / "mlc" / "gguf.json").exists() and run["published"]:     # the collector reads where the GGUF copy is from here
        shutil.copy(out / "mlc" / "gguf.json", out / "gguf.json")
    for f in collect.RUN_FILES:
        if (out / f).exists():
            api.upload_file(path_or_fileobj=str(out / f), path_in_repo=f"runs/{run['version']}/{f}", repo_id=repo,
                            commit_message=f"Exam results of {run['version']}")
    print("Results saved for the studio. GitHub's collector picks them up within three hours, or now if you run it:")
    print("https://github.com/sahiljangra12/sahiljangra12.github.io/actions/workflows/sahil-lab-model-collect.yml")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "/content/out"))
