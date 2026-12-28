"""Display meshes for the R6 art rig. All coordinates use its local art space."""
import bpy,bmesh,math,sys
from pathlib import Path
from mathutils import Vector,Matrix
from math import pi,sin,cos
from loc import *
ROOT='tag_barrel_attach'
SCALE=read(HOME/'R6'/'Rig.json')['art_scale']
U=1/SCALE
A=.001
UP=95.6
LOW=26.2
mats={}
made=[]
def alloy(title,rgb,metal,rough,brushed=.2):
    m=bpy.data.materials.new('AP7   /   '+title);m.use_nodes=True
    m.diffuse_color=(*rgb,1);m.metallic=metal;m.roughness=rough
    n=m.node_tree.nodes;w=m.node_tree.links.new
    p=n.get('Principled BSDF');p.location=(200,60)
    def node(t,x,y):
        o=n.new(t);o.location=(x,y);return o
    p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Anisotropic'].default_value=brushed
    p.inputs['Coat Weight'].default_value=.22 if metal>.65 else .09
    p.inputs['Coat Roughness'].default_value=.16
    tc=node('ShaderNodeTexCoord',-1220,140)
    v=node('ShaderNodeVectorMath',-1020,160);v.operation='MULTIPLY';v.inputs[1].default_value=(1400.,17000.,22000.)
    w(tc.outputs['Object'],v.inputs[0])
    noise=node('ShaderNodeTexNoise',-790,110)
    noise.inputs['Scale'].default_value=1.;noise.inputs['Detail'].default_value=2.1
    w(v.outputs[0],noise.inputs['Vector'])
    r=node('ShaderNodeMapRange',-450,60)
    r.inputs['To Min'].default_value=rough-.07;r.inputs['To Max'].default_value=rough+.07
    w(noise.outputs[0],r.inputs[0]);w(r.outputs[0],p.inputs['Roughness'])
    bump=node('ShaderNodeBump',-190,-290);bump.inputs['Strength'].default_value=.13;bump.inputs['Distance'].default_value=.000007
    w(noise.outputs[0],bump.inputs['Height']);w(bump.outputs[0],p.inputs['Normal'])
    return m
def palette():
    mats.update(blue=alloy('01 • Midnight bluing',(.042,.069,.104),.92,.255,.26),
                edge=alloy('02 • Burnished steel',(.265,.317,.374),.96,.235),
                silver=alloy('03 • French grey',(.51,.499,.458),.94,.23),
                gold=alloy('04 • Champagne wire',(.88,.513,.138),.935,.201,.12),
                black=alloy('05 • Engraved recess',(.008,.014,.021),.58,.355),
                coal=alloy('06 • Graphite',(.031,.036,.042),.72,.34))
def poly(name,vertices,faces,material='blue',cut=.0,smooth=False):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([[q*A for q in v] for v in vertices],[],faces)
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if cut:
        edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle()>.26]
        bmesh.ops.bevel(bm,geom=edges,offset=cut*A,segments=3 if cut>=.22 else 2,profile=.5,affect='EDGES',clamp_overlap=True)
    bm.normal_update()
    for f in bm.faces:f.smooth=True
    for e in bm.edges:
        e.smooth=e.is_manifold and e.calc_face_angle()<(.97 if smooth else .62)
    bm.to_mesh(mesh);bm.free();mesh.update()
    ob=bpy.data.objects.new(name,mesh);target.objects.link(ob)
    mesh.materials.append(mats[material])
    if cut:
        m=ob.modifiers.new('Preserve flats','WEIGHTED_NORMAL')
        m.keep_sharp=True;m.weight=70
    made.append(ob)
    return ob
def sweep(name,rings,material='blue',cut=0.,closed=False,smooth=False):
    n=len(rings[0]);m=len(rings);f=[]
    for j in range(m if closed else m-1):
        for i in range(n):
            k=(i+1)%n;b=(j+1)%m
            f.append((j*n+i,j*n+k,b*n+k,b*n+i))
    if not closed:f+=[tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))]
    return poly(name,[v for r in rings for v in r],f,material,cut,smooth)
def yz(name,lo,hi,profile,mat='blue',b=.18):
    return sweep(name,[[(x,y,z) for y,z in profile] for x in (lo,hi)],mat,b)
def xz(name,lo,hi,profile,mat='blue',b=.15):
    return sweep(name,[[(x,y,z) for x,z in profile] for y in (lo,hi)],mat,b)
def xy(name,lo,hi,profile,mat='blue',b=.15):
    return sweep(name,[[(x,y,z) for x,y in profile] for z in (lo,hi)],mat,b)
