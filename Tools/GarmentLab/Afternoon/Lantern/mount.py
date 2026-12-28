"""Carry the changed garment into the editable asset and portable meshes."""
from collections import defaultdict
import json,bpy
from mathutils import Vector
import os
from pathlib import Path
b=json.loads((Path(os.environ.get('AF_LANTERN_BODY',root/'Game'))/'Traveler.json').read_bytes())
group=defaultdict(dict);cursor=0
for name,n in b['sections']:
    if name in ('Coat','Coat_fold','Mantle','Mantle_fold','Button_stand','Button_stitch','Button_eye','Tunic','Tunic_fold','Strap_front','Sling_thread'):
        order=group[name,b['slots'][cursor]]
        for tri in b['triangles'][cursor:cursor+n]:
            for k in tri:order.setdefault(k,len(order))
    cursor+=n
for (name,slot),order in group.items():
    mesh=clothes.objects[name].data
    if len(mesh.vertices)!=len(order):raise RuntimeError('Changed vertex order '+name)
    normals=[]
    for i,index in order.items():
        x,y,z=b['positions'][i]
        mesh.vertices[index].co=Vector((x,-y,z))*.01
        x,y,z=b['normals'][i];normals.append((x,-y,z))
    mesh.update();mesh.normals_split_custom_set_from_vertices(normals)
# Use an understated tint per valley fold even in software without a node graph.
ob=bpy.data.objects['Folded_paper_boat']
colors=ob.data.color_attributes.new(name='Fold',type='FLOAT_COLOR',domain='POINT')
for loop in ob.data.loops:
    t=1.-ob.data.uv_layers.active.data[loop.index].uv.y
    colors.data[loop.vertex_index].color=(.22+.78*t,.31+.69*t,.43+.56*t,1.)
paper=hood_mats[3];tree=paper.node_tree;principled=tree.nodes.get('Principled BSDF')
dye=tree.nodes.new('ShaderNodeVertexColor');dye.layer_name='Fold';dye.location=(-370,390)
tree.links.new(dye.outputs['Color'],principled.inputs['Base Color'])
tree.links.new(dye.outputs['Color'],principled.inputs['Emission Color'])
principled.inputs['Emission Strength'].default_value=.19
hood_mats[1].node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.324
if globals().get('wisp'):
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parents[1]/'Wisp/remount.py'),init_globals=dict(b=b,clothes=clothes,hood_mats=hood_mats))
bpy.context.view_layer.update()
export_set('Traveler',list(clothes.objects))
