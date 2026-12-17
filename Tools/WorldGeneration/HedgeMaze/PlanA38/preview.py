import bpy,os,sys,math,random,json,time,shutil
from pathlib import Path
from math import sin,cos,tau,pi,sqrt,radians,atan2
import mathutils, bmesh
from mathutils import Vector as V,Matrix as M
from mathutils.geometry import tessellate_polygon
import numpy as np
here=Path(__file__).resolve().parent
project=here.parents[3]
lib=Path(os.environ.get("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=lib/'PlanA38'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA38')
rev=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA38')
for folder in (src,batch,rev):folder.mkdir(parents=True,exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(lib/'PlanA37/HM37_T6_ClosedHeader.blend'),load_ui=False)
scene=bpy.context.scene
for o in list(scene.objects):
    if o.name.startswith('SM_HM_A28_'):bpy.data.objects.remove(o,do_unlink=True)
leafcol=bpy.data.collections.new("07 | Windblown litter");scene.collection.children.link(leafcol)
seed=int(os.getenv('LEAF_SEED','381107'))
rng=random.Random(seed)
def pick(k):return next(m for m in bpy.data.materials if k in m.name)
russet=pick('dry leaves');bank=pick('compact leaves')
mats=[russet]
for i,col in enumerate([(.089,.031,.007,1),(.272,.124,.041,1),(.190,.079,.015,1),(.345,.183,.040,1)]):
    m=russet.copy();m.name='HM38 | leaf tone %s'%i
    for n in m.node_tree.nodes:
        if n.type=='MIX_RGB' and not n.inputs[2].is_linked:
            n.inputs[2].default_value=col
    mats.append(m)
with bpy.data.libraries.load(str(src/'HM38_Windrows.blend'),link=False) as (a,b):
    b.meshes=[n for n in a.meshes if n.startswith('SM_HM_A38_') and '_L' not in n]
models={}
single=[]
for me in b.meshes:
    models[me.name.split('38_')[1]]=me
    me.materials.clear()
    for mat in mats+[bank]:me.materials.append(mat)
    # Assign a tone to the whole folded blade, not separately to its triangles.
    bm=bmesh.new();bm.from_mesh(me);bm.verts.ensure_lookup_table()
    uv=bm.loops.layers.uv[1]
    seen=set()
    for v in bm.verts:
        if v in seen:continue
        seen.add(v);q=[v];group=[]
        while q:
            u=q.pop();group.append(u)
            for e in u.link_edges:
                w=e.other_vert(u)
                if w not in seen:seen.add(w);q.append(w)
        polys=set(f for p in group for f in p.link_faces)
        if not polys:continue
        bed=next(iter(polys)).loops[0][uv].uv.x>1.5
        idx=len(mats) if bed else rng.choice([0,0,0,1,1,2,3,3,4])
        for f in polys:f.material_index=idx
        if 'Crumb' in me.name and not bed and len(single)<24:
            one=bpy.data.meshes.new('HM38 | individual leaf')
            center=sum((u.co for u in group),V((0,0,0)))/len(group);center.z=min(u.co.z for u in group)
            fps=list(polys);one.from_pydata([p.co-center for p in group],[],[[group.index(t) for t in f.verts] for f in fps])
            layer=one.uv_layers.new(name='LeafUV')
            for t,f in zip(one.polygons,fps):
                for l,u in zip(t.loop_indices,f.loops):layer.data[l].uv=u[bm.loops.layers.uv[0]].uv
            one.materials.append(mats[idx]);one.update();single.append(one)
    bm.to_mesh(me);bm.free()
    me.uv_layers.active_index=0
def scatter(kind,p,a,scale,height=1.):
    x,y=p
    if max(abs(x),abs(y))>10.79 or math.hypot(x,y)<1.82:return
    if abs(y)<1.83 and abs(x)>8.15:return
    me=rng.choice(single) if kind=='One' else models[kind+rng.choice('ABCD')]
    obj=bpy.data.objects.new('T6 litter | '+kind,me)
    leafcol.objects.link(obj);obj.location=(x,y,.004+rng.random()*.002)
    obj.rotation_euler.z=a
    obj.scale=(scale*rng.uniform(.81,1.20),scale*rng.uniform(.89,1.14),height*scale)
def drift(start,angle,length,spread,n,swell=0.):
    # A thin, bending trail breaks into satellite clumps and isolated leaves.
    axis=V((cos(angle),sin(angle)));side=V((-axis.y,axis.x))
    phi=rng.uniform(0,tau)
    def field(t):
        curve=spread*(.67*sin(4.2*t+phi)-.49*sin(8.6*t-phi))
        return V(start)+axis*(t*length)+side*(curve+rng.gauss(0,spread*(.39+.67*t)))
    if swell:
        for j in range(rng.randint(2,4)):
            u=rng.uniform(0.,.24)
            scatter('Fan',field(u),angle+rng.uniform(-2.,2.),swell*rng.uniform(.58,.96))
    for j in range(n):
        t=rng.random()**1.51
        if rng.random()<.125*(1.-t):
            scatter('Crumb',field(t),rng.uniform(0,tau),rng.uniform(.56,1.13))
        else:scatter('One',field(t),angle+rng.uniform(-2.65,2.65),rng.uniform(.79,1.58)*(1.02-.25*t))
for k in range(4):
    a=k*pi/2;n=V((cos(a),sin(a)));tt=V((-n.y,n.x));phase=rng.random()*tau
    u=-10.45
    while u<10.63:
        strength=.53+.31*sin(1.22*u+phase)+.23*cos(2.71*u-phase)+rng.uniform(-.1,.1)
        p=n*(10.60-rng.uniform(-.055,.153))+tt*u
        if (k%2 or abs(u)>3.21) and strength>.115:
            size=rng.uniform(.69,1.08)
            scatter('Edge',p,a+pi+rng.uniform(-.207,.207),size,.76+.39*strength)
            if strength>.48:
                scatter('Pocket',p-n*rng.uniform(.07,.38)+tt*rng.uniform(-.42,.38),a+pi+rng.uniform(-1.,1.),rng.uniform(.51,.98))
            drift(p,a+pi+rng.choice([-1,1])*rng.uniform(.24,1.33),rng.uniform(.42,1.74),.245,rng.randint(11,34),.65)
        u+=rng.uniform(.70,1.68)
    for j in [-1,1]:
        corner=n*10.31+tt*10.27*j
        for _ in range(4):
            scatter('Pocket',corner+V((rng.uniform(-.32,.25),rng.uniform(-.34,.28))),rng.random()*tau,rng.uniform(.71,1.14))
        drift(corner,a+pi+.76*j,1.81,.26,40,.81)
for sign in [-1.,1.]:
    x=3.6734*sign;y=-2.0362*sign
    for j in range(6):
        t=j*tau/6.+rng.uniform(-.27,.27);axis=V((cos(t),sin(t)))
        p=V((x,y))+axis*.465
        if j in (0,2,5):scatter('Pocket',p,t+.16,rng.uniform(.52,.72),.88)
        drift(p,t,rng.uniform(.4,1.35),.215,rng.randint(10,27),.55)
    for s in [-1.,1.]:
        base=(sign*10.03,s*rng.uniform(2.56,3.47))
        drift(base,atan2(.28*s,-sign)+rng.uniform(-.38,.24),rng.uniform(1.15,2.85),rng.uniform(.21,.48),rng.randint(34,79),.79)
# No free-standing bank or squared stamp in open paving. Segregated, meandering eddies.
for x,y,t,run,spread in [(-6.6,2.47,-1.,2.65,.43),(-5.6,.18,-1.43,2.46,.29),(-8.2,-2.38,-.31,2.7,.42),
                        (-1.53,-5.83,.29,3.71,.44),(1.6,-5.18,.88,1.25,.23),(7.4,2.18,2.44,1.46,.30)]:
    drift((x,y),t,run,spread,rng.randint(52,114),.89)
for i in range(14):
    a=tau*rng.random()
    drift((cos(a)*1.99,sin(a)*1.99),a+rng.uniform(-1.27,1.27),rng.uniform(.31,.88),.19,12,.4)
cp=bpy.context.preferences.addons['cycles'].preferences
cp.compute_device_type='OPTIX';cp.get_devices()
for d in cp.devices:d.use=d.type=='OPTIX'
scene.cycles.device='GPU';scene.render.use_persistent_data=True
def cam(k):return next(o for o in scene.objects if o.type=='CAMERA' and o.name.startswith(k+'  |'))
def render(c,k,w,h,samples):
    scene.camera=c;scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.cycles.samples=samples;scene.render.filepath=str(rev/(k+'.png'))
    bpy.ops.render.render(write_still=True)
print('HM38 litter',len(leafcol.objects),len(single),list(models),flush=True)
bpy.context.preferences.filepaths.save_version=0
scene.camera=cam('D')
bpy.ops.wm.save_as_mainfile(filepath=str(src/'HM38_T6_Garden.blend'),compress=True)
render(cam('F'),'01_Plan',1536,1536,22)
render(cam('D'),'02_Court',2240,1344,36)
render(cam('H'),'03_Portal',1664,1536,29)
c=cam('D').copy();c.data=c.data.copy()
scene.collection.objects.link(c)
c.location=(-6.57,.54,3.58);c.rotation_euler=(V((-5.18,1.87,.13))-c.location).to_track_quat('-Z','Y').to_euler()
c.data.lens=32
render(c,'04_Drift',1664,1120,28)
