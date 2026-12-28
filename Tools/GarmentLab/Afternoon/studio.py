"""Publish both states as rigged, editable fitting masters. Never export the underlying mannequin."""
import bpy,json,os,sys
from pathlib import Path
from mathutils import Matrix,Vector,Quaternion
from collections import defaultdict
src=Path(os.environ['DN_WORK']);out=src/'Game'
shell=(out/'Keratin_BaseColor.png').is_file()
battle=(out/'Hide_BaseColor.png').is_file()
if shell:
    sys.path.insert(0,str(Path(__file__).resolve().parent/'Shell'))
    from studio_surface import set_surface
a=src/'Author'
rig=json.loads((a/'rig.json').read_bytes())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene;sc.unit_settings.system='METRIC'
def coll(name):
    c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
def xyz(v):return Vector((v[0],-v[1],v[2]))*.01
def material(name):
    m=bpy.data.materials.new(name);m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    def node(k,x,y):
        q=m.node_tree.nodes.new('ShaderNode'+k);q.location=(x,y);return q
    link=m.node_tree.links.new
    def tex(role,y):
        n=node('TexImage',-1100,y);n.image=bpy.data.images.load(str(out/(name+'_'+role+'.png')))
        if role!='BaseColor':n.image.colorspace_settings.name='Non-Color'
        return n.outputs['Color']
    link(tex('BaseColor',480),bs.inputs['Base Color'])
    split=node('SeparateColor',-735,30);link(tex('ORM',80),split.inputs[0])
    link(split.outputs[1],bs.inputs['Roughness']);link(split.outputs[2],bs.inputs['Metallic'])
    if shell:
        set_surface(name,m.node_tree,bs,split)
        if battle and name=='Keratin':
            bs.inputs['Specular IOR Level'].default_value=.426
            bs.inputs['IOR'].default_value=1.515
            if 'Thin Film Thickness' in bs.inputs:
                bs.inputs['Thin Film IOR'].default_value=1.105
                bs.inputs['Thin Film Thickness'].default_value=365.
        normal=node('NormalMap',-353,-300)
        link(tex('NormalGL',-360),normal.inputs['Color'])
        link(normal.outputs[0],bs.inputs['Normal'])
        return m
    n=node('SeparateColor',-850,-385);link(tex('NormalDX',-355),n.inputs[0])
    inv=node('Math',-665,-635);inv.operation='SUBTRACT';inv.inputs[0].default_value=1.
    link(n.outputs[1],inv.inputs[1])
    merge=node('CombineColor',-439,-336)
    for i,s in enumerate([n.outputs[0],inv.outputs[0],n.outputs[2]]):link(s,merge.inputs[i])
    normal=node('NormalMap',-201,-300);link(merge.outputs[0],normal.inputs['Color']);link(normal.outputs[0],bs.inputs['Normal'])
    return m
mats=[material(k)for k in ['Cloth','Findings']]
if (out/'Trims_BaseColor.png').is_file():
    mats.append(material('Trims'))
    if shell:mats.append(material('Keratin'))
    if battle:mats.append(material('Hide'))
    if (out/'Calfskin_BaseColor.png').is_file():mats.append(material('Calfskin'))
    for cloth in (() if shell else (mats[0],mats[2])):
        bs=cloth.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Sheen Weight'].default_value=.19
        bs.inputs['Sheen Roughness'].default_value=.82
rigdata=bpy.data.armatures.new('Kaitlin | native rest')
arm=bpy.data.objects.new('Kaitlin',rigdata);coll('00 | Rig').objects.link(arm)
bpy.context.view_layer.objects.active=arm;arm.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
flip=Matrix.Diagonal((1.,-1.,1.))
for j in rig['bones']:
    bone=rigdata.edit_bones.new(j['name']);tf=j['tf'];R=flip@Quaternion([tf[6],*tf[3:6]]).to_matrix()@flip
    bone.head=xyz(tf);bone.tail=bone.head+R.col[0]*.025
    bone.align_roll(R.col[2])
    if j['parent']>=0:bone.parent=rigdata.edit_bones[rig['bones'][j['parent']]['name']]
bpy.ops.object.mode_set(mode='OBJECT');arm.display_type='WIRE'
arm['source_mesh']=rig['driver']
for mode in (['WhiteDragon'] if battle else ['Traveler','WhiteDragon']):
    data=json.loads((out/(mode+'.json')).read_bytes())
    group=coll(mode);cursor=0
    # Group the small metalwork by type while keeping the cloth articles independent.
    groups=defaultdict(list)
    for label,count in data['sections']:
        groups[(label,data['slots'][cursor])].extend(range(cursor,cursor+count));cursor+=count
    for (label,slot),indices in groups.items():
        points={};tri=[]
        for i in indices:
            tri.append([points.setdefault(j,len(points)) for j in data['triangles'][i]])
        geo=bpy.data.meshes.new(label)
        geo.from_pydata([xyz(data['positions'][i])for i in points],[],tri);geo.update()
        ob=bpy.data.objects.new(label,geo);group.objects.link(ob)
        ob.data.materials.append(mats[slot])
        uv=geo.uv_layers.new(name='Warp')
        vertices=list(points)
        for face in geo.polygons:
            face.use_smooth=True
            for c in face.loop_indices:
                u,v=data['uv'][vertices[geo.loops[c].vertex_index]]
                uv.data[c].uv=(u,1.-v)
        channels={}
        for vid,local in points.items():
            for k,weight in data['weights'][vid]:
                if k not in channels:channels[k]=ob.vertex_groups.new(name=data['bones'][k])
                channels[k].add([local],weight,'REPLACE')
        mod=ob.modifiers.new('Kaitlin native weights','ARMATURE');mod.object=arm;ob.parent=arm
    bpy.ops.object.select_all(action='DESELECT')
    for ob in group.objects:ob.select_set(True)
    arm.select_set(True);bpy.context.view_layer.objects.active=arm
    bpy.ops.export_scene.gltf(filepath=str(out/(mode+'.glb')),export_format='GLB',use_selection=True,
        export_skins=True,export_animations=False,export_all_influences=True,export_image_format='AUTO')
    group.hide_viewport=True;group.hide_render=True
active=bpy.data.collections['WhiteDragon' if battle else 'Traveler']
active.hide_viewport=False;active.hide_render=False
arm.hide_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active
            v.region_3d.view_location=(0,0,.76);v.region_3d.view_distance=2.2
            v.region_3d.view_rotation=Vector((-.34,1,-.07)).to_track_quat('-Z','Y')
            v.overlay.show_overlays=False;v.shading.type='MATERIAL'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a/'Afternoon_Kaitlin.blend'),compress=True)
