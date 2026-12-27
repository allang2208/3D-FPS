"""Bake the actual edited static city, preserving the active dynamic reflection branch."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from level import *
guard(u)
report=read(base/'installed.json')
if sha(host/scene)!=report['sha256']:raise RuntimeError('Reflection requires installed geometry')
w=get_world()
lookup={a.get_actor_label():a for a in actors(w)}
labels=set(read(r.parent/'CyberpunkUrbanLandscape20261025/installed.json')['static_reflection_actors'])
labels.update(read(r.parent/'CyberpunkNearBank20261028/installed.json')['actors'])
labels.update(n for n in lookup if n.startswith(('AP11_Tower_','NBPCG_','SC09_','NB28_','AP22_Bay_','EX25_','UL25_')))
labels.update(['CITY_our_tower','BAY_FarCity','BAY_FarHeadland'])
static=[lookup[n] for n in sorted(labels) if n in lookup and n!='BAY_Water' and 'Traffic' not in n]
if not all(lookup[k] in static for k in report['bay']):raise RuntimeError('Missing R22 reflection actors')
print('AP22 native reflection participants',len(static),flush=True)
cube=u.ApartmentExteriorAuthoringTools.bake_city_reflection(w,static,out+'/Textures/T_AP22_Harbor',u.Vector(1250,25000,-11125),2048)
if not cube:raise RuntimeError('Reflection cube unavailable')
save(cube)
water=lookup['BAY_Water'];component=water.static_mesh_component
old=component.get_material(0)
p=out+'/Materials/MI_AP22_Water'
mi=load(p) if E.does_asset_exist(p) else A.duplicate_asset('MI_AP22_Water',out+'/Materials',old)
L.set_material_instance_texture_parameter_value(mi,'BayReflection',cube)
L.update_material_instance(mi)
if L.get_material_instance_texture_parameter_value(mi,'BayReflection')!=cube:raise RuntimeError('Native BayReflection slot')
save(mi)
water.modify();component.modify();component.set_material(0,mi)
save_level(w)
write(base/'reflection.json',dict(actors=[a.get_actor_label() for a in static],texture=package(cube),original=package(old),material=package(mi),size=2048,sha256=sha(host/scene)))
print('AP22 native reflection saved',package(cube),flush=True)
