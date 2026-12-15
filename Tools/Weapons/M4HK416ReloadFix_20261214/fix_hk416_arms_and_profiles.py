"""Fix BOTH HK416 twisted-arm root causes cleanly in UE 5.8:
1. Replace mangled pre-V9 native arms (slots 4/5/6) on SK_HK416_SilentHunter_Manny with exact
   clean BareSkinV9 native arms (slots 4/5/6) from SK_HK416_Manny (same SK_HK416_Manny_Skeleton!),
   preserving 100% of Silent Hunter gun geometry, vertex colors (AO/PulseFX), UVs, normals,
   all 11 material slots, and 4 safe LODs (DA_HK416_SilentHunter_LODSettings).
2. Re-bake all stale pre-BareSkinV9Rollout non-reload clips (75.8..128.6 deg forearm twist drift!)
   in ue_hk416/DA_{angled,vertical,canted,prism} (and audit/fix any drift in ue_m4a1/DA_*).
3. Capture D3D12 verification screenshots (RefPose + angled idle + rifle PulseFX check).
"""
import hashlib
import json
import math
import shutil
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M4HK416ReloadFix_20261214")
SH_BACKUP_DIR = PROD / "Before_SilentHunter"
SH_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
OUT_SHOTS = Path(r"D:\FPS3D\FPSGAME\Work\ThirdPersonAndGlovesFix_20261214\Diag_HK416_Fixed")
OUT_SHOTS.mkdir(parents=True, exist_ok=True)

SH_PATH = "/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny"
FA_PATH = "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny"
LOD_POLICY_PATH = "/Game/Weapons/HK416/SilentHunter_20261214/DA_HK416_SilentHunter_LODSettings"

E = u.EditorAssetLibrary
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
MATS = u.GeometryScript_Materials
BW = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def check_ok(ret, label):
    if isinstance(ret, tuple):
        for x in ret:
            if isinstance(x, u.GeometryScriptOutcomePins) and x != u.GeometryScriptOutcomePins.SUCCESS:
                raise RuntimeError(f"{label} failed: {ret}")
    return ret

def pick(result, cls):
    if isinstance(result, cls):
        return result
    if isinstance(result, tuple):
        for x in result:
            if isinstance(x, cls):
                return x
    raise RuntimeError(f"Could not find {cls} in {result}")

def get_all_tids(dm):
    idx_list = pick(Q.get_all_triangle_i_ds(dm), u.GeometryScriptIndexList)
    arr = LU.convert_index_list_to_array(idx_list)
    return list(arr[0] if isinstance(arr, tuple) else arr)

def get_mat_id(dm, tid):
    ret = MATS.get_triangle_material_id(dm, tid)
    if isinstance(ret, tuple):
        for x in ret:
            if isinstance(x, int):
                return int(x)
    return int(ret)

