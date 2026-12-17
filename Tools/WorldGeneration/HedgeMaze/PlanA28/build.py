"""Banked leaf litter in centimetres. Profiles and sockets are stable at all four LODs."""
import bpy,json,math,os,random
from math import sin,cos,tau
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/"PlanA28"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA28")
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
    if len(vs)<20 and max(heights)-min(heights)>4.:return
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
        theta=(math.pi*.5-a-math.atan2(-dy,dx))%tau*32./tau
        sector=int(theta)%32
        frac=theta-sector
        left,right=rays[sector][0],rays[(sector+1)%32][0]
        inside=.953*left*right*math.sin(tau/32.)/max(.001,right*math.sin((1.-frac)*tau/32.)+left*math.sin(frac*tau/32.))
        shrink=min(1.,inside/max(.1,math.hypot(dx,dy)))
        return ((cx+shrink*(dx*cos(a)+dy*sin(a)))/width,(cy+shrink*(dx*sin(a)-dy*cos(a)))/height)
    # Nest the mid-distance outline inside the close one. Use blade-specific proportions
    # and interpolate the lengths of adjacent atlas rays instead of pulling UVs into a notch.
    table={}
    asym=max(-.10,min(.10,(side_r[1]-side_r[0])/max(1.,sum(side_r))*.34))
    shape_id=len(profiles)
    exponent=(1.72,1.93,1.81,2.07)[shape_id%4]
    shoulder=(.18,.11,.22,.07,.15)[shape_id%5]
    for t in (-1.,-.93,-.79,-.57,-.29,0.,.29,.57,.79,.93,1.):
        w=0. if abs(t)>.999 else (1.-abs(t)**exponent)**(.71+.049*t)*(1.-shoulder*t)
        for side in (-1,0,1):
            edge=w*(1.+asym*side*(1.-t*t))
            table[(t,side)]=(edge,uv_at(t,edge*side))
    profiles.append(table)

def ease(x):
    v=min(1.,max(0.,x));return v*v*(3.-2.*v)
