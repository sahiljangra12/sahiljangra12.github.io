// Views share the parsed table. Only the current row page is materialised.
const Desk = (() => {
  const kinds = { num:"Number", cat:"Category", date:"Date", text:"Text" };
  const count = n => n.toLocaleString("en-US");
  const panelButtons = $$("#ptabs button[data-t]");
  const search = $("#col-search"), filter = $("#col-type");
  const limit = 50;
  let start = 0;
  function button(text, action) {
    const b = el("button", "", text);
    b.type = "button";
    b.onclick = action;
    return b;
  }
  // Keep frequent tools in reach at any split width. The same buttons move into
  // a disclosure when the panel is narrow, preserving their existing handlers.
  const more = $("#more-tools"), extra = $("#extra-tools");
  const isSplit = () => document.documentElement.classList.contains("paired");
  const scroller = () => isSplit() ? $("#explore") : $(".pane > main");
  function toggleMore(open) {
    more.setAttribute("aria-expanded", String(open));
    if (open && extra.getBoundingClientRect().bottom > innerHeight)
      more.scrollIntoView({block:"start"});
  }
  more.onclick = () => toggleMore(more.getAttribute("aria-expanded") !== "true");
  $("#ptabs").addEventListener("keydown", event => {
    if (event.key === "Escape" && more.getAttribute("aria-expanded") === "true") {
      toggleMore(false);
      more.focus({preventScroll:true});
    }
  });
  function outside(event) {
    if (more.getAttribute("aria-expanded") === "true" && !more.contains(event.target) && !extra.contains(event.target)) toggleMore(false);
  }
  document.addEventListener("pointerdown", outside);
  document.addEventListener("focusin", outside);

  function panel(id) {
    const selected = panelButtons.find(b => b.dataset.t === id);
    const overflow = extra.contains(selected);
    more.classList.toggle("selected", overflow);
    more.textContent = !overflow ? "More" : id === "pane-code" ? "Code" : selected.textContent;
    const returnFocus = extra.contains(document.activeElement) && more.offsetWidth > 0;
    toggleMore(false);
    panelButtons.forEach(b => {
      const active = b === selected;
      b.setAttribute("aria-pressed", String(active));
      document.getElementById(b.dataset.t).hidden = !active;
    });
    if (returnFocus) more.focus({preventScroll:true});
    if (id === "pane-rows" && !$("#rowtable tbody") && !searching) rows(0);
  }
  panelButtons.forEach(b => {
    b.setAttribute("aria-controls", b.dataset.t);
    b.onclick = () => {
      panel(b.dataset.t);
      // A long previous panel must not land the user halfway down the next one.
      const nav = $("#ptabs"), viewport = scroller();
      if (nav.getBoundingClientRect().top <= viewport.getBoundingClientRect().top + 1) {
        const pane = document.getElementById(b.dataset.t);
        viewport.scrollTop += pane.getBoundingClientRect().top - nav.getBoundingClientRect().bottom - 15;
      }
    };
  });
  function openRows() {
    if (!isSplit()) $("#v-explore").click();
    panel("pane-rows");
    scroller().scrollTop = 0;
    $('[data-t="pane-rows"]').focus({preventScroll:true});
  }

  // Row filters are a view, never a change to the source table or its exports.
  const query = $("#row-query"), gaps = $("#row-gaps"), note = $("#rownote");
  let hits = null, pending, searching = false;
  function clearRows() {
    clearTimeout(pending);
    searching = false;
    hits = null;
    query.value = "";
    gaps.setAttribute("aria-pressed","false");
    gaps.hidden = !T.cols.some(c => c.missing);
    $("#row-empty").hidden = true;
    $("#rowtable").replaceChildren();
  }
  function filterRows() {
    clearTimeout(pending);
    const q = query.value.trim().toLowerCase();
    const missing = gaps.getAttribute("aria-pressed") === "true";
    hits = null;
    if (!missing && !q) { searching = false; rows(0); return; }
    searching = true;
    $("#rows-prev").disabled = $("#rows-next").disabled = true;
    $("#row-empty").hidden = true;
    $("#rowtable tbody")?.remove();
    note.textContent = "Searching…";
    const table = T, found = [];
    const sparse = missing ? table.cols.filter(c => c.missing) : [];
    let i = 0;
    // Yield between chunks so typing, clearing and switching files stay responsive.
    function scan() {
      if (T !== table) return;
      const until = performance.now() + 8;
      do {
        const end = Math.min(table.n, i + 128);
        for (; i < end; i++) {
          if (missing && !sparse.some(c => shown(c,i) === "")) continue;
          if (!q || table.cols.some(c => String(shown(c,i)).toLowerCase().includes(q))) found.push(i);
        }
      } while (i < table.n && performance.now() < until);
      if (i < table.n) { pending = setTimeout(scan,0); return; }
      hits = found;
      searching = false;
      rows(0);
    }
    pending = setTimeout(scan, q ? 140 : 0);
  }
  query.oninput = filterRows;
  gaps.onclick = () => {
    gaps.setAttribute("aria-pressed", String(gaps.getAttribute("aria-pressed") !== "true"));
    filterRows();
  };
  $("#row-empty button").onclick = () => { clearRows(); rows(0); query.focus(); };
  function rows(offset) {
    const table = $("#rowtable"), total = hits ? hits.length : T.n, end = Math.min(total, offset + limit);
    start = offset;
    if (!table.tHead) {
      const head = table.createTHead().insertRow();
      head.append(el("th", "", "#"));
      T.cols.forEach(c => head.append(el("th", c.kind === "num" ? "num" : "", c.name)));
    }
    const body = el("tbody");
    for (let j = start; j < end; j++) {
      const i = hits ? hits[j] : j;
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
    note.textContent = total ? count(start + 1) + "–" + count(end) + " of " + count(total) + (hits ? " matching" : "") : "0 matches";
    $("#row-empty").hidden = total > 0;
    $("#rows-prev").disabled = !start;
    $("#rows-next").disabled = end >= total;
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
          cell.append(button("Insert in chat", () => {
            if (!isSplit()) $("#v-chat").click();
            writeColumn(c.name, question.selectionStart, question.selectionEnd);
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
    clearRows();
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
  // Complete a column name at the caret, keeping the rest of the question intact.
  const question = $("#fc-q"), insert = $("#insert-col"), options = $("#column-options");
  let active = 0, from = 0, through = 0, buttonStart = null;
  function dismissColumns() {
    buttonStart = null;
    if (options.hidden) return;
    options.hidden = true;
    options.replaceChildren();
    insert.setAttribute("aria-expanded","false");
    question.removeAttribute("aria-activedescendant");
    question.removeAttribute("aria-controls");
    question.removeAttribute("aria-autocomplete");
  }
  function highlight(index) {
    const n = options.children.length;
    if (!n) return;
    options.children[active]?.setAttribute("aria-selected","false");
    active = (index + n) % n;
    const item = options.children[active];
    item.setAttribute("aria-selected","true");
    question.setAttribute("aria-activedescendant",item.id);
    item.scrollIntoView({block:"nearest"});
  }
  function writeColumn(name, start, end) {
    const text = question.value;
    const left = start && !/[\s(.,]/.test(text[start-1]) ? " " : "";
    const right = end === text.length || !/[\s,.?!)]/.test(text[end]) ? " " : "";
    const value = left + name + right;
    if (text.length - (end - start) + value.length > question.maxLength) {
      question.setCustomValidity("This column name would make the question too long.");
      question.reportValidity();
      question.setCustomValidity("");
      return;
    }
    question.setRangeText(value,start,end,"end");
    question.dispatchEvent(new Event("input",{bubbles:true}));
    dismissColumns();
    question.focus({preventScroll:true});
  }
  function offerColumns(buttonOpen = false) {
    if (!T || insert.hidden || question.disabled || !$("#filechat").classList.contains("has-file")) return dismissColumns();
    const before = question.value.slice(0,question.selectionStart);
    const match = before.match(/(?:^|\s)@([^@\n]*)$/);
    if (buttonOpen && !match) buttonStart = question.selectionStart;
    if (!match && (buttonStart === null || before.length < buttonStart)) return dismissColumns();
    from = match ? before.length - match[1].length - 1 : buttonStart;
    through = question.selectionEnd;
    const part = (match ? match[1] : before.slice(from)).toLowerCase();
    const list = [];
    for (const c of T.cols) {
      if (!part || c.name.toLowerCase().includes(part)) list.push(c);
      if (list.length === 60) break;
    }
    if (!list.length) return dismissColumns();
    options.replaceChildren();
    list.forEach((c,i) => {
      const item = el("div");
      item.id = "insert-option-" + i;
      item.setAttribute("role","option");
      item.setAttribute("aria-selected","false");
      item.append(el("span","",c.name),el("small","",kinds[c.kind]));
      item.onmousedown = event => event.preventDefault();
      item.onclick = () => writeColumn(c.name,from,through);
      options.append(item);
    });
    options.hidden = false;
    insert.setAttribute("aria-expanded","true");
    question.setAttribute("aria-controls",options.id);
    question.setAttribute("aria-autocomplete","list");
    highlight(0);
  }
  insert.onclick = () => {
    question.focus({preventScroll:true});
    if (options.hidden) offerColumns(true); else dismissColumns();
  };
  question.addEventListener("input", event => {
    if (!event.isComposing) offerColumns();
  });
  question.addEventListener("click", () => { buttonStart = null; offerColumns(); });
  question.addEventListener("keydown", event => {
    if (options.hidden || event.isComposing) return;
    if (["ArrowUp","ArrowDown"].includes(event.key)) {
      event.preventDefault();
      highlight(active + (event.key === "ArrowUp" ? -1 : 1));
    } else if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      options.children[active]?.click();
    } else if (["Escape","Tab","ArrowLeft","ArrowRight","Home","End","Enter"].includes(event.key)) {
      if (event.key === "Escape") event.preventDefault();
      dismissColumns();
    }
  }, true);
  function closeColumns(event) {
    if (!options.hidden && !options.contains(event.target) && !insert.contains(event.target) && event.target !== question)
      dismissColumns();
  }
  document.addEventListener("pointerdown",closeColumns);
  document.addEventListener("focusin",closeColumns);
  return {show,preview,openRows,dismissColumns};
})();
