"""Sculpt the Black Falcon fore exterior in the existing virtual receiver frame."""
import importlib.util
import json
import os
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("falcon_shared",HERE.parents[1]/"BlackFalconR1/build_exterior.py")
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
ROOT=r.ART.parent
OUT=Path(os.environ.get("BF_GEOMETRY_OUT",ROOT/"R3/Body"))
REF=json.loads((OUT/"reference-landmarks.json").read_text(encoding="utf8"))
HEEL,END=REF["visual_fore_limits_x"]
BACK,NOSE=21.88,53.02
FREQ=(NOSE-BACK)/(END-HEEL)
VISIBLE=ROOT/"R2/Finish/AKM_BlackFalcon_R2_Master.blend"
if not VISIBLE.exists():VISIBLE=ROOT/"R2/Body/AKM_BlackFalcon_R2_Master.blend"
def yof(u):return BACK+(u-HEEL)*FREQ
def zof(v):return 1.36+(199.-v)*.098
def sample(u,curve):return r.interpolate(u,curve)
def edge(u):return sample(u,[(80,147),(84,145),(140,139.8),(193,139.5),(313,139.9),(339,140.3),(369,146.6),(391,153.1),(399,158.),(400,160.)])
def ridge(u):return sample(u,[(80,154.3),(94,153.6),(146,152.7),(270,152.9),(343,154.0),(375,155.7),(391,157.8),(400,162.8)])
def crease(u):return sample(u,[(80,181),(88,186.4),(99,188.2),(175,188.6),(292,189.1),(389,189.2),(400,184.8)])
def bottom(u):return sample(u,[(80,186),(89,198.1),(99,201.8),(110,198.7),(200,199.0),(240,198.7),(254,198.0),(275,198.75),(387,198.9),(391,197.3),(397,189.),(400,186.1)])
def wide(u):return sample(u,[(80,2.56),(93,2.565),(138,2.525),(320,2.445),(385,2.40),(395,2.35),(400,2.23)])
def roof(u):return sample(u,[(80,7.25),(98,7.46),(105,7.5),(109,9.26),(115,9.64),(177,9.61),(223,9.53),(239,9.52),(246,9.39),(258,9.19),(294,9.08),(348,8.93),(366,8.70),(387,8.07),(400,7.04)])
STATIONS=sorted({80,84,88,89,93,94,98,99,105,109,110,115,138,140,146,150,175,177,193,200,223,239,240,246,254,258,270,275,292,294,313,320,339,343,348,366,369,375,385,387,389,391,395,397,399,400})

def side_x(u,v):
    w=wide(u);k=ridge(u);m=crease(u)
    if v<k:return w-.29*(k-v)/max(1,k-edge(u))
    if v>m:return w-.48*(v-m)/max(1,bottom(u)-m)
    return w


def rounded_box(l,t,rr,b,radius):
    ry=min(radius,(b-t)*.47)
    rx=min(radius,(rr-l)*.47)
    pts=[]
    for cx,cy,a in ((rr-rx,t+ry,-pi/2),(rr-rx,b-ry,0),(l+rx,b-ry,pi/2),(l+rx,t+ry,pi)):
        for j in range(7):
            ang=a+pi*.5*j/6
            pts.append((cx+rx*cos(ang),cy+ry*sin(ang)))
    return pts


def dot(x,y,rr):return [(x+rr*cos(r.TAU*j/28),y+rr*sin(r.TAU*j/28)) for j in range(28)]


def pocket(kind,loc):
    if kind=="round":
        x,y,rr=loc
        return (x,y),dot(x,y,rr)
    l,t,right,b=loc
    return ((l+right)*.5,(t+b)*.5),rounded_box(l,t,right,b,2.45 if kind=="main" else 1.6)


