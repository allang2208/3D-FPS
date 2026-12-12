"""Refine only the basalt around the V3 iris. Blender 5.1 background script.
Load the original V3 master, keep the crystal geode, eyes and spirits in place.
All carving and shell queries are in cm, returning to the master's metres.
"""
import ast, math, random, json, sys
from math import cos, sin, pi, tau, exp, sqrt, radians
from pathlib import Path
import bpy, bmesh
from mathutils import Vector as V, noise
from mathutils.bvhtree import BVHTree
import numpy as np

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[2]
ART=(PROJECT/'Content').resolve().parent/'ArtProduction'
SOURCES=ART/'SourceAssets/Monsters/MagicCrystalObelisk'
BATCH='EyeRimV4_20261212'
HOME=SOURCES/BATCH
MASTER=HOME/'BlenderMaster'
EXP=HOME/'Exports'
LOG=ART/'MagicCrystalObelisk'/BATCH
for d in (MASTER,EXP,LOG): d.mkdir(parents=True,exist_ok=True)
source=SOURCES/'GhostV3_20261212/BlenderMaster/MagicCrystalObelisk_Ghosts_V3.blend'
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.edit.use_global_undo=False
scene=bpy.context.scene
root=bpy.data.objects['OBELISK | root']
floatroot=bpy.data.objects['FLOAT | mass center']
ctl=root.users_collection[0]
meshes=sorted((o for o in scene.objects if o.type=='MESH' and o.name[:2].isdigit()),key=lambda o:o.name)
crown,socket=meshes[4:6]
rock=bpy.data.materials['M_Obelisk_Basalt']
gem=bpy.data.materials['M_Deep_Sapphire']
pane=bpy.data.materials['M_Sapphire_SoulWindow']
random.seed(127411)
R=random.uniform
# Use the V3 definitions for the cut and the existing game export contract.
# Do not run its top level, which would rebuild the rest of the model.
v3=HERE/'author_obelisk_v3.py'
tree=ast.parse(v3.read_text(encoding='utf-8-sig'))
required={'select','uv_project','width','front','fissure','save_fbx','save_glb','export_lod','clamp','smooth'}
helpers=[f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name in required]
exec(compile(ast.Module(body=helpers,type_ignores=[]),str(v3),'exec'),globals())
bpy.context.view_layer.update()

def graph_parts(bm):
    bm.verts.index_update()
    done=set()
    for v in bm.verts:
        if v.index in done:continue
        stack=[v];done.add(v.index);part=[]
        while stack:
            a=stack.pop()
            part.append(a)
            for edge in a.link_edges:
                other=edge.other_vert(a)
                if other.index not in done:
                    stack.append(other);done.add(other.index)
        yield part

