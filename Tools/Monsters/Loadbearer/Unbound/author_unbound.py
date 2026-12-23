"""Author the V19 pieces on the shared rig, without rewriting the live phase-one packages."""
import json,unreal as u
def install(root,dst,fbx,take,save,prop,set_props,lods):
    lib=u.EditorAssetLibrary
    tools=u.AssetToolsHelpers.get_asset_tools()
    if dst!='/Game/Monsters/Loadbearer/Phase2V19':raise RuntimeError(dst)
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    src='/Game/Monsters/Loadbearer/'
    body=u.load_asset(src+'SK_Loadbearer')
    master=u.load_asset(src+'M_Loadbearer')
    hem=u.load_asset(src+'SweepV5/M_LB_LooseHem')
    if not master or not body or not hem:raise RuntimeError('Need V1 rig and V5 hem material')
    log={'static':{}}
    sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    sockets={'SM_LB_OathStone':{'LB_Release':(0,0,0),'LB_StoneEye':(-69,0,14),'LB_StrikeTip':(-15,-10,201)},
        'SM_LB_FetterLink':{'LB_PinA':(0,0,-9.7),'LB_PinB':(0,0,9.7)},
        'SM_LB_FetterGrip':{'LB_Hand':(0,0,0),'LB_GripEye':(0,0,40)}}
    # V19 supplies the cloth donor and physics profile. Its original
    # hardware was superseded by V20 fittings and the V29 twin-eye stone.
    if not (root/'Export'/'SM_LB_OathStone.fbx').exists():sockets.clear()
    for key,anchors in sockets.items():
        o=u.FbxImportUI()
        o.automated_import_should_detect_type=False
        o.import_mesh=True;o.import_as_skeletal=False;o.create_physics_asset=False
        o.import_animations=False;o.import_textures=False;o.import_materials=False
        o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        set_props(o.static_mesh_import_data,import_mesh_lods=False,combine_meshes=True,auto_generate_collision=False,
            one_convex_hull_per_ucx=True,convert_scene=True,convert_scene_unit=False,import_uniform_scale=1.,
            generate_lightmap_u_vs=False,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        mesh=take(key,o)
        mesh.modify()
        slots=list(prop(mesh,'static_materials'))
        for slot in slots:set_props(slot,material_interface=master)
        stone=key=='SM_LB_OathStone'
        ns=prop(mesh,'nanite_settings');ns.enabled=stone
        if stone:
            set_props(ns,explicit_tangents=True,fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES,
                      fallback_percent_triangles=1.,fallback_relative_error=0.)
            set_props(mesh,static_materials=slots,nanite_settings=ns,support_ray_tracing=False)
            screens=[1.,.23,.08]
            lod=u.StaticMeshReductionOptions()
            lod.auto_compute_lod_screen_size=False
            lod.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=r,screen_size=s)
                for r,s in zip((1.,.48,.21),screens)]
            if sm.set_lods(mesh,lod)<3 or not sm.set_lod_screen_sizes(mesh,screens):raise RuntimeError('Stone fallback LODs')
        else:
            set_props(mesh,static_materials=slots,nanite_settings=ns)
            lod=u.StaticMeshReductionOptions();lod.auto_compute_lod_screen_size=False
            lod.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=v,screen_size=h)
                                    for v,h in [(1.,1.),(.53,.075),(.28,.025)]]
            sm.set_lods(mesh,lod)
        for name,p in anchors.items():
            skt=mesh.find_socket(name)
            if not skt:
                skt=u.StaticMeshSocket(outer=mesh,name=name)
                skt.set_editor_property('socket_name',u.Name(name))
                mesh.add_socket(skt)
            set_props(skt,relative_location=u.Vector(*p),relative_scale=u.Vector(1.,1.,1.))
        if stone and sm.get_convex_collision_count(mesh)<1:
            if not sm.set_convex_decomposition_collisions(mesh,4,16,100000):raise RuntimeError('Rigid collision required')
        save(mesh)
        log['static'][key]=dict(package=mesh.get_path_name(),sockets_cm=anchors,nanite=ns.enabled,
            hulls=sm.get_convex_collision_count(mesh))
    # A dedicated PA is required. Do not remove the original's stele hit volume.
    pa=u.load_asset(dst+'/PA_LB_Unbound') if lib.does_asset_exist(dst+'/PA_LB_Unbound') else tools.duplicate_asset(
        'PA_LB_Unbound',dst,prop(body,'physics_asset'))
    if not pa:raise RuntimeError('PA duplicate')
    def sk_import(key):
        o=fbx();o.skeleton=body.skeleton;o.physics_asset=pa;o.create_physics_asset=False
        return take(key,o)
    sk=sk_import('SK_LB_Unbound')
    if sk.skeleton!=body.skeleton:raise RuntimeError('Need V1-compatible body')
    slots=list(prop(sk,'materials'))
    if len(slots)!=2:raise RuntimeError('Expected preserved body and loose hem')
    for slot in slots:
        set_props(slot,material_interface=hem if 'LooseHem' in str(prop(slot,'imported_material_slot_name')) else master)
    set_props(sk,materials=slots,physics_asset=pa)
    if not u.LoadbearerLord.prepare_loadbearer_physics(sk):raise RuntimeError('New PA rejected')
    save(pa)
    # A transient donor provides the cloth grids. The bound data lives in the saved body.
    donor=sk_import('SK_LB_HemSource')
    lods(sk,False)
    if not u.LoadbearerLord.bind_loadbearer_drape(sk,donor):raise RuntimeError('Body hem transfer')
    save(sk)
    log.update(mesh=sk.get_path_name(),physics=pa.get_path_name(),skeleton=body.skeleton.get_path_name(),
        policy=prop(sk,'lod_settings').get_path_name(),cloth='LB_ThreeHems')
    (root/'Receipts/unbound.json').write_text(json.dumps(log,indent=2))