def side_panel(sign,section,top,sole,patterns,x_function=side_x):
    outer=[(u,top(u)) for u in STATIONS]+[(u,sole(u)) for u in reversed(STATIONS)]
    holedata=[(kind,*pocket(kind,loc)) for kind,loc in patterns]
    loops=[outer]+[x[2] for x in holedata]
    pts=[];edges=[]
    for loop in loops:
        start=len(pts);pts.extend(Vector(p) for p in loop)
        edges.extend((start+i,start+(i+1)%len(loop)) for i in range(len(loop)))
    xy,_,tri,_,_,_=delaunay_2d_cdt(pts,edges,[],0,1.e-6)
    def convert(u,v,depth=0.):return (r.C+sign*(x_function(u,v)-depth),yof(u),zof(v))
    vertices=[convert(q.x,q.y) for q in xy]
    faces=[];slots=[]
    for ids in tri:
        pos=sum((xy[a] for a in ids),Vector((0.,0.)))/len(ids)
        if r.inside(pos,outer) and not any(r.inside(pos,loop) for _,_,loop in holedata):
            faces.append(tuple(ids));slots.append(r.COAT)
    for kind,(cu,cv),loop in holedata:
        # Filleted silhouettes with a rolled edge, a separate dark sidewall,
        # and a closed, recessed liner. The native decorative wood stays hidden.
        wx=max(p[0] for p in loop)-min(p[0] for p in loop)
        wh=max(p[1] for p in loop)-min(p[1] for p in loop)
        depth={"main":.33,"round":.14,"low":.21,"upper":.14}[kind]
        inset_scale=.64 if kind=="upper" else 1.
        steps=[(0.,0.),(.46*inset_scale,.036),(.91*inset_scale,depth-.023),(1.08*inset_scale,depth)]
        k=None
        for j,(inset,d) in enumerate(steps):
            n=len(vertices)
            for u,v in loop:
                su=cu+(u-cu)*(1-2*inset/wx)
                sv=cv+(v-cv)*(1-2*inset/wh)
                vertices.append(convert(su,sv,d))
            if k is not None:
                for i in range(len(loop)):
                    h=(i+1)%len(loop)
                    faces.append((k+i,k+h,n+h,n+i));slots.append(r.COAT if j==1 else (r.STEEL if j==2 else r.POLY))
            k=n
        faces.append(tuple(k+i for i in range(len(loop))));slots.append(r.POLY)
    obj=r.make(f"R3 {section} • {'right' if sign>0 else 'left'}",vertices,faces,slots,0,weighted=False)
    obj["relief"]="closed cosmetic recesses"
    obj["row_count"]=len(holedata)
    return obj


def dorsal():
    # Above the photographed main panel the contour is noticeably leaner at
    # the nose. Behind the removable top ornament the narrow crest is inferred.
    def high(u):return max(zof(edge(u))+.145,roof(u))
    def inner(u):return sample(u,[(80,1.42),(223,1.39),(290,1.27),(400,1.13)])
    def high_v(u):return 199.-(high(u)-.061-1.36)/.098
    def flank(u,v):
        roof_x=inner(u)+.16;side=wide(u)-.29
        t=max(0.,min(1.,(edge(u)-v)/(edge(u)-high_v(u))))
        return side+(roof_x-side)*t
    curve=[]
    for u in STATIONS:
        hi=high(u);w=inner(u)
        half=[(w+.16,hi-.061),(w+.10,hi-.028),(w,hi)]
        ring=half+[(-x,z) for x,z in reversed(half)]
        curve.append((yof(u),ring))
    r.loft("R3 • swept top shoulder and short falling nose",curve,r.COAT,.016)
    for sign in (-1,1):
        # Between the independent rear sight and dorsal accessory the photo
        # exposes two complete slender, inset shadow bars under the crest.
        bars=[("upper",box) for box in [(177.,132.25,215.,137.0),(226.,132.45,263.8,137.12),
              (275.,132.7,312.5,137.4),(323.3,132.9,351.8,137.55)]]
        side_panel(sign,"dorsal sloped window panel",high_v,edge,bars,flank)
    # A short uninterrupted rear landing leads into the visible steps. The
    # partially obscured forward run is lower and stops before the front bevel.
    for j in range(17):
        u1=142+j*12.9;u2=u1+8.2
        z=roof((u1+u2)*.5)-.025
        r.crown_tile("R3 • short dorsal scale",j,yof(u1),yof(u2),z,.91 if j<8 else .85,.14 if j<8 else .10)


def sole():
    curve=[]
    for u in STATIONS:
        z=zof(bottom(u));w=side_x(u,bottom(u))
        curve.append((yof(u),[(w,z),(w-.13,z-.065),(w-.35,z-.09),
                                (-w+.35,z-.09),(-w+.13,z-.065),(-w,z)]))
    r.loft("R3 • narrow sealed underside and grip landing",curve,r.COAT,.012)