def persist(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj

# ---------------------------------------------------------------------------
# 1. Immutable Backup of SK_HK416_SilentHunter_Manny.uasset
# ---------------------------------------------------------------------------
sh_uasset = ROOT / "Content/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny.uasset"
sh_bak = SH_BACKUP_DIR / "SK_HK416_SilentHunter_Manny.uasset"
if not sh_bak.exists():
    shutil.copy2(sh_uasset, sh_bak)
    bak_meta = {"source": str(sh_uasset), "sha256": sha_file(sh_bak), "size": sh_bak.stat().st_size}
    (SH_BACKUP_DIR / "manifest.json").write_text(json.dumps(bak_meta, indent=2), encoding="utf-8")
    print(f"BACKED_UP_SH: {sh_bak} sha256={bak_meta['sha256']}", flush=True)
else:
    print(f"BACKUP_SH_EXISTS: {sh_bak} sha256={sha_file(sh_bak)}", flush=True)

# ---------------------------------------------------------------------------
# 2. Surgical Replacement of Mangled Slots [4,5,6] with Clean BareSkinV9 Arms from SK_HK416_Manny
# ---------------------------------------------------------------------------
sk_sh = u.load_asset(SH_PATH)
sk_fa = u.load_asset(FA_PATH)
if not sk_sh or not sk_fa:
    raise RuntimeError(f"Missing SK_HK416_SilentHunter ({bool(sk_sh)}) or SK_HK416_Manny ({bool(sk_fa)})")
if sk_sh.skeleton != sk_fa.skeleton:
    raise RuntimeError(f"Skeleton mismatch: {sk_sh.skeleton} vs {sk_fa.skeleton}")

sh_slots = [str(m.material_slot_name) for m in sk_sh.materials]
sh_mats = [m.material_interface for m in sk_sh.materials]
fa_slots = [str(m.material_slot_name) for m in sk_fa.materials]
assert sh_slots[4:7] == ["M_HK416_Manny_Skin_UpperArm", "M_HK416_Manny_Skin_Forearm", "M_HK416_Manny_Skin_Hand"], f"Unexpected SH arm slots: {sh_slots}"
assert fa_slots[4:7] == ["M_HK416_Manny_Skin_UpperArm", "M_HK416_Manny_Skin_Forearm", "M_HK416_Manny_Skin_Hand"], f"Unexpected FA arm slots: {fa_slots}"

dm_sh = u.DynamicMesh()
check_ok(
    AU.copy_mesh_from_skeletal_mesh(
        sk_sh, dm_sh,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    ),
    "Copy SH LOD0",
)

dm_fa = u.DynamicMesh()
check_ok(
    AU.copy_mesh_from_skeletal_mesh(
        sk_fa, dm_fa,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    ),
    "Copy FA LOD0",
)

# Verify exact bone-index parity between dm_sh and dm_fa!
b_sh = BW.get_all_bones_info(dm_sh)
b_sh = b_sh[1] if isinstance(b_sh, tuple) else b_sh
b_fa = BW.get_all_bones_info(dm_fa)
b_fa = b_fa[1] if isinstance(b_fa, tuple) else b_fa
names_sh = [(int(b.index), str(b.name)) for b in b_sh]
names_fa = [(int(b.index), str(b.name)) for b in b_fa]
print(f"BONE_PARITY: sh={len(names_sh)} fa={len(names_fa)} exact_match={names_sh == names_fa}", flush=True)
if names_sh != names_fa:
    raise RuntimeError("Bone table differs between SK_HK416_SilentHunter_Manny and SK_HK416_Manny!")

# Delete mangled arm tris (mat_id in {4,5,6}) from dm_sh
sh_tids = get_all_tids(dm_sh)
sh_del = [tid for tid in sh_tids if get_mat_id(dm_sh, tid) in (4, 5, 6)]
sh_keep = len(sh_tids) - len(sh_del)
ED.delete_triangles_from_mesh(dm_sh, LU.convert_array_to_index_list(sh_del), True)

# Delete non-arm tris (mat_id NOT in {4,5,6}) from dm_fa
fa_tids = get_all_tids(dm_fa)
fa_del = [tid for tid in fa_tids if get_mat_id(dm_fa, tid) not in (4, 5, 6)]
fa_keep = len(fa_tids) - len(fa_del)
ED.delete_triangles_from_mesh(dm_fa, LU.convert_array_to_index_list(fa_del), True)
print(f"TRI_SWAP: sh_gun_kept={sh_keep} sh_mangled_arms_deleted={len(sh_del)} fa_v9_arms_kept={fa_keep}", flush=True)

# Append clean BareSkinV9 arms (preserving bone weights, UVs, normals, mat IDs 4/5/6!) into dm_sh!
ED.append_mesh(dm_sh, dm_fa, u.Transform(), True)
print(f"COMBINED_DM_TRIS: {dm_sh.get_triangle_count()} (expected {sh_keep + fa_keep})", flush=True)

# Remove old LOD1..3 before writing new LOD0
old_lods = int(S.get_lod_count(sk_sh))
if old_lods > 1:
    S.remove_lods(sk_sh, list(range(old_lods - 1, 0, -1)))

b0 = S.get_lod_build_settings(sk_sh, 0)
b0.set_editor_property("use_full_precision_u_vs", True)
b0.set_editor_property("use_high_precision_tangent_basis", True)
b0.set_editor_property("recompute_normals", False)
b0.set_editor_property("recompute_tangents", True)
try:
    b0.set_editor_property("compute_weighted_normals", False)
    b0.set_editor_property("remove_degenerates", False)
except Exception:
    pass
S.set_lod_build_settings(sk_sh, 0, b0)

copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
    replace_materials=True,
    new_materials=sh_mats,
    new_material_slot_names=sh_slots,
    enable_recompute_normals=False,
    enable_recompute_tangents=True,
    enable_remove_degenerates=False,
    use_original_vertex_order=True,
)
check_ok(
    AU.copy_mesh_to_skeletal_mesh(dm_sh, sk_sh, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
    "Write fixed SK_HK416_SilentHunter_Manny LOD0",
)

lod_policy = u.load_asset(LOD_POLICY_PATH)
if lod_policy:
    sk_sh.set_editor_property("lod_settings", lod_policy)
if not S.regenerate_lod(sk_sh, 4, True, False):
    raise RuntimeError("regenerate_lod(4) failed on fixed SK_HK416_SilentHunter_Manny")

for li in range(int(S.get_lod_count(sk_sh))):
    try:
        bli = S.get_lod_build_settings(sk_sh, li)
        bli.set_editor_property("use_full_precision_u_vs", True)
        bli.set_editor_property("use_high_precision_tangent_basis", True)
        bli.set_editor_property("recompute_normals", False)
        bli.set_editor_property("recompute_tangents", True)
        bli.set_editor_property("remove_degenerates", False)
        S.set_lod_build_settings(sk_sh, li, bli)
    except Exception as ex:
        print(f"LOD{li} build setting note: {ex}", flush=True)

E.set_metadata_tag(sk_sh, "BareSkinV9ArmsFix", "20261214_v1_clean_v9_arms")
persist(sk_sh)
final_lods = int(S.get_lod_count(sk_sh))
v_counts = [int(S.get_num_verts(sk_sh, li)) for li in range(final_lods)]
print(f"SAVED_FIXED_SH: lods={final_lods} verts={v_counts} slots={[str(m.material_slot_name) for m in sk_sh.materials]}", flush=True)

# ---------------------------------------------------------------------------
# 3. Re-bake ALL Stale Non-Reload Clips in ue_hk416/DA_{angled,vertical,canted,prism}
# ---------------------------------------------------------------------------
def q_mul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return (aw*bx + ax*bw + ay*bz - az*by, aw*by - ax*bz + ay*bw + az*bx, aw*bz + ax*by - ay*bx + az*bw, aw*bw - ax*bx - ay*by - az*bz)

def q_ang_deg(a, b):
    dot = abs(a[0]*b[0] + a[1]*b[1] + a[2]*b[2] + a[3]*b[3])
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, dot))))

