"""Repeat A/B and incumbent/incumbent with identical body volumes and a fixed hem sample."""
from bench import *

def load_sample(file):
    n,k=np.fromfile(file,'<i4',4)[2:]
    dt=np.dtype([('frame','<i4'),('side','<i4'),('n','<i4'),('k','<i4'),('p','<f4',(n,3)),('caps','<f4',(k,8))])
    rows=np.fromfile(file,dt)
    assert len(rows)%180==0 and (rows['n']==n).all() and (rows['k']==k).all()
    rows=rows[np.lexsort((rows['side'],rows['frame']))]
    assert np.array_equal(rows['caps'][0::2],rows['caps'][1::2])
    assert np.array_equal(rows['frame'],np.arange(len(rows))//2) and np.array_equal(rows['side'],np.arange(len(rows))%2)
    assert np.isfinite(rows['p']).all()
    return rows.reshape(-1,90,2)
def run():
    rows=[]
    for path in sorted(base.glob('AB_*.bin')):
        item=path.name[3:]
        a=load_sample(path)
        control=load_sample(path.with_name('AA_'+item))
        assert len(control)==len(a) and len(a)>=2
        assert np.allclose(control['caps'],a['caps'],atol=.0001)
        order=np.argsort(a['p'][0,0,0,:,2])
        n=len(order)
        for name,data in [('AA',control),('AB',a)]:
            for rnd,frames in enumerate(data):
                p=frames['p'].astype(float)
                caps=frames['caps'].astype(float)
                err=np.linalg.norm(p[:,0]-p[:,1],axis=-1)*10
                row=dict(test=name,item=item[:-7],run=rnd,n=n,mean_mm=err.mean(),p95_mm=np.percentile(err,95),max_mm=err.max())
                for i,label in enumerate(['a','b']):
                    pts=p[:,i,order]
                    x=pts[:,:n//4]
                    row[label+'_rms']=np.sqrt(np.mean(((x-x.mean(axis=0))**2).sum(axis=-1)))
                    row[label+'_speed']=60*np.sqrt(np.mean((np.diff(x,axis=0)**2).sum(axis=-1)))
                    d=np.stack([depth(s,c) for s,c in zip(pts,caps[:,i])])
                    for pct in (25,50,75,100):
                        sub=d[:,:n*pct//100]
                        row[label+'_over1_'+str(pct)]=int((sub>1).sum())
                        row[label+'_peak_'+str(pct)]=sub.max()
                rows.append(row)
    assert len(set(r['item'] for r in rows))==16
    save(base/'control-rows.csv',rows)
    summary=[]
    for key in sorted(set(r['item'] for r in rows)):
        for test in ('AA','AB'):
            selected=[r for r in rows if r['item']==key and r['test']==test]
            d=dict(item=key,test=test,rounds=len(selected))
            for field in list(selected[0])[3:]:
                op=sum if 'over1' in field else max if 'peak' in field or field=='max_mm' else np.mean
                d[field]=op([r[field] for r in selected])
            for k in ('rms','speed'):d[k+'_change_pct']=(d['b_'+k]/d['a_'+k]-1)*100
            summary.append(d)
    save(base/'control-summary.csv',summary)
    timings=defaultdict(list)
    for r in read(base/'combined.csv'):
        v=int(r['version'])
        a,b=r['item'].split('_')[:2]
        timings[a,b,v].append(float(r['solve'])/1000.)
    save(base/'control-cost.csv',[dict(test=x,asset=y,version=v,pairs=len(a),mean_ms=np.mean(a),p50=np.median(a),p95=np.percentile(a,95)) for (x,y,v),a in timings.items()])
if __name__=='__main__':run()
