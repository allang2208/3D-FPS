"""R6 Blender shader settings shared by body and hood. Keep AO on the packed glTF ORM."""
import bpy
from io_scene_gltf2.blender.com.material_helpers import create_settings_group,get_gltf_node_name

def set_surface(name,tree,bs,orm):
    textile=name in ('Cloth','Trims','Wool')
    bs.inputs['IOR'].default_value=1.38 if textile else 1.46
    bs.inputs['Specular IOR Level'].default_value=.28 if textile else .30 if name=='Keratin' else .37
    # White sheen tint can survive as a full-strength glTF extension. Fiber direction
    # and highlights are supplied by the woven normals and the gloss field instead.
    bs.inputs['Sheen Weight'].default_value=0.
    bs.inputs['Sheen Tint'].default_value=(0.,0.,0.,1.)
    label=get_gltf_node_name()
    ao=tree.nodes.new('ShaderNodeGroup')
    ao.node_tree=bpy.data.node_groups.get(label) or create_settings_group(label)
    ao.location=(-430,260)
    tree.links.new(orm.outputs[0],ao.inputs['Occlusion'])
