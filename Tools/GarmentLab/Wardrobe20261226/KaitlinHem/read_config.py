"""Read current authored cloth settings directly from the four loaded garments."""
from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(root/'Tools'/'Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import unreal as u

out = root/'Work'/'KaitlinHem'
out.mkdir(exist_ok=True,parents=True)
db = json.loads((root/'Content/ColdSteelData/modular_outfits.json').read_text(encoding='utf-8-sig'))

def read(obj,field):
    try:
        return obj.get_editor_property(field)
    except Exception:
        return None

def dump(v):
    if isinstance(v,(bool,float,str,int)) or v is None:
        return v
    if isinstance(v,u.Object):return v.get_path_name()
    if hasattr(v,'export_text'): return v.export_text()
    return str(v)

cfgkeys = """iteration_count max_iteration_count subdivision_count solver_frequency use_local_space_simulation use_xpbd
use_bending_elements use_geodesic_distance use_ccd use_self_collisions use_self_collision_spheres
self_collision_sphere_radius self_collision_sphere_radius_cull_multiplier self_collision_thickness
collision_thickness friction_coefficient damping_coefficient local_damping_coefficient
anim_drive_stiffness anim_drive_damping bending_stiffness_weighted edge_stiffness_weighted area_stiffness_weighted
tether_stiffness tether_scale linear_velocity_scale angular_velocity_scale max_linear_acceleration
buckling_ratio buckling_stiffness_weighted use_point_based_wind_model mass_mode density use_legacy_backstop""".split()
data={}
for sex,src in [('Jason',db),('Kaitlin',db['body_variants']['kaitlin'])]:
    robe=src['items']['ue_blue_mage_robe']
    for field in ('owner_body_meshes','rig_meshes'):
        path=robe[field][sex]
        mesh=u.load_asset(path)
        entry=dict(path=path,cloth=[])
        data[sex+'_'+field]=entry
        for cloth in read(mesh,'mesh_clothing_assets') or ():
            row={'name':dump(cloth),'ref':dump(read(cloth,'reference_bone_index')),'configs':{}}
            assets=read(cloth,'cloth_configs')
            if assets:
                for key,v in assets.items():
                    row['configs'][str(key)]={k:dump(x) for k in cfgkeys if (x:=read(v,k)) is not None}
            phys=read(cloth,'physics_asset')
            row['physics']=dump(phys)
            row['bodies']=[]
            for body in read(phys,'skeletal_body_setups') or ():
                a=read(body,'agg_geom')
                row['bodies'].append({'bone':str(read(body,'bone_name')), **{k:[dump(j) for j in read(a,k) or ()] for k in ('sphere_elems','sphyl_elems','box_elems','convex_elems','tapered_capsule_elems')}})
            entry['cloth'].append(row)
        u.log('HEM_CONFIG '+str(path)+' '+str(len(entry['cloth'])))
(out/'config.json').write_text(json.dumps(data,indent=2),encoding='utf8')
