from kit import *
def import_part(folder,key,row,assign,high=False):
    name='SM_A27_'+key
    p=out+'/'+folder+'/'+name
    if E.does_asset_exist(p):return load(p)
    t=u.AssetImportTask();t.automated=True;t.replace_existing=False;t.save=False;t.destination_name=name
    t.destination_path=out+'/'+folder;t.filename=str(base/folder/row['file']);t.factory=u.FbxFactory()
    o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    o.import_mesh=True;o.import_textures=False;o.import_materials=False;o.import_animations=False
    d=o.static_mesh_import_data
    setp(d,combine_meshes=True,convert_scene=True,convert_scene_unit=True,transform_vertex_to_absolute=True,auto_generate_collision=False,generate_lightmap_u_vs=False,import_uniform_scale=1.,remove_degenerates=True,build_nanite=False)
    d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    t.options=o;A.import_asset_tasks([t]);m=load(p)
    slots=list(m.get_editor_property('static_materials'))
    for i,s in enumerate(slots):
        role=str(s.material_slot_name).split('.')[0]
        if role not in row['roles']:raise ValueError((name,role))
        s.material_interface=assign(role);slots[i]=s
    setp(m,static_materials=slots)
    build=S.get_lod_build_settings(m,0)
    setp(build,distance_field_resolution_scale=0.,use_full_precision_u_vs=True,use_high_precision_tangent_basis=True,recompute_normals=False,recompute_tangents=False)
    S.set_lod_build_settings(m,0,build)
    if high and m.get_num_triangles(0)>1600:
        ro=u.StaticMeshReductionOptions();ro.auto_compute_lod_screen_size=False
        ro.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=z) for f,z in [(1.,1.),(.39,.23),(.151,.091),(.058,.042)]]
        S.set_lods(m,ro)
    save(m);return m

def apply(w,lookup):
    data=read(base/'Bound/meshes.json')
    result={}
    for key,info in data.items():
        a=lookup['A24_'+key];c=a.static_mesh_component
        if str(c.get_collision_profile_name())!='NoCollision' or any(read_hulls(c.static_mesh)):raise RuntimeError('Contact drift')
        by_role={'Surface':load(out+'/Materials/MI_A27_Patina_Burnished'),'Imprint':load('/Game/Props/ApartmentR26/Materials/MI_A26_Imprint')}
        m=import_part('Bound',key,info,lambda role:by_role[role],True)
        a.modify();c.modify()
        c.set_static_mesh(m);setp(c,override_materials=[])
        c.set_collision_profile_name('NoCollision')
        result[key]=dict(triangles=[m.get_num_triangles(k) for k in range(4)],roles=get_mats(c),uv=S.get_num_uv_channels(m,0))
    return result
