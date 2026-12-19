import bpy,sys, pathlib,runpy,json
from mathutils import Vector
d=runpy.run_path(str(pathlib.Path(__file__).with_name('studio.py')))
globals().update({k:v for k,v in d.items() if not k.startswith('_')})
def material(a):
    m=bpy.data.materials.new('DE  •  '+('01  Gunmetal' if a=='A' else '02  Graphite inlays'))
    m.use_nodes=True
    m.diffuse_color=(.24,.23,.22,1) if a=='A' else (.062,.059,.061,1)
    nd=m.node_tree.nodes;link=m.node_tree.links.new
    nd.clear()
    uv=nd.new('ShaderNodeUVMap');uv.uv_map='UV_Art';uv.location=(-950,0)
    def tex(ch,y,color=False):
        t=nd.new('ShaderNodeTexImage')
        t.image=bpy.data.images.load(str(art/'Maps'/('T_DE50X_'+a+'_'+ch+'.png')))
        t.image.colorspace_settings.name='sRGB' if color else 'Non-Color'
        t.width=260;t.location=(-695,y);t.label='4K    /    '+ch
        link(uv.outputs[0],t.inputs[0])
        return t
    color=tex('BaseColor',480,True);orm=tex('ORM',135);normal=tex('NormalGL',-225)
    split=nd.new('ShaderNodeSeparateColor');split.location=(-329,85);split.label='AO    /    Roughness    /    Metal'
    link(orm.outputs[0],split.inputs[0])
    mod=nd.new('ShaderNodeMixRGB');mod.blend_type='MULTIPLY';mod.location=(-78,450);mod.inputs[0].default_value=.19;mod.label='Light cavity tint'
    link(color.outputs[0],mod.inputs[1]);link(split.outputs[0],mod.inputs[2])
    nor=nd.new('ShaderNodeNormalMap');nor.location=(-311,-225);nor.uv_map='UV_Art'
    nor.inputs[0].default_value=1.3 if a=='B' else 1.46
    link(normal.outputs[0],nor.inputs[1])
    bs=nd.new('ShaderNodeBsdfPrincipled');bs.location=(220,345)
    link(mod.outputs[0],bs.inputs['Base Color']);link(split.outputs[1],bs.inputs['Roughness']);link(split.outputs[2],bs.inputs['Metallic']);link(nor.outputs[0],bs.inputs['Normal'])
    end=nd.new('ShaderNodeOutputMaterial');end.location=(600,345);link(bs.outputs[0],end.inputs[0])
    nd.active=color
    return m
mats=[material(a) for a in 'AB']
for ob in scene.objects:
    if ob.type!='MESH':continue
    ob.data.materials.clear();ob.data.materials.append(mats[ob['atlas']])
    ob.select_set(False)
    for key in ('w','cuts','finish'):del ob[key]
for m in list(bpy.data.materials):
    if not m.users:bpy.data.materials.remove(m)
for mesh in list(bpy.data.meshes):
    if mesh.users==0:bpy.data.meshes.remove(mesh)
for im in list(bpy.data.images):
    if im.name.startswith('T_ArgentWing_'):bpy.data.images.remove(im,do_unlink=True)
bpy.context.view_layer.objects.active=None
framing('Hero')
scene['Reference']='V2.1 / DE-50X three-view appearance study'
scene['Material Notes']='Packed RGB masks R occlusion, G roughness, B metallic. OpenGL tangent normal. Alternative DirectX normal, individual channels and 16-bit height in Maps.'
scene['UV report']=(out/'UV.json').read_text()
scene['Mesh report']=str(sum(len(ob.data.polygons) for ob in scene.objects if ob.type=='MESH'))+' triangles'
scene.render.filepath='//DE50X.png'
for ar in bpy.context.screen.areas:
    if ar.type=='VIEW_3D':
        sp=ar.spaces.active;rv=sp.region_3d;rv.view_rotation=scene.camera.rotation_euler.to_quaternion();rv.view_location=(.02,0,.032);rv.view_distance=2.55;rv.view_perspective='ORTHO'
        sp.overlay.show_overlays=False;sp.show_gizmo=False
        sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO'
        sp.shading.studio_light='paint.sl';sp.shading.show_cavity=True;sp.shading.cavity_type='BOTH'
        sp.shading.curvature_ridge_factor=1.2;sp.shading.curvature_valley_factor=1
# the studio is not part of the artwork
bpy.context.preferences.filepaths.save_version=0
for im in bpy.data.images:
    if im.source=='FILE' and im.filepath and not im.packed_file:
        im.pack()
        if 'T_DE50X' in im.name:im.filepath='//Maps/'+im.name
        else:im.filepath='//Studio/'+im.name
bpy.ops.wm.save_as_mainfile(filepath=str(art/'DE50X_V2_1.blend'),relative_remap=False)
print('Packed:',[(i.name,len(i.packed_files)) for i in bpy.data.images])
for key in args[1:]:render(key)