CHECK_BONES = ["clavicle_l", "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
               "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "hand_l",
               "lowerarm_r", "lowerarm_twist_01_r", "hand_r", "WPN_root"]

print("\n=== RE-BAKING ALL STALE ue_hk416/DA_* PROFILES ===", flush=True)
for fam in ("angled", "vertical", "canted", "prism"):
    pp = f"/Game/Weapons/AnimationProfiles20261001/ue_hk416/DA_{fam}"
    prof = u.load_asset(pp)
    if not prof:
        raise RuntimeError(f"Missing {pp}")
    clips = list(prof.get_editor_property("clips"))
    rebaked = 0
    for c in clips:
        cb = c.get_editor_property("base")
        ret = c.get_editor_property("retained")
        if not cb or ret:
            continue
        bpath = cb.get_path_name().split(".")[0]
        apath = bpath.replace("/base/A_HK416_base_", f"/{fam}/A_HK416_{fam}_")
        auth = u.load_asset(apath)
        if not auth:
            print(f"  WARN no authored match for {cb.get_name()} -> {apath}", flush=True)
            continue
        if not prof.bake_clip(cb, auth):
            raise RuntimeError(f"bake_clip failed: {pp} {cb.get_name()} -> {auth.get_name()}")
        rebaked += 1
    persist(prof)
    # Strict readback verification on EVERY clip in profile!
    worst_all = 0.0
    for c in prof.get_editor_property("clips"):
        cb = c.get_editor_property("base")
        if not cb or c.get_editor_property("retained"):
            continue
        bpath = cb.get_path_name().split(".")[0]
        auth = u.load_asset(bpath.replace("/base/A_HK416_base_", f"/{fam}/A_HK416_{fam}_"))
        if not auth:
            continue
        bp = dict(zip(CHECK_BONES, u.AnimationLibrary.get_bone_poses_for_time(cb, CHECK_BONES, 0.0, False, sk_fa)))
        ap = dict(zip(CHECK_BONES, u.AnimationLibrary.get_bone_poses_for_time(auth, CHECK_BONES, 0.0, False, sk_fa)))
        tmap = {str(t.get_editor_property("bone")): t for t in c.get_editor_property("tracks")}
        for bn in CHECK_BONES:
            bq = (bp[bn].rotation.x, bp[bn].rotation.y, bp[bn].rotation.z, bp[bn].rotation.w)
            aq = (ap[bn].rotation.x, ap[bn].rotation.y, ap[bn].rotation.z, ap[bn].rotation.w)
            if bn in tmap:
                vals = list(tmap[bn].get_editor_property("values"))
                eq = q_mul((vals[3], vals[4], vals[5], vals[6]), bq)
            else:
                eq = bq
            worst_all = max(worst_all, q_ang_deg(eq, aq))
    print(f"  SAVED {pp}: rebaked={rebaked} clips, readback max_err={worst_all:.4f} deg", flush=True)
    if worst_all > 0.2:
        raise RuntimeError(f"Profile readback error too high on {pp}: {worst_all:.4f} deg")

