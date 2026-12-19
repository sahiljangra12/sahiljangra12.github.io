/* Sahil Lab Data AI: the studio's own model.

   An open Qwen2.5 model that Sahil Lab fine-tunes to do this studio's job (tools/sahil-lab-data-ai/ in the repository).
   Every training run ends with an exam on tables and wordings it never saw. model/scorecard.json records the results:
   which kinds of question ("skills") it passed well enough to be trusted with, and where its weights are published on
   Hugging Face. This file reads that scorecard and

   - adds each published version to the on-device models (brain-local.js), with the address of its weights and WebLLM's
     ready-built program for its base model, so it downloads and runs like the others: once, in this browser, private;
   - says which skill a question asks for, so that in Data AI mode a question the model has graduated in is answered on
     the device, and everything else (and anything it cannot answer with checked figures) still goes to the hosted AI.

   Sets OWN. Needs brain-local.js (LOCAL). */
const OWN = (() => {
  const S = { card: null, loading: null, installed: false };

  function card() {
    if (S.card) return Promise.resolve(S.card);
    if (!S.loading) S.loading = fetch("model/scorecard.json", { cache: "no-cache" }).then(r => (r.ok ? r.json() : null)).catch(() => null)
      .then(c => (S.card = c && Array.isArray(c.models) ? c : { models: [] }));
    return S.loading;
  }
  const usable = m => !!(m && m.published && m.model_url && m.model_id && m.webllm_base && Array.isArray(m.graduated) && m.graduated.length);
  const here = m => !(typeof LOCAL !== "undefined" && LOCAL.S && LOCAL.S.mode === "cpu" && !m.gguf_url);   // no WebGPU: only versions with a GGUF copy
  const models = () => ((S.card && S.card.models) || []).filter(m => usable(m) && here(m));

  /* the on-device entry: WebLLM's program for the base model, with Sahil Lab's weights */
  function entry(m) {
    const pct = x => (typeof x === "number" ? Math.round(x * 100) + "%" : "–");
    return {
      id: m.model_id, key: m.key, name: m.label, own: true, licence: m.licence || "Apache 2.0", size: m.download || "", memory: m.memory || "", version: m.version, trained: m.trained || "",
      ...(m.gguf_url ? { gguf: m.gguf_url, ggufSize: m.gguf_download || m.download || "", ggufMemory: String(m.memory || "").replace(/ of graphics memory/, " of memory") } : {}),
      graduated: m.graduated, skills: m.skills || {}, exam: m.exam || {},
      note: `Sahil Lab's own model. Passed ${pct(m.exam && m.exam.accuracy)} of its exam; trusted with ${m.graduated.length} of ${Object.keys(m.skills || {}).length} kinds of question.`,
      appConfig: lib => {
        const base = lib.prebuiltAppConfig.model_list.find(x => x.model_id === m.webllm_base);
        if (!base) throw new Error(`WebLLM has no ready-built program for ${m.webllm_base}.`);
        return { ...lib.prebuiltAppConfig, model_list: [{ model: m.model_url, model_id: m.model_id, model_lib: base.model_lib, vram_required_MB: base.vram_required_MB, low_resource_required: base.low_resource_required, overrides: { context_window_size: 4096 } }] };
      }
    };
  }
  /* put the published versions first in the list of on-device models (the bigger one first: it scored higher) */
  async function install(L) {
    await card();
    if (!L || S.installed) return models().length;
    const how = L.mode ? await L.mode() : "gpu";                         // without WebGPU, only versions that have a GGUF copy can run here
    const list = models().map(entry).filter(e => how !== "cpu" || e.gguf).map(e => (how === "cpu" && L.cpuView ? L.cpuView(e) : e)).sort((a, b) => (b.exam.accuracy || 0) - (a.exam.accuracy || 0));
    for (const e of list.reverse()) if (!L.MODELS.some(x => x.id === e.id)) L.MODELS.unshift(e);
    S.installed = true; return list.length;
  }
  const isOwn = id => models().some(m => m.model_id === id);
  const about = id => models().find(m => m.model_id === id) || null;

  /* ---------- which kind of question this is: the skills of the exam (make_data.py) ---------- */
  const R = {
    no_python: /\b(clean|tidy|remove|drop|delete|fill|replace|rename|merge|join|pivot|reshape|regress|model|predict|forecast|cluster|outlier|unusual|anomal|python|code|percent(age)? change|growth|rolling|cumulative|per cent|ratio|explain|why|summari[sz]e|full analysis|describe the|what does this|missing values?|duplicate)\b/i,
    chart: /\b(chart|plot|plotted|graph|histogram|scatter|visuali[sz]e|draw|bar graph|line graph|distribution of|spread of)\b|\bhow is .{1,40} (spread|distributed)\b/i,
    relationship: /\b(related|relationship|correlat\w*|link(ed)? between|any link|associat\w*|move(s)? with|affect(s|ed)?|depend(s)? on)\b/i,
    compare_groups: /\b(differ(s|ent|ence)?|significan\w*|statistically|t-?test|anova|test whether|really different|with a test)\b/i,
    trend: /\b(trend|over time|over the years|through time|rising|falling|going up|going down|increas\w*|decreas\w*|changed? over)\b/i,
    two_step: /\b(compare|compares|versus|vs\.?|against|far above|higher than|lower than|than the)\b.{0,100}\b(everyone|all rows|overall average|overall mean)\b|\b(everyone|all rows)\b.{0,40}\b(versus|vs\.?|compare)\b/i,
    top_rows: /\b(top|bottom|first|last)\s+\d+\b|\b\d+\s+(rows|entries|records|values)\b|\brows with the (highest|lowest|largest|smallest)\b|\blist the \d+\b/i,
    count: /\b(how many|count|number of (rows|records|entries|observations)|how big|appears most often|rows are split|split across|records per)\b/i,
    group_stat: /\b(by|per|for each|each|across|which)\b/i,
    stat: /\b(total|sum|average|mean|median|middle value|lowest|smallest|minimum|highest|largest|maximum|biggest|overall)\b/i
  };
  function skillOf(q) {
    const s = String(q || "").trim(); if (!s || s.length > 220 || R.no_python.test(s)) return null;      // long or open-ended: the hosted AI
    if (R.chart.test(s)) return "chart";
    if (R.two_step.test(s) && R.stat.test(s)) return "two_step";
    if (R.relationship.test(s) && !R.compare_groups.test(s)) return "relationship";
    if (R.compare_groups.test(s)) return "compare_groups";
    if (R.trend.test(s)) return "trend";
    if (R.top_rows.test(s)) return "top_rows";
    if (R.count.test(s)) return "count";
    if (R.stat.test(s)) return R.group_stat.test(s.replace(/\bacross all rows\b/i, "")) ? "group_stat" : "stat";
    return null;
  }
  /* the skill, when the loaded model has graduated in it; otherwise null */
  function covers(modelId, q) { const m = about(modelId), k = skillOf(q); return m && k && m.graduated.includes(k) ? k : null; }

  card();
  return { S, card, install, isOwn, about, skillOf, covers, models };
})();
if (typeof LOCAL !== "undefined") OWN.install(LOCAL).then(n => { if (n && typeof window !== "undefined") window.dispatchEvent(new CustomEvent("own-model-ready")); });
