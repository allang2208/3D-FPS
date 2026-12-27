"""Scoped static mesh importer. Preserve actor transforms and all shared material packages."""
from kit import *
def ingest(folder,src,name,materials,traffic=False,lods=()):
    p=out+'/'+folder+'/'+name
    if E.does_asset_exist(p):return load(p)
    t=u.AssetImportTask()
    setp(t,automated=True,replace_existing=False,save=False,destination_name=name,destination_path=out+'/'+folder,filename=str(src),factory=u.FbxFactory())
    o=u.FbxImportUI()
    setp(o,automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_textures=False,import_materials=False,import_animations=False)
    d=o.static_mesh_import_data
    setp(d,combine_meshes=True,convert_scene=True,convert_scene_unit=True,transform_vertex_to_absolute=True,auto_generate_collision=False,generate_lightmap_u_vs=False,import_uniform_scale=1.,remove_degenerates=True,build_nanite=False)
    d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    t.options=o;A.import_asset_tasks([t]);m=load(p)
    slots=list(prop(m,'static_materials'))
    for j,slot in enumerate(slots):
        key=str(slot.material_slot_name).split('.')[0]
        if key not in materials:raise ValueError((key,name))
        slot.material_interface=materials[key];slots[j]=slot
    setp(m,static_materials=slots)
    build=S.get_lod_build_settings(m,0)
    setp(build,distance_field_resolution_scale=0.,use_full_precision_u_vs=traffic,recompute_normals=False,recompute_tangents=False,generate_lightmap_u_vs=False)
    S.set_lod_build_settings(m,0,build)
    if traffic:
        setp(m,positive_bounds_extension=u.Vector(15000,15000,1500),negative_bounds_extension=u.Vector(15000,15000,1500))
    if lods:
        ro=u.StaticMeshReductionOptions();ro.auto_compute_lod_screen_size=False
        ro.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=z)for f,z in lods]
        S.set_lods(m,ro)
    save(m)
    return m
def swap(a,m):
    c=a.static_mesh_component
    if str(c.get_collision_profile_name())!='NoCollision' or c.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION:raise RuntimeError('Unexpected collision '+a.get_actor_label())
    a.modify();c.modify();c.set_static_mesh(m);setp(c,override_materials=[])
    c.set_collision_profile_name('NoCollision')
def convoy(lookup):
    rows=read(base/'Convoy/assembly.json')['meshes']
    catalog=read(r.parent/'CyberpunkTrafficUpgrade20261026/assets_saved.json')['materials']
    report={}
    for row in rows:
        key='AP16_Traffic_'+row['kind']
        a=lookup[key];c=a.static_mesh_component
        old_mesh=c.static_mesh
        role={k:load(catalog[k].split('.')[0])for k in row['materials']}
        m=ingest('Traffic',base/'Convoy/Meshes'/(row['name']+'.fbx'),row['name'],role,True)
        if S.get_num_uv_channels(m,0)!=2 or not prop(S.get_lod_build_settings(m,0),'use_full_precision_u_vs'):raise RuntimeError('Traffic phase channel')
        swap(a,m)
        report[key]=[old_mesh.get_num_triangles(0),m.get_num_triangles(0),len(prop(old_mesh,'static_materials')),len(prop(m,'static_materials'))]
    return report
def decoration(key,m,loc,limit):
    aa=u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    a=aa.spawn_actor_from_class(u.StaticMeshActor,u.Vector(*loc));a.set_actor_label('A28_'+key)
    a.set_folder_path('Apartment/R28/Street')
    a.modify();a.set_actor_enable_collision(False)
    c=a.static_mesh_component;c.modify();c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(m);c.set_collision_profile_name('NoCollision')
    setp(c,cast_shadow=False,affect_distance_field_lighting=False,affect_dynamic_indirect_lighting=False,visible_in_ray_tracing=False,receives_decals=False,ld_max_draw_distance=float(limit))
    c.set_mobility(u.ComponentMobility.STATIC)
    return a
