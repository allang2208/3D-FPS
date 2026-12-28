"""Independent, editable study. Physical 2.5D displacement of the same plate, with no parallax, colour or normal map."""
from pathlib import Path
import sys,bpy,json
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
import studio as st
st.scene=s=bpy.context.scene
st.master=MASTER;st.work=WORK;st.review=REVIEW
base=next(o for o in s.objects if 'Obverse' in o.name)
img=next(i for i in bpy.data.images if i.name.startswith('AP_Chase_Height16'))
img.use_fake_user=True
base.parent=None;base.modifiers.clear();base.data.materials.clear()
for o in list(s.objects):
    if o!=base and (o.type=='ARMATURE' or o.type=='MESH' and o.name!='Slate'):bpy.data.objects.remove(o,do_unlink=True)
base.name='Pheasant • chased relief master'
mat=bpy.data.materials.new('Uniform pewter • no texture');mat.use_nodes=True
p=mat.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(.29,.269,.23,1)
p.inputs['Roughness'].default_value=.442;p.inputs['Metallic'].default_value=.55
base.data.materials.append(mat)
sub=base.modifiers.new('01  •  Simple relief tessellation','SUBSURF')
sub.subdivision_type='SIMPLE';sub.levels=3;sub.render_levels=4;sub.uv_smooth='NONE'
tex=bpy.data.textures.new('02  •  Registered 16 bit master',type='IMAGE')
tex.image=img;tex.extension='EXTEND'
if hasattr(tex,'use_mipmap'):tex.use_mipmap=False
mod=base.modifiers.new('02  •  Engraving height','DISPLACE')
mod.texture=tex;mod.texture_coords='UV';mod.uv_layer='UV0';mod.direction='NORMAL'
mod.mid_level=.218;mod.strength=.00052
bpy.context.view_layer.objects.active=base;base.select_set(True)
for a in s.objects:
    if a.type=='LIGHT':
        a.data.energy*=.28
        if 'High edge' in a.name:a.data.energy=0.
        if 'Ribbon' in a.name:
            a.location=(-.19,-.095,.24);a.data.energy=4.55;a.data.size=.115;a.data.size_y=.215
            a.data.color=(1,.95,.91);st.look(a,(.11,-.019,.042))
for n in s.world.node_tree.nodes:
    if n.type=='BACKGROUND' and n.inputs[0].is_linked:n.inputs[1].default_value=.145
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_distance=.083;space.region_3d.view_location=(.109,-.019,.0426)
            space.region_3d.view_rotation=Vector((-.17,-1,.12)).to_track_quat('Z','Y')
            space.shading.color_type='SINGLE';space.shading.single_color=(.45,.43,.39)
            space.shading.light='MATCAP';space.shading.studio_light='basic_side.exr'
            space.shading.show_cavity=False
st.camera('Chase',2560)
s.camera.location=(-.26,-1.15,.314);st.look(s.camera,(.109,-.019,.0426))
s.camera.data.ortho_scale=.112;s.render.resolution_y=1312
s.render.filepath='//Pewter.png'
s.cycles.samples=16;s.cycles.device='CPU'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(HEIGHT/'Pheasant_High.blend'),compress=True,relative_remap=False)
s.render.filepath=str(REVIEW/'Pewter.png')
bpy.ops.render.render(write_still=True)
