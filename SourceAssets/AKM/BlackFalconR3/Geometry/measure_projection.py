"""Register the exported game skins to the photograph, then measure their visible insets."""
import json
from pathlib import Path

import cv2
import numpy as np
import trimesh
from numba import njit
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation

from reference import BASE,OUT,HEEL,END,ANGLE

SCALE=3
U0,V0=56,108
WW,HH=354*SCALE,103*SCALE
NAMES=["BF_Coat","BF_Steel","BF_Polymer"]


@njit(cache=False)
def fill(points,faces,kind,depth,colour,normals,direction,clip_back=False):
    for f in faces:
        ax,ay,az=points[f[0]]
        bx,by,bz=points[f[1]]
        cx,cy,cz=points[f[2]]
        den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(den)<1e-9:continue
        # In this view U is glTF +Z, and image V is glTF -Y, so CCW
        # triangles face the +X flank.
        if clip_back and direction*den<0:continue
        n=1. if den*direction>0. else -1.
        xmin=max(0,int(np.floor(min(ax,bx,cx))))
        xmax=min(depth.shape[1]-1,int(np.ceil(max(ax,bx,cx))))
        ymin=max(0,int(np.floor(min(ay,by,cy))))
        ymax=min(depth.shape[0]-1,int(np.ceil(max(ay,by,cy))))
        for j in range(ymin,ymax+1):
            for i in range(xmin,xmax+1):
                a=((by-cy)*(i+.5-cx)+(cx-bx)*(j+.5-cy))/den
                b=((cy-ay)*(i+.5-cx)+(ax-cx)*(j+.5-cy))/den
                c=1.-a-b
                if a<0 or b<0 or c<0:continue
                z=a*az+b*bz+c*cz
                if z>depth[j,i]:
                    depth[j,i]=z;colour[j,i]=kind;normals[j,i]=n


def raster(file,receipt,side=1):
    scene=trimesh.load(file,force="scene",process=False)
    depth=np.full((HH,WW),-1000.)
    mat=np.zeros((HH,WW),np.uint8)
    normals=np.zeros_like(depth)
    for n in scene.graph.nodes_geometry:
        mtx,name=scene.graph[n];mesh=scene.geometry[name]
        v=trimesh.transform_points(mesh.vertices,mtx)*100
        a=receipt["photo_mapping"]
        u=(v[:,2]-receipt["fore_art_frame"][0])/a["horizontal_scale"]+HEEL
        h=a["vertical_origin"]-(v[:,1]-a["vertical_offset"])/a["vertical_scale"]
        points=np.column_stack(((u-U0)*SCALE,(h-V0)*SCALE,v[:,0]*side))
        fill(points,np.asarray(mesh.faces),NAMES.index(mesh.visual.material.name)+1,depth,mat,normals,side)
    return depth,mat,normals


def groups(mat):
    binary=(mat==3).astype(np.uint8)
    count,labels,stats,centers=cv2.connectedComponentsWithStats(binary)
    boxes=[]
    for i in range(1,count):
        x,y,w,h,area=stats[i];u,v=centers[i]/SCALE+[U0,V0]
        if not 93<u<392 or not 126<v<200 or area<7:continue
        boxes.append({"u":round(float(u),2),"v":round(float(v),2),
                      "width":round(w/SCALE,2),"height":round(h/SCALE,2),"area":int(area)})
    return boxes


def donor_skin(receipt,direction):
    folder=BASE.parent/"AKMIronSturgeon/R19_RailFit/NativeSightCheck"
    meta=json.loads((folder/"native_lod.json").read_text())
    root=meta["bones"]["WPN_root"]
    v=(np.fromfile(folder/"native.xyz","<f4").reshape(-1,3)-root["translation"])@Rotation.from_quat(root["rotation"]).as_matrix()
    faces=np.fromfile(folder/"native.tri","<i4").reshape(-1,3)
    mats=np.fromfile(folder/"native.mat","<i4")
    faces=faces[mats==meta["slots"].index("M_AKM_Soviet_PBR")]
    c=receipt["photo_mapping"]
    u=(v[:,1]-receipt["fore_art_frame"][0])/c["horizontal_scale"]+HEEL
    h=c["vertical_origin"]-(v[:,2]-c["vertical_offset"])/c["vertical_scale"]
    zz=np.full((HH,WW),-1000.)
    fill(np.column_stack(((u-U0)*SCALE,(h-V0)*SCALE,v[:,0]*direction)),
         faces,1,zz,np.zeros_like(zz,np.uint8),np.zeros_like(zz),direction)
    return zz


