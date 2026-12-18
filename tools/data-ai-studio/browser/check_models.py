"""Independent numerical checks of Studio's offline prediction and inference."""
import json, subprocess
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import t

root=Path(__file__).resolve().parents[3]/'docs/data-ai-studio/assets'
def run(d,fail=False):
    js="""require('./stats.js'); const fs=require('fs');
    const code=fs.readFileSync('analyst.js','utf8');
    eval(code+';console.log(JSON.stringify(studioStudy(JSON.parse(fs.readFileSync(0,"utf8")))))');"""
    proc=subprocess.run(['node','-e',js],cwd=root,input=json.dumps(d),capture_output=True,text=True)
    if fail:
        assert proc.returncode and 'Potential leakage' in proc.stderr,proc.stderr
        return
    assert proc.returncode==0,proc.stderr
    return json.loads(proc.stdout)

rng=np.random.default_rng(345)
n=400
x=rng.normal(size=(n,2))
groups=np.arange(n)//4
for binary in [False,True]:
    y=(rng.random(n)<expit(x[:,0]*2-x[:,1])).astype(float) if binary else 2*x[:,0]-x[:,1]+rng.normal(size=n)
    for split in ['random','group','time']:
        data=dict(target=dict(name='income',v=y.tolist(),numeric=True),features=[dict(name=str(j),numeric=True,v=x[:,j].tolist()) for j in range(2)],
                  binary=binary,positive=1,seed=1729,split=split,key=None if split=='random' else dict(name='key',v=groups.tolist()))
        data['features'][0]['v'][2]=None
        a=run(data)
        train=np.array(a['train'])-1
        test=np.array([p['row'] for p in a['predictions']])-1
        assert len(np.unique(np.r_[train,test]))==n
        if split=='time':assert groups[train].max()<groups[test].min()
        if split=='group':assert not set(groups[train]) & set(groups[test])
        z=x.copy()
        z[2,0]=np.median(x[train[train!=2],0])
        sd=z[train].std(0)
        z=np.c_[np.ones(n),(z-z[train].mean(0))/sd]
        X=z[train]; Y=y[train]
        l=a['lambda']
        assert l is not None and a['loss']<a['baseline']
        if binary:
            def loss(b):
                f=X@b
                return np.sum(np.logaddexp(0,f)-Y*f)+l*np.sum(b[1:]**2)/2
            m=minimize(loss,np.zeros(3),method='BFGS',tol=1e-8)
            pred=expit(z[test]@m.x)
        else:
            pred=z[test]@np.linalg.solve(X.T@X+np.diag([0,l,l]),X.T@Y)
            if split!='time':
                inv=np.linalg.inv(X.T@X)
                b=inv@X.T@Y
                score=X*(Y-X@b)[:,None]
                k=len(X)
                if split=='group':
                    score=np.array([score[groups[train]==g].sum(0) for g in np.unique(groups[train])])
                m=len(score)
                se=np.sqrt(np.diag(inv@score.T@score@inv)*(k-1)/(k-3)*m/(m-1))
                lo=(b-t.ppf(.975,m-1 if split=='group' else k-3)*se)[1:]/sd
                np.testing.assert_allclose(lo,[c['lo'] for c in a['associations']['terms']],atol=1e-7)
        np.testing.assert_allclose(pred,[p['prediction'] for p in a['predictions']],atol=1e-6)
        np.testing.assert_allclose(np.mean((pred-y[test])**2),a['loss'],atol=1e-7)
        if split=='time':
            for i in test:data['features'][1]['v'][i]=5000
            check=run(data)
            assert check['coefficients']==a['coefficients'] and check['candidates']==a['candidates']
        print('passed',split,'classification' if binary else 'regression')
    data['features'][0]['v']=y.tolist()
    run(data,True)
