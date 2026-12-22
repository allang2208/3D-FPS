"""Fit all four render sections and the six simulation surfaces in the same rest frame."""
from anatomy import *
import os
from pathlib import Path
import shutil
from trimesh.triangles import closest_point,points_to_barycentric
out={}; weight={}; seam={}
def store(key,w):
    ix,vals=limited(w)
    out[key+'|bones']=ix;out[key+'|weights']=vals
    t=np.zeros_like(w);np.put_along_axis(t,ix,vals,1);weight[key]=t
store(BODY,skin_body(V,E))
# Archival weights for the entire uninterrupted reference body, not a second runtime body.
raw=np.load(B/'GarmentPilot_R1'/'Author/body.npz')
ref=raw['v']*1000
edges=np.unique(np.sort(np.vstack([raw['f'][:,[0,1]],raw['f'][:,[1,2]],raw['f'][:,[2,0]]]),1),axis=0)
i,x=limited(skin_body(ref,edges))
np.savez_compressed(A/'ReferenceBodyBind.npz',pos=raw['v'],triangles=raw['f'],bones=list(bones),indices=i,weights=x)
def panel(k,v):
    x,y,z=v.T
    if k in ['Cap','Brow']:return np.tile(one('head'),(len(v),1))
    if k in ['Gown','Surcoat']:
        # Shared asymmetric train along the rear, two independent knee-follow sections in front.
        a=torso(v)
        lr=[]
        for side in ['_r','_l']:
            lr.append(bands(-z,['thigh'+side,'skirt_01'+side,'skirt_02'+side],[-544,-294],[107,117]))
        front=mix(lr[0],lr[1],smooth(-110,110,x))
        trail=bands(-z,['train_01','train_02','train_03'],[-480,-140],[164,120])
        tail=smooth(82,242,y-.16*abs(x))+(1-smooth(82,242,y-.16*abs(x)))*smooth(275,490,y)
        w=mix(front,trail,tail)
        return mix(a,w,smooth(1015,734,z))
    if k in ['Bodice','Neck','Yoke','Sash']:
        if k=='Sash':return torso(v)
        w=torso(v)
        for s,side in sides.items():
            q=mirror(v,s);ax=q[:,0]
            t=shoulder(q,side)
            if k!='Neck':
                t=mix(t,one('upperarm'+side),smooth(128,239,ax)*smooth(1610,1482,z)*smooth(1340,1450,z)*.53)
            w=mix(w,t,smooth(44,117,ax))
        if k=='Neck':w=mix(w,one('neck_01'),.92*smooth(1587,1651,z))
        return w
    if k.startswith(('Cuff','Sleeve')):
        s=1 if k[-1]=='L' else -1
        return arm_w(mirror(v,s),sides[s],k[:-1])
    if k in ('Cape','Veil'):
        # The back is supported by the chest, the front border by the ipsilateral shoulder.
        w=torso(v)
        for s,side in sides.items():
            q=mirror(v,s);ax=q[:,0]
            d=smooth(63,200,ax)*smooth(237,78,y)
            t=mix(one('clavicle'+side),one('upperarm'+side),.68*smooth(1566,1331,z))
            w=mix(w,t,d*smooth(1675,1530,z))
        if k=='Veil':
            w=mix(w,one('head'),smooth(1555,1712,z))
            dr=bands(-z,['veil_01','veil_02','veil_03'],[-1370,-1105],[128,117])
        else:dr=bands(-z,['mantle_01','mantle_02'],[-1303],[117])
        return mix(w,dr,smooth(1570,1315,z)*(.32+.68*smooth(5,177,y)))
    raise KeyError(k)
for ob in pieces:
    if ob['key']:store(ob['name'],panel(ob['key'],src[ob['name']]))
# Transfer from triangles of the intended garment only. A nearest-body search would
# attach sleeve piping to fingers or bind the veil's gold trim into the cape.
def project(k,p):
    if k not in seam:
        tri=src[k+'|tri'];t=src[k][tri];seam[k]=(tri,t,cKDTree(t.mean(1)))
    tri,t,tree=seam[k]
    idx=tree.query(p,k=18)[1]
    flat=t[idx.ravel()]
    pts=np.repeat(p,idx.shape[1],0)
    hit=closest_point(flat,pts)
    dist=np.sum((hit-pts)**2,axis=1).reshape(idx.shape)
    pick=np.argmin(dist,axis=1)+np.arange(len(p))*idx.shape[1]
    bc=np.maximum(0.,points_to_barycentric(flat[pick],hit[pick]))
    w=np.einsum('nj,njk->nk',bc,weight[k][tri[idx.ravel()[pick]]])
    return w,dist.min(1)
