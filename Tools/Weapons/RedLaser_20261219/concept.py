"""RL-01 presentation model only. Run in background Blender 5.1 with -- <art source folder> <work folder>."""
import bpy, bmesh, math, sys, json, os
from math import sin, cos, pi, tau, radians
from pathlib import Path
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[3]
src, work = [Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:][:2]]
ref = root/'SourceAssets/DualTactical20261008/FitReview/Repaired'
profile = json.loads((ref/'manifest.json').read_text(encoding='utf-8'))['M4-laser-1']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = .001
scene.unit_settings.length_unit = 'MILLIMETERS'
def section(name):
    global coll
    coll = bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    return coll
def link(o):
    coll.objects.link(o)
    return o

def surface(name, rgb, metal, rough, grain=.0, pitch=12., emit=None, coat=0.):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*rgb,1.)
    m.use_nodes=True
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    def inp(key,val):
        p.inputs[key].default_value=val
    inp('Base Color',(*rgb,1));inp('Roughness',rough);inp('Metallic',metal)
    inp('Coat Weight',coat);inp('Coat Roughness',.105)
    if emit:
        inp('Emission Color',(*emit[0],1));inp('Emission Strength',emit[1])
    if grain:
        cr=t.nodes.new('ShaderNodeTexCoord');cr.location=(-910,130)
        n=t.nodes.new('ShaderNodeTexNoise');n.location=(-700,130)
        n.inputs['Scale'].default_value=pitch;n.inputs['Detail'].default_value=2
        t.links.new(cr.outputs['Object'],n.inputs['Vector'])
        b=t.nodes.new('ShaderNodeBump');b.location=(-260,-220)
        b.inputs['Distance'].default_value=grain;b.inputs['Strength'].default_value=.46
        t.links.new(n.outputs['Fac'],b.inputs['Height']);t.links.new(b.outputs['Normal'],p.inputs['Normal'])
        r=t.nodes.new('ShaderNodeMapRange');r.location=(-275,175)
        r.inputs['To Min'].default_value=rough-.094;r.inputs['To Max'].default_value=rough+.094
        t.links.new(n.outputs['Fac'],r.inputs['Value']);t.links.new(r.outputs[0],p.inputs['Roughness'])
    return m
body=surface('01  /  Graphite  •  clean anodized',(.030,.034,.037),1,.44,.013,9)
cap=surface('02  /  Midnight  •  bead blasted',(.016,.019,.023),1,.38,.010,11)
steel=surface('03  /  Gunmetal  •  satin',(.071,.081,.090),1,.335,.008,13)
silver=surface('04  /  Machined steel',(.215,.232,.242),1,.28,.004,16)
rubber=surface('05  /  EPDM  •  button',(.010,.012,.014),0,.69,.030,6)
seal=surface('06  /  Seal',(.004,.0045,.005),0,.57,.014,10)
black=surface('07  /  Inner bore',(.0022,.0025,.003),0,.81)
red=surface('08  /  Index enamel',(.50,.007,.004),0,.38,.002,11,coat=.14)
claret=surface('09  /  Red oxide',(.27,.009,.006),1,.31,.005,9)
ink=surface('10  /  Laser etched markings',(.48,.51,.49),0,.58,.011,12)
smoke=surface('11  /  Muted markings',(.21,.24,.24),0,.55,.010,12)
plate=surface('12  /  Ceramic marking field',(.015,.017,.019),0,.54,.012,12)
glass=surface('13  /  Ruby interference coat',(.22,.002,.006),1,.118,emit=((.50,.001,.003),.13),coat=.42)
refl=surface('14  /  Optical rim',(.052,.008,.018),1,.18,coat=.7)
core=surface('15  /  Emitter',(.8,.001,.004),0,.22,emit=((1,.002,.005),3.8),coat=.26)
pin=surface('16  /  Emitter center',(1,.09,.025),0,.25,emit=((1,.105,.04),14))
# Each part is kept local to its collection. X forward is negative in the presentation.
X,Y,Z=0,1,2
def mesh(name, verts, faces, mat=None):
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    me.update()
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(me);bm.free()
    ob=link(bpy.data.objects.new(name,me))
    if mat:me.materials.append(mat)
    return ob