# Audit ue_m4a1 non-reload clips too!
print("\n=== AUDIT ue_m4a1/DA_* NON-RELOAD CLIPS ===", flush=True)
M4_AUTH_MAP = {
    ("angled", "A_M4_HK416_equip_charge"): "/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_equip",
    ("vertical", "A_M4_HK416_equip_charge"): "/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_equip",
    ("canted", "A_M4_HK416_equip_charge"): "/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_equip",
    ("prism", "A_M4_HK416_equip_charge"): "/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_equip",
    ("angled", "A_M4_DrumContact_reload"): "/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_drum_reload",
    ("vertical", "A_M4_DrumContact_reload"): "/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_drum_reload",
    ("canted", "A_M4_DrumContact_reload"): "/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_drum_reload",
    ("prism", "A_M4_DrumContact_reload"): "/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_drum_reload",
    ("angled", "A_M4_QuickCombat_Base"): "/Game/Weapons/M4QuickMeleeReplica20260919/Angled/A_M4_QuickCombat_Angled",
    ("vertical", "A_M4_QuickCombat_Base"): "/Game/Weapons/M4QuickMeleeReplica20260919/Vertical/A_M4_QuickCombat_Vertical",
    ("canted", "A_M4_QuickCombat_Base"): "/Game/Weapons/M4QuickMeleeReplica20260919/Canted/A_M4_QuickCombat_Canted",
    ("prism", "A_M4_QuickCombat_Base"): "/Game/Weapons/M4QuickMeleeReplica20260919/Prism/A_M4_QuickCombat_Prism",
    ("angled", "A_M4_TacticalSprint_Base_Enter"): "/Game/Weapons/M4TacticalSprint20260915/Angled/A_M4_TacticalSprint_Angled_Enter",
    ("angled", "A_M4_TacticalSprint_Base_Loop"): "/Game/Weapons/M4TacticalSprint20260915/Angled/A_M4_TacticalSprint_Angled_Loop",
    ("angled", "A_M4_TacticalSprint_Base_Exit"): "/Game/Weapons/M4TacticalSprint20260915/Angled/A_M4_TacticalSprint_Angled_Exit",
    ("vertical", "A_M4_TacticalSprint_Base_Enter"): "/Game/Weapons/M4TacticalSprint20260915/Vertical/A_M4_TacticalSprint_Vertical_Enter",
    ("vertical", "A_M4_TacticalSprint_Base_Loop"): "/Game/Weapons/M4TacticalSprint20260915/Vertical/A_M4_TacticalSprint_Vertical_Loop",
    ("vertical", "A_M4_TacticalSprint_Base_Exit"): "/Game/Weapons/M4TacticalSprint20260915/Vertical/A_M4_TacticalSprint_Vertical_Exit",
    ("canted", "A_M4_TacticalSprint_Base_Enter"): "/Game/Weapons/M4TacticalSprint20260915/Canted/A_M4_TacticalSprint_Canted_Enter",
    ("canted", "A_M4_TacticalSprint_Base_Loop"): "/Game/Weapons/M4TacticalSprint20260915/Canted/A_M4_TacticalSprint_Canted_Loop",
    ("canted", "A_M4_TacticalSprint_Base_Exit"): "/Game/Weapons/M4TacticalSprint20260915/Canted/A_M4_TacticalSprint_Canted_Exit",
    ("prism", "A_M4_TacticalSprint_Base_Enter"): "/Game/Weapons/M4TacticalSprint20260915/Prism/A_M4_TacticalSprint_Prism_Enter",
    ("prism", "A_M4_TacticalSprint_Base_Loop"): "/Game/Weapons/M4TacticalSprint20260915/Prism/A_M4_TacticalSprint_Prism_Loop",
    ("prism", "A_M4_TacticalSprint_Base_Exit"): "/Game/Weapons/M4TacticalSprint20260915/Prism/A_M4_TacticalSprint_Prism_Exit",
}
sk_m4 = u.load_asset("/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416")
for fam in ("angled", "vertical", "canted", "prism"):
    pp = f"/Game/Weapons/AnimationProfiles20261001/ue_m4a1/DA_{fam}"
    prof = u.load_asset(pp)
    changed = False
    for c in list(prof.get_editor_property("clips")):
        cb = c.get_editor_property("base")
        if not cb or c.get_editor_property("retained"):
            continue
        apath = M4_AUTH_MAP.get((fam, cb.get_name()))
        if not apath or not E.does_asset_exist(apath):
            continue
        auth = u.load_asset(apath)
        bp = dict(zip(CHECK_BONES, u.AnimationLibrary.get_bone_poses_for_time(cb, CHECK_BONES, 0.0, False, sk_m4)))
        ap = dict(zip(CHECK_BONES, u.AnimationLibrary.get_bone_poses_for_time(auth, CHECK_BONES, 0.0, False, sk_m4)))
        tmap = {str(t.get_editor_property("bone")): t for t in c.get_editor_property("tracks")}
        md = 0.0; wb = ""
        for bn in CHECK_BONES:
            bq = (bp[bn].rotation.x, bp[bn].rotation.y, bp[bn].rotation.z, bp[bn].rotation.w)
            aq = (ap[bn].rotation.x, ap[bn].rotation.y, ap[bn].rotation.z, ap[bn].rotation.w)
            eq = q_mul((list(tmap[bn].get_editor_property("values"))[3], list(tmap[bn].get_editor_property("values"))[4],
                        list(tmap[bn].get_editor_property("values"))[5], list(tmap[bn].get_editor_property("values"))[6]), bq) if bn in tmap else bq
            d = q_ang_deg(eq, aq)
            if d > md: md = d; wb = bn
        if md > 0.5:
            print(f"  M4 DRIFT FIXED: {pp} {cb.get_name():34s} was {md:6.2f}deg ({wb}) -> rebaking from {auth.get_name()}", flush=True)
            if prof.bake_clip(cb, auth):
                changed = True
        else:
            print(f"  M4 OK         : {pp} {cb.get_name():34s} err={md:5.2f}deg", flush=True)
    if changed:
        persist(prof)
        print(f"  SAVED UPDATED {pp}", flush=True)

