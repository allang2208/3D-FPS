"""Sample the rendered LOD triangles in their held-game root frame."""
import json
from pathlib import Path
import sys
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

PROJECT=Path(__file__).resolve().parents[4]
CONTENT=(PROJECT/"Content").resolve()
SOURCE=CONTENT.parent/"ArtProduction/SourceAssets/Weapons"
OUT=SOURCE/"AKMBlackFalcon/R2/Body"
NATIVE=SOURCE/"AKMIronSturgeon/R19_RailFit/NativeSightCheck"
def load(p):return json.loads(p.read_text(encoding="utf-8-sig"))

def get(name):
    folder=NATIVE if name=="native" else OUT
    v=np.fromfile(folder/(name+".xyz"),"<f4").reshape(-1,3).astype(float)
    t=np.fromfile(folder/(name+".tri"),"<i4").reshape(-1,3)
    m=np.fromfile(folder/(name+".mat"),"<i4")
    if name=="stock":
        v=np.column_stack((v[:,1],-v[:,0],v[:,2]))+np.array((.08,-8.30,3.50))
    elif name=="native":
        d=load(folder/"native_lod.json");root=d["bones"]["WPN_root"];x,y,z,w=root["rotation"]
        v=(v-np.asarray(root["translation"]))@np.array(Quaternion((w,x,y,z)).to_matrix())
        visible=np.isin(m,[d["slots"].index(s) for s in ("M_AKM_Soviet_Magazine","M_AKM_Soviet_PBR")])
        t,m=t[visible],m[visible]
    return v,t,m
def bvh(v,t):return BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
def ray(tree,origin,vec):
    p,n,i,d=tree.ray_cast(Vector(origin),Vector(vec),200.)
    return None if p is None else (p,i,d)
def eval_revision(rev):
    body_v,body_t,body_mat=get(rev)
    trees={rev:bvh(body_v,body_t)}
    for k in ("native","stock","grip"):
        v,t,_=get(k); trees[k]=bvh(v,t)
    meta=load(OUT/"R1_UE_readback.json")["R1"] if rev=="R1" else load(OUT/"R2_UE_readback.json")
    def hit(side,y,z,k):
        return ray(trees[k],(side*18.,y,z),(-side,0,0))
    def face(side,y,z,k):
        h=hit(side,y,z,k)
        return None if h is None else round(h[0].x,3)
    rows={}
    circular={}
    for side in (-1,1):
        counts={"probes":0,"donor_visible":0,"open":0,"polymer_first":0}
        for yc,zc,w,h in [(y,5.55,3.35 if i==4 else 3.74,1.06) for i,y in enumerate((25.78,31.67,37.57,43.47,49.30))]+[(y,3.49,1.65 if y>50 else 2.43,.6) for y in (23.18,29.02,34.93,40.85,46.75,50.9)]:
            for y in np.linspace(yc-w*.35,yc+w*.35,11):
                for z in np.linspace(zc-h*.26,zc+h*.26,5):
                    body=hit(side,y,z,rev);native=hit(side,y,z,"native")
                    counts["probes"]+=1
                    if body is None:counts["open"]+=1
                    elif native and native[2]<body[2]-.005:counts["donor_visible"]+=1
                    elif meta["slots"][body_mat[body[1]]]["name"]=="BF_Polymer":counts["polymer_first"]+=1
        rows[str(side)]=counts
        probes=exposed=0
        for yc in (24.39,30.31,36.22,42.14,48.06):
            for y in np.linspace(yc-.14,yc+.14,7):
                for z in np.linspace(7.08-.13,7.08+.13,5):
                    probes+=1
                    b=hit(side,y,z,rev);n=hit(side,y,z,"native")
                    if not b or (n and n[2]+.005<b[2]): exposed+=1
        circular[str(side)]={"probes":probes,"open_or_native_visible":exposed}
    receiver_fore={str(z):[(round(y,2),face(1,y,z,rev)) for y in np.arange(19.0,21.76,.20)] for z in (2.8,4.0,5.4)}
    rear={str(z):[(round(y,2),face(1,y,z,rev),face(1,y,z,"stock"),face(1,y,z,"native")) for y in np.arange(-11.5,-7.96,.25)] for z in (1.5,2.5,3.5,4.5,5.5)}
    grip={str(y):[(round(z,2),face(1,y,z,rev),face(1,y,z,"grip"),face(1,y,z,"native")) for z in np.arange(-2.0,1.81,.25)] for y in (-6.5,-5.5,-4.5,-3.5,-2.5)}
    cap={}
    for side in (-1,1):
        nativewins=gaps=0
        for y in np.linspace(-3.1,14.4,72):
            for z in (5.31,5.55,5.81,6.08,6.36,6.7,7.3):
                body=hit(side,y,z,rev);nat=hit(side,y,z,"native")
                if not body:gaps+=1
                elif nat and nat[2]<body[2]-.005:nativewins+=1
        cap[str(side)]={"side_samples":504,"rays_without_shell":gaps,"native_in_front":nativewins}
    def jumps(keys,samples):
        largest=0.
        for profile in samples:
            last=None
            for y,z in profile:
                visible=[q for q in (face(1,y,z,k) for k in keys) if q is not None]
                if not visible:continue
                current=max(visible)
                if last is not None:largest=max(largest,abs(last-current))
                last=current
        return round(largest,5)
    measures={
      "fore_receiver_side_max_adjacent_step":jumps([rev],[[(y,z) for y in np.arange(18.7,21.30,.05)] for z in (2.8,4.,5.4)]),
      "stock_receiver_side_max_adjacent_step":jumps([rev,"stock","native"],[[(y,z) for y in np.arange(-11.39,-9.05,.05)] for z in (2.8,3.5,4.2)]),
      "grip_receiver_side_max_adjacent_step":jumps([rev,"grip","native"],[[(y,z) for z in np.arange(.32,1.31,.035)] for y in (-5.5,-4.5,-3.5,-2.5)])}
    return {"vent_liners":rows,"round_insets":circular,"upper_cover":cap,"joint_depth_profiles":measures,
            "receiver_fore_profile":receiver_fore,"rear_profile":rear,"grip_profile":grip}

if __name__=="__main__":
    p=OUT/"seam_studies.json"
    d=load(p) if p.is_file() else {}
    rev=sys.argv[-1]
    d[rev]=eval_revision(rev)
    p.write_text(json.dumps(d,indent=2),encoding="utf8")
    print(rev,d[rev]["vent_liners"],d[rev]["upper_cover"])
