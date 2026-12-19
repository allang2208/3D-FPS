"""A nonfunctional, stylised exterior prop. Coordinates refer only to pixels in the supplied painting."""
import bpy, bmesh, json, sys, math, struct, os
from math import sin,cos,pi
from mathutils import Vector, Matrix
from pathlib import Path
import numpy as np
base=Path(__file__).resolve().parents[2]
out=base/'Work'/Path(__file__).parent.name
art=out/'Art'
review=out/'Review'
C=bpy.context
S=C.scene
bpy.ops.wm.read_factory_settings(use_empty=True)
S=C.scene
S.unit_settings.system='NONE'
collections={}
shells=[]
# palette indexes 0 titanium, 1 graphite, 2 shadow, 3 grip, 4 inset, 5 pewter, 6 sheen, 7 velvet, 8 score
palette=[(.39,.37,.352,.32,1),(.14,.132,.128,.42,.89),(.06,.058,.059,.46,.85),(.021,.02,.021,.5,0),(.013,.013,.014,.46,0),(.5,.455,.395,.32,1),(.23,.218,.21,.33,1),(.004,.004,.005,.75,0),(.035,.033,.03,.42,.86)]
palette.extend([(.21,.012,.009,.33,.3),(.018,.018,.019,.52,.05)])
mats=[]
for i,(r,g,b,rough,met) in enumerate(palette):
    m=bpy.data.materials.new('Preview %02d'%i)
    m.diffuse_color=(r,g,b,1)
    m.roughness=rough
    m.metallic=met
    m.use_nodes=True
    n=m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Base Color'].default_value=(r,g,b,1)
    n.inputs['Metallic'].default_value=met
    n.inputs['Roughness'].default_value=rough
    mats.append(m)

def section(s,a):
    global group,atlas
    group=s
    atlas=a
    if s not in collections:
        co=bpy.data.collections.new(s)
        S.collection.children.link(co)
        collections[s]=co
def active(o):
    if C.view_layer.objects.active: C.view_layer.objects.active.select_set(False)
    C.view_layer.objects.active=o
    o.select_set(True)
def make(label,points,polys,paint=0,b=0,segs=3):
    mesh=bpy.data.meshes.new(label)
    mesh.from_pydata(points,[],polys)
    mesh.update()
    ob=bpy.data.objects.new(label,mesh)
    collections[group].objects.link(ob)
    ob['finish']=paint
    ob['atlas']=atlas
    ob['w']=b
    ob['cuts']=segs
    ob.data.materials.append(mats[paint])
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00005)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    shells.append(ob)
    return ob
def path(*pts,N=8):
    data=[]
    for p in pts:
        if len(p)==2: data.append(p)
        else:
            x,y=data[-1]
            a,b,c,d,u,v=p
            for i in range(1,N+1):
                t=i/N
                s=1-t
                data.append((x*s**3+3*a*s*s*t+3*c*s*t*t+u*t**3,y*s**3+3*b*s*s*t+3*d*s*t*t+v*t**3))
    return data
def ring(x,y,r,count=48):
    return [(x+r*cos(t*2*pi/count),y+r*sin(t*2*pi/count)) for t in range(count)]
def bridge(label,layers,p=0,b=0,n=3,loop=False):
    cnt=len(layers[0])
    end=(len(layers)-1)*cnt
    faces=[] if loop else [list(range(cnt))[::-1],list(range(end,end+cnt))]
    for j in range(len(layers) if loop else len(layers)-1):
        a=j*cnt
        c=(j+1)%len(layers)*cnt
        for i in range(cnt):
            h=(i+1)%cnt
            faces.append((a+i,a+h,c+h,c+i))
    return make(label,[v for layer in layers for v in layer],faces,p,b,n)
def slab(name,pts,y1,y2,p=0,b=0,n=3):
    return bridge(name,[[(x,y,-z) for x,z in pts] for y in (y1,y2)],p,b,n)
