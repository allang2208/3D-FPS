"""Display-only color, surface graphics and renders. The game files are read-only inputs."""
from pathlib import Path
import sys, math, random
sys.path.insert(0,str(Path(__file__).parent))
from palette import bpy, Vector, loadbody, src, dest, out
from mathutils import Matrix, Quaternion
from math import pi, sin, cos, sqrt
body,grip,parts,mid,span=loadbody()
# R2 art direction. Elongate only the forward silhouette of the reference
# mesh, keeping the existing rear outline, grip and all eye-level landmarks.
# This is a display mesh only, with no gameplay data or real assembly.
lead = span.y * .061
lip = span.y * .028
for ob in body:
    if ob.name.endswith("Turned exit liner"):
        ys=[v.co.y for v in ob.data.vertices]
        bottom,top=min(ys),max(ys)
        for v in ob.data.vertices:
            v.co.y -= lead+lip*max(0,min(1,(top-v.co.y)/(top-bottom)))
        ob.data.update()
    elif min(q[1] for q in ob.bound_box)<-84:
        for v in ob.data.vertices:
            t=max(0,min(1,(-v.co.y-85.5)/26))
            v.co.y -= lead*t
        ob.data.update()
mid.y -= (lead+lip)*.5
bpy.context.view_layer.update()
sc=bpy.context.scene
output=dest/'Artwork'
output.mkdir(exist_ok=True,parents=True)
rng=random.Random(3107)
def node(m,t):
    return m.node_tree.nodes.new('ShaderNode'+t)
def link(m,n,o,k,i):
    m.node_tree.links.new(n.outputs[o],k.inputs[i])
def surf(name,c,metal=.72,rough=.33,wear=1,coat=.15,lit=None):
    m=bpy.data.materials.new(name);m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*c,1)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=.19
    if lit:
        bs.inputs['Emission Color'].default_value=(*lit[:3],1)
        bs.inputs['Emission Strength'].default_value=lit[3]
    if wear:
        coord=node(m,'TexCoord')
        noise=node(m,'TexNoise');noise.inputs['Scale'].default_value=6.3
        noise.inputs['Detail'].default_value=3
        link(m,coord,'Object',noise,0)
        bump=node(m,'Bump');bump.inputs['Strength'].default_value=.26*wear;bump.inputs['Distance'].default_value=.032
        link(m,noise,'Fac',bump,'Height')
        edge=node(m,'Bevel');edge.samples=3;edge.inputs['Radius'].default_value=.056
        link(m,edge,0,bump,'Normal')
        link(m,bump,0,bs,'Normal')
        ramp=node(m,'MapRange');ramp.inputs[1].default_value=.2;ramp.inputs[2].default_value=.82
        ramp.inputs[3].default_value=max(.07,rough-.115*wear)
        ramp.inputs[4].default_value=min(.82,rough+.15*wear)
        link(m,noise,'Fac',ramp,0)
        link(m,ramp,0,bs,'Roughness')
        patches=node(m,'TexNoise');patches.inputs['Scale'].default_value=.28
        patches.inputs['Detail'].default_value=5
        link(m,coord,'Object',patches,0)
        v=node(m,'MixRGB');v.inputs[1].default_value=(*(t*.6 for t in c),1)
        v.inputs[2].default_value=(*(t*1.44 for t in c),1)
        link(m,patches,'Fac',v,0);link(m,v,0,bs,'Base Color')
        # Broad surfaces pick up a brushed direction from the game model.
        if metal>.58:
            vec=node(m,'VectorMath');vec.operation='MULTIPLY'
            vec.inputs[1].default_value=(.82,.046,2.7)
            link(m,coord,'Object',vec,0);link(m,vec,0,noise,0)
            noise.inputs['Scale'].default_value=4.3
            bump.inputs['Distance'].default_value=.021
            bump.inputs['Strength'].default_value=.25*wear
            ramp.inputs[3].default_value=rough-.136*wear
            ramp.inputs[4].default_value=rough+.168*wear
            # Fine cool edge reflection over a shaded base.
            fres=node(m,'LayerWeight');fres.inputs['Blend'].default_value=.265
            mix=node(m,'MixRGB');mix.inputs[2].default_value=(*(min(1,t*1.95) for t in c),1)
            link(m,fres,'Facing',mix,0);link(m,v,0,mix,1);link(m,mix,0,bs,'Base Color')
        elif metal<.5:
            bump.inputs['Strength'].default_value=.38*wear
            bump.inputs['Distance'].default_value=.058
    return m
