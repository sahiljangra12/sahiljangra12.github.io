"""A tiny Qwen2-shaped language model with random weights, as a GGUF file, for the browser checks of the CPU path (wllama).

It has the layout, tokenizer kind and chat template of Sahil Lab Data AI (Qwen2.5), at a size that loads in a second, so the
checks exercise the real wllama engine (download, cache, load, streaming, stop) without a download from Hugging Face. Its
answers are nonsense by design: the studio must catch them with its figure check and answer from the file instead.
Needs: pip install gguf numpy.   Use: python3 make_tiny_gguf.py OUT.gguf"""
import sys
import numpy as np
import gguf

def bytes_to_unicode():                                   # GPT-2 / Qwen byte-level alphabet
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]; n = 0
    for b in range(256):
        if b not in bs: bs.append(b); cs.append(256 + n); n += 1
    return [chr(c) for _, c in sorted(zip(bs, cs))]

QWEN_TEMPLATE = ("{% for message in messages %}{{'<|im_start|>' + message['role'] + '\\n' + message['content'] + '<|im_end|>' + '\\n'}}"
                 "{% endfor %}{% if add_generation_prompt %}{{ '<|im_start|>assistant\\n' }}{% endif %}")

def main(out):
    rng = np.random.default_rng(7)
    tokens = bytes_to_unicode() + ["<|endoftext|>", "<|im_start|>", "<|im_end|>"]
    types = [gguf.TokenType.NORMAL] * 256 + [gguf.TokenType.CONTROL] * 3
    pad = 288 - len(tokens)                                # a vocabulary size divisible by 32
    tokens += [f"[PAD{i}]" for i in range(pad)]; types += [gguf.TokenType.UNUSED] * pad
    V, E, L, H, KV, FF = len(tokens), 64, 2, 4, 2, 128
    w = gguf.GGUFWriter(out, "qwen2")
    w.add_name("Tiny test model"); w.add_context_length(2048); w.add_embedding_length(E); w.add_block_count(L)
    w.add_feed_forward_length(FF); w.add_head_count(H); w.add_head_count_kv(KV); w.add_rope_freq_base(1000000.0)
    w.add_layer_norm_rms_eps(1e-6); w.add_file_type(gguf.LlamaFileType.ALL_F32)
    w.add_tokenizer_model("gpt2"); w.add_tokenizer_pre("qwen2"); w.add_token_list(tokens); w.add_token_types(types)
    w.add_token_merges(["Ġ t", "Ġ a", "h e", "i n"]); w.add_bos_token_id(256); w.add_eos_token_id(258); w.add_pad_token_id(256)
    w.add_add_bos_token(False); w.add_chat_template(QWEN_TEMPLATE)
    r = lambda *s: (rng.standard_normal(s) * 0.05).astype(np.float32)
    hd = E // H
    w.add_tensor("token_embd.weight", r(V, E)); w.add_tensor("output_norm.weight", np.ones(E, np.float32))
    w.add_tensor("output.weight", r(V, E))
    bias = np.zeros(V, np.float32); bias[256:] = -100.0   # never the special or padding tokens: it talks until stopped
    w.add_tensor("output.bias", bias)
    for i in range(L):
        p = f"blk.{i}."
        w.add_tensor(p + "attn_norm.weight", np.ones(E, np.float32))
        w.add_tensor(p + "attn_q.weight", r(E, E)); w.add_tensor(p + "attn_q.bias", np.zeros(E, np.float32))
        w.add_tensor(p + "attn_k.weight", r(KV * hd, E)); w.add_tensor(p + "attn_k.bias", np.zeros(KV * hd, np.float32))
        w.add_tensor(p + "attn_v.weight", r(KV * hd, E)); w.add_tensor(p + "attn_v.bias", np.zeros(KV * hd, np.float32))
        w.add_tensor(p + "attn_output.weight", r(E, E))
        w.add_tensor(p + "ffn_norm.weight", np.ones(E, np.float32))
        w.add_tensor(p + "ffn_gate.weight", r(FF, E)); w.add_tensor(p + "ffn_up.weight", r(FF, E)); w.add_tensor(p + "ffn_down.weight", r(E, FF))
    w.write_header_to_file(); w.write_kv_data_to_file(); w.write_tensors_to_file(); w.close()

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tiny.gguf")
