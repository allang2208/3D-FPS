"""Recheck every pose for carriers where actual profile consumers extend the skin map."""
import matrix,guarded,grip_layers as gl,legacy,variants
from mask import *
def eval_key(k,extra,base,workers):
    # Re-run the whole carrier if the supplemental poses need any new freedom.
    data=load(D/'post'/(k+'.json'))
    first=D/'lod_mask'/(k+'.npy')
    original=D/'primary_masks'/first.name
    if not original.exists():shutil.copy2(first,original)
    h=np.load(original)
    hit=np.zeros_like(h)
    for name in ['alias','overlay']:
        src=D/(name+'_before_counts')/first.name
        if src.exists():hit+=np.load(src)
    v=linked(k,k,'lod')
    tri=v.weld[v.face[:,:3]]
    def selected(hits):return np.unique(tri[hits[v.faceid]>0])
    new=len(np.setdiff1d(selected(hit),selected(h)))
    if new:
        np.save(first,h+hit)
    stats={'added':new}
    for name,groups in list(extra.items())+(list(base.items())if new else []):
        directory=D/('fitted_'+name+'_counts');directory.mkdir(exist_ok=True)
        f=directory/first.name
        ans=[]
        if f.exists():np.save(f,np.zeros_like(h))
        for pair,tracks in groups.items():
            if not pair.startswith(k):continue
            ans.extend(gl.run(pair,tracks,'lod',True,directory) if name in ['overlay','grip']else guarded.job(pair,tracks,'lod',directory,96))
        data[name]=ans
    assert len(data['base'])>0
    stats['total']=sum(r['total']for rs in data.values()for r in rs)
    stats['wr']=sum(r['wr']for rs in data.values()for r in rs)
    save(D/'fitted'/(k+'.json'),data)
    return stats
if __name__=='__main__':
    import shutil
    (D/'fitted').mkdir(exist_ok=True);(D/'primary_masks').mkdir(exist_ok=True)
    a,b=variants.extra();extra=dict(alias=a,overlay=b)
    base=dict(base=load(D/'routes.json'),grip=gl.pairs(),old=legacy.paths())
    keys=sorted({g[:12]for g in a}|{g[:12]for g in b})
    start=time.time()
    with ThreadPoolExecutor(7)as pool:
        gl.pool=guarded.pool=pool
        for k in keys:
            if (D/'fitted'/(k+'.json')).exists():continue
            while not (D/'post'/(k+'.json')).exists():time.sleep(4)
            while True:
                log=(D/'var-run.log').read_text()
                if 'Traceback'in log:raise RuntimeError(log[-400:])
                if 'DONE'in log or (log.splitlines()[-1].startswith('overlay ')and log.splitlines()[-1].split()[1][:12]>k):break
                time.sleep(3)
            result=eval_key(k,extra,base,pool)
            print(k,result,round(time.time()-start,1),flush=True)
    print('DONE',len(keys))
