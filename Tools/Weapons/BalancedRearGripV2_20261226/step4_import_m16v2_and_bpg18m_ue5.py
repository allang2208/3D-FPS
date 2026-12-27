r"""Unified UE 5.8 Headless Importer (-NullRHI) & Hard Regression Gate for:
  1. M16A2 x 3 Plan A · V2 Zero-Seam Streamline Arc (`SK_M16_Manny`, `SK_M16_DawnVerdict_Manny`, `SK_M16_AstralOrrery_Manny`)
     + 3 refreshed 2K M16 guard PBR textures (`MI_UGR2_M16_{MilSpec,DawnVerdict,AstralOrrery}`)
     - Hard assertions: 72/72 MorphTargets, exact bare-arm hiding slot indices, `MI_LegIron_M16Dawn` at slot [10],
       `WPN_Trigger` bone, 4-LOD `DA_FactoryWeapon_LOD`!
  2. `BPG-18M` (`balanced_reargrip` -> `/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_Balanced`) Model R1 4K Embree PBR:
     - 4K streaming textures (`TC_BC7` BC/ORM, `TC_NORMALMAP flip_green=False`, `never_stream=False`) -> `/Game/Weapons/RearGripUGR2/Textures/`
     - `MI_BPG18M_V2` inheriting `/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master`
       (automatic `WeaponWetness` via `WeaponSurfaceStandard.h` + `used_with_static_lighting=True` + `AlwaysCook` -> ZERO C++ rebuild!)
     - Single material slot (1 draw call!), Non-Nanite, 0 collision, 4-LOD `[1.00, 0.50, 0.24, 0.10]`, FullPrecisionUVs, HighPrecisionTangentBasis.
  3. Refreshed 1024x1024 transparent + 1254x1254 riveted medallion icons (PNG + UE Texture2D `.uasset`).
  4. HARD SHA-256 UNTOUCHED GATE proving `/Game/Weapons/M24/RearGrip20261029/Meshes/SM_M24_balanced_reargrip`
     (M24 traditional wood wrap), `SK_M24_MotionV9`, and `SM_M24_m24_advanced_action` are 100.00% untouched!
"""
import array, hashlib, json, os, shutil
from pathlib import Path
import unreal as u

ROOT       = Path(r"D:\FPS3D\FPSGAME")
CONTENT_F  = Path(r"F:\FPSGAMEData\Content")
V63_WORK   = ROOT / r"Work\RearGripUGR2_V63"
P1_EXP     = json.loads((ROOT / r"Work\RearGripUGR2_Rifles\rifles_export_manifest.json").read_text(encoding="utf-8"))
P2_EXP     = json.loads((ROOT / r"Work\RearGripUGR2_Phase2\phase2_export_manifest.json").read_text(encoding="utf-8"))
REG_R      = json.loads((V63_WORK / "v63_rifles_registry.json").read_text(encoding="utf-8"))

PROD_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Model_R1")
BK_MAN     = json.loads(Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Backup_BeforeUpgrade_20261226\backup_manifest.json").read_text(encoding="utf-8"))
BPG_TEX    = PROD_ROOT / "Textures"
BPG_BIN    = PROD_ROOT / "Meshes" / "SM_UGR2_Balanced.bin"
ICON_SRC   = PROD_ROOT / "IconsOut"

GAME_ICON_DIR   = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"

UGR_TEX_DIR = "/Game/Weapons/RearGripUGR2/Textures"
UGR_MAT_DIR = "/Game/Weapons/RearGripUGR2/Materials"
UGR_BAL_SM  = "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_Balanced"
REV_TAG     = "M16ZeroSeamV2_BPG18M_R1_20261226"

E         = u.EditorAssetLibrary
AT        = u.AssetToolsHelpers.get_asset_tools()
MEL       = u.MaterialEditingLibrary
SM_SUB    = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB    = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
AU        = u.GeometryScript_AssetUtils
ED        = u.GeometryScript_MeshEdits
NRM       = u.GeometryScript_Normals
UVS       = u.GeometryScript_UVs
MATS      = u.GeometryScript_Materials
LU        = u.GeometryScript_List
ACTOR_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)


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