black=surf('Onyx',(.014,.018,.020),.59,.35)
jet=surf('Bakelite',(.008,.011,.012),.25,.51,1.2,.04)
lower=surf('Dark graphite',(.041,.047,.050),.78,.36,.88)
titan=surf('Brushed ruthenium',(.068,.078,.081),.81,.304,.74)
silver=surf('Edge highlight',(.377,.426,.413),.86,.241,.39,.42)
smoke=surf('Satin black chrome',(.064,.078,.070),.86,.28,.63,.27)
olive=surf('Green anodized titanium',(.102,.171,.045),.83,.281,.61,.32)
midori=surf('Deep bottle green',(.040,.092,.032),.75,.29,.85,.34)
leaf=surf('Chrysoberyl',(.32,.54,.091),.78,.267,.55,.31)
edgegreen=surf('Viridian enamel',(.118,.36,.027),.36,.22,.12,.41,(.041,.19,.003,.41))
brass=surf('Tarnished venom',(.125,.172,.058),.83,.254,.57)
ink=surf('Laser oxide',(.009,.012,.01),.1,.48,0)
white=surf('Etched silver',(.465,.486,.46),.58,.35,0)
green=surf('Serpent iris',(.215,.82,.009),.23,.18,0,.55,(.27,1.,.012,1.23))
acid=surf('Peridot highlight',(.47,.99,.07),.11,.18,0,.6,(.39,1.,.052,2.2))
scaleM=[surf('Scute %s'%i,(.026*i,.031*i,.032*i),.29,.45,.84,.10) for i in (.78,.907,1.,1.11)]
# Indexed finishes on the original V2 parts.
for ob in body:
    ob.hide_render=False
    k=parts[ob.name]['finish']
    m={1:titan,2:lower,3:brass,4:olive,5:lower,6:olive,7:olive,8:black,9:lower,10:jet,11:green,12:brass}.get(k,lower)
    if any(p in ob.name for p in [' / Safety',' / Release lever',' / Grip safety']):m=olive
    if 'Head' in ob.name:m=smoke
    if 'Hex drive' in ob.name:m=jet
    ob.data.materials.clear();ob.data.materials.append(m)
    if 'Slide and sights' in ob.name or ob.name.endswith(('Chassis','Grip frame','Factory compensator')):
        ob.data.materials.append(black);ob.data.materials.append(smoke)
        for f in ob.data.polygons:
            n=f.normal;x,y,z=f.center
            if abs(x)>9 and abs(n.y)>.48 and z>10:f.material_index=1
            if ob.name.endswith('Grip frame') and z < -88:f.material_index=2
# Decorative colour splits belong to the same digital sculpture.
oxide=surf('Graphite PVD',(.021,.028,.030),.76,.305,.87,.25)
silk=surf('Satin nickel bevels',(.197,.213,.214),.87,.26,.65,.22)
tint=surf('Dark olive satin',(.072,.11,.048),.80,.278,.7,.21)
blackChrome=surf('Shadow chrome',(.046,.055,.053),.91,.223,.48,.35)
for o in body:
    if any(t in o.name for t in ['Slide and sights / Head','Hex drive','Seat.0']):
        o.data.materials[0]=blackChrome
    if o.name.endswith('Turned exit liner'):
        o.data.materials[0]=blackChrome
        o.data.materials.append(silk)
        for f in o.data.polygons:
            if f.normal.y<-.68:f.material_index=len(o.data.materials)-1
    if o.name.endswith(('Slide and sights','Factory compensator','Chassis','Grip frame','Trigger','Safety','Release lever','Magazine shoe','Grip safety')):
        k=len(o.data.materials)
        for mat in [oxide,silk,blackChrome,tint,midori,lower,olive]:o.data.materials.append(mat)
        for f in o.data.polygons:
            n=f.normal;x,y,z=f.center
            if o.name.endswith('Slide and sights'):
                # Dark panels on the front and rear diagonal flutes.
                if (y< -79 or y>8) and 15<z<32 and 9.18<abs(x)<11.5 and abs(n.z)<.24:
                    f.material_index=k if abs(n.y)<.32 else k+2
                if abs(n.z)>.88 and z>31:f.material_index=k+5
                if z>35.8 and y>6:f.material_index=k
                if abs(n.x)>.39 and .43<abs(n.z)<.94 and z>30.5:f.material_index=k+5
            elif o.name.endswith('Factory compensator'):
                f.material_index=k if z>15 else k+2
                if .36<abs(n.z)<.95:f.material_index=k+5
            elif o.name.endswith('Chassis'):
                if z<4 and y<-58:f.material_index=k
                if z<9 and y<-46 and abs(n.z)>.44:f.material_index=k+2
            elif o.name.endswith('Grip frame'):
                if z<-89:f.material_index=k+5 if abs(n.z)>.31 else k
                if y<13 and z<-4:f.material_index=k
            else:
                if abs(n.x)<.26:f.material_index=k+4
                if .34<abs(n.z)<.87 and abs(n.x)>.42:f.material_index=k+3
