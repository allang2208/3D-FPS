"""Check visible pocket floors, the installed grip and the game sightline on UE LOD0."""
from collections import deque
import runpy
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
CONTENT=(PROJECT/"Content").resolve()
DATA=CONTENT.parent
ART=DATA/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
BATCH=DATA/"ArtProduction/AKMBlackFalcon/R3_Release"
sys.path.insert(0,str(HERE.parents[1]/"BlackFalconR2/Body"))
from seams import get as previous_geometry


def read(path):return json.loads(path.read_text(encoding="utf-8-sig"))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def tree(v,t):return BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
def ray(mesh,point,direction):
    p,n,i,d=mesh.ray_cast(Vector(point),Vector(direction),250.)
    return None if p is None else (p,i,d)


def read_arrays(folder,key):
    return (np.fromfile(folder/(key+".xyz"),"<f4").reshape(-1,3),
            np.fromfile(folder/(key+".tri"),"<i4").reshape(-1,3))


def islands(mask):
    seen=np.zeros(mask.shape,bool)
    result=[]
    for z,y in zip(*np.where(mask)):
        if seen[z,y]:continue
        pts=[]
        queue=deque([(z,y)]);seen[z,y]=True
        while queue:
            a,b=queue.popleft();pts.append((a,b))
            for aa,bb in ((a-1,b),(a+1,b),(a,b-1),(a,b+1)):
                if 0<=aa<mask.shape[0] and 0<=bb<mask.shape[1] and mask[aa,bb] and not seen[aa,bb]:
                    seen[aa,bb]=True;queue.append((aa,bb))
        if len(pts)>4:result.append(np.asarray(pts))
    return result


def side_image(shell,sub,native,v,y0,y1,slot_names,polymer):
    # Orthographic classification. Each pixel records the outward-most surface.
    yz=v[(v[:,1]>y0+.15*(y1-y0)) & (v[:,1]<y1-.08*(y1-y0))]
    z0,z1=float(yz[:,2].min())-.15,float(yz[:,2].max())+.15
    ys=np.linspace(y0,y1,330);zs=np.linspace(z0,z1,113)
    all_sides={}
    for sign in (-1,1):
        labels=np.full((len(zs),len(ys)),-1,int)
        donor_first=np.zeros(labels.shape,bool)
        for col,y in enumerate(ys):
            for row,z in enumerate(zs):
                start=(sign*15.,float(y),float(z));direction=(-sign,0.,0.)
                shape=ray(shell,start,direction)
                if not shape:continue
                labels[row,col]=sub[shape[1]]
                base=ray(native,start,direction)
                donor_first[row,col]=bool(base is not None and base[2]<shape[2]-.008)
        floors=[]
        for cells in islands(labels==polymer):
            lo=cells.min(axis=0);hi=cells.max(axis=0)
            h=(hi[0]-lo[0]+1)*(zs[1]-zs[0]);w=(hi[1]-lo[1]+1)*(ys[1]-ys[0])
            # Ignore the continuous bottom trim and ornamental micro-specks.
            if w>(y1-y0)*.19 or h>(z1-z0)*.29 or min(w,h)<.075:continue
            center=cells.mean(axis=0)
            blocked=int(donor_first[cells[:,0],cells[:,1]].sum())
            floors.append({"longitudinal_fraction":round(float(center[1]/(len(ys)-1)),3),
                 "height_fraction":round(float(center[0]/(len(zs)-1)),3),"aspect":round(float(w/h),2),
                 "longitudinal_size_fraction":round(float(w/(y1-y0)),5),
                 "pixels":len(cells),"native_in_front":blocked})
        floors.sort(key=lambda f:(f["height_fraction"],f["longitudinal_fraction"]))
        all_sides[str(sign)]={"raster":[len(ys),len(zs)],"visible_material_counts":{s:int((labels==i).sum()) for i,s in enumerate(slot_names)},
                     "polymer_insets":floors,"donor_ahead_of_insets":sum(q["native_in_front"] for q in floors)}
    return all_sides


def row_proportions(sides):
    # Rows are measured from the visible dark cavity floors on the UE mesh.
    # The photo landmarks describe outer apertures, so a narrow bevel remains
    # in the difference even for a silhouette-matched window.
    result={}
    for side,view in sides.items():
        rows=[]
        for q in view["polymer_insets"]:
            if q["aspect"]<2.0:continue
            row=next((group for group in rows if abs(np.median([x["height_fraction"] for x in group])-q["height_fraction"])<.05),None)
            if row is None:rows.append([q])
            else:row.append(q)
        rows=sorted([row for row in rows if len(row)>=4],key=lambda r:np.mean([q["height_fraction"] for q in r]),reverse=True)
        result[side]={}
        for label,row in zip(("main","lower"),rows):
            xs=sorted(q["longitudinal_fraction"] for q in row)
            pitch=float(np.median(np.diff(xs)))
            result[side][label]={"visible_segments":len(row),"median_floor_width_to_pitch":round(float(np.median([q["longitudinal_size_fraction"] for q in row]))/pitch,3),
                                 "median_floor_w_over_h":round(float(np.median([q["aspect"] for q in row])),2)}
    return result


