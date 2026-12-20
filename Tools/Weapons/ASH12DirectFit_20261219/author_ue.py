"""Use copied production meshes inside the isolated authoring project. Preserve the RailLock skeletal mesh, animation frame, material indices and attachment paths."""
from pathlib import Path
import os,json,array,re,math
import unreal as u
src=Path(os.environ['LOCK_SRC']);batch=Path(os.environ['LOCK_BATCH']);root=Path(os.environ['LOCK_PROJECT'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Stage').resolve():raise RuntimeError('ASH12Fit host required')
packages=[]
E=u.EditorAssetLibrary
def persist(o):
    if not E.save_loaded_asset(o,False):raise RuntimeError('Save failed: '+o.get_path_name())
    u.log('RailLock_SAVED '+o.get_path_name());packages.append(o.get_path_name().split('.')[0]);return o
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






import gc,hashlib
trim=u.load_asset('/Game/Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat')
if not trim:raise RuntimeError('Missing trim material')

import sys
sys.path.insert(0,os.environ['LOCK_TOOLS'])
mode=os.environ['LOCK_MODE']
donors={'RL':'RL01_R4/Meshes/SM_RL01_QBZ191_argent_1','BL':'BL01_R3/Meshes/SM_BL01_QBZ191_argent_1','FL':'DualFit20261008/A762/SM_flashlight_1'}
def getdonor(tag):
    obj=u.load_asset('/Game/Weapons/TacticalDevices20260913/'+donors[tag])
    if not obj:raise RuntimeError(tag)
    return obj
def read(obj):
    dm,status=AU.copy_mesh_from_static_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=0))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Read '+str(obj))
    return dm
def write(dm,path):
    p=LU.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1]);f=LU.convert_triangle_list_to_array(Q.get_all_triangle_indices(dm,False)[1])
    ids=LU.convert_index_list_to_array(MATS.get_all_triangle_material_i_ds(dm)[1])
    with path.open('wb') as h:
        array.array('i',[len(p),len(f)*3]).tofile(h)
        array.array('f',(c for v in p for c in (v.x*10.,v.y*10.,v.z*10.))).tofile(h)
        array.array('i',(c for v in f for c in (v.x,v.y,v.z))).tofile(h)
        array.array('i',ids).tofile(h)
    return len(f)
def anchors(obj):
    result={}
    for k in ('Emitter','AimGuide'):
        s=obj.find_socket(k);v=s.get_editor_property('relative_location')
        result[k]=[v.x,v.y,v.z]
    return result
def extract(tag):
    obj=getdonor(tag)
    dm=read(obj);nt=write(dm,batch/'Inputs'/(tag+'.bin'))
    return dict(path=obj.get_path_name(),faces=nt,slots=[str(t.material_slot_name) for t in obj.static_materials],sockets=anchors(obj))
if mode=='donors':
    (batch/'donors.json').write_text(json.dumps({k:extract(k) for k in donors},indent=2))

import hashlib,gc
outdir='/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12'
folder=batch/'SavedLOD0';folder.mkdir(exist_ok=True)
def build(key):
    tag=key.split('_')[-1];path=outdir+'/SM_Direct_'+key
    file=src/(key+'.bin')
    under=key.startswith('ASH12_2_2_')
    sig=hashlib.sha256(file.read_bytes()+(b'UnderNativeR3' if under else b'')).hexdigest()
    asset=u.load_asset(path) if E.does_asset_exist(path) else None
    source=getdonor(tag)
    if mode!='contact' and (not asset or E.get_metadata_tag(asset,'DirectCut')!=sig):
        dm=read(source)
        rec=cuts[tag]
        if dm.get_triangle_count()!=rec['total']:raise RuntimeError('Donor changed')
        ED.delete_triangles_from_mesh(dm,LU.convert_array_to_index_list(rec['drop']),True)
        if dm.get_triangle_count()!=rec['retained']:raise RuntimeError('Incomplete removal')
        nt=append_bin_to_dm(dm,file,1)
        if under:
            turn=u.Rotator(pitch=-90.,yaw=0.,roll=0.)
            u.GeometryScript_MeshTransforms.rotate_mesh(dm,turn)
        main=source.get_material(0)
        if not main or not trim:raise RuntimeError('Missing surface')
        if not asset:
            opts=u.GeometryScriptCreateNewStaticMeshAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True,enable_collision=False)
            asset,status=u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm,path,opts)
        else:
            opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=[main,trim],new_material_slot_names=['Body','DirectMount'],enable_recompute_normals=False,enable_recompute_tangents=True)
            _,status=AU.copy_mesh_to_static_mesh(dm,asset,opts,u.GeometryScriptMeshWriteLOD())
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(path+' failed')
        asset.set_material(0,main);asset.set_material(1,trim)
        for label in ('Emitter','AimGuide'):
            socket=asset.find_socket(label)
            if not socket:socket=u.StaticMeshSocket(outer=asset);socket.set_editor_property('socket_name',label);asset.add_socket(socket)
            donor=source.find_socket(label)
            for attr in ['relative_location','relative_rotation','relative_scale']:
                socket.set_editor_property(attr,donor.get_editor_property(attr))
            if under:
                v=donor.get_editor_property('relative_location')
                socket.set_editor_property('relative_location',u.Vector(v.z,v.y,-v.x))
                socket.set_editor_property('relative_rotation',(turn.quaternion()*donor.get_editor_property('relative_rotation').quaternion()).rotator())
        red=u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size=False
        red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=pct,screen_size=size) for pct,size in [(1.,1.),(.47,.27),(.16,.11),(.055,.038)]]
        SM_SUB.set_lods(asset,red)
        cfg=SM_SUB.get_lod_build_settings(asset,0)
        cfg.set_editor_property('use_full_precision_u_vs',True)
        cfg.set_editor_property('use_high_precision_tangent_basis',True)
        cfg.set_editor_property('recompute_normals',False)
        cfg.set_editor_property('recompute_tangents',True)
        SM_SUB.set_lod_build_settings(asset,0,cfg)
        E.set_metadata_tag(asset,'DirectCut',sig)
        persist(asset)
    if not asset:raise RuntimeError('Missing asset '+path)
    if not asset.get_material(1) or not asset.get_material(0):raise RuntimeError('Unbound material '+key)
    nt=write(read(asset),folder/(key+'.bin'))
    return dict(path=path,triangles=nt,lods=SM_SUB.get_lod_count(asset),sockets=anchors(asset),materials=[asset.get_material(i).get_path_name() for i in range(2)],source=sig)
