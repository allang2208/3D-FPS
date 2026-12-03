"""Measure and select the native factory artwork in the game's baked receiver frame."""
from pathlib import Path
import hashlib
import json
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial.transform import Rotation


PROJECT=Path(__file__).resolve().parents[4]
CONTENT=(PROJECT/"Content").resolve()
ART=CONTENT.parent/"ArtProduction/SourceAssets/Weapons"
NATIVE=ART/"AKMIronSturgeon/R19_RailFit/NativeSightCheck"
OUT=ART/"AKMBlackFalcon/R2/Sights"
FRONT={(53.70,3.37),(55.46,9.00),(55.24,7.75)}
REAR={(17.47,8.30),(17.04,9.45),(17.90,9.26),(17.45,5.88),(21.02,7.23),(22.39,9.73),(17.98,9.34)}


def run():
    meta=json.loads((NATIVE/"native_lod.json").read_text())
    source=CONTENT/(meta["package"].split(".",1)[0][6:]+".uasset")
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    if digest!=meta["hash"]:raise ValueError("Native render LOD snapshot is stale")
    b=meta["bones"]["WPN_root"]
    rot=Rotation.from_quat(b["rotation"]).as_matrix()
    sv=np.fromfile(NATIVE/"native.xyz","<f4").reshape(-1,3)
    coords=(sv-b["translation"])@rot
    faces=np.fromfile(NATIVE/"native.tri","<i4").reshape(-1,3)
    mats=np.fromfile(NATIVE/"native.mat","<i4")
    u,inv=np.unique(coords.round(3),axis=0,return_inverse=True)
    tris=inv[faces[mats==meta["slots"].index("M_AKM_Soviet_PBR")]]
    edges=np.vstack([tris[:,[0,1]],tris[:,[1,2]],tris[:,[2,0]]])
    _,labels=connected_components(coo_matrix((np.ones(len(edges)),edges.T),shape=(len(u),len(u))).tocsr(),directed=False)
    island=labels[tris[:,0]]
    selected={}
    post=leaf=None
    for uid in np.unique(island):
        idx=np.unique(tris[island==uid])
        pts=u[idx]
        lo=pts.min(axis=0)
        region=next((s for s in FRONT|REAR if abs(s[0]-lo[1])<.009 and abs(s[1]-lo[2])<.009),None)
        category="front" if region in FRONT else "rear" if region in REAR else None
        if not category:continue
        selected[int(uid)]=(category,idx)
        if region==(55.46,9.00):post=coords[np.isin(inv,idx)]
        if region==(17.04,9.45):leaf=coords[np.isin(inv,idx)]
    if len(selected)!=13 or post is None or leaf is None:
        raise ValueError(f"Unexpected native factory sight islands: {len(selected)}")
    front_top=post[post[:,2]>post[:,2].max()-.0003]
    front=(front_top.min(axis=0)+front_top.max(axis=0))/2
    rear_top=leaf[(leaf[:,1]<leaf[:,1].min()+.01)&(leaf[:,2]>leaf[:,2].max()-.003)]
    left=rear_top[rear_top[:,0]<front[0]]
    right=rear_top[rear_top[:,0]>front[0]]
    left=left[left[:,0]>left[:,0].max()-.0003].mean(axis=0)
    right=right[right[:,0]<right[:,0].min()+.0003].mean(axis=0)
    rear=(left+right)*.5
    hull=trimesh.load(ART/"AKMBlackFalcon/R1/Models/SM_AKM_BlackFalcon_Exterior.glb").to_geometry()
    hull.vertices=hull.vertices[:,[0,2,1]]*100
    origins=np.asarray([[x,t,20.] for x in np.linspace(left[0],right[0],7) for t in np.linspace(hull.bounds[0,1]+.02,front[1],500)])
    pts,_,_=hull.ray.intersects_location(origins,np.tile([0.,0.,-1],(len(origins),1)),multiple_hits=False)
    def line(t):return rear[2]+(front[2]-rear[2])*(t-rear[1])/(front[1]-rear[1])
    clear=(line(pts[:,1])-pts[:,2]).min()
    lift=float(np.ceil(max(.55,.76-clear)*20)/20)
    dz=np.zeros(len(u))
    groups=[]
    for uid,(category,idx) in selected.items():
        pts=u[idx]; lo=pts.min(axis=0);hi=pts.max(axis=0)
        base,tangent=(5.85,7.45) if category=="front" else (7.55,8.28)
        t=np.clip((pts[:,2]-base)/(tangent-base),0,1)
        dz[idx]=lift*t*t*(3-2*t)
        groups.append({"group":category,"bounds":[lo.tolist(),hi.tolist()],"faces":int((island==uid).sum()),"vertices":len(idx)})
    # Key deltas by original component-space vertex positions, so UV unwelding
    # and native import/source vertex ordering cannot change the selection.
    changes={}
    for v,shift in zip(sv,dz[inv]):
        if shift>1e-7:
            key=",".join(str(round(float(n)*1000)) for n in v)
            changes[key]=round(float(shift),7)
    sockets={key:((p+[0,0,lift])/np.array(b["scale"])).tolist()
             for key,p in (("BF_VisualIronFront",front),("BF_VisualIronRear",rear))}
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/"vertices.json").write_text(json.dumps(changes,separators=(",",":")),encoding="utf8")
    receipt={"asset":meta["package"],"source_hash":digest,"target":"/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons",
             "root_space_up":rot[:,2].tolist(),"lift_render_units":lift,"old_silhouette_gap":float(clear),"new_silhouette_gap":float(clear+lift),
             "reference_front_top":front.tolist(),"reference_rear_notch":rear.tolist(),"notch_shoulders":[left.tolist(),right.tolist()],
             "sockets":sockets,"groups":groups,"changed_points":len(changes),"roof_samples":len(pts)}
    (OUT/"author.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
    print("Factory sight roots:",sockets,"height",lift,"silhouette",clear,clear+lift)


if __name__=="__main__":run()