def feature_probes(art,ref,shell,ids,slots,native):
    mapping=art["photo_mapping"];start=art["fore_art_frame"][0]
    def coords(u,v):
        return (start+(u-mapping["horizontal_origin"])*mapping["horizontal_scale"],
                mapping["vertical_offset"]+(mapping["vertical_origin"]-v)*mapping["vertical_scale"])
    report={}
    for side in (-1,1):
        def surface(tree,u,v):
            y,z=coords(u,v)
            return ray(tree,(15.*side,y,z),(-side,0.,0.))
        groups={}
        for key in ("main_windows","lower_slits","upper_dimples","lower_dimples"):
            values=[]
            for index,feature in enumerate(ref[key]):
                if len(feature)==4:
                    a,b,c,d=feature;u,v=(a+c)*.5,(b+d)*.5;w,h=c-a,d-b
                else:
                    u,v,r=feature;w=h=2*r
                support=surface(shell,u+w*.5+2.,v)
                center=surface(shell,u,v)
                opened=donor=dark=total=0
                for off_u in np.linspace(-.27,.27,5):
                    for off_v in np.linspace(-.16,.16,3):
                        P,Q=u+off_u*w,v+off_v*h
                        at=surface(shell,P,Q);skin=surface(native,P,Q);total+=1
                        if at is None:opened+=1;continue
                        if skin is not None and skin[2]<at[2]-.008:donor+=1
                        if slots[ids[at[1]]]=="BF_Polymer":dark+=1
                depth=round(float(center[2]-support[2]),4) if center and support else None
                values.append({"index":index+1,"surface_samples":total,"polymer_visible":dark,
                               "native_in_front":donor,"uncovered":opened,
                               "floor_deeper_than_flank":bool(depth is not None and depth>.015)})
            groups[key]=values
        report[str(side)]=groups
    return report


def visible_flanks(art,shell,native):
    outline=runpy.run_path(str(HERE.parent/"Geometry/build.py"))
    report={}
    for side in (-1,1):
        count=uncovered=blocked=0
        failed=[]
        for u in np.linspace(97.,389.,147):
            y=outline["yof"](u)
            for t in np.linspace(.065,.93,29):
                v=(1-t)*outline["edge"](u)+t*outline["bottom"](u)
                z=outline["zof"](v)
                start=(15.*side,y,z);direction=(-side,0.,0.)
                body=ray(shell,start,direction);donor=ray(native,start,direction);count+=1
                if body is None:uncovered+=1
                if donor is not None and (body is None or donor[2]<body[2]-.012):
                    blocked+=1
                    if len(failed)<8:failed.append([round(float(u),2),round(float(v),2)])
        report[str(side)]={"samples":count,"uncovered":uncovered,"native_precedes_fore_surface":blocked,
                           "first_conflicts_in_rectified_photo_frame":failed}
    return report


def grip_join(shell):
    # This attachable game grip has its geometry stored in the AKM visual root.
    path=DATA/"ArtReviews/AKMIronSturgeon/R19-RailFit/Release/RenderLOD"
    meta=read(path/"render_lods.json")
    name,entry=next((k,s) for k,s in meta.items() if s["package"].endswith(".SM_AKM_prism"))
    pkg=CONTENT/(entry["package"][6:].split(".")[0]+".uasset")
    if sha(pkg)!=entry["sha256"]:raise ValueError("The mounted game grip changed")
    v,t=read_arrays(path,name);grip=tree(v,t)
    shoulder=v[v[:,2]>v[:,2].max()-.35]
    lo,hi=shoulder.min(axis=0),shoulder.max(axis=0)
    distances=[]
    for x in np.linspace(lo[0],hi[0],21)[1:-1]:
        for y in np.linspace(lo[1],hi[1],37)[1:-1]:
            g=ray(grip,(x,y,18.),(0,0,-1))
            if g is None or g[0].z < lo[2]:continue
            underside=ray(shell,(x,y,-18.),(0,0,1))
            if underside is None:continue
            distances.append(underside[0].z-g[0].z)
    engaged=sum(g<=.02 for g in distances)
    return {"visible_game_grip":entry["package"],"crown_probes":len(distances),"seated_crown_probes":engaged,
        "measured_seated_fraction":round(engaged/max(1,len(distances)),4),
        "median_seam_game_units":round(float(np.median(distances)),4) if distances else None}


