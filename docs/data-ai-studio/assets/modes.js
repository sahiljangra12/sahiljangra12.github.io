/* Who the person is working as. The mode changes the depth and wording of an answer, never the numbers:
   the numbers are computed from the file on the device either way. Kept in this browser. Needs core.js ($, $$). */
(() => {
  const KEY = "studio-mode";
  const MODES = [
    { id: "student", name: "Student", line: "Every step explained in plain words, with practice.",
      icon: "M3 9l9-4.5L21 9l-9 4.5zM7 11.5v4.5c1.5 1.4 3.2 2 5 2s3.5-.6 5-2v-4.5",
      note: "The reader is a student. Explain every step in plain words. Write each formula in LaTeX and also say it in words. Offer one practice question at the end." },
    { id: "researcher", name: "Researcher", line: "Effect sizes, intervals, checks and a paper-style report.",
      icon: "M9.5 3.5h5M10.5 3.5v6L5 19a1.5 1.5 0 0 0 1.3 2.2h11.4A1.5 1.5 0 0 0 19 19l-5.5-9.5v-6M8 15h8",
      note: "The reader is a researcher. Report effect sizes and 95% confidence intervals where the computed results give them, state the assumption and robustness checks, say plainly when a result is not causal and name a better design." },
    { id: "professional", name: "Professional", line: "Fast, exact numbers, quality flags, SQL and notebooks.",
      icon: "M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 5l-3 14",
      note: "The reader is a data professional. Be brief and exact, flag data-quality problems, and mention the SQL or code route when it helps." },
    { id: "business", name: "Department", line: "For a team or department: plain answer first, KPIs, a forecast and next steps.",
      icon: "M4 20h16M7 17v-5M12 17V7M17 17v-8",
      note: "The reader runs a small business or department. Give the plain answer first, in money and KPI terms, then what to do next. No jargon." }
  ];
  let cur = null; try { cur = localStorage.getItem(KEY); } catch (e) { /* not kept */ }
  const chosen = () => MODES.find(m => m.id === cur) || null, shown = () => chosen() || MODES[2];
  const cards = $("#mode-cards"), chips = $$(".modechip");
  MODES.forEach(m => {
    const b = document.createElement("button"); b.type = "button"; b.className = "modecard"; b.setAttribute("role", "radio"); b.dataset.mode = m.id;
    b.innerHTML = `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="${m.icon}" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg><b></b><small></small>`;
    $("b", b).textContent = m.name; $("small", b).textContent = m.line; b.onclick = () => set(m.id); cards.append(b);
  });
  function paint() {
    const m = shown();
    document.documentElement.dataset.mode = m.id; document.documentElement.toggleAttribute("data-mode-set", !!chosen());
    $$(".modecard", cards).forEach(b => b.setAttribute("aria-checked", String(!!chosen() && b.dataset.mode === m.id)));
    chips.forEach(c => { $("span", c).textContent = m.name; c.title = "Working as " + m.name + ". Click to switch."; c.setAttribute("aria-label", "Mode: " + m.name + ". Switch mode"); });
  }
  function set(id) { cur = id; try { localStorage.setItem(KEY, id); } catch (e) { /* not kept */ } paint(); }
  chips.forEach(c => { c.onclick = () => set(MODES[(MODES.indexOf(shown()) + 1) % MODES.length].id); });
  paint();
  // id() and note() are empty until the person has picked a mode, so nothing extra is sent before then
  window.StudioMode = { id: () => chosen()?.id || null, name: () => shown().name, set,
    note: () => chosen() ? chosen().note + " Use only figures from the computed results." : "" };
})();
