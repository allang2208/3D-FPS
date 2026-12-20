"""BL-01 | Blessed Laser. Native, editable mm concept. No game imports, no changes to R3/R4.
Run in Blender 5.1 background with -- <concept source> <work> [angle ...].
"""
from pathlib import Path
# Reuse the project's own solid modelling tools and type conventions, excluding all red laser geometry.
rl=Path(__file__).resolve().parent.parent/'RedLaser_20261219'/'concept.py'
lib=rl.read_text(encoding='utf-8-sig')
exec(compile(lib[:lib.index('body=surface(')]+lib[lib.index('# Each part'):lib.index('# Import only')],str(rl),'exec'))
body=surface('BL 01  /  Graphite • satin',(.032,.036,.043),1,.425,.014,9.5)
armor=surface('BL 02  /  Smoked titanium',(.056,.061,.066),1,.37,.011,12.4)
edge=surface('BL 03  /  Burnished gunmetal',(.112,.12,.134),1,.32,.006,16)
cap=surface('BL 04  /  Black chromium',(.013,.016,.021),1,.33,.0085,12)
onyx=surface('BL 05  /  Vitreous black • recess',(.004,.006,.0105),0,.33,.0025,10,coat=.13)
seal=surface('BL 06  /  Nitrile',(.005,.006,.0075),0,.59,.028,8)
rubber=surface('BL 07  /  Pressure pad',(.014,.016,.019),0,.63,.028,7)
brass=surface('BL 08  /  Old gold',(.34,.166,.047),1,.365,.006,12)
gold=surface('BL 09  /  Pale champagne',(.72,.45,.187),1,.285,.006,14)
light=surface('BL 10  /  Gold polished breaks',(.94,.715,.39),1,.211,.003,14)
ivory=surface('BL 11  /  Ceramic inscription',(.49,.42,.299),0,.48,.005,11)
shadow=surface('BL 12  /  Black oxide',(.002,.0025,.003),0,.82)
glass=surface('BL 13  /  Amber optic',(.46,.133,.008),1,.106,emit=((.92,.26,.001),.25),coat=.42)
lensrim=surface('BL 14  /  Optic edge',(.08,.019,.001),1,.165,coat=.47)
hot=surface('BL 15  /  Amber core',(.95,.28,.01),0,.17,emit=((1,.295,.005),8),coat=.24)
spark=surface('BL 16  /  Inner aperture',(.93,.5,.04),0,.17,emit=((1,.68,.143),22))
smoke=surface('BL 17  /  Engraved steel',(.245,.24,.213),1,.41,.003,16)
ink=ivory
exec(compile(lib[lib.index('fonts={}'):lib.index("section('02")],str(rl),'exec'))

def center_shape(pts,x,y,kx,ky=None):
    if ky is None:ky=kx
    return [(x+(a-x)*kx,y+(b-y)*ky) for a,b in pts]
def profile(d,w,h,c):return (d,octagon(0,0,w,h,c))
def rail(name,ax,pts,d,e,width,mat,b=.01):
    for a,l in zip(pts,pts[1:]):
        du,dv=l[0]-a[0],l[1]-a[1]
        length=math.hypot(du,dv)
        poly=rotated(rounded(0,0,length+width*.96,width,width*.495,3),.5*(a[0]+l[0]),.5*(a[1]+l[1]),math.atan2(dv,du))
        extr(name,ax,poly,d,e,mat,b)
def oct_frame(name,x0,x1,width,height,cut,wall,mat,b=.054):
    pts=octagon(0,0,width,height,cut);inside=octagon(0,0,width-2*wall,height-2*wall,cut-.58*wall)
    v=[(x,y,z) for x,P in [(x0,pts),(x1,pts),(x1,inside),(x0,inside)] for y,z in P]
    f=[(k*8+i,k*8+(i+1)%8,(k+1)%4*8+(i+1)%8,(k+1)%4*8+i) for i in range(8) for k in range(4)]
    return finish(mesh(name,v,f,mat),b)
