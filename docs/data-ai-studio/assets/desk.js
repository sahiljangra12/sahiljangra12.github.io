// Views share the parsed table. Only the current row page is materialised.
const Desk = (() => {
  const kinds = { num:"Number", cat:"Category", date:"Date", text:"Text" };
  const count = n => n.toLocaleString("en-US");
  const panelButtons = $$("#ptabs button");
  const search = $("#col-search"), filter = $("#col-type");
  const limit = 50;
  let start = 0;
  function button(text, action) {
    const b = el("button", "", text);
    b.type = "button";
    b.onclick = action;
    return b;
  }
  function panel(id) {
    panelButtons.forEach(b => {
      const active = b.dataset.t === id;
      b.setAttribute("aria-pressed", String(active));
      document.getElementById(b.dataset.t).hidden = !active;
    });
    if (id === "pane-rows" && !$("#rowtable tbody")) rows(0);
  }
  panelButtons.forEach(b => {
    b.setAttribute("aria-controls", b.dataset.t);
    b.onclick = () => panel(b.dataset.t);
  });

  function rows(offset) {
    const table = $("#rowtable"), end = Math.min(T.n, offset + limit);
    start = offset;
    if (!table.tHead) {
      const head = table.createTHead().insertRow();
      head.append(el("th", "", "#"));
      T.cols.forEach(c => head.append(el("th", c.kind === "num" ? "num" : "", c.name)));
    }
    const body = el("tbody");
    for (let i = start; i < end; i++) {
      const row = body.insertRow();
      row.append(el("th", "", count(i + 1)));
      T.cols.forEach(c => {
        const v = shown(c, i);
        const cell = el("td", c.kind === "num" ? "num" : "", v === "" ? "—" : v);
        if (v === "") { cell.classList.add("missing"); cell.title = "Missing"; }
        row.append(cell);
      });
    }
    table.tBodies[0]?.remove();
    table.append(body);
    table.parentElement.scrollTop = 0;
    $("#rownote").textContent = count(start + 1) + "–" + count(end) + " of " + count(T.n);
    $("#rows-prev").disabled = !start;
    $("#rows-next").disabled = end >= T.n;
  }
  $("#rows-prev").onclick = () => rows(Math.max(0, start - limit));
  $("#rows-next").onclick = () => rows(start + limit);

  function stats(c) {
    const p = c.p;
    if (!p.n) return "No values";
    if (c.kind === "num") return "Min " + sig(p.min) + " · Median " + sig(p.median) +
      " · Mean " + sig(p.mean) + " · Max " + sig(p.max);
    if (c.kind === "date") return dateText(p.min) + " – " + dateText(p.max);
    return p.top.slice(0,3).map(([label, n]) => label.slice(0,80) + (label.length > 80 ? "…" : "") + " (" + count(n) + ")").join(" · ");
  }
  function columns(table) {
    const tb = $("#coltable");
    tb.replaceChildren();
    const head = tb.createTHead().insertRow();
    ["Column", "Distribution", "Distinct", "Missing", ""].forEach(t => head.append(el("th", "", t)));
    table.cols.forEach((c, i) => {
      const body = tb.createTBody(), row = body.insertRow(), detail = body.insertRow();
      body.dataset.kind = c.kind;
      detail.id = "column-detail-" + i;
      detail.hidden = true;
      const name = button(c.name, () => {
        detail.hidden = !detail.hidden;
        name.setAttribute("aria-expanded", String(!detail.hidden));
        if (!detail.hidden && !detail.cells.length) {
          const cell = detail.insertCell();
          cell.colSpan = 5;
          cell.append(el("b", "", c.name));
          if (c.label) cell.append(el("span", "", " · " + c.label));
          cell.append(el("p", "", stats(c)), el("p", "", count(c.p.n) + " filled · " +
            count(c.p.unique || 0) + " distinct · " + count(c.missing) + " missing"));
          if (c.p.n) cell.append(button("Analyse column →", () => {
            panel("analyse");
            pickTool("one", {c});
            $("#run").focus({preventScroll:true});
            $("#toolform").scrollIntoView({block:"nearest"});
          }));
          if ($(".preview-heading select")) cell.append(button("Preview in chat", () => {
            const select = $(".preview-heading select");
            if (!document.documentElement.classList.contains("paired")) $("#v-chat").click();
            select.selectedIndex = i;
            select.onchange();
            select.focus({preventScroll:true});
            select.closest(".dataset-start").scrollIntoView({block:"nearest"});
          }));
        }
      });
      name.title = c.name;
      name.setAttribute("aria-expanded", "false");
      name.setAttribute("aria-controls", detail.id);
      row.onclick = e => {
        if (!name.contains(e.target)) return name.click();
        const select = $(".preview-heading select");
        if (select && !detail.hidden && document.documentElement.classList.contains("paired")) {
          select.selectedIndex = i;
          select.onchange();
        }
      };
      row.insertCell().append(name, el("span", "field-kind", kinds[c.kind]));
      const shape = row.insertCell();
      shape.append(mini(c));
      shape.title = stats(c);
      row.insertCell().textContent = count(c.p.unique || 0);
      const missing = row.insertCell();
      missing.textContent = count(c.missing);
      if (c.missing) missing.className = "has-gaps";
      row.insertCell().append(el("span", "reveal"));
    });
    filter.replaceChildren(new Option("All types", ""));
    for (const [kind, name] of Object.entries(kinds)) {
      const n = table.cols.filter(c => c.kind === kind).length;
      if (n) filter.add(new Option(name + " (" + n + ")", kind));
    }
    reset();
  }
  function find() {
    const q = search.value.trim().toLowerCase();
    let matches = 0;
    for (const body of $("#coltable").tBodies) {
      const match = (!filter.value || filter.value === body.dataset.kind) &&
        (!q || body.querySelector("button").textContent.toLowerCase().includes(q));
      body.hidden = !match;
      if (match) matches++;
    }
    $("#col-empty").hidden = matches > 0;
  }
  function reset() { search.value = filter.value = ""; find(); }
  search.oninput = filter.onchange = find;
  $("#col-empty button").onclick = () => { reset(); search.focus(); };

  function checks(list) {
    const box = $("#worth");
    box.replaceChildren();
    box.open = false;
    box.hidden = !list.length;
    if (!list.length) return;
    const ul = el("ul");
    list.forEach(x => ul.append(el("li", "", x)));
    box.append(el("summary", "", list.length + (list.length === 1 ? " observation" : " observations")), ul);
  }
  function show(table, keep) {
    $("#filebar strong").title = table.name;
    $("#filebar").prepend(el("h2", "split-title", "Table overview"));
    const cells = table.n * table.cols.length;
    const missing = table.cols.reduce((n,c) => n + c.missing, 0);
    const pct = missing ? 100 * missing / cells : 0;
    const metrics = [
      ["Rows", count(table.n)], ["Columns", count(table.cols.length)],
      ["Missing", pct > 0 && pct < .01 ? "<0.01%" : Number(pct.toFixed(2)) + "%", count(missing) + " empty cells"],
      ["Duplicates", table.dup == null ? "—" : count(table.dup), table.dup == null ? "Not checked for this table" : "Repeated rows"]
    ];
    $("#tiles").replaceChildren(...metrics.map(([label, value, title]) => {
      const tile = el("div");
      tile.title = title || label;
      tile.append(el("span", "", label), el("strong", value.length > 6 ? "wide" : "", value));
      return tile;
    }));
    checks(table.worth);
    $("#rowtable").replaceChildren();
    columns(table);
    const was = keep ? panelButtons.find(b => b.getAttribute("aria-pressed") === "true") : null;      // a change made inside a tab (Sheet, Code, SQL) keeps that tab open
    if (was && was.dataset.t !== "pane-cols") was.click(); else { panel("pane-cols"); $("#explore").scrollTop = 0; }
    const current = $("#fc-thread .dataset-start");
    if (keep && current) preview(current, table);
  }

  function distribution(host, c) {
    const p = c.p;
    host.replaceChildren();
    host.dataset.kind = c.kind;
    if (!p.n) { host.append(el("p", "", "No values in this column.")); return; }
    if (p.hist) {
      const bars = el("div", "bins"), hi = Math.max(...p.hist);
      const fmt = c.kind === "date" ? dateText : sig;
      const from = i => fmt(p.min + (p.max - p.min) * i / p.hist.length);
      p.hist.forEach((n, i) => {
        const bar = el("span");
        bar.style.height = (n ? Math.max(3,100*n/hi) : 0) + "%";
        bar.title = from(i) + " – " + from(i+1) + " · " + plural(n,"row");
        bars.append(bar);
      });
      bars.setAttribute("role", "img");
      bars.setAttribute("aria-label", "Row counts from lowest to highest values: " + p.hist.join(", "));
      const range = el("div", "axis");
      range.append(el("span", "", fmt(p.min)), el("span", "", fmt(p.max)));
      host.append(bars, range);
    } else {
      const top = p.top.slice(0,5), hi = top[0][1];
      top.forEach(([label,n]) => {
        const line = el("div", "value-line"), track = el("span"), bar = el("i");
        line.title = label + " · " + plural(n,"row");
        bar.style.width = Math.max(.5, n / hi * 100) + "%";
        track.append(bar);
        line.append(el("span", "", label), track, el("b", "", count(n)));
        host.append(line);
      });
    }
  }
  function preview(bubble, table) {
    const header = $(".aitext", bubble);
    header.replaceChildren(el("strong","","Dataset ready"), " ", el("span","", plural(table.n, "row") + " · " + plural(table.cols.length, "column")));
    $(".data-preview",bubble)?.remove();
    const index = table.cols.findIndex(c => c.kind === "cat" && c.p.unique > 1 && c.p.unique <= 12);
    const numeric = table.cols.findIndex(c => c.p.hist && measure(c) && c.p.unique > 1);
    const card = el("div","data-preview"), heading = el("div","preview-heading");
    const label = el("b"), select = el("select"), plot = el("div","preview-chart");
    select.setAttribute("aria-label","Preview column");
    table.cols.forEach((c,i) => select.add(new Option(c.name,i)));
    select.selectedIndex = index >= 0 ? index : numeric >= 0 ? numeric : Math.max(0, table.cols.findIndex(c => c.p.n));
    const foot = el("div","preview-foot"), info = el("span");
    foot.append(info, button("View column →", () => {
      if (!document.documentElement.classList.contains("paired")) $("#v-explore").click();
      panel("pane-cols");
      reset();
      const target = $("#coltable").tBodies[select.selectedIndex].querySelector("button");
      if (target.getAttribute("aria-expanded") !== "true") target.click();
      target.focus({preventScroll:true});
      target.closest("tbody").scrollIntoView({block:"nearest"});
    }));
    select.onchange = () => {
      const c = table.cols[select.selectedIndex];
      $("#coltable .current-column")?.classList.remove("current-column");
      $("#coltable").tBodies[select.selectedIndex]?.classList.add("current-column");
      label.textContent = c.p.hist ? "Distribution" : c.p.unique > 5 ? "Top 5 by count" : "Row count";
      info.textContent = count(c.p.unique || 0) + " distinct · " + count(c.missing) + " missing";
      distribution(plot,c);
    };
    select.onchange();
    heading.append(label, select);
    card.append(heading,plot,foot);
    header.after(card);
  }
  return {show,preview};
})();