def extr(name,pts,d,p=0,b=0,n=3): return slab(name,pts,-d,d,p,b,n)
def band(name,pts,x1,x2,p=0,b=0,n=3):
    return bridge(name,[[(x,y,-z) for y,z in pts] for x in (x1,x2)],p,b,n)
def panel(name,pts,z1,z2,p=0,b=0,n=3):
    return bridge(name,[[(x,y,-z) for x,y in pts] for z in (z1,z2)],p,b,n)
def cut(a,b):
    active(a)
    mod=a.modifiers.new('Sculpt','BOOLEAN')
    mod.operation='DIFFERENCE'
    mod.object=b
    mod.solver='EXACT'
    bpy.ops.object.modifier_apply(modifier=mod.name)
    shells.remove(b)
    bpy.data.objects.remove(b,do_unlink=True)
def clean(o):
    me=o.data
    bm=bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.003)
    bmesh.ops.dissolve_limit(bm,angle_limit=.00028,verts=list(bm.verts),edges=list(bm.edges))
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(me)
    bm.free()
    me.update()
def bevel(o):
    active(o)
    clean(o)
    if o['w']>0:
        m=o.modifiers.new('Rolled highlight','BEVEL')
        m.width=o['w']; m.segments=min(o['cuts'],1 if o.name.startswith(('01.07   Dark','01.04','01.08','01.09')) else (2 if o['w']<.82 else 4));m.limit_method='ANGLE';m.angle_limit=.98 if o.name.startswith(('03.07','05.03','05.04','05.05')) else .38
        m.use_clamp_overlap=False
        m.harden_normals=False
        m.miter_outer='MITER_SHARP'
        bpy.ops.object.modifier_apply(modifier=m.name)
    me=o.data
    me.update()
    me.set_sharp_from_angle(angle=math.radians(46))
    for f in me.polygons:f.use_smooth=True
    wm=o.modifiers.new('Surface continuity','WEIGHTED_NORMAL')
    wm.keep_sharp=True;wm.weight=55
    bpy.ops.object.modifier_apply(modifier=wm.name)
    m=o.modifiers.new('Freeze topology','TRIANGULATE')
    m.quad_method='BEAUTY'
    m.ngon_method='BEAUTY'
    m.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=m.name)
    me=o.data
    me.update()
    me.name=o.name
def profile(top,side,mid,bot,shoulder,foot):
    return [(-top,mid),(top,mid),(side,shoulder),(side,foot),(side-5,bot),(-side+5,bot),(-side,foot),(-side,shoulder)]

# V1 -> V2. Retain the old curved inlay mesh and trim discs in the new art pass.
# Everything in this scene is closed scenery, with opaque fills behind shallow recesses.
def piece_from_master(prefix, label, bounds, paint):
    src=base/'Work/DesertEagleArt20261216/Art/ArgentWing_V1.blend'
    if not src.is_file():src=Path(os.environ['AW_LEGACY_MASTER'])
    with bpy.data.libraries.load(str(src),link=False) as (old,new):
        new.objects=[next(k for k in old.objects if k.startswith(prefix))]
    orig=new.objects[0]
    verts=np.array([v.co[:] for v in orig.data.vertices])
    uv=(verts-verts.min(axis=0))/np.ptp(verts,axis=0)
    uv[:,0]=1-uv[:,0];uv[:,1]=1-uv[:,1]
    lo=np.array(bounds[0]);hi=np.array(bounds[1])
    mesh=make(label,(lo+uv*(hi-lo)).tolist(),[list(f.vertices) for f in orig.data.polygons],paint)
    mesh['source']='V1 / '+prefix
    bpy.data.objects.remove(orig,do_unlink=True)
    return mesh

