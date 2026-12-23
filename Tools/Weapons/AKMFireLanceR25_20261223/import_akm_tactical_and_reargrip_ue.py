"""AKM 3-Body Direct R3 Tactical + Re-Raked Rear Grips + Right-Hand Ergonomic Pose Unified UE 5.8 Importer (2026-12-23).

1. Re-imports Fire Lance V4 Exterior & OpticClear with permanent CNC Forward Lower 5-Slot Tactical Rail
   (2 slots M_FL_R25_EmberBody + M_FL_R25_CNCHardware, 4 Non-Nanite LODs, 0 collisions, +RR_VisualTacticalRail socket).
2. Authors ALL 9 Direct R3 One-Piece Integrated Tactical StaticMeshes via GeometryScript
   (4 Non-Nanite LODs, 0 collisions, preserving native Emitter & AimGuide sockets & 4K PBR materials):
   - SM_Direct_AKM_0_1_{RL,BL,FL} (Factory AKM CNC Figure-8 Barrel+Gas Clamp + 5-slot rail + RL/BL/FL)
   - SM_Direct_AKM_1_1_{RL,BL}    (Fire Lance V4 Forward Lower Rail Direct R3; FL reuses SM_FL01_Direct_Std)
   - SM_Direct_AKM_2_{1,2}_{RL,BL}(Black Falcon R6.2 Lower + Right Rails Direct R3; FL reuses SM_FL01_Direct_Std)
3. Re-imports receiver-locked re-raked 3-LOD SM_AKM_StableAntiSlipRearGrip & SM_PhantomRearGrip
   (preserving existing UE materials, 0 collisions, Non-Nanite 3 LODs).
4. Applies exact idempotent R2_SnugNatural right-hand 2-bone IK + twist + finger fit across ALL 34 live
   /Game/Weapons/AKM_MW19_R1/AKM/ AnimSequences (preserving original tracks backup on F:, never touching A762,
   left arm, weapon bones, or sound notifies!).
"""
import array, hashlib, json, math
from pathlib import Path
import unreal as u

V4_FBX   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\FBX")
R3_SRC   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMTacticalDirectR3_20261223\DirectR3")
GRIP_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMTacticalDirectR3_20261223\RearGrips")
ANIM_BAK = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMTacticalDirectR3_20261223\AnimBackup_PreGripFix")
ANIM_BAK.mkdir(parents=True, exist_ok=True)
R3_CUTS  = Path(r"F:\FPSGAMEData\ArtProduction\RailLock_20261219\Direct_R3\Source\cut.json")
FIX_JSON = Path(r"D:\FPS3D\FPSGAME\Work\AKM_TacticalAndGripFix_20261223\RearGripFit\akm_hand_pose_fix.json")
OUT_REC  = Path(r"D:\FPS3D\FPSGAME\Work\AKM_TacticalAndGripFix_20261223\akm_ue_import_receipt.json")

SEAT_MAT = "/Game/Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat"
R3_OUT   = "/Game/Weapons/TacticalDevices20260913/DirectFit20261219"
BC_PATH  = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"

A  = u.AssetToolsHelpers.get_asset_tools()
E  = u.EditorAssetLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
AU   = u.GeometryScript_AssetUtils
LU   = u.GeometryScript_List
ED   = u.GeometryScript_MeshEdits
UVS  = u.GeometryScript_UVs
NRM  = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

saved = []


def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    pkg = asset.get_path_name().split(".")[0]
    saved.append(pkg)
    u.log("AKM_R3_SAVED " + pkg)
    return asset


def import_static_mesh(fn: Path, dst_path: str, dst_name: str, convert_scene_unit=True):
    task = u.AssetImportTask()
    task.filename = str(fn)
    task.destination_path = dst_path
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = False
    d.generate_lightmap_u_vs = False
    d.build_nanite = False
    d.set_editor_property("convert_scene_unit", convert_scene_unit)
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opt
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])
    obj = u.load_asset(dst_path + "/" + dst_name)
    if not obj:
        raise RuntimeError(f"StaticMesh import failed: {dst_path}/{dst_name}")
    return obj


