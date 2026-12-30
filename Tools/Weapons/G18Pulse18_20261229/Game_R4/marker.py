"""P18 fictional tracker capsule, inventory icon and LOD meshes."""
from pathlib import Path
import os,math,bpy,sys
from mathutils import Vector
from math import pi,sin,cos
out=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/Path(__file__).resolve().parent.parent.name/'Game_R4'
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
# Graphite, titanium, signal yellow, ceramic, cyan optic, dark rubber, brass contacts.
colors=[(.051,.066,.078),(.33,.37,.40),(.98,.54,.009),(.82,.84,.805),(.004,.81,.99),(.009,.014,.021),(.75,.375,.093)]
materials=[]
for i,c in enumerate(colors):
    m=bpy.data.materials.new('Pulse_%d'%i); m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value=(*c,1)
    p['Metallic'].default_value=[.73,.86,.32,.23,.2,.04,.9][i]
    p['Roughness'].default_value=[.31,.23,.245,.215,.14,.52,.19][i]
    if i==4:
        p['Emission Color'].default_value=(*c,1);p['Emission Strength'].default_value=2.3
    materials.append(m)
def build(lod):
    vertices=[];faces=[];ids=[]
    def section(zr,mat,n=48,a=0,b=2*pi):
        full=(b-a>6.28)
        steps=max(4 if not full else 10,int(n*[1,.67,.4,.25][lod]))
        k=steps if full else steps+1
        base=len(vertices)
        for z,r in zr:
            for j in range(k):
                t=a+(b-a)*j/steps
                vertices.append((cos(t)*r*.01,sin(t)*r*.01,z*.01))
        for i in range(len(zr)):
            row=base+k*i;nx=base+k*((i+1)%len(zr))
            for j in range(steps):
                q=(j+1)%k
                faces.append((row+j,row+q,nx+q,nx+j));ids.append(mat)
        if not full:
            faces.append(tuple(base+k*i for i in range(len(zr))));ids.append(mat)
            faces.append(tuple(reversed([base+k*i+steps for i in range(len(zr))])));ids.append(mat)
    def band(z,h,r,mat,w=.025,n=48,a=0,b=2*pi,d=.12):
        w=min(w,h*.33)
        section([(z,r-w),(z+w,r),(z+h-w,r),(z+h,r-w),(z+h,r-d),(z,r-d)],mat,n,a,b)
    section([(-2.83,.003),(-2.83,.83),(-2.79,.875),(1.83,.875),(1.98,.78),(2.4,.68),(2.4,.003)],5)
    band(-2.89,.23,1.035,1,.055,d=.29);band(-2.65,.11,.908,6)
    band(-2.50,.78,1.016,0,.07,d=.21)
    band(-1.71,.10,.996,1);band(-1.58,.29,.961,2)
    band(-1.245,1.98,.954,0,.048);band(.77,.14,.95,3)
    band(.94,.63,.965,2,.04)
    band(1.61,.18,.94,1);band(1.82,.11,.88,4)
    section([(1.96,.665),(1.96,.859),(2.14,.82),(2.47,.6),(2.51,.52),(2.51,.425),(2.22,.425)],0)
    band(2.46,.08,.467,1,.014,d=.098)
    section([(2.42,.003),(2.42,.374),(2.53,.39),(2.69,.33),(2.77,.20),(2.80,.003)],4)
    if lod<3:
        for i in range(6):
            a=2*pi*i/6
            band(-1.11,1.69,.995,1,.03,10,a+.08,a+.875,.055)
            band(-.93,1.28,1.006,5,.016,8,a+.215,a+.74,.025)
            band(-.81,.96,1.013,4,.014,6,a+.402,a+.553,.025)
            if lod<2:
                for j in range(3):band(1.08,.345,.974,0,.008,5,a+.05+.13*j,a+.12+.13*j,.022)
                band(-.1,.17,1.016,5,.007,6,a+.4,a+.56,.014)
        for i in range([36,24,12][lod]):
            a=2*pi*i/[36,24,12][lod]
            band(-2.40,.54,1.046,1 if i%6==0 else 0,.04,4,a,a+.098,.05)
        band(-2.86,.035,.703,6,.007);band(-2.88,.05,.36,1,.012,d=.35)
        band(-2.90,.06,.242,4,.009,d=.24)
    mesh=bpy.data.meshes.new('PulseTrace')
    mesh.from_pydata(vertices,[],faces);mesh.update()
    ob=bpy.data.objects.new('SM_P18_Tracker',mesh);sc.collection.objects.link(ob)
    for m in materials:mesh.materials.append(m)
    for f,mid in zip(mesh.polygons,ids):f.material_index=mid
    mesh.set_sharp_from_angle(angle=math.radians(36))
    for f in mesh.polygons:f.use_smooth=True
    return ob