def finish(o,b=.1,segments=3,ang=29):
    if b>0:
        v=o.modifiers.new('Cut radius','BEVEL')
        v.width=b;v.segments=segments;v.limit_method='ANGLE';v.angle_limit=radians(ang)
        v.harden_normals=True;v.use_clamp_overlap=True
    if b>=0:
        n=o.modifiers.new('Planar shading','WEIGHTED_NORMAL');n.keep_sharp=True;n.weight=48
    return o
def subtract(o,tool):
    m=o.modifiers.new('Mill','BOOLEAN')
    m.operation='DIFFERENCE';m.solver='EXACT';m.object=tool
    bpy.context.view_layer.objects.active=o
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool,do_unlink=True)
def xyz(axis,d,u,v):
    return ((d,u,v),(u,d,v),(u,v,d))[axis]
def sweep(name,axis,stations,mat,b=-1):
    verts=[];faces=[]
    n=len(stations[0][1])
    for i,(d,profile2) in enumerate(stations):
        verts.extend(xyz(axis,d,u,v) for u,v in profile2)
        if i:
            a=(i-1)*n
            faces.extend((a+j,a+(j+1)%n,a+n+(j+1)%n,a+n+j) for j in range(n))
    end=len(verts)-n
    faces.extend([list(range(n-1,-1,-1)),list(range(end,end+n))])
    return finish(mesh(name,verts,faces,mat),b)
def extr(name,ax,contour,d,e,mat,b=-1):
    return sweep(name,ax,[(d,contour),(e,contour)],mat,b)
def octagon(x,y,w,h,c):
    a=x-w/2;t=x+w/2;f=y-h/2;g=y+h/2
    return [(a+c,f),(t-c,f),(t,f+c),(t,g-c),(t-c,g),(a+c,g),(a,g-c),(a,f+c)]
def rounded(x,y,w,h,r,k=6):
    pts=[]
    for j,(sx,sy) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
        for i in range(k+1):
            a=pi*.5*(j+i/k)
            pts.append((x+sx*(w/2-r)+r*cos(a),y+sy*(h/2-r)+r*sin(a)))
    return pts
def slab(name,ax,x,y,w,h,c,d,e,mat,b=.06):
    return extr(name,ax,octagon(x,y,w,h,c),d,e,mat,b)
def soft(name,ax,x,y,w,h,r,d,e,mat,b=.045):
    return extr(name,ax,rounded(x,y,w,h,r),d,e,mat,b)
def circle(u,v,r,n=96,start=0):
    return [(u+r*cos(start+i*tau/n),v+r*sin(start+i*tau/n)) for i in range(n)]
def disc(name,ax,u,v,r,d,e,mat,b=.06,n=96):
    return extr(name,ax,circle(u,v,r,n),d,e,mat,b)
def turn(name,ax,u,v,profile3,mat,n=144,b=-1):
    verts=[];faces=[]
    for d,r in profile3:
        verts.extend(xyz(ax,d,a,c) for a,c in circle(u,v,r,n))
    for i in range(len(profile3)):
        a=i*n;w=(i+1)%len(profile3)*n
        faces.extend((a+j,a+(j+1)%n,w+(j+1)%n,w+j) for j in range(n))
    o=mesh(name,verts,faces,mat)
    for f in o.data.polygons:f.use_smooth=True
    bm=bmesh.new();bm.from_mesh(o.data)
    for e in bm.edges:
        if e.calc_face_angle(0)>radians(26):e.smooth=False
    bm.to_mesh(o.data);bm.free()
    return finish(o,b)
def ring(name,ax,u,v,r,s,d,e,mat,b=.044,n=128):
    return turn(name,ax,u,v,[(d,r),(e,r),(e,s),(d,s)],mat,n,b)
def rotated(points,x,y,a):
    return [(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a)) for u,v in points]