def mount_screw(host,ax,u,v,d,s,r,phase=.0,backing=()):
    # Cut the housing and sit the head below its surface. All depth references are local.
    n=48
    for target in (host,*backing):
        if target is None:continue
        bpy.context.view_layer.objects.active=target
        for mod in list(target.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        width=r if target==host else r*.80
        subtract(target,disc('Counterbore',ax,u,v,width,d-s*r*.947,d+s*r*.62,None,-1,n))
    layers=[(1.023,-.89,0),(1.023,-.046,0),(.989,.008,0),(.91,-.086,0),(.9,-.45,0),(.795,-.45,0),(.788,-.265,0),(.711,-.192,0),(.428,-.192,.081),(.37,-.265,.071),(.35,-.65,.067),(.30,-.694,.055)]
    verts=[];faces=[]
    for rad,z,w in layers:
        for j in range(n):
            a=j*tau/n;t=rad+w*(cos(6*a)+.12*cos(12*a))
            verts.append(xyz(ax,d+s*z*r,u+t*r*cos(a+phase),v+t*r*sin(a+phase)))
    for k in range(len(layers)-1):
        faces.extend((j+n*k,(j+1)%n+n*k,(j+1)%n+n*(k+1),j+n*(k+1)) for j in range(n))
    faces.extend([list(range(n-1,-1,-1)),list(range(len(verts)-n,len(verts)))])
    o=mesh('Stepped captive  /  six lobe',verts,faces,cap)
    for m in (edge,shadow,armor):o.data.materials.append(m)
    for p in o.data.polygons:
        p.material_index=[0,1,3,0,2,0,1,3,1,0,2,2][min(11,p.index//n)]
    finish(o,.018,2)

# Real fitted predecessor in the same optical coordinate system.
reference=section('00   |   M4 • previous blessed mesh')
source=root/'SourceAssets/DualTactical20261008/FitReview/Repaired/M4-blessed_laser-1.blend'
with bpy.data.libraries.load(str(source),link=False) as (a,b):b.objects=['SM_blessed_laser_1']
old=link(b.objects[0])
old.data.transform(Matrix.Translation((-42.43,0,0))@Matrix.Diagonal((-1000.,1000.,-1000.,1.)))
old.name='M4 blessed laser  /  old fitted shell'
slot=next(i for i,m in enumerate(old.data.materials) if m.name.startswith('Tactical_Fitted_Bearing'))
faces=[f for f in old.data.polygons if f.material_index==slot]
ids=sorted({j for f in faces for j in f.vertices});rev={j:i for i,j in enumerate(ids)}
for i,m in enumerate((body,gold,cap,lensrim,hot,cap)):old.data.materials[i]=m
reference.hide_render=True;reference.hide_viewport=True
section('01   |   Interface and optical references')
bearing=mesh('M4  /  original fitted lands',[tuple(old.data.vertices[i].co) for i in ids],[[rev[j] for j in f.vertices] for f in faces],cap)
for tag,d in [('Emitter',-42.43),('AimGuide',-72.43)]:
    o=link(bpy.data.objects.new(tag,None));o.location.x=d;o.empty_display_size=2
scene['reference']='M4-blessed_laser-1 • emitter at -42.43, 0, 0. Presentation in mm. No UE changes.'
scene['parent_source']=source.relative_to(root).as_posix()
scene['concept']='BL-01  |  reflected solar inlay. No emission outside the nose.'
section('02   |   Tapered split armour')
shell=sweep('Faceted sealed capsule',X,[profile(-35.42,24.3,26.1,6.1),profile(-29.76,26.82,30.55,5.74),profile(27.7,26.82,30.55,5.74),profile(34.23,23.3,24.84,6.22)],body,.37)
# Narrow seal between front segment and long opaque housing.
slab('Housing • soft joint',X,0,0,24.01,25.9,5.76,-35.95,-35.34,seal,.098)
front=sweep('Obsidian cowl',X,[profile(-38.68,24.52,26.85,6.47),profile(-36.56,25.83,28.59,6.32),profile(-35.82,25.83,28.59,6.32)],cap)
subtract(front,disc('Tool',X,0,0,9.68,-41.,-35.48,None,-1,144))
finish(front,.204,4)
oct_frame('Aurum • primary shoulder',-36.95,-35.7,26.36,29.08,6.57,1.76,gold,.131)
oct_frame('Fine polished fillet',-37.12,-36.89,26.11,28.86,6.4,.33,light,.058)
oct_frame('Front recess lip',-38.84,-38.24,24.61,26.94,6.29,.66,armor,.081)
# Heel
slab('Heel • seam',X,0,0,23.,24.7,6.02,34.15,34.75,seal,.073)
heel=sweep('Tail shield',X,[profile(34.62,23.92,25.13,6.13),profile(35.69,23.92,25.13,6.13),profile(37.25,21.64,23.47,5.54)],cap,.185)
oct_frame('Heel • champagne thin line',34.76,35.62,24.24,25.56,6.12,.91,gold,.108)
# Side armour forms a hatched leading horn and a long asymmetric shield.
P=[(-29.58,-5.84),(-25.20,-10.19),(-15.01,-10.19),(-12.39,-7.83),(-.41,-7.83),(3.05,-10.54),(22.30,-10.54),(27.78,-5.06),(27.78,5.95),(23.04,10.39),(3.65,10.39),(.69,8.14),(-17.4,8.14),(-20.01,10.12),(-26.3,10.12),(-29.58,6.36)]
for s in (-1,1):
    D=lambda d:s*d
    gasket=extr('Isolation gasket',Y,center_shape(P,0,0,1.011,1.034),D(12.19),D(13.62),seal,.143)
    gilt=extr('Lower gilt reveal',Y,center_shape(P,0,0,1.002,1.012),D(13.39),D(13.71),brass,.109)
    blade=extr('Side escutcheon',Y,P,D(13.53),D(14.17),armor)
    for x,z in ((-25.68,-5.49),(-24.1,6.45),(23.72,4.96),(23.15,-5.92)):
        mount_screw(blade,Y,x,z,D(14.17),s,1.435,x*.11,(gilt,gasket,shell))
    # An open-ended groove in the upper lip echoes the long halo needle.
    crown=[(-19.0,6.75),(-16.3,4.32),(-1.46,4.32),(.92,6.75)]
    subtract(blade,extr('Tool',Y,crown,D(13.71),D(15),None))
    extr('Micro recess',Y,center_shape(crown,-9,5.52,.97,.93),D(13.67),D(13.812),cap,.043)
    extr('Sunlit return',Y,[(-17.70,6.192),(-17.1,5.72),(-3.7,5.72),(-2.21,6.192)],D(13.784),D(13.96),gold,.038)

    for x in (-20.38,-18.54,-16.7,-14.86):
        q=rotated(rounded(0,0,1.05,3.73,.46),x,-5.42,-.489)
        # Dark, machined fish-gill pockets cut before the finish modifier.
        ob=extr('Carbide',Y,q,D(13.18),D(16),None)
        for mod in blade.modifiers:mod.show_viewport=False
        subtract(blade,ob)
        for mod in blade.modifiers:mod.show_viewport=True
        extr('Gill • shadow',Y,center_shape(q,x,-5.42,.95),D(13.69),D(13.76),cap,.017)
    finish(blade,.169,4)
    # Tapered guard wings follow the two shoulder planes.
    for zsign in (-1,1):
        # Put the highlight bands directly on the 45 degree chamfer, not on an unsupported vertical face.
        def applique(poly,name,bias,depth,m):
            def loc(x,t,u):
                return (x,D(13.41-t*.7071+u*.7071),zsign*(9.535+t*.7071+u*.7071))
            nv=len(poly)
            points=[loc(a,t,u) for u in (bias,bias+depth) for a,t in poly]
            f=[tuple(reversed(range(nv))),tuple(range(nv,2*nv))]+[(i,(i+1)%nv,(i+1)%nv+nv,i+nv) for i in range(nv)]
            return finish(mesh(name,points,f,m),.082)
        applique([(-29.22,1.46),(-24.1,1.46),(-20.95,3.21),(-9.3,3.21),(-5.52,6.51),(-26.2,6.51),(-29.22,4.72)],'Front chamfer plate',-.19,.615,cap)
        applique([(-29.27,2.44),(-25.59,2.44),(-22.34,4.18),(-11.43,4.18),(-8.84,5.62),(-22.86,5.62),(-26.10,3.71),(-29.27,3.71)],'Gilt flash • spear',.385,.27,gold)
        applique([(18.5,5.73),(22.8,2.28),(27.21,2.28),(27.21,3.52),(23.43,3.52),(20.2,5.73)],'Aft inlay • return',-.07,.34,gold)


section('03   |   Sun dial • gem cut and chased gold')
def relief(name,ax,poly,d,sign,h,m,trim=.82):
    # Double-chamfer chasing, broad opaque foot, narrow reflective land.
    x=sum(a for a,b in poly)/len(poly);y=sum(b for a,b in poly)/len(poly)
    seq=[(d-.026,1.),(d+h*.32,1.),(d+h*.83,trim+.048),(d+h,trim)]
    return sweep(name,ax,[(sign*t,center_shape(poly,x,y,k)) for t,k in seq],m,.009)
sun_x=10.25
for s in [-1,1]:
    D=lambda d:s*d
    disc('Sun • dark sealed well',Y,sun_x,0,8.81,D(14.11),D(14.245),body,.043)
    ring('Circle I • compass hairline',Y,sun_x,0,8.93,8.82,D(14.12),D(14.25),brass,.018)
    ring('Circle II • orbit',Y,sun_x,0,6.685,6.606,D(14.20),D(14.302),gold,.016)
    for j in range(32):
        a=j*tau/32
        if j%8==0:
            end=8.86 if j%16 else 10.39
            q=[(3.85,0),(4.95,-.618),(end,0),(4.95,.618)]
            relief('Cardinal ray',Y,rotated(q,sun_x,0,a),14.253,s,.23,gold)
            relief('Cardinal facet',Y,rotated([(4.48,0),(5.1,-.095),(end-.97,0),(5.1,.19)],sun_x,0,a),14.465,s,.046,light)
        else:
            long=j%4==0
            r=8.25 if long else 7.34 if j%2==0 else 6.04
            w=.382 if long else .265 if j%2==0 else .132
            relief('Gilded ray',Y,rotated([(3.96,-w*.51),(4.56,-w),(r,0),(4.56,w),(3.96,w*.51)],sun_x,0,a),14.258,s,.15 if long else .118,gold if j%2==0 else light,.76)
    for j in range(32):
        if j%4==0:continue
        a=j*tau/32
        relief('Hour • short',Y,rotated([(7.95,-.054),(8.38,-.083),(8.38,.083),(7.95,.054)],sun_x,0,a),14.24,s,.053,brass)
    disc('Sun • core',Y,sun_x,0,3.95,D(14.213),D(14.495),onyx,.121)
    ring('Sun • outer polished ridge',Y,sun_x,0,3.77,3.36,D(14.437),D(14.685),gold,.067)
    ring('Sun • needle line',Y,sun_x,0,3.11,2.99,D(14.431),D(14.58),light,.028)
    ring('Sun • hub',Y,sun_x,0,1.75,1.49,D(14.48),D(14.741),brass,.061)
    disc('Sun • non-luminous signet',Y,sun_x,0,1.55,D(14.489),D(14.74),gold,.157,64)
    for j in range(8):
        a=j*tau/8
        q=[(.12,.0),(1.01,-.40),(1.46,0),(1.01,.4)]
        relief('Sun • rosette',Y,rotated(q,sun_x,0,a),14.725,s,.126,light if j%2==0 else brass)
        q=[(1.53,0),(1.88,-.294),(2.84 if j%2==0 else 2.38,0),(1.88,.294)]
        relief('Sun • inner rose',Y,rotated(q,sun_x,0,a),14.49,s,.15,light)
    # One long tapered rule and two satellite needles. Gold stays physically reflective.
    relief('Long needle • west',Y,[(-27.96,.0),(-23.9,-.251),(1.64,-.145),(2.15,0),(1.64,.145),(-23.9,.251)],14.17,s,.176,gold,.924)
    for z in [-.87,.87]:
        relief('Trailing ray',Y,[(-24,z),(-18.04,z-.066),(.12,z-.064),(.89,z),(-18,z+.094)],14.173,s,.103,brass)
    relief('Short needle • east',Y,[(18.56,0),(19.78,-.162),(26.9,0),(19.78,.162)],14.183,s,.146,gold)
    relief('Guidestar',Y,[(-24.85,0),(-24.,-.78),(-23.15,0),(-24,.78)],14.312,s,.133,gold)
    for x in (-26.89,25.7):
        for z in (-2.74,2.74):
            disc('Pilot inlay',Y,x,z,.245,D(14.105),D(14.224),brass,.037,32)
# Dark recessed single aperture, graduated champagne bezel and optical interference layers.
section('04   |   Concentric optical stack')
disc('Closed floor',X,0,0,9.59,-36.23,-35.145,shadow,.092)
oct_frame('Nose • armour step',-41.23,-38.37,21.33,22.41,5.97,2.62,cap,.243)
oct_frame('Knife bevel • chamfered perimeter',-41.535,-41.15,20.84,21.92,5.86,1.127,armor,.108)
ring('Recess • shade',X,0,0,9.71,6.813,-41.52,-35.66,cap,.095)
turn('Double lip • machined bronze',X,0,0,[(-40.97,9.21),(-41.98,9.21),(-42.43,8.704),(-42.43,8.17),(-41.97,7.66),(-41.81,7.15),(-40.15,7.15)],brass,160,.054)
ring('Lip • fine outer gilt',X,0,0,8.69,8.267,-42.44,-42.31,gold,.034)
ring('Baffle • stepped inner field',X,0,0,7.752,6.454,-42.02,-37.12,cap,.1)
for j in range(6):
    ring('Optical rib',X,0,0,6.71,6.12-j*.106,-41.74+j*.52,-41.423+j*.52,body,.067)
for j in range(12):
    a=tau*j/12
    r=rotated(rounded(8.45,0,.342,.535,.13),0,0,a)
    extr('Lens • spanner mark',X,r,-42.456,-42.396,cap,.014)
ring('Retainer • champagne',X,0,0,5.903,5.091,-38.92,-37.3,gold,.139)
ring('Lip • inside light',X,0,0,5.167,4.955,-38.68,-37.77,brass,.046)
ring('Seal • aperture',X,0,0,5.1,4.81,-38.39,-36.52,lensrim,.052)
def lens_x(r):return -38.63+.947*(r/4.955)**2
lens=sweep('Glass • amber meniscus',X,[(lens_x(r),circle(0,0,r,144)) for r in [.15,.5,1,1.5,2,2.4,2.8,3.3,3.7,4.06,4.42,4.69,4.96]]+[(-36.,circle(0,0,4.96,144))],glass)
for f in lens.data.polygons:f.use_smooth=True
t=glass.node_tree;p=t.nodes.get('Principled BSDF')
tex=t.nodes.new('ShaderNodeTexCoord');tex.location=(-940,158)
ds=t.nodes.new('ShaderNodeVectorMath');ds.operation='DISTANCE';ds.inputs[1].default_value=(-38.63,0,0);ds.location=(-735,158)
ramp=t.nodes.new('ShaderNodeValToRGB');ramp.location=(-346,190)
t.links.new(tex.outputs['Object'],ds.inputs[0])
mul=t.nodes.new('ShaderNodeMath');mul.operation='MULTIPLY';mul.inputs[1].default_value=.20;mul.location=(-565,110)
t.links.new(ds.outputs['Value'],mul.inputs[0]);t.links.new(mul.outputs[0],ramp.inputs[0])
rc=ramp.color_ramp;rc.elements.remove(rc.elements[1]);rc.elements[0].color=(1,.76,.06,1)
for i,v in [(.16,(1,.50,.009)),(.39,(.94,.25,.001)),(.55,(.39,.073,.002)),(.665,(.125,.026,.0006)),(.696,(.815,.42,.013)),(.725,(.22,.083,.001)),(.874,(.063,.008,.001)),(.96,(.57,.16,.001))]:rc.elements.new(i).color=(*v,1)
for attr in ['Base Color','Emission Color']:t.links.new(ramp.outputs[0],p.inputs[attr])
p.inputs['Emission Strength'].default_value=.74
disc('Lens • gold aperture',X,0,0,.91,-38.68,-38.16,hot,.046)
disc('Emitter point',X,0,0,.45,-38.7,-38.50,spark,.042)

# Fully solid rear rubber switch and low-profile controls. No illuminated housing slits.
section('05   |   Tail and controls')
disc('Wheel • gasket',X,0,0,10.27,37.02,37.8,seal,.155)
ridged('Wheel • 52 flutes',X,0,0,10.04,.393,37.68,40.13,52,body,.079)
ring('Wheel • turned profile',X,0,0,9.57,7.66,40.,40.57,edge,.142)
ring('Wheel • gold vein',X,0,0,9.44,8.93,40.425,40.784,gold,.091)
ring('Wheel • soft interior',X,0,0,8.96,7.59,40.39,41.17,cap,.117)
disc('Plunger • black',X,0,0,7.81,37.7,41.38,seal,.289)
disc('Plunger • face',X,0,0,7.19,41.2,41.79,rubber,.29)
for i in range(-4,5):
    h=2*math.sqrt(36-(i*1.23)**2)
    soft('Tail key • real traction',X,i*1.23,0,.872,h,.42,41.61,42.43,rubber,.244)
for y in [-8.16,8.16]:
    for z in [-7.96,7.96]:
        mount_screw(heel,X,y,z,37.25,1,.81,z)
# Low top spine with dual-step pressure key and one thumbwheel.
top=slab('Cap • inset ridge',Z,-.25,0,52.82,14.4,2.56,15.016,15.94,cap,-1)
for x in (-23.87,23.41):
    for y in (-4.24,4.24):mount_screw(top,Z,x,y,15.94,1,1.06,x,(shell,))
finish(top,.171,4)
for s in (-1,1):
    rail('Flush longitudinal trim',Z,[(-19.70,s*6.64),(-6.67,s*6.64)],15.912,16.012,.28,gold,.023)
    rail('Flush longitudinal trim',Z,[(-.32,s*6.64),(18.97,s*6.64)],15.912,16.012,.28,gold,.023)
dx=-12.97
disc('Zero wheel • heel',Z,dx,0,6.42,15.91,16.47,body,.132)
disc('Zero wheel • axle',Z,dx,0,5.83,16.25,17.081,brass,.075)
ridged('Zero wheel • knurl',Z,dx,0,6.043,.319,16.86,18.62,40,cap,.054)
disc('Zero wheel • satin',Z,dx,0,5.51,18.52,18.84,armor,.117)
ring('Zero wheel • hairline',Z,dx,0,5.415,5.253,18.79,18.91,gold,.024)
for i in range(32):
    a=tau*i/32
    long=i%4==0
    extr('Rotation index',Z,rotated(rounded(4.41 if long else 4.69,0,1.161 if long else .576,.206 if long else .123,.057,3),dx,0,a),18.79,18.899,light if long else gold,.018)
disc('Zero wheel • isolator',Z,dx,0,3.39,18.744,18.96,seal,.082)
nut=disc('Zero wheel • key',Z,dx,0,3.083,18.835,19.378,edge,-1)
subtract(nut,extr('Slot',Z,rotated(rounded(0,0,4.91,.78,.348),dx,0,.34),19.046,20.62,None))
finish(nut,.088)
extr('Slot floor',Z,rotated(rounded(0,0,4.87,.763,.34),dx,0,.34),19.011,19.067,onyx)
extr('Witness',Z,[(dx-.65,-7.15),(dx+.65,-7.15),(dx,-6.45)],15.89,16.115,gold,.025)
slab('Press • metal rim',Z,7.885,0,26.8,11.81,2.49,15.79,16.54,armor,.196)
slab('Press • champagne seam',Z,7.885,0,25.73,10.64,2.21,16.38,16.667,brass,.089)
slab('Press • seal',Z,7.885,0,25.38,10.32,2.11,16.50,16.982,seal,.096)
slab('Press • pad',Z,7.885,0,24.26,9.448,2.04,16.68,17.51,rubber,.264)
for side in (-1,1):
    for j in range(4):
        x=7.885+side*(4.713+1.84*j)
        soft('Grip rib • rounded',Z,x,0,1.021,7.245-j*.59,.473,17.345,18.274,rubber,.269)
ring('Power • hairline',Z,7.885,0,2.51,2.28,17.487,17.556,ivory,.026)
for i in range(4):
    relief('Pressure pad • star',Z,rotated([(0,0),(.45,-.39),(1.878,0),(.45,.39)],7.885,0,pi*.5*i),17.51,1,.127,gold)


section('06   |   Mount • shouldered jaw')
slab('Bridge • receiver heel',Z,5.75,0,48.7,17.76,2.43,-16.63,-14.63,seal,.178)
slab('Bridge • gold key',Z,5.75,0,47.61,18.51,2.17,-17.41,-16.383,brass,.159)
slab('Bridge • carrier',Z,5.75,0,48.85,19.76,2.28,-19.353,-17.06,cap,.31)
under=extr('Saddle • base',Y,[(-17.01,-18.99),(28.67,-18.99),(27.51,-21.1),(23.2,-23.43),(-13.16,-23.43),(-17.01,-21.10)],-9.99,9.68,body,.266)
for s in (-1,1):
    D=lambda d:s*d-.61
    jaw=[(-14.42,-20.34),(27.32,-20.34),(27.32,-24.32),(24.69,-26.95),(-11.78,-26.95),(-14.42,-24.32)]
    o=extr('Machined clamp',Y,jaw,D(7.45),D(10.63),cap)
    for x in (-7.69,20.62):
        ring('Shoe • thrust seat',Y,x,-23.485,3.72,2.786,D(10.398),D(11.27),armor,.115)
        ring('Shoe • cut line',Y,x,-23.485,3.305,3.11,D(11.193),D(11.343),brass,.039)
        mount_screw(o,Y,x,-23.485,D(10.63),s,2.719,.32*x,(under,))
    finish(o,.181,3)
    slab('Key • plaque',Y,6.39,-23.68,16.7,3.52,1.0,D(10.55),D(10.879),body,.1)
    for xx in (-2.698,15.49):
        disc('Pilot',Y,xx,-23.68,.383,D(10.52),D(10.87),gold,.049,36)
mark('B L - 0 1',(6.4,-11.502,-23.68),2.824,ivory,'strong',xstretch=1.1)
# Make the artwork self-contained.
for o in list(scene.objects):
    if o.type!='FONT':continue
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.convert(target='MESH')
for f in fonts.values():
    if not f.users:bpy.data.fonts.remove(f)
silks=section('07   |   Gold silk • design illustration only')
def thread(name,material,r,points):
    curve=bpy.data.curves.new(name,'CURVE');curve.dimensions='3D'
    curve.bevel_depth=r;curve.bevel_resolution=3;curve.resolution_u=1;curve.use_fill_caps=True
    spline=curve.splines.new('POLY');spline.points.add(len(points)-1)
    for pt,pos in zip(spline.points,points):pt.co=(*pos,1.)
    curve.materials.append(material)
    ob=link(bpy.data.objects.new(name,curve))
    ob.visible_diffuse=False;ob.visible_glossy=False;ob.visible_shadow=False
    return ob
def pure(name,c,power):
    m=surface(name,c,0,.4,emit=(c,power))
    return m
strand=pure('Illumination study  /  silk',(1.,.417,.016),12)
fine=pure('Illumination study  /  amber',(1.,.248,.002),6.5)
thread('Center line',spark,.075,[(-38.745,0,0),(-113,0,0)])
for i in range(3):
    coords=[]
    for j in range(520):
        d=j/7.;r=(.118+min(d/30,1)**1.42*1.0)*(.935+i*.06)
        a=.259*d+i*tau/3
        coords.append((-38.799-d,r*cos(a),r*sin(a)))
    thread('Filament',strand if i==0 else fine,.046 if i==0 else .032,coords)
silks.hide_viewport=True
# Cycles studio. Keep matching film and tint for the old and new comparisons.
studio=section('08   |   Studio')
exec(compile(lib[lib.index("world=bpy.data.worlds.new("):lib.index('cams={}')],str(rl),'exec'))
scene.cycles.samples=38
scene.view_settings.exposure=.135
softbox('Gold glint',(78,-95,-15),20,66,38500,(1,.865,.66))
softbox('Nose glint',(-119,-37,49),17,67,25000,(1,.797,.471))
softbox('Gold key',(56,-34,113),12,101,64300,(1,.881,.701))
white=surface('Floor  /  dark slate',(.026,.032,.041),0,.74)
base=mesh('Studio sweep',[(-2000,-2000,-30.16),(2000,-2000,-30.16),(2000,2000,-30.16),(-2000,2000,-30.16)],[(0,1,2,3)],white)
cams={}
cams['hero']=view('01   /   Aureate • silk',(-.88,-1,.46),125,3200,2200,(0,0,-4.98),True)
cams['hero'][0].data.shift_x=-.076
cams['clear']=view('02   /   Three quarter',(-1.008,-1,.47),112,2560,1920,(0,0,-4),True)
cams['legacy']=cams['clear']
cams['side']=view('03   /   Elevation',(0,-1,0),96,2304,1368,(0,0,-5.4))
cams['front']=view('04   /   Aperture',(-1,0,0),42,1008,1368,(0,0,-5.4))
cams['top']=view('05   /   Plan',(0,0,1),96,2304,936)
cams['rear']=view('06   /   Plunger view',(1.21,-1,.68),111,1880,1410,(0,0,-3.8),True)
cams['jewel']=view('07   /   Rose detail',(.27,-1,.25),36,1710,1290,(10.,-12.66,0),True)
cams['glass']=view('08   /   Optics detail',(-1,-.36,.25),41,1710,1290,(-36,-2,1.05),True)
# Full frame glow only for the diagram of the existing gold silk effect.
tree=bpy.data.node_groups.new('BL • optical glow','CompositorNodeTree')
scene.compositing_node_group=tree
tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
rlay=tree.nodes.new('CompositorNodeRLayers');rlay.location=(-350,150)
gl=tree.nodes.new('CompositorNodeGlare');gl.inputs['Type'].default_value='Fog Glow';gl.inputs['Quality'].default_value='High';gl.location=(-40,150)
for k,v in [('Threshold',1.98),('Strength',.68),('Size',.3)]:
    if gl.inputs.get(k):gl.inputs[k].default_value=v
result=tree.nodes.new('NodeGroupOutput');result.location=(290,150)
tree.links.new(rlay.outputs['Image'],gl.inputs['Image']);tree.links.new(gl.outputs['Image'],result.inputs[0])
def configure(angle):
    hero=angle=='hero'
    scene.camera,scene.render.resolution_x,scene.render.resolution_y=cams[angle]
    scene.render.film_transparent=not hero;scene.render.use_compositing=hero
    scene.cycles.samples=56 if hero else 38
    base.hide_render=not hero;silks.hide_render=not hero
    for g in scene.collection.children:
        if g not in (studio,silks):g.hide_render=(g==reference)!=(angle=='legacy')
    scene.render.filepath=str(work/(angle+'.png'))
configure('hero')
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.region_3d.view_location=(0,0,-2.8);space.region_3d.view_distance=131
        space.region_3d.view_rotation=cams['clear'][0].rotation_euler.to_quaternion()
        space.shading.color_type='MATERIAL';space.overlay.show_overlays=False
base.hide_set(True)
scene.render.filepath='//BL01.png'
bpy.ops.wm.save_as_mainfile(filepath=str(src/'BL01_Concept.blend'),relative_remap=False,compress=True)
for name in (sys.argv[sys.argv.index('--')+3:] or list(cams)):
    print('BL01',name,flush=True)
    configure(name)
    bpy.ops.render.render(write_still=True)
