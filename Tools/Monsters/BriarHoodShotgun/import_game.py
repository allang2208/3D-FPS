"""UE 5.8 V4.2 queued FBX importer for BriarHoodShotgun.

Imports SK_BriarHoodShotgun + 13 60Hz root-locked clips into /Game/Monsters/BriarHoodShotgun/,
binds shared BriarHood + OverUnder725 materials (+0 MB new textures), configures 3-level Non-Nanite
SkeletalMesh LODs, and builds anatomical ragdoll physics via PrepareBriarShotgunPhysics.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BUILD_DIR = Path(__file__).resolve().parents[2] / "Build"
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue

# V4.2 mandatory ticket guard BEFORE touching any UE asset.
ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as u

SRC_EXPORT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BriarHoodShotgun\R1\Export")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BriarHoodShotgun\20261229-R1")
GAME_ROOT = "/Game/Monsters/BriarHoodShotgun"

SHARED_MATERIALS = {
    "M_BriarHood":  "/Game/Monsters/BriarHood/Materials/M_BriarHood_BriarHood",
    "AP725_Walnut": "/Game/Weapons/OverUnder725/Materials/M_725_Walnut",
    "AP725_Bluing": "/Game/Weapons/OverUnder725/Materials/M_725_Bluing",
    "AP725_Chase":  "/Game/Weapons/OverUnder725/Materials/M_725_Chase",
    "AP725_Hull":   "/Game/Weapons/OverUnder725/Materials/M_725_Hull",
    "AP725_Brass":  "/Game/Weapons/OverUnder725/Materials/M_725_Brass",
    "AP725_Primer": "/Game/Weapons/OverUnder725/Materials/M_725_Primer",
    "AP725_Steel":  "/Game/Weapons/OverUnder725/Materials/M_725_Steel",
}

CLIPS = [
    "Idle", "Walk", "Run",
    "AimIdle", "FireSingle", "FireDouble", "ReloadEmpty", "MeleeBash",
    "Hit", "Stun", "Knockdown", "GetUp", "Death",
]

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

report = {
    "root": GAME_ROOT,
    "saved": [],
    "slots": [],
    "lod_count": 0,
    "physics_built": False,
    "clips": {},
    "runtime_tested": False,
}


def save_asset(obj):
    if not obj or not obj.get_path_name().startswith(GAME_ROOT + "/"):
        raise RuntimeError(f"Refusing to save outside {GAME_ROOT}: {obj}")
    if not EAL.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    report["saved"].append(obj.get_path_name())
    print("BRIAR_SHOTGUN SAVED", obj.get_path_name(), flush=True)


def make_fbx_options(is_mesh: bool, skeleton=None):
    o = u.FbxImportUI()
    o.automated_import_should_detect_type = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH if is_mesh else u.FBXImportType.FBXIT_ANIMATION
    o.import_mesh = is_mesh
    o.import_as_skeletal = is_mesh
    o.import_animations = not is_mesh
    o.import_textures = False
    o.import_materials = False
    o.create_physics_asset = is_mesh
    if skeleton is not None:
        o.skeleton = skeleton
    cfg = o.skeletal_mesh_import_data if is_mesh else o.anim_sequence_import_data
    for k, v in dict(convert_scene=True, convert_scene_unit=True, import_uniform_scale=1.0).items():
        cfg.set_editor_property(k, v)
    if is_mesh:
        cfg.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        cfg.set_editor_property("use_t0_as_ref_pose", False)
    else:
        cfg.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        cfg.set_editor_property("use_default_sample_rate", False)
        cfg.set_editor_property("custom_sample_rate", 60)
        cfg.set_editor_property("remove_redundant_keys", False)
        cfg.set_editor_property("import_bone_tracks", True)
    return o


def import_fbx(file_path: Path, subfolder: str, options):
    if not file_path.exists():
        raise FileNotFoundError(str(file_path))
    dest = f"{GAME_ROOT}/{subfolder}" if subfolder else GAME_ROOT
    name = file_path.stem
    task = u.AssetImportTask()
    task.filename = str(file_path)
    task.destination_path = dest
    task.destination_name = name
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.replace_existing_settings = True
    task.options = options
    AT.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Empty FBX import: {file_path}")
    obj = u.load_asset(f"{dest}/{name}")
    if not obj:
        raise RuntimeError(f"Missing imported asset: {dest}/{name}")
    return obj


def ensure_lod_policy():
    pol_path = f"{GAME_ROOT}/DA_BriarHoodShotgun_LOD"
    if EAL.does_asset_exist(pol_path):
        pol = u.load_asset(pol_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        pol = AT.create_asset("DA_BriarHoodShotgun_LOD", GAME_ROOT, u.SkeletalMeshLODSettings, factory)
    groups = []
    for frac, screen in ((1.0, 1.0), (0.53, 0.35), (0.26, 0.14)):
        g = u.SkeletalMeshLODGroupSettings()
        red = g.get_editor_property("reduction_settings")
        for k, v in dict(
            base_lod=0,
            num_of_triangles_percentage=frac,
            num_of_vert_percentage=frac,
            max_bones_per_vertex=8,
            enforce_bone_boundaries=True,
            merge_coincident_vert_bones=False,
            welding_threshold=0.0,
            recalc_normals=False,
            lock_edges=True,
        ).items():
            red.set_editor_property(k, v)
        g.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
        g.set_editor_property("reduction_settings", red)
        groups.append(g)
    pol.set_editor_property("lod_groups", groups)
    save_asset(pol)
    return pol


def main():
    for folder in ("", "/Animations"):
        EAL.make_directory(GAME_ROOT + folder)

    # Pre-verify all 8 shared materials exist before importing anything
    resolved_mats = {}
    for slot_key, mat_path in SHARED_MATERIALS.items():
        mat = u.load_asset(mat_path)
        if not mat:
            raise RuntimeError(f"Missing shared material: {mat_path}")
        resolved_mats[slot_key] = mat

    # 1. Import SK_BriarHoodShotgun
    sk = import_fbx(SRC_EXPORT / "SK_BriarHoodShotgun.fbx", "", make_fbx_options(True))
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    # 2. Rebind all 8 slots directly to existing BriarHood + OverUnder725 materials
    new_slots = u.Array(u.SkeletalMaterial)
    for sl in sk.get_editor_property("materials"):
        raw_name = str(sl.material_slot_name)
        clean = re.sub(r"[._]\d{3}$", "", raw_name)
        matched = next((k for k in resolved_mats if clean == k or k in clean), None)
        if not matched:
            raise RuntimeError(f"Unrecognized material slot: {raw_name} (clean={clean})")
        sl.set_editor_property("material_interface", resolved_mats[matched])
        sl.set_editor_property("material_slot_name", matched)
        new_slots.append(sl)
        report["slots"].append([matched, resolved_mats[matched].get_path_name()])
    if len(new_slots) != 8:
        raise RuntimeError(f"Expected 8 material slots, got {len(new_slots)}")
    sk.set_editor_property("materials", new_slots)

    # 3. Non-Nanite SkeletalMesh + persistent USkeletalMeshLODSettings + 3-level LOD generation
    nanite = sk.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    sk.set_editor_property("nanite_settings", nanite)

    lod_policy = ensure_lod_policy()
    sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    bs = sub.get_lod_build_settings(sk, 0)
    bs.recompute_normals = False
    bs.use_full_precision_u_vs = True
    sub.set_lod_build_settings(sk, 0, bs)
    sk.set_editor_property("lod_settings", lod_policy)
    if sub.regenerate_lod(sk, 3, True, False):
        report["lod_count"] = int(sub.get_lod_count(sk))
    else:
        report["lod_count"] = int(sub.get_lod_count(sk))
        print("BRIAR_SHOTGUN WARN: regenerate_lod returned False", flush=True)
    report["lod_settings"] = lod_policy.get_path_name()

    # 4. Build anatomical humanoid + independent 725 ragdoll PhysicsAsset
    if not u.BriarHoodShotgunMonster.prepare_briar_shotgun_physics(sk):
        raise RuntimeError("ABriarHoodShotgunMonster::PrepareBriarShotgunPhysics returned False")
    report["physics_built"] = True

    skeleton = sk.get_editor_property("skeleton")
    pa = sk.get_editor_property("physics_asset")
    if pa:
        save_asset(pa)
    save_asset(skeleton)
    save_asset(sk)

    # 5. Import all 13 60Hz root-locked animations
    for cname in CLIPS:
        clip = import_fbx(
            SRC_EXPORT / f"A_BriarHoodShotgun_{cname}.fbx",
            "Animations",
            make_fbx_options(False, skeleton=skeleton),
        )
        clip.set_editor_property("enable_root_motion", False)
        clip.set_editor_property("force_root_lock", True)
        try:
            clip.set_preview_mesh(sk)
        except AttributeError:
            pass
        save_asset(clip)
        report["clips"][cname] = round(float(clip.get_play_length()), 4)

    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    (RECEIPT_DIR / "import.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("BRIAR_SHOTGUN IMPORT FINISHED", flush=True)


if __name__ == "__main__":
    main()