def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def append_bin_to_dm(dm, bin_path: Path, slot_idx: int):
    raw = bin_path.read_bytes()
    nl = raw.index(b"\n")
    head = json.loads(raw[:nl].decode("utf-8"))
    nv = int(head["vertices"])
    nt = int(head["triangles"])
    nuv = int(head.get("uv_sets", 1))
    mv = memoryview(raw)[nl + 1:]
    off = 0

    def take(tp, count):
        nonlocal off
        arr = array.array(tp)
        nb = count * arr.itemsize
        arr.frombytes(mv[off:off + nb])
        off += nb
        return arr

    pos = take("f", nv * 3)
    tri = take("i", nt * 3)
    nrm = take("f", nt * 9)
    uvs = [take("f", nt * 6) for _ in range(nuv)]

    wedge_map, pos_list, used_dir, tri_list = {}, [], set(), []
    uv0_arr = uvs[0]
    for ti in range(nt):
        oa, ob, oc = tri[ti * 3], tri[ti * 3 + 1], tri[ti * 3 + 2]
        if oa == ob or ob == oc or oc == oa:
            continue
        b9 = ti * 9; b6 = ti * 6
        w_tri = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9 + ci * 3], nrm[b9 + ci * 3 + 1], nrm[b9 + ci * 3 + 2]
            u0, v0 = uv0_arr[b6 + ci * 2], uv0_arr[b6 + ci * 2 + 1]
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
        used_dir.add((a, b)); used_dir.add((b, c)); used_dir.add((c, a))
        tri_list.append((a, b, c, ti))

    verts_in = LU.convert_array_to_vector_list([u.Vector(p[0], p[1], p[2]) for p in pos_list])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)
    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for (a, b, c, _) in tri_list
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    if len(t_ids) != len(tri_list) or any(t < 0 for t in t_ids):
        raise RuntimeError(f"Append triangles failed on {bin_path.name}")

    for tid, (_, _, _, orig_i) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, int(slot_idx), True)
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


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def unit_vec(v: u.Vector) -> u.Vector:
    l = v.length()
    return u.Vector(v.x / l, v.y / l, v.z / l) if l > 1e-8 else u.Vector(1.0, 0.0, 0.0)


def quat_from_axis_deg(axis: u.Vector, deg: float) -> u.Quat:
    rad = math.radians(deg)
    ha = 0.5 * rad
    s = math.sin(ha)
    ax = unit_vec(axis)
    return u.Quat(ax.x * s, ax.y * s, ax.z * s, math.cos(ha)).get_normalized()


def quat_between(a: u.Vector, b: u.Vector) -> u.Quat:
    ua, ub = unit_vec(a), unit_vec(b)
    d = max(-1.0, min(1.0, ua.dot(ub)))
    if d > 0.999999:
        return u.Quat(0.0, 0.0, 0.0, 1.0)
    if d < -0.999999:
        perp = ua.cross(u.Vector(1.0, 0.0, 0.0))
        if perp.length() < 1e-4:
            perp = ua.cross(u.Vector(0.0, 1.0, 0.0))
        return quat_from_axis_deg(perp, 180.0)
    c = ua.cross(ub)
    q = u.Quat(c.x, c.y, c.z, 1.0 + d)
    return q.get_normalized()


