"""Inventory geometry for the P18. Retain the Game_R4 palette, emissive mask, silhouette and clocking."""
import math,bpy,sys
from mathutils import Vector
from math import pi,sin,cos
out=EXPORT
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
        # Preserve the round lips. Hidden backs, tiny bevels and narrow accents
        # are not tessellated at full-cylinder density.
        radius=max(pt[1] for pt in zr)
        if full:
            steps=([32,20,12,8] if radius>.55 else [20,12,8,6])[lod]
        else:
            steps=max(1,round((b-a)*[6.4,4.1,2.4,1.4][lod]))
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
        if (b-a<.22 and lod>0) or (lod>=2 and h<.30) or b-a<.1:
            section([(z,r),(z+h,r),(z+h,r-d),(z,r-d)],mat,n,a,b)
            return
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
        for i in range([36,18,12][lod]):
            a=2*pi*i/[36,18,12][lod]
            band(-2.40,.54,1.046,1 if i%[6,3,2][lod]==0 else 0,.04,4,a,a+.098,.05)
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
for i in range(4):
    ob=build(i)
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
    bpy.ops.export_scene.fbx(filepath=str(out/('SM_P18_Tracker'+('_LOD%d'%i if i else '')+'.fbx')),use_selection=True,object_types={'MESH'},
        axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,colors_type='SRGB',bake_anim=False,apply_unit_scale=True,path_mode='STRIP')
    bpy.data.objects.remove(ob,do_unlink=True)