if mode in ('all','one','contact'):
    cuts=json.loads((src/'cut.json').read_text())
    specs=json.loads((batch/'placements.json').read_text())
    record={}
    for key in specs:
        if mode=='one' and not key.startswith('ASH12_2_2_'):continue
        record[key]=build(key);gc.collect()
        (batch/(mode+'_receipt.json')).write_text(json.dumps(record,indent=2))
    u.log('DIRECT_SAVED '+str(len(record)))
grip_keys=['angled','canted','vertical','tactical_vertical','prism']
def grip_base(k):
    path=('/Game/Weapons/TacticalVerticalForegrip20260919/ASH12/SM_TacticalVerticalForegrip' if k=='tactical_vertical'
        else '/Game/Weapons/ASH12/UniversalAttachments20260919/Meshes/SM_ASH12_'+k)
    obj=u.load_asset(path)
    if not obj:raise RuntimeError(path)
    return obj
def extract_grip(k):
    sm=grip_base(k)
    f=write(read(sm),batch/'Inputs'/(k+'.bin'))
    return dict(path=sm.get_path_name(),faces=f,slots=[str(i.material_slot_name) for i in sm.static_materials])
if mode=='grip_sources':
    (batch/'grips_in.json').write_text(json.dumps({k:extract_grip(k) for k in grip_keys},indent=2))

def fit_static(key,info):
    path=outdir+'/SM_ASH12_'+key
    file=src/(key+'.bin')
    sig=hashlib.sha256(file.read_bytes()+json.dumps(info,sort_keys=True).encode()).hexdigest()
    asset=u.load_asset(path) if E.does_asset_exist(path) else None
    if mode=='fixtures' and (not asset or E.get_metadata_tag(asset,'FitV3')!=sig):
        if key.startswith('G'):
            original=grip_base(info['name'])
            dm=read(original)
            pts=LU.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])
            if len(pts)!=info['count'] or dm.get_triangle_count()!=info['faces']:raise RuntimeError('Grip topology changed '+key)
            for index,z in info['z_cm']:
                val=pts[index];pts[index]=u.Vector(val.x,val.y,z)
            ED.set_all_mesh_vertex_positions(dm,LU.convert_array_to_vector_list(pts))
            mats=[s.material_interface for s in original.static_materials]
            count=len(mats)
            mats.append(trim)
        else:
            dm=u.DynamicMesh();UVS.set_num_uv_sets(dm,1)
            count=0;mats=[trim]
        nt=append_bin_to_dm(dm,file,count)
        if not asset:
            opts=u.GeometryScriptCreateNewStaticMeshAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True,enable_collision=False)
            asset,status=u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm,path,opts)
        else:
            opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,new_material_slot_names=['Fit_'+str(j) for j in range(len(mats))],enable_recompute_normals=False,enable_recompute_tangents=True)
            _,status=AU.copy_mesh_to_static_mesh(dm,asset,opts,u.GeometryScriptMeshWriteLOD())
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(path+' failed')
        for j,mat in enumerate(mats):asset.set_material(j,mat)
        red=u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size=False
        red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=pct,screen_size=size) for pct,size in [(1.,1.),(.42,.29),(.15,.12),(.045,.04)]]
        SM_SUB.set_lods(asset,red)
        E.set_metadata_tag(asset,'FitV3',sig)
        persist(asset)
    if not asset or not all(slot.material_interface for slot in asset.static_materials):raise RuntimeError('Unbound asset '+key)
    nt=write(read(asset),folder/(key+'.bin'))
    return dict(path=path,triangles=nt,lods=SM_SUB.get_lod_count(asset),materials=[s.material_interface.get_path_name() for s in asset.static_materials],source=sig)
if mode in ('fixtures','fixtures_read'):
    jobs=json.loads((src/'rails.json').read_text())
    jobs.update(json.loads((src/'grips.json').read_text()))
    rec={}
    for key in jobs:
        rec[key]=fit_static(key,jobs[key])
        gc.collect()
        (batch/'fixtures.json').write_text(json.dumps(rec,indent=2))
    u.log('ASH_FITTINGS_SAVED '+str(len(rec)))
