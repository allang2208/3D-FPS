"""Blender 5.1, centimetres in UE frame. World-up leaves, a low scan bed, and stable hand-grouped LODs."""
import bpy,json,math,os,random
from math import sin,cos,tau
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/"PlanA25"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA25")
fbx=out/"Meshes"
fbx.mkdir(exist_ok=True)
atlas=json.loads((base/"PlanA23/palette.json").read_text())
width,height=atlas["size"]
leaves=atlas["leaves"]
spec=json.loads((Path(__file__).parent/"recipe.json").read_text())
manifest={}
def surface(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    vs=[];polys=[]
    for obj in bpy.context.scene.objects:
        if obj.type!="MESH":continue
        start=len(vs)
        vs.extend(obj.matrix_world@v.co for v in obj.data.vertices)
        polys.extend([start+j for j in p.vertices] for p in obj.data.polygons)
    return BVHTree.FromPolygons(vs,polys)
ground=surface(base/"MeshesV18/SM_HM_CampTerrain_Trimmed.fbx")
road=surface(base/"MeshesV6/SM_HM_V6_FlagstonePaving.fbx")
bpy.ops.wm.read_factory_settings(use_empty=True)
def support(x,y):
    z=[]
    for s in (road,ground):
        p=s.ray_cast(Vector((x*.01,-y*.01,3)),Vector((0,0,-1)),8.)[0]
        if p is not None:z.append(p.z*100)
    return max(z) if z else None
def start():
    global pos,uv,tag,tint,faces
    pos=[];uv=[];tag=[];tint=[];faces=[]
def add(vs,fs):
    origin=len(pos)
    heights=[]
    for x,y,z,st,attr,pigment in vs:
        floor=support(x,y) if entry else 0.
        if floor is None:return
        heights.append(floor)
    if max(heights)-min(heights)> (3.4 if len(vs)<20 else 6.5):return
    for floor,(x,y,z,st,attr,pigment) in zip(heights,vs):
        pos.append((x*.01,-y*.01,(floor+z)*.01))
        uv.append((st[0],1.-st[1]));tag.append((attr[0],1.-attr[1]));tint.append((pigment[0],1.-pigment[1]))
    faces.extend(tuple(origin+i for i in reversed(f)) for f in fs)
def leaf(x,y,a,L,layer,leaf_id,age,palette,bend,lod):
    iso=leaves[leaf_id];cx,cy=iso["center"]
    scale=L/iso["span"]
    n=(12,9,6)[lod]
    vs=[];fs=[]
    def spot(px,py,center=False):
        u=(px-cx)*scale;v=(cy-py)*scale
        # Dry leaves rest on their spine. Their edges curl asymmetrically toward the tip.
        rise=(.08+abs(u)/L)**1.45*1.6*L*bend + (v/L)**2*.14*L
        lift=.125+layer+(.015 if center else rise)+.03*age
        vs.append((x+cos(a)*u-sin(a)*v,y+sin(a)*u+cos(a)*v,lift,(px/width,py/height),
                   (.18,age),(palette,(.59 if center else .86)+min(.13,.075*layer))))
    spot(cx,cy,True)
    for i in range(n):spot(*iso['border'][round(32*i/n)%32])
    for j in range(n):fs.append((0,1+j,1+(j+1)%n))
    add(vs,fs)
def carpet(x,y,a,rx,ry,scan,seed,lod,z):
    # Match the density of the four Quixel scans to a broken deposit instead of a square stamp.
    r=random.Random(seed)
    tex_w=(181,154,177,277)[scan]
    cu=.5+r.uniform(-.23,.23);cv=.5+r.uniform(-.19,.19)
    dx,dy=scan%2,scan//2
    rot=r.uniform(-1.1,1.1)
    n=(18,12,9)[lod]
    vs=[];fs=[]
    def spot(u,v,fade):
        s=cu+(cos(rot)*u-sin(rot)*v)/tex_w
        t=cv+(-sin(rot)*u-cos(rot)*v)/tex_w
        # Keep scan filtering inside its original padded tile.
        st=((dx+max(.026,min(.974,s)))*.5,(dy+max(.026,min(.974,t)))*.5)
        vs.append((x+cos(a)*u-sin(a)*v,y+sin(a)*u+cos(a)*v,z+.045*fade,st,(1.18+scan,fade),(.32,.86)))
    spot(0,0,1.)
    for j in range(n):
        t=tau*j/n
        jitter=.89+.09*sin(t*3+seed)+.05*cos(5*t)
        spot(rx*jitter*cos(t),ry*jitter*sin(t),.0)
    for j in range(n):fs.append((0,j+1,1+(j+1)%n))
    add(vs,fs)
def clump(kind,variant,seed,lod,at=(0.,0.),yaw=0.,s=1.):
    # X crosses the rim. Y follows the contour. Only front faces of the bed touch paving.
    r=random.Random(seed)
    X,Y=at
    def coord(x,y):return X+s*(cos(yaw)*x-sin(yaw)*y),Y+s*(sin(yaw)*x+cos(yaw)*y)
    # Long axis follows the obstacle. Negative X is mostly hidden by its body.
    # Author the fan on the accessible side instead of scaling up the individual blades.
    length,depth=spec["blade_patch_cm"][kind]
    if kind=="edge":
        centres=[-.31,-.098,.107,.31];count=[47,34,56,41][variant]
    elif kind=="pocket":
        centres=[-.246,.015,.247];count=[32,40,23,35][variant]
    elif kind=="fan":
        centres=[-.16,.18];count=[5,8,4,7][variant]
    else:
        centres=[0.];count=[3,1,4,2][variant]
    thick=kind in ("edge","pocket")
    seeds=[]
    for k,f in enumerate(centres):
        swell=1. if (variant+k)%3==0 else .44
        cx=depth*(.06+.18*swell+r.uniform(-.03,.035))
        cy=length*(f+r.uniform(-.023,.023))
        seeds.append((cx,cy))
        if thick or (kind=="fan" and k==0):
            i=([1,2,1,0] if kind=="pocket" else [2,0,1,1] if thick else [0,3,2,0])[(variant+k)%4]
            rx=depth*(.44+.125*swell)
            ry=length*(.205 if kind=="edge" else .315)
            carpet(*coord(cx,cy),yaw+r.uniform(-.15,.15),rx*s,ry*s,i,seed+k*38,lod,.075+.05*k+.001*(seed%29))
    count*=spec["layer_multiplier"]
    accepted=[]
    for j in range(count):
        cx,cy=r.choice(seeds)
        # Keep a tight contact seam. Carry a smaller share of the leaves downwind.
        outer=(j%5 in (0,3))
        x=(cx+depth*r.uniform(.08,.49)) if outer else (cx*.5+r.gauss(0,depth*.122))
        y=cy+r.gauss(0,length*(.111 if kind=="edge" else .154))
        x=max(-depth*.135,min(depth*.77,x))
        y=max(-length*.453,min(length*.453,y))
        form=r.randrange(len(leaves))
        L=r.triangular(4.0,13.8,8.8) * (.77 if kind=="crumb" else 1.)
        heading=yaw+(r.uniform(-1.28,1.28) if r.random()<.54 else r.random()*tau)
        hue=r.random()
        age=r.uniform(.22,.92)
        bend=r.uniform(.09,.205)
        near=sum(1 for qx,qy in accepted if (x-qx)**2+(y-qy)**2<48)
        accepted.append((x,y))
        if lod:
            stride=((3,9) if kind in ('pocket','edge') else (2,4))[lod-1]
            if j%stride:continue
        # The thick crown is adjacent to the obstacle. Outer blades lie nearly flat.
        core=max(0.,1.-abs(x-2.)/(depth*.59))
        layer=.06+(.16+min(12,near)*(.104+.133*core) if thick else .056*min(5,near))+.035*(j%3)
        age=min(.96,age+.24*(1.-min(1.,layer/1.65)))
        leaf(*coord(x,y),heading,L*s,layer,form,age,hue,bend,lod)
def export(name,tier):
    actual=name+("_L"+str(tier) if tier else "")
    me=bpy.data.meshes.new(actual)
    me.from_pydata(pos,[],faces)
    for layer,data in (("LeafUV",uv),("Layer",tag),("Pigment",tint)):
        channel=me.uv_layers.new(name=layer)
        for loop in me.loops:channel.data[loop.index].uv=data[loop.vertex_index]
    me.uv_layers.active_index=0
    me.uv_layers[0].active_render=True
    me.materials.append(bpy.data.materials.get("Autumn") or bpy.data.materials.new("Autumn"))
    obj=bpy.data.objects.new(actual,me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    dest=fbx/(actual+".fbx")
    bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={"MESH"},mesh_smooth_type="FACE",
        use_tspace=True,add_leaf_bones=False,bake_anim=False,axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_ALL")
    if tier:
        bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(me)
    return dest.name

def make(key,name,draw):
    item=dict(name="SM_HM_A25_"+name,lods=[],tris=[])
    for tier in range(3):
        start();draw(tier)
        item["lods"].append(export(item['name'],tier))
        item["tris"].append(len(faces))
    manifest[key]=item
entry=False
for kind in ('edge','pocket','fan','crumb'):
    for i in range(4):
        seed=spec['seed_salt']+('edge','pocket','fan','crumb').index(kind)*10000+i*767
        make('leaf_'+kind+str(i),kind.capitalize()+chr(65+i),lambda tier:clump(kind,i,seed,tier))
# Permanent camp and approach. Use the measured local offsets. The live maze uses the same axes.
entry=True
anchors=json.loads((batch.parent/"20261215-PlanA24/static_input.json").read_text())
forms={"GothicStoneBench":"StoneBench","StoneUrnPedestal":"StoneUrn","GothicCloisterFont":"CloisterFont",
       "StoneObeliskMarker":"StoneObelisk","GothicWeatheredStele":"WeatheredStele","RuneWallMonument":"RuneMonument",
       "A22_GatePillar":"GatePillar","A22_Pilaster":"Pilaster960"}
placements=[]
r=random.Random(spec['seed_salt']+640)
def place(kind,x,y,a,sc=1.):
    size=r.uniform(*spec["scale"])*sc
    radius=dict(edge=102,pocket=66,fan=58,crumb=19)[kind]*size
    if any((x-g)**2+y*y<(spec["approach_clear_cm"]+radius)**2 for g in (1280,2180,3980,4660)):return
    if x>0 and abs(y)<90+radius:return
    if support(x,y) is None:return
    if any((x-p["at"][0])**2+(y-p["at"][1])**2<(13 if kind=="crumb" else 23)**2 for p in placements):return
    placements.append(dict(kind=kind,variant=r.randrange(4),seed=r.randrange(1000000),at=(x,y),yaw=a+r.uniform(-.047,.047) if kind=="edge" else a+r.uniform(-.12,.12),s=size))
def basis(q):
    x,y,_=q['p'];a=math.radians(q['angles'][1])
    return x,y,a,*q["scale"][:2]
for q in anchors:
    label=q['label']
    key=next((v for k,v in forms.items() if q['name'].endswith(k)),None)
    if key is None or key=="Pilaster960":continue
    shape=spec["shapes"]["HISM_"+key]
    x,y,a,sx,sy=basis(q)
    for dx,dy,hx,hy in shape['feet']:
        xx=x+dx*sx*cos(a)-dy*sy*sin(a)
        yy=y+dx*sx*sin(a)+dy*sy*cos(a)
        n=8 if shape.get('round') else 4
        def weight(j):
            b=a+tau*j/n
            return cos(b)*spec['wind_xy'][0]+sin(b)*spec['wind_xy'][1]+r.uniform(-.53,.53)
        sides=sorted(range(n),key=weight,reverse=True)
        for rank,j in enumerate(sides):
            hero=key in ("StoneBench","StoneUrn","CloisterFont")
            chance=shape["fill"]*(.53 if n==8 else .78)
            if hero and rank==2:chance=max(chance,spec["return_chance"])
            if rank and not (hero and rank==1) and r.random()>chance:continue
            b=tau*j/n
            d=(hx*sx if n==8 else abs(cos(b))*hx*sx+abs(sin(b))*hy*sy)+r.uniform(3.0,5.5)
            t=r.uniform(-.55,.55)*(abs(cos(b))*hy*sy+abs(sin(b))*hx*sx) if n==4 else 0
            b+=a
            def drift(k,h,side,size=1.):
                place(k,xx+h*cos(b)-side*sin(b),yy+h*sin(b)+side*cos(b),b,size)
            drift('pocket' if not rank or (rank==1 and hero) else 'fan',d,t,.96)
            if rank==0 or r.random()<spec["sparse_chance"]:
                drift("fan" if hero and rank==0 else "crumb",d+spec["spill_cm"]+r.uniform(3,15),t+r.uniform(-29,29),.88)
            if rank==0 and hero and n==4:
                drift("fan",d+4,(-1 if t>0 else 1)*spec["corner_return_cm"],.88)
for q in anchors:
    if q['label'].startswith("HM_T1_Pilaster_Corner_"):
        x,y=q['p'][:2]
        x+=math.copysign(45.,3080-x);y-=math.copysign(65.,y)
        place('pocket',x,y,math.atan2(-y,3080-x),1.08)
    label=q["label"];x,y,a,sx,sy=basis(q)
    if label.startswith('HM_T1_Curb_'):
        offset=19.
        if 'Axis' in label:a=-math.copysign(tau/4,y)
        elif "Vista" in label:a=0 if x<3080 else tau/2
        else:a=tau/2 if x<3080 else 0.
    elif label.startswith(('HM_CorridorPlinth_','HM_T1_Plinth_','HM_CampWall_')):
        a+=tau/2
        offset=94. if 'CampWall' in label else 34.
    else:continue
    extent=min(355.,q["hi"][1]*sy)
    count=max(1,round(extent/79))
    runs=0
    for i in range(count):
        t=extent*((2*i+1)/count-1)+r.uniform(-13,13)
        def row(k,d,t,s=1.):
            place(k,x+d*cos(a)-t*sin(a),y+d*sin(a)+t*cos(a),a,s)
        curb=label.startswith('HM_T1_Curb_')
        if r.random()<spec['edge_chance' if curb else 'wall_chance'] or (curb and not runs and i==count-1):
            row("edge",offset+r.uniform(-1.5,2.2),t)
            runs+=1
            if i%2==0 and r.random()<spec["edge_spill_chance"]:
                row("fan",offset+spec["spill_cm"],t+r.uniform(-34.,34.))
        elif r.random()<.68:row('fan',offset,t,.84)
        if i in (0,count-1) and r.random()<spec["corner_chance"]:
            row('pocket',offset,(extent-20)*(-1 if not i else 1))
        if r.random()<spec["sparse_chance"]:row("crumb",offset+spec["spill_cm"]+r.uniform(8,29),t+r.uniform(-39,39))
def scatter(tier):
    for p in placements:clump(lod=tier,**p)
make("entry","Entry",scatter)
(out/"kit.json").write_text(json.dumps(manifest,indent=1))
(out/"approach.json").write_text(json.dumps(placements,indent=1))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Autumn25.blend"))
print("A25",len(placements),"approach patches",manifest['entry'],flush=True)