def score(boxes,main,low,reference):
    # Partition the polymer floors by their independently read-back shape and
    # vertical bands; count errors separately from projected centre errors.
    rows={}
    for key,limits in (("main",main),("low",low)):
        chosen=sorted([b for b in boxes if b["width"]>10. and limits[0]<b["v"]<limits[1]],key=lambda b:b["u"])
        target=reference["main_windows" if key=="main" else "lower_slits"]
        ref=np.asarray([[(l+r)/2,(t+b)/2] for l,t,r,b in target])
        arr=np.asarray([[b["u"],b["v"]] for b in chosen])
        if len(arr)==0:raise ValueError(f"No rendered {key} pocket floor")
        dist=np.linalg.norm(ref[:,None,:]-arr[None,:,:],axis=2).min(axis=1)
        rows[key]={"floor_count":len(chosen),"photo_count":len(target),
                   "centre_rms_as_fraction_of_fore_span":round(float(np.sqrt(np.mean(dist**2))/(END-HEEL)),5),
                   "centres_pixels":[[b["u"],b["v"]] for b in chosen],
                   "mean_floor_width_as_fraction_of_fore_span":round(float(np.mean([b["width"] for b in chosen])/(END-HEEL)),5)}
    return rows


def raised_sight_clearance(file):
    skin=trimesh.load(file,force="scene").to_geometry()
    skin.vertices=skin.vertices[:,[0,2,1]]*100
    sight=BASE/"R2/Sights"
    sockets=json.loads((sight/"readback.json").read_text())["sockets"]
    author=json.loads((sight/"author.json").read_text())
    front,rear=(np.asarray(sockets["BF_VisualIron"+k])*100 for k in ("Front","Rear"))
    l,r=sorted(p[0] for p in author["notch_shoulders"])
    yy=np.linspace(19.75,min(front[1],skin.bounds[1,1])-.01,480)
    rays=np.column_stack((np.repeat(np.linspace(l,r,7),len(yy)),np.tile(yy,7),np.full(len(yy)*7,20.)))
    hits,_,_=skin.ray.intersects_location(rays,np.tile([0.,0.,-1.],(len(rays),1)),multiple_hits=False)
    height=rear[2]+(front[2]-rear[2])*(hits[:,1]-rear[1])/(front[1]-rear[1])
    return {"samples":len(hits),"channel_crossings":int(np.sum(hits[:,2]>=height)),
            "minimum_clearance_game_space":round(float(np.min(height-hits[:,2])),5)}


