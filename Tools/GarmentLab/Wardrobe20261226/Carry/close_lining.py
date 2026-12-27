"""Fix the two inverted/flat lower levels of the charcoal underlayer on guard legs."""
from close_stage import *
private=root/'HostLining2'
targets=read(work/'Close27/linked.json')
selection={k:r for k,r in targets.items()if '/Waist/Jason/SK_PG_Jason_ue_field_sweater_charcoal_'in r['ref']}
assert len(selection)==2
def copyof(r):return private/'Content'/(r['ref'][6:]+'.uasset')
def backup(k,r):return root/'Before'/k/(r['sha256']+'.uasset')
def prepare():
    for k,r in selection.items():
        f=disk(r['ref'])
        assert sha(f)==r['sha256']
        for p in (copyof(r),backup(k,r)):
            assert p.resolve().is_relative_to(root.resolve())
            p.parent.mkdir(exist_ok=True,parents=True)
            if not p.exists():shutil.copyfile(f,p)
        assert sha(backup(k,r))==r['sha256']
    for name in ('Old','New'):(root/('Lining'+name)).mkdir(exist_ok=True)
    save(root/'linked.json',targets)
def compare(apply=False):
    import metrics as mm
    import numpy as np
    source=read(review_dir/'final.json')['meshes']
    data=read(root/'lining_saved.json')
    changes=read(root/'applied.json')
    links=read(root/'lining_checked.json')
    for k,r in selection.items():
        src=source[k];res=links[k]
        assert res['skeleton']==src['skeleton']and res['slots']==src['slots'] and not res['cloth']
        assert sha(copyof(r))==data[k]and sha(backup(k,r))==r['sha256']
        assert sha(disk(r['ref']))in (r['sha256'],data[k])
        B,a=mm.unpack(k,folder=root/'LiningOld')
        b,z=mm.unpack(k,folder=root/'LiningNew')
        print(r['ref'].split('/')[-1],[x['tris']for x in a],[x['tris']for x in z])
        assert B==b and len(z)==3 and all(hi['tris']>lo['tris']>0 for hi,lo in zip(z,z[1:]))
        for f in ('v','t','normal','tex','w','sec'):assert np.array_equal(z[0][f],a[0][f]),f
        for layer in z:
            t=layer['t'];v=layer['v'];w=layer['w']
            norms=np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1)
            assert np.all(norms>1e-7)and (np.sum(layer['normal']**2,axis=1)>.8).all()
            assert set(mm.slots(layer))==set(mm.slots(a[0]))
            assert np.all(abs(np.bincount(w['v'],weights=w['w'],minlength=len(v))[np.unique(t)]-1)<.001)
    if not apply:return
    for k,r in selection.items():
        f=disk(r['ref'])
        if sha(f)!=data[k]:
            tmp=f.with_suffix('.'+str(os.getpid())+'.liningtmp')
            if tmp.exists():raise RuntimeError(tmp)
            shutil.copyfile(copyof(r),tmp)
            if sha(f)!=r['sha256']or sha(tmp)!=data[k]:raise RuntimeError(f)
            tmp.replace(f)
        assert sha(f)==data[k]
        changes[k]=dict(kind='lining',ref=r['ref'],backup=str(backup(k,r)),source=r['sha256'],final=data[k],actual=str(f.resolve()),before_bytes=backup(k,r).stat().st_size,final_bytes=f.stat().st_size)
    save(root/'applied.json',changes)
if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:compare(sys.argv[1]=='apply')
