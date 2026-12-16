#!/usr/bin/env bash
# Convert a trained model (train.py's merged/ folder) into the 4-bit format WebLLM runs in the browser.
#
# The browser reuses WebLLM's ready-built program for the base model (for example Qwen2-1.5B-Instruct-q4f16_1_cs1k), so
# only the weights and the chat settings are made here, with the same quantisation (q4f16_1), context window (4096)
# and prefill chunk (1024) as that program.
#
#   bash export_mlc.sh runs/1.5b/merged runs/1.5b/mlc
set -euo pipefail
src="$1"; out="$2"
# The converter gets its own environment, so its libraries cannot clash with the training ones
# On a machine with an NVIDIA GPU the GPU build compresses the weights (its CPU build crashes compiling the compressor);
# MLC_CUDA picks the CUDA version of the wheels, or the first that installs and imports is used.
env="${MLC_ENV:-/tmp/mlc-env}"
device=cpu
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then device=cuda; fi
if [ ! -x "$env/bin/python" ]; then
  python -m venv "$env" 2>/dev/null || { rm -rf "$env"; python -m pip install --quiet virtualenv && python -m virtualenv --quiet "$env"; }   # Kaggle's Python has no ensurepip
  "$env/bin/pip" install --quiet --upgrade pip
  "$env/bin/pip" install --quiet numpy safetensors psutil tqdm requests transformers tokenizers sentencepiece tiktoken shortuuid prompt_toolkit fastapi uvicorn openai
  "$env/bin/pip" install --quiet torch --index-url https://download.pytorch.org/whl/cpu
  if [ "$device" = cuda ]; then
    for cu in ${MLC_CUDA:-cu128 cu124 cu123 cu122}; do
      if "$env/bin/pip" install --quiet --pre -f https://mlc.ai/wheels "mlc-llm-nightly-$cu" "mlc-ai-nightly-$cu" \
         && "$env/bin/python" -c "import tvm, mlc_llm; assert tvm.cuda(0).exist" ; then echo "MLC for $cu"; break; fi
      "$env/bin/pip" uninstall --quiet -y "mlc-llm-nightly-$cu" "mlc-ai-nightly-$cu" >/dev/null 2>&1 || true
    done
    "$env/bin/python" -c "import tvm; assert tvm.cuda(0).exist" 2>/dev/null || { echo "no MLC GPU build worked; using the CPU build"; device=cpu; }
  fi
  if [ "$device" = cpu ]; then "$env/bin/pip" install --quiet --pre -f https://mlc.ai/wheels mlc-llm-nightly-cpu mlc-ai-nightly-cpu; fi
fi
"$env/bin/python" -c "import tvm; import sys; sys.exit(0 if tvm.cuda(0).exist else 1)" 2>/dev/null && device=cuda || device=cpu
echo "converting on: $device"
# MLC's weight loaders pass a TVM dtype object to NumPy's astype, which NumPy rejects; give them the type's name
grep -rl "astype(dtype)" "$env"/lib/python*/site-packages/mlc_llm 2>/dev/null | xargs -r sed -i 's/\.astype(dtype)/.astype(str(dtype))/g' || true
mlc="$env/bin/python -m mlc_llm"
mkdir -p "$out"
# Newer transformers saves rope_theta inside "rope_parameters"; MLC reads it from the top level of config.json
python - "$src/config.json" <<'PY'
import json, sys
p = sys.argv[1]; c = json.load(open(p))
rp = c.get("rope_parameters") or {}
if isinstance(rp, dict) and "rope_type" not in rp and rp and all(isinstance(v, dict) for v in rp.values()):
    rp = next(iter(rp.values()))                       # per-layer-type form: {"full_attention": {...}}
if "rope_theta" not in c:
    c["rope_theta"] = rp.get("rope_theta", 1000000.0)
if "rope_scaling" not in c and rp.get("rope_type") not in (None, "default"):
    c["rope_scaling"] = rp
json.dump(c, open(p, "w"), indent=2)
print("config for MLC: rope_theta", c["rope_theta"])
PY
$mlc convert_weight "$src" --quantization q4f16_1 --device "$device" -o "$out"
$mlc gen_config "$src" --quantization q4f16_1 --conv-template qwen2 \
  --context-window-size 4096 --prefill-chunk-size 1024 -o "$out"
# the studio sends its own system prompt, so the model must not add one of its own
python - "$out/mlc-chat-config.json" <<'PY'
import json, sys
p = sys.argv[1]; c = json.load(open(p))
c.setdefault("conv_template", {})
if isinstance(c["conv_template"], dict):
    c["conv_template"]["system_message"] = ""
c["temperature"] = 0; c["top_p"] = 1
json.dump(c, open(p, "w"), indent=2)
PY
ls -la "$out" | head -20
du -sh "$out"
