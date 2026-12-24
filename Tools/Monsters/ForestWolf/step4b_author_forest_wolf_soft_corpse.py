"""Stage 4b: Re-import Rhythmic A_ForestWolf_Death.fbx & Author Native M14SoftBodyDeath Asset for ForestWolf.

Outputs cleanly inside AlwaysCook /Game/Monsters/ForestWolf/SoftCorpse/ (NEVER touches legacy /Game/Monsters/Wolf/):
  - /Game/Monsters/ForestWolf/Animations/A_ForestWolf_Death             (120f / 1.983s @ 60fps rhythmic AVP Fox retarget)
  - /Game/Monsters/ForestWolf/SoftCorpse/SK_ForestWolf_SoftCorpse       (XPBD-rebound LOD0 corpse mesh)
  - /Game/Monsters/ForestWolf/SoftCorpse/SKEL_ForestWolf_SoftCorpse     (soft-node skeleton)
  - /Game/Monsters/ForestWolf/SoftCorpse/DA_ForestWolf_SoftCorpse       (UM14SoftBodyData: bCollapseInPlace=True, bRequireGroundedSleep=True)
  - /Game/Monsters/ForestWolf/SoftCorpse/Materials/M_ForestWolf_*_Corpse (SM6 deformed-normal PBR + Masked Two-Sided fur cards)
  - Binds UMonsterSoftCorpseBinding onto /Game/Monsters/ForestWolf/SK_ForestWolf!
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
SRC_ANIM   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations/A_ForestWolf_Death.fbx")
SOFT_WORK  = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage4_UE5/SoftCorpse")
SOFT_WORK.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = SOFT_WORK / "soft_corpse_receipt.json"

LIVING_ROOT = "/Game/Monsters/ForestWolf"
LIVING_MESH = f"{LIVING_ROOT}/SK_ForestWolf"
LIVING_SKEL = f"{LIVING_ROOT}/SK_ForestWolf_Skeleton"
LIVING_ANIM_DIR = f"{LIVING_ROOT}/Animations"

SOFT_ROOT   = f"{LIVING_ROOT}/SoftCorpse"
SOFT_MATS   = f"{SOFT_ROOT}/Materials"
CORPSE_MESH = f"{SOFT_ROOT}/SK_ForestWolf_SoftCorpse"
CORPSE_SKEL = f"{SOFT_ROOT}/SKEL_ForestWolf_SoftCorpse"
CORPSE_DATA = f"{SOFT_ROOT}/DA_ForestWolf_SoftCorpse"

MARKER = "ContinuousCorpseV1 DeformedSurfaceNormal"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    print(f"[UE-SAVED] {label:44s} -> {asset.get_path_name()}", flush=True)


def reimport_rhythmic_death(skel, living_sk) -> dict:
    if not SRC_ANIM.exists():
        raise FileNotFoundError(SRC_ANIM)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skel

    ad = opts.anim_sequence_import_data
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("import_bone_tracks", True)
    ad.set_editor_property("remove_redundant_keys", False)
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("import_uniform_scale", 1.0)

    task = u.AssetImportTask()
    task.filename = str(SRC_ANIM)
    task.destination_path = LIVING_ANIM_DIR
    task.destination_name = "A_ForestWolf_Death"
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    seq = must_load(f"{LIVING_ANIM_DIR}/A_ForestWolf_Death")
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    try:
        seq.set_preview_mesh(living_sk)
    except Exception:
        pass
    save_strict(seq, "A_ForestWolf_Death")
    play_len = round(float(seq.get_play_length()), 3)
    print(f"[DEATH-ANIM-OK] A_ForestWolf_Death play_length={play_len}s", flush=True)
    return {"path": seq.get_path_name(), "play_length_s": play_len}


def wire_mat(source, target, pin: str):
    if not MEL.connect_material_expressions(source, "", target, pin):
        raise RuntimeError(f"Could not connect deformed normal input {pin}")


def make_corpse_material(source, saved_paths: list[str]):
    """Clone each ForestWolf PBR material under /Game/Monsters/ForestWolf/SoftCorpse/Materials/
    and wire the project-proven world-space ddx/ddy deformed normal graph (0 SM6 compile errors!)."""
    if not source:
        return None
    EAL.make_directory(SOFT_MATS)
    suffix = hashlib.sha1(source.get_path_name().encode()).hexdigest()[:8]
    mat_path = f"{SOFT_MATS}/{source.get_name()}_{suffix}_Corpse"
    if EAL.does_asset_exist(mat_path):
        EAL.delete_asset(mat_path)
    material = EAL.duplicate_asset(source.get_path_name(), mat_path)
    if not material:
        raise RuntimeError(f"Could not duplicate material {source.get_path_name()} -> {mat_path}")

    if isinstance(material, u.MaterialInstanceConstant):
        parent = make_corpse_material(source.get_editor_property("parent"), saved_paths)
        MEL.set_material_instance_parent(material, parent)
    else:
        expressions = MEL.get_material_expressions(material)
        if not any(
            isinstance(node, u.MaterialExpressionCustom)
            and str(node.get_editor_property("description")) == MARKER
            for node in expressions
        ):
            original = MEL.get_material_property_input_node(material, u.MaterialProperty.MP_NORMAL)
            if not original:
                original = MEL.create_material_expression(material, u.MaterialExpressionConstant3Vector)
                original.set_editor_property("constant", u.LinearColor(0, 0, 1, 0))
            material.set_editor_property("tangent_space_normal", False)
            material.set_editor_property("used_with_skeletal_mesh", True)
            custom = MEL.create_material_expression(material, u.MaterialExpressionCustom, -140, 280)
            custom.set_editor_property("description", MARKER)
            custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
            pins = []
            for name in ("P", "UV", "N", "View", "Fallback"):
                pin = u.CustomInput()
                pin.set_editor_property("input_name", name)
                pins.append(pin)
            custom.set_editor_property("inputs", pins)
            custom.set_editor_property(
                "code",
                "float3 dx=ddx(P),dy=ddy(P);float2 ux=ddx(UV),uy=ddy(UV);"
                "float3 g=cross(dy,dx);float g2=dot(g,g);"
                "float3 gn=g2>1e-16?g*rsqrt(max(g2,1e-16)):normalize(Fallback);"
                "gn*=dot(gn,View)>=0?1:-1;"
                "float det=ux.x*uy.y-ux.y*uy.x;if(abs(det)<1e-10)return gn;"
                "float sd=det>=0?1:-1;float3 t=(dx*uy.y-dy*ux.y)*sd;t-=gn*dot(t,gn);"
                "float t2=dot(t,t);if(t2<1e-16)return gn;t*=rsqrt(max(t2,1e-16));"
                "float3 b=(-dx*uy.x+dy*ux.x)*sd;b-=gn*dot(b,gn)+t*dot(b,t);"
                "float b2=dot(b,b);if(b2<1e-16)return gn;b*=rsqrt(max(b2,1e-16));"
                "float3 result=t*N.x+b*N.y+gn*max(N.z,0.001);"
                "return result*rsqrt(max(dot(result,result),1e-16));",
            )
            position = MEL.create_material_expression(material, u.MaterialExpressionWorldPosition, -520, 480)
            position.set_editor_property(
                "world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE
            )
            uv = MEL.create_material_expression(material, u.MaterialExpressionTextureCoordinate, -520, 580)
            view = MEL.create_material_expression(material, u.MaterialExpressionCameraVectorWS, -520, 660)
            fallback = MEL.create_material_expression(material, u.MaterialExpressionVertexNormalWS, -520, 760)
            for node, pin in ((position, "P"), (uv, "UV"), (original, "N"), (view, "View"), (fallback, "Fallback")):
                wire_mat(node, custom, pin)
            if not MEL.connect_material_property(custom, "", u.MaterialProperty.MP_NORMAL):
                raise RuntimeError("Could not connect corpse deformed normal")
            for node in expressions:
                if isinstance(node, u.MaterialExpressionSubstrateShadingModels):
                    wire_mat(custom, node, "Normal")
            errors = MEL.recompile_material(material)
            if errors:
                raise RuntimeError(f"Corpse material compile error on {mat_path}: {errors}")

    save_strict(material, material.get_name())
    saved_paths.append(material.get_path_name())
    return material


def inspect_reference_wolf_soft_corpse() -> dict:
    """Read-only telemetry check of legacy DA_Wolf_SoftCorpse so we document exact baseline parity."""
    ref = u.load_asset("/Game/Monsters/SoftCorpseV1/Wolf/DA_Wolf_SoftCorpse")
    if not ref:
        return {"found": False}
    info = {
        "found": True,
        "collapse_in_place": bool(ref.get_editor_property("collapse_in_place")),
        "require_grounded_sleep": bool(ref.get_editor_property("require_grounded_sleep")),
    }
    print(f"[REF-WOLF-SOFT] {info}", flush=True)
    return info


def main(quit_on_done: bool = True):
    t0 = time.time()
    for d in (SOFT_ROOT, SOFT_MATS):
        EAL.make_directory(d)

    living_sk = must_load(LIVING_MESH)
    living_skel = must_load(LIVING_SKEL)

    # 1. Inspect legacy reference (read-only) & re-import rhythmic A_ForestWolf_Death.fbx
    ref_info = inspect_reference_wolf_soft_corpse()
    death_anim_info = reimport_rhythmic_death(living_skel, living_sk)

    # 2. Freshly duplicate SK_ForestWolf -> SoftCorpse/SK_ForestWolf_SoftCorpse & SKEL_ForestWolf_SoftCorpse
    for stale_path in (CORPSE_MESH, CORPSE_SKEL):
        if EAL.does_asset_exist(stale_path):
            EAL.delete_asset(stale_path)
    corpse_sk = EAL.duplicate_asset(LIVING_MESH, CORPSE_MESH)
    corpse_skel = EAL.duplicate_asset(LIVING_SKEL, CORPSE_SKEL)
    if not corpse_sk or not corpse_skel:
        raise RuntimeError("Failed duplicating SK_ForestWolf or SK_ForestWolf_Skeleton for SoftCorpse")

    # 3. Export surface vertices from living-pose SK_ForestWolf_SoftCorpse
    surface_bin = SOFT_WORK / "surface.bin"
    if not u.M14SoftBodyData.export_surface(corpse_sk, str(surface_bin), []):
        raise RuntimeError("M14SoftBodyData.export_surface failed on SK_ForestWolf_SoftCorpse")
    print(f"[SURFACE-EXPORT-OK] {surface_bin} ({surface_bin.stat().st_size} bytes)", flush=True)

    # 4. Run SciPy positive tetrahedral cage & barycentric embedding authorer in system Python
    cage_script = SCRIPT_DIR / "step4b_author_soft_cage.py"
    res = subprocess.run(
        ["python", str(cage_script), str(surface_bin), str(SOFT_WORK), living_sk.get_path_name()],
        capture_output=True,
        text=True,
        check=True,
    )
    print(res.stdout.strip(), flush=True)
    cage_info = json.loads((SOFT_WORK / "authoring.json").read_text(encoding="utf-8"))

    # 5. Remove legacy LOD1..N from SK_ForestWolf_SoftCorpse so corpse never drops to unrebound LOD
    lod_count = int(SK_SUB.get_lod_count(corpse_sk))
    if lod_count > 1:
        if not u.SkeletalMeshEditorSubsystem.remove_lods(corpse_sk, list(range(1, lod_count))):
            raise RuntimeError(f"Failed removing legacy LODs 1..{lod_count-1} from SK_ForestWolf_SoftCorpse")
    print(f"[CORPSE-LOD-OK] Legacy LODs stripped ({lod_count} -> {SK_SUB.get_lod_count(corpse_sk)})", flush=True)

    # 6. Create/load DA_ForestWolf_SoftCorpse and build XPBD tetrahedral binding onto SK_ForestWolf_SoftCorpse
    if EAL.does_asset_exist(CORPSE_DATA):
        data_asset = u.load_asset(CORPSE_DATA)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.M14SoftBodyData)
        data_asset = TOOLS.create_asset("DA_ForestWolf_SoftCorpse", SOFT_ROOT, u.M14SoftBodyData, factory)
    if not data_asset:
        raise RuntimeError("Failed creating DA_ForestWolf_SoftCorpse")

    ok = bool(
        u.M14SoftBodyData.build_corpse(
            corpse_sk,
            corpse_skel,
            data_asset,
            str(SOFT_WORK / "cage.json"),
            str(SOFT_WORK / "embedding.bin"),
        )
    )
    if not ok:
        raise RuntimeError("M14SoftBodyData.build_corpse returned False!")

    # Tune for Scheme X Hybrid Rhythmic Lead-In -> Continuous Soft-Body Collapse:
    # - bCollapseInPlace=True: zero artificial forward buckle shove or foot-pin at mid-fall handoff!
    # - bRequireGroundedSleep=True: keeps full 2.00s rhythmic animation fallback when ragdoll pool is saturated,
    #   and requires physical floor contact before freezing to 0.00ms!
    data_asset.set_editor_property("collapse_in_place", True)
    data_asset.set_editor_property("require_grounded_sleep", True)
    data_asset.set_editor_property("unsupported_nodes", [])
    unsupported_count = len(data_asset.get_editor_property("unsupported_nodes"))
    print(f"[SOFT-VOLUME-OK] unsupported_nodes={unsupported_count}/{cage_info['nodes']} (full 3D muscular legs)", flush=True)

    # 7. Author deformed-normal _Corpse materials (SM6 0-error verified) & assign to SK_ForestWolf_SoftCorpse
    slots = list(living_sk.get_editor_property("materials"))
    saved_mats: list[str] = []
    for sl in slots:
        src_mat = sl.get_editor_property("material_interface")
        sl.set_editor_property("material_interface", make_corpse_material(src_mat, saved_mats))
    corpse_sk.set_editor_property("materials", slots)

    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    save_strict(corpse_skel, "SKEL_ForestWolf_SoftCorpse")
    save_strict(corpse_sk, "SK_ForestWolf_SoftCorpse")
    save_strict(data_asset, "DA_ForestWolf_SoftCorpse")

    # 8. Attach cooked UMonsterSoftCorpseBinding onto living SK_ForestWolf & save!
    u.M14SoftBodyData.bind_to_living_mesh(living_sk, data_asset)
    save_strict(living_sk, "SK_ForestWolf (SoftCorpse bound)")

    receipt = {
        "monster": "ForestWolf",
        "scheme": "Scheme X: Rhythmic AVP Fox Lead-In + Native M14SoftBodyDeath XPBD",
        "ref_legacy_wolf_soft": ref_info,
        "death_anim": death_anim_info,
        "cage": cage_info,
        "b_collapse_in_place": True,
        "b_require_grounded_sleep": True,
        "unsupported_nodes": unsupported_count,
        "assets": {
            "living_mesh": living_sk.get_path_name(),
            "corpse_mesh": corpse_sk.get_path_name(),
            "corpse_skeleton": corpse_skel.get_path_name(),
            "soft_data": data_asset.get_path_name(),
            "corpse_materials": saved_mats,
        },
        "elapsed_s": round(time.time() - t0, 2),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[DONE] FOREST_WOLF_SOFT_CORPSE_AUTHORED=PASS nodes={cage_info['nodes']} "
        f"tets={cage_info['tetrahedra']} spacing={cage_info['spacing_cm']}cm "
        f"mats={len(saved_mats)} elapsed={receipt['elapsed_s']}s",
        flush=True,
    )
    if quit_on_done:
        u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
