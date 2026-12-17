"""V51. Use the V50 botanical recipe, poses and seeds. Modify depth and exposure without changing topology."""
import bmesh,bpy,numpy as np,json,os,math
from pathlib import Path
base=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))
src=base/'PlanA51'
folder=src/'Meshes';folder.mkdir(parents=True,exist_ok=True)
here=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
kit={}
def emit(part,p,t,uv,ids):
    name='SM_HM_A51_'+part
    me=bpy.data.meshes.new(name)
    me.vertices.add(len(p));me.vertices.foreach_set('co',np.asarray(p,dtype='f').ravel())
    me.loops.add(t.size);me.loops.foreach_set('vertex_index',np.asarray(t,dtype='i').ravel())
    me.polygons.add(len(t));me.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype='i'))
    me.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=np.bool_));me.update(calc_edges=True)
    tags=ids if np.ndim(ids)==2 else np.stack((np.repeat(ids,3),np.zeros(t.size)),1)
    for key,arr in [('UVMap',uv),('Organ',tags)]:
        me.uv_layers.new(name=key).data.foreach_set('uv',np.asarray(arr,dtype='f').ravel())
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    if '_L' not in part:pieces.append(ob)
    me.materials.append(bpy.data.materials.new('Ivy_'+part))
    bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
        use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    if '_L' not in part:kit[asset_key]=dict(name=name,triangles=len(t),lods=[])
    else:kit[asset_key]['lods'].append(dict(file=name+'.fbx',triangles=len(t)))
    print('HM51 exported',part,len(t),flush=True)


pieces=[]
from math import sin,cos,pi
import ast,struct
from mathutils import Vector as Vec, Quaternion
import random
traces=json.loads((base/'PlanA22/contours.json').read_text(encoding='utf8'))
W,H=traces['size']
def point(p,uv,tag):
    pts.append((p.x*.01,-p.y*.01,p.z*.01));st.append(uv);meta.append(tag)
    return len(pts)-1
def stem(axis,radius):
    # Tapered connected stems. The roots start inside the unbroken wall surface.
    sides=5 if lod==0 and radius>.55 else 3
    last=None;up=Vec((0,1,0))
    for j,p in enumerate(axis):
        axisdir=(axis[min(len(axis)-1,j+1)]-axis[max(0,j-1)]).normalized()
        if abs(axisdir.dot(up))>.98:up=axisdir.orthogonal()
        up=(up-axisdir*axisdir.dot(up)).normalized();side=axisdir.cross(up)
        r=radius*(1.-.82*j/(len(axis)-1))
        ring=[]
        for a in range(sides):
            angle=a*math.tau/sides
            ring.append(point(p+(up*cos(angle)+side*sin(angle))*r,(a/sides,j*.12),(2.1,1.)))
        if last:
            for a in range(sides):
                b=(a+1)%sides;faces.extend([(last[a],last[b],ring[b]),(last[a],ring[b],ring[a])])
        last=ring

def leaf(root,direction,item,length,roll,curl,tint,keep,material_age):
    if keep+.30*(material_age-.5)<(-1.,.27,.51,.77)[lod]:return
    length*= (1.,1.115,1.265,1.61)[lod]
    d=direction.normalized()
    unit=Vec((-1,.06,.24)).cross(d)
    if unit.length<.12:unit=d.orthogonal()
    side=Quaternion(d,roll)@unit.normalized()
    normal=d.cross(side)
    baseUV=item['edge'][0]
    size=length/max(1.,baseUV[1]-item['edge'][16][1])
    hub=root+d*length*.086
    # A short petiole shares its end with the folded blade, using one ribbon.
    if lod==0:
        a=point(root-side*.16,(0,0),(2.2,1.));b=point(root+side*.16,(1,0),(2.2,1.))
        c=point(hub+side*.135,(1,1),(2.2,1.));e=point(hub-side*.135,(0,1),(2.2,1.))
        faces.extend([(a,b,c),(c,e,a)])
    def vertex(q,ridge=False):
        u=(q[0]-baseUV[0])*size*.90
        fraction=max(0.,min(1.,(baseUV[1]-q[1])*size/length))
        v=length*fraction
        tip=length*curl*sin(fraction*pi)-.202*abs(u)
        co=hub+d*v+side*u+normal*(tip+(.028*length if ridge else 0.))
        co.z-=length*.085*fraction*fraction
        # Per-leaf pigmentation and fold occlusion are independent of screen distance.
        light=min(.985,max(.115,material_age+.12*fraction-.12*abs(u)/length))
        return point(co,(q[0]/W,1.-q[1]/H),(tint,1.-light))
    n=(18,10,7,5)[lod];mid=vertex(item['center'],True)
    def contour(j):
        edges=item['edge']
        k=round(j*32/n)%32
        if lod>0 or k in (0,16):return edges[k]
        return [.74*edges[k][a]+.13*(edges[k-1][a]+edges[(k+1)%32][a]) for a in range(2)]
    ring=[vertex(contour(j)) for j in range(n)]
    for j in range(n):faces.append((mid,ring[j],ring[(j+1)%n]))


