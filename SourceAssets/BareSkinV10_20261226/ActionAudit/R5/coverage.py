"""Replay the exact saved pre/post pairs. Keep every failure and its offsets for follow-up."""
from trial import *
from collections import Counter
import os,traceback
def verify_inputs():
    verified=load(D/'Live/Official/verified.json')
    before=D/'Live/Official'
    records=load(D/'packets.json');mesh_hashes=load(D/'inputs.json')['hashes']
    for r in records:
        assert sha(disk(r['path']))==mesh_hashes[r['path']],r['path']
        if r['outputs']:assert sha(P/'Content/ColdSteelData/FirstPersonArms/V10'/r['file'])==r['sha256']
    print('inputs',len(records),sum(bool(r['outputs'])for r in records),flush=True)
def run(pair,rows,lib,steps,pool):
    k,l=pair.split('_')
    v=compact(k,l,'lod')
    def worker(r):
        x=seq(r,v)
        m,c,d=simulate(v,x,steps)
        n=m['l']+m['r'];wr=m['wl']+m['wr'];b=n>0
        assert len(n)==r['keys']
        return dict(mesh=k,leader=l,path=r['path'],id=r.get('id',''),keys=len(n),prev=r['total'],prevwr=r['wr'],total=int(c.sum()),
            bad=int(b.sum()),wr=int(wr.sum()),peak=int(n.max()),mm=float(d[:,0].max()),area=float(d[:,1].max()),refined=np.flatnonzero(d[:,2]).tolist(),indices=np.flatnonzero(b).tolist(),faces=v.faceid[c>0].tolist())
    return list(pool.map(worker,rows))
if __name__=='__main__':
    tag=sys.argv[1];activate(tag)
    target=V/('results_'+tag);target.mkdir(exist_ok=True)
    start=time.time()
    verify_inputs()
    sets=grouped()
    overall=Counter()
    with ThreadPoolExecutor(int(sys.argv[2]))as pool:
        for label,rows in sorted(sets.items()):
            if len(sys.argv)>3 and label[:12]not in sys.argv[3:]:continue
            dest=target/(label+'.json')
            if dest.is_file():rs=load(dest)
            else:
                rs=run(label,rows,tag,96,pool)
                save(dest,rs)
            assert len(rows)==len(rs)
            c=Counter({name:sum(t[name]for t in rs)for name in ['keys','prev','prevwr','total','bad','wr']})
            c['pairs']=len(rs)
            overall.update(c)
            print(label,overall['pairs'],overall['keys'],overall['total'],c['total'],max(t['mm']for t in rs),round(time.time()-start,1),flush=True)
    print('DONE',overall,round(time.time()-start,1))
