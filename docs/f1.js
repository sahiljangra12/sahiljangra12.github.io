/* Motion look: builds the forecast chart, research index, ticker, stats and rising formulas from the projects already on the home page. */
(function(){
  var R=document.documentElement; if(!R.classList.contains('look-f1')) return;
  var home=document.getElementById('home-intro'), top=document.getElementById('top');
  var reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
  function el(tag,cls,html){var e=document.createElement(tag);if(cls)e.className=cls;if(html!=null)e.innerHTML=html;return e}
  function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}

  var links=home?[].slice.call(home.querySelectorAll('.home-posters > li > a')):[];
  var items=links.map(function(a,i){var sm=a.querySelector('small'),t=a.querySelector('.pi-title'),tag=sm?sm.textContent.trim():'';
    return {key:a.dataset.project||a.getAttribute('href'),href:a.getAttribute('href'),name:(t?t.textContent:a.getAttribute('aria-label')||'').trim(),isNew:/^New\b/i.test(tag),
      tag:tag.replace(/^New\s*·\s*/i,''),c:(a.getAttribute('style')||'').replace(/.*--c:\s*([^;"]+).*/,'$1')||'#1d4ed8'}});

  // Fields: every project belongs to one of four areas of work
  var FIELDS={ds:{n:'Data science',c:'var(--ds)'},su:{n:'Sustainability',c:'var(--su)'},he:{n:'Health',c:'var(--he)'},so:{n:'Social',c:'var(--so)'}};
  var BY={'#s-rootline':'su','#s-elnino':'su','#s-medbio':'he','#s-replicaudit':'ds','#s-email':'so','#s-academic':'ds','#s-studio':'ds','#s-flu':'he','#s-air':'he','#s-claimback':'he','#s-opendata':'ds','#s-asda':'ds','#s-neural':'ds','#s-aisearch':'ds',
    '#s-grid':'su','#s-charm':'su','#s-trees':'su','#s-heat':'su','#s-climate':'su','#sustainability-explorer':'su','#s-thesis':'su','#s-energy':'su','#s-krishi':'su','#s-sdg':'su',
    '#s-billback':'so','#s-policyaudit':'so','#s-basket':'so','#s-greenjays':'su','#s-datawise':'ds','#s-labai':'ds','#s-nasa':'su'};
  function fieldOf(href){return FIELDS[BY[href]||'ds']}
  items.forEach(function(it){it.f=fieldOf(it.key)});

  // Index numbers and field colour on every project card
  [].slice.call(document.querySelectorAll('.poster-index')).forEach(function(ol){
    [].slice.call(ol.querySelectorAll(':scope>li>a')).forEach(function(a,i){var m=a.querySelector('.pi-meta');a.style.setProperty('--fc',fieldOf(a.dataset.project||a.getAttribute('href')).c);if(m)m.setAttribute('data-no',(i+1<10?'0':'')+(i+1))})});

  // 1. Data streams on the logo intro (logo itself untouched)
  var intro=document.querySelector('.logo-intro'),cols=['var(--ds)','var(--su)','var(--he)','var(--so)'];
  if(intro&&!R.classList.contains('has-film')){var sk=el('div');sk.id='f1-streaks';sk.setAttribute('aria-hidden','true');
    for(var i=0;i<9;i++){var s=el('i');s.style.top=(12+i*9.5)+'%';s.style.setProperty('--k',cols[i%4]);s.style.animationDelay=(i*0.37%2.6).toFixed(2)+'s';s.style.animationDuration=(2.2+(i*7%5)*0.3)+'s';sk.appendChild(s)}
    intro.insertBefore(sk,intro.firstChild)}

  if(!top||!items.length) return;
  var body=top.querySelector('.cine-body');
  R.classList.add('f1-go');

  // 2. A forecast chart drawing itself behind the hero: observed series, uncertainty band, forecast
  (function(){var n=40,X=function(i){return 20+i*(560/(n+12))},Y=function(v){return 250-v},obs=[],up=[],lo=[];
    for(var i=0;i<n;i++){var v=60+i*2.4+28*Math.sin(i/3.1)+10*Math.sin(i*1.7);obs.push([X(i),Y(v)]);up.push([X(i),Y(v+16)]);lo.push([X(i),Y(v-16)])}
    var last=obs[n-1],lv=250-last[1],fc=[last],fu=[last],fl=[last];
    for(var h=1;h<=12;h++){var m=lv+h*2.6+20*Math.sin((n+h)/3.1);fc.push([X(n-1+h),Y(m)]);fu.push([X(n-1+h),Y(m+6+h*3.2)]);fl.push([X(n-1+h),Y(m-6-h*3.2)])}
    function P(a){return a.map(function(p,i){return (i?'L':'M')+p[0].toFixed(1)+' '+p[1].toFixed(1)}).join('')}
    function band(u,l){return P(u)+l.slice().reverse().map(function(p){return 'L'+p[0].toFixed(1)+' '+p[1].toFixed(1)}).join('')+'Z'}
    var grid='';for(var g=0;g<6;g++)grid+='<line x1="0" x2="600" y1="'+(40+g*40)+'" y2="'+(40+g*40)+'"/>';
    var dots='';for(var d=0;d<n;d+=2)dots+='<circle cx="'+obs[d][0].toFixed(1)+'" cy="'+(obs[d][1]+(d%3-1)*9).toFixed(1)+'" r="2.4"/>';
    var tr=el('div');tr.id='f1-trend';tr.setAttribute('aria-hidden','true');
    tr.innerHTML='<svg viewBox="0 0 600 300" xmlns="http://www.w3.org/2000/svg"><g class="grid">'+grid+'</g><path class="band" d="'+band(up,lo)+'"/><path class="fband" d="'+band(fu,fl)+'"/><g class="dots">'+dots+'</g><path class="obs" pathLength="1" d="'+P(obs)+'"/><path class="fc" pathLength="1" d="'+P(fc)+'"/><circle class="pt" r="6" cx="'+last[0].toFixed(1)+'" cy="'+last[1].toFixed(1)+'"/></svg>';
    top.insertBefore(tr,top.firstChild)})();

  // 3. Research index: the newest projects with their field
  var tw=el('aside');tw.id='f1-tower';tw.setAttribute('aria-label','Selected projects');
  // flagships first (in the order of the Flagship work cards), then the newest, then the rest
  var flagKeys=[].slice.call(document.querySelectorAll('.flag-grid > li > a')).map(function(a){return a.dataset.project||a.getAttribute('href')});
  var flagItems=flagKeys.map(function(k){return items.filter(function(it){return it.key===k||it.href===k})[0]}).filter(Boolean);
  var others=items.filter(function(it){return flagItems.indexOf(it)<0});
  others=others.filter(function(it){return it.isNew}).concat(others.filter(function(it){return !it.isNew}));
  var nNew=others.filter(function(it){return it.isNew}).length;var pick=flagItems.concat(nNew&&flagItems.length?others.slice(0,nNew):others).slice(0,10);
  var rows=pick.map(function(it,i){
    var sep=(i===0&&flagItems.length)?'<li class="sep">Flagship work</li>':(i===flagItems.length&&flagItems.length)?'<li class="sep">'+(nNew?'Newest':'More work')+'</li>':'';
    return sep+'<li'+(i<flagItems.length?' class="flag"':'')+'><a href="'+esc(it.href)+'" style="--fc:'+it.f.c+';transition-delay:'+(0.05*i).toFixed(2)+'s"><span class="p">'+(i+1<10?'0':'')+(i+1)+'</span><span class="bar"></span><span class="n">'+esc(it.name)+'</span><span class="t">'+esc(it.f.n)+'</span></a></li>'}).join('');
  var legend=Object.keys(FIELDS).map(function(k){return '<span style="--fc:'+FIELDS[k].c+'"><i></i>'+FIELDS[k].n+'</span>'}).join('');
  tw.innerHTML='<header>Research index<span>Selected work</span></header><div class="legend">'+legend+'</div><div class="sub"><span>No.</span><span>Project</span><span>Field</span></div><ol>'+rows+'</ol><footer><span>'+items.length+' projects</span><a href="#research">See all →</a></footer>';
  top.appendChild(tw);

  // 4. Ticker of every project, dotted by field
  var tk=el('div');tk.id='f1-ticker';tk.setAttribute('aria-label','All projects');
  var run=items.map(function(it){return '<a href="'+esc(it.href)+'" style="--fc:'+it.f.c+'">'+esc(it.name)+'<small>'+esc(it.tag)+'</small></a>'}).join('');
  tk.innerHTML='<b>Project list</b><div class="run">'+run+'<span aria-hidden="true" style="display:contents">'+run.replace(/<a /g,'<a tabindex="-1" ')+'</span></div>';
  top.parentNode.insertBefore(tk,top.nextSibling);

  // 5. Stats panel under the intro
  var copy=home.querySelector('.home-copy');
  if(copy){var live=items.filter(function(it){return /live/i.test(it.tag)}).length;
    var sp=el('div');sp.id='f1-stats';
    sp.innerHTML='<div><b>'+items.length+'</b><small>Projects</small></div>'+(live?'<div><b>'+live+'</b><small>Live projects</small></div>':'')+'<div><b>4</b><small>Fields</small></div><div><b>2026–28</b><small>JHU MSE</small></div>';
    var act=copy.querySelector('.hero-actions');copy.insertBefore(sp,act||null)}

  // 8. Statistics formulas rising through the hero and the logo intro, plus a live formula readout
  (function(){var FM=window.F1_FORMULAS;if(!FM||!FM.items||!FM.items.length)return;
    var holder=el('div');holder.innerHTML=FM.defs;document.body.appendChild(holder.firstChild);
    var items=FM.items,phone=matchMedia('(max-width:600px)').matches;
    // readout: one formula at a time slides up into place
    if(body){var ro=el('div');ro.id='f1-readout';ro.setAttribute('aria-hidden','true');
      ro.innerHTML='<span class="k">Toolkit</span><span class="win"></span>';
      var sub=body.querySelector('.cine-sub');body.insertBefore(ro,sub?sub.nextSibling:null);
      var win=ro.querySelector('.win'),ri=0;
      function next(){var f=items[ri%items.length],c=el('span','fx','<span class="eq">'+f.s+'</span><small>'+esc(f.l)+'</small>');
        var old=win.querySelector('.fx.in');win.appendChild(c);void c.offsetWidth;c.style.setProperty('--fc',cols[ri++%4]);c.classList.add('in');
        if(old){old.classList.remove('in');old.classList.add('out');setTimeout(function(){old.remove()},700)}}
      next();if(!reduce)setInterval(function(){if(!document.hidden)next()},3200)}
    if(reduce)return;
    // rising field
    // A formula only rises where it will not cross text, the logo or the index: free horizontal gaps are measured each time
    function field(host,max,cls,avoid,every){if(!host)return;var lay=el('div','f1-math'+(cls?' '+cls:''));lay.setAttribute('aria-hidden','true');host.insertBefore(lay,host.firstChild);
      var on=false,live=0,k=Math.floor(Math.random()*items.length);
      if('IntersectionObserver' in window){new IntersectionObserver(function(en){on=en[0].isIntersecting}).observe(host)}else on=true;
      var pool=[];for(var q=0;q<max;q++){var d0=el('div','fm');d0.innerHTML='<span class="eq"></span><small></small>';d0.style.display='none';lay.appendChild(d0);
        d0.addEventListener('animationend',function(){this.style.display='none';this.busy=false;live--});pool.push(d0)}
      function gaps(w){var hr=host.getBoundingClientRect(),W=hr.width,pad=12,iv=[[pad,W-pad]];
        avoid().concat(pool.filter(function(p){return p.busy})).forEach(function(n){if(!n)return;var r=n.getBoundingClientRect();if(!r.width)return;var a=r.left-hr.left-14,b=r.right-hr.left+14,out=[];
          iv.forEach(function(g){if(b<=g[0]||a>=g[1])out.push(g);else{if(a>g[0])out.push([g[0],a]);if(b<g[1])out.push([b,g[1]])}});iv=out});
        return iv.filter(function(g){return g[1]-g[0]>=w})}
      function spawn(){if(!on||document.hidden||live>=max)return;var d=null;for(var q=0;q<pool.length;q++)if(!pool[q].busy){d=pool[q];break}if(!d)return;
        var f=items[k%items.length],hot=Math.random()<.28,sc=0.75+Math.random()*0.5;
        d.className='fm'+(hot?' hot':'');d.style.setProperty('--fc',cols[k%4]);d.firstChild.innerHTML=f.s;d.lastChild.textContent=f.l;d.style.setProperty('--s',sc.toFixed(2));
        d.style.visibility='hidden';d.style.animationName='none';d.style.display='';var w=d.offsetWidth*sc+6;
        var g=gaps(w);if(!g.length){d.style.display='none';d.style.visibility='';k++;return}
        var gg=g[Math.floor(Math.random()*g.length)];d.style.left=(gg[0]+Math.random()*(gg[1]-gg[0]-w)).toFixed(0)+'px';
        k++;d.busy=true;live++;d.style.visibility='';d.style.animationDuration=(7+Math.random()*5).toFixed(1)+'s';void d.offsetWidth;d.style.animationName=''}
      for(var i=0;i<Math.ceil(max/2);i++)setTimeout(spawn,i*every*0.6);
      setInterval(spawn,every)}
    var heroText=function(){return [].slice.call(top.querySelectorAll('.cine-body>*')).concat([document.getElementById('f1-tower')])};
    var logoArea=function(){return [document.querySelector('.float-logo .silver-logo'),intro&&intro.querySelector('.intro-cue')]};
    // phones: the screen is all text, so formulas stay in the Toolkit readout only
    if(!phone){field(top,4,'',heroText,2600);if(!R.classList.contains('has-film'))field(intro,7,'intro',logoArea,1400)}
  })();

  // Pause each part's animation while it is off screen
  if('IntersectionObserver' in window){[['.logo-intro','f1-off-intro'],['#top','f1-off-hero']].forEach(function(p){var n=document.querySelector(p[0]);if(!n)return;
    new IntersectionObserver(function(en){R.classList.toggle(p[1],!en[0].isIntersecting)},{rootMargin:'80px'}).observe(n)})}

})();
