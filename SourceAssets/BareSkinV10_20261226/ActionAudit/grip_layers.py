"""Reproduce FWeaponGripTrack::Sample and FWeaponGripClip::ApplyLocal on data model keys."""
from matrix import *
from scipy.spatial.transform import Slerp
from routes import alias
def inputs(v,r):
    seq=Anim(r['playback']);x=v.inputs(seq)
    if r['retained']:return x
    time_grid=np.minimum(np.arange(len(x))/seq.fps,r['duration'])
    with (D/'grips'/(r['id']+'.bin')).open('rb') as f:
        for name,n in r['bones']:
            times=np.fromfile(f,'<f4',count=n).astype(float);values=np.fromfile(f,'<f4',count=n*10).reshape(n,10).astype(float)
            if name not in v.names:continue
            assert np.isfinite(values).all() and np.isfinite(times).all()
            bone=v.names.index(name)
            times,ii=np.unique(times,return_index=True);values=values[ii]
            tm=time_grid.clip(times[0],times[-1])
            for ch in [0,1,2,7,8,9]:x[:,bone,ch]+=np.interp(tm,times,values[:,ch])
            rq=Rotation.from_quat(values[:,3:7])
            delta=Slerp(times,rq)(tm)if len(times)>1 else rq[0]
            x[:,bone,3:7]=(delta*Rotation.from_quat(x[:,bone,3:7])).as_quat()
        assert f.read(1)==b''
    return x

def pairs():
    groups=collections.defaultdict(list)
    skipped=[];routes=load(D/'routes.json')
    for r in load(D/'grips.json'):
        if r['playback'] not in seqs:
            skipped.append(r);continue
        path=r['playback'];sk=seqs[path]['skeleton']
        target=carrier(path,sk)
        if '/AKMBlackFalcon/'in r['profile']:target='304154337e2d'
        if not r['bones']or r['retained']:continue
        for label,paths in routes.items():
            if path in paths:groups[label].append(r)
    save(D/'grips_unmatched.json',skipped)
    return groups
def run(pair,rows,phase,useguard,folder):
    k,l=pair.split('_')
    if useguard:
        from guarded import compact,simulate
        v=compact(k,l,phase)
    else:v=linked(k,l,phase)
    hit_total=np.zeros(len(v.m.t),'i8')
    def worker(r):
        x=inputs(v,r)
        if useguard:met,cnt,_=simulate(v,x,96)
        else:met,cnt,_,_=v.run(x)
        total=met['l']+met['r']
        return dict(id=r['id'],mesh=k,leader=l,path=r['playback'],profile=r['profile'],keys=len(met),total=int(total.sum()),wr=int((met['wl']+met['wr']).sum()),front=int(met['front'].sum()),wfront=int(met['wfront'].sum()),frames_bad=int((total>0).sum()),worst=int(total.argmax()),max=int(total.max())),cnt
    results=[]
    for result,hits in pool.map(worker,rows):
        results.append(result);hit_total[v.faceid]+=hits
    if folder:
        f=folder/(k+'.npy')
        if f.exists():hit_total+=np.load(f)
        np.save(f,hit_total)
    return results
if __name__=='__main__':
    phase=sys.argv[1];mode=sys.argv[2]
    groups=pairs();n=0;start=time.time()
    folder=D/(phase+'_grip_'+mode+'_counts');folder.mkdir(exist_ok=True)
    print('groups',len(groups),'layers',sum(len(v)for v in groups.values()),'unmatched',len(load(D/'grips_unmatched.json')))
    with ThreadPoolExecutor(8) as pool,(D/(phase+'_grip_'+mode+'.jsonl')).open('w') as f:
        for pair,rows in sorted(groups.items()):
            res=run(pair,rows,phase,mode=='after',folder)
            for item in res:f.write(json.dumps(item)+'\n')
            f.flush();n+=len(res)
            print(pair,n,round(time.time()-start,2))
    print('DONE',n)