def solve_2bone_ik_ue(A: u.Vector, T_pos: u.Vector, pole_E: u.Vector, L1: float, L2: float):
    """Exact analytic 2-bone IK preserving original elbow bend plane & segment lengths L1, L2."""
    AT = T_pos - A
    d = AT.length()
    max_d = (L1 + L2) * 0.996
    min_d = abs(L1 - L2) + 0.05
    d_clamped = max(min_d, min(max_d, d))
    dir_at = unit_vec(AT)
    T_eff = A + dir_at * d_clamped

    # Pole vector orthogonal to AT
    ep = pole_E - A
    ep_perp = ep - dir_at * ep.dot(dir_at)
    if ep_perp.length() < 1e-5:
        ep_perp = dir_at.cross(u.Vector(0.0, 0.0, 1.0))
    pole_dir = unit_vec(ep_perp)

    cos_a = max(-1.0, min(1.0, (L1 * L1 + d_clamped * d_clamped - L2 * L2) / (2.0 * L1 * d_clamped)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    E_new = A + dir_at * (L1 * cos_a) + pole_dir * (L1 * sin_a)
    return E_new, T_eff


def patch_akm_right_hand_anims(fix_cfg: dict):
    """Apply exact idempotent R2_SnugNatural right-hand ergonomic grip fit across ALL 34 AKM AnimSequences."""
    sk = u.load_asset("/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative")
    bc = u.load_asset(BC_PATH)
    assert sk and bc

    # Probe hierarchy + ref pose via temporary SkeletalMeshActor
    sub_act = u.get_editor_subsystem(u.EditorActorSubsystem)
    act = sub_act.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0))
    mc = act.skeletal_mesh_component
    mc.set_skeletal_mesh_asset(sk)
    n_bones = mc.get_num_bones()
    names = [str(mc.get_bone_name(i)) for i in range(n_bones)]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[str(mc.get_parent_bone(n))] if str(mc.get_parent_bone(n)) in idx else -1 for n in names]

    # Ref pose component space + twist linear stations
    ref_cs = [mc.get_socket_transform(n, u.RelativeTransformSpace.RTS_COMPONENT) for n in names]
    ref_local = [ref_cs[i] if parents[i] < 0 else ref_cs[i].relative_to(ref_cs[parents[i]]) for i in range(n_bones)]
    act.destroy_actor()

    # Verify UE Transform multiply order: Child_Local * Parent_CS == Child_CS!
    bi_hr = idx["hand_r"]
    bi_la = idx["lowerarm_r"]
    bi_ua = idx["upperarm_r"]
    bi_u1, bi_u2 = idx["upperarm_twist_01_r"], idx["upperarm_twist_02_r"]
    bi_l1, bi_l2 = idx["lowerarm_twist_01_r"], idx["lowerarm_twist_02_r"]
    bi_wpn = idx["WPN_root"]

    chk = ref_local[bi_hr] * ref_cs[parents[bi_hr]]
    assert (chk.translation - ref_cs[bi_hr].translation).length() < 1e-3, "UE Transform multiply order mismatch!"

    hr_shift = u.Vector(*fix_cfg["hr_shift_wpn_cm"])
    finger_eul = fix_cfg["finger_euler_deg"]  # bn -> [rx, ry, rz]

    # Modified bone set (ONLY right arm + right fingers!)
    mod_bones = [
        "upperarm_r", "upperarm_twist_01_r", "upperarm_twist_02_r",
        "lowerarm_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r",
        "hand_r",
    ] + list(finger_eul.keys())

    def read_seq_all_frames(seq):
        dmi = seq.get_editor_property("data_model_interface")
        nk = int(dmi.get_number_of_keys())
        fps = float(dmi.get_frame_rate().numerator) / max(1.0, float(dmi.get_frame_rate().denominator))
        t_names = {str(x) for x in dmi.get_bone_track_names()}
        frames = []
        for k in range(nk):
            row = []
            for bi, bn in enumerate(names):
                if bn in t_names:
                    row.append(u.AnimationLibrary.get_bone_pose_for_frame(seq, bn, k, False))
                else:
                    row.append(ref_local[bi])
            frames.append(row)
        return frames, nk, int(round(fps)), t_names

    def serialize_tf(tf: u.Transform):
        t, q, s = tf.translation, tf.rotation, tf.scale3d
        return [t.x, t.y, t.z, q.x, q.y, q.z, q.w, s.x, s.y, s.z]

    def deserialize_tf(a):
        return u.Transform(
            location=u.Vector(a[0], a[1], a[2]),
            rotation=u.Quat(a[3], a[4], a[5], a[6]).rotator(),
            scale=u.Vector(a[7], a[8], a[9]),
        )

    def tf_from_tq(t: u.Vector, q: u.Quat, s: u.Vector):
        tf = u.Transform()
        tf.translation = t
        tf.rotation = q.get_normalized()
        tf.scale3d = s
        return tf

    def fk_frame(L_row):
        G = [None] * n_bones
        for i in range(n_bones):
            p = parents[i]
            G[i] = L_row[i] if p < 0 else (L_row[i] * G[p])
        return G

    # Compute exact idle0 reference hand_r position in WPN_root cm (from pristine backup if present!)
    idle_path = "/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_idle"
    idle_seq = u.load_asset(idle_path)
    idle_bak_file = ANIM_BAK / "A_AKM_MW19_idle.json"
    if idle_bak_file.exists():
        bdata = json.loads(idle_bak_file.read_text(encoding="utf-8"))
        L_idle0 = [tf_from_tq(u.Vector(a[0], a[1], a[2]), u.Quat(a[3], a[4], a[5], a[6]), u.Vector(a[7], a[8], a[9])) for a in bdata["frames"][0]]
    else:
        idle_frames, _, _, _ = read_seq_all_frames(idle_seq)
        L_idle0 = idle_frames[0]
    G_idle0 = fk_frame(L_idle0)
    hr_wpn_idle0 = G_idle0[bi_wpn].inverse().transform_location(G_idle0[bi_hr].translation) * 100.0
    u.log(f"AKM_GRIP_IDLE0_REF hand_r_wpn_cm=({hr_wpn_idle0.x:.2f}, {hr_wpn_idle0.y:.2f}, {hr_wpn_idle0.z:.2f})")

    # Gather ALL AnimSequences under /Game/Weapons/AKM_MW19_R1/AKM/
    anim_assets = sorted([
        p.split(".")[0]
        for p in E.list_assets("/Game/Weapons/AKM_MW19_R1/AKM", recursive=True)
        if "/Animations/A_AKM_MW19_" in p or "/Grips/A_AKM_MW19_grip_" in p
    ])
    u.log(f"Patching {len(anim_assets)} AKM AnimSequences...")

    anim_report = {}
    for apath in anim_assets:
        aname = apath.rsplit("/", 1)[-1]
        seq = u.load_asset(apath)
        if not isinstance(seq, u.AnimSequence):
            continue
        bak_path = ANIM_BAK / f"{aname}.json"
        dmi = seq.get_editor_property("data_model_interface")
        t_names = {str(x) for x in dmi.get_bone_track_names()}

        if bak_path.exists():
            bdata = json.loads(bak_path.read_text(encoding="utf-8"))
            nk = int(bdata["num_keys"])
            fps = int(bdata["fps"])
            frames = [
                [tf_from_tq(u.Vector(a[0], a[1], a[2]), u.Quat(a[3], a[4], a[5], a[6]), u.Vector(a[7], a[8], a[9])) for a in row]
                for row in bdata["frames"]
            ]
        else:
            frames, nk, fps, _ = read_seq_all_frames(seq)
            bak_path.write_text(json.dumps({
                "asset": apath, "num_keys": nk, "fps": fps,
                "frames": [[serialize_tf(tf) for tf in row] for row in frames],
            }), encoding="utf-8")

        # Prepare per-bone output tracks for mod_bones only
        out_tracks = {bn: ([], [], []) for bn in mod_bones}
        max_w = 0.0
        min_w = 1.0

        for k in range(nk):
            L = list(frames[k])
            G = fk_frame(L)
            hr_wpn = G[bi_wpn].inverse().transform_location(G[bi_hr].translation) * 100.0
            d_hr = (hr_wpn - hr_wpn_idle0).length()
            w = 1.0 - smoothstep(2.5, 7.5, d_hr)
            max_w = max(max_w, w)
            min_w = min(min_w, w)

            if w > 1e-4:
                # 1. Exact world-space right-hand target offset along WPN_root unit axes
                R_wpn_q = G[bi_wpn].rotation.get_normalized()
                dp_cs = R_wpn_q.rotate_vector(u.Vector(hr_shift.x * w, hr_shift.y * w, hr_shift.z * w))

                A_pos = G[bi_ua].translation
                E_pos = G[bi_la].translation
                H_pos = G[bi_hr].translation
                L1 = (E_pos - A_pos).length()
                L2 = (H_pos - E_pos).length()
                H_tgt = H_pos + dp_cs
                E_new, H_new = solve_2bone_ik_ue(A_pos, H_tgt, E_pos, L1, L2)

                # Update upperarm_r & lowerarm_r rotations via minimal swing from old segment vector to new segment vector
                q_swing_ua = quat_between(E_pos - A_pos, E_new - A_pos)
                q_ua_new = (q_swing_ua * G[bi_ua].rotation).get_normalized()
                G_ua_new = tf_from_tq(A_pos, q_ua_new, G[bi_ua].scale3d)

                q_swing_la = quat_between(H_pos - E_pos, H_new - E_new)
                q_la_new = (q_swing_la * G[bi_la].rotation).get_normalized()
                G_la_new = tf_from_tq(E_new, q_la_new, G[bi_la].scale3d)

                # Keep hand_r orientation exact, move translation to H_new!
                G_hr_new = tf_from_tq(H_new, G[bi_hr].rotation.get_normalized(), G[bi_hr].scale3d)

                # Update twist bones cleanly by applying the same segment swing + preserving exact parametric station!
                def update_twist(bi_t, p_old, p_new, q_swing):
                    rel_old = G[bi_t].translation - p_old
                    t_new = p_new + q_swing.rotate_vector(rel_old)
                    q_new = (q_swing * G[bi_t].rotation).get_normalized()
                    return tf_from_tq(t_new, q_new, G[bi_t].scale3d)

                G_u1_new = update_twist(bi_u1, A_pos, A_pos, q_swing_ua)
                G_u2_new = update_twist(bi_u2, A_pos, A_pos, q_swing_ua)
                G_l1_new = update_twist(bi_l1, E_pos, E_new, q_swing_la)
                G_l2_new = update_twist(bi_l2, E_pos, E_new, q_swing_la)

                G_mod = list(G)
                G_mod[bi_ua] = G_ua_new
                G_mod[bi_u1] = G_u1_new
                G_mod[bi_u2] = G_u2_new
                G_mod[bi_la] = G_la_new
                G_mod[bi_l1] = G_l1_new
                G_mod[bi_l2] = G_l2_new
                G_mod[bi_hr] = G_hr_new

                # Convert updated arm chain back to exact local transforms!
                for bi_c in (bi_ua, bi_u1, bi_u2, bi_la, bi_l1, bi_l2, bi_hr):
                    L[bi_c] = G_mod[bi_c] * G_mod[parents[bi_c]].inverse()

                # 2. Apply exact natural finger local rotations (weighted by w, Euler XYZ = Rz * Ry * Rx)
                # In UE FQuat Hamilton product: (A * B)(v) = A(B(v)), so column-matrix L_old @ (Rz @ Ry @ Rx)
                # equals L_old * (Qz * Qy * Qx)!
                for fbn, (rx, ry, rz) in finger_eul.items():
                    fbi = idx[fbn]
                    dq = u.Quat(0.0, 0.0, 0.0, 1.0)
                    if abs(rz * w) > 1e-5:
                        dq = dq * quat_from_axis_deg(u.Vector(0.0, 0.0, 1.0), rz * w)
                    if abs(ry * w) > 1e-5:
                        dq = dq * quat_from_axis_deg(u.Vector(0.0, 1.0, 0.0), ry * w)
                    if abs(rx * w) > 1e-5:
                        dq = dq * quat_from_axis_deg(u.Vector(1.0, 0.0, 0.0), rx * w)
                    q_new = (L[fbi].rotation * dq).get_normalized()
                    L[fbi] = tf_from_tq(L[fbi].translation, q_new, L[fbi].scale3d)

                # Sanity check on idle frame 0 that right-hand bones match Blender R2_SnugNatural!
                if aname == "A_AKM_MW19_idle" and k == 0:
                    G_chk = fk_frame(L)
                    inv_w = G_chk[bi_wpn].inverse()
                    for bn_c in ("hand_r", "thumb_03_r", "index_03_r", "middle_02_r"):
                        pt = inv_w.transform_location(G_chk[idx[bn_c]].translation) * 100.0
                        u.log(f"IDLE0_AFTER_VERIFY {bn_c}: ({pt.x:.2f}, {pt.y:.2f}, {pt.z:.2f}) cm")
                    # Index tip must move OUTWARD (-X, more negative than original -0.80 cm!) to clear Fire Lance trigger guard!
                    p_idx = inv_w.transform_location(G_chk[idx["index_03_r"]].translation) * 100.0
                    assert p_idx.x < -1.0, f"Index finger moved wrong direction! index_03_r.x={p_idx.x:.3f}"

            for bn in mod_bones:
                tf = L[idx[bn]]
                out_tracks[bn][0].append(tf.translation)
                out_tracks[bn][1].append(tf.rotation.get_normalized())
                out_tracks[bn][2].append(tf.scale3d)

        # Write modified tracks cleanly to AnimSequence!
        ctrl = seq.get_editor_property("controller")
        seq.set_editor_property("bone_compression_settings", bc)
        ctrl.open_bracket(f"AKM R2_SnugNatural right-hand grip fit ({aname})", False)
        try:
            for bn in mod_bones:
                if bn not in t_names:
                    ctrl.add_bone_curve(bn, False)
                ps, qs, ss = out_tracks[bn]
                ctrl.set_bone_track_keys(bn, ps, qs, ss, False)
        finally:
            ctrl.close_bracket(False)
        if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
                raise RuntimeError(f"finalize_authored_animation failed on {apath}")
        persist(seq)
        anim_report[aname] = {"keys": nk, "fps": fps, "min_w": round(min_w, 3), "max_w": round(max_w, 3)}
    return anim_report


