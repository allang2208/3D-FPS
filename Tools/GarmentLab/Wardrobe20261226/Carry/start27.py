from carry import *
import shutil
stage=ac/'Contact27'
sources=author/'Contact27'
deliver=art/'Contact27'
temporary=cache/'Contact27'
for root in (stage,sources,deliver,temporary):root.mkdir(parents=True,exist_ok=True)
def init():
    original=read(ac/'After/inventory.json')
    cfg=[]
    for k in ('player_body','modular_outfits','items'):
        path=DATA/(k+'.json')
        f=stage/'Before'/path.name
        f.parent.mkdir(exist_ok=True,parents=True)
        if not f.is_file():shutil.copyfile(path,f)
        cfg.append(read(f))
    assert references(*cfg)==references(*read3('After'))and roster()==sets
    proof={}
    for k in ids|set(original['assets']):
        r=original['assets'].get(k)or read(ac/'Before/inventory.json')['assets'][k]
        if not disk(r['ref']).exists()or sha(disk(r['ref']))!=r['sha256']:raise ValueError('stale '+r['ref'])
        proof[k]=r['sha256']
    refs={}
    for sex in rigs:
        m,b=rigged(cfg[1],sex),rigged(cfg[0],sex)
        for g in sets:
            g0=outfit(m,b,sex,g);q=m['items'][g['pieces'][1]];under=q.get('underlayer_meshes',{})
            for p in ('pants','boots'):g0[p]=under.get(g0[p],g0[p])
            for role,ref in g0.items():
                a=refs.setdefault(key(ref),dict(ref=ref,roles=[]))
                a['roles'].append([sex,g['id'],role])
    for k,a in refs.items():
        a['sha256']=sha(disk(a['ref']))
        if read(work/'Mesh'/(k+'.json'))['sha256']!=a['sha256']:raise RuntimeError(a['ref'])
    save(stage/'Before/reference.json',dict(resolved=refs,signed=proof,ids=sorted(ids)))
    print('CARRY_FROZEN',len(proof),len(refs))
if __name__=='__main__':init()