def slab(name,x0,x1,w,z0,z1,mat='blue',b=.18,c=.65):
    return xy(name,z0,z1,[(x0+c,-w),(x1-c,-w),(x1,-w+c),(x1,w-c),(x1-c,w),(x0+c,w),(x0,w-c),(x0,-w+c)],mat,b)
def coin(name,centre,yvec,r,span,mat,b=.08,steps=36):
    x,y,z=centre
    return sweep(name,[[(x+r*cos(i*2*pi/steps),y+yvec*k,z+r*sin(i*2*pi/steps)) for i in range(steps)] for k in [0,span]],mat,b,smooth=True)
def screw(x,y,z,sign,r,tilt=0):
    q=sign;R=r
    coin('Bezel • black', (x,q*y,z),q,R*1.19,.29,'black')
    coin('Bezel • leaf gold', (x,q*(y+.19),z),q,R*1.07,.29,'gold',.069)
    coin('Rebate', (x,q*(y+.35),z),q,R*.96,.22,'black',.04)
    coin('Turned cap', (x,q*(y+.45),z),q,R*.85,.36,'edge',.13)
    s=R*.7
    for j in (0,):
        xz('Clocked slot',q*(y+.802),q*(y+.838),[(x+u*cos(tilt)-v*sin(tilt),z+u*sin(tilt)+v*cos(tilt)) for u,v in [(-s,-.157),(s,-.157),(s,.157),(-s,.157)]],'black',.011)
def wire(name,points,r,mat='gold',segments=7):
    pts=[Vector(p) for p in points];rings=[]
    for i,c in enumerate(pts):
        axis=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        v=Vector((0,1,0)) if abs(axis.y)<.95 else Vector((1,0,0))
        u=axis.cross(v).normalized();v=u.cross(axis)
        rad=r if isinstance(r,(int,float)) else r[i]
        rings.append([c+(u*cos(2*pi*k/segments)+v*sin(2*pi*k/segments))*rad for k in range(segments)])
    sweep(name,rings,mat,smooth=True)
def foliate(x,y,z,q,len_,h):
    # A slim marquise with opposed sprays in the same palette as the receiver.
    def badge(a,b,d,material):
        xz('Lozenge • '+material,q*(y+d-.048),q*(y+d),[(x-a,z),(x,z-b),(x+a,z),(x,z+b)],material,.018)
    badge(4.7,h,.04,'gold');badge(3.92,h*.798,.072,'blue');badge(1.78,h*.49,.107,'silver')
    for s in [-1,1]:
        run=len_-4.3
        def pos(t):return x+s*(4.3+run*t),z+.23*h*sin(t*pi*2.12)
        wire('Stem',[(pos(i/26)[0],q*(y+.024),pos(i/26)[1]) for i in range(27)],.091,'gold')
        for j in range(4):
            t=.222*j+.007
            for flip in [-1,1]:
                a,c=pos(t+.025*(flip+1)); pts=[];rads=[]
                for i in range(9):
                    u=i/8
                    pts.append((a+s*run*.268*u,q*(y+.037),c+flip*h*(.64+.12*sin(j*2))*sin(u*1.76)+.14*h*(sin((t+.26*u)*6.66)-sin(t*6.66))))
                    rads.append(.015+(.249 if run>12 else .162)*sin(pi*u)**1.7)
                wire('Engraved willow',pts,rads,'gold' if j%3 else 'silver',7)
def serrations(crown,a,b,n,inv=False):
    # A stylized game rail. The solid spine continues beneath each recess.
    def heights(d):return crown+d if inv else crown-d
    width=8.26
    w=width
    yz('Dovetail • spine',a,b,[(-6.35,heights(7.55)),(-6.35,heights(5.3)),(-w,heights(3.58)),(-w,heights(2.84)),(w,heights(2.84)),(w,heights(3.58)),(6.35,heights(5.3)),(6.35,heights(7.55))],'blue',.19)
    pitch=(b-a)/n
    for j in range(n):
        u=a+j*pitch
        l=u+(pitch*.196 if j else .0);r=u+pitch*(.804 if j<n-1 else 1.)
        yz('Crown • %02d'%(j+1),l,r,[(-w,heights(3.12)),(-w,heights(1.46)),(-6.79,crown),(6.79,crown),(w,heights(1.46)),(w,heights(3.12))],'blue',.21)
    for q in (-1,1):
        wire('Silver hairline',[(a+.7,q*6.35,heights(5.98)),(b-.7,q*6.35,heights(5.98))],.117,'silver')