capsule=build(0)
def orient(o):o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
def softbox(pos,energy,size,color):
    bpy.ops.object.light_add(type='AREA',location=Vector(pos)*.01)
    light=bpy.context.object;light.data.energy=energy;light.data.size=size*.01
    light.data.color=color;orient(light)
softbox((4,-5,7),.18,5,(1,.905,.76));softbox((-4,3,2),.235,4,(.44,.78,1))
softbox((3,4,-2),.155,5,(1,.79,.58));softbox((-3,-4,-1),.06,5,(.82,.89,1))
world=bpy.data.worlds.new('Studio');sc.world=world;world.color=(.25,.25,.25)
bpy.ops.object.camera_add(location=(.052,-.123,.055));cam=bpy.context.object;sc.camera=cam;orient(cam)
cam.rotation_euler.rotate_axis('Z',pi*.232);cam.data.type='ORTHO';cam.data.ortho_scale=.0585;cam.data.clip_start=.001
sc.render.engine='CYCLES';sc.cycles.samples=24;sc.cycles.use_denoising=True
sc.render.film_transparent=True;sc.render.image_settings.color_mode='RGBA'
sc.render.resolution_x=sc.render.resolution_y=512;sc.render.resolution_percentage=100
sc.render.filepath=str(out/'g18_pulse_marker.png')
if '--surface-only' not in sys.argv:
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'P18_Tracker.blend'))
    bpy.ops.render.render(write_still=True)
out=out/'TangentR2'
out.mkdir(exist_ok=True)
for i in range(4):
    ob=capsule if i==0 else build(i)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    mesh=ob.data
    attr=mesh.color_attributes.new(name='Color',type='BYTE_COLOR',domain='CORNER')
    for f in mesh.polygons:
        mid=f.material_index
        for j in f.loop_indices:
            attr.data[j].color=(*colors[mid],1. if mid==4 else 0.)
        f.material_index=0
    # The coating uses vertex color. Supply a separate planar chart for every
    # face so triangulation and the LOD importer always have a tangent frame.
    uv=mesh.uv_layers.new(name='Surface')
    for face in mesh.polygons:
        normal=face.normal.normalized()
        ref=Vector((0,0,1)) if abs(normal.z)<.94 else Vector((0,1,0))
        tangent=ref.cross(normal).normalized()
        bitangent=normal.cross(tangent).normalized()
        for j in face.loop_indices:
            pos=mesh.vertices[mesh.loops[j].vertex_index].co
            uv.data[j].uv=(.5+pos.dot(tangent)*12.,.5+pos.dot(bitangent)*12.)
    mesh.materials.clear();mesh.materials.append(materials[0])
    bpy.ops.object.modifier_add(type='TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=ob.modifiers[-1].name)
    bpy.ops.export_scene.fbx(filepath=str(out/('SM_P18_Tracker_LOD%d.fbx'%i)),use_selection=True,object_types={'MESH'},
        axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,colors_type='SRGB',bake_anim=False,apply_unit_scale=True,path_mode='STRIP')
    bpy.data.objects.remove(ob,do_unlink=True)
