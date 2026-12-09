/* A stand-in for the Data AI service, for the browser checks: it speaks the service's "file" mode (the same answer shape as
   https://open-data-ai.netlify.app/api/data-ai) with scripted replies, so the tests need no key and spend nothing.
   GET /api/data-ai: the service's status. POST: one model turn. GET /__log: what was sent. Port 8767. */
import http from "node:http";
const log = [];
const reply = (res, code, o) => { res.writeHead(code, { "content-type": "application/json", "access-control-allow-origin": "*", "access-control-allow-headers": "content-type" }); res.end(JSON.stringify(o)); };
http.createServer((req, res) => {
  if (req.method === "OPTIONS") return reply(res, 204, {});
  if (req.url === "/__log") return reply(res, 200, log);
  if (req.method === "GET") return reply(res, 200, { ok: true, ai: true, file_chat: true, stream: true });
  let body = ""; req.on("data", d => (body += d)); req.on("end", () => {
    const j = JSON.parse(body || "{}"), msgs = j.messages || [], first = ([...msgs].reverse().find(m => typeof m.content === "string" && m.role === "user") || { content: "" }).content.toLowerCase();
    const results = msgs.filter(m => Array.isArray(m.content)).flatMap(m => m.content).filter(b => b.type === "tool_result");
    log.push({ mode: j.mode, file: j.file ? { name: j.file.name, kind: j.file.kind, brief: (j.file.brief || "").length } : null, question: first });
    if (j.mode !== "file" || !j.file || !j.file.brief) return reply(res, 400, { ok: false, reason: "bad", message: "The file brief is missing." });
    const send = (content, stop) => reply(res, 200, { ok: true, content, stop_reason: stop, usage: { usd: 0.0003 } });
    const use = (name, input) => ({ type: "tool_use", id: "toolu_" + Math.random().toString(36).slice(2, 8), name, input });
    if (first.includes("boom")) return reply(res, 502, { ok: false, reason: "error", message: "The AI service did not answer" });
    if (results.length) {
      const all = results.map(r => JSON.parse(r.content)), last = all[all.length - 1], test = all.find(r => r.pearson_r !== undefined);
      if (last.error) return send([{ type: "text", text: "That did not work: " + last.error }], "end_turn");
      if (last.groups) { const g = last.groups; return send([{ type: "text", text: `The average ${last.measure} is highest in **${g[0].group}** (**${g[0].value}**) and lowest in ${g[g.length - 1].group} (${g[g.length - 1].value}).\n\n>> Is sales related to units? | Top 3 rows by sales` }], "end_turn"); }
      if (test) return send([{ type: "text", text: `Yes: the correlation is **${test.pearson_r}** (p ${test.pearson_p}) over ${test.rows_used} rows.` }], "end_turn");
      if (last.passages) { const h = last.passages[0]; return send([{ type: "text", text: h ? `The report says the pilot cut water use (p. ${h.page}).\n\n>> What were the costs? | Summarise the report` : "The document does not say." }], "end_turn"); }
      return send([{ type: "text", text: "I read it." }], "end_turn");
    }
    if (first.includes("python code")) return send([{ type: "text", text: "## Mean by group\n\nUse **pandas**:\n\n```python\nimport pandas as pd\n# read the file\ndf = pd.read_csv(\"shops.csv\")\nprint(df.groupby(\"region\")[\"sales\"].mean())\n```\n\n1. Read the file\n2. Group and average\n\nThe mean is $\\bar{x} = \\frac{1}{n}\\sum x_i$, the total divided by the count." }], "end_turn");
    if (first.includes("by region")) return send([use("aggregate", { stat: "mean", measure: "sales", group_by: "region" })], "tool_use");
    if (first.includes("related")) return send([use("run_test", { test: "relationship", y: "sales", x: "units" }), use("show_chart", { kind: "scatter", y: "sales", x: "units" })], "tool_use");
    if (first.includes("nosuch")) return send([use("aggregate", { stat: "mean", measure: "nosuchcolumn" })], "tool_use");
    if (first.includes("water")) return send([use("search_document", { query: "water use pilot" })], "tool_use");
    return send([{ type: "text", text: "A general answer about the file." }], "end_turn");
  });
}).listen(8767, () => console.log("stand-in Data AI service on 8767"));
