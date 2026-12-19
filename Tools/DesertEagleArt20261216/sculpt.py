"""A nonfunctional, stylised exterior prop. Coordinates refer only to pixels in V1."""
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
        m.width=o['w']; m.segments=o['cuts'];m.limit_method='ANGLE';m.angle_limit=.38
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

section('01   /   Titanium silhouette',0)
rear=band('01.01   Faceted back',profile(40,75,53,238,80,224),86,526,0,1.2,3)
cut(rear,extr('Trim',[(0,0),(428,0),(330,69),(171,69),(141,104),(141,134),(103,210),(103,260),(0,260)],120))
# back step is covered by the dark accent
for s in (-1,1):
    for i in range(7):
        x=360+20.5*i
        cut(rear,slab('Flute',[(x,84.4),(x+13,84.4),(x-41.5,219),(x-54.5,219)],s*69,s*110))
        slab('01.09   Recessed brush',[(x+.7,84.7),(x+12.5,84.7),(x-42,218.5),(x-54,218.5)],s*67,s*69.35,1,.32,2)
# a solid dark satin strip is visible between the two upper facets
strip=band('01.02   Shadow roll',ring(0,144,65,64),508,684,6,2.2,3)
apron=band('01.03   Lower bright plane',[(-68,148),(68,148),(75,174),(75,224),(70,238),(-70,238),(-75,224),(-75,174)],500,1115,0,2,3)
cut(apron,extr('Slope',[(482,100),(554,100),(554,148),(540,150),(525,172),(508,172),(508,250),(482,250)],110))
# avoid clashing coplanar back planes
cut(apron,extr('Finish',[(470,90),(525.97,90),(525.97,280),(470,280)],110))
nose=band('01.04   Long satin crown',[(-46,75),(46,75),(68,97),(68,149),(64,173),(-64,173),(-68,149),(-68,97)],672,1249,0,.98,4)
cut(nose,extr('Lip',[(1236,66),(1280,66),(1280,230),(1218,230),(1255,156),(1255,95)],105))
# long concave sculpted reveal
for s in (-1,1):
    recess=path((1300,106),(752,106),(726,102,707,108,694,122),(708,133,723,142,750,142),(1300,142))
    cut(nose,slab('Foil',recess,s*61.5,s*102))
tip=band('01.05   Dark return',[(-61,154),(61,154),(70,175),(70,235),(51,277),(-51,277),(-70,235),(-70,175)],1104,1249,6,1.5,3)
cut(tip,extr('Edge',[(1247,145),(1300,145),(1300,320),(1201,320)],102))
cut(tip,extr('Seam',[(1090,130),(1113,130),(1113,230),(1090,230)],103))
# shallow opaque decorative face, closed interior
for r,a,b,p,name in [(55,1220,1251,6,'Outer bezel'),(49,1249,1253,0,'Silver face'),(39,1251,1254.4,2,'Inset surround'),(35,1252,1254.7,7,'Black enamel')]:
    band('01.06   '+name,ring(0,141,r,64),a,b,p,min(1.3,(b-a)*.32),3)
band('01.07   Front stud',ring(0,230,27,48),1205,1231,2,2.3,3)
band('01.08   Lower medallion',ring(0,230,23,48),1227,1232,6,1,3)

