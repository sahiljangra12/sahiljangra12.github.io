"""Write a trained model in WebLLM's 4-bit format (q4f16_1), without MLC's compiler.

WebLLM's official package for the base model (for example mlc-ai/Qwen2.5-1.5B-Instruct-q4f16_1-MLC) already has
everything the browser needs: the chat settings, the tokenizer and the list of weight tensors with their names, shapes
and places in the shard files (tensor-cache.json). A fine-tuned model has exactly the same architecture, so this takes
that package and replaces only the numbers: every weight of the trained model is compressed to 4 bits the way MLC's
q4f16_1 does it (groups of 32 along each row, a float16 scale per group, eight 4-bit values per uint32) and written
into the same places. Norms and biases stay float16.

    python export_webllm.py --model runs/1.5b/merged --base Qwen2.5-1.5B-Instruct-q4f16_1-MLC --out runs/1.5b/mlc
    python export_webllm.py --verify Qwen/Qwen2.5-0.5B-Instruct --base Qwen2.5-0.5B-Instruct-q4f16_1-MLC   # the original weights must give the official bytes
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np

GROUP, PER_WORD, MAX_INT = 32, 8, 7          # q4f16_1: 32 values per scale, 8 four-bit values per uint32, values -7..7 stored as 0..14


def fetch_base(base: str, dest: Path, with_shards: bool = False) -> Path:
    """Download WebLLM's official package for the base model (settings, tokenizer, tensor list; the weights only if asked)."""
    from huggingface_hub import snapshot_download
    pats = ["*.json", "*.txt", "*.model", "tokenizer*", "merges.txt", "vocab.json"] + (["*.bin"] if with_shards else [])
    return Path(snapshot_download(f"mlc-ai/{base}", local_dir=str(dest), allow_patterns=pats))


def load_weights(src: str) -> dict:
    """Every tensor of a Hugging Face model (folder or hub id), as float16 numpy arrays: everything WebLLM keeps is
    float16 or made from float16, and half the memory lets the 7B model fit a 30 GB machine."""
    import torch
    from safetensors.torch import load_file
    p = Path(src)
    if not p.exists():
        from huggingface_hub import snapshot_download
        p = Path(snapshot_download(src, allow_patterns=["*.safetensors", "*.json"]))
    out = {}
    for f in sorted(p.glob("*.safetensors")):
        for k, v in load_file(str(f)).items():
            out[k] = v.to(torch.float16).numpy()
    return out


VARIANT = {"scale": "mul16", "x": "f16", "round": "half_even_after_shift"}   # how MLC does the arithmetic: --verify matched it byte for byte (Dec 2026)