# Strip any legacy decorative islands on the grip skin, retaining the continuous ground.
import bmesh
bm=bmesh.new();bm.from_mesh(grip.data)
islands=[f for f in bm.faces if f.material_index!=0]
if islands:bmesh.ops.delete(bm,geom=islands,context='FACES')
bm.to_mesh(grip.data);bm.free();grip.data.update()
# Viper overlay is a separate existing artwork in this model.
grip.hide_render=False
grip.data.materials.clear();grip.data.materials.append(jet)
for f in grip.data.polygons:f.material_index=0
bpy.context.view_layer.update()
def poly(name,v,f,m,bevel=0):
    data=bpy.data.meshes.new(name)
    data.from_pydata(v,[],f);data.update()
    ob=bpy.data.objects.new(name,data);sc.collection.objects.link(ob);data.materials.append(m)
    if bevel:
        b=ob.modifiers.new('Edge glints','BEVEL');b.width=bevel;b.segments=3;b.harden_normals=True
        try:ob.modifiers.new('Weighted','WEIGHTED_NORMAL').keep_sharp=True
        except: pass
    return ob
def S(name,pt,dim,m,rotation=0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36,ring_count=18,location=pt)
    o=bpy.context.object;o.name=name;o.scale=dim;o.rotation_euler.x=rotation
    for p in o.data.polygons:p.use_smooth=True
    o.data.materials.append(m);return o
def plane(name,points,u,v,m,s=1,b=.04):
    n=len(points)
    verts=[(s*x,y,z) for x in (u,v) for y,z in points]
    face=[list(range(n))[::-1],list(range(n,n*2))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
    if sum(points[i][0]*points[(i+1)%n][1]-points[(i+1)%n][0]*points[i][1] for i in range(n))*s<0:
        face=[tuple(reversed(f)) for f in face]
    return poly(name,verts,face,m,b)
def pic(name,points,r,m,closed=False):
    d=bpy.data.curves.new(name,'CURVE');d.dimensions='3D';d.resolution_u=6;d.bevel_depth=r;d.bevel_resolution=2;d.use_fill_caps=True
    sp=d.splines.new('POLY');sp.points.add(len(points)-1)
    for q,l in zip(sp.points,points):q.co=(*l,1)
    sp.use_cyclic_u=closed;ob=bpy.data.objects.new(name,d)
    sc.collection.objects.link(ob);ob.data.materials.append(m);return ob
def line(yz,x,r,m,s=1,closed=False):
    return pic('Filigree',[(s*x,y,z) for y,z in yz],r,m,closed)
def inset(points,x,y,k,h):
    return [(x+(a-x)*k,y+(b-y)*h) for a,b in points]
def label(text,xyz,width,m,sign=1):
    d=bpy.data.curves.new('Inlay','FONT');d.body=text;d.align_x='CENTER';d.align_y='CENTER'
    d.font=font;d.space_character=1.15;d.extrude=.009;d.bevel_depth=.005;d.bevel_resolution=1
    o=bpy.data.objects.new('Engraving',d);sc.collection.objects.link(o);d.materials.append(m)
    bpy.context.view_layer.update()
    o.scale=(width/max(.1,o.dimensions.x),)*3
    o.rotation_euler=Matrix(((0,0,sign),(sign,0,0),(0,1,0))).to_euler();o.location=xyz
    return o
font=bpy.data.fonts.load('C:/Windows/Fonts/bahnschrift.ttf')
# A sealed optical motif on the existing flat graphic area. No internals.
mask=[(-61.6,30.35),(2.66,30.35),(7.65,20.72),(5.32,17.45),(-53.27,17.45)]
def patch(name,loop,top,m,b):
    return plane(name,loop,top-.36,top,m,1,b)
patch('Recessed plaque',mask,11.24,black,.13)
line(mask,11.27,.108,silver,1,True)
patch('Chamfer',inset(mask,-26,23.8,.969,.887),11.49,smoke,.15)
patch('Vignette',inset(mask,-26,23.8,.925,.767),11.64,ink,.125)
def tube(name,center,radius,half,ma):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=radius,depth=half*2,location=center,rotation=(pi/2,0,0))
    ob=bpy.context.object;ob.name=name
    for f in ob.data.polygons:f.use_smooth=len(f.vertices)==4
    ob.data.materials.append(ma)
    b=ob.modifiers.new('Rounded','BEVEL');b.width=min(.132,half*.66);b.segments=3
    return ob
