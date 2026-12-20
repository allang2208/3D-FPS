"""M4 Energy Accelerator • single right rail, editable source pass in the original authoring space.
Units inside rail design functions: millimetres (forward on local -Y, up on Z, outboard on -X).
Run Blender 5.1 in background, passing destination, work, reviews and the BL-01 model root."""
import bpy,bmesh,sys,os,math,json,numpy as np
from math import pi,tau,cos,sin
from mathutils import Matrix,Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
from studio import source,camera
dest,work,out,emitter=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:4]]
sc=source(dest)
host=bpy.data.objects['M4Energy_Body_root']
sc.unit_settings.system='METRIC';sc.unit_settings.length_unit='MILLIMETERS'
Z=71.8
def group(name):
    col=bpy.data.collections.new(name);sc.collection.children.link(col)
    return col
assembly=group('01  |  M4 Energy   •   RH rail')
def child(name):
    c=bpy.data.collections.new(name);assembly.children.link(c);return c
foundation=child('A    |   Recess and silver shoulder')
spine=child('B    |   Machined rail and index marks')
hardware=child('C    |   Two recessed cap screws')
sample=group('02  |  BL-01   •   optional fitted prop')
source_copy=group('03  |  Reference   •   original handguard')
unmodified=host.copy();unmodified.data=host.data.copy()
unmodified.name='M4Energy_Body_root  •  original';source_copy.objects.link(unmodified)
source_copy.hide_viewport=True;source_copy.hide_render=True
# Relieve just the outer right-hand swell. A smooth monotone X mapping retains
# the existing UVs and the volume inside the handguard, including cable channels.
def smooth(a,b,x):
    q=np.clip((x-a)/(b-a),0.,1.);return q*q*(3.-2.*q)
def field(p):
    outboard,forward,z=-p.T[0],-p.T[1],p.T[2]
    w=(smooth(252,264,forward)*(1.-smooth(333.4,337.05,forward))*
       smooth(54.1,64.2,z)*(1.-smooth(80.7,91.3,z)))
    return p[:,0]+w*(.43*np.maximum(outboard-15.3,0.)+.22*np.maximum(outboard-20.7,0.))
def carve_local_band(ob):
    m=ob.data
    P=np.array([tuple(v.co) for v in m.vertices])*1000.
    loops=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',loops)
    N=np.empty(len(m.loops)*3,'f');m.corner_normals.foreach_get('vector',N);N=N.reshape(-1,3).astype('d')
    eps=.002
    d=np.stack([(field(P+delta*eps)-field(P-delta*eps))/(eps*2) for delta in np.eye(3)],axis=1)[loops]
    # Exact inverse transpose for the scalar x(x,y,z) deformation.
    corr=N[:,0]/np.maximum(d[:,0],.02)
    N[:,1:]-=d[:,1:]*corr[:,None];N[:,0]=corr
    N/=np.maximum(1.e-9,np.linalg.norm(N,axis=1,keepdims=True))
    X=field(P);index=np.flatnonzero(np.abs(X-P[:,0])>1.e-7)
    vg=ob.vertex_groups.new(name='RH_Rail_Recess')
    vg.add(index.tolist(),1.,'REPLACE')
    for j in index:m.vertices[int(j)].co.x=X[j]/1000
    m.update();m.normals_split_custom_set(N.tolist());m.update()
    ob['recess_source']='Energy V12  /  right only';ob['formed_vertices']=len(index)
carve_local_band(host)
# PBR finishes. Distinguish satin anodized flanks, blued steel screws and the
# warm, fine copper witness matching the coil up front.
def finish(name,base,metal,rough,grain,pitch,brush=1.):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*base,1);m.use_nodes=True
    t=m.node_tree;p=t.nodes.get('Principled BSDF');wire=t.links.new
    p.inputs['Base Color'].default_value=(*base,1)
    p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    c=t.nodes.new('ShaderNodeTexCoord');c.location=(-950,190)
    scale=t.nodes.new('ShaderNodeVectorMath');scale.operation='MULTIPLY';scale.location=(-738,190)
    scale.inputs[1].default_value=(1.,1./brush,1.)
    wire(c.outputs['Object'],scale.inputs[0])
    noise=t.nodes.new('ShaderNodeTexNoise');noise.location=(-508,186)
    noise.inputs['Scale'].default_value=pitch*1000
    noise.inputs['Detail'].default_value=2.2
    wire(scale.outputs[0],noise.inputs[0])
    cr=t.nodes.new('ShaderNodeMapRange');cr.location=(-211,181)
    cr.inputs['To Min'].default_value=rough-.088;cr.inputs['To Max'].default_value=rough+.088
    wire(noise.outputs[0],cr.inputs[0]);wire(cr.outputs[0],p.inputs['Roughness'])
    bump=t.nodes.new('ShaderNodeBump');bump.location=(-198,-224)
    bump.inputs['Distance'].default_value=grain*.001;bump.inputs['Strength'].default_value=.38
    wire(noise.outputs[0],bump.inputs['Height']);wire(bump.outputs[0],p.inputs['Normal'])
    return m
