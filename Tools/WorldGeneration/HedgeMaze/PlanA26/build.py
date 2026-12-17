"""Banked leaf litter in centimetres. Profiles and sockets are stable at all four LODs."""
import bpy,json,math,os,random
from math import sin,cos,tau
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/"PlanA26"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26")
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
# Derive UV axes from a real blade, including an asymmetrical base and tip.
# A tightly inset atlas island supplies colour and normal detail. Silhouettes never sample opacity.
profiles=[]
for shape in leaves:
    cx,cy=shape['center']
    rays=[(math.hypot(x-cx,y-cy),math.atan2(y-cy,x-cx)) for x,y in shape['border']]
    i=max(range(32),key=lambda k:rays[k][0]+rays[(k+16)%32][0])
    if rays[i][0]<rays[(i+16)%32][0]:i=(i+16)%32
    a=rays[i][1]
    axial=[rays[(i+16)%32][0],rays[i][0]]
    side_r=[rays[(i+8)%32][0],rays[(i+24)%32][0]]
    # Keep the entire UV polygon inside the source island, even on the small mips.
    def uv_at(t,v):
        dx=t*axial[int(t>0)]*.89;dy=v*side_r[int(v>0)]*.65
        theta=(a+math.atan2(-dy,dx))%tau*32./tau
        sector=int(theta)%32
        inside=.96*min(rays[sector][0],rays[(sector+1)%32][0])
        shrink=min(1.,inside/max(.1,math.hypot(dx,dy)))
        return ((cx+shrink*(dx*cos(a)+dy*sin(a)))/width,(cy+shrink*(dx*sin(a)-dy*cos(a)))/height)
    # Stable rib stations are shared by all levels; coarse meshes collapse detail inside a leaf.
    table={}
    for t in (-1.,-.73,-.42,-.24,0.,.19,.42,.72,1.):
        w=0. if abs(t)>.999 else (1.-abs(t)**1.56)**.78*(1.-.14*t)
        for side in (-1,0,1):
            table[(t,side)]=(w,uv_at(t,w*side))
    profiles.append(table)

def ease(x):
    v=min(1.,max(0.,x));return v*v*(3.-2.*v)
