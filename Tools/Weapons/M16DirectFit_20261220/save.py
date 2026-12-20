exec(compile((home/'tangents.py').read_text(),str(home/'tangents.py'),'exec'))
base='/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/'
rec=json.loads((batch/'records.json').read_text())
ledger=batch/'Release'
def floats(p):
    a=array.array('f');a.frombytes(p.read_bytes());return a
def update(dm,xyz):
    p=[u.Vector(x,y,z) for x,y,z in zip(xyz[0::3],xyz[1::3],xyz[2::3])]
    ED.set_all_mesh_vertex_positions(dm,LU.convert_array_to_vector_list(p))
def persist_one(key,part):
    k,kind=key.split('_',1)
    isdev=kind in ('RL','BL','FL')
    donor=kind+k if isdev else kind
    path=base+'SM_M16_R3_'+key
    note=ledger/(key+'.json')
    source=mesh(donor)
    files=[src/(key+'.'+ext) for ext in ['drop','bin','shift' if isdev else 'xyz']]
    sig=hashlib.sha256(b''.join(q.read_bytes() for q in files)).hexdigest()
    if note.is_file() and json.loads(note.read_text())['signature']==sig and E.does_asset_exist(path):return
    dm=read(source)
    if dm.get_triangle_count()!=part['total']:raise RuntimeError('Donor revision '+key)
    u.log('M16_FORM '+key)
    xyz=floats(files[-1]);old_n=norms(dm);old_t=frame(dm)
    if isdev:
        ED.set_all_mesh_vertex_positions(dm,LU.convert_array_to_vector_list([u.Vector(v.x+xyz[0],v.y+xyz[1],v.z+xyz[2]) for v in LU.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])]))
    else:
        update(dm,xyz)
        NRM.recompute_normals(dm,u.GeometryScriptCalculateNormalsOptions())
    drop=array.array('i');drop.frombytes(files[0].read_bytes())
    ED.delete_triangles_from_mesh(dm,LU.convert_array_to_index_list(drop.tolist()),True)
    if dm.get_triangle_count()!=part['total']-part['removed']:raise RuntimeError('Unexpected retained count')
    mats=[s.material_interface for s in source.static_materials]
    sl=[str(s.material_slot_name) for s in source.static_materials]
    nt=append_bin_to_dm(dm,files[1],len(mats))
    mats.append(trim);sl.append('DirectMount')
    fallback=finish_frame(dm,old_n,old_t)
    if not E.does_asset_exist(path):
        opts=u.GeometryScriptCreateNewStaticMeshAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=False,enable_collision=False)
        o,res=u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm,path,opts)
    else:
        o=u.load_asset(path)
        opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,new_material_slot_names=sl,enable_recompute_normals=False,enable_recompute_tangents=False)
        _,res=AU.copy_mesh_to_static_mesh(dm,o,opts,u.GeometryScriptMeshWriteLOD())
    if res!=u.GeometryScriptOutcomePins.SUCCESS or not o:raise RuntimeError(key)
    o.set_editor_property('static_materials',[u.StaticMaterial(material_interface=x,material_slot_name=sl[i]) for i,x in enumerate(mats)])
    sockets={}
    if isdev:
        for name in ('Emitter','AimGuide'):
            orig=source.find_socket(name)
            if not orig:raise RuntimeError('Missing optical guide '+donor+' '+name)
            s=o.find_socket(name)
            if not s:s=u.StaticMeshSocket(outer=o);s.set_editor_property('socket_name',name);o.add_socket(s)
            for attr in ('relative_scale','relative_rotation'):s.set_editor_property(attr,orig.get_editor_property(attr))
            v=orig.get_editor_property('relative_location')
            sockets[name]=[v.x+xyz[0],v.y+xyz[1],v.z+xyz[2]]
            s.set_editor_property('relative_location',u.Vector(*sockets[name]))
    cfg=SM_SUB.get_lod_build_settings(o,0)
    for prop,val in [('generate_lightmap_u_vs',False),('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True),('recompute_normals',False),('recompute_tangents',False),('remove_degenerates',True)]:cfg.set_editor_property(prop,val)
    SM_SUB.set_lod_build_settings(o,0,cfg)
    red=u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size=False
    ratios=[(1.,1.),(.45,.30),(.14,.115),(.047,.042)] if kind!='angled' else [(1.,1.),(.36,.31),(.11,.12),(.032,.045)]
    red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=p,screen_size=r) for p,r in ratios]
    SM_SUB.set_lods(o,red)
    E.set_metadata_tag(o,'M16DirectR3',sig);persist(o)
    item=dict(package=path,donor=jobs[donor],source_triangles=part['total'],removed=part['removed'],new_triangles=nt,lods=SM_SUB.get_lod_count(o),materials=[s.material_interface.get_path_name() for s in o.static_materials],sockets=sockets,signature=sig,fallback=fallback)
    note.write_text(json.dumps(item,indent=2))
    u.log('M16_SAVED '+key)
if mode in ('devices','grips','repair'):
    table=json.loads((src/'parts.json').read_text())
    for key,part in table.items():
        if mode=='devices' and key[2:] not in ('RL','BL','FL'):continue
        if mode=='grips' and key[2:] in ('RL','BL','FL'):continue
        persist_one(key,part);gc.collect()
else:
    exec(compile((home/'bodies.py').read_text(),str(home/'bodies.py'),'exec'))