silver=finish('EA | satin titanium',(.388,.415,.449),.92,.32,.007,10,3.)
rim=finish('EA | bright machine line',(.498,.543,.592),1,.265,.005,10,4.)
titan=finish('EA | deep titanium',(.125,.144,.167),1,.39,.008,9,2.4)
body=finish('EA | graphite phosphate',(.035,.044,.056),1,.44,.014,9)
lug=finish('EA | charcoal anodized',(.067,.078,.093),1,.374,.011,12,1.6)
hard=finish('EA | tempered fastener',(.115,.125,.134),1,.305,.006,9)
copper=finish('EA | warm copper key',(.6,.268,.116),.95,.294,.006,13,3.1)
ember=finish('EA | oxide groove',(.172,.057,.021),1,.42,.008,8)
rubber=finish('EA | seal',(.007,.008,.010),0,.64,.017,9)
black=finish('EA | socket well',(.003,.004,.006),0,.84,.01,9)
ink=finish('EA | etched alloy',(.51,.507,.474),0,.57,.009,10)
def point(u,v,d):return (-d,-u,Z+v)
def mesh(label,verts,faces,m,c,edge=.0,res=3):
    me=bpy.data.meshes.new(label)
    me.from_pydata([tuple(.001*x for x in p) for p in verts],[],faces);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for f in bm.faces:f.smooth=True
    for e in bm.edges:e.smooth=e.is_manifold and e.calc_face_angle(0)<.45
    bm.to_mesh(me);bm.free();ob=bpy.data.objects.new(label,me);c.objects.link(ob)
    if m:me.materials.append(m)
    if edge>0:roundover(ob,edge,res)
    return ob
def roundover(ob,r,n=3):
    b=ob.modifiers.new('Transition fillets','BEVEL')
    b.width=.001*r;b.segments=n;b.limit_method='ANGLE';b.angle_limit=.47
    b.harden_normals=True;b.use_clamp_overlap=True
    w=ob.modifiers.new('Plane weights','WEIGHTED_NORMAL');w.keep_sharp=True;w.weight=54
def solid(label,series,mat,col,edge=.0,axis=0,res=3):
    verts=[];faces=[];n=len(series[0][1])
    for i,(d,ring) in enumerate(series):
        a=n*i
        verts.extend(point(x,y,d) if not axis else point(d,x,y) for x,y in ring)
        if i:faces.extend((a+j-n,a+(j+1)%n-n,a+(j+1)%n,a+j) for j in range(n))
    faces.extend([list(range(n-1,-1,-1)),list(range(len(verts)-n,len(verts)))])
    return mesh(label,verts,faces,mat,col,edge,res)
def layer(label,P,d0,d1,m,c=foundation,b=.0):
    return solid(label,[(d0,P),(d1,P)],m,c,b)
def octa(u,v,dx,dy,b):
    l=u-dx/2;r=u+dx/2;a=v-dy/2;e=v+dy/2
    return [(l+b,a),(r-b,a),(r,a+b),(r,e-b),(r-b,e),(l+b,e),(l,e-b),(l,a+b)]
def pill(x,y,w,h,r,steps=6):
    return [(x+(w/2-r)*a+r*cos((j+i/steps)*pi/2),y+(h/2-r)*b+r*sin((j+i/steps)*pi/2)) for j,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for i in range(steps+1)]
def circle(u,v,r,n=80):
    return [(u+r*cos(j*tau/n),v+r*sin(j*tau/n)) for j in range(n)]
def fit(shape,s,sy=None):
    return [(297.+(u-297.)*s,v*(s if sy is None else sy)) for u,v in shape]
def bore(o,shape,a,b):
    cut=layer('Milling tool',shape,a,b,None)
    bpy.context.view_layer.objects.active=o
    mod=o.modifiers.new('Pocket','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cut
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cut,do_unlink=True)
def turned(label,u,v,stages,finish,c=hardware,edge=.045,n=96):
    rings=[circle(u,v,r,n) for r,d in stages]
    p=[point(a,b,d) for i,(r,d) in enumerate(stages) for a,b in rings[i]]
    f=[(k*n+j,k*n+(j+1)%n,((k+1)%len(rings))*n+(j+1)%n,((k+1)%len(rings))*n+j) for j in range(n) for k in range(len(rings))]
    return mesh(label,p,f,finish,c,edge)
