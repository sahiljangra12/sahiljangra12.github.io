// Research projects keep analysis settings and aggregate results only.
// All calculations use the current parsed table, including visible edits.
const StudioProjects = (() => {
  const methods = {summary:'Summary', pearson:'Pearson correlation', ols:'Linear regression', welch:'Welch t-test', anova:'One-way ANOVA'};
  const grouped = m => ['welch','anova'].includes(m);
  function check(ok,message) { if (!ok) throw Error(message); }
  function calculate(table,s) {
    const {method:m,y,x}=s;
    check(Object.hasOwn(methods,m),'Unknown analysis.');
    function column(name,kind) {
      const matches=table.cols.filter(c=>c.name===name);
      check(matches.length===1 && matches[0].kind===kind,'Missing, ambiguous or changed column — '+name+' ('+kind+').');
      return matches[0];
    }
    const a=column(y,'num'), b=m==='summary'?null:column(x,s.kind);
    check(!b || (x!==y && (grouped(m)?['num','cat']:['num']).includes(b.kind)),'Choose two different compatible columns.');
    const Y=[], X=[], groups=new Map(), warnings=[];
    for(let i=0;i<table.n;i++) {
      const v=a.v[i], u=b?.v[i];
      if(!Number.isFinite(v) || (b && (b.kind==='num'?!Number.isFinite(u):u==null))) continue;
      Y.push(v);
      if(grouped(m)){
        const k=String(u);
        if(!groups.has(k)) groups.set(k,[]);
        groups.get(k).push(v);
      } else if(b) X.push(u);
    }
    const n=Y.length, labels=[...groups.keys()].sort(), A=labels.map(k=>groups.get(k));
    check(n>=(m==='summary'?2:4),'Too few complete rows for '+y+'.');
    if(s.labels) check(JSON.stringify(labels)===JSON.stringify(s.labels),'Group labels changed for '+x+'. Review the groups and start a new baseline.');
    const metrics={Rows:n,Excluded:table.n-n};
    if(metrics.Excluded) warnings.push('Incomplete rows excluded. Check for systematic missingness.');
    const sorted=Y.slice().sort((a,b)=>a-b), q=p=>Stats.quantile(sorted,p), width=q(.75)-q(.25);
    const low=q(.25)-1.5*width, high=q(.75)+1.5*width; const unusual=Y.filter(v=>v<low || v>high).length;
    if(unusual) warnings.push(unusual+' outcome values outside 1.5 IQR fences were retained.');
    if(m==='summary') {
      Object.assign(metrics,{Mean:Stats.mean(Y),SD:Math.sqrt(Stats.variance(Y)),Median:q(.5),Q1:q(.25),Q3:q(.75),Minimum:sorted[0],Maximum:sorted[n-1]});
    } else if(grouped(m)){
      check(A.length>=2 && A.length<=(m==='welch'?2:12) && A.every(g=>g.length>=2),'Use '+(m==='welch'?'two':'2–12')+' groups with at least two observations each.');
      if(A.some(g=>g.length<10)) warnings.push('Small group. Check distributions before inference.');
      A.forEach((g,i)=>{metrics['Group '+(i+1)+' size']=g.length;metrics['Group '+(i+1)+' mean']=Stats.mean(g);});
      if(m==='welch'){
        const w=Stats.welch(...A);
        Object.assign(metrics,{'Mean difference (1 − 2)':w.diff,'95% lower':w.lo,'95% upper':w.hi,t:w.t,df:w.df,p:w.p,"Hedges g":w.hedgesG});
      } else {
        const z=Stats.anova(A);
        Object.assign(metrics,{F:z.F,df1:z.df1,df2:z.df2,p:z.p,'Eta squared':z.eta2});
        warnings.push('Classical ANOVA assumes comparable group variances.');
      }
    } else {
      check(Stats.variance(X)>0 && Stats.variance(Y)>0,'Constant columns cannot be used for association.');
      if(m==='pearson'){
        const z=Stats.pearson(X,Y);
        check(Math.abs(z.r)<1,'Perfect association. Check for duplicate or derived columns before inference.');
        Object.assign(metrics,{r:z.r,'95% lower':z.lo,'95% upper':z.hi,p:z.p});
      } else {
        const center=Stats.mean(X), scale=Math.sqrt(Stats.variance(X)), Z=X.map(v=>(v-center)/scale);
        const fit=Stats.ols(Y,[Z]), c=fit.coef[1];
        check(fit.ssr>1e-14*fit.sst,'Near-perfect fit. Check for data leakage before inference.');
        Object.assign(metrics,{Slope:c.b/scale,'95% lower':c.lo/scale,'95% upper':c.hi/scale,Intercept:fit.coef[0].b-center*c.b/scale,'R squared':fit.r2,p:c.p});
        const bp=Stats.breuschPagan(fit.resid,[Z]).p;
        if(Number.isFinite(bp)) metrics['Variance test p']=bp;
        if(!Number.isFinite(bp)||bp<.05) warnings.push('Residual variance may be uneven or untestable. Review classical intervals.');
      }
      warnings.push('Check linearity and influential points. Association does not establish causation.');
    }
    check(Object.values(metrics).every(Number.isFinite),'Undefined estimate. Check variation, scale and sample size.');
    return {labels,metrics,warnings,X:grouped(m)?A:X,Y};
  }
  if(typeof document==='undefined') return {calculate};
  const key='studio-research-v1';
  const node=(tag,t='')=>{const e=document.createElement(tag);e.textContent=t;return e;};
  const by=id=>document.getElementById('pr-'+id);
  const [list,title,method,y,x,out,msg]=['list','title','method','y','x','output','message'].map(by);
  const fmt=v=>Number.isFinite(v)?String(+v.toPrecision(6)):'—';
  let draft=[],redo=[],runs=[],active='',latest=null;
  const read=()=>JSON.parse(localStorage.getItem(key)||'[]');
  const guard=fn=>()=>{msg.textContent='';try{fn();}catch(e){msg.textContent=e.message||'Could not complete this step.';}};
  function menu(){
    list.replaceChildren(new Option('New project',''));
    try{for(const p of read()) list.add(new Option(p.title,p.id));}catch{msg.textContent='Browser storage unavailable.';}
    list.value=active;
  }
  function fields(){
    x.closest('label').hidden=method.value==='summary';
    const options=(grouped(method.value)?groupers():nums()).filter(c=>c.name!==y.value);
    x.replaceChildren(...options.map(c=>new Option(c.name,c.name)));
  }
  function versions(){
    const versions=by('version');
    versions.replaceChildren(...runs.map((r,i)=>new Option(r.file+' · '+r.date,i)));
    versions.selectedIndex=runs.length-1;
    versions.closest('label').hidden=!runs.length;
  }
  function steps(){
    by('steps').replaceChildren(...draft.map(s=>node('li',label(s))));
    by('undo').disabled=!draft.length;by('redo').disabled=!redo.length;
    by('delete').hidden=!active;
    by('run').textContent=active?'Rerun on current table':'Run project';
  }
  function reset(){
    if(!T)return;
    latest=null;out.replaceChildren();msg.textContent='';
    y.replaceChildren(...nums().map(c=>new Option(c.name,c.name)));
    fields();menu();versions();steps();
  }
  function choose(){
    active=list.value;
    const p=active && read().find(p=>p.id===active);
    title.value=p?.title||'';draft=p?.steps||[];runs=p?.runs||[];redo=[];
    reset();
    if(runs.length) msg.textContent='Last saved run on '+runs.at(-1).file+' · '+runs.at(-1).date+'. Rerun to compare.';
  }
  function edit(){
    active='';runs=[];latest=null;out.replaceChildren();list.value='';versions();steps();
    msg.textContent='Edited settings start a new baseline.';
  }
  function label(s){return methods[s.method]+' · '+s.y+(s.x?' by '+s.x:'');}
  function add(){
    check(draft.length<20,'Maximum 20 steps per project.');
    const s={method:method.value,y:y.value,x:method.value==='summary'?'':x.value};
    s.kind=T.cols.find(c=>c.name===s.x)?.kind;
    check(s.y && (s.method==='summary'||s.x),'Select compatible columns first.');
    check(!draft.some(d=>d.method===s.method&&d.y===s.y&&d.x===s.x),'Already included.');
    draft.push(s);redo=[];edit();
  }
  function run(){
    if(!draft.length)add();
    latest=null;out.replaceChildren();
    const full=draft.map(s=>calculate(T,s));
    const results=full.map(({metrics,warnings,labels})=>({metrics,warnings,labels}));
    const current={date:new Date().toISOString(),file:T.name,results};
    const previous=runs[by('version').selectedIndex], lastDate=runs.at(-1)?.date;
    latest={current,full,previous};
    const intro=[T.name+' · '+current.date,'Each step uses complete rows from the current table. Verify units, independence and sampling before interpreting unadjusted tests. Intervals are 95%.'];
    out.append(node('p',intro[0]),node('p',intro[1]));
    if(previous)out.append(node('p','Compared with '+previous.file+' · '+previous.date+'. Differences are descriptive.'));
    results.forEach(({metrics,warnings,labels},i)=>{
      const prior=previous?.results[i], s=draft[i];
      out.append(node('h3',label(s)));
      const interpretation={
        summary:'The mean was '+fmt(metrics.Mean)+' and the median was '+fmt(metrics.Median)+'. SD uses the sample denominator.',
        pearson:'The linear correlation was '+fmt(metrics.r)+'. The interval uses the Fisher transformation.',
        ols:'A one-unit increase in the predictor corresponded to a fitted change of '+fmt(metrics.Slope)+' in the outcome. Ordinary least squares includes an intercept and uses classical standard errors. The variance test uses the studentized Breusch–Pagan statistic.',
        welch:'The first group mean minus the second was '+fmt(metrics['Mean difference (1 − 2)'])+'. The two-sided test permits unequal variances.',
        anova:'Group membership accounted for '+fmt(100*metrics['Eta squared'])+'% of observed variation. The overall test does not identify individual group differences.'
      };
      out.append(node('p',interpretation[s.method]));
      labels.forEach((k,j)=>out.append(node('div','Group '+(j+1)+' · '+k)));
      const table=node('table'), row=values=>{const tr=table.insertRow();values.forEach(v=>tr.insertCell().textContent=v);};
      row(prior?['Measure','Current','Previous','Change']:['Measure','Current']);
      for(const [name,v] of Object.entries(metrics)){
        const old=prior?.metrics[name];
        row(prior?[name,fmt(v),fmt(old),fmt(v-old)]:[name,fmt(v)]);
      }
      const wrap=node('div');wrap.className='tablewrap';wrap.append(table);out.append(wrap);
      warnings.forEach(w=>out.append(node('p',(prior&&!prior.warnings.includes(w)?'New warning · ':'Review · ')+w)));
      if(!grouped(s.method) && full[i].X.length)plot(full[i],s);
    });
    latest.report=Array.from(out.children).filter(e=>e.tagName!=='BUTTON').map(e=>e.innerText).join('\n\n');
    for(const ext of ['md','tex','ipynb','py','json','doc','pdf']){
      const btn=node('button',({ipynb:'Notebook',py:'Python',json:'Results JSON',pdf:'Print / PDF',md:'Markdown',tex:'LaTeX',doc:'Word'})[ext]);
      btn.className='ghost';btn.onclick=guard(()=>download(ext));out.append(btn);
    }
    out.append(node('p','Python and notebook exports include complete values for the selected variables. Keep them private.'));
    const save=node('button','Save this version');save.className='ghost';
    save.onclick=guard(()=>{
      check(by('title').value.trim(),'Name your project first.');
      check(document.getElementById('keep-history').checked,'Enable browser history to save projects.');
      const all=read(),id=active||crypto.randomUUID();
      if(active)check(all.find(p=>p.id===active)?.runs.at(-1)?.date===lastDate,'Project changed. Select it again.');
      const next=[...runs,current].slice(-10);
      const specs=draft.map((s,i)=>({...s,labels:results[i].labels}));
      localStorage.setItem(key,JSON.stringify([{id,title:title.value.trim(),steps:specs,runs:next},...all.filter(p=>p.id!==id)]));
      active=id;runs=next;draft=specs;menu();versions();steps();save.disabled=true;save.textContent='Version saved';
    });out.prepend(save);
  }
  function plot({X,Y,metrics},s){
    const c=node('canvas');c.width=900;c.height=390;c.style.width='100%';
    c.setAttribute('aria-label',s.y+' versus '+s.x+' · scatter plot');
    const ctx=c.getContext('2d'), min=a=>a.reduce((u,v)=>Math.min(u,v)),max=a=>a.reduce((u,v)=>Math.max(u,v));
    const l=min(X),r=max(X),b=min(Y),t=max(Y);
    const px=v=>110+750*(v-l)/(r-l),py=v=>310-260*(v-b)/(t-b);
    const toggle=node('button','Switch point size');toggle.className='ghost';
    let radius=4;
    function paint(){
      ctx.fillStyle='white';ctx.fillRect(0,0,900,390);
      ctx.fillStyle='#173651';ctx.font='18px sans-serif';
      ctx.fillText(s.y,110,27,650);ctx.fillText(s.x,420,377,435);
      ctx.fillText(fmt(l),100,340);ctx.fillText(fmt(r),790,340,100);
      ctx.fillText(fmt(b),5,310,94);ctx.fillText(fmt(t),5,55,94);
      ctx.fillStyle='#177a9e88';
      for(let i=0;i<X.length;i++)ctx.fillRect(px(X[i])-radius/2,py(Y[i])-radius/2,radius,radius);
      if(s.method==='ols'){
        ctx.save();ctx.beginPath();ctx.rect(110,50,750,260);ctx.clip();
        ctx.strokeStyle='#c14b28';ctx.lineWidth=3;ctx.beginPath();
        for(const v of [l,r])ctx.lineTo(px(v),py(metrics.Intercept+metrics.Slope*v));
        ctx.stroke();ctx.restore();
      }
    }
    toggle.onclick=()=>{radius=radius===4?8:4;paint();};paint();
    const png=node('button','Save PNG');png.className='ghost';
    png.onclick=()=>c.toBlob(blob=>saveBlob(blob,'relationship.png'));
    out.append(c,toggle,png);
  }
  function python(){
    const data=latest.full.map(({X,Y},i)=>[draft[i].method,X,Y]);
    // Only normalized numeric data or arrays of numeric groups become Python literals.
    return ['# Selected complete values in project order. Requires NumPy and SciPy >= 1.11.',...draft.map((s,i)=>'# '+JSON.stringify([i+1,label(s),latest.full[i].labels])),'import numpy as np','from scipy import stats','jobs = '+JSON.stringify(data),
      'for method, x, y in jobs:',
      '    print(method, "n =", len(y))',
      '    if method == "summary": print(np.mean(y), np.std(y, ddof=1), np.percentile(y,[0,25,50,75,100]))',
      '    if method == "pearson":',
      '        r = stats.pearsonr(x,y)',
      '        print(r, r.confidence_interval())',
      '    if method == "ols":',
      '        f = stats.linregress(x,y)',
      '        h = stats.t.ppf(.975,len(y)-2)*f.stderr',
      '        print(f, f.slope-h, f.slope+h, f.rvalue**2)',
      '        e2 = (np.asarray(y)-f.intercept-f.slope*np.asarray(x))**2',
      '        if np.ptp(e2): print("Variance test p",stats.chi2.sf(len(y)*stats.pearsonr(x,e2).statistic**2,1))',
      '    if method in ("welch","anova"):',
      '        print([(len(g), np.mean(g)) for g in x])',
      '    if method == "welch":',
      '        w=stats.ttest_ind(*x,equal_var=False)',
      '        a,b=x',
      '        d=np.mean(a)-np.mean(b)',
      '        pooled=np.sqrt(sum((len(g)-1)*np.var(g,ddof=1) for g in x)/(len(y)-2))',
      '        print(w,w.confidence_interval(),d,d/pooled*(1-3/(4*len(y)-9)))',
      '    if method == "anova":',
      '        print(stats.f_oneway(*x),sum(len(g)*(np.mean(g)-np.mean(y))**2 for g in x)/np.sum((y-np.mean(y))**2))'
    ].join('\n');
  }
  function download(ext){
    const report=(title.value.trim()||'Research project')+'\n'+latest.report;
    let data=report,type='text/plain';
    if(ext==='json') data=JSON.stringify({steps:draft,run:latest.current,previous:latest.previous,history:runs},null,2);
    if(ext==='py') data=python();
    if(ext==='ipynb') data=JSON.stringify({nbformat:4,nbformat_minor:4,metadata:{kernelspec:{name:'python3',display_name:'Python 3',language:'python'}},cells:[{cell_type:'code',metadata:{},execution_count:null,outputs:[],source:python()}]});
    if(ext==='tex'){
      const slash=String.fromCharCode(92);
      const escaped=Array.from(report,ch=>'#$%&_{}'.includes(ch)?slash+ch:ch===slash?slash+'textbackslash{}':ch==='~'?slash+'textasciitilde{}':ch==='^'?slash+'textasciicircum{}':ch).join('');
      data=['% Compile with LuaLaTeX','\\documentclass{article}','\\usepackage{fontspec}','\\begin{document}','\\raggedright',escaped.replaceAll('\n','\n\n').replaceAll('\t',' \\quad '),'\\end{document}'].join('\n');
    }
    if(ext==='pdf'||ext==='doc'){
      const doc=document.implementation.createHTMLDocument('Research results');
      doc.body.append(node('h1',title.value||'Research project'));
      doc.head.append(node('style','body{font:15px system-ui;color:#183144}table{width:100%;border-collapse:collapse}td{padding:6px;border-bottom:1px solid #ddd}tr:first-child{font-weight:bold}h3{break-after:avoid}img{width:95%}'));
      for(const e of out.children){
        if(e.tagName==='BUTTON'||e.textContent.startsWith('Python and notebook'))continue;
        if(e.tagName==='CANVAS'){const img=node('img');img.src=e.toDataURL();doc.body.append(img);}
        else doc.body.append(e.cloneNode(true));
      }
      if(ext==='pdf'){
        const w=window.open('','_blank');check(w,'Allow the print window.');
        w.opener=null;w.document.documentElement.replaceChildren(doc.head,doc.body);
        Promise.all(Array.from(w.document.images,i=>i.decode())).then(()=>w.print());return;
      }
      type='application/msword';data='\ufeff'+doc.documentElement.outerHTML;
    }
    saveBlob(new Blob([data],{type}),'studio-project.'+ext);
  }
  for(const [id,name] of Object.entries(methods))method.add(new Option(name,id));
  by('version').onchange=guard(run);
  method.onchange=y.onchange=fields;list.onchange=guard(choose);
  by('add').onclick=guard(add);by('run').onclick=guard(run);
  by('undo').onclick=()=>{redo.push(draft.pop());edit();};
  by('redo').onclick=()=>{draft.push(redo.pop());edit();};
  by('delete').onclick=guard(()=>{
    if(confirm('Delete this project and its saved results from this browser?')){
      localStorage.setItem(key,JSON.stringify(read().filter(p=>p.id!==active)));list.value='';choose();
    }
  });
  new MutationObserver(reset).observe(document.getElementById('filebar'),{childList:true});
  return {calculate};
})();
if(typeof module!=='undefined')module.exports=StudioProjects;