section('02   /   Graphite body',1)
body=extr('02.01   Sculpted silhouette',path((103,238),(305,239),(1107,239),(1107,285),(753,285),(703,285,678,311,677,350),(676,450),(435,450),(403,451,393,478,391,520),(388,547,372,569,373,610),(368,644,389,660,389,702),(70,702),(85,657,89,565,116,481),(143,406,177,327,134,297),(109,274,81,280,56,281),(56,271),(65,254,87,257,103,238),N=9)[:-1],60,1,2.8,4)
window=path((537,295),(613,295),(634,295,647,309,647,329),(647,401),(648,416,640,429,621,429),(461,429),(446,429,448,406,454,371),(461,334,496,295,537,295),N=12)[:-1]
cut(body,extr('Negative silhouette',window,112))
# visible dark line and a stepped exterior facet
extr('02.02   Upper shadow line',[(165,236),(1106,236),(1106,247),(161,247)],61,2,1.1,2)
extr('02.03   Lower facet',path((432,247),(1109,247),(1109,260),(737,260),(707,261,681,284,663,297),(560,296),(509,288,469,306,437,340),(418,343)),63,1,1.8,3)
# shaping the inside of the opening on the outer facet
cut(shells[-1],extr('Trim',window,120))
extr('02.04   Polished arc',path((494,281),(570,281),(500,326,503,376,548,410),(544,416),(521,423,482,404,468,366),(459,340,477,303,494,281),N=10)[:-1],19,2,2.5,4)
extr('02.05   Raised back line',path((104,229),(187,227),(187,266),(181,282,157,302,121,296),(89,278,47,287,22,288),(24,252,87,262,104,229)),54,1,2.9,3)
# base plate
extr('02.06   Foundation',[(72,693),(387,693),(396,717),(385,731),(87,731),(73,721)],73,6,3.4,3)
extr('02.07   Thin reveal',[(70,684),(385,684),(387,698),(70,698)],72,2,1.4,3)
section('03   /   Pebble inlay',1)
border=path((184,276),(432,278),(430,357,428,381,395,407),(365,446,336,564,318,667),(315,683,303,692,282,693),(67,693),(46,691,60,633,69,604),(83,514,130,437,143,360),(148,315,149,293,184,276))
inlay=path((231,291),(420,293),(411,327,410,359,380,387),(340,425,321,572,302,652),(300,663,295,667,278,667),(113,667),(121,578,138,511,164,446),(195,394,218,351,231,291))
for s,side in [(-1,'L'),(1,'R')]:
    slab('03.01   Rubber surround '+side,border,s*55,s*77,3,2.1,4)
    slab('03.02   Border trim '+side,inlay,s*73,s*81,2,2.6,3)
    inset=[(259+(x-259)*.958,478+(v-478)*.96) for x,v in inlay]
    slab('03.03   Pressed grain '+side,inset,s*77,s*83.8,4,2.7,4)
# rounded continuous rear spine with a subtle fluted edge
back=path((192,283),(159,295,160,339,150,382),(132,455,89,525,76,672),(74,698,45,693,57,648),(72,505,126,433,143,357),(150,309,144,286,166,281),N=14)
extr('03.04   Rounded spine',back,66,3,1.7,3)
def edge_x(v):
    return float(np.interp(v,[290,302,321,336,351,370,389,406,430,456,490,534,580,623,665,685],[152,149,147,146,145,141,136,131,122,112,98,83,70,62,56,56]))
for k in range(39):
    v=311+k*9.64
    x=edge_x(v)
    j=edge_x(v+5)
    extr('03.05   Rib %02d'%k,[(x-4,v),(x+12,v+2),(j+11,v+7),(j-4,v+5)],67.8,3,1.55,2)
for k in range(11):
    v=536+k*13
    row=[(p.co.x,-p.co.z) for p in body.data.vertices if -p.co.z>452 and p.co.x>300]
    row=sorted(set(row),key=lambda p:p[1])
    x=2.2+float(np.interp(v+3,[r[1] for r in row],[r[0] for r in row]))
    extr('03.06   Edge grain %02d'%k,[(x-24,v),(x+.5,v-2),(x+.5,v+5),(x-24,v+6)],55,2,1.4,2)
section('04   /   Wing emblem',1)
def disk(n,x,z,r,base,high,p,b=1.5,m=48):
    return slab(n,ring(x,z,r,m),base,high,p,b,3)
def annulus(n,x,z,r,inner,d,e,p,b=.65,m=64):
    return bridge(n,[[(a,c,-h) for a,h in ring(x,z,rr,m)] for rr,c in [(r,d),(r,e),(inner,e),(inner,d)]],p,b,3,True)
