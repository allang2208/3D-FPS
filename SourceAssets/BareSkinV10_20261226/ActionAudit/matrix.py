"""Multi-carrier audit. Routes include both sides, equipped skins and embedded arms."""
from scan import *
def read_lod(k):
    m=Mesh(k,'check')
    with (D/'lod'/(k+'.bin')).open('rb') as f:
        def read(fmt):
            s=struct.Struct('<'+fmt)
            return s.unpack(f.read(s.size))
        def i():return read('i')[0]
        def string():
            count=i()
            return f.read(count)[:-1].decode() if count>=0 else f.read(-2*count)[:-2].decode('utf-16-le')
        m.numverts,sections=read('ii')
        m.sections=np.fromfile(f,'4i4',count=sections)
        m.v=np.fromfile(f,dtype=m.v.dtype,count=i())
        m.lookup=np.full(m.numverts,-1,'i4');m.lookup[m.v['id']]=np.arange(len(m.v))
        indices=np.fromfile(f,dtype='i4',count=i())
        m.t=m.lookup[indices].reshape(-1,3)
        assert m.t.min()>=0
        m.p=m.v['p'].astype(float)
        m.morph={string():np.fromfile(f,dtype=[('v','i4'),('d','3f4')],count=i())for j in range(i())}
        assert not f.read(1)
        m.dom=m.names[m.v['bone'][np.arange(len(m.v)),m.v['w'].argmax(1)]]
    return m
@lru_cache(maxsize=5)
def linked(k,leader,phase):
    m=read_lod(k) if phase=='lod' else Mesh(k,'check')
    r=Rig(k,m)
    if leader!=k:
        other=rig(leader);lst={n:i for i,n in enumerate(other.names)}
        # Use the leader's locals in its own hierarchy. Map by name, retaining the
        # carrier's inverse bind when the two rest poses differ.
        mapping=np.array([lst.get(n,-1)for n in r.names])
        used=np.unique(r.skin['i'][r.skin['w']>0])
        if mapping[used].min()<0:raise ValueError('unmapped bones '+str([r.names[i]for i in used if mapping[i]<0]))
        r.skin['i']=np.maximum(0,mapping[r.skin['i']])
        ref=other.refs.copy()
        ref[mapping[used]]=r.refs[used];r.refs=ref
        r.parents=other.parents;r.nb=other.nb;r.loc=other.loc;r.names=other.names;r.ix=other.ix.copy()
        r.ix[:17 if 'l'not in layout[k]['sides']else 0]=-1
        if 'r'not in layout[k]['sides']:r.ix[17:]=-1
        r.leader=other
    return r
def run_pair(pair,paths,phase,report):
    k,l=pair.split('_')
    try:v=linked(k,l,phase)
    except Exception as ex:return [dict(mesh=k,leader=l,error=str(ex),clips=len(paths))]
    hit_total=np.zeros(len(v.face),'i8')
    ans=[]
    def inner(n):
        a=Anim(n);x=v.inputs(a)
        m,tot,_,_=v.run(x)
        bad=m['l']+m['r'];wr=m['wl']+m['wr']
        return dict(mesh=k,leader=l,path=n,keys=a.n,frames_bad=int((bad>0).sum()),total=int(bad.sum()),max=int(bad.max()),wr=int(wr.sum()),worst=int(bad.argmax()),front=int(m['front'].sum()),wfront=int(m['wfront'].sum())),tot
    for item,tot in pool.map(inner,paths):
        hit_total+=tot;ans.append(item)
    f=report/(k+'.npy')
    hit=np.load(f)if f.exists()else np.zeros(len(v.m.t),'i8')
    hit[v.faceid]+=hit_total
    np.save(f,hit)
    return ans
if __name__=='__main__':
    phase=sys.argv[1];report=D/phase;report=report.parent/(report.name+'_counts')
    report.mkdir(exist_ok=True)
    start=time.time();n=0
    routes=load(D/'routes.json')
    with ThreadPoolExecutor(10) as pool,(D/(phase+'_matrix.jsonl')).open('w')as f:
        for pair in sorted(routes):
            rows=run_pair(pair,routes[pair],phase,report)
            for row in rows:f.write(json.dumps(row)+'\n')
            f.flush();n+=len(rows)
            print(pair,n,int(time.time()-start),rows[0].get('error',''),flush=True)
    print('DONE',n,time.time()-start)
