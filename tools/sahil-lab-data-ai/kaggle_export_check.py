"""On a Kaggle GPU: convert a tiny model with export_mlc.sh, the way the real run will, and record the result in
/kaggle/working/export_check.json. Pushed by the "Sahil Lab Data AI · export check" workflow (job export-on-kaggle)."""
import json
import subprocess
import sys
from pathlib import Path

OUT = Path("/kaggle/working")
res = {"ok": False}
try:
    subprocess.run("git clone --depth 1 https://github.com/sahiljangra12/sahiljangra12.github.io /tmp/repo", shell=True, check=True)
    here = "/tmp/repo/tools/sahil-lab-data-ai"
    subprocess.run(f"{sys.executable} -m pip install --quiet -r requirements-train.txt && {sys.executable} -m pip uninstall --quiet -y torchao", shell=True, cwd=here)
    p = subprocess.run(f"{sys.executable} check_export.py", shell=True, cwd=here, capture_output=True, text=True)
    res["log_tail"] = (p.stdout + p.stderr).splitlines()[-60:]
    res["ok"] = p.returncode == 0
except Exception as e:
    res["error"] = repr(e)
print("\n".join(res.get("log_tail", [])))
(OUT / "export_check.json").write_text(json.dumps(res, indent=1))
print("EXPORT CHECK", "PASSED" if res["ok"] else "FAILED")