# Read the original V22 generators as branch recipes, before they emit polygons.
# Reproduce their RNG draws to collect the actual curves and individual blades.
def donors():
    source=ast.parse((here.parent/'PlanA22/build.py').read_text(encoding='utf8'))
    keep={'joint','shoot','cascade','shelf','climber','crest'}
    source.body=[n for n in source.body if isinstance(n,ast.FunctionDef) and n.name in keep]
    sections=[]; sprigs=[]; anchors=[]
    def branch(fn,n,radius,tip=.13,age=.45):
        pts=[fn(i/n) for i in range(n+1)]
        sections.append([pts,[],radius])
        return pts
    def blade(p,d,L,age,roll=0.,fall=False):
        item=rr.choice(traces['leaves'])
        rr.uniform(.78,1.);curl=rr.uniform(.075,.225)
        rr.uniform(-.17,.11);rr.uniform(.12,.20)
        sections[-1][1].append((p,d,L,age,roll,item,curl))
    env=dict(Vector=Vec,branch=branch,blade=blade,pi=pi,math=math,sin=sin,cos=cos)
    exec(compile(source,'V22-Botany','exec'),env)
    for role in ('Cascade','Climber','Shelf','Crest'):
        for suffix in 'AB':
            rr=random.Random(22091+sum(map(ord,'SM_HM_A22_'+role+suffix)))
            env['rng']=rr;sections.clear();env[role.lower()](int(suffix=='B'))
            for axis,leaves,diam in sections:
                if role=='Cascade' and len(axis)>=9 and diam>.6 and diam<1.7:
                    anchors.append(axis)
                if diam>.65 or len(leaves)<5:continue
                # A cutting ends at the last node on this shoot. Extra parent
                # leaves produced after the shoot belong to a different stem.
                endpoints=[]
                for p,d,L,age,roll,item,curl in leaves:
                    t=min(range(len(axis)),key=lambda i:(axis[i]-p).length)
                    if (axis[t]-p).length>10.:continue
                    endpoints.append((t/(len(axis)-1),d,L,age,roll,item,curl))
                if len(endpoints)>=4:sprigs.append((role,axis,endpoints))
    return anchors,sprigs
canes,cuttings=donors()
def joint(axis,t):
    f=min(1.,max(t,0.))*(len(axis)-1)
    i=min(len(axis)-2,int(f))
    return axis[i].lerp(axis[i+1],f-i)
def lateral(p,side,along,down,rise,age):
    role,original,leaves=r.choice(cuttings)
    bend=rf(-9.,9.)
    # Re-root a clipped shoot, transporting its original bends onto the next fork.
    axis=[]
    for k,old in enumerate(original):
        t=k/(len(original)-1)
        d=old-original[0].lerp(original[-1],t)
        axis.append(p+Vec((-4.6*sin(t*pi)-(1.85 if p.x<-16 else 12.8)*t+.31*d.x,side*(along*t+.57*d.y+bend*sin(t*pi)),rise*sin(t*pi)-down*t+.36*d.z)))
    specs=[]
    for t,d,L,m,roll,item,curl in leaves:
        normal=Vec((-.23+.26*d.x,side*(d.y*.78+.46),.53*d.z-.38-.27*t))
        specs.append((t,normal,item,L*rf(1.,1.21),roll*.85,curl*.87,min(.98,.47*age+.53*m),r.random(),.37+.33*t+rf(-.08,.09)))
    paths.append((axis,.45,specs))
    uses[role]=uses.get(role,0)+1
