"""Use copied production meshes inside the isolated authoring project. Preserve the A762 skeletal mesh, animation frame, material indices and attachment paths."""
from pathlib import Path
import os,json,array,re,math
import unreal as u
src=Path(os.environ['A7_SRC']);batch=Path(os.environ['A7_BATCH']);root=Path(os.environ['A7_PROJECT'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Stage').resolve():raise RuntimeError('A762SeatArt host required')
packages=[]
E=u.EditorAssetLibrary
def persist(o):
    if not E.save_loaded_asset(o,False):raise RuntimeError('Save failed: '+o.get_path_name())
    u.log('A762_SAVED '+o.get_path_name());packages.append(o.get_path_name().split('.')[0]);return o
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





trim_path='/Game/Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat'
work=root/'Work'/'A762TacticalSeat_20261219'
targets=['/Game/'+k[:-7] for k in json.loads((batch/'targets.json').read_text())]
names=['factory','em','angled','canted','vertical','tactical_vertical','prism','light1','light2']
mode=os.environ['A7_MODE']
def mesh(obj,gun=False,raw=False):
    fn=AU.copy_mesh_from_skeletal_mesh if gun else AU.copy_mesh_from_static_mesh
    level=u.GeometryScriptLODType.SOURCE_MODEL if raw else u.GeometryScriptLODType.RENDER_DATA
    dm,status=fn(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=level,lod_index=0))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Read '+obj.get_path_name())
    return dm
def coords(dm):
    return LU.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])
def tris(dm):
    return LU.convert_triangle_list_to_array(Q.get_all_triangle_indices(dm,False)[1])
def dump(i,prior):
    key=names[i];obj=u.load_asset(targets[i]);gun=i<2
    slots=[str(m.material_slot_name) for m in (obj.materials if gun else obj.static_materials)]
    sub=S if gun else SM_SUB
    rec=dict(path=obj.get_path_name(),slots=slots,lods=int(sub.get_lod_count(obj)))
    if i>6:
        rec['sockets']={k:str(obj.find_socket(k).get_editor_property('relative_location')) for k in ('Emitter','AimGuide')}
    if not prior or not gun:
        dm=mesh(obj,gun)
        p=coords(dm);f=tris(dm)
        ids=LU.convert_index_list_to_array(MATS.get_all_triangle_material_i_ds(dm)[1])
        rail=(slots.index('M_A762_Seat') if gun else slots.index('Tactical_Fitted_Bearing') if i>6 else 0) if not prior else -1
        folder=batch/('Inputs' if prior else 'Release')
        with (folder/(key+'.bin')).open('wb') as h:
            array.array('i',[len(p),3*len(f)]).tofile(h)
            array.array('f',(c for v in p for c in (v.x*10.,-v.y*10.,v.z*10.))).tofile(h)
            array.array('i',(c for v in f for c in (v.x,v.y,v.z))).tofile(h)
            array.array('i',ids).tofile(h)
        rec.update(triangles=len(f),seat=rail,seat_faces=sum(int(v==rail) for v in ids))
    u.log('A762_INPUT '+str(rec))
    return rec
def batch_read(prior):
    import gc
    records={}
    for i,k in enumerate(names):
        if mode=='read_lamps' and i<7:continue
        records[k]=dump(i,prior)
        gc.collect()
    (batch/('lights_input.json' if mode=='read_lamps' else 'inputs.json' if prior else 'saved.json')).write_text(json.dumps(records,indent=2))