# Fresnel sheen and layered lime bands mimic a rich glass jewel.
crystal=surf('Vitrum',(.01,.53,.013),.22,.13,0,.62)
nt=crystal.node_tree;bs=nt.nodes['Principled BSDF']
cr=node(crystal,'TexCoord');sep=node(crystal,'SeparateXYZ')
link(crystal,cr,'Generated',sep,0)
g=node(crystal,'ValToRGB');ramp=g.color_ramp
ramp.elements[0].color=(.001,.05,.001,1)
ramp.elements[1].color=(.001,.047,.001,1)
for u,c in [(.06,(.095,.75,.01)),(.17,(.043,.43,.001)),(.32,(.052,.90,.004)),(.55,(.004,.474,.010)),(.69,(.012,.36,.001)),(.72,(.12,.68,.006)),(.755,(.006,.057,.007)),(.86,(.011,.096,.011)),(.95,(.27,.69,.065))]:
    ramp.elements.new(u).color=(*c,1.)
link(crystal,sep,'Y',g,0);link(crystal,g,0,bs,'Base Color');link(crystal,g,0,bs,'Emission Color')
bs.inputs['Emission Strength'].default_value=.49
bs.inputs['Coat Weight'].default_value=.112
bs.inputs['Specular IOR Level'].default_value=.14
tube('Luminous polished inlay',(10.2,-26,23.86),3.88,16.5,crystal)
for a in [-1,1]:
    for off,w,r,m in [(16.74,1.1,4.01,black),(17.5,.38,3.93,silver),(18.03,.64,4,midori),(18.77,.5,3.96,leaf),(19.42,.66,4.055,black),(20.23,.8,3.87,titan),(21.36,1.27,3.85,smoke),(22.32,.49,3.80,olive),(23.41,1.55,3.37,black)]:
        tube('Decorative collar',(10.17,-26+a*off,23.86),r,w*.50,m)
    S('Cabochon',(10.18,-26+a*24.,23.87),(3.36,1.65,3.36),brass)
for i in range(21):
    y=-40.75+1.475*i;z0=21.32;z1=z0+(1.64 if not i%5 else 2.55)
    pic('Index',[(10.21+sqrt(3.88**2-(z-23.86)**2),y,z) for z in [z0+(z1-z0)*j/8 for j in range(9)]],.09 if i%5 else .134,ink)
# Dark jewel, index band and a curved meniscus reflection.
for i in range(29):
    y=rng.uniform(-41.25,-10.65)
    z=rng.uniform(23.73,25.42)
    r=rng.uniform(.046,.173)
    if i in (3,6,8,18):r*=2.12
    x=10.213+sqrt(3.88**2-(z-23.86)**2)
    S('Bubble',(x,y,z),(.053,r,r*.92),midori)
    S('Rim glint',(x+.047,y+.04*r,z+.43*r),(.012,r*.55,r*.194),acid)
def glint(y,z):return (10.232+sqrt(3.88**2-(z-23.86)**2),y,z)
def water(t):return 25.64+.055*sin(t*pi*2)+.28*(abs(t-.5)*2)**9
pic('Glass seam',[glint(-42+32*i/100,water(i/100)) for i in range(101)],.079,midori)
pic('Surface highlight',[glint(-42+32*i/100,water(i/100)-.076) for i in range(101)],.034,acid)
for n in [0,1,2,3,4]:
    y=-40.75+n*7.375
    pic('Graduation',[glint(y-.48,21.04),glint(y+.48,21.04)],.074,ink)
