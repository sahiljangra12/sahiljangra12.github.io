'use strict';
const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
for (const link of all('nav a')) {
  if (link.pathname === location.pathname) link.setAttribute('aria-current','page');
}
$('#menu').onclick = () => $('#menu').setAttribute('aria-expanded', $('#links').classList.toggle('open'));
$('#theme').onclick = () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === 'light' ? 'dark' : 'light';
  try { localStorage.setItem('sahil-mode',root.dataset.theme); } catch {}
};
if ($('#query')) {
  const filter = () => {
    let count = 0;
    const terms = $('#query').value.toLowerCase().trim().split(/\s+/);
    for (const row of all('.row')) {
      const words = (row.textContent+' '+row.dataset.description).toLowerCase();
      row.hidden = ($('#topic').value && row.dataset.topic !== $('#topic').value) ||
        !terms.every(t => words.includes(t));
      if (!row.hidden) count++;
    }
    $('#total').textContent = !count ? 'No matches. Try another term or select All areas.' : count+' project'+(count===1?'':'s');
  };
  $('#query').oninput = $('#topic').onchange = filter;
  for (const btn of all('.copy')) btn.onclick = async () => {
    const pre = btn.previousElementSibling;
    try {
      await navigator.clipboard.writeText(pre.textContent);
      btn.textContent = 'Copied';
    } catch {
      getSelection().selectAllChildren(pre);
      btn.textContent = 'Select and copy the citation above';
    }
  };
}
let directory;
const question = $('#question'), answers = $('#answers');
function answer() {
  if (!directory) return;
  answers.replaceChildren();
  const stop = new Set('which what the are how where can who does his your for and tell about use uses using projects project show has with work you research'.split(' '));
  const words = (question.value.toLowerCase().match(/[a-z0-9éñ]+/g)||[]).filter(w => w.length>2 && !stop.has(w));
  if (!words.length) return;
  const matches = directory.map(p => {
    const title = (p.name+' '+(p.tags||'')).toLowerCase();
    const score = words.reduce((n,w) => n+(title.includes(w)?3:p.text.toLowerCase().includes(w)?1:0),0);
    return {p,score};
  }).filter(m => m.score).sort((a,b) => b.score-a.score);
  if (!matches.length) answers.textContent='No matching source found. Try a place, method or project name.';
  for (const {p} of matches.slice(0,5)) {
    const a=document.createElement('a'), desc=document.createElement('p');
    a.href=p.url;
    a.textContent=p.name+' ↗︎';
    desc.textContent=p.text;
    a.append(desc);
    answers.append(a);
  }
}
$('#ask').onclick = async () => {
  $('dialog').showModal();
  question.focus();
  try {
    directory ||= await fetch('/assets/directory.json').then(r => r.json());
    answer();
  } catch { answers.textContent='Search unavailable. Try the Research archive.'; }
};
$('#close').onclick = () => $('dialog').close();
question.oninput = answer;
for (const btn of all('#suggestions button')) btn.onclick = () => {
  question.value=btn.textContent;
  answer();
};
if ($('#map')) {
  const script=document.createElement('script');
  script.src='/assets/globe.js';
  document.head.append(script);
}
