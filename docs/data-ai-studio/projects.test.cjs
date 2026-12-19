// Run with node projects.test.cjs from the Studio directory.
const assert = require('node:assert/strict');
global.Stats=require('./assets/stats.js');
const {calculate}=require('./assets/projects.js');
const y=[4,7,9,7,13,17,14,22,12,11,15,17];
const x=y.map((_,i)=>i+2), g=x.map(i=>i%2?'B':'A');
const table={n:y.length,cols:[{name:'y',kind:'num',v:y},{name:'x',kind:'num',v:x},{name:'g',kind:'cat',v:g}]};
function run(method,labels){
  const group=['welch','anova'].includes(method);
  return calculate(table,{method,y:'y',x:group?'g':'x',kind:group?'cat':'num',labels});
}
// Reference values from NumPy and SciPy 1.17.
const checks={
  summary:{Mean:12.333333333333334,SD:5.104958967573203,Median:12.5,Q1:8.5,Q3:15.5},
  pearson:{r:.6865278872159463,p:.013671255027656716,'95% lower':.1858517668300211,'95% upper':.904182201097187},
  ols:{Slope:.972027972027972,Intercept:5.043123543123544,p:.013671255027656698,'95% lower':.24665887406562492,'95% upper':1.697397069990319,'Variance test p':.5840243566271502},
  welch:{t:-.7772981121276056,p:.4576051110523439,df:8.696366735112393,'95% lower':-9.16030692829985,'95% upper':4.493640261633181},
  anova:{F:.6041923551171393,p:.4549779000160706,'Eta squared':.05697674418604655}
};
for(const [method,expected] of Object.entries(checks)){
  const {metrics}=run(method);
  for(const [k,v] of Object.entries(expected)) assert.ok(Math.abs(metrics[k]-v)<1e-8,method+' '+k+' '+metrics[k]);
}
assert.throws(()=>run('welch',['A','C']),/Group labels/);
table.cols.reverse();
assert.equal(run('summary').metrics.Median,12.5);
x[0]=NaN;
assert.equal(run('ols').metrics.Excluded,1);
x.fill(1);
assert.throws(()=>run('ols'),/Constant/);
table.cols[1].kind='cat';
assert.throws(()=>run('pearson'),/changed column/);
console.log('Passed 23 reference values and 5 data checks');