def ridged(name,ax,u,v,r,depth,d,e,count,mat,b=.055):
    pts=[]
    for i in range(count):
        for f,h in ((.0,-depth),(.18,0),(.64,0),(.82,-depth)):
            a=tau*(i+f)/count
            pts.append((u+(r+h)*cos(a),v+(r+h)*sin(a)))
    return extr(name,ax,pts,d,e,mat,b)

# Import only the legacy fitting surface. Keep a hidden copy of the previous silhouette for the comparison.
reference=section('00   |   M4 • legacy reference')
with bpy.data.libraries.load(str(ref/'M4-laser-1.blend'),link=False) as (a,loaded):
    loaded.objects=['SM_laser_1']
old=link(loaded.objects[0])
old.data.transform(Matrix.Translation((-43.70,0,0))@Matrix.Diagonal((-1000.,1000.,-1000.,1.)))
old.name='Original M4   |   neutral finish reference'
srcmat=list(old.data.materials)
seat_i=next(i for i,m in enumerate(srcmat) if m.name.startswith('Tactical_Fitted'))
ii=[p for p in old.data.polygons if p.material_index==seat_i]
ids=sorted(set(j for p in ii for j in p.vertices));lookup={j:i for i,j in enumerate(ids)}
legacy_verts=[tuple(old.data.vertices[j].co) for j in ids]
legacy_faces=[[lookup[j] for j in p.vertices] for p in ii]
for i in range(len(srcmat)):old.data.materials[i]=cap if i==seat_i else body
reference.hide_render=True;reference.hide_viewport=True
section('01   |   M4 • original contact geometry')
seat=mesh('M4 01  /  retained bearing',legacy_verts,legacy_faces,cap)
for name,x in [('Emitter',-43.7),('AimGuide',-73.7)]:
    o=link(bpy.data.objects.new(name,None))
    o.location=(x,0,0);o.empty_display_type='PLAIN_AXES';o.empty_display_size=2
    o['reference_cm']=profile['sockets'][name]
scene['purpose']='Concept R1 • M4-laser-1 contact retained. No runtime replacement.'
scene['presentation_to_legacy_mm']='(-x - 43.70, y, -z)'
scene['source']=str(ref.relative_to(root)).replace('\\','/')+'/M4-laser-1.blend'
# Fasteners with recessed six-lobe sockets.
def screw(ax,u,v,d,sign,r=1.48,face=steel,orient=0):
    at=lambda t:d+sign*t*r
    disc('Bore',ax,u,v,r*1.10,at(-.12),at(.032),black,.013,48)
    ring('Countersink',ax,u,v,r*1.115,r*.91,at(.012),at(.087),cap,.027,64)
    F=[]
    for i in range(60):
        a=tau*i/60
        s=r*(.397+.068*cos(6*a+orient)+.012*cos(12*a+2*orient))
        F.append((u+s*cos(a),v+s*sin(a)))
    crown=circle(u,v,r*.865,60)
    bevel=circle(u,v,r*.76,60)
    loops=[(at(.04),crown),(at(.133),crown),(at(.215),bevel),(at(.215),F),(at(.058),F)]
    verts=[xyz(ax,depth,*p) for depth,pts in loops for p in pts]
    fcs=[(j+k*60,(j+1)%60+k*60,(j+1)%60+(k+1)*60,j+(k+1)*60) for k in range(4) for j in range(60)]
    fcs.extend([list(range(59,-1,-1)),list(range(240,300))])
    head=mesh('Six lobe  /  captive',verts,fcs,face);head.data.materials.append(black)
    for p in list(head.data.polygons)[180:240]+[head.data.polygons[-1]]:p.material_index=1
    finish(head,.016,2)

fonts={}
for k,n in [('strong','arialbd.ttf'),('mono','consolab.ttf'),('heavy','ariblk.ttf')]:
    fonts[k]=bpy.data.fonts.load(str(Path(os.environ['WINDIR'])/'Fonts'/n))
