"""Sample the fitted R9 waist and compute a contour delta for the existing plate-belt cut."""
from common import *
import gzip
import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

N=96
def load(p):return json.loads(gzip.decompress(p.read_bytes()))
def surface(mesh,legs=False):
    p=np.asarray(mesh['positions'])
    faces=np.asarray(mesh['triangles'])
    if legs:
        _,first,size=mesh['regions'][0]
        faces=faces[(faces<size+first).all(1)]
    else:
        names=mesh['material_slots']
        faces=faces[np.array([names[i]!='RobeSimulationProxy' for i in mesh['triangle_materials']])]
    return p[faces]

def slice_ring(tris,z,center):
    # Horizontal intersections at the actual guide height. Reject detached sleeve sections.
    cells=tris[(tris[:,:,2].min(1)<z)&(tris[:,:,2].max(1)>=z)]
    ends=[]
    for a,b in zip(cells.transpose(1,0,2),np.roll(cells.transpose(1,0,2),-1,axis=0)):
        hit=(a[:,2]<z)!=(b[:,2]<z)
        left,right=a[hit],b[hit]
        ends.append(left[:,:2]+(right[:,:2]-left[:,:2])*((z-left[:,2])/(right[:,2]-left[:,2]))[:,None])
    q=np.vstack(ends)-center
    radius=np.linalg.norm(q,axis=1)
    angles=np.rint(np.arctan2(q[:,1],q[:,0])*N/(np.pi*2)).astype(int)%N
    ring=np.zeros(N)
    valid=(radius<24)&(radius>4)
    np.maximum.at(ring,angles[valid],radius[valid])
    ok=np.where(ring>0)[0]
    return np.interp(np.arange(N),ok,ring[ok],period=N)

profiles={}
for rig in ('Jason','Kaitlin'):
    core=SRC/'Stage2R9/Authored' if rig=='Jason' else OUT/'Kaitlin'
    legs=load(core/'Legs.json.gz')
    steel=load(core/'Cuirass.json.gz')
    ref=load(PROJECT/'SourceAssets/ArcaneTemplarSet20261202/Cuirass/Authored'/('cuirass_'+rig+'_world.json.gz'))
    mid=np.array(legs['bones'][1]['position'][:2])
    shell=surface(legs,True)
    top=float(shell[:,:,2].max())
    waist=gaussian_filter1d(np.median([slice_ring(shell,top-i,mid) for i in (1.4,1.9,2.4)],axis=0),1.7,mode='wrap')
    def band(mesh):
        t=surface(mesh)
        return gaussian_filter1d(maximum_filter1d(np.percentile(
            [slice_ring(t,top+dz,mid) for dz in np.arange(-5.5,4.6,.5)],90,axis=0),3,mode='wrap'),2,mode='wrap')
    adjust=np.clip(band(steel)-band(ref)+.25,-1.5,3.5)
    # Sample the waistband's native weights on the same angular lattice for the tucked seam.
    points=np.asarray(legs['positions'][:legs['regions'][0][2]])
    joint={b['index']:b['name'] for b in legs['bones']}
    weights=[]
    for i,radius in enumerate(waist):
        angle=i*np.pi*2/N
        mark=np.r_[mid+radius*np.array([np.cos(angle),np.sin(angle)]),top-1.9]
        dist=np.linalg.norm(points-mark,axis=1)
        near=dist.argsort()[:5]
        gains=1./np.maximum(.05,dist[near])**2
        values={}
        for j,gain in zip(near,gains/gains.sum()):
            for idx,amount in legs['weights'][j]:
                name=joint[idx]
                values[name]=values.get(name,0.)+float(gain*amount)
        weights.append(values)
    profiles[rig]=dict(center=mid.tolist(),top=top,waist=waist.round(4).tolist(),belt=adjust.round(4).tolist(),weights=weights)
write(OUT/'waist_profiles.json',profiles)