def strip_and_fit():
    # Reuse all V3 blue crystal islands and their worn edges. The unconnected
    # grey plugs of the former rim are the only geometry replaced in 06.
    bm=bmesh.new();bm.from_mesh(socket.data)
    stone_idx=socket.data.materials.find(rock.name)
    drop=[v for v in bm.verts if v.link_faces and all(f.material_index==stone_idx for f in v.link_faces)]
    bmesh.ops.delete(bm,geom=drop,context='VERTS')
    # Keep the front of the existing sapphire and its point. Slide the
    # exposed sawn root at the top of the opening back under the crown.
    inv=socket.matrix_world.inverted()
    for v in bm.verts:
        p=100*(socket.matrix_world@v.co)
        if p.z<286 or abs(p.x)>8.8:continue
        weight=smooth(286.,295.,p.z)*smooth(9.,5.,abs(p.x))
        p.y+=weight*(6.35+.33*p.x)
        p.z+=weight*(3.1+.34*p.x)
        v.co=inv@(p*.01)
    bm.normal_update()
    bm.to_mesh(socket.data);bm.free();socket.data.update()

    bm=bmesh.new();bm.from_mesh(crown.data)
    idx=crown.data.materials.find(rock.name)
    field=list(graph_parts(bm))
    shell=max(field,key=len)
    lut={v.index:i for i,v in enumerate(shell)}
    surface=BVHTree.FromPolygons([100*(crown.matrix_world@v.co) for v in shell],
        [tuple(lut[v.index] for v in f.verts) for f in bm.faces if f.verts[0].index in lut])
    # A block on the left shoulder intrudes into the eye close-up. Keep its
    # fault anchors and compress just the side facing the camera into shale.
    inv=crown.matrix_world.inverted()
    for island in field:
        if island is shell or not all(f.material_index==idx for v in island for f in v.link_faces):continue
        origin=sum((100*(crown.matrix_world@v.co) for v in island),V((0,0,0)))/len(island)
        if not (-46<origin.x<-28 and origin.y<0 and 205<origin.z<246):continue
        for v in island:
            p=100*(crown.matrix_world@v.co)
            hit=surface.ray_cast((-82,p.y,p.z),(1,0,0),81)[0]
            if hit:
                h=hit.x-p.x
                h=h*.35+noise.noise(p*.40)*.77+.31*noise.noise(p*.87)-.65*smooth(4.,9.,abs(p.z-origin.z))
                p.x=hit.x-h
                v.co=inv@(p*.01)
    bm.normal_update();bm.to_mesh(crown.data);bm.free();crown.data.update()
    return surface

surface=strip_and_fit()
def field(p):
    return noise.noise(p,noise_basis='PERLIN_NEW')

# Use the actual carved V3 geometry to find the fracture line, not a regular
# diamond or a uniformly distributed chain of stones. A binary search follows
# the last few millimetres of each lip where the cutter turns into the wall.
def sample_boundary(side,z):
    # Initial analytical prediction is bracketed using the actual front faces.
    a=0.; b=width(z)*.87
    for _ in range(13):
        x=(a+b)*.5
        p=surface.ray_cast((side*x,-90,z),(0,1,0),97)[0]
        if p and p.y<=front(side*x,z)+1.1:b=x
        else:a=x
    pt=surface.ray_cast((side*(b+.23),-90,z),(0,1,0),97)[0]
    y=front(side*b,z)
    if pt and abs(pt.y-y)<1.5:y=pt.y-.082
    return V((side*b,y,z))

class Margin:
    def __init__(self,side):
        self.side=side
        self.lo=192.4
        self.step=.20
        self.tab=[sample_boundary(side,self.lo+i*self.step) for i in range(527)]
    def p(self,z):
        u=clamp((z-self.lo)/self.step,0.,len(self.tab)-1.0001)
        i=int(u)
        return self.tab[i].lerp(self.tab[i+1],u-i)
    def frame(self,z,span):
        mid=self.p(z)
        wide=.5*(self.p(z-span)+self.p(z+span))
        return mid.lerp(wide,.34)

left=Margin(-1);right=Margin(1)
# Vertices shared along each shard. Width and depth vary independently; a
# longitudinal stepped plane forms a split face and the curling end undercuts it.
P=[];F=[];COL=[]
def vtx(p,c):
    P.append(p)
    COL.append(c)
    return len(P)-1
def poly(q):
    F.append(q)
