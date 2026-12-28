"""Use unmodified fit settings and report real size separately from the sign count."""
import gzip,guarded,grip_layers
from guarded import *
lib=ctypes.CDLL(str(D/'areas.dll'));lib.scan.argtypes=guarded.guard.scan.argtypes;guarded.guard=lib
profiles={r['id']:r for r in load(D/'grips.json')}
def job(r):
    v=compact(r['mesh'],r['leader'],'lod')
    x=grip_layers.inputs(v,profiles[r['id']])if 'id'in r else v.inputs(Anim(r['path']))
    m,c,d=simulate(v,x,96)
    assert int(c.sum())==r['total'],(r,int(c.sum()))
    take=(m['l']+m['r'])>0
    return dict(mesh=r['mesh'],leader=r['leader'],path=r['path'],id=r.get('id',''),worst=int(d[:,0].argmax()),tilt_mm=float(d[:,0].max()),area_mm2=float(d[:,1].max()),height_mm=float(d[:,2].max()),wr=r['wr']),d[take]
if __name__=='__main__':
    grouped=collections.defaultdict(list)
    with gzip.open(D/'matched.jsonl.gz','rt')as f:
        for row in map(json.loads,f):
            r=row['after']
            if r['total']:grouped[r['mesh'],r['leader']].append(r)
    rows=[];meas=[];start=time.time()
    with ThreadPoolExecutor(5)as pool:
        for (k,l),group in sorted(grouped.items()):
            compact(k,l,'lod')
            for item,d in pool.map(job,group):rows.append(item);meas.append(d)
            if len(rows)%30<3:print(k,len(rows),round(time.time()-start,1))
    d=np.concatenate(meas)
    assert len(d)==load(D/'summary.json')['after']['frames_bad']
    stats=dict(poses=len(d),signed_projection_mm=np.percentile(d[:,0],[50,90,95,99,100]).tolist(),area_mm2=np.percentile(d[:,1],[50,90,95,99,100]).tolist(),height_mm=np.percentile(d[:,2],[50,90,95,99,100]).tolist(),larger_than_0_1mm=int(np.sum(d[:,0]>.1)))
    print(stats)
    save(D/'areas.json',dict(stats=stats,rows=sorted(rows,key=lambda r:-r['tilt_mm'])))
