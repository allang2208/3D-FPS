"""Banked leaf litter in centimetres. Profiles and sockets are stable at all four LODs."""
import bpy,json,math,os,random
from math import sin,cos,tau
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/"PlanA38"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA38")
fbx=out/"Meshes"
fbx.mkdir(exist_ok=True,parents=True)
batch.mkdir(exist_ok=True,parents=True)
atlas=json.loads((base/"PlanA23/palette.json").read_text())
width,height=atlas["size"]
leaves=atlas["leaves"]
spec=json.loads((Path(__file__).resolve().parents[4]/"Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8-sig"))['leaf_litter']
manifest={}
bpy.ops.wm.read_factory_settings(use_empty=True)
def start():
    global pos,uv,tag,tint,faces
    pos=[];uv=[];tag=[];tint=[];faces=[]
def add(vs,fs):
    origin=len(pos)
    heights=[]
    for x,y,z,st,attr,pigment in vs:
        floor=0.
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
    # Two lobes overlap along a drifting ridge. Both the heel and windward edge
    # taper to zero. A patch can be viewed from the path or from behind a prop.
    bias_center=r.uniform(-.095,.095)
    drift=r.choice((-1.,1.))
    def outline(y):
        t=y/length
        a=ease((.48-abs(t))/.24)
        u=t-bias_center
        load=.76+.171*cos(10.3*freq*u+phi)+.111*sin(18.7*freq*t-phi)+.084*cos(32.4*t+phi)
        toe=min(.86,.13+max(.24,load)*.73)*a
        heel=.65+.19*sin(18.*t+phi)+.15*cos(11.1*t-phi)
        shift=drift*(.13*depth*sin(6.7*t+.6*phi)+.04*depth*cos(23.7*t+phi))*a
        flow=(4.7 if kind=="edge" else 6.5)+shift
        left=flow-(15.5 if kind=="edge" else 26.)*a*heel
        right=flow+depth*toe
        return left,flow,right,a
    def width_at(y):return outline(y)[2]
    def body_z(x,y,cap):
        left,ridge,right,a=outline(y)
        rise=ease((x-left)/max(1.,ridge-left)) if x<ridge else ease((right-x)/max(1.,right-ridge))
        return peak*rise*a*(.775+.164*cos(11.53*freq*y/length+phi)+.080*sin(21.*y/length-phi)+.04*cos(x*.24+y*.28+phi))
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
            line=[]
            for i,f in enumerate(cuts):
                left,ridge,right,a=outline(y)
                x=ridge+f*(max(1.,right-ridge) if f>=0 else max(1.,ridge-left))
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
        left=lo[0][0]*(1.-v)+hi[0][0]*v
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
    bound={"edge":101.5,"pocket":65.5,"fan":57.5,"crumb":18.5}[kind]
    def toss(x,y,role,sz):
        # Reject whole blades at the safety radius. Never squash or clip their tips.
        if math.hypot(x,y)+.72*sz>=bound:return False
        put(x,y,role,sz)
        return True
    if deep:
        # Scatter on both sides in continuous coordinates, not rows. The few isolated
        # blades follow soft, bent tails instead of describing a rectangular outline.
        amount=154 if kind=='edge' else 103
        for j in range(amount):
            t=r.triangular(-.475,.475,bias_center) if j%3 else r.uniform(-.454,.454)
            y=t*length
            left,ridge,right,a=outline(y)
            q=r.random()
            if q<.31:x=r.triangular(left-3.,ridge+3.,ridge*.4+left*.6)
            elif q<.54:x=r.gauss(ridge,4.7)
            else:x=r.triangular(ridge-2.,right+4.,ridge*.41+right*.59)
            role='crown' if abs(x-ridge)<5. else 'rim' if x>right-7. or x<left+5. else 'face'
            toss(x,y,role,r.triangular(7.6,14.8,11.4))
        for j in range(48 if kind=='edge' else 37):
            y=r.uniform(-.476,.476)*length
            left,ridge,right,a=outline(y)
            x=(right+r.gauss(1.,5.7)) if j%3 else left+r.gauss(.3,4.6)
            toss(x,y,'rim',r.uniform(7.,12.5))
        for j in range(3):
            cy=r.uniform(-.29,.29)*length
            cx=width_at(cy)-6.
            for _ in range(11):
                run=r.random()**1.44
                toss(cx+run*r.uniform(15,29)+r.gauss(0,3.2),cy+drift*20*run+r.gauss(0,6.5),'loose',r.uniform(6.6,11.9))
    else:
        n=([12,15,12,13] if kind=="fan" else [3,3,4,3])[variant]*spec["layer_multiplier"]
        for j in range(n):
            for trial in range(24):
                follow=r.random()**1.8
                y=r.gauss(-.09,.136)*length+drift*follow*.45*length
                x=r.gauss(.17,.168)*depth+follow*depth*.45+sin(phi+y*.139)*depth*.112
                if toss(x,y,'rim' if j%3==0 else 'loose',r.triangular(7.4,13.9,10.8)*(.75 if kind=="crumb" else 1.)):break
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
    item=dict(name="SM_HM_A38_"+name,lods=[],tris=[])
    for tier in range(4):
        start();draw(tier)
        item["lods"].append(export(item['name'],tier))
        item["tris"].append(len(faces))
    manifest[key]=item
entry=False
for kind in ('edge','pocket','fan','crumb'):
    for i in range(4):
        seed=spec['seed_salt']+38116+('edge','pocket','fan','crumb').index(kind)*10000+i*767
        make('leaf_'+kind+str(i),kind.capitalize()+chr(65+i),lambda tier:clump(kind,i,seed,tier))
(out/'kit.json').write_text(json.dumps(manifest,indent=1))
for i,obj in enumerate(bpy.context.scene.objects):
    obj.location=((i%4)*1.32,(i//4)*2.13,0.)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'HM38_Windrows.blend'),compress=True)
print("HM38",[(s,t["tris"][0]) for s,t in manifest.items()])
