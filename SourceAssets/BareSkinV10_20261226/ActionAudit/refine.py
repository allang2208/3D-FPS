"""Extend support next to the worst residuals. Only adopt improvements after full carrier replay."""
import guarded as gd,grip_layers as gl,variants,legacy
from matrix import *
import shutil
def metrics_of(d):
    rows=[r for v in d.values()for r in v]
    return [sum(r[n]for r in rows)for n in ['total','wr','front','wfront']]+[max(r['max']for r in rows)]
def neighbor(k):
    v=linked(k,k,'lod');t=v.weld[v.face[:,:3]]
    file=k+'.npy';h=np.load(D/'lod_mask'/file)
    residual=np.zeros_like(h)
    for name in ['base','grip','old','alias','overlay']:
        for mode in ['fitted','post']:
            src=D/(mode+'_'+name+'_counts')/file
            if src.exists():residual+=np.load(src);break
    near=np.isin(t,np.unique(t[residual[v.faceid]>0])).any(1)
    h[v.faceid[near]]+=1
    np.save(D/'one_ring'/file,h)
if __name__=='__main__':
    a,b=variants.extra()
    keys={k[:12]for k in a}
    all_rows=dict(base=load(D/'routes.json'),grip=gl.pairs(),old=legacy.paths(),alias=a,overlay=b)
    for n in ['one_ring','refined','trial_stats','pre_refine']: (D/n).mkdir(exist_ok=True)
    original=gd.compact
    gd.compact=lambda k,l,p,folder=None,full=False:original(k,l,p,'one_ring',full)
    start=time.time()
    with ThreadPoolExecutor(6)as pool:
        gl.pool=gd.pool=pool
        for k in sorted(mesh_paths):
            f=k+'.json';out=D/'trial_stats'/f
            if out.exists():continue
            src=D/('fitted'if k in keys else 'post')/f
            while not src.exists():time.sleep(3)
            previous=load(src);m=metrics_of(previous)
            if m[0]<180 and m[1]<35 and m[3]<15:continue
            neighbor(k)
            result={}
            for name,g in all_rows.items():
                rows=[]
                for pair,tracks in g.items():
                    if not pair.startswith(k):continue
                    rows.extend(gl.run(pair,tracks,'lod',True,None) if name in ['grip','overlay'] else gd.job(pair,tracks,'lod',None,96))
                assert len(rows)==len(previous.get(name,[]))
                result[name]=rows
            n=metrics_of(result)
            accepted=n[0]<m[0] and n[1]<=m[1] and n[2]<=m[2] and n[3]<=m[3] and n[4]<=m[4]
            if accepted:
                h=D/'lod_mask'/(k+'.npy')
                shutil.copy2(h,D/'pre_refine'/h.name)
                shutil.copy2(D/'one_ring'/h.name,h)
                save(D/'refined'/f,result)
            save(out,dict(before=m,after=n,accepted=accepted))
            print(k,m,n,accepted,round(time.time()-start,1),flush=True)
    print('DONE')
