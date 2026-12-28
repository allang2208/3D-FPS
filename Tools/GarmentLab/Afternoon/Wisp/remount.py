"""Rebuild the repaired leather islands on the same armature and material slots."""
import bpy
from collections import defaultdict
groups=defaultdict(list)
keep={'Lace_guard','Guard_thread','Turned_boot_trim','Saddlebag','Bag_flap','Pouch_ear','Pencil_pocket','Indigo_journal'}
start=0
for label,count in b['sections']:
    if label in keep or ('motion' in b and (b['slots'][start]==3 or label in ('Shawl','Shawl_return','Wool_selvage','Fraying_wool','Sleeve_l'))):
        groups[label].extend(b['triangles'][start:start+count])
    start+=count
def xyz(q):return q[0],-q[1],q[2]
for label,source in groups.items():
    ob=clothes.objects[label];original=ob.data
    order={};tri=[]
    for row in source:tri.append([order.setdefault(k,len(order))for k in row])
    geo=bpy.data.meshes.new(label+' | fitted')
    geo.from_pydata([tuple(.01*v for v in xyz(b['positions'][k]))for k in order],[],tri)
    geo.update()
    geo.materials.append(original.materials[0]);ob.data=geo
    ob.vertex_groups.clear()
    groups_by_id={}
    for k,j in order.items():
        for i,w in b['weights'][k]:
            if i not in groups_by_id:groups_by_id[i]=ob.vertex_groups.new(name=b['bones'][i])
            groups_by_id[i].add([j],w,'REPLACE')
    uv=geo.uv_layers.new(name='Warp')
    ix=list(order)
    for poly in geo.polygons:
        poly.use_smooth=True
        for loop in poly.loop_indices:
            u,v=b['uv'][ix[geo.loops[loop].vertex_index]]
            uv.data[loop].uv=(u,1.-v)
    geo.normals_split_custom_set_from_vertices([xyz(b['normals'][k])for k in order])
    if 'motion' in b and any(b['motion'][k] for k in order):
        mask=ob.vertex_groups.new(name='Sling influence')
        for k,j in order.items():
            if b['motion'][k]:mask.add([j],b['motion'][k]/255.,'REPLACE')
        ob['Sling']='Rigid from the rings down. Runtime spring and contact are applied in UE.'
# Use one-sided weather meshes on the glass interior.
hood_mats[2].use_backface_culling=True