def clump(kind,variant,seed,lod,at=(0.,0.),yaw=0.,s=1.):
    # Local X runs away from the wall, Y follows it. The high lobe is banked against the wall.
    r=random.Random(seed)
    length,depth=spec["blade_patch_cm"][kind]
    peak=spec['pile_height_cm'][kind][variant]
    deep=kind in ("edge","pocket")
    phi=r.uniform(0,tau)
    tilt=r.uniform(-.22,.22)
    freq=2. if kind=='edge' else 1.
    ca,sa=cos(yaw),sin(yaw)
    def width_at(y):
        t=y/length
        return depth*(.656+.103*cos(5.9*freq*t+phi)+.105*sin(13.1*freq*t-phi)+tilt*t)*ease((.512-abs(t))/.187)
    def height(x,y):
        t=y/length
        cap=width_at(y)
        ridge=3.8+2.1*sin(t*19.+phi)
        if x>cap or cap<.08:return 0.
        # A continuous sloping face, two or three local crests, and thin tails at both ends.
        run=1.-ease((x-ridge)/max(1.,cap-ridge))
        taper=ease((.496-abs(t))/.222)
        outer=ease((x+8.)/10.)
        swelling=.76+.165*cos(t*10.8*freq+phi)+.072*sin(t*20.9*freq+phi)+.048*cos(x*.32+y*.17+phi)
        return peak*run*taper*outer*swelling
    strata=[]
    def put(x,y,role,L):
        # One immutable location and colour per leaf, independent of the requested LOD.
        angle=tilt+.26*sin(y*.126+phi)+r.uniform(-1.1,1.1)
        if r.random()<.44:angle=r.random()*tau
        if r.random()<.5:angle+=math.pi
        if role=='core':angle+=1.32
        hue=r.random()
        if role=='core':hue*=.55
        span=r.uniform(.46,.723);curl=r.uniform(.063,.153)
        if role=='rim':curl*=1.36
        strata.append((x,y,role,L,angle,span,curl,r.randrange(len(profiles)),hue,r.uniform(.14,.94),
                      r.uniform(-.54,.54),r.uniform(-.04,.04),r.random()))
    if deep:
        # Pack the visible skin and stagger a second layer under it. No solid slab and no
        # transparent scan patch. Clip the buried leaves to the dense zone to save work.
        for level in range(2):
            pitch=5.45 if level==0 else 6.28
            rows=math.ceil(.91*length/pitch)
            for j in range(rows):
                y=length*.91*((j+.5)/rows-.5)
                x0=(-2.35 if level else -.35)+((j+level)%2)*2.48
                for i in range(int(depth/pitch)+1):
                    ax=x0+i*pitch+r.uniform(-1.68,1.68)
                    ay=y+r.uniform(-1.96,1.96)
                    edge=width_at(ay)
                    if ax>edge+1. or (level and (ax>edge*.87 or height(ax,ay)<1.5)):continue
                    if not level and ax>edge*.81 and r.random()<.26:continue
                    role="core" if level else "rim" if ax>edge*.68 or abs(ay)>length*.37 else "face"
                    put(ax,ay,role,r.triangular(9.1,15.1,12.1))
        # Curled and tipped leaves collect along the crest. At ground level isolated tips
        # loosen the outer edge, leaving small wedges of pavement between deposits.
        n=int(length*.24)
        for j in range(n):
            ay=r.uniform(-.41,.41)*length
            ax=r.uniform(.5,9.) if j%3 else width_at(ay)*r.uniform(.94,1.24)
            put(min(ax,.83*depth),ay,'rim',r.triangular(8.6,14.6,11.8))
        # Face the exposed underside near the contact line with dark overlapping leaves.
        for j in range(int(.125*length)):
            ay=r.uniform(-.38,.38)*length
            put(r.uniform(-3.,.5),ay,'core',r.uniform(10.4,14.2))
    else:
        n=([12,15,11,13] if kind=="fan" else [3,3,4,3])[variant]*spec["layer_multiplier"]
        for j in range(n):
            yy=max(-.435,min(.435,r.gauss(0,.225)))*length
            xx=max(-.09,min(.73,r.triangular(-.1,.81,.09)+.1*cos(phi+yy*.18)))*depth
            put(xx,yy,"rim" if j%3==0 else "loose",r.triangular(7.4,13.9,10.8)*(.76 if kind=="crumb" else 1.))
    for x,y,role,L,angle,ratio,curl,idx,hue,age,twist,bias,chance in strata:
        hidden=role=='core'
        # Remove buried overlap before changing any visible leaf count. Keep each
        # exposed blade, midrib and pointed outline through the ordinary viewing range.
        if hidden and (lod>=2 or (lod==1 and chance<.48)):continue
        if lod==3 and role=='face' and chance<.31:continue
        if lod==3 and role=='loose' and chance<.25:continue
        low=lod>=2 or hidden
        ribs=((-0.73,-.42,0.,.42,.72) if lod==0 and not hidden else
              (-.42,0.,.42) if not low else (-.42,.42))
        if not hidden and lod==2:ribs=(-.42,0.,.42)
        # Keep coarse projected area stable when the tiny edge scallops collapse.
        half=L*.5*(1.045 if low else 1.)
        cx,sy=cos(angle),sin(angle)
        baseH=height(x,y)
        ao=.36 if hidden else .72 if role=="face" else .88
        contact=(.035+.10*chance) if hidden else (.105+.34*chance if deep else .09+.15*chance)
        roll=(1. if not hidden else .54)*curl
        vs=[];fs=[]
        def station(t,side):
            w,texel=profiles[idx][(t,side)]
            u=t*half
            v=half*(w*side*ratio*(1. if not low else 1.115)*(1.+twist*.19*side)+bias*(1.-t*t))
            if lod==0 and side:v*=1.+.065*math.sin(t*16.+phi+idx+side)
            px=x+cx*u-sy*v;py=y+sy*u+cx*v
            # Do not let the broadened mesh exceed the generator's conservative footprint.
            bound={"edge":101.5,"pocket":65.5,"fan":57.5,"crumb":18.5}[kind]
            d=math.hypot(px,py)
            if d>bound:px*=bound/d;py*=bound/d
            shell=height(px,py)
            if hidden:shell=max(0.,shell*.79-.34)
            # Leaves drape over the supporting bank; asymmetrical tip roll and midrib fold.
            up=(.42*t*t+.35*max(t,0.)**3+abs(side)*w*(.49+.16*twist*t))
            if low:up*=.75
            z=contact+shell+up*L*roll*(1.+twist*side*.53)
            if not deep:z=contact+.45*shell+up*L*roll
            shade=ao+(.114 if side else -.064)+.051*t+.042*chance
            vs.append((at[0]+s*(ca*px-sa*py),at[1]+s*(sa*px+ca*py),z,texel,
                       (min(1.,baseH/17.),age),(hue,max(.13,min(1.,shade)))))
            return len(vs)-1
        root=station(-1.,0);prev=None
        for t in ribs:
            row=[station(t,side) for side in ((-1,1) if low else (-1,0,1))]
            if prev is None:
                for i in range(len(row)-1):fs.append((root,row[i],row[i+1]))
            else:
                for i in range(len(row)-1):
                    fs.extend([(prev[i],row[i],row[i+1]),(prev[i],row[i+1],prev[i+1])])
            prev=row
        tip=station(1.,0)
        for i in range(len(prev)-1):fs.append((prev[i],tip,prev[i+1]))
        add(vs,fs)
def export(name,tier):
    actual=name+("_L"+str(tier) if tier else "")
    me=bpy.data.meshes.new(actual)
    me.from_pydata(pos,[],faces)
    me.polygons.foreach_set("use_smooth",[True]*len(faces))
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
    item=dict(name="SM_HM_A26_"+name,lods=[],tris=[])
    for tier in range(4):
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

# Local bounds let the renderer reject closed bays and keep close piles at full quality.
bins={}
for p in placements:
    x,y=p["at"]
    section=(int((x+1520)//840),int(y>=0))
    bins.setdefault(section,[]).append(p)
for group,points in sorted(bins.items()):
    def scatter(tier):
        for p in points:clump(lod=tier,**p)
    label="Entry%02d%s"%(group[0],"L" if not group[1] else "R")
    make(label,label,scatter)
    manifest[label]["patches"]=len(points)
    print("HM26",label,len(points),manifest[label]["tris"],flush=True)
(out/"kit.json").write_text(json.dumps(manifest,indent=1))
(out/"approach.json").write_text(json.dumps(placements,indent=1))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Autumn26.blend"))
print("HM26",len(placements),"entry patches in",len(bins),"sections",manifest["leaf_edge0"],flush=True)
