"""Stonework with genuine undercuts, worn fillets and depth below the surviving V11 arch.
Derive the two bodies from the project's original V8 authoring primitives.
"""
import sys,os,json,math,random
from pathlib import Path
from mathutils import Vector
from math import pi,cos,sin
import bpy,bmesh
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import build_hedgemaze_v8_props_blender as v8
out=Path(os.getenv("HM_SOURCE",str(v8.SRC_ROOT)))/"PlanA22"
v8.MESH_OUT=out/"Meshes"
v8.MESH_OUT.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
write=v8.save_v8_closed_mesh
v8.save_v8_closed_mesh=lambda bm,*args,**kwargs: bm
v8out=v8.export_fbx
def retain(o,path):
    v8out(o,path)
    duplicate=o.copy()
    duplicate.data=o.data.copy()
    bpy.context.collection.objects.link(duplicate)
v8.export_fbx=retain
edge=(.32,.85,.94,.09)
deep=(.53,.39,.62,.24)
def box(bm,x,y,z,sx,sy,sz,b=.58,vc=edge):
    v8.add_bevel_box(bm,x-sx,x+sx,y-sy,y+sy,z-sz,z+sz,bevel_cm=b,segs=2,vc=vc)
def cord(bm,path,r,vc=edge):
    v8.add_cnc_beveled_bar(bm,[Vector(p) for p in path],[r]*len(path),[r*.92]*len(path),vc=vc,smooth_along=True)
def relief(bm,x,z,R):
    # Flush octagonal socket with an open quatrefoil roll and central stone boss.
    for a in range(4):
        pts=[]
        for j in range(15):
            theta=pi*(a*.5+j/28)
            radius=R*(.84+.16*cos(theta*4))
            pts.append((x,radius*cos(theta),z+radius*sin(theta)))
        cord(bm,pts,R*.088)
    for k in range(4):
        a=k*pi/2
        def petal(t):
            y=R*(.10+.47*sin(t))
            dz=R*.16*sin(t*2)
            return (x-.24,y*cos(a)-dz*sin(a),z+y*sin(a)+dz*cos(a))
        cord(bm,[petal(.10+i*(pi-.20)/10) for i in range(11)],R*.056)
    box(bm,x-.20,0,z,1.14,1.49,1.49,.63)
def lancet(bm,face,x,w,foot,spring,rise,r=.95):
    a=face*pi/2
    def at(y,z): return (x*cos(a)-y*sin(a),x*sin(a)+y*cos(a),z)
    for sign in [-1,1]:
        side=[at(sign*w,foot),at(sign*w,spring)]
        for i in range(1,15):
            t=i/14
            side.append(at(sign*w*(1-t**1.9),spring+rise*(t*1.36-.36*t*t)))
        cord(bm,side,r)
        # A pair of cusp shoulders echo the carved tablet below.
        # Bring the cusp back to the rib instead of ending on a sawn-off bar.
        # Both ends key into the continuous outer molding.
        cusp=[]
        for j in range(15):
            t=j/14
            u=.055+.565*t
            y=w*(1.-u**1.9)-min(w*.292,6.5)*(sin(t*pi)**1.35)
            cusp.append(at(sign*y,spring+rise*(u*1.36-.36*u*u)))
        cord(bm,cusp,r*.52)
    apex=at(0,spring+rise-.33)
    box(bm,*apex,1.32*r,1.32*r,1.56*r,.56*r)
def ring(bm,height,rx,outer):
    v8.add_stacked_profile_loft(bm,[(height-2.5,rx,rx),(height-1.,outer,outer),
        (height+.5,outer,outer),(height+2.35,rx-.18,rx-.18)],n_sides=4,vc=(.38,.87,.94,.12))
def wear(bm):
    # Local stone arrises only. Preserve original carved UVs, lamp and gate envelopes.
    bm.normal_update()
    rng=random.Random(61215)
    for v in bm.verts:
        if any(f.material_index for f in v.link_faces):continue
        if v.co.z<1 or abs(v.co.x)>60 or abs(v.co.y)>60:continue
        d=abs(v.normal.z)
        if not .13<d<.99:continue
        a=.085+.19*max(0.,1.-v.co.z/140.)
        v.co-=v.normal*rng.uniform(.06,a)
def gate():
    bm=bmesh.new()
    v8.populate_v8_gate_pillar_bmesh(bm)
    # Human-scale finials, inset and stepped jambs around the lower stone tablet.
    for s in [-1,1]:
        box(bm,-46.58,s*28.9,149,2.43,2.96,45,.92)
        box(bm,-48.90,s*28.6,147.75,1.12,1.07,39.40,.58)
        for z in [111.,184.6]:box(bm,-47.51,s*28.9,z,2.70,4.13,1.87,.63)
        box(bm,-47.08,s*29.1,254,2.16,2.78,54.6,.81)
        for z in [209.,298.]:box(bm,-47.86,s*28.98,z,2.4,3.7,2.2,.60)
    box(bm,-46.94,0,191.6,2.35,30.45,2.54,.86)
    box(bm,-46.79,0,106.5,2.28,24.78,1.32,.42,deep)
    # Pointed front and side reveals in the existing projection. No second gateway.
    lancet(bm,0,-46.64,22.6,108.1,153.,33.7,1.35)
    for face in [1,2,3]:
        lancet(bm,face,-46.54,25.40,109.,258.,44.7,1.33)
        lancet(bm,face,-46.51,22.,111.,256.,41.,.76)
    for s in (-1,1):
        for sy in (-1,1):
            for z in [106.,197.,213.,314.]:
                v8.add_stacked_profile_loft(bm,[(z-1.5,8.1,8.1),(z-.58,9.86,9.86),(z+.60,9.86,9.86),(z+1.5,8.18,8.18)],cx=s*42.5,cy=sy*42.5,n_sides=8,rot_offset=pi/8,vc=edge)
    ring(bm,42.5,56.85,59.1)
    ring(bm,76.,47.0,51.8)
    ring(bm,323.,44.,48.9)
    relief(bm,-51.64,278.,13.)
    # Small bosses in the solid frieze between the original dentils.
    for y in [-18.,0.,18.]:
        box(bm,-50.0,y,340.9,2.10,3.3,3.5,1.12)
    return bm
def pilaster():
    bm=v8.build_v8_gothic_pilaster_960()
    lancet(bm,0,-39.1,19.6,107.,178.,33.3,1.5)
    for s in [-1,1]:
        box(bm,-39.,s*23.,160.,1.9,1.97,57.,.69)
        for z in [98.,221.,331.,460.,593.,711.,858.]:
            box(bm,-38.52,s*18.9,z,2.0,5.,1.94,.65)
    for z in (103.,217.,325.):
        box(bm,-38.91,0.,z,2.81,24.,1.8,.62)
    relief(bm,-42.72,273.,14.)
    for z in (419.,679.):
        lancet(bm,0,-38.83,17.75,z,z+119.,47.,1.76)
        lancet(bm,0,-38.72,13.7,z+4.,z+112.,39.,.85)
    return bm
info={}
for kind,name,body in [("gate_pillar","GatePillar",gate),("pilaster_960","Pilaster",pilaster)]:
    mesh=body()
    wear(mesh)
    tag="SM_HM_A22_"+name
    asset=write(mesh,tag,["M_HM_V8_GothicStoneV32","M_HM_V8_PillarLancetV32"],uv_scale_cm=123.,bake_ao=True)
    info[kind]=dict(name=tag,tris=asset['tris'])
(out/"masonry.json").write_text(json.dumps(info,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"HM22_Masonry.blend"),compress=True)