def roundpoly(pts,r,n=4):
    outp=[]
    for i,(x,y) in enumerate(pts):
        p=Vector((x,y));left=Vector(pts[i-1])-p;right=Vector(pts[(i+1)%len(pts)])-p
        rr=min(r,left.length*.438,right.length*.438)
        a=p+left.normalized()*rr;b=p+right.normalized()*rr
        for j in range(n+1):
            t=j/n;outp.append(tuple((1-t)**2*a+(2*t-2*t*t)*p+t*t*b))
    return outp
def scaled(p,k):
    a=np.array(p);c=a.mean(0)
    return (c+(a-c)*k).tolist()
def pill(a,b,r,n=12):
    alpha=math.atan2(b[1]-a[1],b[0]-a[0])
    return [(p[0]+r*cos(alpha+pi*(i/n+f)),p[1]+r*sin(alpha+pi*(i/n+f))) for p,f in [(a,.5),(b,-.5)] for i in range(n+1)]
def badge(name,x,y,r,d,z,side,col=6,segments=36):
    return bridge(name,[[(u,side*dep,-v) for u,v in ring(x,y,r*k,segments)] for dep,k in [(d,1),(z-.65,1),(z,.88),(z+.40,.58),(z+.52,.14)]],col,.12,2)
def flat(name,x,y,r,d,z,side,col,b=.38,n=32):
    return slab(name,ring(x,y,r,n),side*d,side*z,col,b,3)

section('01   /   Satin upper shell',0)
piece_from_master('01.02   Shadow roll','01.01   Smoked inset',[(337,-37,-303),(474,37,-223.6)],6)
# Side contour, broad bevel planes and return at the shoulder
foundation=band('01.02   Long brushed panel',[(-36,271),(36,271),(45,290),(45,324),(40,330),(-40,330),(-45,324),(-45,290)],149.5,483,0,1.1,3)
cut(foundation,extr('Trim',[(328,260),(469,260),(469,271),(461,287),(454,290),(353,290),(342,279),(328,277)],58))
cut(foundation,extr('Stepped edge',[(350,324),(386,324),(389,339),(346,339)],65))
flank=band('01.03   Shoulder',profile(26,45,216.8,330,255,323),470,710,0,.82,3)
cut(flank,extr('Taper',[(575,187),(743,187),(743,367),(722,367),(687,248),(665,226),(596,226),(575,217)],75))
cut(flank,extr('Seam',[(450,283),(483.2,283),(483.2,349),(450,349)],53))
# angle panels with a continuous shadow line beneath
for s in (-1,1):
    for k in range(13):
        x=483.7+14.05*k
        top=259.1 if k not in (7,8,9,10,11,12) else 299
        if k==12:top=290
        off=(top-255)*.254
        pts=[(x+off,top),(x+off+7.5,top),(x+24,319.3),(x+16.5,319.3)]
        cut(flank,slab('Score',pts,s*40.75,s*66))
        slab('01.04   Oblique shadow %02d'%k,scaled(pts,.982),s*40.2,s*41.15,2,.26,2)
# overlap well inside the skin
extr('01.05   Inset underlay',[(455,291),(473,253),(499,274),(495,323),(444,320)],39.7,1,.9)
# horizontal face ahead of the tinted shoulder
cap=band('01.06   Facet',[(-28,233),(28,233),(43,242),(43,272),(45,282),(45,291),(34,327),(21,342),(-21,342),(-34,327),(-45,291),(-45,282),(-43,272),(-43,242)],69.5,392,0,.41,3)
cut(cap,extr('Trim',[(149.1,274),(390,274),(410,244),(410,379),(118,379),(118,331),(149.1,331)],62))
cut(cap,extr('Bevel',[(25,281),(67,281),(95.5,351),(30,362)],72))
cut(cap,extr('Swept',[(311,205),(413,205),(413,277),(346,277),(365,267),(377,253),(377,237),(367,233),(311,233)],55))
extr('01.07   Slender reveal',[(142,268),(354,268),(357,287),(211,310),(204,329),(142,329)],36,8,.9)
extr('01.07   Heel shadow',[(101,321),(170,321),(170,330),(101,330)],29.5,8,.62)
for side in (-1,1):
    for k,(left,right) in enumerate([(86,100),(114,128),(159,189),(216,261),(282,321)]):
        shape=pill((left,side*27.4),(right,side*27.4),3.3,6)
        cut(cap,panel('Well',shape,224,243))
        panel('01.07   Dark inner facet',scaled(shape,.98),242.6,244,8,.26,2)
