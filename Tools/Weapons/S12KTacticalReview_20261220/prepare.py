"""Align the render mesh with the project accessory frame in model mm."""
from pathlib import Path
import numpy as np,json,os,sys,hashlib
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
T=Path(__file__).resolve().parent;P=T.parents[2];W=P/'Work'/T.name
B=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
out=B.parent/'ArtReviews/Weapons'/T.name
group='S12K_GripR2_20261219'
A=B/'SourceAssets/Weapons'/group
R=B/'ResonancePose_20261220/Game_R2'
def read(f):return json.loads(f.read_text('utf-8-sig'))
def save(key,**kw):np.savez_compressed(W/(key+'.npz'),**kw)
def compact(v,f):
    ids,idx=np.unique(f.ravel(),return_inverse=True)
    return v[ids],idx.reshape(-1,3)
def mesh():
    with (W/'body.bin').open('rb') as f:
        n,size=np.fromfile(f,'<i4',2)
        v=np.fromfile(f,'<f4',3*n).reshape(-1,3);t=np.fromfile(f,'<i4',size).reshape(-1,3)
    skeleton=P/'Work'/group/'Game07/final_skin.json'
    tr=next(b['world'] for b in read(skeleton)['bones'] if b['name']=='WPN_root')
    p=(v-10*np.array(tr[:3]))@Rotation.from_quat(tr[3:7]).as_matrix()
    # Match against the Finish11 front and handguard vertex sets to omit the
    # reference arms. Measurements use render triangles from the live package.
    src=np.load(A/'Finish10/exterior.npz')
    ids=np.unique(src['t'][~np.isin(src['part'],['Handguard','GasTube'])])
    groups=[np.load(A/'Finish11/handguard.npz')['v']*10,np.load(A/'Finish11/front.npz')['v']*10,src['v'][ids]*10]
    points=np.vstack(groups)
    dist=cKDTree(p).query(np.vstack(groups[:2]))[0]
    if dist.max()>.002:raise RuntimeError('Different front revision')
    err,ind=cKDTree(points).query(p)
    r=t[(err[t]<.002).all(1)]
    a,f=compact(p,r)
    save('shell',p=a,f=f)
    u,j=compact(p,r[(ind[r]<len(groups[0])).all(1)])
    save('guard',p=u,f=j)
    stats=dict(root=tr,matched_front_vertices=len(dist),max_vertex_delta_mm=float(dist.max()),triangles=len(f),guard_triangles=len(j),source=read(W/'input_hashes.json')['Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny'])
    (W/'registration.json').write_text(json.dumps(stats,indent=2))
    print(stats)
def hands():
    w=P/'Work/ResonancePose_20261220/Game_R2'
    n='saiga12k_0'
    ref=read(R/'plan.json')['catalog'][n]
    guide=np.load(R/'Source/Contacts'/f'{n}.npz')['frames']
    for kind in ('gloves','skin'):
        h=np.load(w/(ref[kind]+'_hand.npz'))
        points=np.c_[h['v'],np.ones(len(h['v']))]
        mat=(np.einsum('nij,kj->kni',h['B'],points)*h['W'][:,:,None]).reshape(len(points),-1)
        v=np.array([mat@q[:,:3].transpose(0,2,1).reshape(-1,3) for q in guide])
        save('angled_'+kind,p=v,f=h['f'])
        print(kind,'R2 range',v.min((0,1)),v.max((0,1)))
    sys.path.insert(0,str(P/'Tools'/group))
    import field
    field.O=P/'Work'/group/'Game07'
    import hand
    hand.sk=read(field.O/'final_skin.json')
    rig=hand.Skin(1,True)
    raw=list(hand.sk['skin']['vertices'])
    idx={int(key):i for i,key in enumerate(raw)}
    triangles=np.array([[idx[id] for id in tri] for tri in hand.sk['skin']['triangles'] if all(id in idx for id in tri)])
    # Use exactly the same vertex subset as the project's left hand solver.
    selected=np.array([i for i,v in enumerate(hand.sk['skin']['vertices'].values()) if hand.sk['bones'][max(v['w'],key=lambda x:x[1])[0]]['name'] in [hand.hh]+hand.fingers+[n for n in hand.left if 'arm' in n]])
    mapped=np.full(len(idx),-1,int);mapped[selected]=np.arange(len(selected))
    assert len(selected)==rig.count
    triangles=mapped[triangles];triangles=triangles[(triangles>=0).all(1)]
    for k in ['base','canted','prism','vertical','tactical_vertical']:
        phases=[];labels=[]
        for tag in ['idle','aim_idle','super_sprint_in','super_sprint_out']:
            a=hand.source(tag,'Installed/'+k)
            nums=[0] if tag in ('idle','aim_idle') else (list(range(len(a))) if k=='base' else np.unique(np.linspace(0,len(a)-1,13).round().astype(int)).tolist())
            positions=rig.at(a[nums])*10
            phases.extend(positions)
            labels.extend([tag+'/'+str(i) for i in nums])
        save(k+'_skin',p=np.array(phases),f=triangles,labels=labels)
        print(k,len(triangles),phases[0].min(0),phases[0].max(0))
if __name__=='__main__':mesh();hands()