def trim():
    for side in (-1,1):
        # The locating shape is part of the external artwork and ends at the
        # same receiver junction as R2. A separate triangular heel hangs below.
        profiles=[]
        for y,w,z0,z1 in ((19.97,2.59,1.58,7.26),(20.18,2.62,1.45,7.35),
                          (21.43,2.585,1.44,7.27),(21.88,2.53,1.47,7.05)):
            ring=[(2.03,z0+.12),(w-.09,z0),(w,z0+.13),(w,z1-.19),(w-.12,z1),(2.03,z1-.10)]
            profiles.append((y,[(side*x,z) for x,z in ring]))
        r.loft(f"R3 • extended receiver shoulder {side}",profiles,r.COAT,.028)
        outline=[(80.5,180.9),(82,194.5),(86,204),(96,207.1),(101,206.6),
                 (108,199.1),(116,196.8),(113,193.2),(94,194),(90,184)]
        poly=[(yof(u),zof(v)) for u,v in outline]
        r.plate(f"R3 • lower swept heel {side}",poly,side,2.00,2.48,r.COAT,.025)
        r.disc(f"R3 • heel medallion {side}",side,yof(95),zof(201.2),.475,2.47)
        u,v=333.,151.5
        r.disc(f"R3 • single high front medallion {side}",side,yof(u),zof(v),.418,side_x(u,v))
    def end_section(u):
        w=wide(u);z=zof(bottom(u));top=roof(u)
        return [(w-.52,z),(w-.05,z+.37),(w-.01,zof(crease(u))),(w-.02,zof(ridge(u))),
                (w-.32,zof(edge(u))),(1.28,top-.03),(-1.28,top-.03),(-w+.32,zof(edge(u))),
                (-w+.02,zof(ridge(u))),(-w+.01,zof(crease(u))),(-w+.05,z+.37),(-w+.52,z)]
    r.loft("R3 • short faceted sealed nose",[(yof(u),end_section(u)) for u in (395.5,398.2,400.)],r.COAT,.024)
    ring=lambda rr:[(rr*cos(i*r.TAU/36),5.10+rr*sin(i*r.TAU/36)) for i in range(36)]
    r.loft("R3 • dark nose bead",[(NOSE-.06,ring(1.49)),(NOSE+.075,ring(1.48)),(NOSE+.15,ring(1.34))],r.STEEL,.019)


def run():
    bpy.ops.wm.open_mainfile(filepath=str(VISIBLE))
    obsolete=bpy.data.collections.get("02 Ventilated fore shell")
    if not obsolete:raise ValueError("R2 editable fore group missing")
    for o in list(obsolete.objects):bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.collections.remove(obsolete)
    r.FINISH={key:bpy.data.materials[key] for key in (r.COAT,r.STEEL,r.POLY)}
    r.collection("02 Photo-matched fore exterior")
    for sign in (-1,1):
        main=[("main",x) for x in REF["main_windows"]]+[("round",x) for x in REF["upper_dimples"]+REF["lower_dimples"]]
        side_panel(sign,"central pierced flank",ridge,crease,main)
        side_panel(sign,"inclined shoulder",edge,ridge,[])
        side_panel(sign,"lower chamfer with five recesses",crease,bottom,[("low",x) for x in REF["lower_slits"]])
    dorsal();sole();trim()
    bpy.context.preferences.filepaths.save_version=0
    objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    master=OUT/"AKM_BlackFalcon_R3_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master))
    bpy.ops.object.join()
    obj=bpy.context.view_layer.objects.active;obj.name=obj.data.name=r.STEM
    tri=obj.modifiers.new("Game triangles","TRIANGULATE");tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    bpy.ops.export_scene.fbx(filepath=str(OUT/(r.STEM+".fbx")),use_selection=True,object_types={"MESH"},
       axis_forward="-Y",axis_up="Z",apply_unit_scale=True,mesh_smooth_type="FACE",use_tspace=True,bake_anim=False,path_mode="STRIP")
    bpy.ops.export_scene.gltf(filepath=str(OUT/(r.STEM+".glb")),export_format="GLB",use_selection=True,
       export_texcoords=True,export_normals=True,export_tangents=True,export_animations=False,export_cameras=False,export_lights=False)
    occlusion=importlib.util.spec_from_file_location("falcon_packed_orm",HERE.parents[1]/"BlackFalconR2/Body/material_study.py")
    finish=importlib.util.module_from_spec(occlusion);occlusion.loader.exec_module(finish)
    finish.OUT=OUT
    finish.bind_occlusion()
    receipt={"version":"R3","source":str(master),"master":master.name,"fbx":r.STEM+".fbx","glb":r.STEM+".glb",
             "import_uniform_scale":1.0,"ue_fbx_uniform_scale":1.0,"editable_parts":len(objects),"triangles":len(obj.data.polygons),
             "root_frame":"same WPN_root art frame as R2","material_slots":[m.name for m in obj.data.materials],
             "finish_source":str(VISIBLE),"reference":str(OUT/"reference-landmarks.json"),
             "fore_art_frame":[BACK,NOSE],"photo_mapping":{"horizontal_origin":HEEL,"horizontal_scale":FREQ,
             "vertical_origin":199.,"vertical_scale":.098,"vertical_offset":1.36},
             "surface_structure":"Five wide windows, five thin lower recesses; four upper and five lower round dimples on the near side, deep sealed floors, triangular heel and a tapered short nose. Mirror flank inferred."}
    # Inspection reads exported triangles before the production-ready marker.
    (OUT/"export.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":run()
