"""Headless UE 5.8 Asset & Shader Importer for Dual-Phase Boss 「魔晶构造体 (MagicCrystalConstruct)」.

Reuses approved project crystal & basalt rock materials (+0 MB crystal/rock texture VRAM!):
  - Mat_BlueCrystal -> /Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal
  - Mat_HostRock    -> /Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock
  - Orbiting Motes  -> /Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_AuraMote

Creates 2 zero-texture procedural SM6 materials (+0 MB VRAM, EyeAdaptationInverse night-safe):
  - M_MagicCrystalConstruct_VortexCore   (deep recessed misty swirling sapphire energy core)
  - M_MagicCrystalConstruct_EtherealAura (orbiting translucent ethereal blue glow veil)

Imports into /Game/Monsters/MineZombies/MagicCrystalConstruct/ (covered by AlwaysCook /Game/Monsters/MineZombies):
  - Meshes/SM_MagicCrystalConstruct_Phase1Mound (+ LOD1/LOD2, Non-Nanite, VC=REPLACE)
  - Meshes/SK_MagicCrystalConstruct_Phase2 (+ LOD1/LOD2, Skeleton, PhysicsAsset, VC=REPLACE)
  - Props/SM_MagicCrystalConstruct_Debris_{01..04} (+ LOD1, Non-Nanite, VC=REPLACE)
  - VFX/SM_MagicCrystalConstruct_Phase1Aura, SM_MagicCrystalConstruct_Phase2Aura
  - Animations/A_Construct_{Idle,Move,Phase2Emerge,Slam,Volley,Pulse,Hit,Stagger,Death} (9x 60fps)

Run:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "D:/FPS3D/FPSGAME/FPSGAME.uproject" ^
      -run=pythonscript -script="D:/FPS3D/FPSGAME/Tools/Monsters/MagicCrystalConstruct/import_construct_ue5.py" ^
      -unattended -nop4 -nosplash -nullrhi -stdout -ExecCmds="Interchange.FeatureFlags.Import.FBX 0"
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalConstruct")
P1_DIR     = SRC_ROOT / "Exports" / "Phase1"
P2_DIR     = SRC_ROOT / "Exports" / "Phase2"
PROP_DIR   = SRC_ROOT / "Exports" / "Props"
VFX_DIR    = SRC_ROOT / "Exports" / "VFX"
ANIM_DIR   = SRC_ROOT / "Exports" / "Animations"
PROD_DIR   = Path(r"F:\FPSGAMEData\ArtProduction\MagicCrystalConstruct\V1_20261209")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt.json"

DEST_ROOT    = "/Game/Monsters/MineZombies/MagicCrystalConstruct"
CRYSTAL_MAT  = "/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal"
HOSTROCK_MAT = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock"
AURAMOTE_MAT = "/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_AuraMote"

# Ensure classic FBX importer path so VC=REPLACE, LODs, BindPose, and PhysicsAsset match project standard!
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL   = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL   = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}: {asset.get_path_name() if asset else None}")
    u.log_warning(f"[SAVED] {label} -> {asset.get_path_name()}")


def node(mat, cls, x: int, y: int, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def wire(src, dst, dst_pin: str = "", src_pin: str = ""):
    MEL.connect_material_expressions(src, src_pin, dst, dst_pin)


# ---------------------------------------------------------------------------
# 1. Procedural Zero-VRAM SM6 Materials (VortexCore + EtherealAura)
# ---------------------------------------------------------------------------
VORTEX_CORE_HLSL = r'''
// Photorealistic Recessed Misty Sapphire Mana Vortex Core (AgX-calibrated, EyeAdaptationInverse safe!)
float2 centered = (UV0 - float2(0.5, 0.5)) * 2.0;
float r = length(centered);
float ang = atan2(centered.y, centered.x);

// Logarithmic inward-pulling spiral arms + multi-octave soft mist turbulence
float spiral1 = sin(ang * 3.0 + r * 7.8 - TimeSec * 2.65);
float spiral2 = sin(ang * 5.0 - r * 11.2 - TimeSec * 1.90 + 1.4);
float mist = 0.5 + 0.5 * (0.62 * spiral1 + 0.38 * spiral2);
float wisps = pow(saturate(mist), 1.45);

// Soft radial core profile: concentrated cool ice-blue eye fading organically into abyssal sapphire mist
float eye   = exp(-r * r * 5.4);
float body  = exp(-r * r * 2.1);
float edgeF = saturate(1.0 - smoothstep(0.52, 0.98, r));

// World-space view softness so grazing edges of the recessed core lens never look like a flat plastic ball
float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float viewSoft = pow(saturate(abs(dot(N, V))), 0.65);

float pulse = 0.86 + 0.14 * sin(TimeSec * 2.8 + r * 3.2);
float expGuard = clamp(EyeInv.x, 0.36, 1.50);

float3 deepSapphire = float3(0.025, 0.16, 0.62);
float3 mistCerulean = float3(0.14,  0.54, 0.96);
float3 coreIce      = float3(0.46,  0.84, 1.00);

float3 col = lerp(deepSapphire, mistCerulean, saturate(body * 0.65 + wisps * 0.55));
col = lerp(col, coreIce, saturate(eye * 0.82 + eye * wisps * 0.35));

OutAlpha = saturate((body * 0.72 + wisps * 0.38 * edgeF + eye * 0.55) * edgeF * viewSoft);
return col * (0.48 + 0.72 * body + 0.85 * eye + 0.42 * wisps) * pulse * max(0.0, CoreIntensity) * expGuard;
'''

ETHEREAL_AURA_HLSL = r'''
// Realistic Orbiting Ethereal Blue Glow Veil ("环绕蓝色幽光", EyeAdaptationInverse night-safe, zero neon glare!)
float u = UV0.x;
float v = UV0.y;

// Soft feathering at ribbon width edges & longitudinal tips
float edgeV = pow(saturate(sin(v * 3.14159265)), 2.2);
float edgeU = pow(saturate(sin(u * 3.14159265)), 1.35);

// Flowing multi-harmonic wispy filaments drifting gently upward & around the Boss
float flow1 = 0.5 + 0.5 * sin(u * 18.85 - TimeSec * 1.65 + v * 5.2 + P.z * 0.025);
float flow2 = 0.5 + 0.5 * sin(u * 31.41 - TimeSec * 2.55 - v * 7.4 + P.x * 0.030);
float wisp  = pow(saturate(flow1 * 0.62 + flow2 * 0.38), 1.85);

// View-angle grazing softness so curved aura ribbons blend seamlessly without hard polygon silhouettes
float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float ndotv = abs(dot(N, V));
float softAngle = smoothstep(0.06, 0.48, ndotv) * (1.0 - smoothstep(0.86, 1.0, ndotv) * 0.35);

float breath   = 0.78 + 0.22 * sin(TimeSec * 1.9 + P.z * 0.018);
float expGuard = clamp(EyeInv.x, 0.35, 1.48);

float3 outerSapphire = float3(0.035, 0.24, 0.88);
float3 innerIce      = float3(0.24,  0.68, 1.00);
float3 col = lerp(outerSapphire, innerIce, saturate(wisp * 0.78 + edgeV * 0.22));

float strength = edgeV * edgeU * (0.20 + 0.80 * wisp) * softAngle * breath;
OutAlpha = saturate(strength * 0.85);
return col * strength * max(0.0, AuraIntensity) * expGuard;
'''


def build_vortex_core_material():
    mat_dir = f"{DEST_ROOT}/Materials"
    EAL.make_directory(mat_dir)
    mpath = f"{mat_dir}/M_MagicCrystalConstruct_VortexCore"
    mat = EAL.load_asset(mpath) if EAL.does_asset_exist(mpath) else TOOLS.create_asset(
        "M_MagicCrystalConstruct_VortexCore", mat_dir, u.Material, u.MaterialFactoryNew()
    )
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    MEL.delete_all_material_expressions(mat)

    e_uv   = node(mat, u.MaterialExpressionTextureCoordinate, -780, -240, coordinate_index=0)
    e_pos  = node(mat, u.MaterialExpressionWorldPosition, -780, -140)
    e_cam  = node(mat, u.MaterialExpressionCameraPositionWS, -780, -40)
    e_nrm  = node(mat, u.MaterialExpressionVertexNormalWS, -780, 60)
    e_time = node(mat, u.MaterialExpressionTime, -780, 160)
    e_eye  = node(mat, u.MaterialExpressionEyeAdaptationInverse, -780, 260)
    e_int  = node(mat, u.MaterialExpressionScalarParameter, -780, 360)
    e_int.set_editor_property("parameter_name", "CoreIntensity")
    e_int.set_editor_property("default_value", 1.35)

    cust = node(mat, u.MaterialExpressionCustom, -260, 40)
    cust.set_editor_property("desc", "Construct_MistySapphireVortexCore")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", VORTEX_CORE_HLSL)
    ins = []
    for nm in ("UV0", "P", "Cam", "N_ws", "TimeSec", "EyeInv", "CoreIntensity"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "OutAlpha")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [co])

    wire(e_uv, cust, "UV0"); wire(e_pos, cust, "P"); wire(e_cam, cust, "Cam")
    wire(e_nrm, cust, "N_ws"); wire(e_time, cust, "TimeSec"); wire(e_eye, cust, "EyeInv")
    wire(e_int, cust, "CoreIntensity")

    MEL.connect_material_property(cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(cust, "OutAlpha", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_strict(mat, "M_MagicCrystalConstruct_VortexCore")
    return mat


def build_ethereal_aura_material():
    mat_dir = f"{DEST_ROOT}/Materials"
    EAL.make_directory(mat_dir)
    mpath = f"{mat_dir}/M_MagicCrystalConstruct_EtherealAura"
    mat = EAL.load_asset(mpath) if EAL.does_asset_exist(mpath) else TOOLS.create_asset(
        "M_MagicCrystalConstruct_EtherealAura", mat_dir, u.Material, u.MaterialFactoryNew()
    )
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    MEL.delete_all_material_expressions(mat)

    e_uv   = node(mat, u.MaterialExpressionTextureCoordinate, -780, -240, coordinate_index=0)
    e_pos  = node(mat, u.MaterialExpressionWorldPosition, -780, -140)
    e_cam  = node(mat, u.MaterialExpressionCameraPositionWS, -780, -40)
    e_nrm  = node(mat, u.MaterialExpressionVertexNormalWS, -780, 60)
    e_time = node(mat, u.MaterialExpressionTime, -780, 160)
    e_eye  = node(mat, u.MaterialExpressionEyeAdaptationInverse, -780, 260)
    e_int  = node(mat, u.MaterialExpressionScalarParameter, -780, 360)
    e_int.set_editor_property("parameter_name", "AuraIntensity")
    e_int.set_editor_property("default_value", 0.95)

    cust = node(mat, u.MaterialExpressionCustom, -260, 40)
    cust.set_editor_property("desc", "Construct_EtherealBlueAuraVeil")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", ETHEREAL_AURA_HLSL)
    ins = []
    for nm in ("UV0", "P", "Cam", "N_ws", "TimeSec", "EyeInv", "AuraIntensity"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "OutAlpha")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [co])

    wire(e_uv, cust, "UV0"); wire(e_pos, cust, "P"); wire(e_cam, cust, "Cam")
    wire(e_nrm, cust, "N_ws"); wire(e_time, cust, "TimeSec"); wire(e_eye, cust, "EyeInv")
    wire(e_int, cust, "AuraIntensity")

    MEL.connect_material_property(cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(cust, "OutAlpha", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_strict(mat, "M_MagicCrystalConstruct_EtherealAura")
    return mat


# ---------------------------------------------------------------------------
# 2. StaticMesh & Explicit LOD Importer (Non-Nanite, VC=REPLACE, Explicit Tangents)
# ---------------------------------------------------------------------------
def import_static_mesh_with_lods(
    dest_dir: str,
    asset_name: str,
    lod0_fbx: Path,
    extra_lods: list[tuple[int, Path]],
    slot_map: dict[str, object],
    gen_collision: bool = True,
) -> dict:
    EAL.make_directory(dest_dir)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False

    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.auto_generate_collision = gen_collision
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE

    t = u.AssetImportTask()
    t.filename = str(lod0_fbx)
    t.destination_name = asset_name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = must_load(f"{dest_dir}/{asset_name}")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Expected StaticMesh: {dest_dir}/{asset_name}")

    # Disable Nanite (M_BlueCrystalKnight_Crystal uses ddx/ddy pixel derivatives -> explicit 3-LOD is cleaner & zero-artifact!)
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    # Import explicit LODs cleanly
    lod_res = []
    for lod_idx, lod_path in extra_lods:
        if lod_path.exists():
            res = SM_SUB.import_lod(sm, lod_idx, str(lod_path))
            lod_res.append({"lod": lod_idx, "result": int(res)})

    # Bind exact project materials
    old_mats = list(sm.get_editor_property("static_materials"))
    new_mats = u.Array(u.StaticMaterial)
    bound = []
    for osm in old_mats:
        sn = str(osm.get_editor_property("material_slot_name"))
        target = slot_map.get(sn)
        if target is None:
            for k, v in slot_map.items():
                if k.lower() in sn.lower():
                    target = v
                    break
        if target is None:
            raise RuntimeError(f"Unmapped StaticMesh slot {sn} on {asset_name}")
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", target)
        nsm.set_editor_property("material_slot_name", u.Name(sn))
        new_mats.append(nsm)
        bound.append({"slot": sn, "material": target.get_path_name()})
    sm.set_editor_property("static_materials", new_mats)

    save_strict(sm, asset_name)
    b = sm.get_bounds()
    num_lods = int(SM_SUB.get_lod_count(sm)) if hasattr(SM_SUB, "get_lod_count") else int(sm.get_num_lods())
    num_simple = int(SM_SUB.get_simple_collision_count(sm)) if hasattr(SM_SUB, "get_simple_collision_count") else -1
    return {
        "path": sm.get_path_name(),
        "num_lods": num_lods,
        "simple_collision_count": num_simple,
        "lods_imported": lod_res,
        "bounds_origin": [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)],
        "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
        "materials": bound,
    }


# ---------------------------------------------------------------------------
# 3. Phase 2 SkeletalMesh + Explicit LOD1/LOD2 + 9x 60fps AnimSequences
# ---------------------------------------------------------------------------
def import_phase2_skeletal_and_anims(slot_map: dict[str, object]) -> dict:
    mesh_dir = f"{DEST_ROOT}/Meshes"
    anim_dir = f"{DEST_ROOT}/Animations"
    EAL.make_directory(mesh_dir)
    EAL.make_directory(anim_dir)
    asset_name = "SK_MagicCrystalConstruct_Phase2"

    # Re-import fresh using replace_existing=True (do NOT delete in-session before import to avoid stale linker warnings!)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.create_physics_asset = True

    sd = opts.skeletal_mesh_import_data
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    for k, v in (
        ("use_t0_as_ref_pose", True),
        ("preserve_smoothing_groups", True),
        ("vertex_color_import_option", u.VertexColorImportOption.REPLACE),
    ):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass

    t = u.AssetImportTask()
    t.filename = str(P2_DIR / f"{asset_name}_LOD0.fbx")
    t.destination_name = asset_name
    t.destination_path = mesh_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sk = must_load(f"{mesh_dir}/{asset_name}")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed importing SkeletalMesh {asset_name}")

    lod_imported = []
    for lod_idx in (1, 2):
        lf = P2_DIR / f"{asset_name}_LOD{lod_idx}.fbx"
        if lf.exists():
            res = SK_SUB.import_lod(sk, lod_idx, str(lf))
            lod_imported.append({"lod": lod_idx, "result": int(res)})

    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    bound = []
    for osm in old_mats:
        sn = str(osm.get_editor_property("material_slot_name"))
        target = slot_map.get(sn)
        if target is None:
            for k, v in slot_map.items():
                if k.lower() in sn.lower():
                    target = v
                    break
        if target is None:
            raise RuntimeError(f"Unmapped SkeletalMesh slot {sn}")
        sm = u.SkeletalMaterial()
        sm.set_editor_property("material_interface", target)
        sm.set_editor_property("material_slot_name", u.Name(sn))
        try:
            sm.set_editor_property("imported_material_slot_name", u.Name(sn))
        except Exception:
            pass
        new_mats.append(sm)
        bound.append({"slot": sn, "material": target.get_path_name()})
    sk.set_editor_property("materials", new_mats)

    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if skel:
        save_strict(skel, f"{asset_name}_Skeleton")
    if phys:
        save_strict(phys, f"{asset_name}_PhysicsAsset")
    save_strict(sk, asset_name)

    # Import all 9x 60fps AnimSequences
    anims_out = {}
    fbx_anims = sorted(ANIM_DIR.glob("A_Construct_*.fbx"))
    if len(fbx_anims) != 9:
        raise RuntimeError(f"Expected 9 animation FBX files, found {len(fbx_anims)}")

    for afbx in fbx_anims:
        aname = afbx.stem
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.import_as_skeletal = False
        aopts.import_mesh = False
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.import_animations = True
        aopts.skeleton = skel
        adata = aopts.anim_sequence_import_data
        for k, v in (
            ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
            ("import_meshes_in_bone_hierarchy", False),
            ("convert_scene", True),
            ("convert_scene_unit", False),
            ("import_uniform_scale", 1.0),
            ("use_default_sample_rate", False),
            ("custom_sample_rate", 60),
        ):
            try:
                adata.set_editor_property(k, v)
            except Exception:
                pass
        at = u.AssetImportTask()
        at.filename = str(afbx)
        at.destination_name = aname
        at.destination_path = anim_dir
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])
        aseq = must_load(f"{anim_dir}/{aname}")
        for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
            try:
                aseq.set_editor_property(k, v)
            except Exception:
                pass
        save_strict(aseq, aname)
        play_len = float(aseq.get_play_length())
        n_keys = int(aseq.get_number_of_sampled_keys()) if hasattr(aseq, "get_number_of_sampled_keys") else int(round(play_len * 60)) + 1
        anims_out[aname] = {
            "path": aseq.get_path_name(),
            "seconds": round(play_len, 3),
            "keys": n_keys,
        }

    b = sk.get_bounds()
    num_lods = int(SK_SUB.get_lod_count(sk)) if hasattr(SK_SUB, "get_lod_count") else -1
    return {
        "skeletal_mesh": {
            "path": sk.get_path_name(),
            "skeleton": skel.get_path_name() if skel else None,
            "physics_asset": phys.get_path_name() if phys else None,
            "num_lods": num_lods,
            "lods_imported": lod_imported,
            "bounds_origin": [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)],
            "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
            "materials": bound,
        },
        "animations": anims_out,
    }


def main():
    m_crystal  = must_load(CRYSTAL_MAT)
    m_hostrock = must_load(HOSTROCK_MAT)
    m_mote     = must_load(AURAMOTE_MAT)
    m_vortex   = build_vortex_core_material()
    m_aura     = build_ethereal_aura_material()

    slot_map_body = {
        "Mat_HostRock":    m_hostrock,
        "Mat_BlueCrystal": m_crystal,
        "Mat_VortexCore":  m_vortex,
    }
    slot_map_aura = {"Mat_EtherealAura": m_aura}

    receipt = {
        "feature": "MagicCrystalConstruct_DualPhase_V1_20261209",
        "vram_new_textures_mb": 0.0,
        "reused_materials": {
            "Crystal":  m_crystal.get_path_name(),
            "HostRock": m_hostrock.get_path_name(),
            "AuraMote": m_mote.get_path_name(),
        },
        "authored_materials": {
            "VortexCore":   m_vortex.get_path_name(),
            "EtherealAura": m_aura.get_path_name(),
        },
        "phase1_mound": import_static_mesh_with_lods(
            f"{DEST_ROOT}/Meshes",
            "SM_MagicCrystalConstruct_Phase1Mound",
            P1_DIR / "SM_MagicCrystalConstruct_Phase1Mound_LOD0.fbx",
            [(1, P1_DIR / "SM_MagicCrystalConstruct_Phase1Mound_LOD1.fbx"), (2, P1_DIR / "SM_MagicCrystalConstruct_Phase1Mound_LOD2.fbx")],
            slot_map_body,
            gen_collision=True,
        ),
        "debris": {},
        "aura_meshes": {},
    }

    for i in range(1, 5):
        dname = f"SM_MagicCrystalConstruct_Debris_0{i}"
        receipt["debris"][dname] = import_static_mesh_with_lods(
            f"{DEST_ROOT}/Props",
            dname,
            PROP_DIR / f"{dname}_LOD0.fbx",
            [(1, PROP_DIR / f"{dname}_LOD1.fbx")],
            slot_map_body,
            gen_collision=True,
        )

    for aname in ("SM_MagicCrystalConstruct_Phase1Aura", "SM_MagicCrystalConstruct_Phase2Aura"):
        receipt["aura_meshes"][aname] = import_static_mesh_with_lods(
            f"{DEST_ROOT}/VFX",
            aname,
            VFX_DIR / f"{aname}.fbx",
            [],
            slot_map_aura,
            gen_collision=False,
        )

    p2_res = import_phase2_skeletal_and_anims(slot_map_body)
    receipt["phase2_skeletal"] = p2_res["skeletal_mesh"]
    receipt["animations"] = p2_res["animations"]
    receipt["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
    receipt["runtime_tested"] = False

    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[CONSTRUCT UE5 IMPORT PASS] receipt -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
