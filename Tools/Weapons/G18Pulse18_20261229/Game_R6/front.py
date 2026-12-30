from pathlib import Path
import os,bpy,math
from mathutils import Vector as V
out=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/Path(__file__).parent.parent.name/'Game_R6/Motion'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
paint=[(.030,.041,.055),(.14,.18,.215),(.50,.54,.60),(.96,.51,.002),(.002,.77,1.)]
materials=[]
for i,c in enumerate(paint):
    m=bpy.data.materials.new('P18_skin_%d'%i);m.diffuse_color=(*c,1.);materials.append(m)
def piece(x,y,z,w,d,h,material,bevel=.04,segments=3):
    bpy.ops.mesh.primitive_cube_add(size=1,location=V((x,-y,z))*.01)
    ob=bpy.context.object;ob.dimensions=V((w,d,h))*.01
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.data.materials.append(materials[material])
    if bevel:
        b=ob.modifiers.new('Crowned edges','BEVEL');b.width=min(bevel,min(w,h,d)*.42)*.01;b.segments=segments
        bpy.ops.object.modifier_apply(modifier=b.name)
def save(name):
    bpy.ops.object.select_all(action='SELECT');obj=bpy.context.selected_objects[0];bpy.context.view_layer.objects.active=obj
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    obj.name=name
    geo=obj.data;attr=geo.color_attributes.new(name='Color',type='BYTE_COLOR',domain='CORNER')
    for f in geo.polygons:
        c=geo.materials[f.material_index].diffuse_color
        for li in f.loop_indices:attr.data[li].color=c
        f.material_index=0
    geo.materials.clear();geo.materials.append(materials[0])
    bpy.ops.object.modifier_add(type='TRIANGULATE');bpy.ops.object.modifier_apply(modifier=obj.modifiers[-1].name)
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',
        axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,colors_type='SRGB',bake_anim=False,apply_unit_scale=True,path_mode='STRIP')
    bpy.data.libraries.write(str(out/(name+'.blend')),{obj},compress=True)
    bpy.data.objects.remove(obj,do_unlink=True)
# Small powered carriage for the two occupied hands variant.
piece(0,.7,0,1.19,.19,1.09,1)
for x in (-.53,.53):
    piece(x,.433,0,.132,.406,.93,0)
    piece(x,.38,.36,.152,.316,.086,3)
piece(0,.835,0,.52,.127,.84,0)
save('SM_P18_Carrier')