# Decorative insets on both sides end on a solid backing.
cavities=[pill((89.2,250),(97.3,264.4),5.1),pill((114,250),(122.6,264.4),5.25)]
for k in range(3):
    x=149.5+k*65.6
    poly=[(x-2,246.5),(x+60,246.5),(x+47,262.8),(x+10,262.8)]
    if k==1: poly=[(x+10,246.5),(x+45,246.5),(x+60,262.8),(x-2,262.8)]
    cavities.append(roundpoly(poly,6.35,5))
for s in (-1,1):
    for i,pts in enumerate(cavities):
        cut(cap,slab('Inset silhouette',pts,s*34.3,s*59))
        slab('01.08   Shadow lacquer '+str(i),scaled(pts,.985),s*33.5,s*34.62,8,.18,2)
        if i<2:slab('01.09   Pewter accent '+str(i),scaled(pts,.85),s*33.7,s*34.87,6,.18)
# closed octagon, annular inlay and matte centre
band('01.10   Octagonal face',[(-16,228.6),(16,228.6),(29.1,245),(29.1,282),(17,296),(-17,296),(-29.1,282),(-29.1,245)],68,89,6,.88,3)
piece_from_master('01.06   Inset surround','01.11   Pewter line',[(67.25,-20.65,-281.65),(70.25,20.65,-240.35)],0)
piece_from_master('01.06   Black enamel','01.12   Black enamel',[(66.65,-18.1,-279.1),(69.75,18.1,-242.9)],7)
# Reference top silhouette
section('02   /   Ridge and crest',0)
for i,(a,b) in enumerate([(71,163),(175,320),(334,393)]):
    panel('02.01   Upper facet '+str(i),[(a+3,-19),(b-3,-19),(b,-15),(b,15),(b-3,19),(a+3,19),(a,15),(a,-15)],225.4 if i!=2 else 226,234,6,1.3,3)
    if i<2:
        extr('02.02   Satin edge',[(a+1,227),(b-1,227),(b,231),(a,231)],22,0,.65,2)
extr('02.03   Small crown',[(82,223.5),(84,211),(88,206.1),(99.5,206.1),(119.5,220.7),(119.5,224)],7.1,2,1.05)
extr('02.04   Foot',[(82,222),(147,222),(152,226),(82,227)],12,1,.67)
panel('02.05   Scalloped top',[(471,-16),(559,-16),(590,-12),(590,12),(559,16),(471,16)],216,231,0,1.12,3)
extr('02.06   Rear plane',[(556,228),(624,227),(624,221),(660,223),(660,238),(568,239)],23,1,1)
for s in [-1,1]:
    slab('02.07   Rear fin',[(623,222),(642,205.5),(657.7,205.5),(660,228),(623,230)],s*7,s*27,1,.96,3)
extr('02.08   Rear notch',[(617,230),(626,220),(656,221),(662,232)],30,2,.9)
extr('02.09   Rounded tail',path((678,243),(688,248,699,255,719,247),(728,244,734,253,731,261),(719,273,711,279,710,306),(709,325),(690,326)),17.4,1,1.6,3)
for k in range(7):
    x=696+k*4
    v=249.3+math.sin(pi*k/6.)*1.12-.48*k
    extr('02.10   Tail rib',[(x,v),(x+2,v-.25),(x+2,v+5),(x,v+5)],17.6,2,.53,2)