for a in [-1,1]:
    y=-26+a*25.87
    fang=[(y+a*2,29.65),(y-a*4.1,29.65),(y-a*2.45,28.15),(y-a*1.56,24.93),(y-a*1.92,20.16),(y+a*.71,23.28),(y+a*1.8,26.68)]
    plane('Silver fang',fang,11.74,14.58,silver,1,.11)
    plane('Fang facet',[fang[0],(y-a*.68,28.18),(y-a*.81,24.05),fang[4],fang[5],fang[6]],14.54,14.64,titan,1,.032)
    line([(y+a*1,29.15),(y-a*.56,28.17),(y-a*.88,25.9)],14.68,.093,olive)
line([(-49.5,29.78),(-42.3,29.78),(-40.91,28.94),(-11,28.94),(-9.6,29.78),(-3.09,29.78)],11.77,.138,edgegreen)
# Right graphic stays below the V2 asymmetric opening.
blade=[(-54,21.13),(5.2,21.13),(7,18.99),(5.1,17.85),(-51.8,17.85)]
plane('Right flank graphic',blade,10.89,11.24,black,-1,.102)
line([(-52.6,20.94),(-42,20.94),(-39.6,20.44)],11.3,.103,leaf,-1)
label('V E N O M    B I T E    / /    V B - 0 1',(-11.31,-21.36,19.39),36.3,white,-1)
# R2 graphic system: interrupted jade stripe, understated serial strip.
for s in (1,-1):
    label('P I T   V I P E R   2 0 1 1     / /     V B - 0 1   L',(12.019*s,-89.1,9.15),57,white,s)
    # Broken highlight on the bevel is legible from the oblique camera.
    for j in range(3):
        y=-55.35+j*3.42
        line([(y,11.25),(y+1.74,9.53),(y+6.27,8.22),(y+8.45,5.95)],11.975,.128 if j!=1 else .205,[midori,leaf,olive][j],s)
    # Two satin bands on the new forward contour.
    for j in range(2):
        lane=-140.2+j*2.19
        line([(lane,23.23),(lane+4.8,16.46)],11.956,.225 if j==1 else .118,olive if j==0 else leaf,s)
    for j in range(3):
        y=11.35+j*3.39
        line([(y,32.07),(y+1.17,29.59)],11.702,.152,olive,s)
    # Brushed strip between the front graphic field and serial.
    line([(-130,10.31),(-122.95,10.31),(-120.9,8.0)],11.974,.18,midori,s)
    line([(-129.2,9.57),(-123.49,9.57),(-122.2,8.10)],11.974,.095,leaf,s)
    # Small engraved repeats carry the liquid index language forward.
    for j in range(7):
        y=-117.38+j*.91
        line([(y,8.005),(y,8.66+(.52 if j%3==0 else 0.))],11.978,.072,olive if j==0 else blackChrome,s)
    # Rail-side marker in muted olive.
    for j in range(4):
        y=-67+j*1.52
        line([(y,14.39),(y+.48,13.36)],11.728,.108,olive,s)
# Colour break over the existing tip only.
stripe=surf('Green-black lip',(.034,.045,.046),.83,.265,.77,.31)
bs=stripe.node_tree.nodes['Principled BSDF']
coord=node(stripe,'TexCoord');separate=node(stripe,'SeparateXYZ')
link(stripe,coord,'Generated',separate,0)
paint=node(stripe,'ValToRGB')
pr=paint.color_ramp
pr.elements[0].color=(.114,.124,.126,1);pr.elements[1].color=(.019,.024,.025,1)
pr.interpolation='CONSTANT'
for t,col in [(.08,(.026,.034,.038)),(.16,(.016,.021,.019)),(.185,(.081,.098,.101)),(.215,(.018,.023,.024)),(.25,(.061,.075,.078)),(.28,(.014,.019,.020)),(.34,(.143,.244,.032)),(.418,(.016,.020,.024)),(.52,(.058,.066,.069)),(.57,(.025,.033,.035))]:
    pr.elements.new(t).color=(*col,1)