def runner(y,drop,drift,side,reach,age):
    cane=r.choice(canes)
    phase=rf(0.,2*pi)
    a=rf(6.,17.) if family<3 else rf(2.,6.)
    n=max(9,round(drop/12.))
    axis=[];specs=[]
    for k in range(n+1):
        t=k/n
        donor=joint(cane,t)-cane[0].lerp(cane[-1],t)
        wave=a*(sin(t*4.7+phase)-sin(phase))+.7*donor.y
        axis.append(Vec((-9.-18.*(1.-math.exp(-19.*t))+rf(-.6,.6)+2.4*cos(t*9.+phase)+.12*donor.x,
                         y+drift*(.63*t+.37*sin(t*pi*.5))+wave,-drop*t)))
    # Alternate lateral blades and forks. The lowest tips taper and return to the backing.
    count=max(7,int(drop/rf(5.3,6.9)))
    for j in range(count):
        t=.045+.946*(j+rf(.10,.87))/count
        angle=phase+j*2.39996
        d=Vec((-.48+.245*cos(angle),.98*sin(angle)+.13*side,-.42-.47*t+.26*cos(angle)))
        L=rf(13.,21.)*(1.08-.36*t*t)
        specs.append((t,d,r.choice(traces['leaves']),L,.79*sin(angle),rf(.055,.152),min(.98,age+.20*t),r.random(),rf(.33,.68)+.14*t))
    paths.append((axis,.89,specs))
    count=max(2,int(drop/(26 if family==1 else 33)))
    for i in range(count):
        t=.056+.835*(i+rf(.05,.93))/count
        hand=side*(1 if i%2 else -1)
        s=reach*rf(.40,1.18)*(1.08-.44*t)
        lateral(joint(axis,t),hand,s,rf(17.,58.)*(.7 if family==3 else 1.),rf(3.,13.),age)
# Root stations, lateral growth and stem lengths are independent per silhouette.
widths=[164,132,181,149,336,357,304,371,208,255,236,204,72,80,84,70]
drops=[493,382,538,429,179,213,159,232,315,362,294,334,136,169,192,125]
patterns=[[.44,1,.32],[1,.58],[.27,.65,1],[.79,1,.26],
          [.46,.77,.67,.38,1,.58],[.81,.35,.91,1,.62,.28],[.52,1,.45,.74,.81],[1,.66,.79,.24,.51,.33],
          [.66,1,.52,.88],[.95,.37,.50,1,.51],[.43,1,.92,.26],[1,.42,.78],
          [1,.58],[.43,1],[1],[.85,1]]
inventory=[]
# The red channel in the contact atlas represents indirect occlusion averaged
# over each patch of leaves. A tile is 128px, with a 4px guard at every edge.
atlas=np.zeros((512,512),dtype=np.uint8)
def ease(v):
    t=np.clip(v,0.,1.)
    return t*t*(3.-2.*t)
