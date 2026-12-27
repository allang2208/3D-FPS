from pathlib import Path
import unreal as u, json, hashlib
r=Path(__file__).resolve().parent; project=r.parents[1]
work=project/'Work'/r.name
level='/Game/GameMaps/L_CyberpunkApartment'
def path(x):return x.get_path_name().split('.')[0] if x else None
def loc(x):return list(x.to_tuple())
def tx(t):return [loc(t.translation),loc(t.rotation),loc(t.scale3d)]
def dump(file,o): file.write_text(json.dumps(o,ensure_ascii=False,indent=1),encoding='utf8')
def property_of(x,k):
    try:return x.get_editor_property(k)
    except Exception:return None
w=u.EditorLoadingAndSavingUtils.load_map(level)
if not w or path(w)!=level:raise RuntimeError('Wrong map')
a=u.AssetRegistryHelpers.get_asset_registry()
a.wait_for_completion()
d={'actors':[],'meshes':{},'mats':{},'map':level,'hash':hashlib.sha256((project/'Content/GameMaps/L_CyberpunkApartment.umap').read_bytes()).hexdigest()}
s=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
for act in u.GameplayStatics.get_all_actors_of_class(w,u.Actor):
    name=act.get_actor_label()
    row={'label':name,'class':act.get_class().get_name(),'obj':act.get_name(),'position':loc(act.get_actor_location()),'comps':[]}
    row['other_geometry']=[(x.get_name(),x.get_class().get_name()) for x in act.get_components_by_class(u.PrimitiveComponent) if not isinstance(x,u.StaticMeshComponent)]
    d['actors'].append(row)
    for c in act.get_components_by_class(u.StaticMeshComponent):
        m=c.static_mesh
        if not m:continue
        p=path(m)
        if p not in d['meshes']:
            box=m.get_bounding_box()
            slots=list(m.get_editor_property('static_materials'))
            d['meshes'][p]=dict(lo=loc(box.min),hi=loc(box.max),slots=[str(slot.material_slot_name) for slot in slots],mats=[path(slot.material_interface) for slot in slots],
                lods=s.get_lod_count(m),uv=s.get_num_uv_channels(m,0),verts=s.get_number_verts(m,0),nanite=m.get_editor_property('nanite_settings').get_editor_property('enabled'))
        mats=[]
        for i in range(c.get_num_materials()):
            mat=c.get_material(i)
            key=path(mat);mats.append(key)
            if mat and key not in d['mats']:
                d['mats'][key]={'class':mat.get_class().get_name(),'parent':path(property_of(mat,'parent'))}
        row['comps'].append(dict(id=c.get_name(),mesh=p,t=tx(c.get_world_transform()),profile=str(c.get_collision_profile_name()),mats=mats,hidden=bool(property_of(c,'hidden_in_game')),type=c.get_class().get_name()))
dump(work/'inventory.json',d)
print('AP22 inventory',len(d['actors']),len(d['meshes']),len(d['mats']))
opts=u.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True,include_searchable_names=True,include_soft_management_references=True,include_hard_management_references=True)
q=[level];seen=set();absent=[]
while q:
    p=q.pop()
    if p.lower() in seen:continue
    seen.add(p.lower())
    for dep in a.get_dependencies(p,opts) or []:
        key=str(dep)
        if not key.startswith(('/Game/','/CitySamplePCG/')):continue
        if not a.get_assets_by_package_name(key):absent.append([p,key])
        else:q.append(key)
dump(work/'deps.json',dict(count=len(seen),missing=absent))
print('AP22 dependency count',len(seen),'unresolved',len(absent))
dump(work/'api.json',{k:dir(getattr(u,k,None)) for k in ['StaticMesh','StaticMeshEditorSubsystem','MeshDescription','StaticMeshDescription','GeometryScript_MeshQueries','GeometryScript_MeshUVs','GeometryScript_MeshNormals','GeometryScript_MeshMaterial','GeometryScript_AssetUtils','GeometryScript_List','GeometryScript_MeshSimplify','MaterialEditingLibrary','GeometryScript_MeshModeling','GeometryScript_MeshBasicEdit']})