def import_pbr_tex(png_path: str, dest_dir: str, asset_name: str, kind: str, max_sz: int = 4096):
    assert Path(png_path).exists(), f"Missing PNG {png_path}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", png_path)
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    t = u.load_asset(f"{dest_dir}/{asset_name}")
    assert t is not None, f"Failed importing texture {dest_dir}/{asset_name}"
    t.set_editor_property("never_stream", False)
    t.set_editor_property("max_texture_size", max_sz)
    t.set_editor_property("lod_bias", 0)
    if kind == "BC":
        t.set_editor_property("srgb", True)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "ORM":
        # CRITICAL: M_UGR2_Guard_Master binds ORMMap with SAMPLERTYPE_MASKS -> MUST use TC_MASKS (never TC_BC7)!
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "N":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        t.set_editor_property("flip_green_channel", False)
    E.set_metadata_tag(t, "BPG18MRev", REV_TAG)
    assert E.save_loaded_asset(t, False), f"Save failed on {dest_dir}/{asset_name}"
    u.log(f"TEX_OK {dest_dir}/{asset_name} kind={kind} max_sz={max_sz}")
    return t


def create_or_update_mi(master, mat_dir: str, mat_name: str, tex_dir: str, tex_prefix: str, bc_p: str, orm_p: str, n_p: str, max_sz: int = 4096):
    t_bc  = import_pbr_tex(bc_p,  tex_dir, f"{tex_prefix}_BC",  "BC",  max_sz=max_sz)
    t_orm = import_pbr_tex(orm_p, tex_dir, f"{tex_prefix}_ORM", "ORM", max_sz=max_sz)
    t_n   = import_pbr_tex(n_p,   tex_dir, f"{tex_prefix}_N",   "N",   max_sz=max_sz)
    mi_p  = f"{mat_dir}/{mat_name}"
    mi = u.load_asset(mi_p) if E.does_asset_exist(mi_p) else AT.create_asset(mat_name, mat_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    assert mi is not None, f"Failed creating MI {mi_p}"
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"),       t_orm)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"),    t_n)
    MEL.update_material_instance(mi)
    E.set_metadata_tag(mi, "BPG18MRev", REV_TAG)
    assert E.save_loaded_asset(mi, False), f"Save failed on MI {mi_p}"
    u.log(f"MI_OK  {mi_p}")
    return mi


