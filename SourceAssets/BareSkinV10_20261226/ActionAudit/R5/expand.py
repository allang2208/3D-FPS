"""Promote only observed fold vertices and their welded twins. Keep unrelated banks byte-identical."""
from trial import *
from pack import packet
def signatures(v):
    w=v.skin; bones=np.unique(w['i'][w['w']>0])
    mapped=np.zeros(len(v.m.v),bool);mapped[v.ids]=True
    morph=[n for n,d in v.m.morph.items()if mapped[v.m.lookup[d['v']]].any()]
    return tuple(v.m.names[bones]),tuple(morph)
def covered(k,v,ids):
    # Reuse only joints captured in the original pose. At the boundary of a
    # packet, promote an adjacent face on the same shared edge, so the full
    # support fan still fits within the available bone matrices.
    u=linked(k,k,'lod')
    t=u.weld[u.face[:,:3]]
    known=np.unique(v.skin['i'][v.skin['w']>0])
    missing=((u.skin['w']>0)&~np.isin(u.skin['i'],known)).any(1)
    if not missing.any():return ids
    outside=np.zeros(t.max()+1,bool)
    outside[u.weld[missing]]=1
    for _ in range(3):outside[t[outside[t].any(1)]]=1
    allowed=~outside[t].any(1)
    ix={int(f):i for i,f in enumerate(u.faceid)}
    actual=set()
    for f in sorted(ids):
        j=ix[f]
        if allowed[j]:actual.add(f);continue
        score=np.isin(t,t[j]).sum(1)*allowed
        assert score.max()>=1,(k,f)
        i=int(score.argmax())
        actual.add(int(u.faceid[i]))
        print('shared edge',k,f,'via',u.faceid[i],'corners',score[i])
    return actual
def build(tag,targets):
    root=V/tag;mask=root/'mask';packets=root/'packets'
    for d in (mask,packets):d.mkdir(exist_ok=True,parents=True)
    records=load(D/'packets.json')
    for row in records:
        k=row['key']
        if not targets.get(k):continue
        base=compact(k,k,'lod')
        a=np.load(D/'lod_mask'/(k+'.npy'))
        chosen=covered(k,base,targets[k])
        a[np.array(sorted(chosen),int)]=1
        row['anchors']=sorted(chosen)
        np.save(mask/(k+'.npy'),a)
        new=compact(k,k,'lod',mask)
        b,c=signatures(base);bb,cc=signatures(new)
        print(k,len(targets[k]),base.no,new.no, 'extra',list(set(bb)-set(b)),list(set(cc)-set(c)),flush=True)
        assert b==bb and c==cc,(k,b,bb,c,cc)
        row.update(packet(k,mask,packets))
    save(root/'packets.json',records)
    save(root/'added.json',{k:sorted(s)for k,s in targets.items()})
def gather(tag,srcs):
    targets=collections.defaultdict(set)
    for src in srcs:
        if (V/src/'added.json').is_file():
            for k,s in load(V/src/'added.json').items():targets[k].update(s)
        for fp in (V/src).glob('*.csv.hits'):
            k=fp.name.split('.')[0].split('_')[-1]
            cnt=np.fromfile(fp,'i4')
            if not cnt.any():continue
            folder=V/src.replace('runtime_','')/'mask'
            v=compact(k,k,'lod',folder if(folder/(k+'.npy')).exists()else None)
            assert len(cnt)==len(v.face)
            targets[k].update(v.faceid[cnt>0].tolist())
    build(tag,targets)
if __name__=='__main__':gather(sys.argv[1],sys.argv[2:])
