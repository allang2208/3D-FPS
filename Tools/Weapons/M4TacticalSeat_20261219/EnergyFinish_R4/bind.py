"""Build a texture-linked Blender review master from the textured atlas geometry."""
import sys,json
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
sc=open_file(work/'EA_UV.blend')
groups=json.loads(sc['mapset'])
for image in bpy.data.images:
    if image.name.startswith('T_M4Energy_'):
        image.filepath=str(dest.parents[1]/'Textures'/image.name)
        image.reload()
    if image.name.startswith('T_BL01_'):
        image.filepath=str(emitter/'Textures'/image.name)
        image.reload()
for key,names in groups.items():
    mat=bpy.data.materials.new('EA R4  |  '+key+'  •  4096')
    mat.use_nodes=True
    t=mat.node_tree;n=t.nodes;link=t.links.new
    p=n.get('Principled BSDF');p.location=(460,345)
    n.get('Material Output').location=(836,345)
    def node(typ,x,y,title=''):
        a=n.new('ShaderNode'+typ);a.location=(x,y);a.label=title
        return a
    uv=node('UVMap',-1150,220,'Unique UV0');uv.uv_map='UV0'
    for tag,y in [('BC',628),('ORM',201),('N_GL',-235)]:
        im=bpy.data.images.load(str(dest/'Textures_4K'/key/('T_EA_'+key+'_'+tag+'.png')),check_existing=True)
        im.colorspace_settings.name='sRGB' if tag=='BC' else 'Non-Color'
        o=node('TexImage',-848,y,'4K  /  '+tag);o.width=315;o.image=im;o.extension='EXTEND'
        link(uv.outputs[0],o.inputs[0])
        if tag=='BC':
            base=o.outputs[0];o.select=True;n.active=o
        elif tag=='ORM':
            sep=node('SeparateColor',-381,122,'AO  /  Roughness  /  Metallic')
            link(o.outputs[0],sep.inputs[0])
            link(sep.outputs[1],p.inputs['Roughness']);link(sep.outputs[2],p.inputs['Metallic'])
            a=node('MixRGB',64,491,'Cavity • studio contribution')
            a.blend_type='MULTIPLY';a.inputs[0].default_value=.41
            link(base,a.inputs[1]);link(sep.outputs[0],a.inputs[2])
            link(a.outputs[0],p.inputs['Base Color'])
        else:
            normal=node('NormalMap',-162,-338,'OpenGL  /  +Y')
            normal.uv_map='UV0';normal.inputs['Strength'].default_value=.91
            link(o.outputs[0],normal.inputs['Color']);link(normal.outputs[0],p.inputs['Normal'])
    for name in names:
        for ob in bpy.data.collections[name].all_objects:
            if ob.type!='MESH':continue
            ob.data.materials.clear();ob.data.materials.append(mat)
            ob.data.polygons.foreach_set('material_index',np.zeros(len(ob.data.polygons),'i'))
            ob.data.update()
    print('BOUND',key,flush=True)
# The emitter, optical guide surfaces and lens materials remain independent.
sc.cycles.samples=36;sc.cycles.adaptive_threshold=.024
sc['notes']='4K atlases on groups 01, 05, 06 and 07 • original R2 lighting and powered emitters at rest.'
sc['source']='EA_R4_Construction.blend'
notes=bpy.data.texts.new('README   |   EA R4')
notes.write('EA R4. 01 + 05 share Guard. 06 uses Receiver. 07 uses Emitter. Separate editable pre-bevel geometry in EA_R4_Construction.blend. 02 is an optional BL-01 for presentation. 00 is the R2 carrier and 03 is the original carrier. Both hidden. 08 contains the optically layered cells and preserved axial shaft. 09 contains the old R3 lights and replaced details.\n')
camera(sc,*cams['Detail'])
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active;space.region_3d.view_location=(-.013,-.08,.059)
        space.region_3d.view_rotation=sc.camera.rotation_euler.to_quaternion()
        space.region_3d.view_distance=.369;space.lens=67;space.clip_start=.00012;space.clip_end=30
        space.shading.type='MATERIAL';space.overlay.show_overlays=False
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.wm.save_as_mainfile(filepath=str(new),relative_remap=True,compress=True)
# Make the reviewed copy's texture folder relocatable with the project tree.
for im in bpy.data.images:
    if im.source=='FILE' and im.filepath and not im.packed_file:
        im.filepath=bpy.path.relpath(bpy.path.abspath(im.filepath),start=str(dest))
bpy.ops.wm.save_as_mainfile(filepath=str(new),relative_remap=False,compress=True)
print('Review ready',new,flush=True)