def mark(s,loc,size,mat=ink,font='strong',angle=0,ax=Y,xstretch=1.0):
    c=bpy.data.curves.new(s,'FONT')
    c.body=s;c.font=fonts[font];c.align_x='CENTER';c.align_y='CENTER'
    c.size=size;c.extrude=.003;c.resolution_u=8;c.materials.append(mat)
    ob=link(bpy.data.objects.new('Etch • '+s,c));ob.location=loc;ob.scale.x=xstretch
    ob.rotation_euler=((Matrix.Rotation(pi/2,4,'X') if ax==Y else Matrix.Identity(4))@Matrix.Rotation(angle,4,'Z')).to_euler()
    return ob
section('02   |   Graphite • monocoque')
main=extr('Long shell',X,octagon(0,0,29.2,28,4.6),-28.25,30.8,body)
# Large single milled field, tapered return, with a separate dark reveal.
field=[(-11.5,-6.62),(16.7,-6.62),(22.8,-.48),(22.8,5.35),(21.53,6.62),(-6.6,6.62),(-12.8,.42),(-12.8,-5.32)]
def inset(P,x,y,k):
    return [(x+(a-x)*k,y+(b-y)*k) for a,b in P]
for side in (-1,1):
    S=lambda d:side*d
    subtract(main,extr('P',Y,field,S(13.65),S(17),None))
    extr('Seam',Y,inset(field,5,0,.993),S(13.57),S(13.735),seal,.031)
    extr('Inset ID field',Y,inset(field,5,0,.944),S(13.66),S(14.11),plate,.13)
    # Four parallel vents with finished bottom faces.
    for j in range(4):
        xx=-25.0+j*2.94
        ww=[(xx+u+.39*v,v+.36) for u,v in rounded(0,0,1.64,11.84,.69)]
        subtract(main,extr('P',Y,ww,S(13.45),S(18),None))
        extr('Milled grip floor',Y,inset(ww,xx,.36,.98),S(13.4),S(13.5),cap,.019)
    for x,z in ((-24.8,-7.2),(26.45,6.43),(25.45,-6.45)):
        screw(Y,x,z,S(14.58),side,1.28,steel,x)
    # Tapered surface cut in the lower rear corner of each side.
    for j in range(2):
        aa=rotated(rounded(0,0,5.9,.82,.39),19+j*2.57,-5.6,pi/4)
        subtract(main,extr('P',Y,aa,S(14.05),S(16),None))
        extr('Relief',Y,inset(aa,19+j*2.57,-5.6,.96),S(14.02),S(14.11),cap,.018)
slot=octagon(1,0,20,13.74,2.75)
subtract(main,extr('Top',Z,slot,13.1,16,None))
finish(main,.21,4)
slab('Seal  /  nose',X,0,0,28.35,27.23,4.6,-28.88,-28.14,seal,.075)
slab('Seal  /  rear',X,0,0,28.23,27.26,4.6,30.71,31.34,seal,.075)
slab('Rear shoulder',X,0,0,29.1,27.96,4.62,31.26,35.86,cap,.34)
for side in (-1,1):
    for i in range(3):
        soft('Key ridge',Y,32.33+i*1.21,0,.62,13.5,.28,side*14.41,side*14.84,body,.093)

section('03   |   IR-free single aperture')
nose=sweep('Optical hood',X,[(-40.18,octagon(0,0,26.9,25.75,5.18)),(-37.48,octagon(0,0,29.48,28.32,4.75)),(-28.74,octagon(0,0,29.48,28.32,4.75))],cap)
subtract(nose,disc('P',X,0,0,10.85,-45,-34,None,-1,144))
finish(nose,.29,4,18)
for y in (-8.62,8.62):
    for z in (-8.57,8.57):screw(X,y,z,-40.17,-1,1.125,steel,y+z)
disc('Dark lens housing',X,0,0,10.81,-35.3,-33.95,black,.09)
ring('Neck',X,0,0,10.53,7.48,-41.68,-34.25,body,.12)
ring('Enamel reveal',X,0,0,10.63,9.69,-41.30,-40.59,claret,.072)
turn('Machined bezel',X,0,0,[(-41.39,10.58),(-42.27,10.57),(-42.7,10.13),(-42.7,9.21),(-42.51,9.0),(-42.51,8.03),(-42.19,7.65),(-41.17,7.65),(-41.17,9.75)],steel,160,.051)
ring('Vermilion index',X,0,0,9.04,8.64,-42.558,-42.49,red,.012)
ring('Interior step',X,0,0,7.82,6.49,-41.56,-38.45,cap,.09)
for i in range(5):
    ring('Anti-glare flute',X,0,0,6.76,6.18+i*.063,-41.4+i*.54,-41.13+i*.54,body,.09)
