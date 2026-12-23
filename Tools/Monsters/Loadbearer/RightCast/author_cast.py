"""Import new animations on the existing rig and two independent weapon meshes."""
import json,unreal as u
def install(root,dst,fbx,take,save,prop,set_props):
    lib=u.EditorAssetLibrary
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    sk=u.load_asset('/Game/Monsters/Loadbearer/SK_Loadbearer')
    master=u.load_asset('/Game/Monsters/Loadbearer/M_Loadbearer')
    sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    packages=[]
    # V20 is still the hardware source. Motion comes from the later releases.
    sockets={'SM_LB_ForgedLink':{'LB_PinA':(0,0,-9.7),'LB_PinB':(0,0,9.7)},
             'SM_LB_ChainHaft':{'LB_Hand':(0,0,0),'LB_GripEye':(0,0,40)}}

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
        haft=key=='SM_LB_ChainHaft'
        ns=prop(mesh,'nanite_settings');ns.enabled=False
        set_props(mesh,static_materials=slots,nanite_settings=ns,support_ray_tracing=False)
        screens=[1.,.17,.06] if haft else [1.,.075,.025]
        fractions=[1.,.48,.21] if haft else [1.,.53,.28]
        lod=u.StaticMeshReductionOptions();lod.auto_compute_lod_screen_size=False
        lod.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=v,screen_size=h)
                                for v,h in zip(fractions,screens)]
        if sm.set_lods(mesh,lod)<3 or not sm.set_lod_screen_sizes(mesh,screens):raise RuntimeError('Moving hardware LODs')
        for name,p in anchors.items():
            skt=mesh.find_socket(name)
            if not skt:
                skt=u.StaticMeshSocket(outer=mesh,name=name)
                skt.set_editor_property('socket_name',u.Name(name))
                mesh.add_socket(skt)
            set_props(skt,relative_location=u.Vector(*p),relative_scale=u.Vector(1.,1.,1.))
        save(mesh)
        packages.append(mesh.get_path_name())
    (root/'Receipts/cast.json').write_text(json.dumps(packages,indent=2))
