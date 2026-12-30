r"""
FPSGAME // HK416 Default & Extended Magazine Top Cutout / Hole Repair (HK416MagTopSealFix_20261230)
Step 5: UE 5.8 Headless Formal Asset Importer via V4.2 Queue (writes=True).
Imports ALL 6 repaired HK416 magazine assets with strict regression gates:
  - 3 StaticMeshes via GeometryScript UE-cm .bin (hard ue_cw >= 98% gate, Non-Nanite, 4-LOD / 3-LOD,
    convex physics collision preserved on SM_DropMag_hk416, 0 collisions on ext_mag & factory_mag).
  - 3 SkeletalMeshes via FbxImportUI (SK_M4_Infima root, 0 _001 bones, 101 bones, 49/16/17 MorphTargets,
    exact material slots & arm indices, 4 LODs, DA_FactoryWeapon_LOD & PhysicsAsset preserved).
  - Hard SHA-256 untouched lock on SK_HK416_Manny_Skeleton.uasset.
"""
import array, hashlib, json, os, sys
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(ROOT / "Tools/Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__, writes=True)

PROD_DIR = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtProduction\SourceAssets\Weapons\HK416MagTopSealFix_20261230"
LIVE_MAN = json.loads((PROD_DIR / "LiveExport/live_manifest.json").read_text(encoding="utf-8"))
REG      = json.loads((PROD_DIR / "repaired_registry.json").read_text(encoding="utf-8"))
BK_MAN   = json.loads((PROD_DIR / "Before/backup_manifest.json").read_text(encoding="utf-8"))

REV_TAG = "HK416MagTopSealFix_20261230_V1"

E         = u.EditorAssetLibrary
AT        = u.AssetToolsHelpers.get_asset_tools()
SM_SUB    = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB    = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACTOR_SUB = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
AU        = u.GeometryScript_AssetUtils
ED        = u.GeometryScript_MeshEdits
NRM       = u.GeometryScript_Normals
UVS       = u.GeometryScript_UVs
MATS      = u.GeometryScript_Materials
LU        = u.GeometryScript_List


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pick(r, cls):
    if isinstance(r, tuple):
        for x in r:
            if isinstance(x, cls):
                return x
    return r


def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))