# The footprint steps down after the original ventilated shoulder, terminating
# before the separate copper induction collar. The inner bearing spans the vents.
flange=[(255.56,-4.91),(260.91,-10.26),(307.6,-10.26),(312.35,-13.12),(329.12,-13.12),(335.23,-7.00),(335.23,6.87),(329.,13.09),(312.53,13.09),(307.6,10.23),(260.94,10.23),(255.56,4.85)]
solid('01 | Root-matched bed',[(13.96,fit(flange,.94,.85)),(19.98,fit(flange,.993,.985)),(21.55,flange)],titan,foundation,.21)
solid('02 | Black hairline',[(21.41,fit(flange,.992,.963)),(21.91,fit(flange,.992,.963))],rubber,foundation,.098)
solid('03 | Machined silver apron',[(21.81,flange),(22.28,flange),(23.63,fit(flange,.964,.86))],silver,foundation,.168,res=4)
layer('04 | Steel insert • reveal',fit(flange,.951,.822),23.49,23.93,body,foundation,.112)
# Copper pin-stripe and return cuts below the projecting rail.
for sign in (-1,1):
    path=[(300.,7.97),(306.7,7.97),(312.34,10.79),(327.22,10.79),(329.55,8.47),(327.26,9.82),(312.61,9.82),(307.21,7.25),(300.77,7.25)]
    layer('Inset • copper shoulder',[(u,v*sign) for u,v in path],23.802,24.036,copper,foundation,.055)
    for i in range(3):
        u=277.3+i*6.62
        layer('Milled vent return',[(u-2.2,sign*7.1),(u+1.41,sign*7.1),(u+2.6,sign*7.97),(u-1.,sign*7.97)],23.89,24.074,black,foundation,.061)
# End ears, turned recesses and a continuous undercut web.
for i,x in enumerate((263.45,329.04)):
    cap=layer('End ear  /  '+str(i+1),octa(x,0,10.4 if i else 11.63,15.61,3.025),23.72,25.31,titan)
    bore(cap,circle(x,0,3.723),23.668,26.37)
    roundover(cap,.235,4)
    turned('Countersink bright return',x,0,[(3.711,24.43),(3.711,25.11),(3.53,25.245),(3.165,24.86),(3.164,24.41)],edge=.034,finish=rim)
    turned('Fine copper eyelet',x,0,[(3.209,24.01),(3.209,24.85),(3.,24.86),(2.946,24.58),(2.946,24.01)],copper,edge=.026)
    layer('Closed socket shadow',circle(x,0,3.071),23.846,23.957,black,hardware,.041)
    # True lobed recess, inner countersink, floor and radiused corners.
    spec=[(2.83,23.918,0),(2.83,24.51,0),(2.52,24.816,0),(1.521,24.816,.198),(1.331,24.659,.183),(1.312,23.975,.18)]
    n=96;verts=[];faces=[]
    for rad,d,amp in spec:
        for j in range(n):
            a=tau*j/n;r=rad+amp*(cos(6*a+.72*i)+.111*cos(12*a+1.44*i))
            verts.append(point(x+r*cos(a),r*sin(a),d))
    faces=[(k*n+j,k*n+(j+1)%n,(k+1)*n+(j+1)%n,(k+1)*n+j) for k in range(len(spec)-1) for j in range(n)]
    # Keep a dark floor above the bed rather than an open through-hole.
    faces.extend([list(range((len(spec)-1)*n,len(verts))),list(range(n-1,-1,-1))])
    head=mesh('Captive driver • six lobe',verts,faces,hard,hardware,.028)
    head.data.materials.append(black)
    for f in head.data.polygons:
        if f.index>=4*n:f.material_index=1
    for s in (-1,1):
        layer('Torque registration',pill(x,s*5.48,.63,1.69,.28),25.23,25.326,copper,hardware,.017)
# Single closed trapezoidal bar. Transverse channels are actually subtracted
# from the stock so each slot has two walls and a continuous, non-overlapping floor.
profile=[(-6.67,23.737),(-6.67,24.668),(-8.967,26.816),(-8.967,27.552),(-7.065,29.455),
         (7.065,29.455),(8.967,27.552),(8.967,26.816),(6.67,24.668),(6.67,23.737)]
beam=solid('RH • six land dovetail',[(269.15,profile),(324.01,profile)],lug,spine,0,axis=1)
for j in range(5):
    center=276.335+j*10.12
    bore(beam,octa(center,0,5.19,23.45,.48),25.78,32.336)
roundover(beam,.192,4)
# Satin floor inserts sit below the contact faces. A single index sits in the middle groove.
for j in range(5):
    u=276.335+j*10.12
    layer('Pocket • phosphate',octa(u,0,4.59,14.72,.61),25.69,25.849,body,spine,.047)
    if j==2:
        layer('Mid • copper index',octa(u,0,1.03,5.1,.41),25.79,25.926,copper,spine,.048)
        for s in (-1,1):
            layer('Mid • pointers',[(u-1.12,s*5.846),(u+1.12,s*5.846),(u,s*3.39)],25.788,25.93,copper,spine,.03)
    else:
        for s in (-1,1):
            layer('Datum • short etch',pill(u,s*5.04,.239,1.83,.114),25.833,25.872,titan,spine,.014)