for s,side in [(-1,'L'),(1,'R')]:
    disk('04.01   Badge well '+side,277,461,47.5,s*79,s*86,2,1.5,64)
    disk('04.02   Satin field '+side,277,461,43,s*84,s*88,6,.85,64)
    annulus('04.03   Silver fillet '+side,277,461,45.2,41,s*85,s*91,5,1.25,72)
    annulus('04.04   Engraved line '+side,277,461,40.9,39.6,s*86,s*88.4,8,.35,72)
    wings=[path((248,491),(257,468),(261,457,265,455,270,451),(302,430),(298,442,283,450,270,461),(261,467,260,479,248,491),N=6)[:-1],
           path((255,487),(266,470),(270,463,285,458,299,449),(294,460,279,466,273,471),(265,476),N=5),
           path((259,486),(270,475),(290,468),(284,479,272,480,259,486),N=6)[:-1],
           path((260,488),(270,483),(282,482),(277,487,268,487,260,488),N=5)[:-1]]
    for k,w in enumerate(wings):
        if s==1:w=[(554-x,y) for x,y in w]
        slab('04.05   Feather shadow '+side+str(k),[(x,y+1.5) for x,y in w],s*87,s*89,2,.27,2)
        slab('04.06   Argent feather '+side+str(k),w,s*87,s*92,5,.48 if k<3 else .25,3)
section('05   /   Crown accents',0)
extr('05.01   Front crest',[(1112,78),(1174,32),(1214,32),(1220,53),(1220,78)],14,2,1.9,3)
extr('05.02   Foot line',[(1109,76),(1137,56),(1220,56),(1220,77)],22,6,1.7,3)
extr('05.03   Rear foot',[(182,74),(190,44),(265,44),(289,54),(301,70),(228,70),(228,80),(190,80)],44,6,2,3)
for s in (-1,1):
    slab('05.04   Crown tab',[(189,52),(198,25),(220,25),(255,45),(231,53)],s*14,s*40,2,1.8,3)
extr('05.05   Charcoal scallop',path((89,143),(59,126),(47,117,56,97,80,104),(99,114,129,113,151,97),(145,147),(133,173),(110,169),(105,153),(89,143)),26,2,1.8,3)
for k in range(8):
    x=78+8*k
    v=108+4.8*sin(k*.54)
    extr('05.06   Top grain %02d'%k,[(x,v-4),(x+4,v-3),(x+4,v+5),(x,v+5)],26.3,1,.91,2)
for s,side in [(-1,'L'),(1,'R')]:
    plaque=path((225,107),(258,107),(318,97),(338,95,354,104,355,119),(357,132,343,141,328,145),(274,166),(226,174),(179,174,178,107,225,107),N=10)[:-1]
    slab('05.07   Graphite recess '+side,[(x,y+2.5) for x,y in plaque],s*70,s*82,8,3,3)
    slab('05.08   Satin plaque '+side,plaque,s*76,s*93,6,3.5,4)
    disk('05.09   Pin shadow '+side,231,143,18.3,s*91,s*94,2,1.1)
    # slightly convex face
    bridge('05.10   Domed accent '+side,[[(x,s*d,-z) for x,z in ring(231,143,r,48)] for r,d in [(16,92),(16,94),(14,96),(7,98),(2,98.5)]],5,.38,2)
    for k in range(6):
        x=259+2*k
        y=129+5.8*k
        l=71+8*sin(k*.62)
        slab('05.11   Raised line '+side+str(k),[(x,y),(x+l,y-28),(x+l+1,y-25),(x+1,y+3)],s*91,s*98,2,1.05,2)
section('06   /   Inset discs',1)
for s,side in [(-1,'L'),(1,'R')]:
    for j,(x,z,r,d) in enumerate([(415,402,15,60),(644,265,16,63),(479,271,5,63),(493,269,4,63)]):
        disk('06.01   Dark rim '+side+str(j),x,z,r+2,s*(d-3),s*(d+1.8),8,.9,36)
        bridge('06.02   Brushed stud '+side+str(j),[[(a,s*(d+h),-b) for a,b in ring(x,z,r*q,36)] for q,h in [(1,0),(1,1.5),(.90,3.2),(.4,4.4)]],6,.3,2)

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
    v[:,0]-=635;v[:,2]+=379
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