def import_repaired_static(row: dict) -> dict:
    key = row["key"]
    ue_path = row["ue_path"]
    bin_path = Path(row["bin"])
    assert bin_path.exists(), f"Missing bin {bin_path}"

    slot_mats = []
    for sn, mp in row["materials"]:
        mi = u.load_asset(mp)
        assert mi is not None, f"Missing material {mp} for {key}:{sn}"
        slot_mats.append((sn, mi))

    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt, nuv = int(head["vertices"]), int(head["triangles"]), int(head.get("uv_sets", 2))
        pos = array.array("f"); pos.fromfile(f, nv * 3)
        tri = array.array("i"); tri.fromfile(f, nt * 3)
        nrm = array.array("f"); nrm.fromfile(f, nt * 9)
        uvs = []
        for _ in range(nuv):
            a_uv = array.array("f"); a_uv.fromfile(f, nt * 6); uvs.append(a_uv)
        mat_ids = array.array("i"); mat_ids.fromfile(f, nt)

    # Hard UE5 LH outward winding pre-check
    neg_cnt = 0; valid_cnt = 0
    for ti in range(nt):
        ia, ib, ic = tri[ti*3], tri[ti*3+1], tri[ti*3+2]
        ax, ay, az = pos[ia*3], pos[ia*3+1], pos[ia*3+2]
        e1x, e1y, e1z = pos[ib*3] - ax, pos[ib*3+1] - ay, pos[ib*3+2] - az
        e2x, e2y, e2z = pos[ic*3] - ax, pos[ic*3+1] - ay, pos[ic*3+2] - az
        gx = e1y * e2z - e1z * e2y
        gy = e1z * e2x - e1x * e2z
        gz = e1x * e2y - e1y * e2x
        if (gx*gx + gy*gy + gz*gz) <= 1e-18:
            continue
        b9 = ti * 9
        snx = nrm[b9] + nrm[b9+3] + nrm[b9+6]
        sny = nrm[b9+1] + nrm[b9+4] + nrm[b9+7]
        snz = nrm[b9+2] + nrm[b9+5] + nrm[b9+8]
        valid_cnt += 1
        if (gx*snx + gy*sny + gz*snz) < 0.0:
            neg_cnt += 1
    cw_pct = (100.0 * neg_cnt / valid_cnt) if valid_cnt else 0.0
    assert cw_pct >= 98.0, f"WINDING GATE FAILED on {key}: cw={cw_pct:.2f}%"
    u.log(f"WINDING_OK {key:20s} cw_outward={cw_pct:.2f}% ({neg_cnt}/{valid_cnt})")

    dm = u.DynamicMesh()
    MATS.enable_material_i_ds(dm)
    UVS.set_num_uv_sets(dm, 2)
    uv0_arr = uvs[0]
    wedge_map, pos_list, used_dir, tri_list = {}, [], set(), []
    for ti in range(nt):
        oa, ob, oc = tri[ti*3], tri[ti*3+1], tri[ti*3+2]
        b9, b6 = ti*9, ti*6
        wt = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9+ci*3], nrm[b9+ci*3+1], nrm[b9+ci*3+2]
            u0, v0 = uv0_arr[b6+ci*2], uv0_arr[b6+ci*2+1]
            wkey = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5))
            wi = wedge_map.get(wkey)
            if wi is None:
                wi = len(pos_list); wedge_map[wkey] = wi
                pos_list.append((pos[vi*3], pos[vi*3+1], pos[vi*3+2]))
            wt.append(wi)
        a, b, c = wt
        if a == b or b == c or c == a:
            continue
        if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
        used_dir.add((a, b)); used_dir.add((b, c)); used_dir.add((c, a))
        tri_list.append((a, b, c, ti))

    v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list([u.Vector(*p) for p in pos_list]), True)
    t_ids = ids(ED.add_triangles_to_mesh, dm, LU.convert_array_to_triangle_list([u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for a, b, c, _ in tri_list]), 0, True)
    for tid, (_, _, _, oi) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, min(int(mat_ids[oi]), len(slot_mats) - 1), True)
        b9, b6 = oi*9, oi*6
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9],   nrm[b9+1], nrm[b9+2])
        gn.vector1 = u.Vector(nrm[b9+3], nrm[b9+4], nrm[b9+5])
        gn.vector2 = u.Vector(nrm[b9+6], nrm[b9+7], nrm[b9+8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        for ch, ca in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ca[b6], ca[b6+1])
            guv.uv1 = u.Vector2D(ca[b6+2], ca[b6+3])
            guv.uv2 = u.Vector2D(ca[b6+4], ca[b6+5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)

    sm = u.load_asset(ue_path)
    assert sm is not None, f"Missing SM {ue_path}"
    AU.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=[m for _, m in slot_mats],
            new_material_slot_names=[n for n, _ in slot_mats],
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            enable_remove_degenerates=False,
            use_original_vertex_order=True,
        ),
        u.GeometryScriptMeshWriteLOD(lod_index=0),
    )
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)

    if row.get("keep_convex_collision", False):
        if int(SM_SUB.get_convex_collision_count(sm)) < 1:
            SM_SUB.set_convex_decomposition_collisions(sm, 1, 16, 100000)
    else:
        SM_SUB.remove_collisions(sm)

    target_lods = int(row.get("target_lods", 4))
    if target_lods == 3:
        lods = [
            u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
            u.StaticMeshReductionSettings(percent_triangles=0.45, screen_size=0.35),
            u.StaticMeshReductionSettings(percent_triangles=0.18, screen_size=0.14),
        ]
    else:
        lods = [
            u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
            u.StaticMeshReductionSettings(percent_triangles=0.35, screen_size=0.35),
            u.StaticMeshReductionSettings(percent_triangles=0.14, screen_size=0.14),
            u.StaticMeshReductionSettings(percent_triangles=0.05, screen_size=0.05),
        ]
    SM_SUB.set_lods_with_notification(sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True)
    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("remove_degenerates", False)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        SM_SUB.set_lod_build_settings(sm, li, cfg)

    for i, (_, m) in enumerate(slot_mats):
        if i < len(sm.static_materials):
            sm.set_material(i, m)

    E.set_metadata_tag(sm, "MagTopSealRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed on {ue_path}"

    lod_tris = [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]
    n_simp = int(SM_SUB.get_simple_collision_count(sm))
    n_conv = int(SM_SUB.get_convex_collision_count(sm))
    if row.get("keep_convex_collision", False):
        assert n_conv >= 1, f"Missing convex collision on {key}"
    else:
        assert n_simp == 0 and n_conv == 0, f"Unexpected collision on {key}: ({n_simp},{n_conv})"
    assert len(lod_tris) == target_lods, f"LOD mismatch on {key}: {lod_tris}"
    u.log(f"IMPORT_SM_OK {key:20s} lod_tris={lod_tris} col=({n_simp},{n_conv}) slots={[str(m.material_slot_name) for m in sm.static_materials]}")
    return {
        "ue_path": ue_path, "lod_tris": lod_tris, "col": [n_simp, n_conv],
        "slots": [str(m.material_slot_name) for m in sm.static_materials], "cw_pct": round(cw_pct, 2), "PASS": True,
    }


def import_repaired_skeletal(row: dict, live_info: dict) -> dict:
    key = row["key"]
    ue_path = live_info["ue_path"]
    dest_dir, dest_name = ue_path.rsplit("/", 1)
    fbx_file = row["fbx_out"]
    assert Path(fbx_file).exists(), f"Missing FBX {fbx_file}"

    orig_sk = u.load_asset(ue_path)
    assert orig_sk is not None, f"Missing SK {ue_path}"
    orig_lod_settings = orig_sk.get_editor_property("lod_settings")
    orig_phys_asset   = orig_sk.get_editor_property("physics_asset")
    orig_pp_abp       = orig_sk.get_editor_property("post_process_anim_blueprint")
    skel_path = live_info["skeleton"].split(".")[0]
    skel = u.load_asset(skel_path)
    assert skel is not None, f"Missing skeleton {skel_path}"

    expected_slots = []
    for m_desc in live_info["materials"]:
        sn = m_desc["slot"]
        mp = m_desc["mat"].split(".")[0]
        mi = u.load_asset(mp)
        assert mi is not None, f"Missing mat {mp} for {key}:{sn}"
        expected_slots.append((sn, mi))

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    s_opt = opts.skeletal_mesh_import_data
    s_opt.set_editor_property("import_morph_targets", True)
    s_opt.set_editor_property("update_skeleton_reference_pose", False)
    s_opt.set_editor_property("preserve_smoothing_groups", True)
    s_opt.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", fbx_file)
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk_new = u.load_asset(ue_path)
    default_weapon_lod = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
    sk_new.set_editor_property("lod_settings", orig_lod_settings or default_weapon_lod)
    if orig_phys_asset is not None: sk_new.set_editor_property("physics_asset", orig_phys_asset)
    if orig_pp_abp is not None:     sk_new.set_editor_property("post_process_anim_blueprint", orig_pp_abp)

    new_mats = list(sk_new.materials)
    assert len(new_mats) == len(expected_slots), f"Slot mismatch on {key}: {len(new_mats)} != {len(expected_slots)}"
    for idx, (sn, mi) in enumerate(expected_slots):
        new_mats[idx].material_slot_name = u.Name(sn)
        new_mats[idx].material_interface = mi
    sk_new.materials = new_mats
    if int(SK_SUB.get_lod_count(sk_new)) < 4:
        SK_SUB.regenerate_lod(sk_new, 4, True)
    E.set_metadata_tag(sk_new, "MagTopSealRev", REV_TAG)
    assert E.save_loaded_asset(sk_new, False), f"Save failed on {ue_path}"

    # Hard regression gate
    got_morphs = [str(m) for m in sk_new.get_all_morph_target_names()]
    got_lods   = int(SK_SUB.get_lod_count(sk_new))
    act = ACTOR_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component; comp.set_skeletal_mesh_asset(sk_new)
    got_bones = int(comp.get_num_bones())
    bone_names = [str(comp.get_bone_name(i)) for i in range(got_bones)]
    bad001 = [b for b in bone_names if b.endswith("_001") or b.endswith(".001")]
    got_root = bone_names[0] if bone_names else ""
    ACTOR_SUB.destroy_actor(act)

    orig_arm_idxs = [i for i, m in enumerate(live_info["materials"]) if "manny" in m["slot"].lower() or "bareskin" in m["mat"].lower()]
    now_arm_idxs  = [i for i, m in enumerate(sk_new.materials) if "manny" in str(m.material_slot_name).lower() or (m.material_interface and "bareskin" in m.material_interface.get_path_name().lower())]
    none_mats = sum(1 for m in sk_new.materials if m.material_interface is None)
    hh_ok = (key != "hk416_hydraulic") or ("HH_ForeAft" in got_morphs)

    passed = (
        len(bad001) == 0
        and got_root == row["root_bone"]
        and got_bones == row["expected_bones"]
        and len(got_morphs) == row["expected_morphs"]
        and got_lods >= 4
        and none_mats == 0
        and orig_arm_idxs == now_arm_idxs
        and hh_ok
    )
    u.log(f"IMPORT_SK_OK {key:20s} root={got_root} bad001={bad001} bones={got_bones}/{row['expected_bones']} morphs={len(got_morphs)}/{row['expected_morphs']} lods={got_lods} arms={now_arm_idxs} hh={hh_ok} PASS={passed}")
    assert passed, f"HARD SK GATE FAILED on {key}"
    return {
        "ue_path": ue_path, "root_bone": got_root, "bad001": bad001,
        "bones": f"{got_bones}/{row['expected_bones']}", "morphs": f"{len(got_morphs)}/{row['expected_morphs']}",
        "lods": got_lods, "mats": len(sk_new.materials), "arm_indices": now_arm_idxs, "PASS": True,
    }


def main():
    receipt = {"rev": REV_TAG, "static": {}, "skeletal": {}, "skeleton_locks": {}, "PASS": False}
    for k, row in REG["static"].items():
        receipt["static"][k] = import_repaired_static(row)
    for k, row in REG["skeletal"].items():
        receipt["skeletal"][k] = import_repaired_skeletal(row, LIVE_MAN["skeletal"][k])

    for sp, sinfo in BK_MAN["skeleton_locks"].items():
        now_sha = sha256_file(Path(sinfo["disk_path"]))
        assert now_sha == sinfo["sha256"], f"CRITICAL: Skeleton modified: {sp}"
        receipt["skeleton_locks"][sp] = {"sha256": now_sha, "UNTOUCHED": True}

    receipt["PASS"] = True
    out_p = PROD_DIR / "ue5_import_receipt.json"
    out_p.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"STEP5_IMPORT_ALL_6_PASS -> {out_p}")


if __name__ == "__main__":
    main()
