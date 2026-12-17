// The keyboard changes the visual viewport without resizing the layout on iOS.
(() => {
  const root = document.documentElement, viewport = window.visualViewport;
  const pane = document.querySelector('.pane'), side = document.querySelector('#side');
  const wide = matchMedia('(min-width: 901px)');
  const split = document.querySelector('#split-view'), tabs = document.querySelector('#viewtabs');
  let paired = false, frame;
  function layout() {
    const available = pane.clientWidth >= 750 && !tabs.hidden;
    split.hidden = !available;
    const active = available && paired;
    split.setAttribute('aria-pressed', String(active));
    root.classList.toggle('paired', active);
    const drawer = !wide.matches && root.classList.contains('ns-on');
    pane.inert = drawer;
    side.inert = root.classList.contains('ns-off');
    if (drawer && !side.contains(document.activeElement)) document.querySelector('#side-close').focus();
    if (viewport && viewport.scale === 1 && matchMedia('(pointer:coarse)').matches) {
      root.style.setProperty('--screen', viewport.height + 'px');
      root.style.setProperty('--offset', viewport.offsetTop + 'px');
      root.classList.toggle('typing-mobile', innerHeight - viewport.height > 120);
    } else {
      root.style.removeProperty('--screen');
      root.style.removeProperty('--offset');
      root.classList.remove('typing-mobile');
    }
  }
  function schedule() { cancelAnimationFrame(frame); frame = requestAnimationFrame(layout); }
  split.onclick = () => { paired = !paired; layout(); window.dispatchEvent(new Event('resize')); };
  tabs.addEventListener('click', () => { paired = false; layout(); });
  new MutationObserver(schedule).observe(tabs, {attributes:true, attributeFilter:['hidden']});
  new MutationObserver(schedule).observe(root, {attributes:true, attributeFilter:['class']});
  new ResizeObserver(schedule).observe(pane);
  viewport?.addEventListener('resize', schedule);
  viewport?.addEventListener('scroll', schedule);
  layout();
})();