beam['style']='M4A1  /  Energy Accelerator  /  RH'
beam['gun_slot']='tactical'
beam['local_forward']='-Y'
beam['optical_reference_z_mm']=Z



# New geometry is independent from the native two-channel body layout. Set a
# stable origin per part; unwrap the new blanks before the editable bevel stack.
bpy.ops.object.select_all(action='DESELECT')
for item in assembly.all_objects:
    me=item.data
    pts=np.array([tuple(v.co) for v in me.vertices])
    center=Vector((pts.min(0)+pts.max(0))*.5)
    me.transform(Matrix.Translation(-center));item.location=center
    if not me.uv_layers:me.uv_layers.new(name='UV0_RH_Rail')
    item.select_set(True)
bpy.context.view_layer.objects.active=beam
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(54),margin_method='FRACTION',island_margin=.0020,rotate_method='AXIS_ALIGNED',scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT')
marks=group('04   |   Optional device frames')
# The fitted laser geometry is left untouched, mirrored nowhere. Both socket
# references travel with the same rotation as the component.
name='SM_BL01_M4A1_energy_accelerator_1_LOD0'
with bpy.data.libraries.load(str(emitter/'BL01_Fitted.blend'),link=False) as (A,B):
    B.objects=[name]
laser=B.objects[0]
sample.objects.link(laser)
laser.name='BL-01   |   M4 Energy  •  R2'
laser.hide_viewport=False;laser.hide_render=False
laser.matrix_world=Matrix.Translation((-.00309,.019157,.1498))@Matrix.Rotation(pi,4,'Y')
for img in bpy.data.images:
    if img.name.startswith('T_BL01_'):
        img.filepath=str(emitter/'Textures'/img.name)
        img.reload()
    if img.name in ('T_M4Energy_BC.png','T_M4Energy_N.png','T_M4Energy_ORM.png'):
        img.filepath=str(dest.parents[1]/'Textures'/img.name)
        img.reload()
meta=json.loads((emitter/'BL01_manifest.json').read_text(encoding='utf8'))['variants']['M4A1_energy_accelerator_1']
for n,p in meta['sockets_ue_cm'].items():
    ob=bpy.data.objects.new('BL01  /  '+n,None);sample.objects.link(ob)
    ob.parent=laser;ob.location=(p[0]*.01,-p[1]*.01,p[2]*.01);ob.empty_display_size=.003
# Save separate selectable transform guides, not additional tactical slots.
for name,x,y,z in [('RL01',-2.586,23.456,149.31),('BL01',-3.09,19.157,149.80),('Light',-6.560,22.446,145.81)]:
    ob=bpy.data.objects.new('Candidate frame  /  '+name,None)
    marks.objects.link(ob)
    ob.empty_display_type='ARROWS';ob.empty_display_size=.012
    ob.matrix_world=Matrix.Translation((x/1000,y/1000,z/1000))@Matrix.Rotation(pi,4,'Y')
    ob['purpose']='Authoring-only position for slot 1 mesh in this altered M4 source'
marks.hide_render=True;marks.hide_viewport=True
sample.hide_viewport=sample.hide_render=True
sc['purpose']='M4 Energy Accelerator  /  integrated right rail  •  R2. Review model. No runtime changes.'
sc['source_path']='../M4_EnergyAccelerator_Master.blend'
sc['clipping']='Offhand grip, underside teeth and copper collar unchanged'
notes=bpy.data.texts.new('README   |   RH Rail')
notes.write('01: editable mounting rail on the reformed guard. 02: show this group for the optional BL-01 on the new seat. 03: factory copy for reversible local changes. 04: attachment frames only. One active tactical slot. Review model; not imported into UE.')
camera(sc,(-19,-297,71.8),(-1,-.494,.47),160,3200,1936,540)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.region_3d.view_location=(-.018,-.297,.0718)
        space.region_3d.view_rotation=sc.camera.rotation_euler.to_quaternion()
        space.region_3d.view_distance=.216;space.lens=63
        space.clip_start=.00012;space.clip_end=25
        space.shading.type='MATERIAL'
        space.overlay.show_overlays=False
sc.render.filepath='//EnergyRH.png'
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'M4_Energy_RH_Rail.blend'),relative_remap=True,compress=True)
print('EnergyRH',len(assembly.all_objects),'rail parts; receiver shape delta on',host['formed_vertices'],'vertices',flush=True)
