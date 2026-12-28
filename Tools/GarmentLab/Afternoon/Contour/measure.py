"""Garment edition checks on the actual export, not the pattern mock-up."""
from pathlib import Path
from collections import Counter
from PIL import Image
import numpy as np,os,json,hashlib,sys
root=Path(os.environ['DN_WORK'])
review=Path(os.environ['AF_REVIEW'])
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def product(directory):
    f=directory/'Game/WhiteDragon.json'
    d=read(f)
    rig=read(directory/'Author/rig.json')
    v=np.array(d['positions'])
    uv=np.array(d['uv'])
    n=np.array(d['normals'])
    w=d['weights']
    t=np.asarray(d['triangles'])
    sums=np.asarray([sum(q[1] for q in x) for x in w])
    ids=np.asarray([q[0] for x in w for q in x],int)
    miss=int(np.sum((ids<0)|(ids>=len(d['bones']))))
    slots=np.asarray(d['slots'])
    assert d['bones']==[item['name'] for item in rig['bones']]
    assert t.min()>=0 and t.max()<len(v) and len(w)==len(uv)==len(n)==len(v)
    assert len(slots)==len(t)==sum(sz for name,sz in d['sections'])
    assert np.isfinite(v).all() and np.isfinite(n).all() and np.isfinite(uv).all() and np.isfinite(sums).all()
    count=max(map(len,w))
    assert miss==0 and np.max(abs(sums-1))<1.e-5 and count<=8
    pos=v[t]
    area=np.linalg.norm(np.cross(pos[:,2]-pos[:,0],pos[:,1]-pos[:,0]),axis=1)*.5
    tu,tv=np.diff(uv[t],axis=1).transpose(1,0,2)
    chart=.5*np.abs(tu[:,0]*tv[:,1]-tu[:,1]*tv[:,0])
    cursor=0;by_tag=Counter();parts={};zero=Counter();bad=Counter()
    for name,num in d['sections']:
        span=slice(cursor,cursor+num)
        if name in ('Boot_l','Boot_r','Welt_l','Welt_r','Turned_boot_trim','Ankle_keeper','Waist','Strap_front','Strap_back'):
            parts.setdefault(name,[]).append(t[span])
        if np.any(area[span]<1.e-8):zero[name]+=int(np.sum(area[span]<1.e-8))
        if np.any(chart[span]<1.e-12):bad[name]+=int(np.sum(chart[span]<1.e-12))
        by_tag[name]+=num
        cursor+=num
    edges=np.sort(np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),axis=1)
    _,counts=np.unique(edges,axis=0,return_counts=True)
    nonmanifold=int(np.sum(counts>2))
    if directory==root and nonmanifold:raise ValueError('Unsplit edge fans: '+str(nonmanifold))
    sizes={}
    for side in 'lr':
        ids=np.unique(np.vstack(parts['Boot_'+side]+parts['Welt_'+side]))
        p=v[ids]
        k=1 if side=='l' else -1
        if 'Turned_boot_trim' in parts:
            for band in parts['Turned_boot_trim']:
                pts=v[np.unique(band)]
                if pts[:,0].mean()*k>0:p=np.vstack([p,pts])
        track={}
        for label,z0,z1 in [('shaft',31,39),('ankle',10,15),('foot',-1,6)]:
            section=p[(p[:,2]>=z0)&(p[:,2]<=z1)]
            track[label]=dict(width_cm=round(float(np.ptp(section[:,0])),3),depth_cm=round(float(np.ptp(section[:,1])),3))
        sizes[side]=track
    scale=sum(val for name,val in by_tag.items() if name.startswith(('Scale_','Shell_mantle_')))
    tables={}
    for i,label in enumerate(('Cloth','Findings','Trims','Keratin','Hide','Calfskin')):
        if i>slots.max():continue
        maps={}
        for role in ('BaseColor','NormalDX','NormalGL','ORM'):
            tex=directory/'Game'/(label+'_'+role+'.png')
            with Image.open(tex) as im:
                maps[role]=[im.width,im.height]
                if role=='ORM':
                    values=np.asarray(im)
                    rough=np.percentile(values[:,:,1],[5,50,95]).astype(int).tolist()
                    metal=int(values[:,:,2].max())
                if role=='NormalDX':dx=np.array(im,dtype=np.uint8)
                if role=='NormalGL':
                    gl=np.array(im,dtype=np.uint8)
                    assert np.array_equal(dx[:,:,0],gl[:,:,0]) and np.array_equal(dx[:,:,1],255-gl[:,:,1]) and np.array_equal(dx[:,:,2],gl[:,:,2])
        assert len(set(map(tuple,maps.values())))==1
        if label in ('Cloth','Keratin','Hide','Trims','Calfskin'):assert metal==0
        tables[label]=dict(triangles=int(np.sum(slots==i)),size=maps['BaseColor'],roughness_p05_50_95=rough,metal_max=metal,green_inverted=True)
    return dict(sha256=sha(f),driver_hash=rig['source']['sha256'],vertices=len(v),triangles=len(t),max_influences=count,invalid_bones=miss,
        peak_weight_error=float(abs(sums-1).max()),bone_count=len(d['bones']),bounds=v.min(0).round(3).tolist()+v.max(0).round(3).tolist(),
        boots=sizes,scales_triangles=scale,scales_count=scale//(264 if directory.name=='R7' else 176),
        degenerate_triangles=dict(zero),uv_zero_area=dict(bad),nonmanifold_edges=nonmanifold,materials=tables)
baseline=globals().get('baseline','R7')
stats={key:product(root.parent/key) for key in (baseline,root.name)}
assert stats[baseline]['driver_hash']==stats[root.name]['driver_hash']
review.mkdir(exist_ok=True,parents=True)
(review/'measurements.json').write_text(json.dumps(stats,indent=2))
for key,s in stats.items():
    print(key,s['boots']['l'],s['scales_count'],s['max_influences'],s['degenerate_triangles'],s['uv_zero_area'])