def nearest(keys,p):
    ww,dd=zip(*(project(k,p) for k in keys))
    return np.stack(ww,1)[np.arange(len(p)),np.argmin(np.array(dd),0)]
def arr(v):return np.zeros((len(v),len(ids)))
k=piece('Turned edge');p=src[k];w=arr(p)
for i,g in enumerate(tie):
    part=['Neck','Brow','Sash','Yoke','CuffL','CuffR','Veil','Veil','Veil','Cape','Cape','Cape'][i] if i<12 else 'Sash'
    if i in (18,19,22,23):
        n='cord_01' if i<21 else 'cord_02'
        w[g]=mix(one('spine_02'),one(n),smooth(1248,1200,p[g,2]))
    else:
        r=p[g].reshape(-1,4,3).mean(1)
        w[g]=np.repeat(project(part,r)[0],4,axis=0)
store(k,w)
k=piece('Temple iris');store(k,np.tile(one('head'),(len(src[k]),1)))
k=piece('Orphrey');v=src[k];w=arr(v)
cg=comps(k)
for j in range(0,len(cg),4):
    # Ring, cord, housing and clapper share a single point on the veil.
    w[np.concatenate(cg[j:j+4])]=project('Veil',v[cg[j]].mean(0,keepdims=True)+[0,0,3])[0]
store(k,w)
k=piece('Edge');v=src[k];w=arr(v)
# R4 trailing weed branches, blades and knots follow the parent warp root.
cg=comps(k); roots=[];group=[]
for g in cg:
    # Side twigs have a known 18/6/-34 mm displacement and share the previous strand.
    delta=v[g[-3:]].mean(0)-v[g[:3]].mean(0)
    if len(g) in (9,18) and not np.allclose(delta*np.array([np.sign(delta[0]),1,1]),[18,6,-34],atol=.05):
        roots.append(v[g[:3]].mean(0));group.append([])
    group[-1].extend(g)
support=nearest(['Gown','Surcoat','Cape','SleeveL','SleeveR'],np.array(roots))
for g,value in zip(group,support):w[g]=value
store(k,w)
k=piece('Devotional');v=src[k];w=arr(v);cg=comps(k)
path=v[cg[0]].reshape(-1,5,3).mean(1)
def necklace(q):
    # Tangent support at the collar, consistent chest support at the centre jump ring.
    y=q[:,1];z=q[:,2]
    return mix(one('spine_03'),one('neck_01'),smooth(1535,1692,z)*.63)
w[cg[0]]=np.repeat(necklace(path),5,axis=0)
for g in cg[1:108]:w[g]=necklace(v[g].mean(0,keepdims=True))
for g in cg[108:111]:w[g]=one('bail')
for g in cg[111:]:w[g]=one('reliquary')
store(k,w)
controls=dict(units='millimetres',frame='Z up / -Y forward / +X left',bones=bones,curl=curl,twist=twist,
    anchors={suf:dict(wrist=bones['hand'+suf]['head'],grip=bones['grip'+suf]['head'],
    digits={k:mirror(g,s).tolist() for k,g in hands[s].items()}) for s,suf in sides.items()},
    influence_limit=4,skin='linear',bounds='dressed body + original reference bind separately',source='Garment_R4/Author/DrownedNun_R4.blend')
(A/'Skeleton.json').write_text(json.dumps(controls,indent=2))
np.savez_compressed(A/'Skin.npz',names=list(bones),**out)
ex=W/'Export'
for name in ['DN_CageMaps_R4.json','DN_SurfaceBindings_R4.json','DN_SurfaceBindings_R4.npz']:
    shutil.copyfile(Path(os.getenv('DN_LOW',str(B/'Garment_R4')))/'Export'/name,ex/name.replace('_R4','_R5'))
print('Bind',len(bones),'bones',len(curl),'phalanges',len(weight),'meshes',flush=True)