def project_bough(p,tags,style,w,h,lod):
    # X is the wall normal, with the wall at -15.7 cm. Leave the root, wall
    # plane, vertical clearance and lateral fit invariant at all detail levels.
    x=-p[:,0]*100.
    y=-p[:,1]*100.
    z=-p[:,2]*100.
    phase=style*2.399963
    zone=.5+.29*np.sin(y*.043+phase+z*.021)+.21*np.cos(z*.045-phase+y*.012)
    front=ease((x-15.7)/13.0)
    rim=ease(z/45.)*ease((h-z)/23.)
    lift=(4.0 if style>=12 else 13.5)*front*rim*ease((zone-.21)/.76)
    # The old leaves are as much as ~50 cm from the axis in the coarsest LOD.
    # Restrict the extra lift there without pushing any existing tips back in.
    lift=np.minimum(lift,np.maximum(0.,(49. if style>=12 else 60.)-x))
    p[:,0]-=lift*.01
    x+=lift
    u=.5+y/w
    v=z/h
    if lod==0:
        # Project each geometric blade separately, using its centroid, its actual
        # lateral span and distance to the wall. Wide gaps stay open.
        field=np.zeros((128,128),dtype=np.float32)
        blades=np.flatnonzero(tags[:,0]<1.25).reshape(-1,19)
        for blade in blades:
            yy=y[blade];zz=z[blade]
            gap=max(0.,float(np.mean(x[blade]))-15.7)
            blur=2.35+.18*gap
            rx=.54*np.ptp(yy)+blur; rz=.51*np.ptp(zz)+blur
            a=63.5+120.*np.mean(yy)/w
            b=3.5+120.*(np.mean(zz)+.145*gap)/h
            aa=max(1.,120.*rx/w);bb=max(1.,120.*rz/h)
            left=max(0,math.floor(a-aa));right=min(128,math.ceil(a+aa)+1)
            lo=max(0,math.floor(b-bb));hi=min(128,math.ceil(b+bb)+1)
            if right<=left or hi<=lo:continue
            gy,gx=np.ogrid[lo:hi,left:right]
            q=np.maximum(0.,1.-((gx-a)/aa)**2-((gy-b)/bb)**2)
            field[lo:hi,left:right]+=q*q*(1.25/(1.+gap*.043))
        # A small penumbra, independent of weather or sun azimuth.
        feather=field
        for ax in (0,1):
            feather=sum(np.roll(feather,n,axis=ax) for n in range(-2,3))*.2
        edge=ease(np.minimum(np.arange(128),127-np.arange(128))/4.)
        tile=(1.-np.exp(-1.45*(field*.58+feather*.74)))*edge[None,:]*edge[:,None]
        by=128*(style//4);bx=128*(style%4)
        atlas[by:by+128,bx:bx+128]=np.uint8(tile*255.+.5)
        inventory[-1]['max_added_depth_cm']=round(float(lift.max()),2)
    contact=atlas[128*(style//4)+np.clip((4.+120.*v).astype('i'),0,127),
                  128*(style%4)+np.clip((4.+120.*u).astype('i'),0,127)]/255.
    free=ease((x-17.)/21.)
    blades=tags[:,0]<1.25
    light=1.-tags[:,1]
    raised=light+.16*free+.046*zone-(.09+.18*contact)*(1.-free)
    tags[blades,1]=1.-np.clip(raised[blades],.08,.989)
    return tags


for i,lengths in enumerate(patterns):
    family=i//4
    r=random.Random(500026+757*i);rf=r.uniform
    paths=[];uses={}
    w=widths[i];drop=drops[i];side=1 if i%2 else -1
    drift=(.42,.30,.29,.43)[family]*w*side
    for j,f in enumerate(lengths):
        t=(j+rf(.18,.82))/len(lengths)-.5
        y=w*t*(.38 if family==0 else .73)
        move=drift*(.34 if family==1 else f)+w*rf(-.135,.135)
        runner(y,max(45.,(drop-24.)*f),move,side,rf(33.,56.) if family!=3 else rf(13.,23.),rf(.14,.71))
    # Interleaved short lateral shelves join the high runner and fill negative spaces.
    for k in range([6,11,8,3][family]):
        x=rf(-.43,.43)*w
        lateral(Vec((-12.,x,-rf(5.,.23*drop))),-1 if x>0 else 1,rf(.09,.21)*w,rf(25.,68.),rf(2.,10.),rf(.33,.68))
    asset_key='ivy50_'+str(i)
    inventory.append(dict(style=i,source_cuttings=uses,stems=len(paths),leaves=sum(len(ls) for _,_,ls in paths),width=w,drop=drop))
    for lod in range(4):
        pts=[];st=[];meta=[];faces=[]
        for path,rad,ls in paths:
            # Keep the same stem topology and node positions even at mid distance.
            stride=(1,1,2,3)[lod]
            axis=path[:-1:stride]+[path[-1]]
            if rad>.57 or lod<=1:stem(axis,rad)
            for t,d,item,L,roll,curl,color,importance,light in ls:
                leaf(joint(axis,t),d,item,L,roll,curl,color,importance,light)
        p=np.asarray(pts);tri=np.asarray(faces)
        # Normalize to a conservative cm envelope for the native run solver. A
        # common transform across LODs prevents the stalks from changing course.
        if lod==0:
            left,right=p[:,1].min(),p[:,1].max()
            bias=(left+right)*.5
            sy=.00945*w/(right-left)
            sz=.00948*drop/abs(p[:,2].min())
        p[:,1]=(p[:,1]-bias)*sy
        p[:,2]*=sz
        # Do not slice off leaf tips on the smaller LODs; remap only the excess.
        p[:,1]*=min(1.,w*.005/max(abs(p[:,1])))
        p[:,2]*=min(1.,drop*.01/abs(p[:,2].min()))
        part='Ivy'+str(i).zfill(2)+('_L'+str(lod) if lod else '')
        tags=project_bough(p,np.array(meta),i,w,drop,lod)
        emit(part,p,tri,np.asarray(st)[tri],tags[tri.ravel()])
bpy.ops.object.select_all(action='DESELECT')
for ob in list(scene.objects):
    if ob not in pieces:ob.hide_set(True);ob.hide_render=True
for j,ob in enumerate(pieces):
    ob.location.y=-4.5*(j%4)
    ob.location.z=-6.3*(j//4)
(src/'T_HM_A51_Shade.tga').write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,512,512,24,32)+np.repeat(atlas[:,:,None],3,axis=2).tobytes())
bpy.ops.wm.save_as_mainfile(filepath=str(src/'HM51_EnglishIvy_Cuttings.blend'),compress=True)
(src/'kit.json').write_text(json.dumps(kit,indent=2),encoding='utf8')
(src/'origins.json').write_text(json.dumps(dict(axes=len(canes),tips=len(cuttings),styles=inventory),indent=2),encoding='utf8')
print('HM51 cuttings',len(cuttings),'shapes',len(inventory),flush=True)