if mode in ['extract','contact','read_lamps']:batch_read(mode!='contact')
def rig(i):
    tag=names[i]
    sk=u.load_asset(targets[i])
    names0=[str(m.material_slot_name) for m in sk.materials]
    materials=[m.material_interface for m in sk.materials]
    if any(m is None for m in materials):raise RuntimeError('Materials unresolved '+str(materials))
    slot=len(names0)
    names0.append('M_A762_Seat')
    materials.append(u.load_asset(trim_path))
    if not materials[-1]:raise RuntimeError('Missing rail material')
    policy=sk.get_editor_property('lod_settings')
    if E.get_metadata_tag(sk,'TacticalSeat')=='A762_Seat_R1':raise RuntimeError('Rail already installed in this copy.')
    dm=u.DynamicMesh()
    check_ok(AU.copy_mesh_from_skeletal_mesh(sk,dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=0)),'Read equipped A762')
    bones=BW.get_all_bones_info(dm)
    bone_ids={str(b.name):int(b.index) for b in (bones[1] if isinstance(bones,tuple) else bones)}
    bw=u.GeometryScriptBoneWeight();bw.bone_index=bone_ids['WPN_root'];bw.weight=1.0
    UVS.set_num_uv_sets(dm,2)
    triangles=append_bin_to_dm(dm,src/('EMKeeper.bin' if i==1 else 'FactoryTwin.bin'),slot,{'WPN_root':[bw]})
    count=int(S.get_lod_count(sk))
    if count>1:S.remove_lods(sk,list(range(count-1,0,-1)))
    cfg=S.get_lod_build_settings(sk,0)
    for name,val in [('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True),('recompute_normals',False),('recompute_tangents',True)]:
        cfg.set_editor_property(name,val)
    S.set_lod_build_settings(sk,0,cfg)
    o=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=materials,new_material_slot_names=names0,enable_recompute_normals=False,enable_recompute_tangents=True,enable_remove_degenerates=True,use_original_vertex_order=True)
    check_ok(AU.copy_mesh_to_skeletal_mesh(dm,sk,o,u.GeometryScriptMeshWriteLOD(lod_index=0)),'Write A762 rail')
    sk.set_editor_property('lod_settings',policy)
    if not S.regenerate_lod(sk,count,True,False):raise RuntimeError('Failed to rebuild A762 LODs')
    if [str(z.material_slot_name) for z in sk.materials]!=names0:raise RuntimeError('Skeletal material order changed')
    E.set_metadata_tag(sk,'TacticalSeat','A762_Seat_R1')
    persist(sk)
    (batch/(tag+'.json')).write_text(json.dumps(dict(asset=sk.get_path_name(),slots=names0,rail_triangles=triangles,material=slot,lods=S.get_lod_count(sk)),indent=2))

def grip(i):
    tag=names[i]
    sm=u.load_asset(targets[i])
    if E.get_metadata_tag(sm,'TacticalSeat')=='A762_Seat_R1':raise RuntimeError('Already fitted: '+tag)
    dm=mesh(sm)
    p=coords(dm)
    recipe=json.loads((src/(tag+'.json')).read_text())
    if len(p)!=recipe['nv'] or len(tris(dm))!=recipe['count']:raise RuntimeError('Mesh changed '+tag)
    slots0=[str(s.material_slot_name) for s in sm.static_materials]
    mats=[s.material_interface for s in sm.static_materials]
    seat=1 if tag.startswith('light') else 0
    mats[seat]=u.load_asset(trim_path)
    if not all(mats) or not slots0[seat].endswith('Bearing' if seat==1 else 'Interface'):raise RuntimeError('Materials '+tag)
    if tag=='angled':
        adjusted=[u.Vector(v.x,v.y,2.15+(v.z-2.15)*.686) if v.z>2.15 else v for v in p]
        ED.set_all_mesh_vertex_positions(dm,LU.convert_array_to_vector_list(adjusted))
    ED.delete_triangles_from_mesh(dm,LU.convert_array_to_index_list(recipe['deleted']),True)
    UVS.set_num_uv_sets(dm,2)
    nt=append_bin_to_dm(dm,src/(tag+'.bin'),seat)
    cfg=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,new_material_slot_names=slots0,enable_recompute_normals=False,enable_recompute_tangents=True,enable_remove_degenerates=False)
    check_ok(AU.copy_mesh_to_static_mesh(dm,sm,cfg,u.GeometryScriptMeshWriteLOD(lod_index=0)),'Grip '+tag)
    red=u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size=False
    red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=pct,screen_size=size) for pct,size in [(1.,1.),(.48,.35),(.20,.14),(.085,.052)]]
    SM_SUB.set_lods(sm,red)
    for li in range(SM_SUB.get_lod_count(sm)):
        bs=SM_SUB.get_lod_build_settings(sm,li)
        bs.set_editor_property('use_full_precision_u_vs',True)
        bs.set_editor_property('use_high_precision_tangent_basis',True)
        bs.set_editor_property('recompute_normals',False)
        bs.set_editor_property('recompute_tangents',True)
        SM_SUB.set_lod_build_settings(sm,li,bs)
    E.set_metadata_tag(sm,'TacticalSeat','A762_Seat_R1')
    persist(sm)
    (batch/(tag+'.json')).write_text(json.dumps(dict(asset=sm.get_path_name(),slots=slots0,seat_triangles=nt,lods=SM_SUB.get_lod_count(sm)),indent=2))
if mode in ['all','rig','em','factory']:
    for i in [0,1]:
        if mode in ('all','rig',names[i]):rig(i)
if mode in ['all','grips']:
    for i in range(2,7):grip(i)
if mode in ['all','lights']:
    for i in (7,8):grip(i)
