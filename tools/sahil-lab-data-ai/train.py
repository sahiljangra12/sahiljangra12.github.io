"""Fine-tune an open Qwen2.5 model into Sahil Lab Data AI.

LoRA (small trainable adapters on every linear layer) for the 1.5B model, QLoRA (the same, on a 4-bit copy of the base)
for the 7B model, so both fit a free 16 GB GPU (Kaggle's T4). The loss counts only the model's own turns, its CALL
lines and its answers, never the prompt or the tool results it reads. At the end the adapters are merged into the base
and the whole model is saved, ready for evaluate.py and export_webllm.py.

    python train.py --model 1.5b --data data --out runs/1.5b
    python train.py --model tiny --data data --out /tmp/tiny     # a few steps on a tiny random model, for testing
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent


def load_config(key):
    cfg = json.loads((HERE / "config.json").read_text())
    if key == "tiny":                                     # for checking the script on a CPU; not a real model
        return cfg, {"key": "tiny", "label": "tiny test", "base": "tiny", "method": "lora", "train_examples": 24, "epochs": 1,
                     "learning_rate": 1e-3, "batch_size": 2, "grad_accum": 1, "max_len": 16000, "lora_r": 4, "eval_limit": 12}
    return cfg, next(m for m in cfg["models"] if m["key"] == key)


def tiny_model_and_tokenizer():
    """A two-layer Qwen2 with random weights and the real Qwen2.5 tokenizer, when it can be fetched (else a stand-in)."""
    from transformers import AutoTokenizer, Qwen2Config, Qwen2ForCausalLM
    try:
        tok = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-0.5B-Instruct")
    except Exception:
        tok = tiny_tokenizer()
    conf = Qwen2Config(vocab_size=len(tok), hidden_size=64, intermediate_size=128, num_hidden_layers=2, num_attention_heads=4,
                       num_key_value_heads=2, max_position_embeddings=8192, tie_word_embeddings=True)
    torch.manual_seed(0)
    return Qwen2ForCausalLM(conf), tok


def tiny_tokenizer():
    """A byte-level tokenizer with Qwen's chat template, used only when the real one cannot be downloaded."""
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers
    from transformers import PreTrainedTokenizerFast
    alphabet = pre_tokenizers.ByteLevel.alphabet()
    t = Tokenizer(models.BPE(vocab={ch: i for i, ch in enumerate(sorted(alphabet))}, merges=[]))
    t.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    t.decoder = decoders.ByteLevel()
    tok = PreTrainedTokenizerFast(tokenizer_object=t)
    tok.add_special_tokens({"eos_token": "<|im_end|>", "pad_token": "<|endoftext|>", "additional_special_tokens": ["<|im_start|>"]})
    tok.chat_template = ("{% for m in messages %}<|im_start|>{{ m['role'] }}\n{{ m['content'] }}<|im_end|>\n{% endfor %}"
                         "{% if add_generation_prompt %}<|im_start|>assistant\n{% endif %}")
    return tok


def load_base(m, for_training=True):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if m["base"] == "tiny":
        return tiny_model_and_tokenizer()
    tok = AutoTokenizer.from_pretrained(m["base"])
    cuda = torch.cuda.is_available()
    dtype = torch.bfloat16 if cuda and torch.cuda.is_bf16_supported() else torch.float16 if cuda else torch.float32
    kw = {"dtype": dtype}
    if m["method"] == "qlora" and for_training:
        from transformers import BitsAndBytesConfig
        kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype, bnb_4bit_use_double_quant=True)
        kw["device_map"] = {"": 0}
    elif cuda:
        kw["device_map"] = {"": 0}
    model = AutoModelForCausalLM.from_pretrained(m["base"], **kw)
    return model, tok


def chat_ids(tok, msgs, gen=False):
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=gen)
    return tok(text, add_special_tokens=False)["input_ids"]