def main():
    receipt = {"firelance_rail": {}, "direct_r3": {}, "reargrips": {}, "anims": {}}

    # =========================================================================
    # 1. Re-import Fire Lance V4 Exterior & OpticClear (with CNC Forward Lower Rail)
    # =========================================================================
    mat_body = u.load_asset("/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_EmberBody")
    mat_cnc  = u.load_asset("/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_CNCHardware")
    assert mat_body and mat_cnc

    fl_sockets = {
        "RR_VisualMuzzleSeat":   (0.08, 59.40, 4.26),
        "RR_VisualOpticSeat":    (0.08,  9.25, 9.65),
        "RR_VisualLowerRail":    (0.08, 28.50, 0.76),
        "RR_VisualCoreRotor":    (0.08,  2.35, 4.95),
        "RR_VisualTacticalRail": (0.08, 43.20,-0.10),
    }

    for fbx_name, dst_dir, dst_name in (
        ("SM_AKM_RedRidge_Exterior_V4.fbx",   "/Game/Weapons/AKMIronSturgeon/R6",  "SM_AKM_RedRidge_Exterior"),
        ("SM_AKM_RedRidge_OpticClear_V4.fbx", "/Game/Weapons/AKMIronSturgeon/R19", "SM_AKM_RedRidge_OpticClear"),
    ):
        mesh = import_static_mesh(V4_FBX / fbx_name, dst_dir, dst_name, convert_scene_unit=True)
        mesh.set_material(0, mat_body)
        mesh.set_material(1, mat_cnc)
        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        red.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=pct, screen_size=sz)
            for pct, sz in [(1.0, 1.0), (0.45, 0.25), (0.18, 0.10), (0.08, 0.03)]
        ]
        SM.set_lods(mesh, red)
        for sname, loc in fl_sockets.items():
            sock = mesh.find_socket(sname)
            if not sock:
                sock = u.StaticMeshSocket(outer=mesh)
                sock.set_editor_property("socket_name", sname)
                mesh.add_socket(sock)
            sock.set_editor_property("relative_location", u.Vector(*loc))
        mesh.modify()
        persist(mesh)
        bb = mesh.get_bounding_box()
        receipt["firelance_rail"][dst_dir + "/" + dst_name] = {
            "lods": [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())],
            "bbox_min": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
            "bbox_max": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
            "sockets": list(fl_sockets.keys()),
        }

    # =========================================================================
    # 2. Author ALL 9 AKM Direct R3 Tactical StaticMeshes via GeometryScript
    # =========================================================================
    trim = u.load_asset(SEAT_MAT)
    assert trim
    cuts = json.loads(R3_CUTS.read_text(encoding="utf-8"))
    donors = {
        "RL": "/Game/Weapons/TacticalDevices20260913/RL01_R4/Meshes/SM_RL01_QBZ191_argent_1",
        "BL": "/Game/Weapons/TacticalDevices20260913/BL01_R3/Meshes/SM_BL01_QBZ191_argent_1",
        "FL": "/Game/Weapons/TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_Std",
    }

    r3_jobs = [
        ("0_1", "RL", True),  ("0_1", "BL", True),  ("0_1", "FL", False),
        ("1_1", "RL", True),  ("1_1", "BL", True),
        ("2_1", "RL", True),  ("2_1", "BL", True),
        ("2_2", "RL", True),  ("2_2", "BL", True),
    ]

    for st_key, tag, strip_donor in r3_jobs:
        key = f"AKM_{st_key}_{tag}"
        dst_path = f"{R3_OUT}/SM_Direct_{key}"
        bin_path = R3_SRC / f"{key}.bin"
        assert bin_path.exists(), f"Missing .bin: {bin_path}"
        sig = hashlib.sha256(bin_path.read_bytes()).hexdigest()

        source = u.load_asset(donors[tag])
        assert source, f"Missing donor: {donors[tag]}"
        dm, status = AU.copy_mesh_from_static_mesh(
            source,
            u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
        )
        assert status == u.GeometryScriptOutcomePins.SUCCESS
        if strip_donor:
            rec = cuts[tag]
            assert dm.get_triangle_count() == rec["total"], f"Donor tri mismatch for {tag}"
            ED.delete_triangles_from_mesh(dm, LU.convert_array_to_index_list(rec["drop"]), True)
            assert dm.get_triangle_count() == rec["retained"]
            append_slot = 1
            mats_out = [source.get_material(0), trim]
            slot_names = ["Body", "DirectMount"]
        else:
            # SM_FL01_Direct_Std: preserve ALL original materials & slots; append CNC barrel clamp on last/trim slot!
            src_mats = [source.get_material(i) for i in range(len(source.static_materials))]
            src_names = [str(m.material_slot_name) for m in source.static_materials]
            # Check if M_Q191_Seat is already in src_mats
            seat_idx = next((i for i, m in enumerate(src_mats) if m and m.get_path_name() == trim.get_path_name()), None)
            if seat_idx is not None:
                append_slot = seat_idx
                mats_out = src_mats
                slot_names = src_names
            else:
                append_slot = len(src_mats)
                mats_out = src_mats + [trim]
                slot_names = src_names + ["BarrelClamp"]

        nt_clamp = append_bin_to_dm(dm, bin_path, append_slot)

        asset = u.load_asset(dst_path) if E.does_asset_exist(dst_path) else None
        if not asset:
            c_opts = u.GeometryScriptCreateNewStaticMeshAssetOptions(
                enable_recompute_normals=False, enable_recompute_tangents=True, enable_collision=False
            )
            asset, st2 = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, dst_path, c_opts)
        else:
            w_opts = u.GeometryScriptCopyMeshToAssetOptions(
                replace_materials=True,
                new_materials=mats_out,
                new_material_slot_names=slot_names,
                enable_recompute_normals=False,
                enable_recompute_tangents=True,
            )
            _, st2 = AU.copy_mesh_to_static_mesh(dm, asset, w_opts, u.GeometryScriptMeshWriteLOD())
        assert st2 == u.GeometryScriptOutcomePins.SUCCESS, f"Write Direct R3 failed: {dst_path}"

        for mi, mat_i in enumerate(mats_out):
            if mat_i:
                asset.set_material(mi, mat_i)

        for label in ("Emitter", "AimGuide"):
            sock = asset.find_socket(label)
            if not sock:
                sock = u.StaticMeshSocket(outer=asset)
                sock.set_editor_property("socket_name", label)
                asset.add_socket(sock)
            donor_sock = source.find_socket(label)
            assert donor_sock, f"Donor missing socket {label}: {donors[tag]}"
            for attr in ("relative_location", "relative_rotation", "relative_scale"):
                sock.set_editor_property(attr, donor_sock.get_editor_property(attr))

        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        red.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=pct, screen_size=sz)
            for pct, sz in [(1.0, 1.0), (0.47, 0.27), (0.16, 0.11), (0.055, 0.038)]
        ]
        SM.set_lods(asset, red)
        cfg = SM.get_lod_build_settings(asset, 0)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        SM.set_lod_build_settings(asset, 0, cfg)
        E.set_metadata_tag(asset, "DirectCut", sig)
        persist(asset)

        receipt["direct_r3"][dst_path] = {
            "lods": [asset.get_num_triangles(i) for i in range(asset.get_num_lods())],
            "clamp_tris": nt_clamp,
            "mats": [asset.get_material(i).get_path_name() for i in range(len(asset.static_materials))],
            "sockets": {sn: [round(asset.find_socket(sn).get_editor_property("relative_location").x, 4),
                             round(asset.find_socket(sn).get_editor_property("relative_location").y, 4),
                             round(asset.find_socket(sn).get_editor_property("relative_location").z, 4)]
                        for sn in ("Emitter", "AimGuide")},
        }

    # =========================================================================
    # 3. Re-import Receiver-Locked Re-Raked Stable & Phantom Rear Grips (3 LODs)
    # =========================================================================
    grip_jobs = [
        ("Stable",  "/Game/Weapons/StableRearGripV2_20261214/AKM",             "SM_AKM_StableAntiSlipRearGrip", "SM_AKM_StableAntiSlipRearGrip"),
        ("Phantom", "/Game/Weapons/RearGripFinish20260913/AKM/phantom",        "SM_PhantomRearGrip",            "SM_PhantomRearGrip_AKM"),
    ]
    for gname, dst_dir, dst_name, fbx_prefix in grip_jobs:
        existing = u.load_asset(f"{dst_dir}/{dst_name}")
        assert existing, f"Existing rear grip missing: {dst_dir}/{dst_name}"
        saved_mats = [existing.get_material(i) for i in range(len(existing.static_materials))]

        mesh = import_static_mesh(GRIP_SRC / f"{fbx_prefix}_LOD0.fbx", dst_dir, dst_name, convert_scene_unit=True)
        for li in (1, 2):
            fp = GRIP_SRC / f"{fbx_prefix}_LOD{li}.fbx"
            if SM.import_lod(mesh, li, str(fp)) != li:
                raise RuntimeError(f"LOD {li} import failed for {dst_name}")
        SM.set_lod_screen_sizes(mesh, [1.0, 0.12, 0.03])
        for mi, mat_i in enumerate(saved_mats):
            if mi < len(mesh.static_materials) and mat_i:
                mesh.set_material(mi, mat_i)
        mesh.modify()
        persist(mesh)
        bb = mesh.get_bounding_box()
        receipt["reargrips"][dst_dir + "/" + dst_name] = {
            "lods": [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())],
            "bbox_min": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
            "bbox_max": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
            "mats": [mesh.get_material(i).get_path_name() for i in range(len(mesh.static_materials))],
        }

    # =========================================================================
    # 4. Patch ALL 34 AKM MW19 AnimSequences with R2_SnugNatural Right-Hand Fit
    # =========================================================================
    fix_cfg = json.loads(FIX_JSON.read_text(encoding="utf-8"))
    receipt["anims"] = patch_akm_right_hand_anims(fix_cfg)

    receipt["saved_count"] = len(saved)
    receipt["saved"] = saved
    OUT_REC.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"AKM_TACTICAL_AND_REARGRIP_IMPORT_OK saved={len(saved)}")


if __name__ == "__main__":
    main()
