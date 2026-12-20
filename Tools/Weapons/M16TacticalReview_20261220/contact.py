from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from station import *
from mathutils.bvhtree import BVHTree
def tree(geo):
    v,t=geo
    return BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
def zmap(tree,X,Y,upper=False):
    z,d=(100.,-1) if upper else (-135.,1)
    def run(x,y):
        p=tree.ray_cast((x,y,z),(0,0,d),300.)[0]
        return float(p.z) if p else np.nan
    return np.array([[run(x,y) for x in X] for y in Y])
def metrics(k,a,obj,g):
    v,t=g
    y0,y1=(412.,477.) if a in tags else (192.,351.) if a=='angled' else (275.,335.)
    sel=(v[:,2]>40)&(v[:,1]>y0-6)&(v[:,1]<y1+6)
    m=tree(g)
    hits=obj.overlap(m)
    loc=v[t[list({r[1] for r in hits})]].reshape(-1,3) if hits else []
    minsep=0 if hits else min((obj.find_nearest(p.tolist())[3] for p in v[sel]),default=999.)
    X=np.arange(-16,16.1,.25);Y=np.arange(y0,y1+.1,.25)
    bot=zmap(obj,X,Y);top=zmap(m,X,Y,True)
    dz=bot-top
    np.savez_compressed(work/f'{a}{k}_seat.npz',x=X,y=Y,z=bot,top=top)
    mask=np.isfinite(dz)&(dz<10)
    mn=float(np.nanmin(dz));near=float((np.abs(dz)<.12).sum()*.0625)
    ar=float((dz<-.12).sum()*.0625)
    d=dict(intersections=len(hits),nearest_sample_mm=round(float(minsep),3),min_dz_mm=round(mn,3),close_area_mm2=near,overlap_area_mm2=ar,
        intersected_triangles_box=[loc.min(0).round(2).tolist(),loc.max(0).round(2).tolist()] if len(loc) else None)
    print(k,a,'pairs',len(hits),'min',round(minsep,3),'dz',round(mn,3),'close',near,'over',ar,flush=True)
    # Move only the receiver patch, retaining all fingers, grooves and contact pads on the device.
    patch=crop(body(k),v.min(0)-[1,1,18],v.max(0)+[1,1,18])
    def crosses(q):
        return bool(m.overlap(tree((patch[0]+[0,0,q],patch[1]))))
    lo,hi=(-1.,0.) if not hits else (0.,22.)
    if crosses(hi) or not crosses(lo):raise RuntimeError((k,a,'bracket'))
    for _ in range(14):
        q=(lo+hi)*.5
        if crosses(q):lo=q
        else:hi=q
    d['outward_to_boundary_mm']=round((lo+hi)*.5,3)
    return d
def contact(k):
    hull=crop(body(k),[-80,155,24],[85,555,160]);obj=tree(hull)
    X=np.arange(-32,32.1,.25);Y=np.arange(185,535.1,.25)
    bot=zmap(obj,X,Y);np.savez_compressed(work/f'under{k}.npz',x=X,y=Y,z=bot)
    record={}
    for a in tags+grips:
        g=mounted(k,a) if a in tags else geom(a)
        record[a]=metrics(k,a,obj,g)
    h=np.load(root/'Work/ResonancePose_20261220/Game_R2/m16a2_0_gloves_hand.npz')
    record['hand_body_hits']=[len(obj.overlap(tree((v,h['f'])))) for v in hands(k)]
    for a in tags:
        v,f=mounted(k,a)
        record[a]['ahead_mm']={j:round(float(v[:,1].min()-geom(j)[0][:,1].max()),3) for j in grips}
        record[a]['r2_gloves_mm']=[]
        for h in hands(k):
            record[a]['r2_gloves_mm'].append(round(float(v[:,1].min()-h[:,1].max()),3))
    return record
def hands(k):
    w=root/'Work/ResonancePose_20261220/Game_R2'
    hand=np.load(w/'m16a2_0_gloves_hand.npz')
    frames=np.load(source/'Source/Contacts'/f'm16a2_{k}.npz')['frames']
    P=np.c_[hand['v'],np.ones(len(hand['v']))]
    A=(np.einsum('nij,kj->kni',hand['B'],P)*hand['W'][:,:,None]).reshape(len(P),-1)
    for q in frames:
        yield A@q[:,:3].transpose(0,2,1).reshape(-1,3)
def main():
    results=[contact(i) for i in range(3)]
    center=np.array([-.04,172.,93.5])
    radius=max(float(np.linalg.norm(v-center,axis=1).max()) for v,f in rings())
    clear={a:round(float(tree(geom(a) if a in grips else mounted(2,a)).find_nearest(center.tolist())[3])-radius,3) for a in grips+tags}
    print('ring bound',radius,clear)
    (out/'measurements.json').write_text(json.dumps(dict(body=results,ring_radius=radius,ring_clear_mm=clear),indent=2))
main()
