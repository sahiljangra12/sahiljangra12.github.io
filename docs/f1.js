/* Race look: builds the start lights, circuit, timing tower, lap ticker and stats from the projects already on the home page. */
(function(){
  var R=document.documentElement; if(!R.classList.contains('look-f1')) return;
  var home=document.getElementById('home-intro'), top=document.getElementById('top');
  var reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
  function el(tag,cls,html){var e=document.createElement(tag);if(cls)e.className=cls;if(html!=null)e.innerHTML=html;return e}
  function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}

  var links=home?[].slice.call(home.querySelectorAll('.home-posters a')):[];
  var items=links.map(function(a,i){var sm=a.querySelector('small'),t=a.querySelector('.pi-title'),tag=sm?sm.textContent.trim():'';
    return {href:a.getAttribute('href'),name:(t?t.textContent:a.getAttribute('aria-label')||'').trim(),isNew:/^New\b/i.test(tag),
      tag:tag.replace(/^New\s*·\s*/i,''),c:(a.getAttribute('style')||'').replace(/.*--c:\s*([^;"]+).*/,'$1')||'#e10600'}});

  // Car numbers on every project card (all poster grids, not only home)
  [].slice.call(document.querySelectorAll('.poster-index')).forEach(function(ol){
    [].slice.call(ol.querySelectorAll(':scope>li>a')).forEach(function(a,i){var m=a.querySelector('.pi-meta');if(m)m.setAttribute('data-no',(i+1<10?'0':'')+(i+1))})});

  // 1. Speed streaks + chequered edge on the logo intro (logo itself untouched)
  var intro=document.querySelector('.logo-intro');
  if(intro){var sk=el('div');sk.id='f1-streaks';sk.setAttribute('aria-hidden','true');
    for(var i=0;i<9;i++){var s=el('i',i%3===1?'r':'');s.style.top=(12+i*9.5)+'%';s.style.animationDelay=(i*0.37%2.6).toFixed(2)+'s';s.style.animationDuration=(1.8+(i*7%5)*0.25)+'s';sk.appendChild(s)}
    intro.insertBefore(sk,intro.firstChild);var ch=el('div','f1-checker');ch.setAttribute('aria-hidden','true');intro.appendChild(ch)}

  if(!top||!items.length) return;
  var body=top.querySelector('.cine-body');

  // 2. Start lights
  var lights=el('div');lights.id='f1-lights';lights.setAttribute('aria-hidden','true');
  lights.innerHTML=[0,1,2,3,4].map(function(){return '<span class="pod"><i></i><i></i></span>'}).join('')+'<span class="lo">Lights out</span>';
  if(body)body.insertBefore(lights,body.firstChild);

  // 3. Circuit (an original track shape) with a car lapping it
  var path='M90 300 L90 150 Q90 96 144 96 L300 96 Q338 96 356 66 L374 40 Q394 14 436 26 L528 58 Q568 74 556 120 L524 224 Q510 262 466 262 L366 262 Q326 262 306 292 L284 332 Q268 362 226 362 L146 362 Q90 362 90 300 Z';
  var trk=el('div');trk.id='f1-track';trk.setAttribute('aria-hidden','true');
  trk.innerHTML='<svg viewBox="40 0 560 400" xmlns="http://www.w3.org/2000/svg"><path class="tr" d="'+path+'"/><path class="tr-r" d="'+path+'"/>'+'</svg>';
  top.insertBefore(trk,top.firstChild);

  // 4. Timing tower: the newest projects, in site order
  var tw=el('aside');tw.id='f1-tower';tw.setAttribute('aria-label','Latest projects');
  var rows=items.slice(0,10).map(function(it,i){var live=/live/i.test(it.tag),cls=live?'g':(i===0?'pu':'');
    var label=live?'Live':(it.tag.split('·').pop().trim().split(' ').slice(-1)[0]||'Project');
    return '<li><a href="'+esc(it.href)+'" style="--c:'+esc(it.c)+';transition-delay:'+(0.05*i).toFixed(2)+'s"><span class="p">'+(i+1)+'</span><span class="bar"></span><span class="n">'+esc(it.name)+'</span><span class="t '+cls+'">'+esc(label)+'</span></a></li>'}).join('');
  tw.innerHTML='<header>Sahil Lab · Standings<span>Live</span></header><div class="sub"><span>Pos</span><span>Project</span><span>Status</span></div><ol>'+rows+'</ol><footer><span>'+items.length+' entries</span><a href="#research">Full grid →</a></footer>';
  top.appendChild(tw);

  // 5. Lap ticker under the hero
  var tk=el('div');tk.id='f1-ticker';tk.setAttribute('aria-label','All projects');
  var run=items.map(function(it){return '<a href="'+esc(it.href)+'">'+esc(it.name)+'<small>'+esc(it.tag)+'</small></a>'}).join('');
  tk.innerHTML='<b>On track</b><div class="run">'+run+'<span aria-hidden="true" style="display:contents">'+run.replace(/<a /g,'<a tabindex="-1" ')+'</span></div>';
  top.parentNode.insertBefore(tk,top.nextSibling);

  // 6. Stats panel under the intro
  var copy=home.querySelector('.home-copy');
  if(copy){var live=items.filter(function(it){return /live/i.test(it.tag)}).length,groups=home.querySelectorAll('.home-group').length;
    var sp=el('div');sp.id='f1-stats';
    sp.innerHTML='<div><b>'+items.length+'</b><small>Projects</small></div>'+(live?'<div><b>'+live+'</b><small>Live tools</small></div>':'')+(groups>1?'<div><b>'+groups+'</b><small>Regions</small></div>':'')+'<div><b>2026–28</b><small>JHU MSE</small></div>';
    var act=copy.querySelector('.hero-actions');copy.insertBefore(sp,act||null)}


  // 8. Statistics formulas rising through the hero and the logo intro, plus a live formula readout
  (function(){var FM=window.F1_FORMULAS;if(!FM||!FM.items||!FM.items.length)return;
    var holder=el('div');holder.innerHTML=FM.defs;document.body.appendChild(holder.firstChild);
    var items=FM.items,phone=matchMedia('(max-width:900px)').matches;
    // readout: one formula at a time slides up into place
    if(body){var ro=el('div');ro.id='f1-readout';ro.setAttribute('aria-hidden','true');
      ro.innerHTML='<span class="k">Telemetry</span><span class="win"></span>';
      var sub=body.querySelector('.cine-sub');body.insertBefore(ro,sub?sub.nextSibling:null);
      var win=ro.querySelector('.win'),ri=0;
      function next(){var f=items[ri++%items.length],c=el('span','fx','<span class="eq">'+f.s+'</span><small>'+esc(f.l)+'</small>');
        var old=win.querySelector('.fx.in');win.appendChild(c);void c.offsetWidth;c.classList.add('in');
        if(old){old.classList.remove('in');old.classList.add('out');setTimeout(function(){old.remove()},700)}}
      next();if(!reduce)setInterval(function(){if(!document.hidden)next()},3200)}
    if(reduce)return;
    // rising field
    function field(host,max,cls,lanes,every){if(!host)return;var lay=el('div','f1-math'+(cls?' '+cls:''));lay.setAttribute('aria-hidden','true');host.insertBefore(lay,host.firstChild);
      var on=false,live=0,k=Math.floor(Math.random()*items.length);
      if('IntersectionObserver' in window){new IntersectionObserver(function(en){on=en[0].isIntersecting}).observe(host)}else on=true;
      var pool=[];for(var q=0;q<max;q++){var d0=el('div','fm');d0.innerHTML='<span class="eq"></span><small></small>';d0.style.display='none';lay.appendChild(d0);
        d0.addEventListener('animationend',function(){this.style.display='none';this.busy=false;live--});pool.push(d0)}
      function spawn(){if(!on||document.hidden||live>=max)return;var d=null;for(var q=0;q<pool.length;q++)if(!pool[q].busy){d=pool[q];break}if(!d)return;
        var f=items[k++%items.length],hot=Math.random()<.28;d.busy=true;live++;
        d.className='fm'+(hot?' hot':'');d.firstChild.innerHTML=f.s;d.lastChild.textContent=f.l;
        var ln=lanes[Math.floor(Math.random()*lanes.length)];d.style.left=(ln[0]+Math.random()*(ln[1]-ln[0])).toFixed(1)+'%';d.style.setProperty('--s',(0.75+Math.random()*0.7).toFixed(2));
        d.style.animationDuration=(7+Math.random()*5).toFixed(1)+'s';d.style.display='';d.style.animationName='none';void d.offsetWidth;d.style.animationName=''}
      for(var i=0;i<Math.ceil(max/2);i++)setTimeout(spawn,i*every*0.6);
      setInterval(spawn,every)}
    field(top,phone?3:4,phone?'phone':'',phone?[[4,70]]:[[47,56]],phone?2800:2600);field(intro,phone?3:7,'intro',phone?[[2,60]]:[[2,16],[70,84]],phone?2800:1400);
  })();

  // Pause each part's animation while it is off screen
  if('IntersectionObserver' in window){[['.logo-intro','f1-off-intro'],['#top','f1-off-hero']].forEach(function(p){var n=document.querySelector(p[0]);if(!n)return;
    new IntersectionObserver(function(en){R.classList.toggle(p[1],!en[0].isIntersecting)},{rootMargin:'80px'}).observe(n)})}

  // 7. Lights sequence: five reds, then lights out and the title launches
  function go(){R.classList.add('f1-go')}
  if(reduce){lights.classList.add('out');go();return}
  R.classList.add('f1-ready');
  var pods=lights.querySelectorAll('.pod'),started=false;
  function start(){if(started)return;started=true;
    for(var k=0;k<5;k++)(function(k){setTimeout(function(){pods[k].classList.add('on')},300+k*480)})(k);
    setTimeout(function(){for(var k=0;k<5;k++)pods[k].classList.remove('on');lights.classList.add('out');go()},300+5*480+650)}
  if('IntersectionObserver' in window){var io=new IntersectionObserver(function(en){if(en.some(function(e){return e.isIntersecting})){io.disconnect();start()}},{threshold:.25});io.observe(top)}else start();
  setTimeout(function(){if(!started)go()},9000); // never leave the title hidden
})();
