"""Use copied production meshes inside the isolated authoring project. Preserve QBZ191 socket/material contracts."""
from pathlib import Path
import os,json,array,re,math
import unreal as u
src=Path(os.environ['QZ_SRC']);batch=Path(os.environ['QZ_BATCH']);root=Path(os.environ['QZ_PROJECT'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Stage').resolve():raise RuntimeError('QBZ191Art host required')
folder='/Game/Weapons/QBZ191/TacticalSeat20261219'
L=u.MaterialEditingLibrary
packages=[]
lampbase='/Game/Weapons/TacticalDevices20260913/DualFit20261008/QBZ191'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
def persist(o):
    if not E.save_loaded_asset(o,False):raise RuntimeError('Save failed: '+o.get_path_name())
    u.log('SAVED_191 '+o.get_path_name());packages.append(o.get_path_name().split('.')[0]);return o
def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def check_ok(result, label):
    pins = [x for x in result if isinstance(x, u.GeometryScriptOutcomePins)] if isinstance(result, tuple) else []
    if pins and pins[0] != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"{label} failed: {pins}")



AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
UVS = u.GeometryScript_UVs
NRM = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials
BW = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)



def append_bin_to_dm(dm, bin_path: Path, slot_idx: int, bone_weights_map=None, per_tri_mat=False, mat_id_remap=None):
    raw = bin_path.read_bytes()
    nl = raw.index(b"\n")
    head = json.loads(raw[:nl].decode("utf-8"))
    nv = int(head["vertices"])
    nt = int(head["triangles"])
    nuv = int(head.get("uv_sets", 1))
    has_per_tri_mat = bool(per_tri_mat or head.get("per_tri_mat", False))
    mv = memoryview(raw)[nl + 1:]
    off = 0

    def take(tp, count):
        nonlocal off
        a = array.array(tp)
        nb = count * a.itemsize
        a.frombytes(mv[off:off + nb])
        off += nb
        return a

    pos = take("f", nv * 3)
    tri = take("i", nt * 3)
    nrm = take("f", nt * 9)
    uvs = [take("f", nt * 6) for _ in range(nuv)]
    mat_ids = take("i", nt) if has_per_tri_mat else None

    # V6 Wedge-Split Vertex Construction:
    # Split vertices cleanly along UV seams & hard bevel creases (unique `(vi, nrm, uv0, uv1)` wedge)
    # while keeping smooth interior vertices welded -> 100% bit-exact split normals, ZERO cross-seam normal clobber!
    wedge_map = {}
    pos_list = []
    used_dir = set()
    tri_list = []
    split_tris = 0
    uv0_arr = uvs[0]
    uv1_arr = uvs[1] if nuv > 1 else None
    for ti in range(nt):
        oa, ob, oc = tri[ti * 3], tri[ti * 3 + 1], tri[ti * 3 + 2]
        if oa == ob or ob == oc or oc == oa:
            continue
        b9 = ti * 9
        b6 = ti * 6
        w_tri = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9 + ci * 3], nrm[b9 + ci * 3 + 1], nrm[b9 + ci * 3 + 2]
            u0, v0 = uv0_arr[b6 + ci * 2], uv0_arr[b6 + ci * 2 + 1]
            if uv1_arr is not None:
                u1, v1 = uv1_arr[b6 + ci * 2], uv1_arr[b6 + ci * 2 + 1]
                key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5), round(u1, 5), round(v1, 5))
            else:
                key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list)
                wedge_map[key] = wi
                pos_list.append((pos[vi * 3], pos[vi * 3 + 1], pos[vi * 3 + 2]))
            w_tri.append(wi)
        a, b, c = w_tri[0], w_tri[1], w_tri[2]
        if a == b or b == c or c == a:
            continue
        if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
            split_tris += 1
        used_dir.add((a, b)); used_dir.add((b, c)); used_dir.add((c, a))
        tri_list.append((a, b, c, ti))
    u.log(f"WEDGE_SPLIT_LOAD: {bin_path.name} src_verts={nv} -> wedges={len(pos_list)} tris={len(tri_list)} manifold_splits={split_tris}")

    verts_in = LU.convert_array_to_vector_list([u.Vector(p[0], p[1], p[2]) for p in pos_list])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)

    bname = head.get("bone")
    if bname and bone_weights_map is not None:
        bw_list = bone_weights_map[bname]
        for vid in v_ids:
            BW.set_vertex_bone_weights(dm, vid, bw_list)

    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for (a, b, c, _) in tri_list
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    if len(t_ids) != len(tri_list) or any(t < 0 for t in t_ids):
        raise RuntimeError(f"Append triangles failed on {bin_path.name}")

    for tid, (_, _, _, orig_i) in zip(t_ids, tri_list):
        if mat_ids is not None:
            raw_mid = int(mat_ids[orig_i])
            mid = int(mat_id_remap[raw_mid]) if mat_id_remap is not None else raw_mid
        else:
            mid = int(slot_idx)
        MATS.set_triangle_material_id(dm, tid, mid, True)
        b9 = orig_i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = orig_i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6], ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)
    return len(tri_list)




