from pathlib import Path
import sys,math,bpy,bmesh
from math import sin,cos,pi
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as e
import rework_chest_serpent_v2 as r
out=e.SRC_ROOT/'V7_20261219'
e.EXP_CHAR_DIR=out/'Exports/Character'
for d in (out/'BlenderMaster',e.EXP_CHAR_DIR): d.mkdir(exist_ok=True,parents=True)
arm=bpy.data.objects['SK_ChestSerpentMimic_Armature']
obj=bpy.data.objects['SK_ChestSerpentMimic']
bm=bmesh.new()
bm.from_mesh(obj.data)
uv=bm.loops.layers.uv.active
dw=bm.verts.layers.deform.verify()
def skin(v,weights):
    for name,w in weights.items():
        if w>0:v[dw][obj.vertex_groups[name].index]=w
def patch(n,m,point,mat,flip=False):
    grid=[]
    for i in range(n+1):
        row=[]
        for j in range(m+1):
            p,tex,weights=point(i/n,j/m)
            v=bm.verts.new(p)
            skin(v,weights)
            row.append((v,tex))
        grid.append(row)
    for i in range(n):
        for j in range(m):
            corners=[grid[i][j],grid[i+1][j],grid[i+1][j+1],grid[i][j+1]]
            if flip:corners.reverse()
            f=bm.faces.new([v for v,t in corners])
            f.material_index=mat
            f.smooth=True
            for l,(_,t) in zip(f.loops,corners):l[uv].uv=t
def throat(u,v):
    x=(u-.5)*79
    z=136+32*v
    radius=math.hypot(x/35,(z-150)/15)
    y=-54-7*min(1,radius)**1.5+1.1*cos(19*radius)+.7*sin(34*u+4*v)
    lid=.85*e.smoothstep(.46,1,v)
    return (x,y,z),(u,.93-.55*min(1,radius)),{'chest_lower':1-lid,'chest_lid':lid}
patch(42,26,throat,2)
def tube(points,radii,mat,fn):
    start=len(bm.verts)
    nf=len(bm.faces)
    r.add_organic_tube(bm,uv,list(map(Vector,points)),radii,12,.22,.71)
    bm.verts.ensure_lookup_table();bm.faces.ensure_lookup_table()
    for i in range(start,len(bm.verts)):skin(bm.verts[i],fn(bm.verts[i].co))
    for i in range(nf,len(bm.faces)):bm.faces[i].material_index=mat
def tongue(p):
    w=.88*e.smoothstep(57,76,-p.y)
    return {'chest_lower':1-w,'tongue_01':w}
tube([(0,-51,144),(0,-59,145),(0,-67,146),(0,-74,147),(0,-82,147)],[6,8,7,5,2],2,tongue)
for side in (-1,1):
    tube([(side*x,y,z) for x,y,z in [(15,-55,140),(10,-62,142),(8,-68,143),(5,-76,144)]],[2,3,2.2,1],2,tongue)
    def collar(p):
        chest=e.smoothstep(9,39,-p.y)
        neck=.65*(1-e.smoothstep(95,112,p.z))
        return {'chest_lower':chest,'neck_05':(1-chest)*(1-neck),'neck_04':(1-chest)*neck}
    def shield(u,v):
        y=-42+47*u+6*(v-.5)
        z=120-16*u+(v-.5)*(22+11*sin(pi*u))
        x=side*(15+9*sin(pi*u*.85)+3*sin(pi*v)+.7*cos(27*u+5*v)-7*(2*v-1)**4)
        p=Vector((x,y,z))
        return p,(u,.08+.78*v),3,collar(p)
    def surface(u,v):
        p,t,_,w=shield(u,v)
        return p,t,w
    patch(32,16,surface,3,side<0)
    for k in range(5):
        points=[]
        for i in range(13):
            t=i/12
            p=shield(.04+.91*t,.12+.18*k+.048*sin(7*t+k))[0]
            p.x+=side*(.65-4*(2*t-1)**6)
            points.append(p)
        tube(points,[.45+1.05*sin(pi*i/12) for i in range(13)],3,collar)
bm.to_mesh(obj.data);bm.free();obj.data.update()
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster/ChestSerpent_V7_cm.blend'),relative_remap=True)
arm.animation_data_clear()
e.reset_pose(arm)
bpy.context.view_layer.update()
e.export_lods(arm,obj)
