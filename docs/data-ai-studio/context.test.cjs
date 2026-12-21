// node context.test.cjs • no network or credentials
const {test}=require('node:test');
const assert=require('node:assert/strict');
const C=require('./assets/context.js');
const stats=require('./assets/stats.js');
const col=(name,kind,v)=>({name,kind,v,p:{n:v.length,unique:new Set(v).size,top:kind==='cat'?[...new Set(v)].map(k=>[k,2]):[],min:Math.min(...v),max:Math.max(...v)}});
const t={n:5,cols:[
  col('country','cat',['India','India','US','US','India']),
  col('date','date',['2025-01-01','2025-02-01','2025-01-10','2026-01-10','2026-01-30'].map(Date.parse)),
  col('GDP','num',[100,200,300,400,NaN])
]};
function session(){
  const log=[];
  return (q,table=t)=>{
    const ctx=C.resolve(table,q,log);
    if(!ctx)return null;
    const r=ctx.text?ctx:C.execute(table,ctx.plan,(s,a)=>s==='count'?a.length:stats[s](a));
    log.push(JSON.parse(JSON.stringify({context:{plan:r.plan,schema:C.key(table)}})));
    return r.text;
  };
}
test('domain, row grain, coverage',()=>{
  const s=C.describe(t);
  for(const pattern of [/development indicators/,/country × date/,/2025-01-01/,/2026-01-30/])assert.match(s,pattern);
});
test('grouping and a sequence of filters',()=>{
  const ask=session();
  assert.match(ask('average GDP by country'),/India — 150/);
  assert.match(ask('now only January'),/US — 350/);
  assert.match(ask('now 2025'),/US — 300/);
  assert.match(ask('What about India?'),/India — 100/);
  assert.match(ask('February'),/India — 200/);
  assert.match(ask('now the total instead'),/Total GDP/);
  assert.match(ask('clear filters'),/US — 700/);
});
test('clarification never substitutes the global statistic',()=>{
  const ask=session();ask('average GDP');
  assert.match(ask('now for Atlantis'),/could not verify/);
  assert.match(ask('in January'),/266\.7/);
  assert.match(ask('only in 2021'),/No matching/);
});
test('thresholds, missing values, ungrouped queries',()=>{
  const ask=session();
  assert.match(ask('average GDP above 250'),/350 \(n = 2\)/);
  assert.match(ask('total GDP in January'),/800 \(n = 3\)/);
  assert.match(ask('now only India'),/1 excluded/);
});
test('ambiguous dates, categories and new files',()=>{
  const ask=session();ask('average GDP');
  assert.match(ask('only January',{...t,cols:[...t.cols,{...t.cols[1],name:'end date'}]}),/Which/);
  assert.match(session()('average GDP in India',{...t,cols:[...t.cols,{...t.cols[0],name:'office'}]}),/specify/);
  assert.match(session()('now only January'),/Which measure/);
});
test('name layout and cited education follow-up',()=>{
  for(const name of ['SAHIL','Sahil','Ana María López','Jean-Luc Moreau']){
    const doc={pages:[name+'\nEducation\nUniversity of Somewhere 2025','Skills\nPython'],label:'page',name:'resume.txt'};
    const answer=q=>C.documentAnswer(doc,q,[{context:{topic:'education'}}],'resume');
    assert.ok(answer('What is the name on the resume?').text.includes('**'+name+'**'));
    assert.match(answer('When?').text,/2025/);
    assert.match(answer('Skills?').text,/page 2/);
    assert.equal(C.documentCheck(doc,'See page 99'),false);
    assert.equal(C.documentCheck(doc,'“This is an invented quotation”'),false);
  }
});
test('cloud plan column and filter validation',()=>{
  assert.ok(C.validateCall(t,'aggregate',{measure:'absent',stat:'sum'}));
  assert.ok(C.validateCall(t,'aggregate',{measure:'GDP',stat:'sum',where:[{column:'missing',value:1}]}));
  assert.equal(C.validateCall(t,'aggregate',{measure:'GDP',stat:'mean',group_by:'country'}),'');
});
test('leave SQL and unrelated questions to existing handlers',()=>{
  for(const q of ['what is a bayes rule','SELECT AVG(GDP) FROM data','plot average GDP by country'])assert.equal(session()(q),null);
});
test('everyday sales questions are read the way people mean them',()=>{
  const day=i=>Date.UTC(2026,i%12,1+i%28);
  const R=['North','South','East'],P=['Laptop','Phone'];
  const rows=[...Array(60)].map((_,i)=>({d:day(i),r:R[i%3],p:P[i%2],u:1+i%5,rev:(1+i%5)*(i%2?500:900)}));
  const cat=(name,v)=>{const cnt={};v.forEach(x=>cnt[x]=(cnt[x]||0)+1);return {name,kind:'cat',v,p:{n:v.length,unique:Object.keys(cnt).length,top:Object.entries(cnt)}};};
  const num=(name,v)=>({name,kind:'num',v,p:{n:v.length,unique:new Set(v).size,min:Math.min(...v),max:Math.max(...v)}});
  const s={n:60,cols:[{name:'Order Date',kind:'date',v:rows.map(x=>x.d),p:{n:60,unique:60,min:day(0),max:day(59)}},cat('Region',rows.map(x=>x.r)),cat('Product',rows.map(x=>x.p)),num('Units',rows.map(x=>x.u)),num('Revenue',rows.map(x=>x.rev))]};
  const run=q=>{const r=C.rephrase(s,q);return r.plan?C.execute(s,r.plan,(st,a)=>st==='count'?a.length:stats[st](a),r.rank).text:r.q;};
  const sum=f=>rows.filter(f).reduce((a,x)=>a+x.u,0);
  const best=R.map(r=>[r,sum(x=>x.r===r&&x.p==='Laptop')]).sort((a,b)=>b[1]-a[1])[0];
  assert.match(run('which region sells the most laptops?'),new RegExp('Highest: '+best[0]));
  assert.match(run('how many phones were sold?'),new RegExp(String(sum(x=>x.p==='Phone'))));
  assert.match(run('which month had the highest revenue?'),/Highest: \w{3} 2026/);
  assert.match(run('top product by revenue'),/Highest: Laptop/);
  assert.equal(run('revenue in march'),'total revenue in march');
  assert.equal(run('sql: SELECT Region FROM data GROUP BY Region'),'sql: SELECT Region FROM data GROUP BY Region');
  assert.equal(run('why did revenue fall?'),'why did revenue fall?');
});
test('a table inside a document becomes data (transcripts, invoices)',()=>{
  const t=C.docTable(['Name: A Student','Year Course Title U.S. Credits U.S. Grade\n2023-24 Introduction to Statistics 4.0 A\n2023-24 Calculus I 4.0 B+\n2024-25 Linear Algebra 3.0 A-\n2025-26 Sustainability Thesis 6.0 A\nTotal U.S. Credits: 17.0']);
  assert.deepEqual(t.columns,['Year','Course','Credits','Grade']);
  assert.equal(t.rows.length,4);assert.equal(t.rows[1][1],'Calculus I');assert.equal(t.rows.reduce((a,r)=>a+r[2],0),17);assert.equal(t.page,2);
  const inv=C.docTable(['Item Qty Amount\nWidget A 2 $40.00\nWidget B 1 $15.50\nService fee 1 $20\nShipping 1 $9.99\nTotal $85.49']);
  assert.deepEqual(inv.columns,['Item','Quantity','Amount']);assert.equal(inv.rows[0][2],40);
  assert.equal(C.docTable(['Dear Sir, thank you for the 3 letters. Regards.']),null);
});
