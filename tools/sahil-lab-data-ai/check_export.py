"""Checks export_mlc.sh end to end on a tiny model saved the way train.py saves the real one (run on GitHub, which can
reach mlc.ai): a conversion failure then shows in two minutes instead of after nine hours of training.

    python check_export.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import train  # noqa: E402

work = Path(tempfile.mkdtemp())
model, tok = train.tiny_model_and_tokenizer()
model.save_pretrained(work / "merged", safe_serialization=True)
tok.save_pretrained(work / "merged")
print("saved config keys:", sorted(json.loads((work / "merged" / "config.json").read_text())))
subprocess.run(["bash", str(HERE / "export_mlc.sh"), str(work / "merged"), str(work / "mlc")], check=True)
cfg = json.loads((work / "mlc" / "mlc-chat-config.json").read_text())
assert (work / "mlc" / "tensor-cache.json").exists() or (work / "mlc" / "ndarray-cache.json").exists(), "no weights written"
assert cfg.get("context_window_size") == 4096 and cfg.get("prefill_chunk_size") == 1024, cfg
print("export ok:", sorted(p.name for p in (work / "mlc").iterdir())[:8])