def clump(kind,variant,seed,lod,at=(0.,0.),yaw=0.,s=1.,height_scale=1.):
    # Local X runs away from the wall, Y follows it. The high lobe is banked against the wall.
    r=random.Random(seed)
    length,depth=spec["blade_patch_cm"][kind]
    peak=spec['pile_height_cm'][kind][variant]*height_scale
    deep=kind in ("edge","pocket")
    phi=r.uniform(0,tau)
    tilt=r.uniform(-.22,.22)
    freq=2. if kind=='edge' else 1.
    ca,sa=cos(yaw),sin(yaw)
    # A compact bed carries the weight. Curve each course towards the wind, sink the
    # hem under the cobbles and sample these exact triangles to seat the exposed blades.
    # Dense pieces share a section with the leaves. UV1.x above 1.5 selects the baked bed.
    def width_at(y):
        t=y/length
        return depth*(.689+.11*cos(6.7*freq*t+phi)+.075*sin(14.2*freq*t-phi)+tilt*t)*ease((.515-abs(t))/.165)
    # A heel wraps around an isolated plinth. A low stone curb already closes the back of the bank.
    flank=20.5 if kind=="pocket" else 9.5
    def body_z(x,y,cap):
        t=y/length
        ridge=5.+1.75*sin(t*17.+phi)
        wave=.742+.159*cos(9.4*freq*t+phi)+.083*sin(t*17.9*freq-phi)+.032*cos(x*.245+y*.22+phi)
        run=1.-ease((x-ridge)/max(1.,cap-ridge))
        return peak*run*ease((.481-abs(t))/.23)*ease((x+flank)/(flank+ridge))*wave
    bank=[]
    rows=([25,23,18,15] if kind=="edge" else [16,15,12,10])[lod]
    half_y=.47*length
    if deep:
        cuts=([-1.,-.62,-.22,.086,.21,.4,.59,.77,.93] if lod<2 else
              [-1.,-.48,.12,.35,.62,.93] if lod==2 else [-1.,-.17,.2,.55,.93])
        cols=len(cuts)
        vs=[];fs=[]
        off1,off2=(seed%331)/331.,(seed%673)/673.
        for j in range(rows+1):
            y=(2.*j/rows-1.)*half_y
            cap=width_at(y)
            width_here=max(4.,cap)
            line=[]
            for i,f in enumerate(cuts):
                x=f*width_here if f>=0 else f*flank
                h=body_z(x,y,cap*.93)
                foot=(j in (0,rows) or i in (0,cols-1))
                z=-(.55 if entry else .18) if foot else h-.11
                line.append((x,z))
                X=at[0]+s*(ca*x-sa*y);Y=at[1]+s*(sa*x+ca*y)
                st=(off1+(x+.2*h)*s/144.,off2+y*s/144.)
                vs.append((X,Y,z,st,(2.+h/21.,float(foot)),(2.+(seed%119)*.008,.72)))
                if j and i:
                    p=j*cols+i
                    fs.extend([(p-cols-1,p-cols,p),(p-cols-1,p,p-1)])
            bank.append(line)
        add(vs,fs)
    def height(x,y):
        if not deep:return 0.
        if abs(y)>=half_y:return 0.
        v=(y/half_y+1.)*rows*.5
        j=min(int(v),rows-1);v-=j
        lo,hi=bank[j],bank[j+1]
        # Intersect a horizontal scanline with the same diagonal used by the mesh.
        left=lo[0][0]
        for i in range(1,cols):
            right=lo[i][0]*(1.-v)+hi[i][0]*v
            if left<=x<=right:
                mid=lo[i-1][0]*(1.-v)+hi[i][0]*v
                mz=lo[i-1][1]*(1.-v)+hi[i][1]*v
                if x<mid:
                    lz=lo[i-1][1]*(1.-v)+hi[i-1][1]*v
                    return max(0.,lz+(mz-lz)*(x-left)/max(.00001,mid-left))
                rz=lo[i][1]*(1.-v)+hi[i][1]*v
                return max(0.,mz+(rz-mz)*(x-mid)/max(.00001,right-mid))
            left=right
        return 0.
    strata=[]
    def put(x,y,role,L):
        # One immutable location and colour per leaf, independent of the requested LOD.
        angle=tilt+.26*sin(y*.126+phi)+r.uniform(-1.1,1.1)
        if r.random()<.44:angle=r.random()*tau
        if r.random()<.5:angle+=math.pi
        # Nearby leaves share the moisture of one pocket of litter.
        neighbourhood=.50+.18*sin(.055*y+phi)+.10*cos(.071*x+.018*y+phi)
        hue=.74*r.random()+.26*neighbourhood
        span=r.uniform(.43,.704);curl=r.uniform(.086,.184)
        if role=='crown':curl*=1.43
        elif role=='rim':curl*=1.12
        strata.append((x,y,role,L,angle,span,curl,r.randrange(len(profiles)),hue,r.uniform(.14,.94),
                      r.uniform(-.54,.54),r.uniform(-.04,.04),r.random()))
    if deep:
        # No buried leaf mesh. Use a loose stratum with exposed patches of dark folded litter.
        pitch=spec['skin_spacing_cm'][kind]
        strips=math.ceil(.9*length/pitch)
        for j in range(strips):
            y=length*.91*((j+.5)/strips-.5)
            x0=(-11.4 if kind=="pocket" else -1.25)+(j%2)*3.15
            for i in range(int(depth/pitch)+1):
                ax=x0+i*pitch+r.uniform(-2.55,2.55)
                ay=y+r.uniform(-2.58,2.58)
                edge=width_at(ay)
                if ax>edge+2.5:continue
                role="rim" if ax>edge*.67 or abs(ay)>length*.38 else "crown" if ax<9.5 else "face"
                if role=="face" and r.random()<.115:continue
                put(ax,ay,role,r.triangular(8.4,14.6,11.35))
        # Outliers on the crests and a broken, irregular toe including two lateral spills.
        n=int(length*.258)
        for j in range(n):
            ay=r.uniform(-.428,.428)*length
            if j%3==1:
                put(r.uniform(.3,9.),ay,'crown',r.triangular(9.6,15.6,12.7))
            else:
                put(min(depth*.84,width_at(ay)*r.uniform(.89,1.24)),ay,'rim',r.triangular(7.9,14.2,11.3))
    else:
        n=([11,15,11,13] if kind=="fan" else [3,3,4,3])[variant]*spec["layer_multiplier"]
        for j in range(n):
            yy=max(-.435,min(.435,r.gauss(0,.225)))*length
            xx=max(-.09,min(.73,r.triangular(-.1,.81,.09)+.1*cos(phi+yy*.18)))*depth
            put(xx,yy,"rim" if j%3==0 else "loose",r.triangular(7.4,13.9,10.8)*(.76 if kind=="crumb" else 1.))
    for x,y,role,L,angle,ratio,curl,idx,hue,age,twist,bias,chance in strata:
        # All visible crests and outer blades survive every level. Only small face
        # overlaps may be omitted past the two closer levels.
        if lod==3 and role=='face' and chance<.37:continue
        if lod==3 and role=='loose' and chance<.25:continue
        low=lod>=2
        if lod==0 and role!="face":
            ribs=(-.93,-.79,-.57,-.29,0.,.29,.57,.79,.93)
            main_ribs=(.79,.29,0.)
        elif lod==0:
            ribs=(-.79,-.57,-.29,0.,.29,.57,.79)
            main_ribs=(.57,0.)
        elif lod==1:
            ribs=(-.79,-.57,0.,.57,.79)
            main_ribs=(.57,0.)
        else:ribs=(-.57,0.,.57) if lod==2 else (-.57,.57)
        # Keep coarse projected area stable when the tiny edge scallops collapse.
        half=L*.5*(1.045 if low else 1.)
        cx,sy=cos(angle),sin(angle)
        baseH=height(x,y)
        gx=(height(x+2.6,y)-height(x-2.6,y))/5.2
        gy=(height(x,y+2.6)-height(x,y-2.6))/5.2
        ao=.723 if role=="face" else .86 if role=="crown" else .80
        contact=.098+.18*chance
        roll=curl
        vs=[];fs=[]
        def station(t,side):
            w,texel=profiles[idx][(t,side)]
            u=t*half
            v=half*(w*side*ratio*(1. if not low else 1.115)*(1.+twist*.19*side)+bias*(1.-t*t))
            if side:
                # Preserve soft margins and mild scalloping without angular sawteeth.
                v*=1.+.038*sin(t*7.+phi+idx+side)+.016*cos(t*13.1+idx+1.9*side)
                u+=half*.038*twist*(1.-t*t)*side
            px=x+cx*u-sy*v;py=y+sy*u+cx*v
            # Do not let the broadened mesh exceed the generator's conservative footprint.
            bound={"edge":101.5,"pocket":65.5,"fan":57.5,"crumb":18.5}[kind]
            d=math.hypot(px,py)
            if d>bound:px*=bound/d;py*=bound/d
            # Retain a single support tangent beneath each midrib instead of stretching
            # a whole leaf across an abrupt change of slope. Clamp the lower edge to its bed.
            bed=height(px,py)
            plane=baseH+gx*(px-x)+gy*(py-y)
            shell=max(bed-.11,min(bed+1.12,plane)) if deep else 0.
            up=.53*t*t+.43*max(t,0.)**3+abs(side)*w*(.51+.16*twist*t)
            skew=twist*(t*.12+side*.14*w)*L
            if low:up*=.78
            lift=up*L*roll*(1.+twist*side*.49)+skew
            z=contact+max(bed-.19,shell+lift) if deep else contact+max(0.,lift)
            shade=ao+(.054 if side else -.084)+.047*t+.048*chance
            # Age and warm tips follow the lamina. The valley of the midrib stays a little cooler.
            tip_tint=.061*t+.025*side+.035*(w-.5)
            colour=max(.018,min(.982,hue*.78+.102+tip_tint))
            age_here=max(.08,min(.98,age+.046*t-.031*side))
            vs.append((at[0]+s*(ca*px-sa*py),at[1]+s*(sa*px+ca*py),z,texel,
                       (min(1.,baseH/17.),age_here),(colour,max(.13,min(1.,shade)))))
            return len(vs)-1
        # Use two extra edge samples between the midrib stations at close range.
        # A local triangle fan bends around a real tip rather than a flat alpha contour.
        root=station(-1.,0)
        tip=station(1.,0)
        if low:
            prev=None
            for t in ribs:
                pair=[station(t,-1),station(t,1)]
                if prev is None:fs.append((root,pair[0],pair[1]))
                else:fs.extend(((prev[0],pair[0],pair[1]),(prev[0],pair[1],prev[1])))
                prev=pair
            fs.append((prev[0],tip,prev[1]))
        else:
            spine={0:root,len(ribs)+1:tip}
            for j,t in enumerate(ribs,1):
                if abs(t) in main_ribs:spine[j]=station(t,0)
            for side in (-1,1):
                margin=[root]+[station(t,side) for t in ribs]+[tip]
                def tri(a,b,c):
                    fs.append((a,b,c) if side<0 else (c,b,a))
                keys=list(sorted(spine))
                for a,b in zip(keys,keys[1:]):
                    # Connect both margin endpoints to the intervening edge vertex.
                    # Avoid zero-area faces at the two tapered ends.
                    mid=(a+b)//2
                    if a==0:mid=1
                    if b==len(margin)-1:mid=b-1
                    for j in range(a,mid):
                        if j!=0:tri(margin[j],margin[j+1],spine[a])
                    tri(margin[mid],spine[b],spine[a])
                    for j in range(mid,b):
                        if j+1!=len(margin)-1:tri(margin[j],margin[j+1],spine[b])
        add(vs,fs)
