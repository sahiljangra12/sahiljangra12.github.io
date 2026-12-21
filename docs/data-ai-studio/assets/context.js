// File-scoped context. Persist plain plans in the existing chat log, never row arrays.
const StudioContext = (() => {
  const fmt=v=>{const a=Math.abs(v);return a>=10000?Math.round(v).toLocaleString('en-US'):Number.isInteger(v)?v.toLocaleString('en-US'):String(+v.toPrecision(4));};   // as the rest of the studio writes numbers
  const norm=s=>String(s??'').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const months='january february march april may june july august september october november december'.split(' ');
  const year=c=>c.kind==='num' && (c.p.yearLike || /^(year|yr)$/.test(norm(c.name)));
  const numeric=c=>c.kind==='num'&&!year(c);
  const word=(s,k)=>k && (' '+s+' ').includes(' '+k+' ');
  const names=cols=>cols.map(c=>c.name).slice(0,10).join(', ');
  const timeCols=t=>t.cols.filter(c=>c.kind==='date'||year(c));
  function describe(t){
    const fields=t.cols.map(c=>norm(c.name+' '+(c.desc||''))).join(' ');
    const entity=t.cols.find(c=>/^(country( name| code)?|economy|nation|state|district|city|region|location)$/.test(norm(c.name)));
    const times=timeCols(t).filter(c=>c.p.n);
    const measures=t.cols.filter(c=>numeric(c)&&!c.p.idLike&&!word(norm(c.name),'id'));
    const domain=/\b(gdp|gni|population|life expectancy|poverty|literacy|infant mortality)\b/.test(fields)&&entity?'development indicators':
      /\b(revenue|sales|unit price|order id|profit)\b/.test(fields)?'sales or transactions':
      /\b(temperature|rainfall|precipitation|humidity|pm25)\b/.test(fields)?'environmental measurements':
      /\b(patient|diagnosis|admission|clinical)\b/.test(fields)?'health records':
      /\b(order|customer|items?|cart|purchase)\b/.test(fields)?'orders or purchases':
      /\b(student|course|grade|credits?|marks?|score)\b/.test(fields)?'students or courses':
      /\b(rating|survey|respondent|satisfaction|response)\b/.test(fields)?'survey responses':
      /\b(employee|intern|department|salary|hours|manager|staff)\b/.test(fields)?'people and their work (staff records)':
      /\b(household|village|income|female)\b/.test(fields)?'household survey records':
      /\b(store|branch|outlet)\b/.test(fields)?'store performance':'tabular observations';
    const unit=t.cols.find(c=>c.p&&c.p.unique===t.n&&t.n>3&&(c.kind==='cat'||c.kind==='text'||c.p.idLike||/\b(id|name|code|no|number)\b/.test(norm(c.name))));
    const lines=['Likely subject: '+domain+'.'+(unit?' One row per '+unit.name+'.':'')];
    const units=t.cols.map(c=>[c.name,String(c.name+' '+(c.desc||'')+' '+(c.label||'')).match(/(?:\b(?:usd|eur|inr|kg|km|mg|percent|pct|celsius|fahrenheit)\b|%)/i)?.[0]]).filter(x=>x[1]);
    if(units.length)lines.push('Unit clues: '+units.slice(0,6).map(([n,u])=>n+' ('+u+')').join(', ')+'.');
    if(entity)lines.push(entity.name+' has '+entity.p.unique+' distinct values.');
    if(entity && times.length===1 && t.n<=250000){
      const time=times[0],pairs=new Set();let complete=0;
      for(let i=0;i<t.n;i++){
        const a=entity.v[i],b=time.v[i];
        if(a==null||Number.isNaN(a)||!Number.isFinite(b))continue;
        pairs.add(JSON.stringify([a,b]));complete++;
      }
      if(complete)lines.push((pairs.size===t.n?'Possible row key: ':'Repeated or incomplete key: ')+entity.name+' × '+time.name+' ('+pairs.size+' unique pairs in '+complete+' complete rows).');
    }
    for(const c of times.slice(0,3)){
      const fmt=v=>c.kind==='date'?new Date(v).toISOString().slice(0,10):v;
      lines.push(c.name+' spans '+fmt(c.p.min)+' to '+fmt(c.p.max)+'.');
    }
    if(measures.length)lines.push('Candidate measures: '+measures.slice(0,8).map(c=>c.name+(c.desc?' ('+String(c.desc).slice(0,90)+')':'')).join(', ')+'.');
    const missing=t.cols.filter(c=>c.missing);
    if(missing.length)lines.push('Missing values in '+names(missing)+'.');
    return lines.join(' ');
  }
  const stats={mean:'Average',sum:'Total',median:'Median',min:'Minimum',max:'Maximum',count:'Count',sd:'Standard deviation'};
  const terms={'standard deviation':'sd',average:'mean',mean:'mean',total:'sum',sum:'sum',median:'median',minimum:'min',maximum:'max',min:'min',max:'max','how many':'count',count:'count'};
  const clarify=(text,plan)=>({text,plan,clarify:true});
  const key=t=>JSON.stringify(t.cols.map(c=>[c.name,c.kind]));
  function prior(t,log){
    const turn=log.at(-1);
    return turn?.context?.schema===key(t)?turn.context.plan:null;
  }
  // Parse only when every constraint can be accounted for. Unknown words never
  // turn a filtered request into an unfiltered total.
  function resolve(t,query,log){
    const q=norm(query), old=prior(t,log);
    if(old && /^(?:now )?(?:show |make |draw |create )?(?:me )?(?:a |the )?(?:bar )?(?:chart|plot|graph|visualize|visualise)(?: it| this| that| the results?)?$/.test(q))
      return old.group?{plan:old}:clarify('Which column should I group by for the chart?',old);
    if(old && /^(?:which (?:one|group|region|country) (?:is|was|has) (?:the )?(highest|lowest|largest|smallest)|show (?:the )?(highest|lowest))$/.test(q))
      return old.group?{plan:old,rank:/lowest|smallest/.test(q)?'low':'high'}:clarify('Which grouping should I compare?',old);
    if(old && /^(?:explain (?:that|this|it|the result)|what does (?:that|this|it) mean|how did you (?:calculate|get) (?:it|that|this)|show (?:the )?calculation)$/.test(q)){
      const meaning={mean:'sum of valid values divided by their count',sum:'sum of valid values',count:'count of matching, complete rows',sd:'sample standard deviation using n − 1',median:'middle of the sorted values, averaging the middle pair for an even count',min:'smallest valid value',max:'largest valid value'};
      return {plan:old,explanation:'I used the '+meaning[old.stat]+(old.group?' separately for each '+old.group:'')+' after applying the listed filters. This describes the observed data and cannot establish a cause.'};
    }
    if(/^(?:what (?:is|does) (?:this |the )?(?:file|dataset|data|table)(?: about| contain| represent| show| tell me)?|what does (?:each|one|a) row represent|what is the context(?: of this (?:data|dataset))?|describe (?:this|the) (?:dataset|table|file)|what kind of data is this)$/.test(q))
      return {text:t.n+' rows and '+t.cols.length+' columns. '+describe(t)+'\n\nSubject and row key are inferred. Units need a label or a data dictionary to confirm.'};
    if(/^(?:select|with|describe table)\b|\b(chart|plot|graph|correlation|regress\w*|predict\w*|forecast|anova|distribution|histogram|boxplot|outlier\w*|explain|why|visuali[sz]e|model|audit|summari[sz]e|significant|definition)\b/.test(q))return null;
    const follow=!!old && (/^(now|and|for|in|what about|how about|same|but|instead|also|then|ok|just|only|by|exclude|excluding|without|overall|change|switch|use|make it|remove|clear|filter|do that|repeat)\b|\binstead$/.test(q) || months.includes(q) || /^\d{4}$/.test(q) || Object.hasOwn(terms,q)
      || t.cols.some(c=>c.p.top?.some(([v])=>norm(v)===q)));
    const symbols=Object.keys(terms).filter(k=>word(q,k));
    const guarded=/\b(where|only|excluding|except|between|above|below|greater|less|under|over|before|after|from|during|for|in|when|with|if|without|among)\b/.test(q)||/[<>=]/.test(query);
    if(!old&&/^(?:now|only|same|what about|how about)\b/.test(q)&&!symbols.length&&/\b(?:only|same|in|for|by)\b/.test(q))return clarify('Which measure and statistic should I use for this file? Available numbers include '+names(t.cols.filter(numeric))+'.');
    const implicit=!follow&&!symbols.length&&/\b(by|per|for each)\b/.test(q)&&t.cols.find(c=>numeric(c)&&q.startsWith(norm(c.name)+' '));
    if(!follow&&!symbols.length&&!implicit)return null;
    if(follow&&/^(?:now )?(?:what about |how about )?(?:the )?(?:average|total|mean|sum|median|max|min|maximum|minimum|standard deviation)(?: instead)?$/.test(q)&&symbols.length===1)
      return old.measure ? {plan:{...old,stat:terms[symbols[0]]}} : clarify('Which measure should I use?',old);
    if(!follow&&/\b(unique|distinct|top|bottom|trend|monthly|daily|weekly|yearly|month by month)\b/.test(q)&&!/\b(only|where|for|in)\b/.test(q))return null;
    if(/^(?:what|how) (?:is|do|does) (?:a |an |the )?(?:mean|average|median|standard deviation) (?:differ|in statistics|calculated|work|used)/.test(q))return null;
    if(!follow&&/^(what is (a |an |the )?|define )(mean|average|median|standard deviation)( of (a |the )?(sample|population|distribution))?$/.test(q))return null;
    if(symbols.length>1)return guarded||follow?clarify('Please specify a single statistic for this filter.',old):null;
    const stat=implicit?(/^(revenue|sales|units|quantity|profit|amount|cost|income|count|visits|orders|population|credits|credit hours|hours|points)$/.test(norm(implicit.name))?'sum':'mean'):(symbols.length?terms[symbols[0]]:old?.stat);
    if(!stat)return null;
    const plan={stat,measure:follow?old.measure:null,group:follow?old.group:null,filters:follow?old.filters.slice():[]};
    const ask=s=>clarify(s,old);
    let rest=' '+q+' ';
    function take(k){if(!word(rest,k))return false;rest=rest.replace(' '+k+' ',' ');return true;}
    if(symbols.length)take(symbols[0]);
    if(follow&&take('all regions'))plan.filters=plan.filters.filter(f=>norm(f.column)!=='region');
    if(follow&&take('all countries'))plan.filters=plan.filters.filter(f=>!/^country( name)?$/.test(norm(f.column)));
    if(follow&&take('all categories'))plan.filters=plan.filters.filter(f=>norm(f.column)!=='category');
    if(/\b(clear|remove|reset) (all )?filters?\b|\ball (rows|data)\b/.test(q)){
      plan.filters=[];rest=rest.replace(/\b(?:(?:clear|remove|reset) (?:all )?filters?|all (?:data|rows))\b/,' ');
    }
    if(take('overall')||take('no grouping'))plan.group=null;
    const by=/\b(?:by|per|for each|grouped by) (.+)/.exec(rest);
    const sorted=t.cols.slice().sort((a,b)=>b.name.length-a.name.length);
    const aliases=c=>[norm(c.name),norm(String(c.name).split('.').pop()),norm(c.desc),norm(c.label)].filter(x=>x && x.length<100);
    if(by){
      let gs=sorted.filter(c=>aliases(c).some(n=>by[1].startsWith(n+' ')));
      if(gs.length>1&&gs.filter(c=>by[1].startsWith(norm(c.name)+' ')).length===1)gs=gs.filter(c=>by[1].startsWith(norm(c.name)+' '));   // the full name wins over a shorter alias
      if(!gs.length&&/^(day|month|year|quarter|week) /.test(by[1])&&!follow&&!guarded)return null;
      if(gs.length!==1)return ask('Which column should I group by? Options include '+names(t.cols)+'.');
      plan.group=gs[0].name;
      rest=rest.replace(/\b(?:grouped by|by|per|for each) /,' ');
      take(aliases(gs[0]).find(n=>by[1].startsWith(n+' ')));
    }
    const explicit=sorted.filter(c=>numeric(c)&&aliases(c).some(k=>word(rest,k)));
    if(explicit.length>1&&!/[<>]|\b(above|below|greater|less)\b/.test(query))return guarded||follow?ask('Which numeric column should I use? '+names(explicit)+'.'):null;
    const measure=explicit.sort((a,b)=>rest.indexOf(' '+aliases(a).find(k=>word(rest,k))+' ')-rest.indexOf(' '+aliases(b).find(k=>word(rest,k))+' '))[0];
    if(measure){
      plan.measure=measure.name;
      take(aliases(measure).find(k=>word(rest,k)));
    }else if(stat==='count')plan.measure=null;
    if(guarded&&/\b(?:or|not|excluding all)\b/.test(rest))return ask('Please specify one value per column. I have not applied this filter.');
    if(!plan.measure&&stat!=='count'){
      const possible=t.cols.filter(c=>numeric(c)&&!c.p.idLike);
      if(possible.length===1&&(follow||guarded))plan.measure=possible[0].name;
      else return follow||guarded?ask('Which measure should I use? '+names(possible)+'.'):null;
    }
    function set(c,op,v){
      plan.filters=plan.filters.filter(f=>!(f.column===c.name && (op==='month'||op==='year'?f.op===op:!['month','year'].includes(f.op))));
      plan.filters.push({column:c.name,op,value:v});
    }
    const monthCols=t.cols.filter(c=>c.kind==='date'||/^(month|month name|month number)$/.test(norm(c.name)));
    const time=timeCols(t);
    if(take('all months'))plan.filters=plan.filters.filter(f=>f.op!=='month');
    if(take('all years'))plan.filters=plan.filters.filter(f=>f.op!=='year');
    const mon=months.filter(m=>word(rest,m)||word(rest,m.slice(0,3)));
    if(mon.length>1||/\b(?:between|from|before|after|except|excluding|without)\b/.test(q)&&mon.length)return ask('Please choose one month, or specify a date range using Explore.');
    if(mon.length){
      const choices=monthCols.filter(c=>word(rest,norm(c.name)));
      const date=choices.length===1?choices[0]:monthCols.length===1?monthCols[0]:null;
      if(!date)return ask('Which date or month column should I use? '+names(monthCols));
      take(norm(date.name));take(mon[0])||take(mon[0].slice(0,3));set(date,'month',months.indexOf(mon[0])+1);
    }
    const threshold=/(?:^|\s)(>=|<=|>|<|above|below|greater than|less than|at least|at most|under|over)\s*(-?\d+(?:\.\d+)?)(?=\s|[?!.]?$)/i.exec(query);
    if(threshold){
      const other=explicit.filter(c=>c!==measure);
      const c=other.length===1?other[0]:t.cols.find(c=>c.name===plan.measure);
      if(!c||other.length>1)return ask('Which numeric column should I filter?');
      const op=threshold[1].toLowerCase();
      take(norm(c.name));take(norm(threshold[0]));
      set(c,({'above':'>','below':'<','greater than':'>','less than':'<','at least':'>=','at most':'<=','under':'<','over':'>'})[op]||op,+threshold[2]);
    }
    if(/\b(from|before|after|between|except|excluding|without)\b/.test(rest)&&/\b(?:19|20)\d\d\b/.test(rest))return ask('Please specify a single year for this calculation.');
    const yr=rest.match(/\b(?:1[5-9]|20|21)\d\d\b/g);
    if(yr){
      const choices=time.filter(c=>word(rest,norm(c.name)));
      const c=choices.length===1?choices[0]:time.length===1?time[0]:null;
      if(!c||yr.length!==1)return ask('Which time column and single year should I use? '+names(time));
      take(norm(c.name));take(yr[0]);set(c,'year',+yr[0]);
    }
    // Match observed values, not substrings of names. Ambiguous values need a column.
    const hits=new Map();
    for(const c of sorted.filter(c=>['cat','text'].includes(c.kind))){
      const add=v=>{
        const k=norm(v);if(!k||!word(rest,k)||/^(the|in|for|a|and|by|only|now|is|of|to|it|what|show|me|all)$/.test(k))return;
        if(!hits.has(k))hits.set(k,[]);
        const candidates=hits.get(k);
        if(!candidates.some(h=>h.c===c&&h.v===v))candidates.push({c,v});
      };
      for(const [v] of c.p.top||[])add(v);
      if(c.p.unique>40 && c.p.unique<=5000)for(const v of new Set(c.v))add(v);
    }
    const seen=new Set();
    for(const k of [...hits.keys()].sort((a,b)=>b.length-a.length)){
      if(!word(rest,k))continue;
      const values=hits.get(k), specific=values.filter(h=>word(rest,norm(h.c.name)));
      const match=specific.length?specific:values;
      if(match.length!==1||seen.has(match[0].c))return ask('Please specify one value and column for “'+k+'”.');
      const {c,v}=match[0];seen.add(c);take(k);take(norm(c.name));
      const exclude=take('excluding')||take('except')||take('without');
      set(c,exclude?'!=':'=',v);
    }
    const extra=rest.replace(/\b(what is|what s|what about|how about|give me|show me|do that|make it|change|switch|use|now|and|only|instead|also|then|same|just|ok|please|the|of|for|in|to|during|where|is|equals|equal|filter|rows?|records?|overall|calculate|compute|find|show|give|me|group|by|but|repeat|have|has|had|with|that|there|are|many|how|count|number|entries|values?|observations?|in total|total)\b/g,' ').trim();   // 'how many rows have region North' asks for a count, 'have' is not a condition
    if(extra)return follow||guarded||plan.filters.length?ask('I could not verify “'+extra+'” as a condition. Please give the column and exact value. I have not applied this change.'):null;
    if(!follow&&!plan.filters.length&&!guarded&&stat==='count'&&!measure&&!by)return null;
    if(plan.filters.length===0 && guarded && /\b(only|excluding|except|between|above|below|greater|less|under|over|before|after|where|if|without|during)\b/.test(q) && !/\b(?:clear|remove|reset|all)\b/.test(q))return ask('Please specify the column and value for the filter.');
    return {plan};
  }
  /* Everyday questions about a table, read the way people mean them ("which region sells the most laptops", "how many
     phones were sold", "which month had the highest revenue", "top product by revenue", "revenue in march"). Returns a plan
     the reader computes exactly, or a clearer wording of the question; anything else is passed on unchanged. */
  const UNITS=/^(?:units?|units sold|quantity|quantities|qty|items|items sold|volume|pieces|sold)$/;
  const MONEY=/\b(?:revenue|sales|amount|turnover|income|earnings|gmv|takings|value|total)\b/;
  const BUCKET={day:'day',daily:'day',week:'week',weekly:'week',month:'month',monthly:'month',quarter:'quarter',quarterly:'quarter',year:'year',yearly:'year',annual:'year'};
  function rephrase(t,query){
    const raw=String(query??''); let q=norm(raw);
    if(!q||!t||!t.cols||/^(?:why|how come|explain|predict|forecast|what if|should|could|would|is there|are there|does|do|did|can)\b/.test(q))return {q:raw};
    if(/^\s*(?:sql\s*:|select\b|with\b|from\b)|[=<>()*;]|`/i.test(raw))return {q:raw};        // SQL, code and comparisons go to their own readers untouched
    const valuesOf=c=>c.p.unique<=300?[...new Set(c.v.filter(v=>v!=null&&v!==''))]:(c.p.top||[]).map(x=>x[0]);
    // category values named in the plural or another case: "laptops" -> Laptop
    const cats=t.cols.filter(c=>['cat','text'].includes(c.kind)&&c.p.unique<=300);
    for(const c of cats)for(const v of valuesOf(c)){
      const k=norm(v);if(!k||k.length<3)continue;
      for(const p of [k+'s',k+'es',k.endsWith('y')?k.slice(0,-1)+'ies':''])if(p&&p!==k&&word(q,p)&&!cats.some(o=>valuesOf(o).some(x=>norm(x)===p)))q=(' '+q+' ').replace(' '+p+' ',' '+k+' ').trim();
    }
    const nums=t.cols.filter(c=>numeric(c)&&!c.p.idLike);
    const unitsC=nums.find(c=>UNITS.test(norm(c.name))), moneyC=nums.find(c=>MONEY.test(norm(c.name))&&!/\b(?:price|rate|per|cost)\b/.test(norm(c.name)));
    const named=nums.slice().sort((a,b)=>b.name.length-a.name.length).find(c=>word(q,norm(c.name)));
    const sells=/\b(?:sells?|sold|selling|sale)\b/.test(q), money=/\b(?:earns?|earned|made|makes|make|generates?|generated|brings? in|brought in|money|revenue)\b/.test(q);
    const stat=/\b(?:average|mean|typical)\b/.test(q)?'mean':/\bmedian\b/.test(q)?'median':'sum';
    const filters=[];
    for(const c of cats)for(const v of valuesOf(c)){const k=norm(v);if(k&&k.length>1&&word(q,k)&&!/^(?:the|in|for|a|and|by|of|to|all|total)$/.test(k)&&!filters.some(f=>norm(f.value)===k))filters.push({column:c.name,op:'=',value:v});}
    const measure=named||(money?moneyC:sells?(filters.length?(unitsC||moneyC):(moneyC||unitsC)):null);   // "sells the most laptops": units; "sells the most": money
    const groupOf=phrase=>{
      phrase=phrase.replace(/^(?:the|a|an|which|what)\s+/,'').replace(/\s+(?:is|was|has|had|did|does|of the year)$/,'').trim();
      const b=BUCKET[phrase];
      if(b){const d=t.cols.find(c=>c.kind==='date');if(d)return {group:d.name,bucket:b};const y=t.cols.find(c=>year(c));if(b==='year'&&y)return {group:y.name};const m=t.cols.find(c=>norm(c.name)===phrase);return m?{group:m.name}:null;}
      const g=t.cols.slice().sort((a,b)=>b.name.length-a.name.length).find(c=>['cat','text','num'].includes(c.kind)&&(norm(c.name)===phrase||norm(String(c.name).split('.').pop())===phrase||norm(c.name)===phrase.replace(/s$/,'')||norm(c.name).replace(/s$/,'')===phrase));
      return g&&!numeric(g)||g&&year(g)?{group:g.name}:null;
    };
    const plan=(group,rank)=>{
      const m=measure||(group&&group.bucket?moneyC||unitsC:null);
      const fs=filters.filter(f=>!group||f.column!==group.group);
      return {plan:{stat:m?stat:'count',measure:m?m.name:null,group:group?group.group:null,bucket:group?.bucket||undefined,filters:fs},rank};
    };
    let m;
    // which region sells the most laptops / which month had the highest revenue / what product earns the least
    if((m=/^(?:which|what)\s+(.+?)\s+(?:sells?|sold|has|had|have|made|makes|earns?|earned|generates?|generated|brings? in|brought in|gets?|got|is|was|did|does|saw|shows?|recorded)?\s*(?:the\s+)?(most|highest|biggest|largest|best|top|greatest|least|lowest|fewest|smallest|worst)\b/.exec(q))){
      const g=groupOf(m[1]);
      if(g&&(measure||g.bucket||/\b(?:orders?|rows?|records?)\b/.test(q)))return {q:raw,...plan(g,/least|lowest|fewest|smallest|worst/.test(m[2])?'low':'high')};
    }
    // top product by revenue / best region by sales
    if((m=/^(?:top|best|bottom|worst|highest|lowest)\s+(?:\d+\s+)?(.+?)\s+(?:by|in terms of|for)\s+(.+)$/.exec(q))){
      const g=groupOf(m[1]);
      if(g&&measure)return {q:raw,...plan(g,/bottom|worst|lowest/.test(q)?'low':'high')};
    }
    // how many laptops were sold / how many units did the north sell
    if(/^how (?:many|much)\b/.test(q)&&(sells||money)&&(named||unitsC||moneyC)){
      const mm=/how much/.test(q)?(moneyC||unitsC):(unitsC||moneyC);
      return {q:raw,plan:{stat:'sum',measure:(named||mm).name,group:null,filters}};
    }
    // a measure with filters but no statistic: "revenue in march", "units sold by product in the north"
    const statWord=/\b(?:average|mean|total|sum|median|max|min|maximum|minimum|count|how many|standard deviation)\b/.test(q);
    let out=q, changed=out!==norm(raw);                                   // plurals already mapped count as a change
    if(sells&&named){const o=out.replace(/\b(?:were |was |we |they )?(?:sold|sells?|selling)\b/g,' ').replace(/\s+/g,' ').trim();if(o!==out){out=o;changed=true;}}
    if(!statWord&&named&&(months.some(mo=>word(out,mo))||filters.length||/\b(?:by|per)\b/.test(out))&&!/^(?:show|plot|chart|graph|draw|list|which|what|who|where|when)\b/.test(out)){
      out=((named&&/^(?:revenue|sales|units?|quantity|qty|amount|profit|income|cost|spend|orders|credits?|hours)$/.test(norm(named.name)))||sells?'total ':'average ')+out;changed=true;}
    return {q:changed?out:raw};
  }
  /* A table inside a document's text (a transcript, an invoice, a budget) as rows and columns. Handles rows whose first
     cell wraps onto extra lines (a long course title), a year or term written on its own line, cells split by "|" (Word
     tables) and totals, subtotals and tax lines (left out, kept as `stated` to check the sum against). */
  function docTable(pages){
    const isNum=w=>/^[-+(]?[$€£₹]?\d[\d,]*(?:\.\d+)?%?\)?$/.test(w), num=w=>{const n=+String(w).replace(/[$€£₹,%()]/g,'');return /^\(.*\)$/.test(w)?-n:n;};
    const code=w=>/^(?:[A-F][+-]?|P|F|NP|S|U|CR|NC|W|I|IP|TR|AU|EX)$/.test(w);
    const tail=w=>isNum(w)||code(w);
    const LEAD=/^(?:\d{4}(?:[-–/]\d{2,4})?|(?:fall|spring|summer|winter|autumn)(?:\s?\d{2,4})?|(?:sem|term)\s?\d+|q[1-4](?:\s?\d{4})?|[A-Z]{2,5}[- ]?\d{2,4}[A-Z]?)$/i;
    const TOTAL=/^(?:(?:grand |sub-?)?total\b|sum\b|tax\b|vat\b|gst\b|discount\b|shipping\b|balance\b|amount due\b|gpa\b|grade point average\b|cumulative\b|overall\b)/i;
    const HEAD=/\b(?:credits?|grades?|course|title|subject|module|year|term|semester|item|description|product|qty|quantity|units?|price|rate|amount|total|cost|hours?|marks?|score|points|budget|headcount|team|department|name|value|count|quarter|region|sales|revenue|month|category|expenses?|income|population)\b/gi;
    let best=null;
    pages.forEach((page,pi)=>{
      const lines=String(page).split(/\r?\n/).map(l=>l.trim().replace(/\bQ[lI|](?=\s|$)/g,'Q1')).filter(Boolean);   // text read from a picture often has Ql for Q1
      const cellsOf=l=>/\|/.test(l)?l.split('|').map(x=>x.trim()).filter(Boolean):null;
      const parse=l=>{
        const cells=cellsOf(l);
        if(cells&&cells.length>=2){ const k=cells.findIndex((c,i)=>i>0&&cells.slice(i).every(x=>tail(x.replace(/\s/g,''))));
          if(k<1)return null; return {label:cells.slice(0,k).join(' '),rest:cells.slice(k).map(x=>x.replace(/\s/g,''))}; }
        const ws=l.split(/\s+/); let k=ws.length; while(k>0&&tail(ws[k-1]))k--;
        while(k<ws.length&&!isNum(ws[k]))k++;                                   // a code only counts after a number ("Calculus I 4.0 B+")
        const rest=ws.slice(k); if(!k||!rest.length||!rest.some(isNum))return null;
        return {label:ws.slice(0,k).join(' '),rest};
      };
      let run=[],pend=[],headAt=-1,stated=null,head='';
      const flush=()=>{
        if(run.length>=3){
          const sigs=run.map(r=>r.sig), sig=Object.entries(sigs.reduce((a,x)=>(a[x]=(a[x]||0)+1,a),{})).sort((a,b)=>b[1]-a[1])[0][0];
          const rows=run.filter(r=>r.sig===sig);
          if(rows.length>=3&&(!best||rows.length>best.rows.length))best={rows,sig,head,page:pi+1,stated};
        }
        run=[];pend=[];stated=null;
      };
      lines.forEach((l,i)=>{
        const hm=(l.match(HEAD)||[]).length;
        if(hm>=2&&!parse(l)&&l.length<140){ flush(); head=l; headAt=i; return; }
        const r=parse(l);
        if(r&&TOTAL.test(r.label)){ if(run.length){ stated=stated||{label:r.label,value:num(r.rest.find(isNum))}; } if(run.length>=3)flush(); return; }
        if(r&&r.label.length<=140){
          if(pend.length){ const p=pend.join(' '), lw=p.split(' ')[0]; r.label=LEAD.test(lw)&&!LEAD.test(r.label.split(' ')[0])?p+' '+r.label:LEAD.test(r.label.split(' ')[0])?r.label.split(' ')[0]+' '+p+' '+r.label.split(' ').slice(1).join(' '):p+' '+r.label; pend=[]; }
          r.sig=r.rest.map(w=>isNum(w)?'n':'c').join(''); run.push(r); return;
        }
        // text with no numbers: a wrapped first cell (or a year on its own line) belongs with the next row
        if(run.length||headAt>=0&&i-headAt<=2){
          if(l.length<=90&&pend.length<3){ const prev=run[run.length-1];
            if(prev&&!pend.length&&/^[a-z(]/.test(l)&&!/\b(?:for|and|of|to|in|the|with|on|&|:|-|,)$/i.test(l)){ prev.label+=' '+l; return; }   // a lower-case continuation of the row above
            pend.push(l); return; }
          if(run.length>=3)flush(); else {run=[];pend=[];}
        }
      });
      flush();
    });
    if(!best)return null;
    const {rows,sig,head}=best, h=head.toLowerCase();
    const first=rows.map(r=>r.label.split(' ')[0]);
    const lead=first.filter(w=>LEAD.test(w)).length>=rows.length*0.8&&rows.every(r=>r.label.split(' ').length>1);
    rows.forEach(r=>{ if(lead&&!LEAD.test(r.label.split(' ')[0])){ const prevLead=rows[rows.indexOf(r)-1]; if(prevLead) r.label=prevLead.label.split(' ')[0]+' '+r.label; } });
    // the header's names, in its order: a multi-word name is taken before the single words inside it
    const NAMES=[[/unit\s*price|price\s*per|rate\b/,'Unit price','n'],[/\b(?:line\s*)?(?:amount|total|subtotal|cost)\b/,'Amount','n'],[/\bprice\b/,'Price','n'],[/\b(?:qty|quantity|units?)\b/,'Quantity','n'],
      [/credits?/,'Credits','n'],[/\bhours?\b/,'Hours','n'],[/\bbudget\b/,'Budget','n'],[/\bheadcount|staff|fte\b/,'Headcount','n'],[/\b(?:marks?|score|points?)\b/,'Score','n'],[/\bcount\b/,'Count','n'],[/\bsales\b/,'Sales','n'],[/\brevenue\b/,'Revenue','n'],[/\bexpenses?\b/,'Expenses','n'],[/\bincome\b/,'Income','n'],[/\bpopulation\b/,'Population','n'],[/\bvalue\b/,'Value','n'],
      [/\bgrades?\b/,'Grade','c'],[/\bstatus\b/,'Status','c']];
    let hh=h; const found=[];
    for(const [re,name,k] of NAMES){ const m=re.exec(hh); if(m){ found.push({at:m.index,name,k}); hh=hh.slice(0,m.index)+' '.repeat(m[0].length)+hh.slice(m.index+m[0].length); } }
    found.sort((a,b)=>a.at-b.at);
    const nNames=found.filter(f=>f.k==='n').map(f=>f.name), cNames=found.filter(f=>f.k==='c').map(f=>f.name);
    const nCount=[...sig].filter(x=>x==='n').length;
    const restNames=[...sig].map((k,i)=>{ const j=[...sig].slice(0,i+1).filter(x=>x===k).length-1, list=k==='n'?(nNames.length>=nCount?nNames.slice(nNames.length-nCount):nNames):cNames;
      return list[j]||(k==='n'?'Value '+(j+1):'Code '+(j+1)); });
    const leadName=/\bquarter\b/.test(h)?'Quarter':/\b(?:year|session)\b/.test(h)||first.every(w=>/^\d{4}/.test(w))?'Year':/\b(?:term|semester)\b/.test(h)?'Term':'Code';
    const labelName=/\b(?:course|subject|module|paper|title)\b/.test(h)?'Course':/\b(?:item|description|product)\b/.test(h)?'Item':/\bteam\b/.test(h)?'Team':/\bdepartment\b/.test(h)?'Department':/\bregion\b/.test(h)?'Region':/\bcategory\b/.test(h)?'Category':'Name';
    const columns=[...(lead?[leadName]:[]),labelName,...restNames];
    const out=rows.map(r=>{const w=r.label.split(' ');if(lead)w[0]=w[0].replace(/^(\d{4})[-/](\d{2})$/,'$1–$2');return [...(lead?[w[0]]:[]),lead?w.slice(1).join(' '):r.label,...r.rest.map((x,i)=>sig[i]==='n'?num(x):x)];});
    return {columns,rows:out,page:best.page,stated:best.stated};
  }
  function execute(t,plan,statOf,rank){
    const get=k=>t.cols.find(c=>c.name===k);
    const m=get(plan.measure),g=get(plan.group);
    const filters=plan.filters.map(f=>({...f,c:get(f.column)}));
    if((plan.measure&&!m)||(plan.group&&!g)||filters.some(f=>!f.c))return clarify('The file schema changed. Please restate the question.');
    const valid=v=>v!=null&&v!==''&&!Number.isNaN(v);
    function accept(f,i){
      const x=f.c.v[i],v=f.value;
      if(!valid(x))return false;
      switch(f.op){
        case 'month':return (f.c.kind==='date'?new Date(x).getUTCMonth()+1:Number(x)||months.findIndex(s=>[s,s.slice(0,3)].includes(norm(x)))+1)===v;
        case 'year':return (f.c.kind==='date'?new Date(x).getUTCFullYear():x)===v;
        case '=':return x===v;
        case '!=':return x!==v;
        case '>':return x>v;
        case '<':return x<v;
        case '>=':return x>=v;
        case '<=':return x<=v;
        default:return false;
      }
    }
    const groups=new Map();let matched=0,used=0;
    const bucketKey=(v,b)=>{const d=new Date(v),y=d.getUTCFullYear(),mo=d.getUTCMonth();return b==='year'?String(y):b==='quarter'?y+' Q'+(Math.floor(mo/3)+1):b==='day'?d.toISOString().slice(0,10):b==='week'?new Date(Date.UTC(y,mo,d.getUTCDate()-((d.getUTCDay()+6)%7))).toISOString().slice(0,10):months[mo][0].toUpperCase()+months[mo].slice(1,3)+' '+y;};
    for(let i=0;i<t.n;i++){
      if(!filters.every(f=>accept(f,i)))continue;
      matched++;
      const x=m?m.v[i]:1, k0=g?g.v[i]:'';
      const k=plan.bucket&&g&&g.kind==='date'&&valid(k0)?bucketKey(k0,plan.bucket):k0;
      if(!valid(x)||(g&&!valid(k)))continue;
      if(!groups.has(k))groups.set(k,[]);
      groups.get(k).push(x);used++;
    }
    const label=(plan.stat==='sum'&&/^total\b/i.test(m?.name||'')?'':stats[plan.stat]+' ')+(m?.name||'rows')+(g?' by '+(plan.bucket&&g.kind==='date'?plan.bucket:g.name):'')+filters.map(f=>' · '+f.column+' '+(f.op==='month'?months[f.value-1]:f.op+' '+f.value)).join('');
    const result=[...groups].map(([k,v])=>[g?.kind==='date'&&!plan.bucket?new Date(k).toISOString().slice(0,10):k,plan.stat==='sd'&&v.length<2?null:statOf(plan.stat,v),v.length]);
    result.sort((a,b)=>a[1]===null?1:b[1]===null?-1:(rank==='low'?1:-1)*(a[1]-b[1]));
    if(rank&&result.length&&Number.isFinite(result[0][1])){
      const best=result[0][1],winners=result.filter(r=>r[1]===best);
      const bars=result.length>1?result.filter(r=>Number.isFinite(r[1])).slice(0,15).map(([k,v,n])=>({label:String(k),value:v,sub:n+' rows'})):null;
      const others=result.slice(winners.length,winners.length+5).filter(r=>Number.isFinite(r[1])).map(r=>String(r[0])+' '+fmt(r[1]));
      return {plan,bars,label,text:'**'+(rank==='low'?'Lowest':'Highest')+': '+winners.slice(0,20).map(r=>String(r[0])).join(', ')+'** — '+fmt(best)+(winners.length>20?' (first 20 tied groups)':'')+'.'+(others.length?'\n\nNext: '+others.join(', ')+'.':'')+'\n\n'+label+'. '+matched+' of '+t.n+' rows matched.'};
    }
    const lines=result.slice(0,40).map(([k,v,n])=>(g?String(k)+' — ':'')+(Number.isFinite(v)?fmt(v):'no value')+' (n = '+Number(n).toLocaleString('en-US')+')');
    if(!lines.length)lines.push(matched?'No complete values for this calculation.':'No matching rows.');
    if(result.length>40)lines.push('Showing the first 40 of '+result.length+' groups.');
    const bars=g&&result.length>1?result.filter(row=>Number.isFinite(row[1])).slice(0,15).map(([k,v,n])=>({label:String(k),value:v,sub:n+' rows'})):null;
    return {plan,bars,label,text:'**'+label+'**\n\n'+lines.join('\n\n')+'\n\n'+matched+' of '+t.n+' rows matched. '+(matched-used)+' excluded for missing values.'};
  }
  const headings={
    education:/^(education|academic background|qualifications|academic qualifications|educational background)$/,
    experience:/^((professional|work|research|employment|relevant) )?(experience|history|employment)$/,
    skills:/^((technical|core|professional) )?(skills|competencies|technologies)$/,
    projects:/^(research |selected |academic )?projects?$/,
    methods:/^(methods?|methodology|materials and methods|research methods|approach)$/,
    results:/^(results?|findings|key findings|results and discussion)$/,
    summary:/^(abstract|summary|profile|professional summary|objective)$/,
    conclusion:/^(conclusions?|discussion|limitations|recommendations)$/,
    other:/^(references|awards|publications|certifications|languages|interests|contact|introduction|background|acknowledgments)$/
  };
  const documents=new WeakMap();
  function indexDoc(d){
    if(documents.has(d))return documents.get(d);
    const sections=[],header=[];
    let active=null;
    d.pages.forEach((page,i)=>{
      for(const raw of page.split(/\r?\n/)){
        const line=raw.trim().replace(/^#+\s*/, '');if(!line)continue;
        const head=norm(line.split(':')[0]).replace(/^\d+(?: \d+)* /,'');
        const tag=Object.keys(headings).find(k=>headings[k].test(head));
        if(tag){
          active={tag,page:i+1,lines:[]};sections.push(active);
          if(line.includes(':')&&line.split(':').slice(1).join(':').trim())active.lines.push({page:i+1,line:line.slice(line.indexOf(':')+1).trim()});
        }else if(active)active.lines.push({page:i+1,line});
        else if(header.length<20&&i===0)header.push(line);
      }
    });
    const info={sections,header};documents.set(d,info);return info;
  }
  function documentAnswer(d,query,log,kind){
    const q=norm(query),{sections,header}=indexDoc(d);
    if(/\b(?:email|e mail|phone|telephone|linkedin|website)\b/.test(q))return null;
    const resume=kind==='resume'||/\b(resume|résumé|cv|curriculum vitae)\b/.test(norm(d.name+' '+query))||
      sections.filter(s=>['education','skills','experience'].includes(s.tag)).length>=2;
    if(resume && /\b(?:name|whose (?:cv|resume|résumé)|who is (?:the )?(?:candidate|applicant))\b/.test(q)&&
      !/\b(?:school|company|university|project|employer|organization|college|manager|file|institution|course|degree|professor)\b/.test(q)){
      const candidates=[];
      for(const source of header){
        const labeled=/^(?:full |candidate |applicant )?name\s*[:–-]/i.test(source);
        const name=source.replace(/^(?:full |candidate |applicant )?name\s*[:–-]\s*/i,'').split(/\s*[|•·]\s*|\s+[-–—]\s+|\s+(?=\S+@|\+?\d{3})/)[0].trim();
        if(!/^[\p{L}\p{M}][\p{L}\p{M}.'’–-]*(?:\s+[\p{L}\p{M}][\p{L}\p{M}.'’–-]*){0,5}$/u.test(name)||
          /\b(cv|resume|curriculum|vitae|analyst|engineer|scientist|developer|student|university|college|email|phone|linkedin|contact|portfolio|researcher|intern|assistant|address|page|confidential|profile|data science)\b/i.test(name)||/résumé/i.test(name))continue;
        // a person's name: each word capitalised (particles such as de, van, bin allowed); "Epidemiology graduate" is not one
        if(!name.split(/\s+/).every(w=>/^\p{Lu}/u.test(w)||/^(de|da|del|della|di|van|von|der|den|bin|binti|al|el|la|le|du|dos|das)$/i.test(w))&&!labeled)continue;
        if(labeled){candidates.splice(0,candidates.length,name);break;}
        if(!candidates.includes(name))candidates.push(name);
      }
      if(candidates.length===1)return {text:'The likely candidate name is **'+candidates[0]+'**.\n\nSource: '+d.label+' 1, résumé header — “'+candidates[0]+'”.',topic:'candidate'};
      return {text:candidates.length?'I found multiple possible names in the header on '+d.label+' 1: '+candidates.slice(0,4).join(', ')+'. Which one is the candidate?':'I could not verify the candidate’s name in the extracted header. Please check the first page.'};
    }
    const last=log.at(-1)?.context?.topic;
    const tags=Object.keys(headings).filter(k=>k!=='other'&&word(q,k));
    if(/\b(study|studied|degree|university|college|school|graduate|graduated)\b/.test(q))tags.push('education');
    if(/\b(worked|employers?|jobs?)\b/.test(q))tags.push('experience');
    if(/\b(method|methodology)\b/.test(q))tags.push('methods');
    if(/\b(findings|result)\b/.test(q))tags.push('results');
    const topics=[...new Set(tags)];
    if(/^(?:what is this (?:file|document) about|what kind of document is this|what is this document)$/.test(q)&&sections.length)
      return {text:'This looks like '+(resume?'a résumé':kind==='paper'?'a research paper':'a structured document')+'. Sections found: '+[...new Set(sections.filter(s=>s.tag!=='other').map(s=>s.tag+' ('+d.label+' '+s.page+')'))].join(', ')+'.'};
    if(topics.length>1||/\b(compare|why|evaluate|critique|calculate|write|improve|recommend|summari[sz]e|rewrite)\b/.test(q))return null;
    const topic=topics[0]||(/^(?:when|where|which year|what year|tell me more|show evidence|source|what about the dates|and the dates|what about dates|more details)\b/.test(q)?last:null);
    if(!topic||topic==='candidate')return null;
    const matches=sections.filter(s=>s.tag===topic).flatMap(s=>s.lines);
    const dated=/\b(when|dates?|year)\b/.test(q);
    const selected=dated?matches.filter(r=>/\b(?:19|20)\d\d\b/.test(r.line)):matches;
    if(!selected.length)return matches.length?{topic,text:'I could not confirm a year in the '+topic+' section.'}:null;
    const excerpts=selected.slice(0,10).map(r=>'“'+r.line.slice(0,350)+(r.line.length>350?'…':'')+'” ('+d.label+' '+r.page+')');
    return {topic,text:'**'+topic[0].toUpperCase()+topic.slice(1)+'** — from the file\n\n'+excerpts.join('\n\n')+(selected.length>10?'\n\nShowing the first 10 matching lines.':'')};
  }
  // A quotation in an AI answer must appear in the document; typography (curly quotes, dashes, ellipses, line breaks,
  // hyphenation, case) is ignored, and a quotation that drops or changes a few words still counts when nearly all of it matches.
  const flat=t=>String(t).toLowerCase().replace(/[\u2018\u2019\u201b`´]/g,"'").replace(/[\u201c\u201d\u201e]/g,'"').replace(/[\u2010-\u2015\u2212]/g,'-').replace(/\u2026/g,'...').replace(/-\s*\n\s*/g,'').replace(/[^a-z0-9%$.,'-]+/g,' ').replace(/\s+/g,' ').trim();
  function quoteFound(source,q){
    const pieces=flat(q).split(/\.\.\.|\[[^\]]*\]/).map(x=>x.replace(/^[\s.,;:]+|[\s.,;:]+$/g,'')).filter(Boolean);   // an ellipsis or bracket joins pieces quoted from one place
    if(!pieces.length)return true;
    return pieces.every(f=>{
      if(source.includes(f))return true;
      const w=f.split(' ');if(w.length<5)return false;
      let hit=0;for(let i=0;i+3<=w.length;i++)if(source.includes(w.slice(i,i+3).join(' ')))hit++;
      return hit/(w.length-2)>=0.75;                                                  // a few changed words: most three-word runs are in the document
    });
  }
  function documentCheck(d,text){
    const source=flat(d.pages.join(' \n '));
    for(const match of text.matchAll(/(?:page|part|slide)\s+(\d+)\b/ig)){
      if(+match[1]<1||+match[1]>Math.max(d.pages.length,d.pageCount||0))return false;
    }
    for(const match of text.matchAll(/[\u201c"]([^"\u201d\n]{16,500})[\u201d"]/g)){
      if(!quoteFound(source,match[1]))return false;
    }
    return true;
  }
  function validateCall(t,name,a){
    const known=k=>t.cols.some(c=>c.name===k);
    if(!a||typeof a!=='object'||Array.isArray(a))return 'Expected an object.';
    if(name==='describe_columns'&&a.columns&&(!Array.isArray(a.columns)||!a.columns.every(known)))return 'Unknown column.';
    if(name==='aggregate'){
      if(!['sum','mean','median','min','max','count','distinct','sd'].includes(a.stat||'count'))return 'Unknown statistic.';
      if((a.measure||a.stat&&a.stat!=='count')&&!known(a.measure)||a.group_by&&!known(a.group_by))return 'Unknown measure or group.';
      if(a.time_bucket&&!['day','week','month','quarter','year'].includes(a.time_bucket))return 'Invalid time bucket.';
    }
    if(a.where&&(!Array.isArray(a.where)||a.where.some(f=>!f||!known(f.column)||!['=','!=','>','<','>=','<=','in','contains'].includes(f.op||'=')||f.value==null)))return 'Invalid filter.';
    return '';
  }
  return {describe,resolve,rephrase,docTable,execute,documentAnswer,documentCheck,indexDoc,validateCall,key,prior};
})();
if(typeof module!=='undefined')module.exports=StudioContext;