def check():
    v,t=read_arrays(BATCH,"R3")
    m=np.fromfile(BATCH/"R3.mat","<i4")
    slots=[s["name"] for s in read(BATCH/"render-lod.json")["slots"]]
    shell=tree(v,t)
    native_v,native_t,_=previous_geometry("native");native=tree(native_v,native_t)
    art=read(ART/"R3/Body/mesh.json")
    if "photo_mapping" not in art:art=read(ART/"R3/Body/export.json")
    y0,y1=art["fore_art_frame"][0],float(v[:,1].max())
    sides=side_image(shell,m,native,v,y0,y1,slots,slots.index("BF_Polymer"))
    sight=read(ART/"R2/Sights/readback.json")["sockets"]
    front=np.asarray(sight["BF_VisualIronFront"])*100;rear=np.asarray(sight["BF_VisualIronRear"])*100
    notch=read(ART/"R2/Sights/author.json")["notch_shoulders"]
    gaps=[]
    for x in np.linspace(*sorted(q[0] for q in notch),9):
        for y in np.linspace(v[:,1].min()+.02,front[1]-.02,900):
            h=ray(shell,(x,y,25.),(0,0,-1))
            if h is not None:
                height=rear[2]+(front[2]-rear[2])*(y-rear[1])/(front[1]-rear[1]);gaps.append(height-h[0].z)
    grip=grip_join(shell)
    import re
    text=(PROJECT/"Source/FPSGAME/Weapons/AKMSovietCalibration.h").read_text()
    mouth=np.array([float(s) for s in re.search(r"FVector Muzzle\(([^)]+)\)",text).group(1).split(",")])*100
    mouth_clear=mouth[1]>y1
    near_cap=np.linspace(y1-.008*(y1-y0),y1+.82*(mouth[1]-y1),71)
    cap_samples=missing=exposed_native=0
    for side in (-1,1):
        for y in near_cap:
            start=(side*15.,y,mouth[2]);direction=(-side,0.,0.)
            hull_hit=ray(shell,start,direction);tube_hit=ray(native,start,direction)
            cap_samples+=1
            if hull_hit is None and tube_hit is None:missing+=1
            if y>y1 and tube_hit is not None:exposed_native+=1
    outlet={"stock_game_muzzle_still_in_front":bool(mouth_clear),"last_body_plane_as_fraction_of_receiver_to_factory_muzzle":
        round(float((y1-y0)/(mouth[1]-y0)),4),"side_probes_across_cap":cap_samples,
        "empty_silhouette_samples":missing,"native_barrel_samples_beyond_cap":exposed_native}
    passed=all(len(side["polymer_insets"])>=5 and not side["donor_ahead_of_insets"] for side in sides.values())
    passed=passed and min(gaps)>0 and mouth_clear and not missing and exposed_native>0 and grip["seated_crown_probes"]>0
    asset=BATCH/"Host/Content/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior.uasset"
    old_v,old_t,old_m=previous_geometry("R2")
    old_slots=[s["name"] for s in read(ART/"R2/Body/R2_UE_readback.json")["slots"]]
    old_sides=side_image(tree(old_v,old_t),old_m,native,old_v,19.55,float(old_v[:,1].max()),old_slots,old_slots.index("BF_Polymer"))
    photo_path=ART/"R3/Body/reference-landmarks.json"
    direct=feature_probes(art,read(photo_path),shell,m,slots,native)
    flank=visible_flanks(art,shell,native)
    passed=passed and all(not q["uncovered"] and not q["native_in_front"] and q["polymer_visible"]>0
                          for g in direct.values() for row in g.values() for q in row)
    passed=passed and all(not q["native_precedes_fore_surface"] for q in flank.values())
    targets={}
    for label,key in (("main","main_windows"),("lower","lower_slits")):
        rects=np.asarray(read(photo_path)[key])
        widths=rects[:,2]-rects[:,0];heights=rects[:,3]-rects[:,1]
        pitch=np.median(np.diff((rects[:,2]+rects[:,0])*.5))
        targets[label]={"visible_segments":len(rects),"median_opening_width_to_pitch":round(float(np.median(widths)/pitch),3),
                        "median_opening_w_over_h":round(float(np.median(widths/heights)),2)}
    report={"source_package_sha256":sha(asset),"side_raster":sides,"reference_feature_probes":direct,"foreground_flanks":flank,
       "visible_rows":{"measure":"UE LOD0 dark floors versus outer photo opening rectangles; beveled lips excluded from floor dimensions",
                       "photo":targets,"R2":row_proportions(old_sides),"R3":row_proportions(sides)},
       "sightline":{"roof_samples":len(gaps),"intersecting_samples":int(np.count_nonzero(np.asarray(gaps)<=0)),"min_clearance_game_units":round(float(min(gaps)),5)},
       "muzzle_end":outlet,"grip_connection":grip,"passed":bool(passed)}
    (BATCH/"mesh-check.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print("R3 sides",[(k,len(s["polymer_insets"]),s["donor_ahead_of_insets"]) for k,s in sides.items()],
          report["sightline"],outlet,grip,flush=True)
    if not passed:raise ValueError("See R3 mesh-check.json")


if __name__=="__main__":
    check()
