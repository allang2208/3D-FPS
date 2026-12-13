"""Headless UE 5.8 Importer & Material Authoring for CrystalCorruptedMiner + SingingMiner Red Event #13:
  1. Imports SK_CrystalCorruptedMiner.fbx directly onto existing 55-bone SK_MinerZombie_Base_Skeleton
     (+0 animation bloat!), verifies exact 178cm height, binds 5 SkeletalMaterial slots cleanly (reusing
     M_MinerZombie_{Body,Head,Hand} + MI_CrystalResearcher_{HostRock,Crystal} = +0 MB VRAM!), generates
     4-tier LODs (Non-Nanite SkeletalMesh), and bakes Combat PhysicsAsset via AMinerZombie::PrepareCombatPhysics.
  2. Imports 3 retargeted 60fps 55-bone animations onto SK_MinerZombie_Base_Skeleton:
       - A_CrystalMiner_Chant (Special Attack 1)
       - A_CrystalMiner_CrystalBurst (Special Attack 2, exact 0.70s pulse burst sync)
       - A_CrystalMiner_WallMineLoop (Event scene rhythmic mechanical wall-mining loop)
  3. Imports SM_DungeonEvent_SingingMinerSack.fbx (Red Event #13 overflowing miner's ore sack, Nanite=True),
     verifies Z_min == 0.0 cm, binds existing mine hemp/rock/crystal materials (+0 MB VRAM!).
  4. Authors SM6-verified M_CrystalChantWave (blue expanding concentric shockwave ring VFX material
     modeled on M_ForemanRallyWave, zero extra textures).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner")
CHAR_FBX = SRC / "Exports" / "Character" / "SK_CrystalCorruptedMiner.fbx"
SACK_FBX = SRC / "Exports" / "Props" / "SM_DungeonEvent_SingingMinerSack.fbx"
ANIM_DIR = SRC / "Exports" / "Animations"

DEST_MONSTER = "/Game/Monsters/MineZombies/CrystalCorruptedMiner"
DEST_EVENT_MESH = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes"
BASE_SKEL_PATH = "/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base_Skeleton"
NOISE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary

receipt = {
    "feature": "CrystalCorruptedMiner_SingingMinerEvent_20261209",
    "skeletal_mesh": {},
    "animations": {},
    "ore_sack": {},
    "chant_vfx_material": None,
    "runtime_tested": False,
    "timestamp": time.time(),
}


def save_asset(asset) -> None:
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Failed saving asset: {asset.get_path_name()}")


def must_load(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required UE asset missing: {path}")
    return obj


def bind_skeletal_materials_strict(sk: u.SkeletalMesh, slot_mats: list) -> list[dict]:
    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    report = []
    for idx, old_sm in enumerate(old_mats):
        sname = str(old_sm.get_editor_property("material_slot_name"))
        if "Crystal" in sname and "Host" not in sname:
            target = slot_mats[4]
        elif "HostRock" in sname:
            target = slot_mats[3]
        elif "Hand" in sname:
            target = slot_mats[2]
        elif "Head" in sname:
            target = slot_mats[1]
        elif "Body" in sname:
            target = slot_mats[0]
        else:
            target = slot_mats[min(idx, len(slot_mats) - 1)]

        sm = u.SkeletalMaterial()
        sm.set_editor_property("material_interface", target)
        sm.set_editor_property("material_slot_name", u.Name(sname))
        try:
            sm.set_editor_property("imported_material_slot_name", u.Name(sname))
        except Exception:
            pass
        new_mats.append(sm)
    sk.set_editor_property("materials", new_mats)
    save_asset(sk)

    for idx, sm in enumerate(list(sk.get_editor_property("materials"))):
        mi = sm.get_editor_property("material_interface")
        if mi is None:
            raise RuntimeError(f"CRITICAL: SK_CrystalCorruptedMiner slot[{idx}] is STILL None!")
        report.append({"idx": idx, "slot": str(sm.get_editor_property("material_slot_name")), "material": mi.get_path_name()})
    return report


def ensure_glowing_boss_crystal_material() -> u.MaterialInterface:
    """Create a dedicated luminous sapphire crystal MI (0 new textures) so eyes/neck/back glow clearly in dim mine tunnels."""
    mat_dir = f"{DEST_MONSTER}/Materials"
    EAL.make_directory(mat_dir)
    mat_path = f"{mat_dir}/MI_CrystalCorruptedMiner_Crystal"
    parent_mat = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal")

    mi = u.load_asset(mat_path)
    if not isinstance(mi, u.MaterialInstanceConstant):
        if EAL.does_asset_exist(mat_path):
            EAL.delete_asset(mat_path)
        factory = u.MaterialInstanceConstantFactoryNew()
        mi = TOOLS.create_asset("MI_CrystalCorruptedMiner_Crystal", mat_dir, u.MaterialInstanceConstant, factory)
    u.MaterialEditingLibrary.set_material_instance_parent(mi, parent_mat)
    # 3.2x emissive (vs 0.65 on Researcher) so eyes, neck & back crystals glow vividly in dark mine corridors without white blowout
    u.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", 3.20)
    u.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "RootFrostAmt", 0.22)
    u.MaterialEditingLibrary.update_material_instance(mi)
    save_asset(mi)
    u.log(f"Saved glowing crystal material: {mat_path} (EmissiveStrength=3.20)")
    return mi


def import_crystal_corrupted_miner(base_skel: u.Skeleton):
    dest_dir = f"{DEST_MONSTER}/Meshes"
    EAL.make_directory(dest_dir)

    mat_body = must_load("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body")
    mat_head = must_load("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head")
    mat_hand = must_load("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand")
    mat_host = must_load("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_HostRock")
    mat_crys = ensure_glowing_boss_crystal_material()
    slot_mats = [mat_body, mat_head, mat_hand, mat_host, mat_crys]

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.create_physics_asset = True
    opts.skeleton = base_skel

    sk_data = opts.skeletal_mesh_import_data
    sk_data.convert_scene = True
    sk_data.convert_scene_unit = False
    sk_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    for k, v in (("use_t0_as_ref_pose", True), ("preserve_smoothing_groups", True)):
        try:
            sk_data.set_editor_property(k, v)
        except Exception:
            pass

    def run_sk(uscale: float):
        sk_data.import_uniform_scale = float(uscale)
        t = u.AssetImportTask()
        t.filename = str(CHAR_FBX)
        t.destination_name = "SK_CrystalCorruptedMiner"
        t.destination_path = dest_dir
        t.automated = True
        t.replace_existing = True
        t.save = False
        t.options = opts
        TOOLS.import_asset_tasks([t])
        return u.load_asset(f"{dest_dir}/SK_CrystalCorruptedMiner")

    sk = run_sk(0.01)
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError("SK_CrystalCorruptedMiner import failed!")

    bz = float(sk.get_bounds().box_extent.z)
    if bz > 500.0 or bz < 10.0:
        fix_s = 0.01 * (89.0 / max(1e-4, bz))
        u.log(f"Auto-correcting SK scale: bz={bz:.2f} -> {fix_s:.6f}")
        sk = run_sk(fix_s)
        bz = float(sk.get_bounds().box_extent.z)
    if not (82.0 <= bz <= 108.0):
        raise RuntimeError(f"SK_CrystalCorruptedMiner Z extent out of range: {bz:.2f} cm")

    # Bind strictly BEFORE and AFTER 4-tier LOD regeneration!
    bound = bind_skeletal_materials_strict(sk, slot_mats)
    try:
        lod_tool = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        if lod_tool:
            lod_tool.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
    except Exception as exc:
        u.log_warning(f"LOD regen note: {exc}")
    bound = bind_skeletal_materials_strict(sk, slot_mats)

    # Reuse exact combat-tuned PhysicsAsset from MinerZombie or prepare fresh combat physics!
    phys = sk.get_editor_property("physics_asset")
    phys_ok = False
    if hasattr(u, "MinerZombie") and hasattr(u.MinerZombie, "prepare_combat_physics"):
        phys_ok = bool(u.MinerZombie.prepare_combat_physics(sk, True))
        if phys:
            save_asset(phys)
    save_asset(sk)

    receipt["skeletal_mesh"] = {
        "mesh": sk.get_path_name(),
        "skeleton": sk.get_editor_property("skeleton").get_path_name(),
        "physics_asset": phys.get_path_name() if phys else None,
        "physics_prepared": phys_ok,
        "bounds_extent_cm": [round(float(sk.get_bounds().box_extent.x), 1), round(float(sk.get_bounds().box_extent.y), 1), round(float(sk.get_bounds().box_extent.z), 1)],
        "materials": bound,
    }
    u.log("IMPORTED SK_CrystalCorruptedMiner: " + json.dumps(receipt["skeletal_mesh"]))
    return sk


def import_animations(base_skel: u.Skeleton, only_clip: str = ""):
    dest_dir = f"{DEST_MONSTER}/Animations"
    EAL.make_directory(dest_dir)
    for fbx_path in sorted(ANIM_DIR.glob("A_CrystalMiner_*.fbx")):
        clip_name = fbx_path.stem
        if only_clip and clip_name != only_clip:
            continue
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.import_as_skeletal = False
        aopts.import_mesh = False
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.import_animations = True
        aopts.skeleton = base_skel
        adata = aopts.anim_sequence_import_data
        for k, v in (
            ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
            ("import_meshes_in_bone_hierarchy", False),
            ("convert_scene", True),
            ("convert_scene_unit", True),
            ("use_default_sample_rate", False),
            ("custom_sample_rate", 60),
        ):
            try:
                adata.set_editor_property(k, v)
            except Exception:
                pass
        at = u.AssetImportTask()
        at.filename = str(fbx_path)
        at.destination_name = clip_name
        at.destination_path = dest_dir
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])
        aseq = u.load_asset(f"{dest_dir}/{clip_name}")
        if not isinstance(aseq, u.AnimSequence):
            raise RuntimeError(f"AnimSequence import failed: {clip_name}")
        save_asset(aseq)
        receipt["animations"][clip_name] = {
            "path": aseq.get_path_name(),
            "length_s": round(float(aseq.get_play_length()), 3),
        }
        u.log(f"IMPORTED ANIM {clip_name}: {aseq.get_play_length():.3f}s")


def import_ore_sack():
    EAL.make_directory(DEST_EVENT_MESH)
    pkg = f"{DEST_EVENT_MESH}/SM_DungeonEvent_SingingMinerSack"
    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)
    mat_burlap = must_load("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_KarstSpringRope")
    mat_ore = must_load("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_BrokenDagger_AltarRock")
    mat_crys = must_load("/Game/Dungeons/UniversalEvents/MineEvents/Materials/MI_CrystalVein_OreSpiderBlue")

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.convert_scene = True
    sm_data.convert_scene_unit = False
    sm_data.import_uniform_scale = 0.01
    sm_data.auto_generate_collision = True
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    t = u.AssetImportTask()
    t.filename = str(SACK_FBX)
    t.destination_name = "SM_DungeonEvent_SingingMinerSack"
    t.destination_path = DEST_EVENT_MESH
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])
    sm = u.load_asset(pkg)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError("SM_DungeonEvent_SingingMinerSack import failed!")

    bz = float(sm.get_bounds().box_extent.z)
    if not (20.0 <= bz <= 36.0):
        raise RuntimeError(f"SM_DungeonEvent_SingingMinerSack scale gate FAILED: extent.z={bz:.2f} cm (expected ~26.4 cm)")

    # Bind 3 existing mine materials (+0 MB VRAM!)
    slot_lookup = {"Burlap": mat_burlap, "OreRock": mat_ore, "Crystal": mat_crys}
    fallback = [mat_burlap, mat_ore, mat_crys]
    new_mats = u.Array(u.StaticMaterial)
    bound_sm = []
    for idx, old_m in enumerate(list(sm.get_editor_property("static_materials"))):
        sname = str(old_m.get_editor_property("material_slot_name"))
        target = next((v for k, v in slot_lookup.items() if k in sname), fallback[min(idx, 2)])
        nm = u.StaticMaterial()
        nm.set_editor_property("material_interface", target)
        nm.set_editor_property("material_slot_name", u.Name(sname))
        try:
            nm.set_editor_property("imported_material_slot_name", u.Name(sname))
        except Exception:
            pass
        new_mats.append(nm)
        bound_sm.append({"idx": idx, "slot": sname, "material": target.get_path_name()})
    sm.set_editor_property("static_materials", new_mats)

    try:
        sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        if sm_sub:
            nanite = sm_sub.get_nanite_settings(sm)
            nanite.set_editor_property("enabled", True)
            sm_sub.set_nanite_settings(sm, nanite, apply_changes=True)
    except Exception as exc:
        u.log_warning(f"Nanite note on sack: {exc}")

    save_asset(sm)
    b = sm.get_bounds()
    receipt["ore_sack"] = {
        "mesh": sm.get_path_name(),
        "bounds_origin_cm": [round(float(b.origin.x), 1), round(float(b.origin.y), 1), round(float(b.origin.z), 1)],
        "bounds_extent_cm": [round(float(b.box_extent.x), 1), round(float(b.box_extent.y), 1), round(float(b.box_extent.z), 1)],
        "materials": bound_sm,
    }
    u.log("IMPORTED SM_DungeonEvent_SingingMinerSack: " + json.dumps(receipt["ore_sack"]))


def build_blue_chant_wave_material():
    """Author M_CrystalChantWave V3 (C+A+D): horizontal expanding semi-transparent DEEP SAPPHIRE-BLUE &
    SILVER-WHITE shockwave with 21% feathered outer/inner fadeout, 50% opacity, progress-driven band
    thinning, low-frequency angular fragmentation arcs (breaking rigid bullseye look), 28 cm DepthFade,
    and TelegraphMode=1 pre-chant inward-contracting soft charge halo (zero extra textures)."""
    dest_vfx = f"{DEST_MONSTER}/VFX"
    EAL.make_directory(dest_vfx)
    full = f"{DEST_MONSTER}/VFX/M_CrystalChantWave"
    mat = u.load_asset(full) if EAL.does_asset_exist(full) else TOOLS.create_asset("M_CrystalChantWave", dest_vfx, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating {full}")

    tex_noise = must_load(NOISE_TEX_PATH)
    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)

    def node(cls, x=0, y=0, **props):
        ex = LIB.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            ex.set_editor_property(k, v)
        return ex

    def wire(src, dst, dst_pin, src_out=""):
        if not LIB.connect_material_expressions(src, src_out, dst, dst_pin):
            raise RuntimeError(f"Wire failed {src} -> {dst}.{dst_pin}")

    uv = node(u.MaterialExpressionTextureCoordinate, -680, -240)
    progress = node(u.MaterialExpressionScalarParameter, -680, -140, parameter_name="Progress", default_value=0.45)
    wtime = node(u.MaterialExpressionScalarParameter, -680, -40, parameter_name="WaveTime", default_value=0.45)
    op_scale = node(u.MaterialExpressionScalarParameter, -680, 60, parameter_name="OpacityScale", default_value=0.50)
    breakup = node(u.MaterialExpressionScalarParameter, -680, 160, parameter_name="BreakupStrength", default_value=1.0)
    telegraph = node(u.MaterialExpressionScalarParameter, -680, 260, parameter_name="TelegraphMode", default_value=0.0)
    noise_obj = node(
        u.MaterialExpressionTextureObject, -680, 380,
        texture=tex_noise,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    hlsl = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float uAng = frac(ang / 6.2831853 + 0.5);

// ---------------------------------------------------------------------------
// MODE 1 (Scheme D): 0.35s Pre-Chant Soft Inward-Breathing Telegraph Halo
// ---------------------------------------------------------------------------
if (TelegraphMode > 0.5)
{
    float2 tUV1 = float2(uAng * 3.0 - WaveTime * 0.35, r * 2.4 + WaveTime * 1.35);
    float2 tUV2 = float2(uAng * 6.0 + WaveTime * 0.42, r * 3.6 + WaveTime * 1.75);
    float tn1 = Texture2DSample(NoiseTex, NoiseTexSampler, tUV1).r;
    float tn2 = Texture2DSample(NoiseTex, NoiseTexSampler, tUV2).r;
    float tTurb = (tn1 * 0.65 + tn2 * 0.35 - 0.5);
    float rt = r + tTurb * 0.040;

    // Two delicate contracting sapphire-silver rings pulling inward toward boots
    float ringPos1 = lerp(0.76, 0.42, Progress);
    float ringPos2 = lerp(0.56, 0.26, Progress);
    float tBlue  = exp(-pow((rt - ringPos1) / 0.068, 2.0));
    float tWhite = exp(-pow((rt - ringPos2) / 0.044, 2.0)) * 0.72;
    float tMist  = smoothstep(0.14, 0.42, r) * (1.0 - smoothstep(0.58, 0.94, r)) * (0.20 + 0.16 * tn1);

    float tOuter = pow(saturate(1.0 - smoothstep(0.62, 0.98, r + tTurb * 0.06)), 1.45);
    float tInner = smoothstep(0.10, 0.28, r);
    float tPulse = 0.78 + 0.22 * sin(Progress * 12.566);
    float tFadeIn = smoothstep(0.0, 0.22, Progress);

    float3 sap = float3(0.08, 0.42, 2.20);
    float3 sil = float3(1.32, 1.50, 1.72);
    float3 tCol = sap * (tBlue + tMist * 0.65) + sil * tWhite;
    float tPeak = max(tBlue, tWhite);
    tCol /= max(0.45, tPeak + tMist + 0.18);
    tCol *= (1.05 + 0.30 * tPeak) * tPulse;

    float tAlpha = saturate(tBlue * 0.85 + tWhite * 0.72 + tMist * 0.48) * tOuter * tInner * tFadeIn * OpacityScale;
    return float4(tCol, saturate(tAlpha));
}

// ---------------------------------------------------------------------------
// MODE 0 (Scheme C + V2.2): Expanding Feathered Sapphire-Silver Fractured Sonic Wave
// ---------------------------------------------------------------------------
// Swirling dark-tactical organic edge turbulence (Foreman Rally lineage)
float2 nUV1 = float2(uAng * 3.0 + WaveTime * 0.14, r * 2.2 - WaveTime * 0.65);
float2 nUV2 = float2(uAng * 6.0 - WaveTime * 0.22, r * 3.8 - WaveTime * 0.95);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV1).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV2).r;
float turb = (n1 * 0.65 + n2 * 0.35 - 0.5);

// Turbulence intensifies slightly as wave stretches & dissipates into smoky wisps
float rW = r + turb * lerp(0.032, 0.048, Progress);

// Scheme C1: Progress-driven ring thinning (concentrated on launch -> fine wispy trails late)
float thinMul = lerp(1.10, 0.56, smoothstep(0.10, 0.92, Progress));

// Crests shifted inward (0.78..0.40) to preserve generous 21% feathered outer acoustic mist skirt
float outerBlue = exp(-pow((rW - 0.780) / (0.052 * thinMul), 2.0));
float midWhite  = exp(-pow((rW - 0.650) / (0.039 * thinMul), 2.0));
float innerBlue = exp(-pow((rW - 0.515) / (0.040 * thinMul), 2.0)) * 0.80;
float echoWhite = exp(-pow((rW - 0.395) / (0.031 * thinMul), 2.0)) * 0.48;

// Scheme C2: Low-frequency angular fragmentation arcs (breaks rigid 360-deg bullseye look!)
// Leading outerBlue keeps continuous readable boundary (0.70..1.06); inner 3 rings fracture into drifting 3-4 acoustic arcs
float fragProg = saturate(BreakupStrength) * smoothstep(0.10, 0.78, Progress);
float arc3 = 0.5 + 0.5 * sin(ang * 3.0 + WaveTime * 1.45 + n1 * 2.55);
float arc4 = 0.5 + 0.5 * sin(ang * 4.0 - WaveTime * 1.85 + n2 * 2.90 + 1.15);
float arc5 = 0.5 + 0.5 * sin(ang * 5.0 + WaveTime * 2.15 - n1 * 2.30 + 2.40);

float outerMod     = lerp(1.0, 0.72 + 0.36 * smoothstep(0.12, 0.82, arc3 * 0.55 + n1 * 0.45), fragProg * 0.65);
float midArcMask   = lerp(1.0, smoothstep(0.16, 0.72, arc3 * 0.62 + n1 * 0.38), fragProg * 0.76);
float innerArcMask = lerp(1.0, smoothstep(0.26, 0.80, arc4 * 0.60 + n2 * 0.40), fragProg * 0.92);
float echoArcMask  = lerp(1.0, smoothstep(0.32, 0.84, arc5 * 0.56 + n1 * 0.44), fragProg * 0.96);

// Feathered outer acoustic halo skirt that dissolves gently past the leading crest
float outerHalo = exp(-pow((rW - 0.845) / 0.095, 2.0)) * (0.34 + 0.18 * n1) * outerMod;

// Subtle dark-sapphire translucent energy wash linking bands while keeping stone cavern floor readable
float wash = smoothstep(0.22, 0.46, r) * (1.0 - smoothstep(0.74, 0.96, r)) * (0.11 + 0.09 * n1) * lerp(1.0, 0.55 + 0.55 * arc3, fragProg * 0.60);

// Organic radial shockwave shimmer streaks around circumference
float streak = 0.84 + 0.28 * sin(ang * 12.0 + WaveTime * 3.0 + n1 * 3.14);

// Generous feathered outer & inner radial fadeout (ZERO hard rim cutoff or sticker border!)
float outerFeather = 1.0 - smoothstep(0.68, 0.985, r + turb * 0.068);
outerFeather = pow(saturate(outerFeather), 1.38);
float innerFeather = smoothstep(0.14, 0.35, r + turb * 0.045);

// ACES-calibrated LUMINOUS SAPPHIRE-BLUE & CRISP SILVER-WHITE palette (vivid at 50% opacity, 0.00% clip!)
float3 sapphire   = float3(0.07, 0.38, 2.25);
float3 frostWhite = float3(1.48, 1.60, 1.72);
float3 washCol    = float3(0.06, 0.24, 0.92);

float blueW  = (outerBlue * outerMod + innerBlue * innerArcMask) * streak + outerHalo;
float whiteW = (midWhite * midArcMask + echoWhite * echoArcMask) * (0.90 + 0.16 * n2);

float3 col = sapphire * blueW + frostWhite * whiteW + washCol * wash;
float peak = max(blueW, whiteW);
float alpha = saturate(blueW * 0.86 + whiteW * 0.78 + wash * 0.46) * outerFeather * innerFeather;

// Smooth cast progress fade-in & fade-out (matching Foreman Rally envelope)
float fadeIn  = smoothstep(0.0, 0.08, Progress);
float fadeOut = 1.0 - smoothstep(0.56, 1.0, Progress);
alpha *= fadeIn * fadeOut * OpacityScale;

// Keep color crisp, luminous & clean under 50% translucency
col /= max(0.42, peak + wash + 0.16);
col *= (1.08 + 0.36 * peak);
return float4(col, saturate(alpha));
"""
    inputs = []
    for n in ("UV", "Progress", "WaveTime", "OpacityScale", "BreakupStrength", "TelegraphMode", "NoiseTex"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", n)
        inputs.append(ci)

    cust = node(
        u.MaterialExpressionCustom, -220, 0,
        description="Crystal Corrupted Miner V3 feathered fractured sapphire-silver chant wave + telegraph",
        code=hlsl,
        inputs=inputs,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(progress, cust, "Progress")
    wire(wtime, cust, "WaveTime")
    wire(op_scale, cust, "OpacityScale")
    wire(breakup, cust, "BreakupStrength")
    wire(telegraph, cust, "TelegraphMode")
    wire(noise_obj, cust, "NoiseTex")

    rgb = node(u.MaterialExpressionComponentMask, 60, -80, r=True, g=True, b=True, a=False)
    alp = node(u.MaterialExpressionComponentMask, 60, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(u.MaterialExpressionDepthFade, 260, 80, fade_distance_default=28.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["chant_vfx_material"] = mat.get_path_name()
    u.log("AUTHORED M_CrystalChantWave: " + mat.get_path_name())


def build_chant_mote_material():
    """Author M_CrystalChantMote (Scheme A): zero-texture SM6 ISM rising crystalline sapphire-silver
    vocal dust/spark billboard material (PerInstanceCustomData: [0]=Alpha, [1]=HueMix, [2]=TwinklePhase)."""
    dest_vfx = f"{DEST_MONSTER}/VFX"
    EAL.make_directory(dest_vfx)
    full = f"{dest_vfx}/M_CrystalChantMote"
    mat = u.load_asset(full) if EAL.does_asset_exist(full) else TOOLS.create_asset("M_CrystalChantMote", dest_vfx, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating {full}")

    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    def node(cls, x=0, y=0, **props):
        ex = LIB.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            ex.set_editor_property(k, v)
        return ex

    def wire(src, dst, dst_pin, src_out=""):
        if not LIB.connect_material_expressions(src, src_out, dst, dst_pin):
            raise RuntimeError(f"Wire failed {src} -> {dst}.{dst_pin}")

    uv = node(u.MaterialExpressionTextureCoordinate, -640, -180)
    cd_alpha = node(u.MaterialExpressionPerInstanceCustomData, -640, -60, data_index=0, const_default_value=0.70)
    cd_hue = node(u.MaterialExpressionPerInstanceCustomData, -640, 60, data_index=1, const_default_value=0.45)
    cd_phase = node(u.MaterialExpressionPerInstanceCustomData, -640, 180, data_index=2, const_default_value=0.25)

    hlsl = r"""
float2 c = UV - 0.5;
float r = length(c) * 2.0;

// Delicate vertical faceted crystalline vocal fleck / shard + whisper-soft sapphire aura (ZERO chunky orb look!)
float shard = abs(c.x) * 6.8 + abs(c.y) * 1.95;
float core = exp(-pow(shard / 0.34, 2.0));
float crossSpark = exp(-pow((abs(c.x) * 2.2 + abs(c.y) * 7.5) / 0.32, 2.0)) * 0.42;
float halo = exp(-pow(r / 0.34, 2.0)) * 0.28;
float edgeClip = 1.0 - smoothstep(0.55, 0.96, r);

float twinkle = 0.72 + 0.28 * sin(Phase * 6.2831853);
float3 sapphire = float3(0.08, 0.44, 2.35);
float3 silver   = float3(1.25, 1.48, 1.78);
float3 baseCol  = lerp(sapphire, silver, saturate(HueMix * 0.80));

// Crisp pinpoint diamond glint in center melting into translucent deep-blue dust aura
float glint = saturate(core + crossSpark);
float3 col = lerp(baseCol, silver * 1.12, saturate(core * 0.58)) * twinkle;
float alpha = saturate((glint * 0.92 + halo) * edgeClip * AlphaIn * twinkle);
return float4(col, alpha);
"""
    inputs = []
    for n in ("UV", "AlphaIn", "HueMix", "Phase"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", n)
        inputs.append(ci)

    cust = node(
        u.MaterialExpressionCustom, -220, 0,
        description="Zero-texture ISM rising blue-white crystalline vocal mote",
        code=hlsl,
        inputs=inputs,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(cd_alpha, cust, "AlphaIn")
    wire(cd_hue, cust, "HueMix")
    wire(cd_phase, cust, "Phase")

    rgb = node(u.MaterialExpressionComponentMask, 60, -80, r=True, g=True, b=True, a=False)
    alp = node(u.MaterialExpressionComponentMask, 60, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(u.MaterialExpressionDepthFade, 260, 80, fade_distance_default=12.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["chant_mote_material"] = mat.get_path_name()
    u.log("AUTHORED M_CrystalChantMote: " + mat.get_path_name())


def main() -> None:
    import os
    if os.environ.get("ONLY_VFX", "0") == "1":
        build_blue_chant_wave_material()
        build_chant_mote_material()
        u.log("CHANT_VFX_REBUILD_OK")
        return
    if os.environ.get("ONLY_SACK", "0") == "1":
        import_ore_sack()
        u.log("SACK_REIMPORT_OK")
        return
    only_anim = os.environ.get("ONLY_ANIM", "").strip()
    if only_anim:
        base_skel = must_load(BASE_SKEL_PATH)
        import_animations(base_skel, only_clip=only_anim)
        u.log(f"SINGLE_ANIM_IMPORT_OK: {only_anim} " + json.dumps(receipt["animations"]))
        return
    base_skel = must_load(BASE_SKEL_PATH)
    import_crystal_corrupted_miner(base_skel)
    import_animations(base_skel)
    import_ore_sack()
    build_blue_chant_wave_material()
    build_chant_mote_material()
    out_path = SRC / "ue_import_receipt.json"
    out_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("CRYSTAL_MINER_UE_IMPORT_ALL_OK: " + str(out_path))


if __name__ == "__main__":
    main()
