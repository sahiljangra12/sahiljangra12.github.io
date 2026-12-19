// The keyboard changes the visual viewport without resizing the layout on iOS.
(() => {
  const root = document.documentElement, viewport = window.visualViewport;
  const pane = document.querySelector('.pane'), side = document.querySelector('#side');
  const wide = matchMedia('(min-width: 901px)');
  const split = document.querySelector('#split-view'), tabs = document.querySelector('#viewtabs');
  let paired = false, frame;
  const divider = document.querySelector("#divider"), main = pane.querySelector("main");
  const key = "studio-split-width", initial = 45;
  let width = initial;
  try { const n = Number(localStorage.getItem(key)); if (n > 0 && n < 100) width = n; } catch {}
  function resize(percent, persist = false) {
    const space = main.clientWidth - divider.offsetWidth;
    if (!space) return;
    const min = Math.min(50, Math.ceil(35000 / space));
    const value = Math.max(min, Math.min(100 - min, percent));
    main.style.setProperty("--chat-width", (value * space / 100) + "px");
    divider.setAttribute("aria-valuemin", min);
    divider.setAttribute("aria-valuemax", 100 - min);
    divider.setAttribute("aria-valuenow", Math.round(value));
    if (persist) {
      width = value;
      try { localStorage.setItem(key, String(width)); } catch {}
    }
  }
  divider.onpointerdown = event => {
    if (event.button !== 0) return;
    divider.setPointerCapture(event.pointerId);
    main.classList.add("resizing");
  };
  divider.onpointermove = event => {
    if (!divider.hasPointerCapture(event.pointerId)) return;
    resize(100 * (event.clientX - main.getBoundingClientRect().left - divider.offsetWidth / 2) /
      (main.clientWidth - divider.offsetWidth));
  };
  divider.onlostpointercapture = () => {
    main.classList.remove("resizing");
    if (paired) resize(Number(divider.getAttribute("aria-valuenow")), true);
  };
  divider.ondblclick = () => resize(initial, true);
  divider.onkeydown = e => {
    const n = Number(divider.getAttribute("aria-valuenow"));
    const value = {ArrowLeft:n-3, ArrowRight:n+3, Home:0, End:100, Enter:initial}[e.key];
    if (typeof value === "number") { e.preventDefault(); resize(value, true); }
  };
  function layout() {
    if (tabs.hidden) paired = false;
    const available = pane.clientWidth >= 750 && !tabs.hidden;
    split.hidden = !available;
    const active = available && paired;
    split.setAttribute('aria-pressed', String(active));
    root.classList.toggle('paired', active);
    if (active && !main.classList.contains("resizing")) resize(width);
    const question = document.querySelector("#fc-q");
    if (active && question.placeholder.startsWith("Ask anything about ")) {
      question.dataset.fullPlaceholder = question.placeholder;
      question.placeholder = "Ask about this file…";
    } else if (!active && question.dataset.fullPlaceholder) {
      if (question.placeholder === "Ask about this file…") question.placeholder = question.dataset.fullPlaceholder;
      delete question.dataset.fullPlaceholder;
    }
    const drawer = !wide.matches && root.classList.contains('ns-on');
    pane.inert = drawer;
    side.inert = root.classList.contains('ns-off');
    if (drawer && !side.contains(document.activeElement)) document.querySelector('#side-close').focus();
    if (viewport && Math.abs(viewport.scale - 1) < 0.02 && matchMedia('(pointer:coarse)').matches) {
      root.style.setProperty('--screen', viewport.height + 'px');
      root.style.setProperty('--offset', viewport.offsetTop + 'px');
      // The keyboard is up when the visible height has dropped well below the tallest seen at this width (some phone
      // browsers shrink innerHeight along with it, so that alone cannot tell), or, on a phone, when a text box has focus.
      if (viewport.width !== tallestAt) { tallestAt = viewport.width; tallest = 0; }
      tallest = Math.max(tallest, viewport.height, innerHeight);
      const typingIn = document.activeElement && pane.contains(document.activeElement) && document.activeElement.matches('textarea, input:not([type=checkbox]):not([type=radio]):not([type=file]):not([type=range])');
      const keyboard = tallest - viewport.height > 120;
      root.classList.toggle('typing-mobile', keyboard);
      // A phone that does not report its keyboard: after a moment, lift the box to the top of the screen instead.
      if (keyboard || !typingIn || viewport.width > 740) { clearTimeout(lift); lift = 0; root.classList.remove('typing-lifted'); }
      else if (!lift && !root.classList.contains('typing-lifted')) lift = setTimeout(() => { lift = 0; if (!root.classList.contains('typing-mobile') && document.activeElement && pane.contains(document.activeElement)) root.classList.add('typing-lifted'); }, 600);
    } else {
      root.style.removeProperty('--screen');
      root.style.removeProperty('--offset');
      root.classList.remove('typing-mobile'); root.classList.remove('typing-lifted');
    }
  }
  function schedule() { cancelAnimationFrame(frame); frame = requestAnimationFrame(layout); }
  split.onclick = () => { paired = !paired; layout(); window.dispatchEvent(new Event('resize')); };
  tabs.addEventListener('click', () => { paired = false; layout(); });
  new MutationObserver(schedule).observe(tabs, {attributes:true, attributeFilter:['hidden']});
  new MutationObserver(schedule).observe(root, {attributes:true, attributeFilter:['class']});
  new ResizeObserver(schedule).observe(pane);
  let tallest = 0, tallestAt = 0, lift = 0;
  const soon = () => { schedule(); setTimeout(schedule, 120); setTimeout(schedule, 350); setTimeout(schedule, 700); };   // the keyboard slides in after the focus event
  document.addEventListener('focusin', soon); document.addEventListener('focusout', soon);
  viewport?.addEventListener('resize', schedule);
  viewport?.addEventListener('scroll', schedule);
  layout();
})();