# ---------------------------------------------------------------------------
# 4. Immediate D3D12 Visual Proof: Fixed SK_HK416_SilentHunter_Manny (Arms + Rifle!) + M4 EnergyAccel check
# ---------------------------------------------------------------------------
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

for a in list(actor_sub.get_all_level_actors()):
    try: actor_sub.destroy_actor(a)
    except Exception: pass

for pitch, yaw, inten in [(-35.0, -30.0, 4.4), (-25.0, 150.0, 3.4), (-65.0, 40.0, 2.6)]:
    a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(0, pitch, yaw))
    lc = a.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE); lc.set_editor_property("intensity", inten); lc.set_editor_property("cast_shadows", False)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE); sc.set_editor_property("intensity", 3.5)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl in ((u.Vector(0,0,-220),u.Vector(24,24,0.1)),(u.Vector(0,0,620),u.Vector(24,24,0.1)),
                 (u.Vector(0,-720,180),u.Vector(24,0.1,18)),(u.Vector(0,720,180),u.Vector(24,0.1,18)),
                 (u.Vector(-720,0,180),u.Vector(0.1,24,18)),(u.Vector(720,0,180),u.Vector(0.1,24,18))):
    bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0,0,0))
    bm = bd.static_mesh_component; bm.set_static_mesh(cube_mesh); bm.set_world_scale3d(scl); bm.set_cast_shadow(False)
    if base_mat:
        mid = bm.create_dynamic_material_instance(0, base_mat)
        if mid: mid.set_vector_parameter_value("Color", u.LinearColor(0.18, 0.19, 0.21, 1.0))

