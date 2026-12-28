"""Follow the configured grip consumer even when the weapon shares another family's clip."""
from routes import *
import matrix,guarded,grip_layers as gl,legacy
def extra():
    normal=load(D/'routes.json')
    more=collections.defaultdict(set)
    extra_grips=collections.defaultdict(list)
    def include(k,p,r=None):
        assert settings[k]['bones'].split('.')[0]==seqs[p]['skeleton'],(k,p)
        for pair,original in normal.items():
            if not (pair.endswith(k)or pair in [x+'_'+x for x in alias.get(k,[])]):continue
            if p in original:continue
            more[pair].add(p)
            if r and r['bones']and not r['retained']:extra_grips[pair].append(r)
    for p,data in seqs.items():
        if '/Saiga12K/'in p and data['skeleton'].endswith('/SK_M4_HK416_Skeleton'):include('1c1b1bdd7528',p)
    for r in load(D/'grips.json'):
        p=r['playback'];c=r['profile'].lower()
        if p not in seqs:continue
        k=carrier(p,seqs[p]['skeleton'])
        if '/saiga12k/'in c:include('1c1b1bdd7528',p,r)
        elif '/svch/'in c:include('dcc972ea4a4c',p,r)
        elif '/ue_a762/'in c:include('e0cb48da41c7',p,r)
        elif '/rsh12/'in c or '/ue_rsh12/'in c:
            j={'9dffa645b311':'766bd190a35b','6015933acea4':'cead43e5670c','7227cfd1311f':'097a7414d973'}.get(k)
            if j:include(j,p,r)
    return {k:sorted(v)for k,v in more.items()},extra_grips
if __name__=='__main__':
    maps=extra()
    print('extra',[(len(g),sum(map(len,g.values())))for g in maps])
    if len(sys.argv)<2:sys.exit()
    start=time.time()
    with ThreadPoolExecutor(8)as pool:
        matrix.pool=gl.pool=guarded.pool=pool
        for name,g in zip(['alias','overlay'],maps):
            label=name+'_'+sys.argv[1]
            folder=D/(label+'_counts');folder.mkdir(exist_ok=True)
            assert not list(folder.glob('*.npy'))
            n=0
            with (D/(label+'.jsonl')).open('w')as f:
                for pair,tracks in sorted(g.items()):
                    after=sys.argv[1]=='after'
                    if name=='alias':
                        rows=guarded.job(pair,tracks,'lod',folder,96) if after else matrix.run_pair(pair,tracks,'lod',folder)
                    else:rows=gl.run(pair,tracks,'lod',after,folder)
                    for r in rows:
                        assert 'error' not in r,r
                        f.write(json.dumps(r)+'\n')
                    n+=len(rows);f.flush();print(name,pair,n,round(time.time()-start,1))
    print('DONE')