def quantize(w: np.ndarray, variant: dict = None):
    """q4f16_1 of a [N, K] weight: returns (q_weight uint32 [N, K/8], q_scale float16 [N, K/32]).

    MLC casts the weight to float16, takes the largest absolute value of each group of 32, multiplies it by float16(1/7)
    for the scale, and stores round(w / scale + 7), halves to even, clipped to 0..14, eight to a uint32, lowest bits
    first. With the default settings this matches WebLLM's official Qwen2.5 weights byte for byte."""
    v = dict(VARIANT, **(variant or {}))
    w16 = w.astype(np.float16)
    n, k = w16.shape
    g = w16.reshape(n, k // GROUP, GROUP)
    max_abs = np.abs(g).max(axis=2, keepdims=True)
    if v["scale"] == "div16":            # max_abs / 7, rounded once to float16
        scale = (max_abs.astype(np.float32) / np.float32(MAX_INT)).astype(np.float16)
    elif v["scale"] == "mul16":          # max_abs * float16(1/7)
        scale = (max_abs * np.float16(1.0 / MAX_INT)).astype(np.float16)
    else:                                # max_abs * float32(1/7)
        scale = (max_abs.astype(np.float32) * np.float32(1.0 / MAX_INT)).astype(np.float16)
    safe = np.where(scale == 0, np.float16(1), scale)
    if v["x"] == "f16":                  # the division rounded to float16, as float16 arithmetic does
        x = (g / safe).astype(np.float16).astype(np.float32)
    else:
        x = g.astype(np.float32) / safe.astype(np.float32)
    if v["round"] == "after_shift":      # round(x + 7): every value is positive, so halves go up
        y = x + MAX_INT
        if v["x"] == "f16":
            y = y.astype(np.float16).astype(np.float32)
        r = np.floor(y + 0.5)
    elif v["round"] == "half_even_after_shift":
        y = x + MAX_INT
        if v["x"] == "f16":
            y = y.astype(np.float16).astype(np.float32)
        r = np.rint(y)
    else:                                # round(x) + 7, halves away from zero
        r = np.floor(np.abs(x) + 0.5) * np.sign(x) + MAX_INT
    q = np.clip(r, 0, 2 * MAX_INT).astype(np.uint32).reshape(n, k // PER_WORD, PER_WORD)
    packed = np.zeros((n, k // PER_WORD), dtype=np.uint32)
    for j in range(PER_WORD):
        packed |= q[:, :, j] << np.uint32(4 * j)
    return packed, scale.reshape(n, k // GROUP)


def source_for(name: str, W: dict) -> np.ndarray:
    """The trained tensor that a WebLLM tensor is made from (MLC fuses q/k/v and gate/up)."""
    m = re.match(r"(.*)\.(q_weight|q_scale)$", name)
    base = m.group(1) if m else name
    L = re.match(r"model\.layers\.(\d+)\.(.*)", base)
    if L:
        pre, rest = f"model.layers.{L.group(1)}.", L.group(2)
        if rest == "self_attn.c_attn":
            return np.concatenate([W[pre + f"self_attn.{x}_proj.weight"] for x in "qkv"], axis=0)
        if rest == "self_attn.c_attn.bias":
            return np.concatenate([W[pre + f"self_attn.{x}_proj.bias"] for x in "qkv"], axis=0)
        if rest == "mlp.gate_up_proj":
            return np.concatenate([W[pre + "mlp.gate_proj.weight"], W[pre + "mlp.up_proj.weight"]], axis=0)
        if pre + rest + ".weight" in W and m:
            return W[pre + rest + ".weight"]
        if pre + rest in W:
            return W[pre + rest]
    if base == "lm_head" and "lm_head.weight" not in W:
        return W["model.embed_tokens.weight"]                     # tied embeddings
    for cand in (base + ".weight", base):
        if cand in W:
            return W[cand]
    raise KeyError(f"no trained tensor for WebLLM tensor {name}")


def tensor_for(rec: dict, W: dict, cache: dict, variant=None) -> np.ndarray:
    name = rec["name"]
    m = re.match(r"(.*)\.(q_weight|q_scale)$", name)
    if m:
        key = m.group(1)
        if key not in cache:
            cache.clear()                                         # weight and scale come in pairs: keep one pair at a time
            cache[key] = quantize(source_for(name, W), variant)
        arr = cache[key][0 if m.group(2) == "q_weight" else 1]
    else:
        arr = source_for(name, W).astype(np.dtype(rec["dtype"]))
    if list(arr.shape) != list(rec["shape"]) or str(arr.dtype) != rec["dtype"]:
        raise ValueError(f"{name}: made {list(arr.shape)} {arr.dtype}, WebLLM wants {rec['shape']} {rec['dtype']}")
    return arr


def encode(rec: dict, arr: np.ndarray) -> bytes:
    """The bytes of one tensor as the shard holds them. "f32-to-bf16" means a float32 tensor is kept as bfloat16 (its
    top 16 bits, rounded); it says nothing about tensors of other types, which are stored as they are."""
    fmt = rec.get("format", "raw")
    if fmt == "f32-to-bf16" and rec["dtype"] == "float32":
        u = np.ascontiguousarray(arr, dtype=np.float32).view(np.uint32)
        return ((u + np.uint32(0x7FFF) + ((u >> np.uint32(16)) & np.uint32(1))) >> np.uint32(16)).astype(np.uint16).tobytes()
    if fmt not in ("raw", "f32-to-bf16"):
        raise ValueError(f"{rec['name']}: format {fmt} is not handled")
    return np.ascontiguousarray(arr).tobytes()


def write(W: dict, base_dir: Path, out: Path, variant=None):
    """The shard files of tensor-cache.json, filled with the trained model's tensors."""
    cache_file = next(f for f in ("tensor-cache.json", "ndarray-cache.json") if (base_dir / f).exists())
    tc = json.loads((base_dir / cache_file).read_text())
    out.mkdir(parents=True, exist_ok=True)
    cache = {}
    for shard in tc["records"]:
        buf = bytearray(shard["nbytes"])
        for rec in shard["records"]:
            b = encode(rec, tensor_for(rec, W, cache, variant))
            assert len(b) == rec["nbytes"], rec["name"]
            buf[rec["byteOffset"]:rec["byteOffset"] + len(b)] = b
        (out / shard["dataPath"]).write_bytes(bytes(buf))
    for f in base_dir.iterdir():                                  # settings, tokenizer and the tensor list, as they are
        if f.is_file() and not f.name.endswith(".bin") and not f.name.startswith("."):
            shutil.copy(f, out / f.name)
    cfg_path = out / "mlc-chat-config.json"
    c = json.loads(cfg_path.read_text())
    if isinstance(c.get("conv_template"), dict):
        c["conv_template"]["system_message"] = ""                 # the studio sends its own system prompt
    c["temperature"], c["top_p"] = 0, 1
    cfg_path.write_text(json.dumps(c, indent=2))
    return tc


def compare(tc, official, W, variant, names=None):
    same = total = 0
    worst = []
    cache = {}
    for shard in tc["records"]:
        raw = None
        for rec in shard["records"]:
            if names is not None and rec["name"] not in names:
                continue
            raw = raw or (official / shard["dataPath"]).read_bytes()
            mine = np.frombuffer(encode(rec, tensor_for(rec, W, cache, variant)), np.uint8)
            theirs = np.frombuffer(raw[rec["byteOffset"]:rec["byteOffset"] + rec["nbytes"]], np.uint8)
            eq = int((mine == theirs).sum())
            same, total = same + eq, total + len(theirs)
            if eq < len(theirs):
                worst.append((len(theirs) - eq, rec["name"]))
    return same / total, sorted(worst, reverse=True)[:4]


def verify(hf_id: str, base: str, work: Path, search: bool = False):
    """The original base weights through this converter must give WebLLM's official bytes."""
    import itertools
    official = fetch_base(base, work / "official", with_shards=True)
    W = load_weights(hf_id)
    tc = json.loads((official / next(f for f in ("tensor-cache.json", "ndarray-cache.json") if (official / f).exists())).read_text())
    all_names = [r["name"] for s in tc["records"] for r in s["records"]]
    print(f"{len(all_names)} tensors in {len(tc['records'])} shards")
    sample = {n for n in all_names if n.startswith(("model.embed_tokens", "model.layers.0.", "model.layers.21."))}
    results = []
    grid = [VARIANT] if not search else [{"scale": a, "x": b, "round": c} for a, b, c in itertools.product(
        ("div16", "mul16", "mul32"), ("f16", "f32"), ("after_shift", "half_even_after_shift", "before_shift"))]
    for v in grid:
        share, worst = compare(tc, official, W, v, sample)
        results.append((share, v))
        print(f"{share:.6%}  {v}  {worst[:2]}")
    share, v = max(results, key=lambda r: r[0])
    full, worst = compare(tc, official, W, v)
    print(f"best on all {len(all_names)} tensors: {v}: {full:.6%} of bytes identical; most different: {worst}")
    return full, v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", help="the trained model folder (train.py's merged/)")
    ap.add_argument("--base", required=True, help="WebLLM's model id of the base, e.g. Qwen2.5-1.5B-Instruct-q4f16_1-MLC")
    ap.add_argument("--out")
    ap.add_argument("--verify", help="a Hugging Face id of the original base model: compare with WebLLM's official weights")
    ap.add_argument("--work", default="/tmp/webllm-export")
    ap.add_argument("--min-identical", type=float, default=0.999)
    ap.add_argument("--search", action="store_true", help="with --verify: try every way of doing MLC's arithmetic")
    a = ap.parse_args()
    work = Path(a.work)
    if a.verify:
        share, variant = verify(a.verify, a.base, work, a.search)
        sys.exit(0 if share >= a.min_identical else 1)
    base_dir = fetch_base(a.base, work / "base")
    W = load_weights(a.model)
    tc = write(W, base_dir, Path(a.out))
    print(f"wrote {sum(len(s['records']) for s in tc['records'])} tensors in {len(tc['records'])} shards to {a.out}")


if __name__ == "__main__":
    main()