def bake_contact():
    # Ambient access is evaluated on the completed bay, including overlapping patches.
    # Save the result on each leaf. It follows the asset without movable shadow casters.
    tree=BVHTree.FromPolygons(pos,faces,all_triangles=True)
    hemi=[Vector((.86*cos(i*tau/7.),.86*sin(i*tau/7.),.68)).normalized() for i in range(7)]
    hemi.append(Vector((0.,0.,1.)))
    lift=Vector((0.,0.,.0012))
    reach=[]
    for i,pt in enumerate(pos):
        o=Vector(pt)+lift
        occ=0.
        for d in hemi:
            hit=tree.ray_cast(o,d,.064)[3]
            if hit is not None:occ+=1.-hit/.064
        reach.append(.092*occ)
    # Smooth a fraction of ray noise along connected edges, never across different blades.
    totals=[0.]*len(pos)
    count=[0]*len(pos)
    for a,b,c in faces:
        for i,j,k in ((a,b,c),(b,c,a),(c,a,b)):
            totals[i]+=reach[j]+reach[k]
            count[i]+=2
    for i,(pigment,v) in enumerate(tint):
        occ=.71*reach[i]+.29*totals[i]/max(1,count[i])
        tint[i]=(pigment,min(.927,v+occ))
def export(name,tier):
    bake_contact()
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
    item=dict(name="SM_HM_A28_"+name,lods=[],tris=[])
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
def place(kind,x,y,a,sc=1.,height_scale=1.):
    size=r.uniform(*spec["scale"])*sc
    radius=dict(edge=102,pocket=66,fan=58,crumb=19)[kind]*size
    if any((x-g)**2+y*y<(spec["approach_clear_cm"]+radius)**2 for g in (1280,2180,3980,4660)):return
    if x>0 and abs(y)<90+radius:return
    if support(x,y) is None:return
    if any((x-p["at"][0])**2+(y-p["at"][1])**2<(13 if kind=="crumb" else 23)**2 for p in placements):return
    placements.append(dict(kind=kind,variant=r.randrange(4),seed=r.randrange(1000000),at=(x,y),yaw=a+r.uniform(-.047,.047) if kind=="edge" else a+r.uniform(-.12,.12),s=size,height_scale=height_scale))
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
                place(k,xx+h*cos(b)-side*sin(b),yy+h*sin(b)+side*cos(b),b,size,.78 if key=='StoneUrn' else .92 if key=='StoneBench' else 1.)
            drift('pocket' if not rank or (rank==1 and hero) else 'fan',d,t,.96)
            if rank==0 or r.random()<spec["sparse_chance"]:
                drift("fan" if hero and rank==0 else "crumb",d+spec["spill_cm"]+r.uniform(3,15),t+r.uniform(-29,29),.88)
            if rank==0 and hero and n==4:
                drift("fan",d+4,(-1 if t>0 else 1)*spec["corner_return_cm"],.88)
