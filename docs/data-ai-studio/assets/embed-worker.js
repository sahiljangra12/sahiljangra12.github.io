/* Data AI Studio: meaning search on the device. A small sentence-embedding model (all-MiniLM-L6-v2, 23 MB, quantized
   ONNX) run by ONNX Runtime's WebAssembly build, all from ../vendor/embed, turns sentences into vectors, so a question
   finds the passage that means the same thing even when it shares no words with it. The tokenizer (BERT's WordPiece,
   lower-cased) is written here from the model's tokenizer.json; tools/data-ai-studio/check_tokenizer.mjs checks it.
   Nothing is fetched from anywhere but this site.
   In: { id, texts: [...] }.  Out: { id, ok, dim, vectors: Float32Array (n × dim, each of length 1) }. */
import * as ort from "../vendor/embed/ort.wasm.min.mjs";
const BASE = new URL("../vendor/embed/", import.meta.url).href, MODEL = BASE + "models/Xenova/all-MiniLM-L6-v2/";
ort.env.wasm.wasmPaths = BASE; ort.env.wasm.numThreads = 1;
const DIM = 384, MAXLEN = 256;

/* ---------- BERT tokenizer: clean, lower-case, strip accents, split on spaces and punctuation, then WordPiece ---------- */
const isPunct = ch => { const c = ch.codePointAt(0); return (c >= 33 && c <= 47) || (c >= 58 && c <= 64) || (c >= 91 && c <= 96) || (c >= 123 && c <= 126) || /\p{P}/u.test(ch); };
const isCJK = c => (c >= 0x4E00 && c <= 0x9FFF) || (c >= 0x3400 && c <= 0x4DBF) || (c >= 0x20000 && c <= 0x2A6DF) || (c >= 0x2A700 && c <= 0x2B73F) || (c >= 0x2B740 && c <= 0x2B81F) || (c >= 0x2B820 && c <= 0x2CEAF) || (c >= 0xF900 && c <= 0xFAFF) || (c >= 0x2F800 && c <= 0x2FA1F);
function basic(text) {
  let out = "";
  for (const ch of text) {
    const c = ch.codePointAt(0);
    if (c === 0 || c === 0xFFFD || (/\p{Cc}|\p{Cf}/u.test(ch) && !/[\t\n\r]/.test(ch))) continue;       // control characters are dropped
    if (/\s/u.test(ch)) out += " "; else if (isCJK(c)) out += ` ${ch} `; else out += ch;
  }
  out = out.toLowerCase().normalize("NFD").replace(/\p{Mn}/gu, "");
  const words = [];
  for (const w of out.split(/\s+/)) { if (!w) continue; let cur = ""; for (const ch of w) { if (isPunct(ch)) { if (cur) words.push(cur); words.push(ch); cur = ""; } else cur += ch; } if (cur) words.push(cur); }
  return words;
}
function tokenizer(vocab) {
  const UNK = vocab.get("[UNK]"), CLS = vocab.get("[CLS]"), SEP = vocab.get("[SEP]");
  return text => {
    const ids = [CLS];
    for (const w of basic(text)) {
      const chars = [...w]; if (chars.length > 100) { ids.push(UNK); continue; }
      const piece = []; let start = 0, bad = false;
      while (start < chars.length) {
        let end = chars.length, hit = null;
        while (start < end) { const sub = (start ? "##" : "") + chars.slice(start, end).join(""); if (vocab.has(sub)) { hit = vocab.get(sub); break; } end--; }
        if (hit === null) { bad = true; break; }
        piece.push(hit); start = end;
      }
      if (bad) ids.push(UNK); else ids.push(...piece);
      if (ids.length >= MAXLEN - 1) break;
    }
    ids.length = Math.min(ids.length, MAXLEN - 1); ids.push(SEP);
    return ids;
  };
}
let model = null;
const load = () => model || (model = (async () => {
  const tk = await (await fetch(MODEL + "tokenizer.json")).json(), vocab = new Map(Object.entries(tk.model.vocab));
  const session = await ort.InferenceSession.create(MODEL + "onnx/model_quantized.onnx", { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
  return { tok: tokenizer(vocab), session };
})().catch(e => { model = null; throw e; }));
/* mean of the token vectors (padding left out), scaled to length 1 */
async function embed({ tok, session }, texts) {
  const ids = texts.map(tok), n = ids.length, L = Math.max(...ids.map(a => a.length));
  const input = new BigInt64Array(n * L), mask = new BigInt64Array(n * L), type = new BigInt64Array(n * L);
  ids.forEach((a, i) => a.forEach((v, t) => { input[i * L + t] = BigInt(v); mask[i * L + t] = 1n; }));
  const feeds = { input_ids: new ort.Tensor("int64", input, [n, L]), attention_mask: new ort.Tensor("int64", mask, [n, L]) };
  if (session.inputNames.includes("token_type_ids")) feeds.token_type_ids = new ort.Tensor("int64", type, [n, L]);
  const out = await session.run(feeds), h = out.last_hidden_state || out[session.outputNames[0]], res = new Float32Array(n * DIM);
  for (let i = 0; i < n; i++) {
    const len = ids[i].length;
    for (let t = 0; t < len; t++) { const o = (i * L + t) * DIM; for (let j = 0; j < DIM; j++) res[i * DIM + j] += h.data[o + j]; }
    let norm = 0; for (let j = 0; j < DIM; j++) { res[i * DIM + j] /= len; norm += res[i * DIM + j] ** 2; }
    norm = Math.sqrt(norm) || 1; for (let j = 0; j < DIM; j++) res[i * DIM + j] /= norm;
  }
  return res;
}
onmessage = async e => {
  const m = e.data;
  try {
    const mdl = await load();
    if (m.op === "warm") return postMessage({ id: m.id, ok: true });
    if (m.op === "ids") return postMessage({ id: m.id, ok: true, ids: m.texts.map(mdl.tok) });      // for the tokenizer check
    const out = new Float32Array(m.texts.length * DIM);
    for (let i = 0; i < m.texts.length; i += 16) {                       // in small batches, so a long document reports progress
      out.set(await embed(mdl, m.texts.slice(i, i + 16).map(s => String(s).slice(0, 1200))), i * DIM);
      if (m.texts.length > 32) postMessage({ id: m.id, progress: Math.min(1, (i + 16) / m.texts.length) });
    }
    postMessage({ id: m.id, ok: true, dim: DIM, vectors: out }, [out.buffer]);
  } catch (err) { postMessage({ id: m.id, ok: false, error: String((err && err.message) || err).slice(0, 300) }); }
};