def get_or_create_mat(dest_dir: str, name: str) -> u.Material:
    pkg = f"{dest_dir}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed to create material {pkg}")
    return mat



def tex(path,name,kind):
    item=u.AssetImportTask();item.filename=str(path);item.destination_name=name;item.destination_path=folder+'/Textures'
    item.automated=True;item.replace_existing=True;item.replace_existing_settings=True;item.save=False
    A.import_asset_tasks([item])
    t=u.load_asset(folder+'/Textures/'+name)
    if not t:raise RuntimeError('Texture import failed: '+name)
    t.set_editor_property('srgb',kind in ('BC','Light'))
    t.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,{'N_DX':'TC_NORMALMAP','ORM':'TC_MASKS','BC':'TC_BC7'}.get(kind,'TC_DEFAULT')))
    t.set_editor_property('lod_group',getattr(u.TextureGroup,{'N_DX':'TEXTUREGROUP_WEAPON_NORMAL_MAP','ORM':'TEXTUREGROUP_WEAPON_SPECULAR'}.get(kind,'TEXTUREGROUP_WEAPON')))
    t.set_editor_property('virtual_texture_streaming',False)
    t.set_editor_property('never_stream',False)
    t.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    if kind=='N_DX':t.set_editor_property('flip_green_channel',False)
    if kind=='Light':t.set_editor_property('max_texture_size',512)
    persist(t)
    return t
def node(m,kind,x,y):return L.create_material_expression(m,getattr(u,'MaterialExpression'+kind),x,y)
def sample(m,t,sampler,x,y):
    n=node(m,'TextureSample',x,y);n.set_editor_property('texture',t)
    n.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
    return n
def plug(n,k,pin=''):
    if not L.connect_material_property(n,pin,getattr(u.MaterialProperty,'MP_'+k)):raise RuntimeError('Material output '+k)
def material(name):
    m=get_or_create_mat(folder+'/Materials','M_Q191_'+name)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_skeletal_mesh',True)
    return m
def done(m):
    L.layout_material_expressions(m)
    L.recompile_material(m)
    return persist(m)

def surface():
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.Texture 0')
    maps={}
    for k in ('BC','ORM','N_DX'):
        label='T_Q191_Seat_'+k
        maps[k]=tex(src/'Textures'/(label+'.png'),label,k)
    m=material('Seat')
    plug(sample(m,maps['BC'],'COLOR',-671,-339),'BASE_COLOR')
    o=sample(m,maps['ORM'],'MASKS',-662,-47)
    for ch,k in [('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')]:plug(o,k,ch)
    plug(sample(m,maps['N_DX'],'NORMAL',-675,243),'NORMAL')
    done(m)
    (batch/'surface.json').write_text(json.dumps(packages,indent=2))