ring('Optical seal',X,0,0,6.54,5.55,-39.09,-36.3,seal,.091)
ring('Polished chamfer',X,0,0,5.72,5.34,-38.67,-37.75,steel,.033)
for i in range(8):
    a=i*pi/4
    extr('Bezel notch',X,rotated(rounded(9.704,0,.83,.52,.184),0,0,a),-42.711,-42.676,cap,.008)
# Convex dielectric window over a graded ruby optical bed.
lens=sweep('Ruby meniscus',X,[(-38.18-1.06*(1-(r/5.48)**2),circle(0,0,r,144)) for r in [.06,.48,1.1,1.6,2.14,2.6,3.1,3.6,4.1,4.6,4.9,5.28,5.48]]+[(-37.21,circle(0,0,5.48,144))],glass)
for f in lens.data.polygons:f.use_smooth=True
t=glass.node_tree;p=t.nodes.get('Principled BSDF')
tex=t.nodes.new('ShaderNodeTexCoord');tex.location=(-965,158)
ds=t.nodes.new('ShaderNodeVectorMath');ds.operation='DISTANCE';ds.inputs[1].default_value=(-39.24,0,0);ds.location=(-770,158)
ramp=t.nodes.new('ShaderNodeValToRGB');ramp.location=(-346,190)
t.links.new(tex.outputs['Object'],ds.inputs[0])
mul=t.nodes.new('ShaderNodeMath');mul.operation='MULTIPLY';mul.inputs[1].default_value=.18;mul.location=(-565,110)
t.links.new(ds.outputs['Value'],mul.inputs[0]);t.links.new(mul.outputs[0],ramp.inputs[0])
rc=ramp.color_ramp;rc.elements.remove(rc.elements[1]);rc.elements[0].color=(.94,.016,.005,1)
for i,v in [(.2,(.78,.001,.002)),(.46,(.24,.0006,.002)),(.75,(.048,.0002,.004)),(.94,(.009,.0002,.002)),(.99,(.36,.004,.001))]:
    rc.elements.new(i).color=(*v,1)
for attr in ['Base Color','Emission Color']:t.links.new(ramp.outputs[0],p.inputs[attr])
p.inputs['Emission Strength'].default_value=.38
ring('Glass perimeter',X,0,0,5.45,5.05,-38.58,-37.37,refl,.061)
disc('Inner emitter',X,0,0,.84,-39.27,-38.91,core,.066)
disc('Optical point',X,0,0,.395,-39.3,-38.98,pin,.026)

section('04   |   Optical indexing and markings')
# Arrow laser hazard pictogram, ink on side guard
def line(ax,points,d,e,mat,w=.11):
    for (x,y),(xx,yy) in zip(points,points[1:]):
        a=math.atan2(yy-y,xx-x);l=math.hypot(yy-y,xx-x)
        extr('Print',ax,rotated(rounded(0,0,l+w,w,.46*w,3),(x+xx)/2,(y+yy)/2,a),d,e,mat)
for s in [-1,1]:
    def stroke(points,m=ink,w=.15):
        line(Y,points,s*14.735,s*14.753,m,w)
    stroke([(-36.48,-1.79),(-33.19,3.94),(-29.9,-1.79),(-36.48,-1.79)],smoke,.26)
    for i in range(8):
        a=i*pi/4
        stroke([(-33.19,.16),(-33.19+cos(a)*.99,.16+sin(a)*.99)],ink,.112)
    stroke([(-33.19,.16),(-35.14,.16)],ink,.15)
    stroke([(-35.62,-3.19),(-30.77,-3.19)],red,.71)