def inspect():
    receipt=json.loads((OUT/"export.json").read_text()); ref=json.loads((OUT/"reference-landmarks.json").read_text())
    old=BASE/"R2/Body/SM_AKM_BlackFalcon_Exterior.glb"
    frames={}
    all_rows={}
    for key,file,main,low in (("R2",old,(150,169),(170,185)),("R3",OUT/receipt["glb"],(164,178),(189,199))):
        z,mat,norm=raster(file,receipt)
        frames[key]=(z,mat)
        boxes=groups(mat)
        all_rows[key]=score(boxes,main,low,ref)
        all_rows[key]["side_polymer_floors"]=boxes
        us=np.asarray([198,253,306,365]);vs=np.asarray([162,163,162,162])
        all_rows[key]["flank_face_normals_sign"]=norm[((vs-V0)*SCALE).astype(int),((us-U0)*SCALE).astype(int)].tolist()
        low_edge=[]
        for u in [*range(115,185,2),*range(274,390,2)]:
            row=(mat[:,int((u-U0)*SCALE)]>0).nonzero()[0]
            if len(row):low_edge.append([(row[-1]+.5)/SCALE+V0,198.7 if u<185 else 198.9])
        lo=np.asarray(low_edge)
        all_rows[key]["unoccluded_lower_outline_rms_pixels"]=round(float(np.sqrt(np.mean((lo[:,0]-lo[:,1])**2))),3)
        all_rows[key]["raised_factory_sight_clearance"]=raised_sight_clearance(file)
    seals={}
    for side in (-1,1):
        depth,mat,norm=raster(OUT/receipt["glb"],receipt,side)
        native=donor_skin(receipt,side)
        lo=int((128-V0)*SCALE);hi=int((199.-V0)*SCALE)
        xx=np.indices(mat.shape)[1]/SCALE+U0
        band=(mat==3)&(xx>127)&(xx<378)
        band[:lo]=False;band[hi:]=False
        seals[str(side)]={"liner_samples":int(band.sum()),"native_surface_in_front":int(((native>depth+.004)&band).sum()),
                         "inward_facing_liner_samples":int(((norm<0)&band).sum())}
    if any(s["native_surface_in_front"] or s["inward_facing_liner_samples"] for s in seals.values()):
        raise ValueError(f"Visible donor or reversed pocket surfaces: {seals}")
    src=Image.open(BASE/"R3/Reference/ForeReference.png").convert("RGB").rotate(ANGLE,resample=Image.Resampling.BICUBIC,expand=True)
    src=src.resize((src.width*SCALE,src.height*SCALE),Image.Resampling.LANCZOS).crop((U0*SCALE,V0*SCALE,U0*SCALE+WW,V0*SCALE+HH))
    board=Image.new("RGB",(WW,3*(HH+37)),(30,33,37));draw=ImageDraw.Draw(board)
    font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",23)
    def put(i,pic,text):
        yy=(HH+37)*i;draw.text((8,yy+4),text,font=font,fill=(241,242,241));board.paste(pic,(0,yy+37))
    put(0,src,"参考近照 · 长轴校平")
    for i,(key,(z,mat)) in enumerate(frames.items(),1):
        safe=np.where(mat>0,z,0.);dy,dx=np.gradient(safe)
        light=np.clip(-dy*.9-dx*.34,-.6,.7)
        tones=np.array([[88,92,96],[82,88,95],[95,101,108],[32,36,39]])[mat]
        col=np.where(mat[:,:,None]>0,tones*(1+light[:,:,None]),tones)
        put(i,Image.fromarray(np.uint8(np.clip(col,0,255))),key+" · 同尺度侧面网格投影（颜色区分槽壁与衬底）")
    board.save(OUT/"fore-proportion-comparison.jpg",quality=92)
    oldrow,newrow=all_rows["R2"],all_rows["R3"]
    if newrow["main"]["floor_count"]!=5 or newrow["low"]["floor_count"]!=5:raise ValueError(newrow)
    if newrow["raised_factory_sight_clearance"]["channel_crossings"]:raise ValueError("Decorative spine blocks sight artwork")
    for key in ("main","low"):
        if newrow[key]["centre_rms_as_fraction_of_fore_span"]>.009:raise ValueError(newrow)
    # Functional collision is deliberately absent; this is artwork in game root space.
    report={"source":"Visible positive-X flank; orthographic triangle depth test. Same full receiver/nose registration for R2 and R3.",
            "method":"The input photograph is de-rolled, without guessing perspective from hidden device edges. Pocket centres are detected independently as connected regions of the nearest polymer material on the exported GLB.",
            "limitations":"Surface-ID projection is a hierarchy/shape diagnostic and does not simulate the photograph's lighting. Unseen flank and top under the attachment are inferred. Results compare the visible features only.",
            "receiver_to_fore_span":{"photograph":round((1028-710)/(710-381),4),"R2":round((52.82-20.05)/(20.05+9.54),4),"R3":round((53.02-21.88)/(21.88+9.54),4)},
            "projected_rows":all_rows}
    report["window_liners_both_flanks"]=seals
    (OUT/"geometry-check.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    receipt["geometry_check"]=str(OUT/"geometry-check.json")
    import hashlib
    receipt["sha256"]={name:hashlib.sha256((OUT/receipt[name]).read_bytes()).hexdigest() for name in ("master","fbx","glb")}
    tmp=OUT/"mesh.json.tmp"
    tmp.write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    tmp.replace(OUT/"mesh.json")
    print("R3 geometry ready",[(k,v["main"]["floor_count"],v["low"]["floor_count"]) for k,v in all_rows.items()])

if __name__=="__main__":inspect()