section('03   /   Side plate',0)
for s in (-1,1):
    patch=path((577,253),(575,245,579,240,587,240),(650,240),(678,240,680,278,656,284),(590,294),(584,294,582,288,581,281))
    slab('03.01   Indented satin',patch,s*31,s*45.9,6,.84)
    slab('03.02   Graphite field',scaled(patch,.96),s*44,s*46.7,2,.49)
    plate=path((591,242),(648,242),(670,241,677,275,653,281),(637,285,615,273,592,263),(579,257,581,245,591,242))[:-1]
    slab('03.03   Pewter teardrop',plate,s*45,s*51.4,6,1.4,3)
    flat('03.04   Inset',647,263,12.2,50.2,52.2,s,8,.43)
    badge('03.05   Satin disc',647,263,10.55,51.4,53.4,s,0)
    slab('03.06   Slant',pill((640,257),(654,269),1.35,6),s*52.6,s*54.12,8,.24,2)
    slab('03.07   Angular relief',roundpoly([(582,257),(590,241),(612,251),(616,265),(586,262)],4.2,7),s*48,s*55.3,0,.65,3)
    flat('03.08   Burgundy enamel',611.4,282.5,2.65,46,47.22,s,9,.29,32)
    flat('03.09   Black enamel',594,282,2.7,46,47.23,s,8,.29,32)
section('04   /   Graphite body',1)
silhouette=path((117,329),(354,329),(355,325),(385,325),(390,329),(693,329),(692,302),(706,303),
 (709,333,721,328,739,332),(750,335,771,343,776,346),(776,354,772,358,765,357),
 (739,357,685,343,677,395),(674,411,677,429,689,460),
 (710,517,734,542,728,599),(719,613),(701,619),(569,619),(560,596),(554,568,539,514,523,467),
 (519,453,511,444,493,448),(476,452),(396,451),(390,446),(397,404,397,358,332,346),
 (118,346),N=11)
lower=extr('04.01   Sculpted lower',silhouette,32.8,1,1.66,3)
neg=path((406,405),(406,377,421,357,444,357),(486,357),(506,357,517,371,517,393),
 (517,417,500,439,474,439),(420,439),(410,439,406,432,406,422),N=11)
cut(lower,extr('Open contour',neg,65))
extr('04.02   Dark fillet',[(117,330),(348,330),(353,326),(384,326),(388,330),(706,330),(704,336),(340,336),(325,341),(117,341)],35.5,8,.73)
extr('04.03   Fine shadow line',[(118,331),(349,331),(324,341),(118,341)],36,1,.8)
extr('04.04   Rear ledge',path((689,309),(704,295),(715,324,715,328,740,333),(777,346),(774,354,770,356,762,356),(720,351,686,355,677,397),(661,400)),30,1,1.5)
extr('04.05   Polished crescent',path((467,351),(489,351),(514,386,496,427,466,432),(462,432),(482,403,484,376,467,351),N=12)[:-1],12.4,2,1.15,3)
# small layered field accents
for s in (-1,1):
    bridge('04.06   Lower matte panel', [[(x,y,-z) for x,z in roundpoly([(497,357),(496,339),(565,339),(570,332),(599,332),(595,357)],3,6)] for y in (s*32,s*38)],2,.32)
    slab('04.07   Brushed highlight',[(525,345),(574,345),(578,338),(595,338),(594,349),(591,353),(539,353)],s*36.7,s*39.6,0,.75)
    for j,(x,z,r) in enumerate([(401,363,10),(493,347,8.4),(525,427,9.3),(402,336,14)]):
        dep=[33,38,33,36][j]
        flat('04.08   Dark rim',x,z,r+1.13,30,dep+.8,s,8,.4)
        if j!=3:badge('04.09   Rounded silver accent',x,z,r,dep+.24,dep+3.6,s,0 if j==0 else 6)
        else:flat('04.10   Black disc',x,z,r-.2,dep,dep+1.5,s,1,.34)

