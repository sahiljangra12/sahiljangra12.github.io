// Pure calculation shared by the browser worker and the downloadable Node replay.
function studioStudy(input) {
  "use strict";
  const {target,features,split,key,binary,positive,seed}=input;
  const fail = m => {throw Error(m)};
  const mean = a => a.reduce((s,x)=>s+x,0)/a.length;
  const sumsq = a => a.reduce((s,x)=>s+x*x,0);
  const unique = a => Array.from(new Set(a));
  const range = n => Array.from({length:n},(_,i)=>i);
  if(!features.length || features.length>12) fail("Select between 1 and 12 predictors.");
  if(features.some(f=>f.name===target.name || f.name===key?.name)) fail("Remove the outcome or split key from the predictors.");
  const rows=[],seen=new Set();
  let missing=0,duplicates=0,state=seed;
  for(let i=0;i<target.v.length;i++){
    if(target.v[i]==null){missing++;continue}
    if(key && key.v[i]==null) fail("The split key has missing values. Choose a complete key first.");
    const signature=JSON.stringify([target.v[i],key?.v[i],...features.map(f=>f.v[i])]);
    if(seen.has(signature))duplicates++;
    seen.add(signature);rows.push(i);
  }
  if(rows.length<40)fail("Use at least 40 rows with known outcomes. Explore the table descriptively for now.");
  const levels=unique(rows.map(i=>target.v[i]));
  if(binary && (levels.length!==2 || !levels.includes(positive))) fail("Classification requires two classes and a positive class.");
  if(!binary && (!target.numeric || levels.length<2)) fail("Choose a varying numeric outcome for regression.");
  const y=i=>binary?Number(target.v[i]===positive):target.v[i];
  const shuffle=a=>{for(let i=a.length-1;i>0;i--){state=(Math.imul(state,1664525)+1013904223)>>>0;const j=Math.floor(state/4294967296*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a};
  // Keep exact model-row copies together even with random splitting.
  const groups=new Map();
  for(const i of rows){
    const k=key?key.v[i]:JSON.stringify([target.v[i],...features.map(f=>f.v[i])]);
    if(!groups.has(k))groups.set(k,[]);
    groups.get(k).push(i);
  }
  let blocks=Array.from(groups.values());
  if(blocks.length<8)fail("Use at least eight distinct groups, dates or independent observations.");
  const temporal=split==="time";
  if(temporal) blocks.sort((a,b)=>key.v[a[0]]-key.v[b[0]]);
  else shuffle(blocks);
  const cut=Math.floor(blocks.length*.8),dev=blocks.slice(0,cut),train=dev.flat(),test=blocks.slice(cut).flat();
  if(train.length<24 || test.length<5)fail("This split leaves too few rows. Use more data or review the group sizes.");
  const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
  const sigmoid=z=>1/(1+Math.exp(-Math.max(-35,Math.min(35,z))));
  // No validation or test values are used in imputation, encoding or fitting.
  function prepare(ids){
    const yy=ids.map(y),mu=mean(yy),center=yy.map(v=>v-mu),ss=sumsq(center);
    if(!ss || (binary && Math.min(mu,1-mu)*ids.length<1.99))fail("A training fold lacks outcome variation. Collect more observations in each class or time period.");
    const cols=[],skipped=[];
    function add(label,read,unit){
      const raw=ids.map(read),avg=mean(raw),d=raw.map(v=>v-avg),sd=Math.sqrt(sumsq(d)/ids.length);
      if(!(sd>0))return;
      const corr=dot(d,center)/Math.sqrt(sumsq(d)*ss);
      if(Math.abs(corr)>.999999999)fail("Potential leakage. "+label+" reproduces the outcome in training. Remove it and verify when it becomes available.");
      cols.push({label,avg,sd,read,unit,corr});
    }
    for(const f of features){
      const available=ids.map(i=>f.v[i]).filter(v=>v!=null);
      const before=cols.length;
      if(!f.numeric && binary){
        const levels=unique(ids.map(i=>f.v[i]));
        if(levels.length<=10 && levels.every(k=>unique(ids.filter(i=>f.v[i]===k).map(y)).length===1))
          fail("Potential leakage. "+f.name+" perfectly separates the classes. Remove it and check its timing.");
      }
      if(f.numeric && available.length){
        available.sort((a,b)=>a-b);
        const mid=(available.length-1)/2,med=(available[Math.floor(mid)]+available[Math.ceil(mid)])/2;
        add(f.name,i=>f.v[i]??med,{median:med});
      }else if(!f.numeric){
        const cats=unique(ids.map(i=>f.v[i]));
        if(cats.length<=10){
          // Reference is the first observed category. Unseen categories use that reference.
          for(const k of cats.slice(1))add(f.name+" = "+(k??"(missing)"),i=>Number(f.v[i]===k),{reference:cats[0],category:k});
        }
      }
      if(before===cols.length)skipped.push(f.name);
    }
    if(!cols.length) fail("No usable predictors in a training fold. Choose varying numbers or categories with up to ten levels.");
    const p=cols.length+1;
    if(p>31 || p*p*ids.length>10000000)fail("Too many encoded predictors for this device budget. Select fewer columns.");
    const vector=i=>[1,...cols.map(c=>(c.read(i)-c.avg)/c.sd)];
    return {cols,skipped,mu,p,vector,X:ids.map(vector),yy};
  }
  function model(data,lambda){
    const {p,mu,vector,X,yy}=data;
    if(lambda===null)return {predict:()=>mu,beta:[]};
    const beta=range(p).map(()=>0);
    beta[0]=binary?Math.log(mu/(1-mu)):mu;
    for(let iteration=0;iteration<(binary?40:1);iteration++){
      const mat=range(p).map(()=>new Float64Array(p+1));
      for(let r=0;r<X.length;r++){
        const x=X[r],z=dot(x,beta),v=binary?sigmoid(z):z,w=binary?v*(1-v):1;
        for(let j=0;j<p;j++){
          mat[j][p]+=x[j]*(yy[r]-v);
          for(let k=0;k<p;k++)mat[j][k]+=x[j]*x[k]*w;
        }
      }
      for(let j=1;j<p;j++){mat[j][j]+=lambda;mat[j][p]-=lambda*beta[j]}
      // Positive ridge penalty makes this normal system positive definite.
      for(let j=0;j<p;j++){
        const scale=mat[j][j];
        if(!(scale>1e-12))fail("Unstable fit. Review extreme values and redundant predictors.");
        for(let k=j;k<=p;k++)mat[j][k]/=scale;
        for(let i=0;i<p;i++)if(i!==j){
          const a=mat[i][j];for(let k=j;k<=p;k++)mat[i][k]-=a*mat[j][k];
        }
      }
      let change=0;
      for(let j=0;j<p;j++){beta[j]+=mat[j][p];change=Math.max(change,Math.abs(mat[j][p]))}
      if(change<1e-7)break;
      if(iteration===39)fail("Logistic model did not converge. Check for separation or simplify inputs.");
    }
    return {beta,predict:i=>{const z=dot(vector(i),beta);return binary?sigmoid(z):z}};
  }
  const score=(ids,m)=>mean(ids.map(i=>(y(i)-m.predict(i))**2));
  const folds=range(3).map(j=>{
    if(temporal){
      const a=Math.floor(cut*(j+1)/4),b=Math.floor(cut*(j+2)/4);
      return [dev.slice(0,a).flat(),dev.slice(a,b).flat()];
    }
    return [dev.filter((_,i)=>i%3!==j).flat(),dev.filter((_,i)=>i%3===j).flat()];
  });
  const candidates=[null,1,10,100].map(lambda=>({lambda,loss:[]}));
  for(const [fit,val] of folds){
    const data=prepare(fit);
    for(const c of candidates)c.loss.push(score(val,model(data,c.lambda)));
  }
  for(const c of candidates)c.cv=mean(c.loss);
  const best=candidates.reduce((a,b)=>a.cv<=b.cv?a:b);
  const data=prepare(train),chosen=model(data,best.lambda);
  const baseline=score(test,model(data,null)),loss=score(test,chosen);
  const predictions=test.map(i=>({row:i+1,actual:y(i),prediction:chosen.predict(i)}));
  const err=predictions.map(p=>p.prediction-p.actual),avg=mean(test.map(y)),total=sumsq(test.map(i=>y(i)-avg));
  const confusion={tp:0,fp:0,tn:0,fn:0};
  if(binary)for(const p of predictions)confusion[p.actual?(p.prediction>=.5?"tp":"fn"):(p.prediction>=.5?"fp":"tn")]++;
  if(![loss,baseline,...candidates.map(c=>c.cv)].every(Number.isFinite))fail("Numeric overflow. Rescale large values before fitting.");
  // A separate exploratory fit. Never use holdout labels to choose features or estimate coefficients.
  let associations=null;
  const clusters=split==="group"?unique(train.map(i=>key.v[i])).length:null;
  if(!binary && !temporal && train.length>=Math.max(30,data.p*5) && (!clusters || clusters>=10)){
    try {
      const fit=Stats.ols(data.yy,data.cols.map((_,j)=>data.X.map(x=>x[j+1])),{
        names:data.cols.map(c=>c.label),cov:clusters?"cluster":"HC1",groups:clusters?train.map(i=>key.v[i]):undefined
      });
      const terms=fit.coef.slice(1).map(({name,b,lo,hi,p},i)=>{
        const scale=data.cols[i].sd;
        return {name,b:b/scale,lo:lo/scale,hi:hi/scale,p,reference:data.cols[i].unit.reference};
      });
      if(fit.ssr>1e-12 && terms.every(t=>[t.b,t.lo,t.hi,t.p].every(Number.isFinite)))associations={terms,cov:fit.cov,clusters};
    }catch{ /* Singular designs still have a regularized predictive fit. */ }
  }
  return {associations,version:1,seed,train:train.map(i=>i+1),predictions,missing,duplicates,foldSizes:folds.map(([a,b])=>[a.length,b.length]),
    candidates,lambda:best.lambda,baseline,loss,mae:mean(err.map(Math.abs)),r2:total?1-err.length*loss/total:null,confusion,
    trainMean:data.mu,intercept:chosen.beta[0]??null,skipped:data.skipped,
    coefficients:data.cols.map(({read,...c},i)=>({...c,beta:chosen.beta[i+1]??null})),
    missingInputs:features.map(f=>({name:f.name,n:rows.filter(i=>f.v[i]==null).length})),
    testStart:temporal?key.v[test[0]]:null,trainEnd:temporal?key.v[train[train.length-1]]:null};
}

// Same review for a suggested task and a free-form question.
const Analyst = (() => {
  const wants=q=>/\b(predict(?:ion|ive|ing|ors)?|forecast(?:ing)?|classif(?:y|ication)|model(?:s|ling|ing)?|linear regression|logistic regression|run a full analysis|what best explains|analy[sz]e (?:my |this |the )?(?:dataset|data|table)|factors (?:associated with|affecting|influencing))\b/i.test(q);
  const clean=v=>v==null||Number.isNaN(v)?null:v;
  const fmt=n=>n==null?"undefined":String(+n.toPrecision(4));
  const title=s=>String(s).replace(/[\x00-\x1f*_<>`[\]#|\\]/g," ").slice(0,100);
  const risk=c=>c.p.idLike||/(^|[ _-])(id|uuid|serial|identifier|index|phone|email|name|address|ssn|outcome|target|label|future|post|after|actual|final|result|predicted|prediction)([ _-]|$)/i.test(c.name);
  function review(table,question,hints){
    return new Promise(resolve=>{
      const cols=table.cols,d=el("dialog","memdlg study"),form=el("form"),head=el("div","memhead");
      const close=el("button","ghost","✕");close.type="button";close.setAttribute("aria-label","Cancel analysis");close.onclick=()=>d.close();
      head.append(el("h2","","Plan the analysis"),close);form.append(head);
      form.append(el("p","hint",table.n+" rows · "+cols.length+" columns · "+(table.dup??"Unknown")+" duplicate rows. Runs on this device."));
      function field(label){
        const wrap=el("label","study-field",label),s=el("select");wrap.append(s);form.append(wrap);return s;
      }
      const y=field("Outcome"),kind=field("Task"),pos=field("Positive class"),split=field("Validation"),key=field("Split column");
      y.add(new Option("Select a column",""));
      cols.forEach((c,i)=>{if(c.p.unique>=2&&(c.kind==="num"||c.p.unique===2))y.add(new Option(c.name,i))});
      const norm=s=>" "+s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim()+" ";
      const objective=norm(question.split(/\b(?:using|based on|from|with predictors|given)\b/i)[0]);
      const pick=cols.filter(c=>objective.includes(norm(c.name)) && c.p.unique>=2 && (c.kind==="num"||c.p.unique===2))
        .sort((a,b)=>objective.indexOf(norm(a.name))-objective.indexOf(norm(b.name))||b.name.length-a.name.length)[0];
      // the outcome by meaning when no column is named: the first hint the chat found, or a yes/no column whose name is the
      // word asked about or its opposite ("who will fail" -> passed)
      const OPP={fail:"pass",pass:"fail",lose:"win",win:"lose",stay:"churn",churn:"stay",die:"surviv",surviv:"die",default:"repay",repay:"default"};
      const bin=cols.filter(c=>c.p.unique===2), stems=(question.toLowerCase().match(/[a-z]{4,}/g)||[]).map(w=>w.replace(/(ed|ing|s|ure|ers?)$/,""));
      const byMeaning=!pick&&(bin.find(c=>stems.some(w=>c.name.toLowerCase().includes(w)||(OPP[w]&&c.name.toLowerCase().includes(OPP[w]))))||(hints||[]).find(c=>c&&c.p&&c.p.unique>=2&&(c.kind==="num"||c.p.unique===2)));
      if(pick||byMeaning)y.value=String(cols.indexOf(pick||byMeaning));
      split.add(new Option("Independent rows","random"));split.add(new Option("Keep groups together","group"));split.add(new Option("Later dates for testing","time"));
      if(/forecast|future|over time/i.test(question)||cols.some(c=>c.kind==="date"||c.p.yearLike))split.value="time";
      else if(cols.some(c=>/\bid\b|_id$/i.test(c.name)&&c.p.unique<c.p.n))split.value="group";
      form.append(el("p","hint","Use groups for repeated people or sites. Use time for forecasting. If both matter, validate separately before relying on results."));
      const list=el("fieldset"),warn=el("p","hint"),confirm=el("input"),check=el("label","study-check"),go=el("button","ghost","Run analysis"),error=el("p","hint");
      confirm.type="checkbox";check.append(confirm,"I checked the split and these inputs are known before the outcome.");error.setAttribute("role","alert");
      form.append(list,warn,check,error,go);
      const redraw=()=>{
        confirm.checked=false;error.textContent="";
        list.replaceChildren(el("legend","","Predictors · up to 12"));
        const omitted=[],specific=/\b(using|based on|from|with predictors)\b/i.test(question)&&hints.some(c=>c!==cols[y.value]);
        let n=0;
        cols.forEach((c,i)=>{
          if(c===cols[y.value]||c===cols[key.value])return;
          if(risk(c)||!["cat","num"].includes(c.kind)||!c.p.n||c.p.unique<2||c.p.yearLike){omitted.push(c.name);return}
          const b=el("input"),label=el("label","study-check");b.type="checkbox";b.value=i;
          b.checked=(!specific||hints.includes(c))&&n<12;
          if(b.checked)n++;
          label.append(b,c.name+" · "+(c.kind==="cat"?"category":"number")+(c.missing?" · "+c.missing+" missing":""));list.append(label);
        });
        warn.textContent=(omitted.length?"Excluded by default for type, low variation or leakage risk — "+omitted.slice(0,8).join(", ")+(omitted.length>8?"…":"")+". ":"")+"Remove any derived or later information. Automatic checks cannot detect all leakage.";
      };
      function keys(){
        key.replaceChildren(new Option("Choose a column",""));key.parentNode.hidden=split.value==="random";
        if(split.value!=="random"){
          cols.forEach((c,i)=>{if(c!==cols[y.value]&&(split.value==="group"||c.kind==="date"||c.kind==="num"))key.add(new Option(c.name,i))});
          const idx=cols.findIndex(c=>c!==cols[y.value]&&(split.value==="time"?c.kind==="date"||c.p.yearLike:/\bid\b|_id$/i.test(c.name)&&c.p.unique<c.p.n));
          if(idx>=0)key.value=String(idx);
        }
        redraw();
      }
      let values=[];
      function outcome(){
        const c=cols[y.value];kind.replaceChildren();pos.replaceChildren();values=[];
        if(c?.p.unique===2){
          kind.add(new Option("Binary classification","binary"));
          values=[...new Set(Array.from(c.v,clean).filter(v=>v!=null))].sort();
          values.forEach((v,i)=>pos.add(new Option(String(v),i)));pos.value="1";
        }
        if(c?.kind==="num")kind.add(new Option("Numeric prediction","numeric"));
        pos.parentNode.hidden=kind.value!=="binary";keys();
      }
      kind.onchange=()=>{pos.parentNode.hidden=kind.value!=="binary";confirm.checked=false};
      pos.onchange=list.onchange=()=>{confirm.checked=false};
      y.onchange=outcome;key.onchange=redraw;split.onchange=keys;outcome();
      let answer=null;
      form.onsubmit=e=>{
        e.preventDefault();
        const x=Array.from(list.querySelectorAll(":checked"),b=>+b.value);
        if(table.n>100000)error.textContent="Use up to 100,000 rows per modelling run.";
        else if(!y.value||!kind.value)error.textContent="Choose a numeric or two-class outcome.";
        else if(split.value!=="random"&&!key.value)error.textContent="Select a split column or change validation.";
        else if(!x.length||x.length>12)error.textContent="Choose 1 to 12 predictors.";
        else if(!confirm.checked)error.textContent="Review the inputs and confirm their timing.";
        else{answer={y:+y.value,x,binary:kind.value==="binary",positive:values[pos.value],split:split.value,key:key.value===""?null:+key.value,seed:1729};d.close()}
      };
      d.onclose=()=>{d.remove();resolve(answer)};d.append(form);document.body.append(d);d.showModal();
    });
  }
  /* The same choices the planning form makes, taken automatically so a question gets an answer at once: the outcome named in
     the question, predictors that are not identifiers, outcome proxies or arithmetic copies of the outcome (revenue = units ×
     price), and a test on later dates when there is a date column. Returns null when the outcome is unclear (the form asks). */
  function auto(table,question,hints){
    const cols=table.cols,norm=s=>" "+String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim()+" ";
    const objective=norm(String(question).split(/\b(?:using|based on|from|with predictors|given)\b/i)[0]);
    const usable=c=>c.p.unique>=2&&(c.kind==="num"||c.p.unique===2)&&!c.p.idLike;
    const y=cols.filter(c=>usable(c)&&objective.includes(norm(c.name))).sort((a,b)=>objective.indexOf(norm(a.name))-objective.indexOf(norm(b.name))||b.name.length-a.name.length)[0];
    if(!y||table.n>100000||table.n<40)return null;
    const binary=y.p.unique===2, values=binary?[...new Set(Array.from(y.v,clean).filter(v=>v!=null))].sort():[];
    const date=cols.find(c=>c.kind==="date"&&c.p.n>10), yv=Array.from(y.v,clean);
    const corr=(a,b)=>{let n=0,sa=0,sb=0,saa=0,sbb=0,sab=0;for(let i=0;i<a.length;i++){const x=a[i],z=b[i];if(x==null||z==null||!Number.isFinite(x)||!Number.isFinite(z))continue;n++;sa+=x;sb+=z;saa+=x*x;sbb+=z*z;sab+=x*z;}if(n<10)return 0;const v=(n*saa-sa*sa)*(n*sbb-sb*sb);return v>0?(n*sab-sa*sb)/Math.sqrt(v):0;};
    const specific=/\b(using|based on|from|with predictors|given)\b/i.test(question)&&(hints||[]).some(c=>c!==y);
    let x=cols.filter(c=>c!==y&&c!==date&&!risk(c)&&["cat","num"].includes(c.kind)&&c.p.n&&c.p.unique>=2&&!c.p.yearLike&&(!specific||hints.includes(c)));
    const dropped=[];
    if(!binary){                                                      // arithmetic copies of the outcome are leakage, not predictors
      const nums=x.filter(c=>c.kind==="num"),v=c=>Array.from(c.v,clean);
      for(let i=0;i<nums.length;i++)for(let j=i+1;j<nums.length;j++){const a=v(nums[i]),b=v(nums[j]);
        if(Math.abs(corr(yv,a))>0.95||Math.abs(corr(yv,b))>0.95)continue;                    // a strong predictor alone is not a copy
        if(Math.abs(corr(yv,a.map((t,k)=>t==null||b[k]==null?null:t*b[k])))>0.995||Math.abs(corr(yv,a.map((t,k)=>t==null||!b[k]?null:t/b[k])))>0.995)dropped.push(nums[i],nums[j]);}
      x=x.filter(c=>!dropped.includes(c));
    }
    x=x.slice(0,12);
    if(!x.length)return null;
    const group=!date&&cols.find(c=>c!==y&&/\bid\b|_id$/i.test(c.name)&&c.p.unique<c.p.n);   // repeated people or sites stay together, as in the form
    return {y:cols.indexOf(y),x:x.map(c=>cols.indexOf(c)),binary,positive:binary?values[1]:undefined,split:date?"time":group?"group":"random",key:date?cols.indexOf(date):group?cols.indexOf(group):null,seed:1729,
      auto:{outcome:y.name,inputs:x.map(c=>c.name),left:[...new Set(dropped.map(c=>c.name))],test:date?"later dates in "+date.name:group?"held-out groups of "+group.name+" (each kept together)":"a random 25% of rows"}};
  }
  function inputOf(table,plan){
    const pack=i=>{const c=table.cols[i];return {name:c.name,numeric:c.kind==="num",v:Array.from(c.v,clean)}};
    return {...plan,target:pack(plan.y),features:plan.x.map(pack),key:plan.key==null?null:pack(plan.key)};
  }
  const replaySource=()=>"("+Stats.install.toString()+")(globalThis);\n"+studioStudy.toString();
  function compute(input,signal){
    return new Promise((resolve,reject)=>{
      const url=URL.createObjectURL(new Blob([replaySource()+"\nonmessage=e=>{try{postMessage({result:studioStudy(e.data)})}catch(e){postMessage({error:e.message})}}"],{type:"text/javascript"}));
      let worker;
      try{worker=new Worker(url)}finally{URL.revokeObjectURL(url)}
      const finish=(data,err)=>{worker.terminate();signal.removeEventListener("abort",stop);clearTimeout(timeout);err?reject(err):resolve(data)};
      const stop=()=>finish(null,Object.assign(Error("Stopped"),{reason:"stopped"}));
      const timeout=setTimeout(()=>finish(null,Error("This run exceeded one minute. Select fewer predictors.")),60000);
      signal.addEventListener("abort",stop,{once:true});
      worker.onmessage=e=>finish(e.data.result,e.data.error?Error(e.data.error):null);
      worker.onerror=()=>finish(null,Error("This browser could not start the local analysis worker."));
      worker.postMessage(input);
    });
  }
  function explain(d,r){
    const {binary:b}=d,model=b?"Ridge logistic regression":"Ridge regression",metric=b?"Brier score":"RMSE";
    const scale=v=>b?v:Math.sqrt(v),base=scale(r.baseline),loss=scale(r.loss);
    const c=r.confusion,parts=[
      "**"+title(d.target.name)+" · "+(b?"Binary classification":"Numeric prediction")+"**",
      (r.lambda===null?"The training average won validation. Keep this simple baseline.":model+" with penalty "+r.lambda+" won validation. "+(loss<base?"It beat the baseline on held-out rows.":"It did not improve on the baseline on held-out rows. Collect more evidence before using it.")),
      "**Held-out results**\n- "+metric+" "+fmt(loss)+" versus "+fmt(base)+" for the training average. Lower is better."+
      (b?"\n- Positive class "+title(d.positive)+". At probability 0.5, "+c.tp+" true positives, "+c.fp+" false positives, "+c.tn+" true negatives and "+c.fn+" false negatives.\n- Recall "+(c.tp+c.fn?fmt(c.tp/(c.tp+c.fn)):"undefined")+", precision "+(c.tp+c.fp?fmt(c.tp/(c.tp+c.fp)):"undefined")+". Brier score measures mean squared probability error.":
      "\n- Average absolute error "+fmt(r.mae)+" outcome units. Test R² "+fmt(r.r2)+". RMSE gives larger errors more weight."),
      "**Validation**\n"+r.train.length+" training rows and "+r.predictions.length+" test rows. "+(d.split==="time"?"Earlier "+title(d.key.name)+" values train each model, later values test it. Three expanding windows.":d.split==="group"?"No "+title(d.key.name)+" group crosses splits. Three grouped folds.":"Seeded three-fold validation for independent rows. Identical model rows stay together.")+" Seed "+d.seed+". The last fifth of shuffled or ordered blocks was reserved for testing. Training/validation counts by fold — "+r.foldSizes.map(x=>x.join("/")).join(", ")+".\n"+
      r.candidates.map(k=>"- "+(k.lambda===null?"Training average":model+" · "+k.lambda)+" — "+(b?"mean Brier score":"root of mean fold MSE")+" "+fmt(scale(k.cv))).join("\n"),
      "**Data checks**\n"+r.missing+" rows excluded for missing outcomes. "+r.duplicates+" repeated model rows retained. Numeric gaps use training medians. Categories use training indicators, with unseen levels assigned the reference. All encoded inputs are standardized within training folds.\nInputs and missing counts — "+r.missingInputs.map(f=>title(f.name)+" ("+f.n+")").join(", ")+". "+(r.skipped.length?"Unused in the final fit due to low variation or more than ten categories — "+r.skipped.map(title).join(", ")+".":"")
    ];
    if(r.lambda!==null){
      const top=r.coefficients.slice().sort((a,b)=>Math.abs(b.beta)-Math.abs(a.beta)).slice(0,4);
      parts.push("**Largest fitted associations**\nHolding other inputs fixed, one training standard deviation higher in each encoded input changes the estimated "+(b?"log odds of the positive class":"outcome in its original units")+" by the following amounts.\n"+top.map(c=>"- "+title(c.label)+" "+(c.beta>0?"+":"")+fmt(c.beta)).join("\n"));
    }
    if(r.associations){
      const a=r.associations;
      parts.push("**Exploratory associations · separate linear model**\nOrdinary least squares on the training rows only. "+(a.clusters?"Cluster-robust errors across "+a.clusters+" groups.":"HC1 robust errors assume independent observations.")+" Each estimate is the change in "+title(d.target.name)+" per unit, holding other inputs fixed. Approximate 95% confidence intervals are unadjusted for multiple comparisons.\n"+
        a.terms.map(t=>"- "+title(t.name)+(t.reference!==undefined?" versus "+title(t.reference??"(missing)"):"")+" — "+fmt(t.b)+" (95% CI "+fmt(t.lo)+" to "+fmt(t.hi)+"). "+(t.lo<=0 && t.hi>=0?"The interval includes zero.":t.lo>0?"Positive association.":"Negative association.")).join("\n"));
    }else if(!b)parts.push("No separate confidence intervals reported. Time dependence, small samples, too few groups or a singular fit require a more specific inference plan.");
    parts.push("**Limits and next step**\n"+(r.predictions.length<30?"The test sample is small. Scores may vary substantially. ":"")+(r.coefficients.some(c=>Math.abs(c.corr)>.95)?"A predictor is very strongly correlated with the outcome. Check for leakage. ":"")+"These associations cannot establish causality. Review proxy variables and repeated subjects. Validate on fresh data before making decisions, especially after changing inputs based on this report.");
    return parts.join("\n\n");
  }
  function tools(box,input,result,report){
    const chart=el("div","study-score"),bar=el("div","quick");
    const scale=v=>input.binary?v:Math.sqrt(v);
    chart.append(el("b","",input.binary?"Validation · Brier score":"Validation · root mean squared error"));
    const max=Math.max(...result.candidates.map(c=>scale(c.cv)),1e-15);
    result.candidates.forEach(c=>{
      const row=el("label",""),meter=el("meter");meter.max=max;meter.value=scale(c.cv);
      row.append(c.lambda===null?"Baseline":"λ "+c.lambda,meter,fmt(meter.value));chart.append(row);
    });
    function save(label,name,body){
      const b=el("button","",label);b.type="button";bar.append(b);
      b.onclick=()=>{
        const a=el("a");a.download=name;a.href=URL.createObjectURL(new Blob([body()],{type:"application/octet-stream"}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
      };
    }
    save("Report","studio-report.md",()=>report);
    save("Model & metrics","studio-results.json",()=>JSON.stringify(result,null,2));
    save("Predictions","studio-test.csv",()=>["row,actual,prediction",...result.predictions.map(p=>[p.row,p.actual,p.prediction].join(","))].join("\n"));
    save("Replay code","studio.cjs",()=>replaySource()+"\n// Run node studio.cjs studio-input.json > results.json\nconsole.log(JSON.stringify(studioStudy(JSON.parse(require('node:fs').readFileSync(process.argv[2],'utf8'))),null,2));");
    save("Input data · private","studio-input.json",()=>JSON.stringify(input));
    chart.append(bar,el("p","hint","Replay locally with Node.js using node studio.cjs studio-input.json. Input includes selected rows and columns. Keep it private. Prediction rows are numbered from 1 in the current table."));
    box.append(chart);
  }
  async function run(table,plan,signal,box){
    const data=inputOf(table,plan),result=await compute(data,signal),text=explain(data,result);
    tools(box,data,result,text);
    return {text};
  }
  const isAudit=q=>/\b(audit (?:this |my |the )?(?:table|data|dataset)|data quality|profile (?:this |my |the )?(?:table|data|dataset)|check for leakage)\b/i.test(q);
  function audit(table){
    const count=table.cols.length,holes=table.cols.filter(c=>c.missing).sort((a,b)=>b.missing-a.missing);
    const ids=table.cols.filter(risk),flat=table.cols.filter(c=>!(c.p.unique>1));
    const numeric=table.cols.filter(c=>c.kind==="num" && !risk(c) && c.p.n && !c.p.yearLike);
    const dates=table.cols.filter(c=>c.kind==="date" || c.p.yearLike);
    const names=arr=>arr.slice(0,12).map(c=>title(c.name)).join(", ")+(arr.length>12?" …":"");
    const notes=["**Data quality · "+table.n+" rows and "+count+" columns**",
      (table.dup==null?"Duplicate scan unavailable for this table.":table.dup+" repeated rows. ")+(table.dup?"Check whether repeats represent different events before deleting them.":""),
      holes.length?"**Missing values**\n"+holes.slice(0,10).map(c=>"- "+title(c.name)+" — "+c.missing+" ("+fmt(c.missing*100/table.n)+"%)").join("\n"):"No missing cells detected.",
      flat.length?"Constant or empty inputs to exclude — "+names(flat):"",
      ids.length?"**Review for leakage**\nPossible identifiers or outcome proxies — "+names(ids)+". Check when each field was recorded.":"No obvious identifier or outcome names detected. This cannot rule out leakage.",
      numeric.length?"**Numeric profile**\n"+numeric.slice(0,10).map(c=>"- "+title(c.name)+" — median "+fmt(c.p.median)+", middle half "+fmt(c.p.q1)+" to "+fmt(c.p.q3)+(c.p.far?" · "+c.p.far+" extreme values beyond three interquartile ranges":"")).join("\n"):"",
      "**Recommended next step**\n"+(table.n<40?"Use Explore for descriptive comparisons. This sample is below the 40-row modelling threshold.":dates.length?"For future predictions, split chronologically using "+names(dates)+". Keep the newest observations for testing.":"If people or sites repeat, split by their identifier. Otherwise confirm rows are independent before random validation.")+" Keep original records until you verify unusual values. No data was modified."];
    return notes.filter(Boolean).join("\n\n");
  }
  return {wants,review,auto,run,explain,isAudit,audit};
})();