mark('RL-01',(3.12,-14.121,2.09),6.67,ink,'heavy',xstretch=.895)
mark('VISIBLE  /  RED',(2.5,-14.121,-2.88),2.03,smoke,'mono',xstretch=1.035)
line(Y,[(-5.92,-1.21),(11.1,-1.21)],-14.115,-14.13,smoke,.09)
# Three angled bars form a small laser-etched maker's mark.
for i in range(3):
    x=-11.25+i*1.37
    extr('ID  /  strike',Y,[(x,-4.15),(x+.87,-4.15),(x+2.17,-1.45),(x+1.30,-1.45)],-14.128,-14.105,red if i==0 else ink)
# Small digital dot signature, intentionally abstract, not a QR code.
for u in range(12):
    for v in range(12):
        if u==0 or v==0 or (v==11 and u%2==0) or (u==11 and v%2==0) or (0<u<11 and 0<v<11 and ((u*177+v*1111+v*u*71) % 83)<42):
            extr('Matrix',Y,[(13.7+.315*u+a,1.08+.315*v+b) for a,b in [(0,0),(.306,0),(.306,.306),(0,.306)]],-14.125,-14.109,smoke)
mark('A019',(15.47,-14.122,-.214),1.51,smoke,'mono')
# Reverse face, with local text facing the other way.
for s,z,sz in [('RL-01    /    RED',1.52,3.06),('CS   019    •    01',-2.17,1.84)]:
    ob=mark(s,(5.26,14.12,z),sz,smoke,'mono');ob.rotation_euler=(Matrix.Rotation(pi,4,'Z')@ob.rotation_euler.to_matrix().to_4x4()).to_euler()

section('05   |   Twin low turrets')
for x,code,theta in [(-18.58,'U',.34),(20.57,'R',-.37)]:
    disc('Dial seat',Z,x,0,8.31,13.48,14.51,cap,.196)
    ring('Bottom gasket',Z,x,0,7.56,6.91,14.41,14.93,seal,.079)
    disc('Hub',Z,x,0,7,14.15,15.45,steel,.107)
    ridged('Fluted control   •   '+code,Z,x,0,7.68,.50,14.93,17.49,42,body,.073)
    disc('Control rim',Z,x,0,7.11,17.3,17.72,steel,.13)
    disc('Satin index',Z,x,0,6.89,17.62,17.77,cap,.047)
    ring('Center / lip',Z,x,0,4.08,3.49,17.69,17.88,body,.063)
    disc('Center / gasket',Z,x,0,3.66,17.7,17.88,black,.018)
    nut=disc('Slotted cap',Z,x,0,3.48,17.78,18.27,steel,-1)
    subtract(nut,extr('P',Z,rotated(rounded(0,0,5.63,.984,.385),x,0,theta),17.921,19,None))
    finish(nut,.102,3)
    extr('Slot floor',Z,rotated(rounded(0,0,5.58,.94,.383),x,0,theta),17.9,17.942,cap)
    for i in range(32):
        if i in [7,8,9]:continue
        a=tau*i/32
        l=1.42 if i%4==0 else .68
        stripe=rotated(rounded(6.46-l/2,0,l,.29 if i%4==0 else .142,.065,3),x,0,a)
        extr('Dial • tick',Z,stripe,17.762,17.794,red if i==24 else (ink if i%4==0 else smoke))
    mark(code,(x,5.44,17.79),2.45,ink,'heavy',ax=Z)
    extr('Pointer',Z,[(x-.67,-9.28),(x+.67,-9.28),(x,-8.36)],13.99,14.024,red)
    slab('Witness',Y,x,8.47,2.04,.47,.1,-14.588,-14.62,red,.015)
# Recessed tactile pad between turrets
slab('Switch shadow',Z,1,0,19.95,13.62,2.74,13.02,13.29,seal,.061)
slab('Recess bevel',Z,1,0,19.20,12.89,2.64,13.21,14.19,steel,.196)
slab('Pad seal',Z,1,0,18.42,12.09,2.36,14.03,14.44,seal,.155)
slab('Pad',Z,1,0,17.22,10.93,2.25,14.24,14.88,rubber,.276)
for i in [-1,1]:
    for j in range(3):
        soft('Tread',Z,1+i*(3.99+j*1.52),0,.83,8.3-j*.86,.407,14.71,15.28,rubber,.186)