for q in anchors:
    if q['label'].startswith("HM_T1_Pilaster_Corner_"):
        r=random.Random(q["label"]+str(spec['seed_salt']))
        x,y=q['p'][:2]
        x+=math.copysign(45.,3080-x);y-=math.copysign(65.,y)
        place('pocket',x,y,math.atan2(-y,3080-x),1.08,1.58)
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
    # Sample a continuous 1D wind field per wall plane. Independent streams keep
    # layout and foliage choices stable when a neighbouring bay is edited.
    curb=label.startswith('HM_T1_Curb_')
    nx,ny=round(cos(a),5),round(sin(a),5)
    center=-x*ny+y*nx
    normal=round(x*nx+y*ny)
    line_id=f"{spec['seed_salt']}:{int(curb)}:{normal}:{round(nx*10000)}:{round(ny*10000)}"
    field=random.Random(line_id)
    pitch=spec["bank_spacing_cm"]*field.uniform(.92,1.08)
    phase=field.random()*pitch
    wave=spec["bank_wave_cm"]*field.uniform(.81,1.19)
    phi,psi=field.random()*tau,field.random()*tau
    wind=nx*spec['wind_xy'][0]+ny*spec['wind_xy'][1]
    along=-ny*spec['wind_xy'][0]+nx*spec['wind_xy'][1]
    for index in range(math.floor((center-extent-phase)/pitch)-1,math.ceil((center+extent-phase)/pitch)+2):
        r=random.Random(line_id+"@"+str(index))
        dist=(index+r.uniform(-.31,.31))*pitch+phase
        t=dist-center
        if not -extent<=t<extent:continue
        u=dist*tau/wave
        load=max(0.,min(1.,.52+.345*sin(u+phi)+.185*sin(2.37*u+psi)+.075*wind+r.uniform(-.066,.066)))
        gap=spec['bank_gap_floor']
        strength=ease((load-gap)/(.83-gap))
        d=offset+r.uniform(-1.7,2.6)
        def row(k,depth,shift,sc=1.,rise=1.):
            place(k,x+depth*nx-shift*ny,y+depth*ny+shift*nx,a,sc,rise)
        p=spec['edge_chance' if curb else 'wall_chance']
        if load<=gap or r.random()>=p*(.76+.34*strength):
            if r.random()<spec['sparse_chance']+.19*strength:row('crumb' if load<gap else 'fan',d,t,.89)
            continue
        row("edge",d,t,.91+.12*strength,.70+.43*strength+r.uniform(-.042,.042))
        flow=along*29.+r.uniform(-36.,36.)
        depth=spec["spill_cm"]*(.62+.44*strength)+r.uniform(-5.,6.)
        if r.random()<spec["edge_spill_chance"]*(.38+.7*strength):
            row("fan",d+depth,t+flow)
        elif r.random()<spec["sparse_chance"]:row("crumb",d+depth+14,t+flow)
    # Only real corners trap a thick return. Straight module seams are left unmarked.
    if curb:
        for sign in (-1,1):
            r=random.Random(label+str(sign)+str(spec['seed_salt']))
            if r.random()<spec['corner_chance']:
                shift=(extent-20.)*sign
                place('pocket',x+offset*nx-shift*ny,y+offset*ny+shift*nx,a,1.,1.28)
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
    print("HM28",label,len(points),manifest[label]["tris"],flush=True)
(out/"kit.json").write_text(json.dumps(manifest,indent=1))
(out/"approach.json").write_text(json.dumps(placements,indent=1))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Autumn28.blend"))
print("HM28",len(placements),"entry patches in",len(bins),"sections",manifest["leaf_edge0"],flush=True)