link(stripe,separate,'Y',paint,0);link(stripe,paint,0,bs,'Base Color')
bpy.data.objects['PV2 / Turned exit liner'].data.materials[0]=stripe
# Follow the existing viper grip artwork with individual satin scales.
def sample(ob,y,z,s):
    result=ob.ray_cast(Vector((s*55,y,z)),Vector((-s,0.,0.)))
    return abs(result[1].x) if result[0] else 0.
def gy(z):
    return 40.0-(z+59)*.34
def panel(u,v):
    return gy(v)+u,v+.224*u
# Continuous black micro-texture. No crest islands, marks or eye inlays.
verts=[];faces=[];materials=[]
for side in (1,-1):
    for i in range(42):
        v=-27.8-1.695*i
        for j in range(-15,16):
            u=(j+.5*(i%2))*2.05
            outline=[(-.966,.358),(-.595,.77),(0,1.02),(.595,.77),(.966,.358),(.956,-.41),(.53,-.86),(0,-1.172),(-.53,-.86),(-.956,-.41)]
            uv=[panel(u+du,v+dv) for du,dv in outline]
            pts=[sample(grip,y,z,side) for y,z in uv]
            if min(pts)<6. or max(pts)-min(pts)>2.6:continue
            a=len(verts);k=len(uv)
            mat=rng.choice([0,1,1,1,1,2,2,3])
            for size,rise in [(1.,.023),(.818,.175),(.66,.172)]:
                for du,dv in outline:
                    y,z=panel(u+du*size,v+dv*size)
                    x=sample(grip,y,z,side)
                    verts.append((side*(x+rise+.038*dv),y,z))
            for t in range(k):
                nex=(t+1)%k
                for q in (0,k):
                    faces.append((a+q+t,a+q+nex,a+q+nex+k,a+q+t+k)[::-side])
                    materials.append(mat)
            faces.append(tuple(a+2*k+j for j in range(k))[::-side]);materials.append(mat)
scales=poly('Continuous black micrograin',verts,faces,scaleM[0])
for m in scaleM[1:]:scales.data.materials.append(m)
for f,i in zip(scales.data.polygons,materials):
    f.material_index=i;f.use_smooth=len(f.vertices)==4
# Finer grain on the existing upper grip.
cap=bpy.data.objects['PV2 / Grip frame']
crest_back=bpy.data.objects['PV2 / Chassis']
V=[];F=[];M=[]
for side in [1,-1]:
    for i in range(23):
        z=6.8-1.68*i
        for j in range(24):
            y=11.6+1.94*(j+.5*(i%2))
            if ((y-25.6)**2+(z+1.8)**2)**.5<6.45:continue
            if z<-8 and y<23.2-.23*(z+8):continue
            if y>41.-.28*z or y<13.-.33*z:continue
            if z>-0.4+(y-11.6)*.37 and y<26:continue
            if z>5.4-.22*max(0,y-28):continue
            if z<-27.3:continue
            ov=[(y+.958*cos(p*pi/3),z+.958*sin(p*pi/3)) for p in range(6)]
            samples=[sample(cap,a,b,side) for a,b in ov]
            if min(samples)<12.15 or max(samples)-min(samples)>.57:continue
            if any(sample(crest_back,a,b,side)>d-.05 for d,(a,b) in zip(samples,ov)):continue
            q=len(V);m=rng.choice((0,0,1,1,2))
            for r,h in [(.943,.027),(.79,.135),(.71,.098)]:
                for d,(a,b) in zip(samples,ov):
                    V.append((side*(d+h),y+(a-y)*r,z+(b-z)*r))
            for p in range(6):
                t=(p+1)%6
                for layer in [0,6]:
                    F.append(tuple(q+layer+n for n in [p,t,6+t,6+p])[::side]);M.append(m)
            F.append(tuple(q+12+p for p in range(6))[::side]);M.append(0)
if V:
    cheek=poly('Rakers',V,F,scaleM[0])
    for m in scaleM[1:]:cheek.data.materials.append(m)
    for f,m in zip(cheek.data.polygons,M):f.material_index=m
