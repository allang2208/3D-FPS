"""Use the actual signed-face lists from a formal run to extend only the measured skin neighbourhood."""
from expand import *
import csv
from fit import apply
from delta_scan import patch
def add(tag,base,names,rings):
    old=load(V/base/'packets.json')
    targets=collections.defaultdict(set)
    for k,ids in load(V/base/'added.json').items():targets[k].update(ids)
    extra=collections.defaultdict(set)
    for name in names:
        for p in (D/'Live/Official'/name).glob('*.geometry'):
            data=collections.defaultdict(set)
            for r in csv.reader(p.open()):
                if len(r)==13 and int(r[4]):
                    data[r[1]].update(map(int,r[12].split('|')))
            for n,s in data.items():
                ks=[a['key']for a in old if a['path'].split('/')[-1]==n]
                if len(ks)>1:
                    # Resolve repeated short asset names against the capture's exact package IDs.
                    observed={s['mesh'] for s in load(V/'runtime_original/foldprobe02.json')if s['role']==('guest'if p.stem=='rejoin'else p.stem)}
                    ks=[k for k in ks if k in observed]
                assert len(ks)==1,(n,ks)
                k=ks[0];folder=V/base/'mask'
                v=compact(k,k,'lod',folder if (folder/(k+'.npy')).exists()else None)
                extra[k].update(v.faceid[list(s)].tolist())
    for k,ids in extra.items():
        u=linked(k,k,'lod')
        t=u.weld[u.face[:,:3]]
        region=np.isin(u.faceid,list(ids))
        assert region.sum()==len(ids)
        for _ in range(rings):region|=np.isin(t,t[region]).any(1)
        print('promote',k,sorted(ids),int(region.sum()))
        targets[k].update(u.faceid[region].tolist())
    assert extra
    build(tag,targets)
    n=apply(tag,'r11',None,False,['foldprobe01','foldprobe02'])
    assert not n
    patch(tag,'r11',5)
if __name__=='__main__':add(sys.argv[1],sys.argv[2],sys.argv[4:],int(sys.argv[3]))