section('05   /   Split inlays',1)
surround=path((536,364),(596,364),(604,364,606,357,607,344),(644,344),(647,344,650,347,652,356),
 (664,419),(679,424),(697,490,729,534,734,588),(734,598),(734,605,730,607,724,607),(708,607),(646,601,612,608,577,608),(566,608,563,603,561,594),(541,477),(538,465,537,448,536,439),(536,379))
# narrow back graphite ribbon
outer=path((539,378),(616,378),(659,412),(672,447),(699,514),(700,563),(705,597),
 (649,592,612,599,579,601),(559,501),(546,446))
zones=[[(549,385),(613,385),(648,413),(658,442),(628,478),(555,436)],
       [(634,481),(659,453),(678,507)],
       [(568,475),(670,537),(680,554),(697,562),(699,590),(655,585),(594,593)]]
for s in (-1,1):
    slab('05.01   Dark surround',surround,s*28,s*41,3,1.28,4)
    slab('05.02   Beaded panel',outer,s*39.5,s*43,3,1.07,3)
    for k,zone in enumerate(zones):
        edge=roundpoly(zone,6 if k!=2 else 5,7)
        slab('05.03   Recess '+str(k+1),edge,s*40,s*44.3,8,.32,3)
        slab('05.04   Edge '+str(k+1),scaled(edge,.974 if k!=1 else .938),s*43,s*45.25,3,.30,3)
        slab('05.05   Diamond grain '+str(k+1),scaled(edge,.922 if k!=1 else .78),s*44,s*45.85,4,.26,3)
    flat('05.06   Inset surround',691.5,544.8,9.1,40,44.8,s,6,.6)
    flat('05.07   Black disc',691.5,544.8,7.5,44,45.4,s,8,.3)
    flat('05.08   Satin circle',691.5,544.8,5.4,44.6,46,s,2,.39)
    flat('05.09   Hex accent',691.5,544.8,3.56,45.6,46.22,s,7,.13,6)
    strip=path((675,445),(686,443),(698,485,729,536,730,590),(721,598),(717,549,688,505,675,445),N=10)[:-1]
    slab('05.10   Edge grain',strip,s*38,s*42,10,.9)
extr('05.11   Curved spine',path((664,427),(677,425),(701,509,737,541,730,599),
    (716,597),(722,552,695,504,664,427),N=10)[:-1],32.7,3,1.55)
# V2.1: independently rounded profiles at each level of the lower silhouette.
# Edge rails are sculpted directly in the shape, without displacing the V2 inlays.
def curved_lip(name, levels, paint, count=8):
    rings=[]
    for z,left,right,radius,front,back,camber in levels:
        layer=[]
        for sign,side,r0,t0 in [(1,right,back,0),(1,left,front,90),(-1,left,front,180),(-1,right,back,270)]:
            xc=side+(r0 if side==left else -r0)
            yc=sign*(radius-r0)
            for i in range(count+1):
                a=math.radians(t0+90*i/count)
                x=xc+r0*cos(a);y=yc+r0*sin(a)
                falloff=1-(y/radius)**2
                layer.append((x,y,-z+camber*falloff))
        rings.append(layer)
    return bridge(name,rings,paint,0)