# Slim fitted color line near the foot of the grip, following the host curvature.
base=bpy.data.objects['PV2 / Grip frame']
for s in [1,-1]:
    for offset,r,m in [(0,.52,midori),(.31,.14,leaf)]:
        pts=[]
        for j in range(192):
            y=21.8+j*.341;z=-104.97+.229*(y-21.8)+offset
            x=sample(base,y,z,s)
            if x>7:pts.append((s*(x+.067),y,z))
        if pts:pic('Satin heel piping',pts,r,m)
    for z,y,ob in [(-1.56,25.87,base),(-2.1,-41.1,bpy.data.objects['PV2 / Chassis'])]:
        x=sample(ob,y,z,s)
        if x>2:
            pts=[(s*(x+.039),y+.974*cos(q*pi/20),z+.974*sin(q*pi/20)) for q in range(40)]
            pic('Jade rim',pts,.085,leaf,True)
# Small V adornment on the central top flat.
top=bpy.data.objects['PV2 / Slide and sights']
for s in [-1,1]:
    pts=[]
    for x,y in [(s*2.3,-75),(s*5.64,-68),(s*5.64,-32),(s*3.58,-28)]:
        result=top.ray_cast(Vector((x,y,60)),Vector((0,0,-1)))
        if result[0]:pts.append((x,y,result[1].z+.028))
    if len(pts)>1:pic('Crown line',pts,.137,olive)
# Orthographic art plates. No camera perspective on the elevations.
world=bpy.data.worlds.new('Silk bounce');sc.world=world;world.use_nodes=True
bg=world.node_tree.nodes['Background'];bg.inputs[0].default_value=(.096,.107,.113,1);bg.inputs[1].default_value=.68
def point(o,p,focus):
    o.location=p;o.rotation_euler=(Vector(focus)-Vector(p)).to_track_quat('-Z','Y').to_euler()
def soft(p,w,h,power,col):
    led=bpy.data.lights.new('Strip','AREA');led.shape='RECTANGLE';led.size=w;led.size_y=h;led.energy=power;led.color=col
    o=bpy.data.objects.new('Studio',led);sc.collection.objects.link(o)
    point(o,p,mid)
for s in [-1,1]:
    soft((181*s,-117,208),258,87,874000,(.90,.95,1.))
    soft((75*s,231,60),55,301,825000,(1.,.978,.87))
    soft((146*s,-85,-194),303,52,300000,(.64,.76,.86))
    soft((71*s,-206,31),28,199,420000,(.94,.96,.99))
    soft((213*s,-71,32),79,12,56200,(1.,1.,1.))
soft((9,2,255),316,69,712000,(1.,1.,.98))
cd=bpy.data.cameras.new('Plate camera');cd.type='ORTHO';cd.clip_end=4000
camera=bpy.data.objects.new('Elevation',cd);sc.collection.objects.link(camera);sc.camera=camera
sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=True
sc.cycles.max_bounces=4;sc.cycles.use_adaptive_sampling=True
sc.cycles.adaptive_threshold=.078
sc.render.film_transparent=True
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
def art(name,focus,offset,frame,w,h,twist=0,custom=None):
    point(camera,Vector(focus)+Vector(offset),focus)
    if custom:camera.rotation_euler=custom
    if twist:camera.rotation_euler=(camera.rotation_euler.to_quaternion()@Quaternion((0,0,1),twist)).to_euler()
    cd.ortho_scale=frame
    sc.render.resolution_x=w;sc.render.resolution_y=h
    sc.render.filepath=str(output/(name+'.png'))
    bpy.ops.render.render(write_still=True)
    print('PV2ART',name,flush=True)
mode=sys.argv[-1]
if mode=='study':
    sc.cycles.samples=6
    art('LookDevelopment',mid,(410,0,0),259,1536,1032)
else:
    sc.cycles.samples=17
    if mode!='angles':
        art('Port',mid,(425,0,0),259,3280,2144)
        art('Reverse',mid,(-425,0,0),259,2200,1438)
        art('Crown',mid,(0,0,425),259,2392,488,custom=(0,0,pi/2))
        art('Fore',mid,(0,-425,0),169,508,1540)
        art('Jewel',(12,-26,23.8),(475,-61,103),80,1480,784)
        art('Grip',(15,40,-55),(441,118,109),63,1240,1072,twist=.19)
    art('Beauty',mid+Vector((0,0,15)),(488,-212,144),256,3040,2320,twist=-.095)
    art('Nose',(2,-119,19),(363,-232,181),81,1500,896,twist=-.042)
    art('RearDetail',(1,37,14),(137,320,140),82,1440,868,twist=.105)