def flake(margin,z0,z1,offset,spread,rise,burial,seed,kind='slab'):
    rng=random.Random(seed)
    length=z1-z0
    size=abs(length)
    n=max(4, min(32,round(size/(.82 if kind=='slab' else 1.16))))
    if kind=='silt': n=4
    if kind=='bed': n=29
    side=margin.side
    # local x points into the undisturbed host, local y towards the viewer.
    # One side always extends deep through the raw edge of the existing cut.
    cross=[(-1.04,-1.20),(-1.0,-.08),(-.86,.34),(-.50,.86),(-.06,1.),(.34,.68),
           (.72,.39),(1.0,-.14),(.83,-1.23),(-.15,-1.60)]
    if kind=='silt':cross=[(-1,-.87),(-1,.34),(-.08,1),(.63,.57),(1,-.34),(.46,-1.5)]
    N=len(cross);rings=[]
    phase=rng.random()*tau; accent=rng.uniform(.76,1.17)
    skew=rng.uniform(-.69,.69)
    rake=rng.uniform(-.72,.72)
    side_step=rng.uniform(.35,.78)
    dip=rng.uniform(-.44,.42)
    jog=rng.uniform(-.56,.56)
    fissure_line=rng.uniform(.24,.84)
    fade0,fade1=rng.uniform(.16,.46),rng.uniform(.085,.26)
    for i in range(n+1):
        u=i/n
        z=z0+length*u
        transition=smooth(0,fade0,u)*smooth(1,1-fade1,u)
        envelope=.12+.88*(transition**.57)
        if kind=='bed':envelope=.07+.93*max(0.,sin(u*pi))**.42
        line=margin.frame(z,min(1.25,.07*size))
        # Fracture runs beside the parent plane rather than standing on it.
        crest=sin(u*tau*1.26+phase)*.16+cos(phase+u*22)*.085
        k=field(V((z*.54,seed*.019,1.2)))
        radius=spread*envelope*(.92+crest+k*.23)
        cut=smooth(fissure_line-.044,fissure_line+.006,u)
        lateral=offset+spread*(1.3*skew*(u-.48)+.14*sin(phase+u*5.5)+jog*(cut-.5))
        if kind=='bed': lateral=offset+.13*sin(z*.4)
        ring=[]
        for j,(a,b) in enumerate(cross):
            edges=1. if abs(a)>.6 else .48
            rag=field(V((z*1.18,seed*.127,j*.44)))
            off=(a+rag*.26*edges)*radius+lateral
            # Real spalls break along their bedding plane. The neighbouring
            # layers catch different angles of light and split at different z.
            z1p=z+radius*(rake*a+.12*rag)*min(1.,size/5.)
            x=line.x+side*off
            jag=field(V((x*1.32,z1p*1.47,seed*.037)))
            wear=clamp(.5+.31*k+.36*jag)
            height=b*rise*envelope+rise*(.18*rag+.055*jag)
            height+=rise*(.26*(u>side_step)+dip*a-.15*cut)*envelope
            height+=min(.105,radius*.074)*field(V((x*2.61,z1p*2.79,seed*.47)))
            if b<0:height-=max(.38,.55*spread)*envelope
            # Bury the shoulder and most of each tapered end.
            height-=burial+rise*(1.-transition)*.39
            if kind=='bed':height-=.27
            if kind=='silt' and b<0:height-=1.23
            depth=line.y+.355*off+.14*(z1p-z)-height
            if off<-.26:depth+=min(3.4,-off*.74)
            p=V((x,depth,z1p))
            # Warm graphite along outer chips, cold mineral bounce inside.
            value=(.59+.71*wear)*accent
            if kind=='bed':value*=.63
            if kind=='scale':value*=.83
            if kind=='silt':value*=1.22
            if j in (2,3,6):value*=1.34 if jag>.08 else 1.07
            c=(value*.81,value*.93,value*(1.01+.12*clamp(-off*.58)),1.)
            ring.append(vtx(p,c))
        rings.append(ring)
    for i in range(n):
        for j in range(N):
            a,b=rings[i],rings[i+1]
            q=(j+1)%N
            poly((a[j],a[q],b[q],b[j]))
    poly(tuple(reversed(rings[0])))
    poly(tuple(rings[-1]))

# Uneven deposition: taper the two banks in opposite directions. The bright
# sapphire is left exposed at the widest part of the vortex.
for margin,sites in ((left,[(195,227),(217,245),(244,277),(272,295)]),
                     (right,[(196,217),(212,252),(249,271),(267,295)])):
    for a,b in sites:
        flake(margin,a,b,-.47,R(1.28,2.18),R(.58,1.07),.46,random.randrange(3200),'bed')

