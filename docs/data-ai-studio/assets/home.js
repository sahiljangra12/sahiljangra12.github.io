/* The home screen: the moving dotted waves behind the logo (decorative), and the example
   questions. Needs core.js ($, $$, svgEl). */
(() => {
  /* ---- the waves: 18 dotted lines that roll slowly; still when hidden, off screen, or when motion is not wanted ---- */
  const field = $(".studio-signature svg"), N = 18, paths = [];
  for (let i = 0; i < N; i++) { const t = i / (N - 1); paths.push(field.appendChild(svgEl("path", { "stroke-dasharray": "0.1 5", "stroke-width": 1.65, opacity: 0.15 + 0.55 * (1 - t) }))); }
  const f = v => v.toFixed(1);
  function draw(time) {
    for (let i = 0; i < N; i++) {
      const t = i / (N - 1), a = time * 0.55 + t * 1.6, w = (k, amp) => amp * Math.sin(a + k);       // each line a little behind the one above
      paths[i].setAttribute("d", `M0 ${f(31 + 53 * t + w(0, 7))} C85 ${f(124 - 92 * t + w(0.9, 11))} 148 ${f(-54 + 143 * t + w(1.7, 11))} 236 ${f(43 + 29 * t + w(2.5, 8))}` +
        ` S329 ${f(80 - 84 * t + w(3.3, 10))} 380 ${f(54 + w(4.0, 5))} S475 ${f(132 - 97 * t + w(4.8, 10))} 550 ${f(51 - 32 * t + w(5.6, 8))}` +
        ` S678 ${f(24 + 108 * t + w(6.4, 11))} 760 ${f(54 - 36 * t + w(7.2, 7))}`);
      paths[i].setAttribute("stroke-dashoffset", f(-time * 4.2 * (0.6 + 0.4 * (1 - t))));             // the dots drift along the line too
    }
  }
  draw(0);
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  let raf = 0, seen = true, t0 = performance.now(), last = 0;
  const visible = () => seen && !document.hidden && field.getClientRects().length > 0 && !calm.matches;
  function tick(now) { raf = 0; if (!visible()) return; if (now - last > 32) { last = now; draw((now - t0) / 1000); } raf = requestAnimationFrame(tick); }
  const wake = () => { if (!raf && visible()) raf = requestAnimationFrame(tick); };
  if ("IntersectionObserver" in window) new IntersectionObserver(es => { seen = es[0].isIntersecting; wake(); }).observe(field);
  document.addEventListener("visibilitychange", wake); calm.addEventListener?.("change", wake);
  new MutationObserver(wake).observe($(".studio") || document.body, { attributes: true, attributeFilter: ["class"] });   // back from a file to the home screen
  wake();

  const sample = $("#try-sample") || document.createElement("button"), examples = $("#examples") || document.createElement("button");      // neither is on the page now: the home shows one line and three questions
  examples.onclick = () => {
    $("#quick-ask").hidden = !$("#quick-ask").hidden;
    examples.setAttribute("aria-expanded", String(!$("#quick-ask").hidden));
  };
  // Use the same local reader and save/restore path as an uploaded CSV.
  sample.onclick = async () => {
    if ($("#status").classList.contains("blocked")) status("");
    sample.disabled = true;
    try {
      const response = await fetch("data/sample-shop-sales.csv");
      if (!response.ok) throw Error();
      const file = new File([await response.blob()], "Sample shop sales.csv", {type:"text/csv"});
      if (!$(".studio").classList.contains("has-file") && $("#status").hidden) await open(file);
    } catch {
      if (!$(".studio").classList.contains("has-file")) status("Sample unavailable. Check your connection or open a file.", true);
    } finally { sample.disabled = false; }
  };
  /* ---- example questions: asked as if typed ---- */
  $$("#quick .askchip").forEach(b => { b.onclick = () => { const q = $("#fc-q"); q.value = b.textContent; $("#fc-form").requestSubmit(); }; });
})();