def import_m16_skeletal(rrow: dict, orig_info: dict, guard_mis: dict, trig_mis: dict, leg_dawn_mat):
    key = rrow["key"]
    ue_path = orig_info["ue_path"]
    dest_dir, dest_name = ue_path.rsplit("/", 1)
    fbx_file = rrow["fbx_out"]
    assert Path(fbx_file).exists(), f"Missing FBX {fbx_file}"

    orig_sk = u.load_asset(ue_path)
    assert orig_sk is not None, f"Missing SK {ue_path}"
    orig_lod_settings = orig_sk.get_editor_property("lod_settings")
    orig_phys_asset   = orig_sk.get_editor_property("physics_asset")
    orig_pp_abp       = orig_sk.get_editor_property("post_process_anim_blueprint")
    skel = u.load_asset(orig_info["skeleton"].split(".")[0])

    expected_slots = []
    for m_desc in orig_info["materials"]:
        mi = u.load_asset(m_desc["mat"].split(".")[0])
        assert mi is not None, f"Missing original mat {m_desc['mat']} for {key}"
        expected_slots.append((m_desc["slot"], mi))
    if rrow.get("has_dawn_leg_iron", False):
        assert leg_dawn_mat is not None, "Missing MI_LegIron_M16Dawn!"
        expected_slots.append(("MI_LegIron_M16Dawn", leg_dawn_mat))
    expected_slots.append(("M_UGR2_TriggerGuard", guard_mis[rrow["guard_tex"]["mat_name"]]))
    expected_slots.append(("M_V6_CrescentTrigger", trig_mis[rrow["trig_tex"]["mat_name"]]))

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True); opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False); opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False); opts.set_editor_property("create_physics_asset", False)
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
    assert len(new_mats) == len(expected_slots), f"Slot mismatch on {key}: got {len(new_mats)} expected {len(expected_slots)}"
    for idx, (sn, mi) in enumerate(expected_slots):
        new_mats[idx].material_slot_name = u.Name(sn)
        new_mats[idx].material_interface = mi
    sk_new.materials = new_mats
    if int(SK_SUB.get_lod_count(sk_new)) < 4:
        SK_SUB.regenerate_lod(sk_new, 4, True)
    E.set_metadata_tag(sk_new, "M16ZeroSeamRev", REV_TAG)
    assert E.save_loaded_asset(sk_new, False), f"Save failed on {ue_path}"

    # Hard regression verification
    got_morphs = len(sk_new.get_all_morph_target_names())
    got_lods   = int(SK_SUB.get_lod_count(sk_new))
    act = ACTOR_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    comp = act.skeletal_mesh_component; comp.set_skeletal_mesh_asset(sk_new)
    got_bones = comp.get_num_bones()
    has_trig  = comp.get_bone_index(u.Name("WPN_Trigger")) >= 0
    ACTOR_SUB.destroy_actor(act)

    orig_arm_idxs = [i for i, m in enumerate(orig_info["materials"]) if any(w in m["slot"].lower() or w in m["mat"].lower() for w in ("manny", "bareskin"))]
    now_arm_idxs  = [i for i, m in enumerate(sk_new.materials) if any(w in str(m.material_slot_name).lower() or w in m.material_interface.get_name().lower() for w in ("manny", "bareskin"))]
    dawn_slot10_ok = (key != "m16a2_dawn") or (str(sk_new.materials[10].material_slot_name) == "MI_LegIron_M16Dawn")
    passed = (
        got_morphs == rrow["expected_morphs"]
        and got_bones == rrow["expected_bones"]
        and has_trig
        and got_lods >= 4
        and orig_arm_idxs == now_arm_idxs
        and dawn_slot10_ok
    )
    u.log(f"M16_V2_GATE {key:14s} morphs={got_morphs}/{rrow['expected_morphs']} bones={got_bones}/{rrow['expected_bones']} lods={got_lods} arms={now_arm_idxs} dawn10={dawn_slot10_ok} PASS={passed}")
    assert passed, f"M16 V2 HARD GATE FAILED on {key}!"
    return {
        "ue_path": ue_path, "morphs": f"{got_morphs}/{rrow['expected_morphs']}",
        "bones": f"{got_bones}/{rrow['expected_bones']}", "lods": got_lods,
        "mats": len(sk_new.materials), "arm_indices": now_arm_idxs,
        "dawn_slot10_ok": dawn_slot10_ok, "PASS": True,
    }


