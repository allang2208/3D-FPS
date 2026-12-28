"""Compare authored/staged/reloaded shapes, original bindings and non-skin polygons."""
from meshio10 import *
from sculpt import geom,unit
from collections import Counter
def unpack(a):
    key=a.k
    other=(W/'swap'/(key+'_0.bin')).exists()
    path=W/('swap' if other else 'patch')/(key+'_0.bin')
    with path.open('rb') as f:
        def read(n):return struct.unpack('<'+'i'*n,f.read(n*4))
        magic,nv,nc,nm=read(4)
        assert magic==(101024 if other else 101023)
        if other:
            v=np.fromfile(f,dtype=a.v.dtype,count=nv)
            c=np.fromfile(f,dtype=[('mat','i4'),('tri',[('id','i4'),('n','3f4'),('tg','3f4'),('s','f4'),('uv','8f4')],3)],count=nc)
            ids=c['tri']['id']
            n=c['tri']['n'];tg=c['tri']['tg'];uv=c['tri']['uv'][...,:2];mats=c['mat']
            morph={}
        else:
            pos=np.fromfile(f,dtype=[('id','i4'),('p','3f4')],count=nv)
            assert np.array_equal(pos['id'],a.v['id'])
            v=a.v.copy();v['p']=pos['p']
            ids=a.t
            c=np.fromfile(f,dtype=[('id','i4'),('n','3f4'),('uv','2f4'),('tg','3f4'),('s','f4')],count=nc)
            ii=np.full(c['id'].max()+1,-1);ii[c['id']]=np.arange(nc)
            assert (ii[a.c['id']]>=0).all()
            c=c[ii[a.c['id']]]
            mats=a.c['mat'][:,0]
            n=c['n'];tg=c['tg'];uv=c['uv']
            morph={name:(a.lookup[arr['v']],arr['d']) for name,arr in a.morph.items()}
        changed=[]
        for _ in range(nm):
            name=f.read(read(1)[0]).decode()
            changed.append(name)
            ds=np.fromfile(f,dtype=[('id','i4'),('d','3f4')],count=read(1)[0])
            morph[name]=(ds['id'] if other else a.lookup[ds['id']],ds['d'])
        assert not f.read(1)
    assert np.isfinite(tg).all() and np.max(abs(np.linalg.norm(tg,axis=2)-1))<.001
    assert np.max(abs(np.linalg.norm(n,axis=2)-1))<.001
    return v,ids,n,uv,mats,morph,changed

def normals_bad(p,t,n):
    dots=(unit(geom(p,t))*n.mean(1)).sum(1)
    return (dots*np.sign(dots.sum()))<-.00001

def inspect(k,phase):
    a=Mesh(k)
    v,t,n,uv,mat,morph,changed=unpack(a)
    p=v['p'].astype(float)
    assert (uv>=0).all() and (uv<=1).all() and (t>=0).all() and (t<len(v)).all()
    assert np.isfinite(p).all() and np.isfinite(n).all()
    assert set(a.runtime).issubset(morph)
    dom=a.names[v['bone'][np.arange(len(v)),v['w'].argmax(1)]]
    sides={s[-1] for s in dom if s.startswith('hand_')}
    for side in sides:
        assert 'JC_ElbowFlex75_'+side.upper() in morph
        assert sum(n.startswith('JC_Wrist') and n.endswith('_'+side.upper())for n in morph)==4
    before=normals_bad(a.p,a.t,a.n);after=normals_bad(p,t,n)
    small=(np.linalg.norm(geom(p,t),axis=1)<1e-9)
    result=dict(triangles=len(t),before=int(before.sum()),after=int(after.sum()),zero=int(small.sum()),wrists=sum(k.startswith('JC_Wrist') for k in morph),shapes=len(morph))
    if len(t)==len(a.t):
        dx=np.linalg.norm(p-a.p,axis=1)*10
        tip=np.array(['_03_' in s for s in dom])
        result.update(new_bad=int((after&~before).sum()),tip_mm=float(dx[tip].max(initial=0.)),max_mm=float(dx.max()))
    if phase!='author':
        b=Mesh(k,phase)
        assert a.bones==b.bones,'bind'
        assert a.other==b.other,'non-skin surface'
        assert len(a.slots)==len(b.slots),'slots'
        skin=set(mat.tolist())
        for i,(slot,ref) in enumerate(a.slots):
            assert slot==b.slots[i][0]
            if i not in skin: assert ref==b.slots[i][1],(ref,b.slots[i][1])
            else: assert b.slots[i][1].split('.')[-1]==('MI_Kaitlin_V10' if 'Kaitlin' in ref else 'MI_BareSkinV10'),b.slots[i]
        assert len(b.lod)==len(a.lod) and b.lod[0][1]==len(t),(b.lod,a.lod)
        assert set(morph)==set(b.runtime),(set(morph)-set(b.runtime),set(b.runtime)-set(morph))
        assert np.array_equal(b.c['mat'][:,0],mat),'skin materials'
        assert np.max(abs(b.uv-uv))<1e-6,'uv'
        assert np.max(abs(b.p[b.t]-p[t]))<1e-5,'positions'
        assert np.max(abs(b.n-n))<1e-5,'normal'
        link=np.full(len(v),-1);link[t.ravel()]=b.t.ravel()
        assert (link>=0).all() and np.unique(link).size==len(v)
        # UE sorts equal-weight influences on a rebuilt surface. Compare per joint.
        def dense_weights(rows):
            z=np.zeros((len(rows),len(b.names)),np.float32)
            np.add.at(z,(np.arange(len(rows))[:,None],rows['bone']),rows['w'])
            return z
        assert np.max(abs(dense_weights(b.v[link])-dense_weights(v)))<.00004,'skin weights'
        for name,(ix,delta) in morph.items():
            z=b.delta(name)[link]
            z[ix]-=delta
            assert np.linalg.norm(z,axis=1).max()<.0001,('morph',name)
        result['lods']=b.lod
    return result
if __name__=='__main__':
    import traceback
    phase=sys.argv[1];grp=sys.argv[2]
    results={};failed=[]
    for k,pk in group(grp).items():
        try:
            results[k]=inspect(k,phase)
        except Exception as e:
            print(k,pk,traceback.format_exc()[-280:])
            failed.append(k)
    save(W/(phase+'_'+grp+'.json'),dict(valid=results,failed=failed))
    print('done',len(results),'failed',len(failed),'folds',Counter((v['before'],v['after'],v['zero']) for v in results.values()))
    if failed:sys.exit(1)
