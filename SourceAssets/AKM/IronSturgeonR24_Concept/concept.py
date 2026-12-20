"""Art direction only. Instantiate a non-destructive set of cosmetic finish options in the R23 master."""
from pathlib import Path
import bpy,bmesh,math,sys
from mathutils import Vector,Matrix
from math import pi,cos,sin
W,S,O=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
sc=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
old=list(bpy.data.objects)
for o in old:
    if o.type in ('LIGHT','CAMERA'):o.hide_render=True
    if o.name.startswith('R14 | Graphite'):o.hide_render=True
def coll(label):
    c=bpy.data.collections.new(label);sc.collection.children.link(c);return c
base=coll('R24 · Identity / crown and fore cap')
calm=coll('A / Oxide lacquer')
lance=coll('B / Fire Lance')
stage=coll('Studio')
active=base
def material(name,color,metal,rough,coat=0.,emit=0.):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    def s(n,x):
        if n in p.inputs:p.inputs[n].default_value=x
    s('Base Color',(*color,1));s('Metallic',metal);s('Roughness',rough);s('Coat Weight',coat);s('Coat Roughness',.21)
    if emit:s('Emission Color',(*color,1));s('Emission Strength',emit)
    m.diffuse_color=(*color,1);return m
anchor=bpy.data.objects.new('Weave grain coordinates',None);stage.objects.link(anchor)
def satin(m,d=1.):
    nodes=m.node_tree.nodes;L=m.node_tree.links.new;p=nodes.get('Principled BSDF')
    tc=nodes.new('ShaderNodeTexCoord');tc.object=anchor;tc.location=(-930,-110)
    v=nodes.new('ShaderNodeVectorMath');v.operation='MULTIPLY';v.inputs[1].default_value=(1.0,.13,1.0);v.location=(-690,-125);L(tc.outputs['Object'],v.inputs[0])
    n=nodes.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=3400.;n.inputs['Detail'].default_value=2.5;n.location=(-490,-125);L(v.outputs[0],n.inputs[0])
    b=nodes.new('ShaderNodeBump');b.location=(-195,-125);L(n.outputs[0],b.inputs['Height']);b.inputs['Strength'].default_value=.14*d;b.inputs['Distance'].default_value=.000018;L(b.outputs[0],p.inputs['Normal'])
    return m
