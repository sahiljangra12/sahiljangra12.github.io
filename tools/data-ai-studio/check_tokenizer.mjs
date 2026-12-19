// The studio's own WordPiece tokenizer (assets/embed-worker.js) must give the same token ids as Transformers.js's
// BertTokenizer for the meaning-search model. tokenizer_cases.json holds ids made with Transformers.js 4.3.2.
// Use (from the repository root): node tools/data-ai-studio/check_tokenizer.mjs
import fs from "fs";
const root = new URL("../../", import.meta.url).pathname;
const src = fs.readFileSync(root + "docs/data-ai-studio/assets/embed-worker.js", "utf8");
const tokenizer = new Function("MAXLEN", src.slice(src.indexOf("const isPunct"), src.indexOf("let model = null;")) + "; return tokenizer;")(256);
const vocab = new Map(Object.entries(JSON.parse(fs.readFileSync(root + "docs/data-ai-studio/vendor/embed/models/Xenova/all-MiniLM-L6-v2/tokenizer.json")).model.vocab));
const tok = tokenizer(vocab), cases = JSON.parse(fs.readFileSync(root + "tools/data-ai-studio/tokenizer_cases.json"));
let bad = 0;
for (const c of cases) if (JSON.stringify(tok(c.text)) !== JSON.stringify(c.ids)) { bad++; console.log("FAIL", JSON.stringify(c.text.slice(0, 60))); }
console.log(`${cases.length - bad} of ${cases.length} tokenizer cases match`); process.exit(bad ? 1 : 0);