# Hand-placed outcrops (cm). Each has a broad broken plate, narrower parallel
# slivers, and short, angular fragments along its lower fault. Avoid a stone rim.
masses=[
    (left,294,278,1.10,2.01,1.11),(left,286,262,1.02,2.70,1.54),
    (left,276,255,.04,2.47,1.37),(left,260,249,.10,1.20,.78),
    (left,236,228,.18,.85,.72),(left,215,229,.31,2.16,1.29),
    (left,202,215,1.13,2.62,1.39),(left,193.9,202,.05,1.16,.95),
    (right,292.6,283,.31,1.02,.8),(right,276,262,.06,1.21,.85),
    (right,267,247,.94,2.32,1.33),(right,254,239,.41,1.84,1.21),
    (right,232,238,.25,.91,.69),(right,215,224,.12,1.07,.75),
    (right,199,220,.07,2.00,1.31),(right,194,207,.69,1.96,1.35)
]
for i,(margin,z,t,x,r,h) in enumerate(masses):
    flake(margin,z,t,x,r,h,.16,i*21+44)
    for j in range(3 if r>2.4 else (2 if r>1.55 else 1)):
        off=[-.81,.7,1.13][j]
        bottom=z+(t-z)*R(-.12,.41)
        end=t+(t-z)*R(-.24,.16)
        flake(margin,clamp(bottom,193.7,295),clamp(end,193.7,295),
              x+r*off,r*R(.28,.63),h*R(.46,.88),R(.08,.32),i*27+731+j,'scale')
    # Bedding planes continue inwards at the broken edge; these are recessed
    # behind the sapphire teeth, biased to the top and floor of the cavity.
    for j in range(1 if r<1.45 else 3):
        start=z+.45*(t-z)*R(-.22,.77)
        end=start+(t-z)*R(.27,.71)
        flake(margin,clamp(start,194,295),clamp(end,194,295),-1.7-R(.1,1.66),
              R(.73,1.89),R(.42,1.48),R(.97,2.65),4603+49*i+j,'scale')
    for j in range(9 if r>1.65 else 3):
        mid=R(min(z,t),max(z,t))
        span=R(.52,2.18)
        offset=x+R(-.84,1.17)*r
        flake(margin,mid,min(296.,mid+span),offset,R(.14,.51),R(.21,.51),R(-.98,-.14),68001+15*i+j,'silt')

def attach():
    # New geometry is stored directly in the original eye socket's local frame.
    inv=socket.matrix_world.inverted()
    data=bpy.data.meshes.new('Rift | weathered graphite')
    data.from_pydata([inv@(p*.01) for p in P],[],F)
    data.materials.append(rock)
    data.update()
    attr=data.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
    for j,c in enumerate(COL):attr.data[j].color=c
    data.color_attributes.active_color=attr
    bm=bmesh.new();bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    bm.normal_update()
    # Limit rounding to oxidised facets; retain the cleavage ridges.
    for edge in bm.edges:edge.smooth=edge.is_manifold and edge.calc_face_angle(0)<radians(26)
    for face in bm.faces:face.smooth=True
    bm.to_mesh(data);bm.free();data.update()
    # Broken stone requires a denser mineral texture than 40cm floor boulders.
    uv_project(data,.119)
    obj=bpy.data.objects.new('New ocular rock',data)
    socket.users_collection[0].objects.link(obj)
    obj.matrix_world=socket.matrix_world.copy()
    select([socket,obj]);bpy.ops.object.join()
    bpy.context.view_layer.update()
    socket.data.update()

attach()