line(Z,[(1+2.05*cos(radians(i)),2.05*sin(radians(i))) for i in range(125,417,6)],14.872,14.928,smoke,.29)
soft('Power',Z,1,1.66,.36,2.53,.17,14.87,14.939,smoke,.017)
for j,dx in enumerate((-6.5,5.5)):
    for i in (-1,1):
        screw(Z,dx+1.48,7.99*i,13.975,1,.847,steel,i*j+.72)

section('06   |   Rear cap • elastomer')
disc('Sealed back',X,0,0,11.78,35.56,36.57,seal,.208)
ridged('Retaining wheel',X,0,0,11.45,.37,36.47,39.4,56,cap,.084)
disc('Retaining wheel shoulder',X,0,0,10.94,39.14,39.78,steel,.204)
ring('Rear guard',X,0,0,10.42,8.5,39.37,40.4,cap,.194)
disc('Button bed',X,0,0,8.76,39.41,40.25,seal,.122)
disc('Rear plunger',X,0,0,8.15,39.9,42.21,rubber,.73)
for i in range(-4,5):
    soft('Tail grip',X,i*1.39,0,.795,2*math.sqrt(44-(i*1.39)**2),.37,42.11,42.59,rubber,.145)
for yy in (-8.92,8.92):
    for zz in (-8.79,8.79):screw(X,yy,zz,35.83,1,1.03,steel,zz)
section('07   |   Rail shoe • external shroud')
slab('Saddle reveal',Z,.39,0,56.53,18.94,2,-15.23,-13.78,seal,.157)
slab('Saddle top rail',Z,.37,0,56.34,20.4,2.47,-17.1,-14.83,cap,.26)
# Slightly offset bearing follows the legacy source. Leave its original lands exposed.
profile_side=[(-26.3,-16.9),(26.39,-16.9),(25.52,-19.21),(21.6,-22.85),(-21.75,-22.85),(-26.3,-19.68)]
extr('Longitudinal rail bracket',Y,profile_side,-10.02,9.83,body,.32)
for sign in [-1,1]:
    offset=-.49
    def sd(d):return sign*d+offset
    jaw=[(-22.6,-20.42),(22.6,-20.42),(22.6,-23.6),(19.48,-26.8),(-19.48,-26.8),(-22.6,-23.6)]
    extr('Jaw  /  '+str(sign),Y,jaw,sd(7.55),sd(10.47),cap,.24)
    line(Y,[(-21.71,-21.94),(21.62,-21.94)],sd(10.46),sd(10.52),seal,.44)
    for x in (-14.32,14.32):
        disc('Thrust washer',Y,x,-22.73,3.59,sd(10.07),sd(11.04),body,.119)
        ring('Turned edge',Y,x,-22.73,3.32,2.65,sd(10.95),sd(11.18),steel,.048)
        screw(Y,x,-22.73,sd(11.126),sign,2.37,steel,x)
    slab('Recess',Y,0,-24.33,16.75,2.13,.73,sd(10.39),sd(10.56),plate,.057)
    for i in range(-3,4):
        extr('Shoe grip',Y,rotated(rounded(0,0,.7,1.65,.274),i*1.95,-24.33,-.36),sd(10.49),sd(10.81),body,.069)
mark('•  0 1 9   /   A  •',(0,-10.047,-18.83),1.925,smoke,'mono')

