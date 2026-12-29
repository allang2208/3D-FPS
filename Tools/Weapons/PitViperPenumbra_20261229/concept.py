"""Exterior-only design maquette. All coordinates are in the artist's inherited model space."""
import bpy,sys,math,re,json,random
from math import pi,sin,cos
from pathlib import Path
from mathutils import Matrix,Quaternion,Vector
import numpy as np
dest=Path(sys.argv[sys.argv.index('--')+1])
old=dest.parents[1]/'PitViperVenomBite_20261228'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
dest.mkdir(parents=True,exist_ok=True)
art=dest/'Artwork';art.mkdir(exist_ok=True)
sc=bpy.context.scene
def layer(name):
    c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
frame=layer('01  |  Viper   •   main frame')
cover=layer('02  |  Ivory   •   extended casing')
stripe=layer('03  |  Spectral bands   •   graphics')
screen=layer('04  |  Smoked glass   •   inset')
hand=layer('05  |  Graphite   •   panels')
details=layer('06  |  Index   •   markings')
studio=layer('Studio   /   Luminaires')
cameras=layer('Studio   /   Orthographic cameras')
def obj(name,mesh,col):
    o=bpy.data.objects.new(name,mesh);col.objects.link(o);return o
def mat(name,color,metal,rough,grain=.2,coat=.13,lit=0,finish='',uvscale=1):
    m=bpy.data.materials.new(name);m.use_nodes=True
    m.diffuse_color=(*color,1);m.metallic=metal;m.roughness=rough
    tree=m.node_tree;bs=tree.nodes.get('Principled BSDF')
    def node(ty):return tree.nodes.new('ShaderNode'+ty)
    def link(a,b):tree.links.new(a,b)
    def field(n,v):
        if isinstance(v,(int,float)):n.default_value=v
        else:link(v,n)
    def op(k,a,b):
        n=node('Math');n.operation=k;field(n.inputs[0],a);field(n.inputs[1],b);return n.outputs[0]
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=.22
    if lit:
        bs.inputs['Emission Color'].default_value=(*color,1);bs.inputs['Emission Strength'].default_value=lit
    xyz=node('NewGeometry');sep=node('SeparateXYZ');link(xyz.outputs['Position'],sep.inputs[0])
    x,y,z=sep.outputs[0],sep.outputs[1],sep.outputs[2]
    def interval(a,b):return op('MULTIPLY',op('GREATER_THAN',y,a),op('LESS_THAN',y,b))
    def tint(inlet,factor,new):
        mx=node('MixRGB');link(factor,mx.inputs[0])
        if isinstance(inlet,tuple):mx.inputs[1].default_value=(*inlet,1)
        else:link(inlet,mx.inputs[1])
        mx.inputs[2].default_value=(*new,1)
        return mx.outputs[0]
    C=color
    if finish in ('upper','lower','rail'):
        C=tint(C,interval(-119.2,-107.6),(.57,.95,.002))
        C=tint(C,interval(-107.6,-102.55),(.98,.107,.005))
        border=-82. if finish=='upper' else op('ADD',-85.4,op('MULTIPLY',z,.49))
        C=tint(C,op('MULTIPLY',op('GREATER_THAN',y,-102.55),op('LESS_THAN',y,border)),(.026,.028,.032))
        if finish=='upper':
            C=tint(C,interval(2.,13.),(.98,.106,.004))
        if finish=='lower':
            C=tint(C,op('MULTIPLY',op('GREATER_THAN',y,-43.),op('LESS_THAN',z,-2.1)),(.018,.021,.026))
    if finish=='smoke':
        C=tint(C,op('LESS_THAN',op('ADD',y,op('MULTIPLY',z,.82)),53.6),(.01,.042,.044))
    if grain:
        coord=node('VectorMath');coord.operation='MULTIPLY'
        coord.inputs[1].default_value=(1.,.18 if metal>.6 else .83,1.5)
        link(xyz.outputs['Position'],coord.inputs[0])
        noise=node('TexNoise');noise.inputs['Scale'].default_value=5.3*uvscale
        noise.inputs['Detail'].default_value=2.8;link(coord.outputs[0],noise.inputs[0])
        fleck=node('TexNoise');fleck.inputs['Scale'].default_value=.31;fleck.inputs['Detail'].default_value=5
        link(xyz.outputs['Position'],fleck.inputs[0])
        mx=node('MixRGB');mx.blend_type='MULTIPLY'
        if isinstance(C,tuple):mx.inputs[1].default_value=(*C,1)
        else:link(C,mx.inputs[1])
        mx.inputs[0].default_value=grain*.43
        link(fleck.outputs[0],mx.inputs[2]);C=mx.outputs[0]
        bump=node('Bump');bump.inputs['Strength'].default_value=grain*.26;bump.inputs['Distance'].default_value=.038
        link(noise.outputs[0],bump.inputs['Height'])
        edge=node('Bevel');edge.inputs['Radius'].default_value=.047;edge.samples=3
        link(edge.outputs[0],bump.inputs['Normal']);link(bump.outputs['Normal'],bs.inputs['Normal'])
        link(op('ADD',rough-.095*grain,op('MULTIPLY',noise.outputs[0],.19*grain)),bs.inputs['Roughness'])
    if not isinstance(C,tuple):link(C,bs.inputs['Base Color'])
    for i,n in enumerate(list(tree.nodes)[2:]):n.location=(-240-230*(i//6),620-270*(i%6))
    return m
bone=(.679,.681,.647)
ivory=mat('Porcelain    |    upper in spectral livery',bone,.22,.326,.28,.27,finish='upper')
lower=mat('Limestone    |    lower in spectral livery',(.596,.598,.55),.28,.343,.33,.22,finish='lower')
rail=mat('Spine   |   bonded white',(.554,.542,.50),.42,.354,.26,finish='rail')
pure=mat('Polar ceramic   |   satin',bone,.23,.292,.26,.29)
tin=mat('Frosted alloy   |   shoulder',(.475,.461,.427),.74,.303,.43)
alloy=mat('Silver   |   burnished edges',(.41,.42,.414),.92,.265,.50)
brushed=mat('Graphite   |   satin controls',(.071,.074,.078),.75,.295,.58)
anthra=mat('Carbon   |   matte black',(.04,.041,.045),.62,.34,.55)
jet=mat('Black   |   polymer',(.030,.032,.036),.16,.485,.89)
rib=mat('Grip   |   raised stipple',(.054,.057,.062),.16,.465,.56)
shadow=mat('Ink   |   fine lines',(.004,.005,.006),.22,.52,0)
cavity=mat('Deep inset',(.00032,.00042,.00052),0,.9,0,0)
orange=mat('Signal orange   |   oxide',(.952,.115,.002),.29,.29,.24,.33)
lemon=mat('Lemon   |   safety paint',(.61,1.,.003),.16,.30,.25,.24,.09)
indicator=mat('Marker   |   tangerine',(1,.119,.007),.2,.19,.0,.28,.35)
smoke=mat('Polarized black glass',(.005,.014,.018),.46,.12,.0,.82,0,'smoke')
glassrim=mat('Smoked trim',(.015,.02,.023),.68,.19,.21,.32)
gold=mat('Amber enamel',(.91,.58,.018),.25,.27,.12)
def bevel(o,width,segs=3):
    if not width:return o
    b=o.modifiers.new('Nickel edge','BEVEL');b.width=width;b.segments=segs;b.harden_normals=True;b.use_clamp_overlap=True
    b.limit_method='ANGLE';b.angle_limit=.39
    try:o.modifiers.new('Weighted face normals','WEIGHTED_NORMAL').keep_sharp=True
    except:pass
    return o
def poly(name,V,F,ma,col=cover,be=.0):
    d=bpy.data.meshes.new(name);d.from_pydata(V,[],F);d.materials.append(ma);d.update()
    return bevel(obj(name,d,col),be)
def winding(path):
    return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(path,path[1:]+path[:1]))
def roundp(path,r=.5,steps=6):
    pts=[]
    for i,p in enumerate(path):
        c=Vector(p);a=Vector(path[i-1])-c;b=Vector(path[(i+1)%len(path)])-c
        d=min(r,a.length*.43,b.length*.43)
        a=c+a.normalized()*d;b=c+b.normalized()*d
        for k in range(steps+1):
            t=k/steps;pts.append(tuple(a*(1-t)**2+c*2*t*(1-t)+b*t*t))
    return pts
def slot(y,z,w,h,angle=0,r=None):
    r=min(.499*min(w,h),r if r else .499*min(w,h))
    p=[]
    for j,(dy,dz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for k in range(11):
            a=(j+k/10)*pi/2
            u=(w*.5-r)*dy+r*cos(a);v=(h*.5-r)*dz+r*sin(a)
            p.append((y+cos(angle)*u-sin(angle)*v,z+sin(angle)*u+cos(angle)*v))
    return p
def side(name,path,d,h,ma,s=1,col=details,be=0):
    if winding(path)<0:path=list(reversed(path))
    n=len(path)
    vv=[(s*xx,y,z) for xx in [d,d+h] for y,z in path]
    ff=[tuple(reversed(range(n))),tuple(range(n,n+n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return poly(name,vv,[f[::s] for f in ff],ma,col,be)
def inset(path,y,z,sy,sz):return [(y+(a-y)*sy,z+(b-z)*sz) for a,b in path]
def piping(name,pts,r,ma,col=details,closed=False):
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D';data.bevel_depth=r;data.bevel_resolution=2;data.use_fill_caps=True
    sp=data.splines.new('POLY');sp.points.add(len(pts)-1);sp.use_cyclic_u=closed
    for p,q in zip(sp.points,pts):p.co=(*q,1.)
    data.materials.append(ma);return obj(name,data,col)
def dot(name,s,y,z,x,r,h,ma,col=details,n=48,b=.04):
    return side(name,[(y+r*cos(2*pi*i/n),z+r*sin(2*pi*i/n)) for i in range(n)],x,h,ma,s,col,b)
def textline(t,s,x,y,z,width,ma=shadow):
    d=bpy.data.curves.new('Transfers','FONT');d.align_x='CENTER';d.align_y='CENTER';d.body=t
    d.font=font;d.space_character=1.06;d.extrude=.004;d.bevel_depth=.001
    o=obj('Transfer   |   '+t,d,details);d.materials.append(ma)
    bpy.context.view_layer.update()
    o.scale=(width/max(.015,o.dimensions.x),)*3
    o.rotation_euler=Matrix(((0,0,s),(s,0,0),(0,1,0))).to_euler()
    o.location=(s*x,y,z);return o
font=bpy.data.fonts.load('C:/Windows/Fonts/bahnschrift.ttf')

# Preserve the original artwork carrier, hand silhouette, curved hammer and rear sight.
model=old/'Model_R5/Model/PitViper2011_VenomBite_R5.blend'
with bpy.data.libraries.load(str(model),link=False) as (lib,sel):
    sel.objects=[n for n in lib.objects if n.startswith(('PV2 /','VB / Bow','VB / Polished looping','Grip accent','VB / Satin separation','R4 / Satin paddle','VB / Pivot stain','VB / Reverse medallion','VB / Index','VB / Rear','VB / Fender','VB / Wing','VB / Thumb','VB / Top satin','VB / Pivot sleeve','VB / Concentric','VB / Pin dot','VB / Stud','VB / Diamond','VB / Button','VB / Fibre','VB / Thin shoe','VB / Hood','VB / Window','VB / Jade','VB / Light falloff','VB / Housing','VB / End key','VB / Dark core','VB / Micro ridges','VB / Satin track','VB / Top inlay','SM_PitViper','Rakers')) and n not in ('PV2 / Factory compensator','PV2 / Slide and sights','PV2 / Copper barrel','PV2 / Barrel insert','PV2 / Top round cap','PV2 / Top round base')]
oldparts=[o for o in sel.objects if o and o.type in ('CURVE','MESH')]
for o in oldparts:frame.objects.link(o)
bpy.context.view_layer.update()
def putmat(o,m):
    for i in range(len(o.data.materials)):o.data.materials[i]=m
    if not o.data.materials:o.data.materials.append(m)
def relocate(o,col):
    if col not in list(o.users_collection):
        for c in list(o.users_collection):c.objects.unlink(o)
        col.objects.link(o)
for o in oldparts:
    m=o.matrix_world.copy();o.parent=None;o.matrix_world=m
    key=o.name
    paint=anthra
    if key=='PV2 / Chassis':
        paint=lower;chassis=o
        for p in o.data.vertices:
            if p.co.y<-79:p.co.y-=15.47*min(1,(-79-p.co.y)/49)
        o.data.update()
    if key=='PV2 / Grip frame':paint=jet;bodygrip=o
    if key.startswith('SM_PitViper'):
        paint=jet;grip=o
        for face in o.data.polygons:face.use_smooth=True
        o.data.set_sharp_from_angle(angle=.74)
        for mod in list(o.modifiers):o.modifiers.remove(mod)
        o.modifiers.new('Even panel normals','WEIGHTED_NORMAL').keep_sharp=True
    if key.startswith(('PV2 / Magazine','PV2 / Grip frame','SM_PitViper','Rakers')):relocate(o,hand)
    if key.startswith('Rakers'):paint=rib
    if key.startswith(('PV2 / Trigger','VB / Bow','VB / Polish','Grip accent','VB / Satin separation')):
        paint=orange
        if key.startswith('VB / Bow outline'):paint=indicator
    if key.startswith(('PV2 / Safety','PV2 / Skeleton hammer','VB / Thumb','VB / Wing grooves','R4 / Satin paddle','VB / Diamond reflection','VB / Pivot stain','VB / Concentric pivot','VB / Rear inlay')):paint=brushed
    if key=='PV2 / Grip safety':paint=brushed
    if key.startswith(('VB / Wing grooves','VB / Pivot sleeve','VB / Thumb bevel')):paint=alloy
    if key.startswith(('VB / Jade','VB / Light falloff','VB / Top inlay')):paint=indicator
    if key.startswith(('VB / Fibre','VB / Thin shoe','VB / Window','VB / Jade','VB / Light falloff','VB / Housing','VB / End key','VB / Dark core','VB / Micro ridges','VB / Satin track','VB / Top inlay')):
        o.location.y-=7.5
    putmat(o,paint)
    if key.startswith('VB / Polished looping') and len(o.data.materials)>=4:
        o.data.materials[1]=indicator;o.data.materials[3]=brushed
    if key.startswith(('PV2 / Slide and sights / Seat','VB / Stud brushed surround','VB / Index stud')):putmat(o,brushed)
    if key.startswith('VB / Pivot stain') and len(o.data.materials)>2:o.data.materials[1]=alloy
    if key.startswith('PV2 / Magazine shoe'):putmat(o,anthra)
bpy.context.view_layer.update()
# Rear sight from the repaired game-art shell; retain its open notch and independent lower heels.
reference=np.load(old/'Game_R5/SlideRepair_R2/repair.npz')
rv=reference['v'];rt=reference['t']
adj=[[] for p in rv]
for a,b,c in rt.tolist():
    adj[a].extend([b,c]);adj[b].extend([c,a]);adj[c].extend([a,b])
visited=set()
for i in range(len(rv)):
    if i in visited:continue
    group=set([i]);Q=[i];visited.add(i)
    while Q:
        for j in adj[Q.pop()]:
            if j not in visited:visited.add(j);group.add(j);Q.append(j)
    g=sorted(group)
    if rv[g,1].min()<17 or len(g)<10:continue
    ref={k:h for h,k in enumerate(g)}
    mask=np.isin(rt[:,0],g)
    o=poly('Viper   /   rear saddle',rv[g].tolist(),[[ref[k] for k in t] for t in rt[mask].tolist()],anthra,frame)
    o.data.materials.append(pure);o.data.materials.append(brushed)
    for f in o.data.polygons:
        f.use_smooth=True
        if f.center.z>36.88 and f.center.y<39.4-.62*(f.center.z-37):f.material_index=1
        elif f.center.z<36.9:f.material_index=2
    o.data.normals_split_custom_set(reference['n'][mask].reshape(-1,3).tolist())
# A continuous, opaque graphic casing. T is a station along the silhouette;
# the bands follow a shared position field so their edges cross every bevel cleanly.
def loft(name,profile,samples,ma,fn,be=.11):
    vv=[];ff=[];n=len(profile)
    for i,t in enumerate(samples):
        vv+= [fn(t,x,z) for x,z in profile]
        if i:
            for j in range(n):
                a=(i-1)*n+j;b=(i-1)*n+(j+1)%n
                ff.append((a,a+n,b+n,b))
    ff.extend([tuple(range(n)),tuple(reversed(range(len(vv)-n,len(vv))))])
    return poly(name,vv,ff,ma,cover,be)
section=[(-10.73,12.61),(10.73,12.61),(11.64,13.27),(11.64,15.02),(11.64,30.88),(11.64,32.0),(9.29,35.44),(7.16,36.875),(-7.16,36.875),(-9.29,35.44),(-11.64,32.),(-11.64,30.88),(-11.64,15.02),(-11.64,13.27)]
grooves=[-136.8+6.38*i for i in range(10)]+[6.1,12.08,18.06]
stations=[(-148.23,0.),(-142.,0.)]
for y in grooves:
    stations += [(y-1.74,0),(y-1.26,.68),(y+.37,.68),(y+1.49,0)]
stations += [(28.,0),(47.,0),(55.6,0),(59.48,0)]
def envelope(step,x,z):
    y,groove=step
    scale=min(1.,max(0.,(y+148.23)/9),max(0.,(29-y)/8))
    rake=min(z-12.61,19.4)*.455*scale
    if y>55.59:rake+=(y-55.6)*min(1.,max(0.,z-15.)/20.)
    return (x-math.copysign(groove if abs(x)>10.9 and z<32.01 else 0,x),y-rake,z)
shell=loft('Whiteout   /   continuous upper',section,stations,ivory,envelope,.123)
# Separate colour break at the covered nose; no exposed liner or protruding tube.
cap_profile=[(-10.55,12.61),(10.55,12.61),(11.64,14.03),(11.64,31.99),(9.30,35.44),(7.18,36.88),(-7.18,36.88),(-9.3,35.44),(-11.64,31.99),(-11.64,14.03)]
def nose(y,x,z):
    amount=max(0.,(-y-163.)/11.4)
    return (x,y+max(0.,17.53-z)*amount*.697,z)
hood=loft('Whiteout   /   closed front wrap',cap_profile,[-174.4,-163.,-148.48],pure,nose,.385)
loft('Front   /   narrow reveal',cap_profile,[-148.65,-148.10],anthra,lambda y,x,z:(x*.983,y,24+(z-24)*.98),.035)
# Shadowed end and concentric cosmetic bevels; a closed surface, purely visual.
def coin(y,x,z,r,h,ma,n=80,b=.06,name='Crown'):
    co=dot(name,1,0,0,0,r,h,ma,cover,n,b)
    co.rotation_euler.z=-pi/2;co.location=(x,y,z)
    return co
for y,z,r,h,m in [(-174.29,26.,7.92,.29,brushed),(-174.5,26.,7.48,.16,alloy),(-174.6,26.,7.09,.128,anthra),(-174.7,26.,6.26,.13,brushed),(-174.81,26.,5.85,.06,cavity),(-173.97,15.53,1.51,.14,brushed)]:
    if z>20:coin(y,0,z,r,h,m)
# Crown markings are aligned to the continuous clean top.
def top(name,path,z,h,ma,col=details,be=.0):
    o=side(name,path,z,h,ma,1,col,be)
    o.matrix_world=Matrix(((0,1,0,0),(0,0,1,0),(1,0,0,0),(0,0,0,1)))
    return o
for s in [1,-1]:
    for j in range(2):
        yc=-163.21+j*5.99
        side('Front slash / alloy bevel',slot(yc,24.45,3.55,10.304,.407),11.59,.117,tin,s,details,.046)
        side('Front slash / shadow lip',slot(yc,24.45,3.11,9.84,.407),11.681,.088,brushed,s,details,.04)
        side('Front slash / dark recess',slot(yc,24.45,2.51,9.35,.407),11.763,.029,shadow,s)
    top('Pair of recessed crest marks',slot(s*3.395,-162.35,4.3,12.2,0,1.24),36.831,.096,brushed,cover,.035)
    top('Pair of recessed crest marks / ink',slot(s*3.395,-162.35,3.58,11.31,0,1.075),36.918,.024,cavity,cover)
# Graphics: side window is deep smoked on one face, covered with an ivory inspection pad on the other.
for s in [-1,1]:
    center=(34.3,23.82)
    path=roundp([(17.85,31.53),(49.83,31.53),(51.29,30.15),(51.29,20.72),(48.05,20.72),(45.27,16.52),(25.45,16.52),(23.78,17.28)],1.14)
    def plate(title,a,b,h,k,ma,be=.05):
        return side(title,inset(path,*center,a,b),h,k,ma,s,screen,be)
    plate('Rear window / fine reveal',1,1,11.58,.244,shadow)
    plate('Rear window / black nickel',.988,.966,11.78,.46,brushed,.154)
    plate('Rear window / charcoal',.956,.91,12.16,.183,anthra)
    cy=35.72
    for k,(w,h,m) in enumerate([(19.95,11.15,shadow),(19.24,10.74,brushed),(18.56,9.93,tin),(18.22,9.54,glassrim),(17.21,9.,cavity),(16.63,8.36,smoke)]):
        side('Optic-black recess   /   %02d'%k,slot(cy,24.72,w,h,0,1.83),12.308+k*.081,.106,m,s,screen,.046)
    for j in range(3):side('Window fine tab',slot(48.34,25.5-.93*j,3.36,.562,0,.105),12.33,.119,tin,s,screen,.04)
    def triangle(y,z,r,ma,x,base):
        pts=[(s*x,y+r*sin(k*2*pi/3),z+r*cos(k*2*pi/3)) for k in range(3)]
        piping('Index   /   triangle',pts,.102,ma,details,True)
        if base:side('Index / slash',slot(y,z,.25,1.1,.0),x-.015,.036,ma,s)
    triangle(22.78,28.34,1.36,lemon,12.39,True)
    triangle(-152.72,15.96,1.64,anthra,11.703,False)
    dot('Index / micro-point',s,-151.9,29.655,11.617,.58,.123,lemon)
    side('Data line   /   orange arrow',[(-23.,14.78),(-20.17,14.78),(-20.17,17.61)],11.61,.064,orange,s)
    side('Data line   /   arrow',[(-79.45,30.69),(-76.82,30.69),(-76.82,28.05)],11.61,.064,orange,s)
    side('Data line   /   marker',[(-6.75,27.4),(-5.4,29.92),(-4.03,27.4)],11.61,.076,gold,s)
    triangle(-5.4,28.17,1.8,anthra,11.707,True)
    textline('DEB-01',s,11.715,-10.495,16.59,16.55)
    for j in range(17):
        h=2.1 if j%5==0 else (1.42 if j%2==0 else .91)
        side('Ticks   /   grey',slot(-75.65+j*.89,14.68+h*.5,.123,h,0,.025),11.619,.061,anthra,s)
    for j in range(6):
        side('Vertical check',slot(-9.6-j*.49,28.51,.24,1.8),11.602,.082,lemon if j==0 else brushed,s)
    textline('PV    //    SERIES    02',s,11.717,-18.5,28.945,9.2,brushed)
    textline('DESIGN   STANDARD',s,11.717,-18.5,27.716,9.2,brushed)
    for j in range(4):
        side('Inspection slashes',slot(-159.41+j*.75,8.32,.343,2.89,-.55),12.051,.05,shadow,s)
    textline('//  LONG-RANGE TARGET SPEC  //',s,12.055,-55.2,9.12,43.1,anthra)
    textline('P I T   V I P E R    /    2 0 1 1',s,12.055,-144.39,8.32,19.5,anthra)
    for j in range(4):
        side('Diagonal ticks / frame',slot(-32.58+j*.903,3.02,.51,2.89,-.624),12.044,.047,anthra,s)
    # Small triangular orange index aligned with graphic field.
    for j in range(4):
        side('Slide stop   /  fluting',slot(1.321,4.83+j*.834,10.654,.365,.025),14.46,.211,brushed,s,details,.061) if s==1 else None
    # Fine brushed metal accent on side of the optic cluster.
    for j in range(2):
        dot('Glass trim fastener',s,25.286,19.43+.91*j,12.312,.27,.061,brushed)
# Upper spine, aligned to external artwork.
top('Rear top   /   marking pad',slot(0,-30.2,12.6,37.9,0,1.5),36.832,.142,tin,details,.067)
top('Rear top   /   whitened inset',slot(0,-30.2,11.99,37.31,0,1.22),36.951,.066,pure)
for j in [-1,1]:top('Rear top   /   longitudinal tick',slot(j*5.32,-30.2,.196,29.2),37.011,.025,brushed)
for j in range(4):top('Rear top   /   hash',slot(0,-16-j*.91,4.75,.438,-.28,.12),37.011,.043,orange if j==0 else anthra)

# Continuous angular panel outlines and fine, non-crested dotted texture.
def sample(ob,y,z,s):
    hit=ob.ray_cast(Vector((s*60.,y,z)),Vector((-s,0.,0.)))
    return abs(hit[1].x) if hit[0] else 0.
def gripxy(u,v):
    return 40-(v+59)*.34+u,v+.224*u
def project(u,v,s):
    y,z=gripxy(u,v)
    x=sample(grip,y,z,s)
    return (s*x,y,z)
def inside(poly,u,v):
    ok=False
    for (x0,y0),(x1,y1) in zip(poly,poly[1:]+poly[:1]):
        if (y0>v)!=(y1>v) and u < x0+(x1-x0)*(v-y0)/(y1-y0):ok=not ok
    return ok
def rim(path,s,amt,r,ma):
    points=[]
    for p,q in zip(path,path[1:]+path[:1]):
        count=max(1,int((Vector(p)-Vector(q)).length/.37))
        for k in range(count):
            ox,oy,oz=project(*Vector(p).lerp(Vector(q),k/count),s)
            if abs(ox)>7:points.append((ox+amt*s,oy,oz))
    if len(points)>3:piping('Graphite   /   panel border',points,r,ma,hand,True)
panels=[
    [(-17.2,-33.1),(-11.75,-31.62),(10.01,-32.15),(14.2,-41.91),(10.7,-51.33),(5.94,-53.72),(-12.95,-40.32)],
    [(-18.01,-40.55),(-13.,-43.12),(2.87,-54.21),(2.07,-61.67),(9.16,-70.3),(10.8,-80.81),(7.41,-85.74),(-15.68,-85.21),(-18.55,-81.56)],
    [(5.16,-55.45),(10.62,-54.46),(15.14,-50.6),(15.,-78.3),(12.45,-78.3),(11.82,-68.97),(4.47,-60.38)]]
rng=random.Random(62)
for s in [-1,1]:
    cloud=[];tri=[];tone=[]
    for i,loop in enumerate(panels):
        contour=roundp(loop,1.6)
        rim(contour,s,.086,.638,shadow);rim(contour,s,.304,.373,brushed)
    for j in range(40):
        for k in range(-15,15):
            u=k*1.64+.82*(j%2);v=-31.69-j*1.442
            if not any(inside(p,u,v) for p in panels[:2]):continue
            if (u+2.98)**2+(v+76.6)**2<27.8:continue
            x,y,z=project(u,v,s)
            if abs(x)<8.5:continue
            loop=[(u+.713*cos(i*pi/4),v+.713*sin(i*pi/4)) for i in range(8)]
            pts=[project(a,b,s) for a,b in loop]
            if any(abs(a)<8.4 or abs(a-x)>.74 for a,b,c in pts):continue
            n=len(cloud)
            cloud.extend((a+s*.027,b,c) for a,b,c in pts)
            cloud.extend((x+(a-x)*.604+s*.19,y+(b-y)*.604,z+(c-z)*.604) for a,b,c in pts)
            for l in range(8):
                a,b=n+l,n+(l+1)%8
                tri.append((a,b,b+8,a+8)[::s]);tone.append(0)
            tri.append(tuple(range(n+8,n+16))[::s]);tone.append(1 if rng.random()<.84 else 2)
    part=poly('Graphite   /   uniform grip dots',cloud,tri,jet,hand)
    part.data.materials.append(rib);part.data.materials.append(anthra)
    for f,idx in zip(part.data.polygons,tone):f.material_index=idx;f.use_smooth=len(f.vertices)==4
    y,z=gripxy(-2.98,-76.6)
    for y,z,r,x in [(y,z,4.52,sample(grip,y,z,s)),(26.2,-1.54,4.07,sample(bodygrip,26.2,-1.54,s))]:
        if z>-5:x=max(x,15.33,sample(chassis,y,z,s)+.14)
        if x<8:continue
        for i,(off,ratio,ma,h) in enumerate([(-.31,1,shadow,.51),(.153,.93,alloy,.291),(.435,.853,brushed,.246),(.66,.514,tin,.088),(.726,.413,cavity,.078)]):
            dot('Grips / inset disk',s,y,z,x+off,ratio*r,h,ma,hand,56,min(.123,h*.36))
    def heelband(y0,y1,thick,bias,ma):
        vv=[];ff=[]
        for j in range(125):
            y=y0+(y1-y0)*j/124
            z=-104.47+.224*(y-21.8)+bias+3.16*min(1.,max(0.,(y-35.)/6.5))
            ht=thick*(.51+.49*min(1,j/7,(124-j)/8))
            row=[]
            for t in [-.5,.5]:
                yy=y+t*ht*.39;zz=z+t*ht;x=sample(bodygrip,yy,zz,s)
                if x>5:row.append((s*(x+.21),yy,zz))
            if len(row)==2:
                n=len(vv)
                if n>0:ff.append((n-2,n,n+1,n-1)[::s])
                vv+=row
        if ff:poly('Grip   /   two-tone heel',vv,ff,ma,hand)
    heelband(22.4,69.4,1.35,-.94,lemon);heelband(56.17,83.7,.93,-5.01,orange)
# Raised lower lands in the same ivory, graphite and citron artwork.
loft('Chine   /   undercut bed',[(-8.7,-4.47),(8.7,-4.47),(9.52,-2.07),(-9.52,-2.07)],[-161.15,-65.96],brushed,lambda y,x,z:(x,y,z),.18)
for h in range(11):
    y=-160.4+8.57*h
    loft('Chine   /   segmented land',[(-8.35,-6.36),(8.35,-6.36),(10.53,-4.09),(10.53,-2.36),(-10.53,-2.36),(-10.53,-4.09)],
         [y,y+6.89],rail,lambda yy,x,z:(x,yy,z),.24)
# Sparse silk-screen flecks and brushed scuffs, restricted to clear planes.
for s in [1,-1]:
    fleck=[];faces=[]
    for j in range(680):
        y=rng.uniform(-78.42,1.1);z=rng.uniform(13.45,31.7)
        if z<18.7 and (y<-58.1 or y>-22.9) or z>26 and y>-25:continue
        if j%11:
            if min(z-13.45,31.7-z)>3.1:continue
            r=rng.uniform(.007,.038);u=r*.52;v=r*.85
        else:
            r=rng.uniform(.021,.051);u=rng.uniform(.07,.511);v=u*rng.uniform(-1,1)
        h=len(fleck)
        fleck.extend([(s*11.648,y-u,z-v),(s*11.648,y+.025,z-r),(s*11.648,y+u,z+v),(s*11.648,y-.025,z+r)])
        faces.append(tuple(range(h,h+4))[::s])
    poly('Mineral grain / hairlines',fleck,faces,tin,details)
    # Glossy status window with inset data tab and two tiny line gauges.
    side('Rear tab / aperture',slot(48.37,24.52,4.67,5.32,0,.57),12.328,.026,glassrim,s,details)
    for p in range(2):dot('Window   /   keeper',s,49.89,29.11-p*8.03,12.35,.352,.089,tin,details,20,.028)
# Source scene remains standalone: convert lettering to editable outlines without a system-font link.
bpy.context.view_layer.update()
dep=bpy.context.evaluated_depsgraph_get()
for o in list(details.objects):
    if o.type!='FONT':continue
    em=bpy.data.meshes.new_from_object(o.evaluated_get(dep),depsgraph=dep)
    item=obj(o.name+' / outlined',em,details)
    item.matrix_world=o.matrix_world.copy()
    bpy.data.objects.remove(o,do_unlink=True)
bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
world=bpy.data.worlds.new('Reflector');sc.world=world;world.use_nodes=True
bg=world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.128,.145,.17,1);bg.inputs[1].default_value=.57
center=Vector((0.,-43.24,-34.43))
def look(ob,p,focus):
    ob.location=p;ob.rotation_euler=(Vector(focus)-Vector(p)).to_track_quat('-Z','Y').to_euler()
def area(name,p,w,h,power,rgb):
    l=bpy.data.lights.new(name,'AREA');l.shape='RECTANGLE';l.size=w;l.size_y=h;l.energy=power;l.color=rgb
    look(obj(name,l,studio),p,center)
for s in [1,-1]:
    area('Soft key',(199*s,-119,201),248,105,628000,(1.,.993,.97))
    area('Strip   /   silver edge',(75*s,231,69),58,299,645000,(1.,.971,.93))
    area('Low fill',(133*s,-85,-195),255,53,198000,(.722,.812,.98))
    area('Nose softbox',(53*s,-257,42),48,191,302000,(.92,.97,1.))
    area('Pin highlight',(207*s,-72,21),85,11,44600,(1.,1.,1.))
    area('Diffuse reflection',(273*s,-66,-18),177,190,183000,(.978,.994,1.))
area('Overhead',(9,29,278),316,81,432000,(.985,1.,1.))
sc.render.engine='CYCLES'
sc.cycles.samples=24;sc.cycles.use_denoising=True;sc.cycles.max_bounces=4
sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.038
sc.render.film_transparent=True;sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGBA';sc.render.resolution_percentage=100
sc.view_settings.view_transform='Khronos PBR Neutral'
sc.view_settings.exposure=-.5;sc.view_settings.gamma=1.09
def camera(name,focus,offset,span,res,twist=0,rot=None):
    d=bpy.data.cameras.new(name);d.type='ORTHO';d.ortho_scale=span;d.clip_end=5000
    o=obj(name,d,cameras);look(o,Vector(focus)+Vector(offset),focus)
    if twist:o.rotation_euler=(o.rotation_euler.to_quaternion()@Quaternion((0,0,1),twist)).to_euler()
    if rot:o.rotation_euler=rot
    o['art_size']=list(res);return o
port=camera('Port',center,(410,0,0),284,(3600,2220))
camera('Reverse',center,(-410,0,0),284,(2940,1814))
camera('Crown',center,(0,0,420),284,(3100,565),rot=(0,0,pi/2))
camera('Front',center,(0,-460,0),170,(510,1590))
hero=camera('Hero',center+Vector((0,0,15.5)),(490,-214,157),286,(3330,2410),-.115)
camera('FrontDetail',(0,-132.4,20.2),(275,-251,146),102,(1710,1070),-.12)
camera('PanelDetail',(8,15.5,23),(366,88,79),80,(1710,1070),.044)
camera('GripDetail',(7,39,-53),(405,-117,108),113,(1710,1070),-.22)
camera('Back',(-4,-43,-31),(-470,235,101),290,(2670,1850),.164)
sc.camera=hero
sc.render.resolution_x=3330;sc.render.resolution_y=2410
for o in list(studio.objects)+list(cameras.objects):o.hide_set(True)
for scr in bpy.data.screens:
    for a in scr.areas:
        if a.type=='VIEW_3D':
            v=a.spaces.active
            v.clip_start=.02;v.clip_end=5000;v.overlay.show_overlays=False
            v.shading.type='SOLID';v.shading.color_type='MATERIAL';v.shading.show_cavity=True
            v.region_3d.view_rotation=hero.rotation_euler.to_quaternion();v.region_3d.view_location=center+Vector((0,0,14))
            v.region_3d.view_distance=253;v.region_3d.view_perspective='ORTHO'
sc['edition']='PIT VIPER 2011  /  DEB-01  /  CONCEPT 02 · R1'
sc['note']='Display maquette. White ceramic, citron, vermilion. Original R5 grip and sight base.'
notes=bpy.data.texts.new('READ ME')
notes.write('FPSGAME  |  Viper 2011 — DEB-01   /   Concept 02   /   R1\nUnitless, nonfunctional exterior art for a game. F12 shows the painted stripes in Cycles.\nBased on D_U · Low Poly TTI JW4 Pit Viper 2011 (CC BY 4.0)\nhttps://sketchfab.com/3d-models/low-poly-tti-jw4-pit-viper-2011-2daaf7fe78604ee7941a4ad5fd4d0153\nhttps://creativecommons.org/licenses/by/4.0/\nFPSGAME adaptations include new housing, surface artwork, furniture and display scene.\nDEB-01 is the provisional drawing code from the supplied art reference.')
if 'draft' in sys.argv:
    sc.cycles.samples=7
    sc.render.resolution_x=1690;sc.render.resolution_y=1042;sc.camera=port
    sc.render.filepath=str(art/'Study.png')
    bpy.ops.render.render(write_still=True)
    print('DEB01',sc.render.filepath)
else:
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/'PV2011_DEB01_Concept_R1.blend'),compress=True,relative_remap=False)
    print('DEB01 scene saved',flush=True)
