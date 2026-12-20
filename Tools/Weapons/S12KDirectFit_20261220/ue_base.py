"""Use copied production meshes inside the isolated authoring project. Preserve the native skeleton, animation frame, material indices and attachment paths."""
from pathlib import Path
import os,json,array,re,math
import unreal as u
src=Path(os.environ['LOCK_SRC']);batch=Path(os.environ['LOCK_BATCH']);root=Path(os.environ['LOCK_PROJECT'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Stage').resolve():raise RuntimeError('S12K host required')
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
