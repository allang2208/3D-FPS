"""Attach the atlas to the editable design, then create detachable game modules and exports."""
from pathlib import Path
import sys,math,json,collections
import bpy
sys.path.insert(0,str(Path(__file__).parent))
from paths import WORK,DEST,out
bpy.ops.wm.open_mainfile(filepath=str(WORK/'UV.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
folder=out('Exchange')
def active(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:ob.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
def bind():
    m=bpy.data.materials.new('P18_Armor')
    m.use_nodes=True
    nt=m.node_tree;new=nt.nodes.new;link=nt.links.new;bs=nt.nodes.get('Principled BSDF')
    bs.location=400,300;nt.nodes.get('Material Output').location=780,300
    def tex(name,y,raw=False):
        p=DEST/'PBR'/('T_P18_'+name+'_4K.png')
        im=bpy.data.images.load(str(p));im.colorspace_settings.name='Non-Color' if raw else 'sRGB'
        node=new('ShaderNodeTexImage');node.name=node.label=name;node.image=im
        node.location=-460,y
        return node.outputs['Color']
    link(tex('BC',690),bs.inputs['Base Color'])
    sep=new('ShaderNodeSeparateColor');sep.location=-80,270
    link(tex('ORM',285,True),sep.inputs[0])
    link(sep.outputs[1],bs.inputs['Roughness']);link(sep.outputs[2],bs.inputs['Metallic'])
    oc=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
    oc.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    ocnode=new('ShaderNodeGroup');ocnode.node_tree=oc;ocnode.location=165,530
    link(sep.outputs[0],ocnode.inputs[0])
    N=new('ShaderNodeNormalMap');N.location=-76,-113
    link(tex('NormalGL',-100,True),N.inputs['Color']);link(N.outputs[0],bs.inputs['Normal'])
    link(tex('Emission',-500),bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=2.15
    return m
armor=bind()
sc=bpy.context.scene
objects=[o for o in sc.objects if o.type=='MESH']
for o in objects:
    if o['finish']!='glass':o.data.materials[0]=armor
    else:
        lens=o.data.materials[0];lens.name='P18_Sapphire'
        p=lens.node_tree.nodes.get('Principled BSDF');p.inputs['Roughness'].default_value=.095
        p.inputs['Alpha'].default_value=.205;p.inputs['Base Color'].default_value=(.007,.11,.138,1)
        p.inputs['Coat Weight'].default_value=.38;p.inputs['Coat Roughness'].default_value=.076
for m in bpy.data.images:
    if m.source=='FILE' and m.filepath and m.users:m.pack()
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            a.spaces.active.shading.color_type='TEXTURE'
            a.spaces.active.shading.show_cavity=False
for mat in [armor]:
    nt=mat.node_tree;nt.nodes.active=nt.nodes.get('BC')
bpy.ops.wm.save_as_mainfile(filepath=str(out()/'P18_Finish.blend'),compress=True)
def fbx(objs,path):
    active(objs)
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH'},
        use_mesh_modifiers=False,bake_anim=False,add_leaf_bones=False,axis_forward='-Y',axis_up='Z',
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',mesh_smooth_type='FACE',
        use_tspace=True,path_mode='STRIP')
def assemble(level):
    groups=collections.defaultdict(list)
    for o in objects:
        if level>o['detail']:continue
        group=o['module'];bone=o['bone']
        label=group+('_Glass' if o['finish']=='glass' else '')+'_'+bone
        dup=o.copy();dup.data=o.data.copy();sc.collection.objects.link(dup)
        if level and len(dup.data.polygons)>65:
            # Thin cover plates stay full. Remove small ribs first, then soften the bevel tessellation.
            mod=dup.modifiers.new('Distance','DECIMATE')
            mod.ratio=(1,.55,.23,.10)[level]
            if 'Palm contour' in o.name:mod.ratio=(1,.78,.49,.26)[level]
            if 'Stipple' in o.name:mod.ratio=(1,.61,.28,.14)[level]
            if group=='05_Irons':mod.ratio=(1,.8,.58,.4)[level]
            mod.use_collapse_triangulate=True
            norm=dup.modifiers.new('Reweight','WEIGHTED_NORMAL');norm.keep_sharp=True
        groups[label].append(dup)
    result=[]
    for key,arr in sorted(groups.items()):
        active(arr)
        if level:bpy.ops.object.convert(target='MESH')
        if len(arr)>1:bpy.ops.object.join()
        o=bpy.context.object;o.name='P18_'+key;o.data.name=o.name
        # Keep the art exchange free of baked animation and unused component data.
        for k in ['part_id','finish','detail']:
            if k in o:del o[k]
        result.append(o)
    return result
summary=[]
for level in range(4):
    assembled=assemble(level)
    if level==0:
        for mod in sorted(set(o['module'] for o in assembled)):
            fbx([o for o in assembled if o['module']==mod],out('Exchange/Modules')/('P18_'+mod+'.fbx'))
        active(assembled)
        bpy.ops.export_scene.gltf(filepath=str(folder/'PULSE-18.glb'),export_format='GLB',
            use_selection=True,export_texcoords=True,export_normals=True,export_tangents=True,
            export_materials='EXPORT',export_extras=True,export_animations=False)
        (WORK/'modules.json').write_text(json.dumps([o.name for o in assembled]))
        bpy.data.libraries.write(str(WORK/'bindings.blend'),set(assembled),compress=True)
    path=folder/('PULSE-18_LOD%d.fbx'%level)
    fbx(assembled,path)
    count=sum(len(o.data.polygons)for o in assembled)
    print(path.name,count,flush=True)
    summary.append(dict(lod=level,triangles=count,meshes=[dict(name=o.name,bone=o['bone'],module=o['module'],tris=len(o.data.polygons))for o in assembled]))
    for o in assembled:bpy.data.objects.remove(o,do_unlink=True)
(folder/'modules.json').write_text(json.dumps(summary,indent=2))