def encode(ex, tok, max_len):
    """Token ids for a whole conversation, with labels only on the assistant's turns."""
    msgs = ex["messages"]
    ids = chat_ids(tok, msgs)
    labels = [-100] * len(ids)
    for i, m in enumerate(msgs):
        if m["role"] != "assistant":
            continue
        start = len(chat_ids(tok, msgs[:i], gen=True))
        end = len(chat_ids(tok, msgs[:i + 1]))
        if ids[:end] != chat_ids(tok, msgs[:i + 1]):
            raise ValueError("The chat template does not render conversations prefix by prefix.")
        # the turn's own words and its end-of-turn token; the newline after <|im_end|> is not the model's to write
        stop = end
        while stop > start and tok.decode(ids[stop - 1:stop]).strip() == "":
            stop -= 1
        labels[start:stop] = ids[start:stop]
    if len(ids) > max_len:
        return None
    return {"input_ids": ids, "labels": labels}


def batches(rows, size, pad_id):
    for k in range(0, len(rows), size):
        part = rows[k:k + size]
        n = max(len(r["input_ids"]) for r in part)
        ids = torch.full((len(part), n), pad_id, dtype=torch.long)
        lab = torch.full((len(part), n), -100, dtype=torch.long)
        att = torch.zeros((len(part), n), dtype=torch.long)
        for j, r in enumerate(part):
            L = len(r["input_ids"])
            ids[j, :L] = torch.tensor(r["input_ids"])
            lab[j, :L] = torch.tensor(r["labels"])
            att[j, :L] = 1
        yield ids, lab, att


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="1.5b")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="runs/model")
    ap.add_argument("--max-steps", type=int, default=0, help="stop early (testing)")
    ap.add_argument("--resume-adapter", default="", help="an adapter from an earlier run: keep training it instead of starting new")
    ap.add_argument("--max-minutes", type=float, default=0, help="stop training after this long, and save what it learned")
    a = ap.parse_args()
    cfg, m = load_config(a.model)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

    model, tok = load_base(m)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    if m["method"] == "qlora":
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    elif torch.cuda.is_available():
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    lora = LoraConfig(r=m["lora_r"], lora_alpha=m["lora_r"] * 2, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
    if a.resume_adapter and (Path(a.resume_adapter) / "adapter_config.json").exists():
        from peft import PeftModel                       # a big model learns over several runs: each one carries on from the last
        model = PeftModel.from_pretrained(model, a.resume_adapter, is_trainable=True)
        print(f"carrying on from the adapter in {a.resume_adapter}")
    else:
        model = get_peft_model(model, lora)
    for prm in model.parameters():                       # the adapters train in 32-bit: fp16 gradients cannot be unscaled
        if prm.requires_grad:
            prm.data = prm.data.float()
    model.print_trainable_parameters()

    def read(split, limit):
        rows = [json.loads(l) for l in open(Path(a.data) / f"{split}.jsonl")]
        random.Random(1).shuffle(rows)
        # Replace examples that exceed the context window with fresh examples
        # from this split. Never borrow from the validation or exam sets.
        enc = []
        for row in rows:
            if len(enc) >= limit:
                break
            example = encode(row, tok, m["max_len"])
            if example:
                enc.append(example)
        if not enc:
            raise ValueError(f"No usable {split} examples within this model's context window")
        return enc
    train = read("train", m["train_examples"])
    val = read("val", 120 if m["key"] != "tiny" else 6)
    print(f"{len(train)} training conversations, {len(val)} for validation; "
          f"{sum(sum(1 for x in r['labels'] if x != -100) for r in train):,} trained tokens of {sum(len(r['input_ids']) for r in train):,}")

    dev = next(model.parameters()).device
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=m["learning_rate"], weight_decay=0.0)
    steps_per_epoch = math.ceil(len(train) / (m["batch_size"] * m["grad_accum"]))
    total = steps_per_epoch * m["epochs"] if not a.max_steps else a.max_steps
    warm = max(1, int(total * 0.05))
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / warm) * max(0.05, 0.5 * (1 + math.cos(math.pi * min(1.0, s / total)))))
    use_amp = torch.cuda.is_available() and m["method"] != "qlora" and not torch.cuda.is_bf16_supported()
    scaler = torch.amp.GradScaler("cuda") if use_amp else None
    log, step, t0 = [], 0, time.time()

    def val_loss():
        model.eval()
        tot, n = 0.0, 0
        with torch.no_grad():
            for ids, lab, att in batches(val, max(1, m["batch_size"]), tok.pad_token_id):
                l = model(input_ids=ids.to(dev), attention_mask=att.to(dev), labels=lab.to(dev)).loss
                tot += l.item() * ids.shape[0]
                n += ids.shape[0]
        model.train()
        return tot / max(1, n)

    model.train()
    done = False
    for epoch in range(m["epochs"]):
        order = sorted(train, key=lambda r: len(r["input_ids"]) + random.random() * 200)    # similar lengths together, a little shuffled
        groups = [order[k:k + m["batch_size"]] for k in range(0, len(order), m["batch_size"])]
        random.Random(epoch).shuffle(groups)
        micro = 0
        for g in groups:
            ids, lab, att = next(batches(g, len(g), tok.pad_token_id))
            with torch.autocast("cuda", dtype=torch.float16, enabled=use_amp):
                loss = model(input_ids=ids.to(dev), attention_mask=att.to(dev), labels=lab.to(dev)).loss / m["grad_accum"]
            (scaler.scale(loss) if scaler else loss).backward()
            micro += 1
            if micro % m["grad_accum"]:
                continue
            if scaler:
                scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
            (scaler.step(opt), scaler.update()) if scaler else opt.step()
            opt.zero_grad(set_to_none=True)
            sched.step()
            step += 1
            if step % 10 == 0 or step == 1:
                rec = {"step": step, "of": total, "loss": round(loss.item() * m["grad_accum"], 4), "lr": sched.get_last_lr()[0], "minutes": round((time.time() - t0) / 60, 1)}
                print(json.dumps(rec), flush=True)
                log.append(rec)
            if step % max(1, steps_per_epoch // 3) == 0:
                v = val_loss()
                print(json.dumps({"step": step, "val_loss": round(v, 4)}), flush=True)
                log.append({"step": step, "val_loss": round(v, 4)})
            if a.max_steps and step >= a.max_steps:
                done = True
                break
            if a.max_minutes and (time.time() - t0) / 60 > a.max_minutes:
                print(f"stopping at step {step} of {total}: the time budget of {a.max_minutes:.0f} minutes is used", flush=True)
                log.append({"step": step, "stopped_for_time": True})
                done = True
                break
        if done:
            break
    final_val = val_loss()
    log.append({"step": step, "val_loss": round(final_val, 4), "final": True})
    print(f"finished: {step} steps, validation loss {final_val:.4f}, {(time.time() - t0) / 60:.1f} minutes")

    # ---- merge the adapters into the base and save the whole model
    model.save_pretrained(out / "adapter")
    if m["method"] == "qlora":                            # merge into a full-precision copy of the base, not the 4-bit one
        del model
        torch.cuda.empty_cache()
        from peft import PeftModel
        from transformers import AutoModelForCausalLM
        base = AutoModelForCausalLM.from_pretrained(m["base"], dtype=torch.float16, device_map={"": "cpu"})
        merged = PeftModel.from_pretrained(base, out / "adapter").merge_and_unload()
    else:
        merged = model.merge_and_unload()
    merged.save_pretrained(out / "merged", safe_serialization=True)
    tok.save_pretrained(out / "merged")
    (out / "train_log.json").write_text(json.dumps({"model": m, "steps": step, "planned_steps": total, "examples": min(len(train), step * m["batch_size"] * m["grad_accum"]), "val_loss": final_val,
                                                     "minutes": round((time.time() - t0) / 60, 1), "log": log}, indent=1))
    print(f"saved {out / 'merged'}")


if __name__ == "__main__":
    main()