def rig(tag):
    a=tag=='argent'
    base='/Game/Weapons/QBZ191/'+('Argent20261217' if a else 'Obsidian20261216')
    name='Argent' if a else 'Obsidian'
    sk=u.load_asset(base+'/SK_QBZ191_'+name+'_Manny')
    names=[str(m.material_slot_name) for m in sk.materials]
    materials=[m.material_interface for m in sk.materials]
    if any(m is None for m in materials):raise RuntimeError('Materials unresolved '+str(materials))
    slot=len(names)
    if a and 'M_Argent_Scales' not in names:raise RuntimeError('Missing animated material')
    names.append('M_Q191_Seat')
    materials.append(u.load_asset(folder+'/Materials/M_Q191_Seat'))
    if not materials[-1]:raise RuntimeError('Missing rail material')
    policy=sk.get_editor_property('lod_settings') or u.load_asset(base+'/DA_QBZ191_'+name+'_LODSettings')
    if E.get_metadata_tag(sk,'TacticalSeat')=='QBZ191_Seat_R1':raise RuntimeError('Rail already installed in this copy.')
    dm=u.DynamicMesh()
    check_ok(AU.copy_mesh_from_skeletal_mesh(sk,dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=0)),'Read equipped QBZ191')
    bones=BW.get_all_bones_info(dm)
    bone_ids={str(b.name):int(b.index) for b in (bones[1] if isinstance(bones,tuple) else bones)}
    bw=u.GeometryScriptBoneWeight();bw.bone_index=bone_ids['WPN_root'];bw.weight=1.0
    UVS.set_num_uv_sets(dm,2)
    triangles=append_bin_to_dm(dm,src/('ArgentBridge.bin' if a else 'ObsidianTwin.bin'),slot,{'WPN_root':[bw]})
    count=int(S.get_lod_count(sk))
    if count>1:S.remove_lods(sk,list(range(count-1,0,-1)))
    cfg=S.get_lod_build_settings(sk,0)
    for name,val in [('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True),('recompute_normals',False),('recompute_tangents',True)]:
        cfg.set_editor_property(name,val)
    S.set_lod_build_settings(sk,0,cfg)
    o=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=materials,new_material_slot_names=names,enable_recompute_normals=False,enable_recompute_tangents=True,enable_remove_degenerates=True,use_original_vertex_order=True)
    check_ok(AU.copy_mesh_to_skeletal_mesh(dm,sk,o,u.GeometryScriptMeshWriteLOD(lod_index=0)),'Write QBZ191 rail')
    sk.set_editor_property('lod_settings',policy)
    if not S.regenerate_lod(sk,count,True,False):raise RuntimeError('Failed to rebuild QBZ191 LODs')
    E.set_metadata_tag(sk,'TacticalSeat','QBZ191_Seat_R1')
    persist(sk)
    (batch/(tag+'.json')).write_text(json.dumps(dict(asset=sk.get_path_name(),slots=names,rail_triangles=triangles,material=slot,lods=S.get_lod_count(sk)),indent=2))
def lights():
    folder=root/'SourceAssets'/'DualTactical20261008'/'FitReview'
    old=json.loads((folder/'Repaired'/'manifest.json').read_text())
    records=json.loads((folder/'import-receipt.json').read_text())['saved']
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    results=[]
    for side in [1,2]:
        key='QBZ191-flashlight-'+str(side)
        name='SM_flashlight_'+str(side)
        path=lampbase+'/'+name
        prev=u.load_asset(path)
        if not prev:raise RuntimeError(path)
        prev.modify();prev.get_editor_property('asset_import_data').set_editor_property('remove_degenerates',False)
        prev.set_editor_property('static_materials',[])
        opt=u.FbxImportUI();opt.automated_import_should_detect_type=False;opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_mesh=True;opt.import_materials=False;opt.import_textures=False;opt.import_as_skeletal=False;opt.import_animations=False;opt.override_full_name=True
        opt.reset_to_fbx_on_material_conflict=True
        d=opt.static_mesh_import_data;d.combine_meshes=True;d.auto_generate_collision=False;d.generate_lightmap_u_vs=False;d.remove_degenerates=False;d.build_nanite=False
        d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        task=u.AssetImportTask();task.filename=str(src/(name+'.fbx'));task.destination_path=lampbase;task.destination_name=name
        task.automated=True;task.save=False;task.replace_existing=True;task.replace_existing_settings=True;task.options=opt;task.factory=u.FbxFactory()
        A.import_asset_tasks([task])
        if not task.imported_object_paths:raise RuntimeError('No imported mesh for '+key)
        sm=u.load_asset(path);slots=list(sm.static_materials)
        if len(slots)!=2:raise RuntimeError('Unexpected flashlight slots '+str([str(s.material_slot_name) for s in slots]))
        for i,s in enumerate(slots):
            idx=0 if 'Body' in str(s.material_slot_name) or str(s.material_slot_name)=='M_Tactical_flashlight' else 1
            rec=records[key]['materials'][idx]
            mat=u.load_asset(rec['path'])
            if not mat:raise RuntimeError('Missing '+rec['path'])
            s.material_slot_name=rec['slot'];s.material_interface=mat
            slots[i]=s
        sm.set_editor_property('static_materials',slots)
        for label,p in old[key]['sockets'].items():
            socket=sm.find_socket(label)
            if not socket:socket=u.StaticMeshSocket(outer=sm);socket.set_editor_property("socket_name",label);sm.add_socket(socket)
            socket.set_editor_property("relative_location",u.Vector(*p))
        E.set_metadata_tag(sm,'TacticalMount','QBZ191 Contact R1 | flat key clamp, emitter and guide kept')
        persist(sm)
        results.append(dict(asset=sm.get_path_name(),sockets=old[key]['sockets'],materials=[str(x.material_slot_name) for x in sm.static_materials]))
    (batch/'lights.json').write_text(json.dumps(results,indent=2))

mode=os.environ['QZ_MODE']
if mode=='all':surface()
if mode in ('all','light'):lights()
for body in ['carbon','argent']:
    if mode in ('all','rig',body):rig(body)


# Requested motion/clearance work reads the saved LOD0s, without starting a game instance.
if mode=='contact':
    work=root/'Work'/'QBZ191TacticalSeat_20261219'
    import collections
    records={}
    for i,key in enumerate(['carbon','argent','lamp1','lamp2']):
        isgun=i<2
        path=json.loads((batch/(key+'.json')).read_text())['asset'] if isgun else lampbase+'/SM_flashlight_'+key[-1]
        obj=u.load_asset(path)
        names=[str(m.material_slot_name) for m in obj.materials] if isgun else []
        fn=AU.copy_mesh_from_skeletal_mesh if isgun else AU.copy_mesh_from_static_mesh
        dm,status=fn(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=0))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Cannot read '+path)
        _,p,_=Q.get_all_vertex_positions(dm,False);_,f,_=Q.get_all_triangle_indices(dm,False)
        _,ids,_=MATS.get_all_triangle_material_i_ds(dm)
        p=LU.convert_vector_list_to_array(p);f=LU.convert_triangle_list_to_array(f);ids=LU.convert_index_list_to_array(ids)
        rail=-1 if not isgun else names.index('M_Q191_Seat')
        plates=names.index('M_Argent_Scales') if key=='argent' else -2
        tri=[];lanes=[]
        for j,idx in enumerate(ids):
            if isgun and idx!=rail and idx!=plates:continue
            a=f[j];lane=-1
            if idx==plates:
                c1,c2,c3,ok=Q.get_triangle_u_vs(dm,1,j)
                if not ok:raise RuntimeError('Missing motion UV on '+key)
                codes=[int(c.x*16) for c in (c1,c2,c3)]
                if len(set(codes))!=1:raise RuntimeError('Ambiguous plate labels')
                lane=codes[0]
            tri.extend((a.x,a.y,a.z));lanes.append(lane)
        with (work/('saved_'+key+'.bin')).open('wb') as outfile:
            array.array('i',[len(p),len(tri)]).tofile(outfile)
            array.array('f',(x for v in p for x in (v.x,v.y,v.z))).tofile(outfile)
            array.array('i',tri).tofile(outfile)
            array.array('i',lanes).tofile(outfile)
        records[key]=dict(path=path,faces_by_cell=collections.Counter(lanes))
        u.log('CONTACT_INPUT '+str(records[key]))
        # Release large Python wrappers while the script plugin and UObject system are still live.
        del p,f,ids,tri,lanes,dm,obj
        import gc
        gc.collect()
    (batch/'saved_inputs.json').write_text(json.dumps(records,indent=2))