def upper():
    a,b=-140.,14.
    serrations(UP,a,b,16)
    slab('Bridge',a-.6,b+.6,6.36,85.56,88.52,'blue',.32,2.2)
    slab('Belt',a+.12,b-.12,6.41,87.39,87.83,'gold',.085,1.9)
    slab('Sighting rib • black bed',a+.4,b-.4,4.13,82.93,85.87,'black',.18,1.6)
    for q in (-1,1):
        prof=[(a-.36,86.7),(a-.36,85.26),(a+2,83.38),(a+7.3,82.13),(a+14,80.1),(a+23,80.1),(a+28.5,81.35),(a+36,82.5),(a+45,82.5),(a+55,81.2),(a+62,80.1),(b-62,80.1),(b-55,81.2),(b-45,82.5),(b-36,82.5),(b-28.5,81.35),(b-23,80.1),(b-14,80.1),(b-7.3,82.13),(b-2,83.38),(b+.36,85.26),(b+.36,86.7)]
        xz('Bridge • scalloped cheek',q*4.14,q*6.27,prof,'blue',.3)
        wire('Edge scroll',[(x,q*6.28,z+.74) for x,z in prof[1:-1]],.141,'gold')
        for j,x in enumerate((a+18,b-18)):
            screw(x,6.25,83.94,q,2.53,(-.45 if j else .45))
        foliate((a+b)*.5,6.284,84.03,q,25.,2.33)
        for x in (a+39,b-39):
            xz('Silver arrow',q*6.24,q*6.40,[(x-8,84.63),(x,83.96),(x+8,84.63),(x,85.31)],'silver',.045)
            coin('Inlay • bead',(x,q*6.37,84.63),q,.45,.118,'gold',.041,20)
def lower():
    mid=-267
    # Twin figure-eight collars over the twin tube art, clear of the ventilated rib feet.
    for band in (-282,-252):
        for dx,width,rise,mat in [(0,13.4,2.14,'blue'),(-5.66,.62,2.27,'gold'),(5.66,.62,2.27,'gold'),(-4.72,.42,2.23,'silver'),(4.72,.42,2.23,'silver')]:
            C=band+dx
            def line(t,x,h):
                r=8.74+.00082*(x+380)
                s,c=sin(t),cos(t)
                return (x,(r+h)*c,(67.84 if s>=0 else 47.92)+(r+h)*s)
            rings=[]
            for x,h in [(C-width*.5,rise-(.42 if not dx else .23)),(C-width*.5+.18,rise),(C+width*.5-.18,rise),(C+width*.5,rise-(.42 if not dx else .23)),(C+width*.5,2.03 if dx else -.045),(C-width*.5,2.03 if dx else -.045)]:
                rings.append([line(2*pi*i/64,x,h) for i in range(64)])
            sweep('Double band • '+mat,rings,mat,0,True,True)
        yz('Cradle • volute',band-6.0,band+6.,[(-8.1,40.8),(-6.65,37.7),(-6.65,33.1),(6.65,33.1),(6.65,37.7),(8.1,40.8),(7.1,42.2),(4.6,40.0),(0,38.1),(-4.6,40.),(-7.1,42.2)],'blue',.38)
    for q in (-1,1):
        plate=[(-22,6),(-18,8.5),(-12,7.4),(-6,5.35),(0,5),(6,5.35),(12,7.4),(18,8.5),(22,6)]
        plate=plate+[(x,-z) for x,z in reversed(plate)]
        for size,y0,y1,col in [(1.,10.2,11.62,'blue'),(.918,11.6,11.85,'silver'),(.827,11.82,12.07,'black')]:
            xz('Escutcheon • '+col,q*y0,q*y1,[(mid+x*size,57.88+z*size) for x,z in plate],col,.36 if size==1. else .079)
        for x in (-282,-252):screw(x,12.04,57.88,q,2.79,.37 if x<-267 else -.37)
        foliate(mid,12.08,57.88,q,11.2,3.06)
        for s in (-1,1):
            wire('Shield border',[(mid+x*.825,q*12.06,57.88+s*(z*.825-.68)) for x,z in plate[:9]],.143)
    slab('Foot',mid-32,mid+32,6.74,33.17,36.55,'blue',.31,2.43)
    slab('Gold wash',mid-31.85,mid+31.85,6.76,34.87,35.33,'gold',.09,2.25)
    serrations(LOW,mid-31.7,mid+31.7,7,True)
def collection(name):
    c=bpy.data.collections.new(name);bpy.context.scene.collection.children.link(c);return c
def build():
    global target
    palette()
    groups={}
    for key,fun in [('Bridge',upper),('Collar',lower)]:
        target=collection('AP7 | '+key)
        made.clear();fun();groups[key]=list(made)
    return groups