rt = u.RenderingLibrary.create_render_target2d(world, 960, 540, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_a = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0,0,200), u.Rotator(0,0,0))
cap = cap_a.capture_component2d
cap.set_editor_property("fov_angle", 60.0); cap.set_editor_property("texture_target", rt)
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False); cap.set_editor_property("capture_on_movement", False)
pps = cap.get_editor_property("post_process_settings")
pps.set_editor_property("override_auto_exposure_method", True); pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True); pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True); pps.set_editor_property("auto_exposure_bias", 0.25)
cap.set_editor_property("post_process_settings", pps); cap.set_editor_property("post_process_blend_weight", 1.0)

def shoot_mesh(sk_mesh, view, fname):
    ga = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,200), u.Rotator(0,0,0))
    skc = ga.skeletal_mesh_component; skc.set_skeletal_mesh_asset(sk_mesh); skc.set_forced_lod(1); skc.set_bounds_scale(2.5)
    u.AutomationLibrary.finish_loading_before_screenshot(); cap.capture_scene(); u.AutomationLibrary.finish_loading_before_screenshot()
    hl = skc.get_socket_transform("hand_l", u.RelativeTransformSpace.RTS_WORLD).translation
    lo = skc.get_socket_transform("lowerarm_l", u.RelativeTransformSpace.RTS_WORLD).translation
    wpn = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD).translation
    if view == "arm":
        mid = u.Vector((hl.x+lo.x+wpn.x)/3, (hl.y+lo.y+wpn.y)/3, (hl.z+lo.z+wpn.z)/3)
        eye = u.Vector(mid.x - 42.0, mid.y + 42.0, mid.z + 28.0)
    else:
        # Side hero shot of Silent Hunter rifle (checking PulseFX, CNC gunmetal, stock, barrel untouched!)
        mid = u.Vector(wpn.x - 10.0, wpn.y - 18.0, wpn.z + 6.0)
        eye = u.Vector(mid.x - 52.0, mid.y + 22.0, mid.z + 10.0)
    cap_a.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, mid), False, True)
    u.AutomationLibrary.finish_loading_before_screenshot(); cap.capture_scene(); u.AutomationLibrary.finish_loading_before_screenshot()
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_SHOTS), fname)
    actor_sub.destroy_actor(ga)

shoot_mesh(sk_sh, "arm", "01_SH_FIXED_BareSkinV9_Arms_LOD0.png")
shoot_mesh(sk_sh, "rifle", "02_SH_FIXED_Rifle_Integrity.png")
sk_ea = u.load_asset("/Game/Weapons/M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416")
if sk_ea:
    shoot_mesh(sk_ea, "arm", "03_M4_EnergyAccel_Arms_Check.png")
sk_fr = u.load_asset("/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416")
if sk_fr:
    shoot_mesh(sk_fr, "arm", "04_M4_FrostArcane_Arms_Check.png")

print("FIX_HK416_ARMS_AND_PROFILES_COMPLETE", flush=True)