curved_lip('05.12   Cove  /  curved return',[
 (577,556.7,717,27.3,9,13,.35),
 (588.5,554.85,726.15,33.25,10.8,16,.44),
 (595,554.45,730.4,35.0,11.9,17.85,.5),
 (599,553.8,731.55,35.8,12,17.9,.45),
 (603,552.65,732.6,36.5,12.5,17,.51),
 (606,551.35,733.4,37.42,13.4,16.25,.54),
 (609.5,549.82,733.57,38.0,14.1,16.1,.56),
 (613,548.07,733.35,38.65,14.6,16.28,.56),
 (617,546.14,732.7,39.1,15.6,16.7,.48),
 (619.4,544.85,729.55,39.5,15.9,17.32,.46),
 (622.95,543.09,720.95,39.78,16.2,17.82,.36),
 (624.7,542.64,715.9,39.95,16.55,18.15,.30),
 (625.65,542.7,712.25,39.84,16.52,18.4,.24),
 (626.44,543.25,709.3,39.33,16.52,18.4,.18),
 (627.12,544.5,705.6,38.1,16.52,18.6,.10),
 (627.45,547.3,703,35.85,16,18.5,0)
],1,10)
curved_lip('05.13   Recess  /  lower light break',[
 (626.5,555,692,33.6,12,10,0),(627.86,554,692.2,34.2,12,10,0),
 (628.51,554.12,692.29,34,12,10,0),(629.18,555.4,691.83,33,12,10,0),
 (629.55,555.9,691.4,32,12,10,0),(633.5,555.9,691.4,32,12,10,0)
],8)
curved_lip('05.14   Foot  /  cushioned corners',[
 (631.18,546.55,690.4,33.67,14.2,10.4,0),(631.88,545,692.35,35.22,15,10.3,0),
 (632.8,543.6,693.37,35.99,15.57,10.55,0),
 (634.25,542.69,693.77,36.55,15.75,10.7,.04),
 (638.65,542.39,693.48,36.92,16.52,11.5,.15),
 (640.25,542.93,692.88,36.55,16.73,11.72,.11),
 (641.41,544.33,691.5,35.28,16.8,11.9,.05),
 (642.0,546.53,689.79,33.22,16.15,11.74,0)
],2,10)
curved_lip('05.15   Hairline  /  satin rim',[
 (632.1,544.35,692.5,35.72,15.4,10.4,0),
 (632.39,543.61,693.4,36.10,15.51,10.47,.025),
 (632.86,543.26,693.71,36.37,15.55,10.61,.035),
 (633.27,543.12,693.68,36.35,15.5,10.5,.035),
 (633.69,543.02,693.5,36.12,15.55,10.5,.025)
],6,10)
curved_lip('05.16   Inset  /  underside',[
 (641.4,554.5,681.7,27.14,12,10,0),(642.32,555.18,681.2,26.78,12,10,0),
 (642.53,556.17,680.4,25.8,11.9,9.9,0)
],8)

def stats(o):
    me=o.data
    bm=bmesh.new();bm.from_mesh(me)
    info=[len(me.polygons),sum(not e.is_manifold for e in bm.edges),sum(f.calc_area()<1e-8 for f in bm.faces),int(bm.calc_volume(signed=True)<0)]
    bm.free()
    return info
result={}
coords=[]
faces=[]
for i,o in enumerate(shells):
    bevel(o)
    me=o.data
    st=stats(o)
    if sum(st[1:]):print('Geometry issue',o.name,st,flush=True)
    result[o.name]=st
    v=np.array([p.co[:] for p in me.vertices])
    v[:,0]-=422.5;v[:,2]+=424;v*=1.71
    pivot=v.mean(0)
    o.location=pivot*.002
    me.vertices.foreach_set('co',np.asarray((v-pivot)*.002,dtype=np.float32).ravel())
    me.update()
    idx=np.array([p.vertices[:] for p in me.polygons])
    faces.append(idx+sum(map(len,coords)))
    coords.append(v)
    o.select_set(False)
C.view_layer.objects.active=None
geo=dict(objects=len(shells),triangles=sum(v[0] for v in result.values()),open_edges=sum(v[1] for v in result.values()),degenerate=sum(v[2] for v in result.values()),inverted=sum(v[3] for v in result.values()),parts=result)
(out/'geometry.json').write_text(json.dumps(geo,indent=2))
print('SUMMARY',list(geo.items())[:5],flush=True)
np.savez(out/'geometry.npz',vertices=np.vstack(coords),faces=np.vstack(faces),labels=np.array([o.name for o in shells]),counts=np.array([len(o.data.polygons) for o in shells]),sets=np.array([o['atlas'] for o in shells]))
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Sculpt.blend'))
