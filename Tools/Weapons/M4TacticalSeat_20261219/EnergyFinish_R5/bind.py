"""Rebind only the R5 texture files and vertical status optics."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
sc=open_file(work/'R5_unbound.blend')
# Split only material corners which shared atlas interiors in the incoming file.
for name,edits in json.loads((work/'patches.json').read_text()).items():
    ob=bpy.data.objects[name];me=ob.data
    me.calc_loop_triangles()
    tr=me.loop_triangles
    v=[tuple(p.co) for p in me.vertices]
    f=[list(t.vertices) for t in tr]
    loops=np.array([list(t.loops) for t in tr],dtype='i')
    uv=np.empty(len(me.loops)*2,'f');me.uv_layers['UV0'].data.foreach_get('uv',uv)
    u=uv.reshape(-1,2)[loops]
    norm=np.empty(len(me.loops)*3,'f');me.corner_normals.foreach_get('vector',norm)
    nrm=norm.reshape(-1,3)[loops]
    for local,coord in edits:u[local]=coord
    target=bpy.data.meshes.new(name+' • split corner UV')
    target.from_pydata(v,[],f);target.update()
    target.materials.append(me.materials[0])
    target.uv_layers.new(name='UV0').data.foreach_set('uv',u.ravel())
    target.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    target.normals_split_custom_set(nrm.reshape(-1,3).tolist());target.update()
    ob.data=target
for im in bpy.data.images:
    if im.name.startswith('T_EA_') and im.name.endswith('.png'):
        im.filepath=str(dest/'Textures_4K'/im.name.split('_')[2]/im.name)
        im.reload()
m=bpy.data.materials['EA R5 | Vertical emitter'];t=m.node_tree;t.nodes.clear()
def node(typ,x,y):
    n=t.nodes.new('ShaderNode'+typ);n.location=(x,y);return n
ln=t.links.new
o=node('OutputMaterial',704,79)
uv=node('UVMap',-912,335);uv.uv_map='UV0'
img=node('TexImage',-580,358)
img.image=bpy.data.images.load(str(dest/'Textures_4K'/'Receiver'/'T_EA_Status_Emissive.png'),check_existing=True)
img.image.colorspace_settings.name='sRGB';img.extension='EXTEND'
ln(uv.outputs['UV'],img.inputs[0])
p=node('BsdfPrincipled',128,247)
p.inputs['Base Color'].default_value=(.009,.019,.027,1)
p.inputs['Roughness'].default_value=.351
p.inputs['IOR'].default_value=1.452
p.inputs['Emission Strength'].default_value=1.51
ln(img.outputs[0],p.inputs['Emission Color']);ln(p.outputs[0],o.inputs[0])
# Keep alternate mask as a non-color export, independent of the precolored source.
m['mask']='Textures_4K/Receiver/T_EA_Status_EmissionMask.png'
sc.cycles.samples=52
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.region_3d.view_location=(-.016,-.132,.018)
        space.region_3d.view_rotation=sc.camera.rotation_euler.to_quaternion()
        space.region_3d.view_distance=.184;space.lens=58;space.clip_start=.0001;space.clip_end=30
for im in bpy.data.images:
    if im.source=='FILE' and im.filepath and not im.packed_file:
        im.filepath=bpy.path.relpath(bpy.path.abspath(im.filepath),start=str(dest))
sc['source']='../EnergyFinish_R4/M4_Energy_Finish_R4.blend'
notes=bpy.data.texts.new('README | R5 windows')
notes.write('R5: the receiver cover and light inserts replace the angled indicators. 08 contains the optical surfaces. Guard and Emitter keep the R4 maps. Do not mix R4 and R5 Receiver UV and texture files. Off-line review only.')
bpy.ops.wm.save_as_mainfile(filepath=str(new),relative_remap=False,compress=True)