# Studio, fixed focal and parallel projections
section('08   |   Broad strip lighting')
world=bpy.data.worlds.new('Pearl grey tent')
scene.world=world;world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.55,.63,.74,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.57
def softbox(label,pos,width,height,energy,tint,target=(0,0,0)):
    dat=bpy.data.lights.new(label,'AREA');dat.color=tint;dat.shape='RECTANGLE'
    dat.size=width;dat.size_y=height;dat.energy=energy
    o=link(bpy.data.objects.new(label,dat));o.location=pos
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
softbox('Key | silk',(-58,-75,111),142,60,173000,(1,.967,.915))
softbox('Right | accent strip',(58,49,74),112,14,196000,(.73,.857,1))
softbox('Top | broad reflection',(31,47,115),104,82,84000,(1,.99,.975))
softbox('Side | brushed edge',(56,-91,10),82,82,58000,(.85,.91,1))
softbox('Aperture | long strip',(-94,43,-5),24,93,34300,(1,.95,.91))
softbox('Front | soft card',(-119,-40,30),57,84,56500,(.83,.9,1))
softbox('Return | low kicker',(-40,-44,-86),118,30,38500,(.85,.93,1))
softbox('Heel | narrow strip',(105,7,22),13,78,55400,(1,.905,.779))
softbox('Glass | glint',(-80,67,-32),29,8,6400,(1,.895,.82))
softbox('Foot | accent',(83,-55,-48),36,13,20600,(1,.93,.84))
scene.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'
devices=prefs.get_devices_for_type('OPTIX')
if any(d.type=='OPTIX' for d in devices):
    for d in devices:d.use=d.type=='OPTIX'
    scene.cycles.device='GPU'
scene.render.film_transparent=True
scene.cycles.max_bounces=6;scene.cycles.diffuse_bounces=3
scene.cycles.use_denoising=True;scene.cycles.adaptive_threshold=.018
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
scene.render.image_settings.color_depth='8'
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=.07
def view(name,vec,scale,width,height,center=(0,0,-5.8),persp=False):
    ca=bpy.data.cameras.new(name)
    camera=link(bpy.data.objects.new(name,ca))
    ca.clip_end=2000;ca.clip_start=.4
    camera.location=Vector(center)+Vector(vec).normalized()*279
    camera.rotation_euler=(-Vector(vec)).to_track_quat('-Z','Y').to_euler()
    if vec==(0,0,1):camera.rotation_euler=(0,0,0)
    ca.type='PERSP' if persp else 'ORTHO';ca.lens=279*36/scale;ca.ortho_scale=scale
    ca.sensor_fit='HORIZONTAL'
    return camera,width,height
cams={}
cams['hero']=view('01 • Front quarter',(-1.065,-1,.51),112,2800,2100,(0,0,-4),True)
cams['side']=view('02 • Port',(0,-1,0),96,2304,1368)
cams['front']=view('03 • Face',(-1,0,0),42,1008,1368)
cams['top']=view('04 • Plan',(0,0,1),96,2304,936)
cams['back']=view('05 • Rear quarter',(1.16,-1,.64),110,1650,1320,(0,0,-4),True)
cams['legacy']=cams['hero']
cams['wide']=view('06 • Profile quarter',(-.76,-1,.477),112,2800,2100,(0,0,-4),True)
cams['parallel']=cams['wide']
def setview(name):
    scene.camera,scene.render.resolution_x,scene.render.resolution_y=cams[name]
    scene.cycles.samples=54 if name=='hero' else 36
    scene.render.filepath=str(work/(name+'.png'))
setview('hero')
# Keep the editable file independent of Windows font installations.
for ob in list(scene.objects):
    if ob.type=='FONT':
        bpy.context.view_layer.objects.active=ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ob.select_set(False)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_location=(0,0,-3)
        area.spaces.active.region_3d.view_distance=128
        area.spaces.active.region_3d.view_rotation=cams['hero'][0].rotation_euler.to_quaternion()
        area.spaces.active.overlay.show_overlays=False
        area.spaces.active.shading.color_type='MATERIAL'
        area.spaces.active.shading.light='STUDIO'
for f in fonts.values():
    if not f.users:bpy.data.fonts.remove(f)
scene.render.filepath='//RL-01.png'
bpy.ops.wm.save_as_mainfile(filepath=str(src/'RL01_concept.blend'),relative_remap=False)
for name in (sys.argv[sys.argv.index('--')+3:] or cams.keys()):
    print('Rendering design plate',name,flush=True)
    setview(name)
    for group in list(scene.collection.children):
        if group!=coll:group.hide_render=(group==reference)!=(name in ('legacy','parallel'))
    bpy.ops.render.render(write_still=True)