def bake_rim():
    # Only the new material islands receive fresh contact occlusion. Preserve
    # the authored vertex colors on all V3 crystal surfaces and the glass.
    verts=[];polys=[]
    for obj in [crown,socket,meshes[6]]:
        off=len(verts)
        verts.extend(obj.matrix_world@v.co for v in obj.data.vertices)
        polys.extend(tuple(off+i for i in f.vertices) for f in obj.data.polygons)
    tree=BVHTree.FromPolygons(verts,polys,all_triangles=False,epsilon=.000004)
    me=socket.data
    data=me.color_attributes['Tint'].data
    index=me.materials.find(rock.name)
    nodes={i for face in me.polygons if face.material_index==index for i in face.vertices}
    rays=22
    for i in sorted(nodes):
        v=me.vertices[i]
        pt=socket.matrix_world@v.co
        n=v.normal.normalized()
        if n.length<.5:continue
        u=n.orthogonal().normalized();side=n.cross(u)
        start=pt+n*.00046;vis=0
        for j in range(rays):
            a=i*1.358+j*2.399963
            h=sqrt((j+.5)/rays)
            d=h*n+sqrt(1-h*h)*(cos(a)*u+sin(a)*side)
            dist=tree.ray_cast(start,d,.051)[3]
            if dist is not None:vis+=(1-dist/.051)**1.44
        factor=1-min(.79,vis/rays*.95)
        cr,cg,cb,ca=data[i].color
        bounce=clamp(n.dot((V((0,-.175,2.40))-pt).normalized()))
        data[i].color=(cr*factor,cg*factor*(1.+.12*bounce),cb*factor*(1.+.28*bounce),ca)
    me.update()
bake_rim()

root['model_revision']=BATCH
socket['source']='GhostV3: crown shard seated, basalt reshaped along the original cut.'
guide=next((t for t in bpy.data.texts if t.name.startswith('START HERE')),None)
if guide:
    notes=guide.as_string().replace('GHOST V3','EYE RIM V4')
    guide.clear();guide.write(notes+'\nV4  眼窝两侧岩层沿原切口布置。上段左侧贴附岩块减薄。沿用 V3 贴图。\n')
master=MASTER/'MagicCrystalObelisk_EyeRim_V4.blend'
select([root])
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(master),relative_remap=True)
print('Master written:',master,flush=True)
if '--master-only' in sys.argv:sys.exit(0)

# Switch to the same exchange shader subset used for V3, only in the export
# process. The saved native node trees and original V3 source are untouched.
for mat in bpy.data.materials:
    if not mat.use_nodes:continue
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    if not bs:continue
    if mat in (rock,gem,pane):
        normal=next(t for t in nt.nodes if t.type=='NORMAL_MAP')
        nt.links.new(normal.outputs['Normal'],bs.inputs['Normal'])
    if mat.name.startswith(('M_Iris_PhaseDust','M_Wraith_Mist','M_Miner_TidalGlass',
                            'M_Miner_HelmetPatina','M_Phantom_Rim','M_Sapphire_SoulWindow')):
        mat.surface_render_method='BLENDED'
    if mat.name in ('M_Miner_TidalGlass','M_Phantom_Rim','M_Miner_HelmetPatina','M_CatEye'):
        for k in ('Emission Strength','Emission Color'):
            for link in list(bs.inputs[k].links):nt.links.remove(link)

save_glb(EXP/'MagicCrystalObelisk_EyeRim_V4.glb')
lods=[export_lod(i) for i in range(4)]
rec={'revision':BATCH,'parent':str(source),'master':str(master),'export_directory':str(EXP),
     'geometry_changes':['06 / geode basalt and seating of upper crystal root','05 / left lateral attached spalls at eye height'],
     'height_cm':360,'parts':{o.name:sum(len(f.vertices)-2 for f in o.data.polygons) for o in meshes},
     'lod':lods,'authoring':bpy.app.version_string,'gameplay':False,'imported_into_ue':False}
(LOG/'model.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf8')
print('PRODUCTION COMPLETE',LOG/'model.json',flush=True)
