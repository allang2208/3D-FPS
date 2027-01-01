"""Read only the ten R3 boxes after publication. No world, PIE or profile is created."""
from pathlib import Path
import unreal as ue, json, sys
here = Path(__file__).resolve().parent
root = here.parents[3]
sys.path.insert(0,str(root/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
ue.load_module('StaticMeshEditor')
sm=ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
if sm is None:sm=ue.new_object(ue.StaticMeshEditorSubsystem)
lib=ue.MaterialEditingLibrary
rows={}
meshes=json.loads((here/'published.json').read_text(encoding='utf8'))
items=json.loads((root/'Content/ColdSteelData/items.json').read_text(encoding='utf-8-sig'))
for ammo,package in meshes.items():
    mesh=ue.load_asset(items[ammo]['world_mesh'])
    if not mesh or mesh.get_path_name()!=package:raise RuntimeError('Mesh '+ammo)
    material=mesh.get_material(0)
    master=material.get_editor_property('parent')
    tex=lib.get_material_instance_texture_parameter_value(material,'Print')
    lods=sm.get_lod_count(mesh)
    rows[ammo]=dict(mesh=package,instance=material.get_name(),master=master.get_name(),
        texture=tex.get_name(),collisions=sm.get_simple_collision_count(mesh),
        lods=lods,triangles=[mesh.get_num_triangles(i) for i in range(lods)])
    if (material.get_name()!='MI_'+ammo or tex.get_name()!='T_'+ammo or master.get_name()!='M_Carton'
        or lods!=3 or not rows[ammo]['collisions'] or min(rows[ammo]['triangles'])<=0):
        raise RuntimeError(str(rows[ammo]))
if len(rows)!=10:raise RuntimeError('Wrong number of boxes')
(root/'Work/AmmoTierExpansion_20261231').mkdir(parents=True, exist_ok=True)
(root/'Work/AmmoTierExpansion_20261231/assets.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
ue.log('Read ten published boxes including LODs, collision, parent and print binding')