def woven():
    m=material('R24  /  charcoal twill 2x2',(.032,.041,.052),.36,.337,.26)
    n=m.node_tree.nodes;l=m.node_tree.links.new;p=n['Principled BSDF']
    tc=n.new('ShaderNodeTexCoord');tc.object=anchor;tc.location=(-1900,0)
    sep=n.new('ShaderNodeSeparateXYZ');sep.location=(-1720,0);l(tc.outputs['Object'],sep.inputs[0])
    def op(what,a,b=0):
        t=n.new('ShaderNodeMath');t.operation=what
        for i,x in enumerate((a,b)):
            if isinstance(x,(float,int)):t.inputs[i].default_value=x
            else:l(x,t.inputs[i])
        t.location=(-1520+(len(n)//4)*145,-500+(len(n)%4)*220)
        return t.outputs[0]
    u=op('MULTIPLY',op('ADD',sep.outputs[1],sep.outputs[2]),395)
    v=op('MULTIPLY',op('SUBTRACT',sep.outputs[1],sep.outputs[2]),395)
    q=op('MODULO',op('ADD',op('ADD',op('FLOOR',u),op('FLOOR',v)),1500),4)
    mask=op('LESS_THAN',q,2)
    phase=op('ADD',op('MULTIPLY',mask,u),op('MULTIPLY',op('SUBTRACT',1,mask),v))
    val=op('MULTIPLY',op('SINE',op('MULTIPLY',op('FRACT',phase),pi)),op('ADD',.62,op('MULTIPLY',.38,mask)))
    val=op('ADD',op('MULTIPLY',.93,val),op('MULTIPLY',.07,op('SINE',op('MULTIPLY',phase,50.265))))
    ramp=n.new('ShaderNodeValToRGB');ramp.location=(-410,340);ramp.color_ramp.elements[0].color=(.007,.009,.013,1);ramp.color_ramp.elements[1].color=(.055,.064,.078,1)
    l(val,ramp.inputs[0]);l(ramp.outputs[0],p.inputs['Base Color'])
    b=n.new('ShaderNodeBump');b.location=(-200,-140);l(val,b.inputs['Height']);b.inputs['Strength'].default_value=.24;b.inputs['Distance'].default_value=.000105;l(b.outputs[0],p.inputs['Normal'])
    return m
cf=woven()
steel=satin(material('Anthracite · vapour finish',(.099,.114,.136),.82,.355))
dark=satin(material('Ink · black titanium',(.023,.029,.040),.8,.31))
black=material('Deep relief',(.004,.006,.009),.29,.43)
edge=satin(material('Blasted pewter',(.29,.34,.38),.87,.245))
brass=satin(material('Rose copper chamfers',(.63,.272,.111),.87,.269,.12))
gold=material('Pale gold polish',(.84,.519,.25),.86,.194,.19)
cu=material('Deep copper',(.25,.068,.023),.81,.31)
silk=satin(material('Kiln fired carmine',(.40,.009,.014),.56,.252,.46),.45)
ruby=satin(material('Burgundy return',(.16,.0035,.008),.61,.301,.365),.46)
burg=satin(material('Black cherry satin',(.058,.0028,.005),.58,.315,.18),.6)
hot=material('Amber reflection',(.75,.061,.009),.46,.228,.3,.42)
jewel=[material('Garnet %d'%i,c,.5,.162,.38,.17) for i,c in enumerate([(.46,.005,.012),(.137,.002,.009),(.81,.018,.022),(.283,.003,.018),(.55,.015,.026)])]
def apply(o,m):
    o.data.materials.clear();o.data.materials.append(m)
    for f in o.data.polygons:f.material_index=0
for o in old:
    if o.type!='MESH':continue
    n=o.name
    if n.startswith(('01 Nose','02 Long','03 Mid','04 Back','Swept carbon')):apply(o,cf)
    if n.startswith(('Ruby','Pewter')):o.hide_render=True;o.hide_set(True)
    if n.startswith('Rolled wine'):apply(o,ruby if '02' in n or '04' in n else silk)
    if n.startswith('Ember'):apply(o,cu)
    if n.startswith('Polished arch'):apply(o,dark)
    if n.startswith('Continuous'):apply(o,dark)
    if n.startswith('Existing project'):o.hide_render=False
def form(n,vs,fs,mat,bev=0.,smooth=True,indices=None):
    mesh=bpy.data.meshes.new(n)
    mesh.from_pydata([tuple(.001*t for t in v) for v in vs],[],fs);mesh.update()
    ob=bpy.data.objects.new(n,mesh);active.objects.link(ob)
    for m in (mat if isinstance(mat,list) else [mat]):mesh.materials.append(m)
    if indices:
        for p,i in zip(mesh.polygons,indices):p.material_index=i
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
    if bev:
        b=ob.modifiers.new('Edge catch','BEVEL');b.width=bev*.001;b.segments=3;b.harden_normals=True;b.limit_method='ANGLE';b.angle_limit=.28
        if smooth:
            wn=ob.modifiers.new('Face balance','WEIGHTED_NORMAL');wn.keep_sharp=True;wn.weight=65
    return ob
def plate(n,poly,back,front,m,b=.17):
    vv=[(x*side,y,z) for x in [back,front] for y,z in poly]
    k=len(poly);f=[list(range(k))[::-1],list(range(k,2*k))]+[(i,(i+1)%k,(i+1)%k+k,k+i)for i in range(k)]
    return form(n,vv,f,m,b)
def circle(y,z,r,count=32,alpha=0.):
    return [(y+r*cos(alpha+j*2*pi/count),z+r*sin(alpha+j*2*pi/count)) for j in range(count)]
def ring(n,y,z,rs,m,count=6,alpha=0,bev=.04):
    vv=[(x*side,y+p,z+q)for x,r in rs for p,q in circle(0,0,r,count,alpha)]
    f=[(i*count+j,i*count+(j+1)%count,((i+1)%len(rs))*count+(j+1)%count,((i+1)%len(rs))*count+j) for i in range(len(rs))for j in range(count)]
    return form(n,vv,f,m,bev)
def screw(y,z,x,r=2.2):
    plate('Flush socket shadow',circle(y,z,r*1.2,24),x-.54,x+.052,black,.034)
    ring('Captive screw',y,z,[(x,r),(x+.29,r*.82),(x+.29,r*.48),(x-.035,r*.39)],steel,30)
    star=[(y+r*(.43+.095*cos(6*a))*cos(a),z+r*(.43+.095*cos(6*a))*sin(a)) for a in [2*pi*i/48 for i in range(48)]]
    plate('Recessed drive',star,x+.01,x+.295,black,.012)
def cut_gem(y,z):
    plate('Hex / forged dark case',circle(y,z,34,6),24.,33.54,dark,.86)
    ring('Facet / bevel',y,z,[(31.5,34.0),(34.6,32.0),(34.6,30.6),(32,29.8)],steel,6,0,.19)
    ring('Hex / bevel lip',y,z,[(34.31,31.2),(34.93,30.95),(34.93,30.43),(34.22,30.02)],brass,6,0,.095)
    plate('Shadow recess',circle(y,z,30.15,6),32.8,34.76,black,.34)
    ring('Recess / inner edge',y,z,[(34.1,28.1),(35.28,27.5),(35.28,26.3),(34.41,26.0)],gold,6,0,.14)
    vv=[];faces=[];ids=[]
    for x,r,angle in [(34.46,26.7,0),(36.38,23.7,.0),(38.42,17.88,0),(38.77,14.2,0)]:
        P=circle(y,z,r,6,angle)
        for j in range(6):
            a=P[j];b=P[(j+1)%6];vv.extend([(side*x,*a),(side*(x+.18),.5*(a[0]+b[0]),.5*(a[1]+b[1]))])
    for row in range(3):
        for i in range(12):
            a=row*12+i;b=row*12+(i+1)%12
            faces.extend([(a,b,a+12),(b,b+12,a+12)])
            ids.extend([((i*7)+row*2)%5,(row*3+i*2+1)%5])
    faces.append(list(range(36,48)));ids.append(1)
    form('R24 / jewel cut',vv,faces,jewel,0,False,ids)
    # Twin swept blades engraved within the table of the stone.
    plate('Gilded lancet',[(y-11,z),(y+7,z+6.5),(y+2,z+.8),(y-7.5,z)],38.68,39.21,gold,.092)
    plate('Lancet undercut',[(y-11,z),(y-7.5,z),(y+2,z-.8),(y+7,z-6.5)],38.68,39.2,brass,.082)
    plate('Point / tail',[(y+3,z),(y+10.2,z+1.6),(y+8.2,z),(y+10.2,z-1.6)],38.68,39.1,gold,.08)
    for i in range(6):
        a=(i+.5)*pi/3
        for j in [-1,0,1]:
            dy,dz=cos(a),sin(a);r=24.94
            pts=[(y+(r+v)*dy-(j*3+u)*dz,z+(r+v)*dz+(j*3+u)*dy) for u,v in [(-.32,-.75),(.32,-.75),(.32,.75),(-.32,.75)]]
            plate('Bezel index',pts,34.65,35.,gold if not j else brass,.025)
def facet(n,front,back):
    # ruled blade facets with a raised central arris
    rows=[front,back];v=[];f=[];mi=[]
    for y,lo,mid,hi,x in rows:v.extend([(side*x,y,lo),(side*(x+2.6),y,mid),(side*x,y,hi),(side*29.,y,hi),(side*29.,y,lo)])
    f=[list(range(5)),list(range(5,10))]+[(j,(j+1)%5,(j+1)%5+5,j+5)for j in range(5)]
    return form(n,v,f,[silk,ruby,burg],[.14][0],False,[2,2,1,0,2,2,2])
def cut_panel(y,z,width,height):
    return [(y-width/2,z-height/2),(y+width*.5-height*.42,z-height/2),(y+width*.5,z+height/2),(y-width*.5+height*.42,z+height/2)]
for side in (1,-1):
    active=base
    cut_gem(-19.9,32.28)
    plate('Breech / black return',[(1,10),(82,9),(120,25),(57,26),(31,31),(4,29)],25.7,30.6,dark,.68)
    plate('Breech / burgundy contour',[(5,12),(81,11),(111,23),(65,20),(29,26),(10,26)],30.07,31.22,ruby,.36)
    plate('Breech / nested fillet',[(10,12),(81,11),(115,24),(79,12.4)],31.05,31.58,brass,.12)
    for y,z in [(23,18),(72.,15.5)]:screw(y,z,31.29,2.43)
    plate('Cheek / top line',[(18,53),(94,53),(121,65),(116,65),(93,54.5),(18,54.5)],25.8,31.27,steel,.23)
    # Oblique graphic band cut into the forward armour; no functional ports added.
    plate('Front / shadow pocket',cut_panel(-680,56.5,60.,15.),30.3,32.32,dark,.54)
    for j in range(7):
        y=-702.+7.5*j
        plate('Reeded graphite field',cut_panel(y,56.5,8.,11.),32.29,32.83,steel,.135)
        plate('Shadowed reveal',cut_panel(y+.21,56.5,5.35,10.),32.8,32.98,black,.14)
        plate('Polished lip',[(y-3.05,51.49),(y-2.52,51.49),(y+1.67,61.5),(y+1.1,61.5)],32.93,33.03,cu,.04)
    for y,z in [(-715,11.5),(-658,11.5),(-714,71.5)]:screw(y,z,31.9,2.6)
    plate('Nose cap / copper seam', [(-648,12),(-646,13),(-646,70),(-648,70)],30.6,32.03,brass,.17)
    for j in range(3):
        y=-672.+4.25*j
        plate('Proof stamp',cut_panel(y,22,3.2,4.25),31.4,32.,brass if j==0 else steel,.065)
    active=calm
    plate('A / upper sweep',[(-605,45),(-553,50),(-501,37),(-552,48)],27.,31.83,brass,.115)
    plate('A / second flare',[(-563,34),(-479,48),(-341,29),(-478,46)],26.,32.54,brass,.148)
    plate('A / quiet drift',[(-335,23),(-229,33),(-156,22),(-229,31)],27.,32.79,brass,.158)
    plate('A / final branch',[(-249,16),(-85,25),(-46,41),(-86,23)],26.,32.17,brass,.163)
exec(compile((Path(__file__).parent/'metal.py').read_text(encoding='utf8'),"metal.py","exec"))
# Background and lighting are wholly separate from the asset.
sc.render.engine='CYCLES';sc.cycles.samples=22;sc.cycles.use_denoising=True
sc.cycles.max_bounces=8
sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.025
sc.cycles.device='CPU'
try:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX';prefs.refresh_devices()
    for d in prefs.devices:d.use=d.type=='OPTIX'
    if any(d.use for d in prefs.devices):sc.cycles.device='GPU'
except Exception as e:print('CPU',e)
sc.render.film_transparent=True;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
sc.render.image_settings.color_depth='8'
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.615;sc.render.use_compositing=False;sc.render.use_sequencer=False
sc.world=bpy.data.worlds.new('Soft studio');sc.world.use_nodes=True
sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.38,.435,.55,1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.55
def light(n,pos,target,size,height,energy,tint):
    lamp=bpy.data.lights.new(n,'AREA');lamp.shape='RECTANGLE';lamp.size=size;lamp.size_y=height;lamp.energy=energy;lamp.color=tint
    ob=bpy.data.objects.new(n,lamp);stage.objects.link(ob);ob.location=pos
    ob.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light('Silk',(.68,-.61,.96),(0,-.18,.06),1.28,.56,32,(1,.93,.84))
light('Blade strip',(.21,.38,.72),(0,-.16,.02),.95,.14,18,(.84,.92,1.))
light('Back edge',(-.47,-.22,.51),(0,-.23,0.),1.44,.23,26,(.81,.875,1.))
light('Muzzle key',(.32,-1.1,.19),(0,-.59,.03),.35,.63,6.5,(.91,.95,1.))
light('Warm bounce',(.32,.10,-.44),(0,-.19,.03),.13,.96,3.65,(1,.57,.38))
light('Catch panel',(1.04,.73,.18),(0,-.16,.03),.16,.89,5.8,(.85,.91,1.))
light('Long soft reflection',(.84,-.41,-.12),(0,-.21,.06),.22,.68,1.69,(1,.89,.86))
camera=bpy.data.cameras.new('Plate / orthographic');camera.type='ORTHO';camera.clip_start=.001;camera.clip_end=40.
cam=bpy.data.objects.new('R24 Camera',camera);stage.objects.link(cam);sc.camera=cam
def camera_view(size,aim,look,wh):
    camera.ortho_scale=size;cam.location=Vector(aim)+Vector(look)*2
    cam.rotation_euler=(-Vector(look)).to_track_quat('-Z','Y').to_euler()
    if abs(look[2])>.99:
        sign=1. if look[2]>0 else -1.
        cam.rotation_euler=Matrix(((0,-sign,0),(1,0,0),(0,0,sign))).to_euler()
    sc.render.resolution_x,sc.render.resolution_y=wh
def image(label,size,aim,look,wh,n=24):
    camera_view(size,aim,look,wh)
    sc.render.filepath=str(O/(label+'.png'));sc.cycles.samples=n+5
    bpy.ops.render.render(write_still=True)
def select(v):
    calm.hide_render=calm.hide_viewport=v!='A';lance.hide_render=lance.hide_viewport=v!='B'
    base.hide_render=base.hide_viewport=v=='orig'
camera_view(1.086,(0,-.171,-.026),(1,-.493,.24),(2800,1010))
select('B');bpy.ops.file.pack_all();sc.render.filepath=str(O/'R24_B.png')
for ar in bpy.context.screen.areas:
    if ar.type=='VIEW_3D':
        sp=ar.spaces.active;sp.region_3d.view_perspective='CAMERA';sp.clip_start=.0005;sp.overlay.show_overlays=False
bpy.ops.wm.save_as_mainfile(filepath=str(S/'FireLance_R24_Concept.blend'),compress=True,relative_remap=True)
for k in ['B','A']:
    select(k);image('R24_'+k,1.086,(0,-.171,-.026),(1,-.493,.24),(2800,1010))
select('B')
image('R24_Crest',.144,(0,-.019,.039),(1,-.28,.22),(1380,900),32)
image('R24_Enamel',.265,(0,-.414,.041),(1,-.66,.18),(1380,900),32)
image('R24_Cap',.152,(0,-.679,.047),(.78,-.86,.217),(1380,900),32)


for k in ['B','A']:
    select(k);image('R24_'+k+'_Side',1.154,(0,-.174,-.028),(1,0,0),(3024,836),20)
select('B')
image('R24_B_Top',1.154,(0,-.174,.044),(.00001,0,1),(3024,300),18)
image('R24_B_Base',1.154,(0,-.174,.044),(.00001,0,-1),(3024,300),18)
