/* The dotted field is decorative. Only the two preview plots encode data.
   Draw them locally, leaving the full CSVs unloaded until a sample is opened. */
(() => {
  const field = $(".studio-signature svg");
  for (let i = 0; i < 18; i++) {
    const t = i / 17;
    const d = `M0 ${31 + 53*t} C85 ${124 - 92*t} 148 ${-54 + 143*t} 236 ${43 + 29*t}
      S329 ${80 - 84*t} 380 54 S475 ${132 - 97*t} 550 ${51 - 32*t}
      S678 ${24 + 108*t} 760 ${54 - 36*t}`;
    field.append(svgEl("path", {d, "stroke-dasharray":"0.1 5", "stroke-width":1.65,
      opacity:0.15 + 0.55 * (1-t)}));
  }

  // Monthly sum of revenue, January 2025 through November 2026, sample-shop-sales.csv.
  const revenue = [2024.27,2274.72,2748.98,2274.44,2662.47,2653.29,2444.82,2671.02,
    3001.07,3203.50,4840.50,5460.73,2741,2919.68,3647.09,3366.63,3347.6,3746.36,
    3478.18,2849.68,4054.73,3781.14,4686.79];
  const line = $("#s-sales .preview");
  const fill = svgEl("linearGradient", {id:"revenue-fill",x1:0,y1:0,x2:0,y2:1});
  for (const [offset, opacity] of [[0,0.32],[1,0]]) {
    fill.append(svgEl("stop", {offset, "stop-color":"currentColor", "stop-opacity":opacity}));
  }
  const points = revenue.map((v, i) => [4 + 126*i/(revenue.length-1), 47 - (v-1800)/90]);
  const d = "M" + points.join(" L");
  const peak = revenue.indexOf(Math.max(...revenue));
  const marker = svgEl("g", {"pointer-events":"none"});
  marker.append(svgEl("circle", {r:5.7,opacity:0.16}),svgEl("circle", {r:2.7}));
  line.append(fill, svgEl("path", {d:d+" V52 H4 Z",fill:"url(#revenue-fill)"}),
    svgEl("path", {d,stroke:"currentColor","stroke-width":1.9,"stroke-linejoin":"round",fill:"none"}),
    marker);

  // Counts by whole year of life expectancy, from 54 to 86, sample-countries.csv.
  const counts = [1,1,0,3,1,0,3,3,5,7,3,2,9,12,7,7,6,10,12,11,8,7,15,14,14,4,6,11,12,13,7,2,1];
  const histogram = $("#s-countries .preview");
  counts.forEach((n, i) => histogram.append(svgEl("rect", {
    x:2+i*4,y:48-n*2.8,width:2.8,height:n*2.8,rx:1,opacity:0.45+0.035*n
  })));

  // Scrub the small plots without changing the one-click action or sending a query.
  function preview(plot, length, initial, xIndex, draw) {
    const button = plot.closest("button"), caption = $(".finding", button);
    const original = Array.from(caption.childNodes);
    let at = null;
    draw(initial, false);
    const inspect = i => {
      const next = Math.max(0, Math.min(i, length - 1));
      if (at === next) return;
      at = next;
      caption.replaceChildren(...draw(at));
    };
    const reset = () => {
      if (at === null) return;
      at = null;
      draw(initial, false);
      caption.replaceChildren(...original);
    };
    plot.addEventListener("pointermove", e => {
      if (e.pointerType === "touch") return;
      const box = plot.getBoundingClientRect();
      inspect(xIndex(134 * (e.clientX - box.left) / box.width));
    });
    plot.addEventListener("pointerleave", reset);
    button.addEventListener("blur", reset);
    button.addEventListener("click", reset);
    button.setAttribute("aria-keyshortcuts", "ArrowLeft ArrowRight");
    button.addEventListener("keydown", e => {
      if (e.key === "Escape") return reset();
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      inspect((at ?? initial) + (e.key === "ArrowRight" ? 1 : -1));
    });
  }

  const month = new Intl.DateTimeFormat("en-US", {month:"short", year:"numeric"});
  const amount = new Intl.NumberFormat("en-US", {minimumFractionDigits:2,maximumFractionDigits:2});
  preview(line, points.length, peak, x => Math.round((x-4)*(points.length-1)/126), i => {
    marker.setAttribute("transform", `translate(${points[i]})`);
    return [`${month.format(new Date(2025, i, 1))} revenue `, el("b", "", amount.format(revenue[i]))];
  });
  preview(histogram, counts.length, 20, x => Math.floor((x-1.4)/4), (i, active = true) => {
    histogram.querySelector(".selected-bin")?.classList.remove("selected-bin");
    if (active) histogram.children[i].classList.add("selected-bin");
    return [`Life expectancy ${54+i} to under ${55+i} · `, el("b", "", counts[i] === 1 ? "1 country" : counts[i]+" countries")];
  });
})();