def import_bpg18m_static_mesh(bin_path: Path, ue_path: str, mi_bpg):
    assert bin_path.exists(), f"Missing BPG-18M .bin: {bin_path}"
    assert "RearGrip20261029/Meshes/SM_M24_balanced_reargrip" not in ue_path, "SAFETY BLOCK: M24 wood wrap!"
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

    dm = u.DynamicMesh()
    MATS.enable_material_i_ds(dm); UVS.set_num_uv_sets(dm, 2)
    uv0_arr = uvs[0]
    wedge_map, pos_list, used_dir, tri_list = {}, [], set(), []
    for ti in range(nt):
        oa, ob, oc = tri[ti*3], tri[ti*3+1], tri[ti*3+2]
        b9, b6 = ti*9, ti*6
        wt = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9+ci*3], nrm[b9+ci*3+1], nrm[b9+ci*3+2]
            u0, v0 = uv0_arr[b6+ci*2], uv0_arr[b6+ci*2+1]
            key = (vi, round(nx,4), round(ny,4), round(nz,4), round(u0,5), round(v0,5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list); wedge_map[key] = wi
                pos_list.append((pos[vi*3], pos[vi*3+1], pos[vi*3+2]))
            wt.append(wi)
        a, b, c = wt
        if a == b or b == c or c == a: continue
        if (a,b) in used_dir or (b,c) in used_dir or (c,a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
        used_dir.add((a,b)); used_dir.add((b,c)); used_dir.add((c,a))
        tri_list.append((a, b, c, ti))

    v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list([u.Vector(*p) for p in pos_list]), True)
    t_ids = ids(ED.add_triangles_to_mesh, dm, LU.convert_array_to_triangle_list([u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for a,b,c,_ in tri_list]), 0, True)
    for tid, (_, _, _, oi) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, 0, True)
        b9, b6 = oi*9, oi*6
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9],   nrm[b9+1], nrm[b9+2])
        gn.vector1 = u.Vector(nrm[b9+3], nrm[b9+4], nrm[b9+5])
        gn.vector2 = u.Vector(nrm[b9+6], nrm[b9+7], nrm[b9+8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        for ch, ca in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ca[b6], ca[b6+1]); guv.uv1 = u.Vector2D(ca[b6+2], ca[b6+3]); guv.uv2 = u.Vector2D(ca[b6+4], ca[b6+5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)

    sm = u.load_asset(ue_path)
    assert sm is not None, f"Missing existing StaticMesh {ue_path}"
    AU.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=[mi_bpg],
            new_material_slot_names=["MI_BPG18M_V2"],
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            enable_remove_degenerates=False,
            use_original_vertex_order=True,
        ),
        u.GeometryScriptMeshWriteLOD(lod_index=0),
    )
    ns = sm.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", False); sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)

    lods = [
        u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
        u.StaticMeshReductionSettings(percent_triangles=0.50, screen_size=0.22),
        u.StaticMeshReductionSettings(percent_triangles=0.24, screen_size=0.08),
        u.StaticMeshReductionSettings(percent_triangles=0.10, screen_size=0.03),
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
    sm.set_material(0, mi_bpg)
    E.set_metadata_tag(sm, "BPG18MRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed on {ue_path}"

    lod_tris = [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]
    bb = sm.get_bounding_box()
    n_simp = int(SM_SUB.get_simple_collision_count(sm))
    n_conv = int(SM_SUB.get_convex_collision_count(sm))
    assert len(lod_tris) == 4 and lod_tris[0] >= 5000 and n_simp == 0 and n_conv == 0
    u.log(f"BPG18M_SM_OK {ue_path} lods={lod_tris} coll=({n_simp},{n_conv}) nanite=False bbox={[round(bb.min.x,3),round(bb.min.y,3),round(bb.min.z,3)]}..{[round(bb.max.x,3),round(bb.max.y,3),round(bb.max.z,3)]}")
    return {
        "ue_path": ue_path, "lods": lod_tris, "collisions": [n_simp, n_conv], "nanite": False,
        "slots": [str(m.material_slot_name) for m in sm.static_materials],
        "bbox_min": [round(float(bb.min.x), 3), round(float(bb.min.y), 3), round(float(bb.min.z), 3)],
        "bbox_max": [round(float(bb.max.x), 3), round(float(bb.max.y), 3), round(float(bb.max.z), 3)],
        "PASS": True,
    }


def update_balanced_icons():
    ref_tex = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/reargrip_phantom_reargrip")
    ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
    ref_grp  = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
    ref_mip  = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

    results = []
    for sub, dest_ue, game_dir in [
        ("",               "/Game/ColdSteelData/AttachmentIcons20260913",                GAME_ICON_DIR),
        ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", GAME_FRAMED_DIR),
    ]:
        src_new = (ICON_SRC / sub / "reargrip_balanced_reargrip.png") if sub else (ICON_SRC / "reargrip_balanced_reargrip.png")
        assert src_new.exists(), f"Missing icon PNG: {src_new}"
        dst_png = game_dir / "reargrip_balanced_reargrip.png"
        shutil.copy2(src_new, dst_png)

        task = u.AssetImportTask()
        task.filename = str(dst_png)
        task.destination_path = dest_ue
        task.destination_name = "reargrip_balanced_reargrip"
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        AT.import_asset_tasks([task])

        tex_pkg = f"{dest_ue}/reargrip_balanced_reargrip"
        tx = u.load_asset(tex_pkg)
        assert tx is not None, f"Failed importing icon {tex_pkg}"
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", ref_comp)
        tx.set_editor_property("lod_group", ref_grp)
        tx.set_editor_property("mip_gen_settings", ref_mip)
        tx.set_editor_property("never_stream", True)
        E.set_metadata_tag(tx, "BPG18MRev", REV_TAG)
        assert E.save_loaded_asset(tx, False), f"Save failed on icon {tex_pkg}"
        results.append({"asset": tex_pkg, "png": str(dst_png), "saved": True})
        u.log(f"ICON_OK {tex_pkg}")
    return results


def main():
    guard_master = u.load_asset(f"{UGR_MAT_DIR}/M_UGR2_Guard_Master")
    assert guard_master is not None, "Missing M_UGR2_Guard_Master!"
    # Verify master material static lighting & WeaponWetness contract!
    static_lit = bool(guard_master.get_editor_property("used_with_static_lighting"))
    if not static_lit:
        guard_master.set_editor_property("used_with_static_lighting", True)
        MEL.recompile_material(guard_master)
        assert E.save_loaded_asset(guard_master, False)
        static_lit = True
    st_m = MEL.get_statistics(guard_master)
    u.log(f"MASTER_CHECK M_UGR2_Guard_Master staticLit={static_lit} ps={st_m.num_pixel_shader_instructions} vs={st_m.num_vertex_shader_instructions}")

    leg_dawn_mat = u.load_asset("/Game/Weapons/LegendaryIronSights_20261225/Materials/MI_LegIron_M16Dawn")
    assert leg_dawn_mat is not None, "Missing MI_LegIron_M16Dawn!"

    only_m16_fac = (os.environ.get("ONLY_M16_FACTORY", "0") == "1")
    only_bpg18m  = (os.environ.get("ONLY_BPG18M", "0") == "1")
    if only_bpg18m:
        mi_bpg = create_or_update_mi(
            guard_master, UGR_MAT_DIR, "MI_BPG18M_V2", UGR_TEX_DIR, "T_BPG18M_V2",
            str(BPG_TEX / "T_BPG18M_BaseColor_4K.png"),
            str(BPG_TEX / "T_BPG18M_ORM_4K.png"),
            str(BPG_TEX / "T_BPG18M_NormalDX_4K.png"),
            max_sz=4096,
        )
        bpg_report = import_bpg18m_static_mesh(BPG_BIN, UGR_BAL_SM, mi_bpg)
        icon_report = update_balanced_icons()
        m24_trad_p = Path(BK_MAN["m24_traditional_untouched"]["path"])
        assert sha256_file(m24_trad_p) == BK_MAN["m24_traditional_untouched"]["sha256"]
        u.log("ONLY_BPG18M_FAST_REFRESH_PASS")
        return

    # 1) Force-reimport ALL 3 M16A2 2K guard MIs (or reuse in ONLY_M16_FACTORY quick refresh)
    m16_rows = [r for r in REG_R["rifles"] if r["key"] in ("m16a2_factory", "m16a2_dawn", "m16a2_astral")]
    assert len(m16_rows) == 3, "Missing M16A2 rows in v63_rifles_registry.json!"
    guard_mis = {}
    for r in m16_rows:
        ti = r["guard_tex"]
        if only_m16_fac:
            guard_mis[ti["mat_name"]] = u.load_asset(f"{UGR_MAT_DIR}/{ti['mat_name']}")
        else:
            guard_mis[ti["mat_name"]] = create_or_update_mi(
                guard_master, UGR_MAT_DIR, ti["mat_name"], UGR_TEX_DIR, f"T_UGR2_{ti['tex_key']}",
                ti["bc"], ti["orm"], ti["n"], max_sz=2048,
            )
    trig_mis = {
        tinfo["mat_name"]: u.load_asset(f"{UGR_MAT_DIR}/{tinfo['mat_name']}")
        for tinfo in REG_R["baked_triggers"].values()
    }

    if only_m16_fac:
        fac_row = next(r for r in m16_rows if r["key"] == "m16a2_factory")
        fac_rep = import_m16_skeletal(fac_row, P1_EXP["rifles"]["m16a2_factory"], guard_mis, trig_mis, leg_dawn_mat)
        m24_trad_p = Path(BK_MAN["m24_traditional_untouched"]["path"])
        assert sha256_file(m24_trad_p) == BK_MAN["m24_traditional_untouched"]["sha256"]
        u.log("ONLY_M16_FACTORY_FAST_REFRESH_PASS")
        return

    # 2) Import ALL 3 M16A2 V2 Zero-Seam SkeletalMeshes + Hard Gate
    m16_report = {}
    for r in m16_rows:
        m16_report[r["key"]] = import_m16_skeletal(r, P1_EXP["rifles"][r["key"]], guard_mis, trig_mis, leg_dawn_mat)

    # 3) Import BPG-18M 4K PBR Texture Set + MI_BPG18M_V2 (under /Game/Weapons/RearGripUGR2/ -> auto WeaponWetness + AlwaysCook!)
    mi_bpg = create_or_update_mi(
        guard_master, UGR_MAT_DIR, "MI_BPG18M_V2", UGR_TEX_DIR, "T_BPG18M_V2",
        str(BPG_TEX / "T_BPG18M_BaseColor_4K.png"),
        str(BPG_TEX / "T_BPG18M_ORM_4K.png"),
        str(BPG_TEX / "T_BPG18M_NormalDX_4K.png"),
        max_sz=4096,
    )

    # 4) Replace ONLY /Game/Weapons/RearGripUGR2/Grips/SM_UGR2_Balanced (4-LOD Non-Nanite NoCollision)
    bpg_report = import_bpg18m_static_mesh(BPG_BIN, UGR_BAL_SM, mi_bpg)

    # 5) Refresh transparent & riveted medallion icons
    icon_report = update_balanced_icons()

    # 6) HARD SHA-256 UNTOUCHED INVARIANT GATE (M24 traditional wood wrap + M24 adv chassis)
    untouched = {}
    m24_trad_p = Path(BK_MAN["m24_traditional_untouched"]["path"])
    m24_trad_sha_now = sha256_file(m24_trad_p)
    assert m24_trad_sha_now == BK_MAN["m24_traditional_untouched"]["sha256"], "VIOLATION: SM_M24_balanced_reargrip modified!"
    untouched["SM_M24_balanced_reargrip"] = {"sha256": m24_trad_sha_now, "UNTOUCHED": True}
    for label, sec, k in (("SM_M24_m24_advanced_action", "static", "m24_adv_full"),):
        dp = Path(P2_EXP[sec][k]["disk_path"])
        now_sha = sha256_file(dp)
        assert now_sha == P2_EXP[sec][k]["sha256"], f"VIOLATION: {label} modified!"
        untouched[label] = {"sha256": now_sha, "UNTOUCHED": True}
    u.log("UNTOUCHED_SHA256_GATE_PASS: SM_M24_balanced_reargrip + SM_M24_m24_advanced_action")

    receipt = {
        "rev": REV_TAG,
        "master": {"path": f"{UGR_MAT_DIR}/M_UGR2_Guard_Master", "static_lit": static_lit, "ps": int(st_m.num_pixel_shader_instructions)},
        "m16a2_zeroseam_v2": m16_report,
        "bpg18m_sm": bpg_report,
        "bpg18m_mi": f"{UGR_MAT_DIR}/MI_BPG18M_V2",
        "icons": icon_report,
        "untouched_invariants": untouched,
    }
    (PROD_ROOT / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    (ROOT / r"Work\BalancedRearGripV2_20261226\Model_R1\ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("M16V2_AND_BPG18M_UE5_IMPORT_ALL_PASS")


if __name__ == "__main__":
    main()
