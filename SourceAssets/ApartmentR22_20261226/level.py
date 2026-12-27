from stage import *
import unreal as u
from scope import room
level='/Game/GameMaps/L_CyberpunkApartment'
work=project/'Work'/r.name
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def package(x):return x.get_path_name().split('.')[0] if x else None
def load(p):
    m=u.load_asset(p)
    if not m:raise RuntimeError('Cannot load '+str(p))
    return m
def get_world():
    guard(u)
    world=u.EditorLoadingAndSavingUtils.load_map(level)
    if package(world)!=level:raise RuntimeError('Apartment map required')
    return world
def actors(world):return u.GameplayStatics.get_all_actors_of_class(world,u.Actor)
def save(a):
    if not package(a).startswith(out+'/') or not E.save_loaded_asset(a,False):raise RuntimeError('Save failed '+str(a))
def save_level(world):
    guard(u)
    if package(world)!=level or not u.EditorLoadingAndSavingUtils.save_map(world,level):raise RuntimeError('Apartment save failed')
def tx(c):
    t=c.get_world_transform()
    return [list(x.to_tuple()) for x in (t.translation,t.rotation,t.scale3d)]
def compid(a,c):return a.get_name()+'.'+c.get_name()
def get_mats(c):return [package(c.get_material(i)) for i in range(c.get_num_materials())]
def read_hulls(m):
    b=m.get_editor_property('body_setup')
    if not b:return []
    data=b.get_editor_property('agg_geom')
    return [len(data.get_editor_property(k+'_elems')) for k in ['box','sphere','sphyl','convex']]
def resolve():
    a=u.AssetRegistryHelpers.get_asset_registry()
    a.wait_for_completion()
    opts=u.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True,include_searchable_names=True,include_soft_management_references=True,include_hard_management_references=True)
    q=[level];seen=set();missing=[];origins={}
    while q:
        p=q.pop()
        if p.lower() in seen:continue
        seen.add(p.lower())
        for dep in a.get_dependencies(p,opts) or []:
            key=str(dep)
            if not key.startswith(('/Game/','/CitySamplePCG/')):continue
            if not a.get_assets_by_package_name(key):missing.append([p,key])
            else:
                origins.setdefault(key,p)
                q.append(key)
    return dict(count=len(seen),missing=missing,origins=origins)
