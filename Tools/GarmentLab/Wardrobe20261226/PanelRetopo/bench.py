"""Paired offscreen diagnostics; skinning microbenchmark stays outside frame costs."""
from panels import *
from PIL import Image
from scipy.spatial.distance import cdist
from collections import defaultdict

base=ROOT/'Work/BlueMageCuffR3'/sys.argv[1]/'jump'
def read(file):
    with file.open(encoding='utf8') as f:return list(csv.DictReader(f))
def stats(section,key,rows):
    x=np.array(rows)/1000
    assert x.shape[1]==2
    a,b=x.T
    return dict(scope=section,metric=key,n=len(a),old_ms=a.mean(),new_ms=b.mean(),
        paired_delta=(b-a).mean(),saved_pct=(1.-b.mean()/a.mean())*100,
        old50=np.median(a),new50=np.median(b),old95=np.percentile(a,95),new95=np.percentile(b,95),
        old_max=a.max(),new_max=b.max(),median_diff=np.median(b-a))

def paired():
    data=defaultdict(list)
    runs=defaultdict(list)
    for table in ('combined','cpu-skin'):
        couples=defaultdict(dict)
        for row in read(base/(table+'.csv')):
            tag=row.get('item') or row['action']
            version=int(row['version'])
            key=tag,int(row['run']),int(row['frame'])
            assert version not in couples[key]
            couples[key][version]=row
        assert len(set(a for a,r,f in couples))==16
        count=len(set(r for a,r,f in couples))
        assert count>=2 and len(couples)==16*count*(90 if table=='combined' else 15)
        for (action,rnd,frame),ab in couples.items():
            assert len(ab)==2
            group=action.split('_')[0]
            a,b=ab[0],ab[1]
            if table=='combined':
                assert int(a['particles'])==int(b['particles'])>0
                assert a['phase']==b['phase'] and a['first']!=b['first']
                for attr in ('channels','panels','blend'):
                    assert a[attr]==b[attr],(action,rnd,frame,attr)
                metrics={'cloth':['solve'],'synchronous':['cuff','control','prepare','solve','write','coverage','detail'],'scene_gpu':['gpu']}
            else:metrics={'cpu_skin':['skin_us']}
            for key,cols in metrics.items():
                pair=[sum(float(row[col]) for col in cols) for row in (a,b)]
                if min(pair)<=0:continue
                data[(group,key)].append(pair)
                data[(action+'-clip',key)].append(pair)
                runs[group,key,action,rnd].append(pair)
            if table=='combined':
                for v in (a,b):
                    if float(v['repeat'])>0:
                        data[(group,'same_draw_abs')].append([float(v['gpu']),float(v['repeat'])])
    results=[]
    for (g,k),r in data.items():
        row=stats(g,k,r)
        if k=='same_draw_abs':row['median_diff']=float(np.median(abs(np.diff(np.array(r),axis=1)))/1000.)
        results.append(row)
        if g in keys:print(g,k,row['n'],*[round(row[s],4) for s in ('old_ms','new_ms','saved_pct','median_diff')])
    save(base/'times-ms.csv',results)
    blocks=[]
    for (g,k,action,rnd),r in runs.items():
        blocks.append(dict(action=action,run=rnd,**stats(g,k,r)))
    save(base/'rounds-ms.csv',blocks)
def depth(points,shape):
    a=shape[:,:3];v=shape[:,3:6]-a
    length=np.linalg.norm(v,axis=1)
    r=shape[:,6]
    dr=shape[:,7]-r
    p,j=np.where(cdist(points,a+v*.5,'sqeuclidean')<=(np.maximum(r,shape[:,7])+length*.5)**2)
    d=points[p]-a[j]
    along=(d*v[j]).sum(axis=1)/np.maximum(length[j],1.e-20)
    rad=np.sqrt(np.maximum((d*d).sum(axis=1)-along**2,0))
    shift=dr[j]*rad/np.sqrt(np.maximum(length[j]**2-dr[j]**2,1.e-20))
    t=np.where(np.abs(dr[j])>=length[j],np.float64(dr[j]>0),np.clip((along+shift)/np.maximum(length[j],1.e-20),0.,1.))
    result=np.zeros(len(points))
    np.maximum.at(result,p,r[j]+dr[j]*t-np.linalg.norm(d-v[j]*t[:,None],axis=1))
    return 10*result
def motion():
    out=[]
    for file in sorted(base.glob('*.bin')):
        n,k=np.fromfile(file,'<i4',4)[2:]
        assert n>0 and k>0
        dt=np.dtype([('frame','<i4'),('side','<i4'),('n','<i4'),('k','<i4'),('p','<f4',(n,3)),('caps','<f4',(k,8))])
        rows=np.fromfile(file,dt)
        assert len(rows)==180 and (rows['n']==n).all() and (rows['k']==k).all()
        rows.sort(order=('frame','side'))
        assert np.array_equal(rows['caps'][0::2],rows['caps'][1::2])
        assert np.array_equal(rows['frame'],np.arange(len(rows))//2) and np.array_equal(rows['side'],np.arange(len(rows))%2)
        pos=rows['p'].astype(float).reshape(-1,2,n,3)
        caps=rows['caps'].astype(float).reshape(-1,2,k,8)
        assert np.isfinite(pos).all()
        diff=np.linalg.norm(pos[:,0]-pos[:,1],axis=-1)*10
        order=np.argsort(pos[0,0,:,2])
        low=order[:n//4]
        d=dict(name=file.stem,particles=n,shapes=k,frames=len(pos),mean_delta_mm=diff.mean(),p95_delta_mm=np.percentile(diff,95),max_delta_mm=diff.max())
        for i,label in enumerate(['old','new']):
            x=pos[:,i,low]
            d[label+'_sway_cm']=np.sqrt(np.mean(((x-x.mean(axis=0))**2).sum(axis=-1)))
            d[label+'_velocity_cms']=60*np.sqrt(np.mean((np.diff(x,axis=0)**2).sum(axis=-1)))
            depths=np.stack([depth(a,b) for a,b in zip(pos[:,i],caps[:,i])])
            for pct in (25,50,75,100):
                sel=depths[:,order[:n*pct//100]]
                d[label+'_over1mm_'+str(pct)]=int((sel>1).sum())
                d[label+'_maxmm_'+str(pct)]=sel.max()
        out.append(d)
    assert len(out)==16
    save(base/'contact.csv',out)
def visual():
    out=[]
    for path in sorted(base.glob('*_0.png')):
        other=path.with_name(path.stem[:-1]+'1.png')
        a=np.asarray(Image.open(path).convert('RGB'),float)
        b=np.asarray(Image.open(other).convert('RGB'),float)
        assert min(a.std(),b.std())>1
        e=abs(a-b)
        out.append(dict(view=path.stem[:-2],mean=e.mean(),rms=np.sqrt((e*e).mean()),p99=np.percentile(e.max(axis=-1),99),
            pixels_over8=(e.max(axis=-1)>8).mean()*100,pixels_over32=(e.max(axis=-1)>32).mean()*100))
    assert len(out)==48,len(out)
    save(base/'frames.csv',out)
if __name__=='__main__':
    paired()
    motion()
    visual()
