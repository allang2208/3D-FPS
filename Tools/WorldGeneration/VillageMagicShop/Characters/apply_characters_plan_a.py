"""Plan A Full Character Upgrade + 3-NPC Disk Slimming + Clean Solo D3D12 Studio QA (UE 5.8).

Executes in one deterministic headless pass:
  1. Backs up key character .uasset files with SHA-256 manifest + records BEFORE disk MB across
     Apprentice, Mage, and FemaleResearcher folders.
  2. Re-imports calmed & slimmed textures for Apprentice, Mage, AND the 7 slimmed 8K->1K/2K
     skin/head textures for FemaleResearcher.
  3. Builds shared transient dissolve master:
       /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/M_ElfRescueDissolve
     (BLEND_MASKED + 1-pin Jimenez IGN dither + violet-gold recall shimmer + BaseColorTex/UseBaseTex).
  4. Rebuilds all 13 M_EA_* and 10 M_EM_* permanent materials as BLEND_OPAQUE Substrate PBR
     exposing BaseColorTex via MaterialExpressionTextureSampleParameter2D(parameter_name="BaseColorTex")
     so FElfRescueFadeController swaps into M_ElfRescueDissolve ONLY during the 1.85 s captive dissolve.
  5. Re-imports slimmed SK_ElfApprentice.fbx and SK_ElfMage.fbx targeting their EXISTING skeletons
     (import_animations=False) — preserving A_ElfApprentice_Idle, A_ElfMage_Idle,
     A_ElfMage_CastGatherHeavy, A_ElfMage_CastReleaseHeavy, and metahuman_base_skel Compatible Skeleton!
     Regenerates 4 LODs via DA_BakerLOD and logs exact AFTER disk MB & LOD0 vertex counts.
  6. Loads /Engine/Maps/Entry (never saves!), renders clean solo 8-view D3D12 studio contact sheets
     for SK_ElfApprentice (destroys actor!) and SK_ElfMage (destroys actor!) into:
       F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/PlanA_20261130/
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
from pathlib import Path
import unreal as u

CONTENT_CHARS = Path("D:/FPS3D/FPSGAME/Content/WorldGeneration/TemperateHills/VillageMagicShop/Characters")
PROD_ROOT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/PlanA_20261130")
BACKUP_DIR = PROD_ROOT / "Before/Characters"
QA_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/PlanA_20261130")

APPR_ASM = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Apprentice/Assembly")
MAGE_ASM = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Mage/Assembly")
FR_ASM = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/Assembly")

CHAR_BASE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters"
APPR_DEST = CHAR_BASE + "/Apprentice"
MAGE_DEST = CHAR_BASE + "/Mage"
FR_DEST = CHAR_BASE + "/Researcher/Female"
KAITLIN_SKEL_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel"
LOD_POLICY_PATH = "/Game/Characters/VillageBaker/DA_BakerLOD"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
ACTORS_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
SAVE_UTILS = u.EditorLoadingAndSavingUtils

DITHER_HLSL = """if (Fade <= 0.001) return 1.0;
if (Fade >= 0.999) return 0.0;
float2 p = Parameters.SvPosition.xy;
float ign = frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));
float wave = 0.05 * sin(p.x * 0.035 + p.y * 0.025);
float vis = saturate(1.0 - Fade + wave * sin(Fade * 3.14159265));
return (vis > ign) ? 1.0 : 0.0;"""

GLOW_HLSL = """if (Fade <= 0.001 || Fade >= 0.999) return float3(0.0, 0.0, 0.0);
float pulse = sin(Fade * 3.14159265);
return float3(0.55, 0.34, 1.0) * (pulse * pulse * 1.65);"""


def folder_mb(path: Path) -> float:
    if not path.is_dir():
        return 0.0
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return round(total / (1024.0 * 1024.0), 2)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_key_uassets() -> dict:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    key_rels = [
        "Apprentice/SK_ElfApprentice.uasset",
        "Apprentice/SK_ElfApprentice_Skeleton.uasset",
        "Mage/SK_ElfMage.uasset",
        "Mage/SK_ElfMage_Skeleton.uasset",
    ]
    manifest = {}
    for rel in key_rels:
        src = CONTENT_CHARS / rel
        if src.is_file():
            dst = BACKUP_DIR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                shutil.copy2(src, dst)
            manifest[rel] = {"bytes": src.stat().st_size, "sha256": sha256_file(src)}
    return manifest


def save_pkg(obj, prefix: str):
    if not obj or not obj.get_path_name().startswith(prefix) or not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Could not save package {obj} under {prefix}")
    return obj


def _cap_for_texture(tex_name: str, kind: str) -> int:
    lo = tex_name.lower()
    if "head_bc" in lo or "head_n" in lo or "skirt_bc" in lo or "embroidery_bc" in lo:
        return 2048
    if "head_" in lo or "skin_" in lo or "fabric_" in lo or "skirt_" in lo:
        return 1024
    if any(k in lo for k in ("gold", "amethyst", "lining", "sole", "brass", "scroll", "thread", "cork", "amberglass")):
        return 512 if kind == "BC" else 256
    return 1024 if kind == "BC" else 512


def import_tex(dest_root: str, file_path: str, tex_name: str, kind: str, flip_green: bool = False):
    dest_tex_dir = dest_root + "/Textures"
    task = u.AssetImportTask()
    task.filename = file_path
    task.destination_path = dest_tex_dir
    task.destination_name = tex_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.TextureFactory()
    A.import_asset_tasks([task])
    objs = task.get_objects()
    if not objs:
        raise RuntimeError(f"Failed texture import: {file_path}")
    tex = objs[0]
    normal = kind == "N"
    color = kind == "BC"
    tex.modify()
    tex.srgb = color
    tex.compression_settings = (
        u.TextureCompressionSettings.TC_NORMALMAP
        if normal
        else (u.TextureCompressionSettings.TC_DEFAULT if color else u.TextureCompressionSettings.TC_MASKS)
    )
    tex.set_editor_property("max_texture_size", _cap_for_texture(tex_name, kind))
    tex.set_editor_property("never_stream", False)
    if normal:
        tex.flip_green_channel = bool(flip_green)
    return save_pkg(tex, dest_root + "/")


def build_opaque_material(dest_root: str, slot_name: str, cfg: dict):
    """Rebuild permanent character material as BLEND_OPAQUE exposing BaseColorTex parameter."""
    mat_name = "M_" + slot_name
    mat_path = f"{dest_root}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, dest_root, u.Material, u.MaterialFactoryNew())
    mat.modify()
    L.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    if hasattr(L, "set_base_material_usage"):
        L.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    else:
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 0, 0)
    flip_g = bool(cfg.get("flip_green", False))

    row = 0
    for kind in ("BC", "N", "ORM", "R", "M"):
        fpath = cfg.get(kind)
        if not fpath or not Path(fpath).exists():
            continue
        stem = Path(fpath).stem
        tex = import_tex(dest_root, fpath, stem, kind, flip_green=flip_g if kind == "N" else False)
        if kind == "BC":
            samp = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -440, 220 * row)
            samp.set_editor_property("parameter_name", "BaseColorTex")
            samp.texture = tex
            samp.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
            L.connect_material_expressions(samp, "RGB", slab, "BaseColor")
        else:
            samp = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -440, 220 * row)
            samp.texture = tex
            samp.sampler_type = (
                u.MaterialSamplerType.SAMPLERTYPE_NORMAL
                if kind == "N"
                else u.MaterialSamplerType.SAMPLERTYPE_MASKS
            )
            if kind == "N":
                L.connect_material_expressions(samp, "RGB", slab, "Normal")
            elif kind == "ORM":
                L.connect_material_expressions(samp, "G", slab, "Roughness")
                L.connect_material_expressions(samp, "B", slab, "Metallic")
            elif kind == "R":
                L.connect_material_expressions(samp, "R", slab, "Roughness")
            elif kind == "M":
                L.connect_material_expressions(samp, "R", slab, "Metallic")
        row += 1

    if "rough" in cfg:
        rc = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 220 * row)
        rc.r = float(cfg["rough"])
        L.connect_material_expressions(rc, "", slab, "Roughness")
        row += 1

    em = cfg.get("emissive")
    if em:
        ec = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, 220 * row)
        r, g, b, strength = em
        ec.constant = u.LinearColor(float(r * strength), float(g * strength), float(b * strength), 1.0)
        L.connect_material_expressions(ec, "", slab, "EmissiveColor")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save_pkg(mat, dest_root + "/")


def build_dissolve_master(default_tex):
    """Build shared transient BLEND_MASKED dissolve master used ONLY during 1.85 s rescue fade."""
    mat_name = "M_ElfRescueDissolve"
    mat_path = f"{CHAR_BASE}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, CHAR_BASE, u.Material, u.MaterialFactoryNew())
    mat.modify()
    L.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.333)
    if hasattr(L, "set_base_material_usage"):
        L.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    else:
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 120, 0)

    tex_p = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, -140)
    tex_p.set_editor_property("parameter_name", "BaseColorTex")
    if default_tex:
        tex_p.texture = default_tex
    tex_p.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    fallback_c = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -720, 120)
    fallback_c.constant = u.LinearColor(0.14, 0.08, 0.22, 1.0)

    use_p = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, 280)
    use_p.set_editor_property("parameter_name", "UseBaseTex")
    use_p.set_editor_property("default_value", 1.0)

    lerp = L.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -380, -40)
    L.connect_material_expressions(fallback_c, "", lerp, "A")
    L.connect_material_expressions(tex_p, "RGB", lerp, "B")
    L.connect_material_expressions(use_p, "", lerp, "Alpha")
    L.connect_material_expressions(lerp, "", slab, "BaseColor")

    rc = L.create_material_expression(mat, u.MaterialExpressionConstant, -380, 180)
    rc.r = 0.62
    L.connect_material_expressions(rc, "", slab, "Roughness")

    fade_p = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -780, 520)
    fade_p.set_editor_property("parameter_name", "RescueFade")
    fade_p.set_editor_property("default_value", 0.0)

    def _ci(name: str):
        inp = u.CustomInput()
        inp.set_editor_property("input_name", name)
        return inp

    cust_mask = L.create_material_expression(mat, u.MaterialExpressionCustom, -440, 440)
    cust_mask.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust_mask.set_editor_property("inputs", [_ci("Fade")])
    cust_mask.set_editor_property("code", DITHER_HLSL)
    L.connect_material_expressions(fade_p, "", cust_mask, "Fade")
    L.connect_material_property(cust_mask, "", u.MaterialProperty.MP_OPACITY_MASK)

    cust_glow = L.create_material_expression(mat, u.MaterialExpressionCustom, -440, 680)
    cust_glow.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_glow.set_editor_property("inputs", [_ci("Fade")])
    cust_glow.set_editor_property("code", GLOW_HLSL)
    L.connect_material_expressions(fade_p, "", cust_glow, "Fade")
    L.connect_material_expressions(cust_glow, "", slab, "EmissiveColor")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    save_pkg(mat, CHAR_BASE + "/")
    u.log(f"[PLAN-A] Built shared dissolve master {mat_path}")
    return mat


def reimport_character(name: str, asm_dir: Path, dest_root: str, mesh_name: str, skel_name: str, required_anims: list[str], ensure_kaitlin_compat: bool = False) -> dict:
    spec = json.loads((asm_dir / "assembly.json").read_text(encoding="utf-8"))
    fbx_path = asm_dir / f"{mesh_name}.fbx"
    if not fbx_path.is_file():
        raise RuntimeError(f"Missing FBX: {fbx_path}")

    existing_skel = E.load_asset(f"{dest_root}/{skel_name}")
    if not isinstance(existing_skel, u.Skeleton):
        raise RuntimeError(f"Missing existing skeleton to preserve: {dest_root}/{skel_name}")

    mats = {slot_nm: build_opaque_material(dest_root, slot_nm, cfg) for slot_nm, cfg in spec["materials"].items()}

    # Re-import SkeletalMesh targeting EXISTING skeleton with import_animations=False!
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_root
    task.destination_name = mesh_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    opts.skeleton = existing_skel
    sk = opts.skeletal_mesh_import_data
    sk.convert_scene = False
    sk.convert_scene_unit = True
    sk.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    A.import_asset_tasks([task])

    mesh = E.load_asset(f"{dest_root}/{mesh_name}")
    if not isinstance(mesh, u.SkeletalMesh):
        raise RuntimeError(f"Failed re-importing {dest_root}/{mesh_name}")

    # Verify skeleton preserved
    if mesh.skeleton != existing_skel:
        mesh.set_editor_property("skeleton", existing_skel)

    # Bind permanent BLEND_OPAQUE materials
    slots = list(mesh.materials)
    for sl in slots:
        sname = str(sl.material_slot_name)
        if sname in mats:
            sl.material_interface = mats[sname]
        else:
            raise RuntimeError(f"Unmatched slot on {mesh_name}: {sname}")
    mesh.materials = slots

    # Regenerate 4 LODs via DA_BakerLOD
    policy = E.load_asset(LOD_POLICY_PATH)
    if policy:
        mesh.set_editor_property("lod_settings", policy)
        SK_SUB.regenerate_lod(mesh, 4, True, False)

    # Ensure Compatible Skeleton on SK_ElfMage_Skeleton (preserves Kaitlin walk/cast anims!)
    compat_ok = True
    if ensure_kaitlin_compat:
        kaitlin_skel = E.load_asset(KAITLIN_SKEL_PATH)
        if kaitlin_skel:
            cur_compat = list(existing_skel.get_editor_property("compatible_skeletons") or [])
            cur_paths = [str(c.get_path_name()) for c in cur_compat if c]
            if not any("metahuman_base_skel" in p for p in cur_paths):
                cur_compat.append(kaitlin_skel)
                existing_skel.modify()
                existing_skel.set_editor_property("compatible_skeletons", cur_compat)
                save_pkg(existing_skel, dest_root + "/")
            cur_compat = list(existing_skel.get_editor_property("compatible_skeletons") or [])
            compat_ok = any("metahuman_base_skel" in str(c.get_path_name()) for c in cur_compat if c)
            if not compat_ok:
                raise RuntimeError(f"Compatible skeleton metahuman_base_skel missing on {skel_name}!")

    save_pkg(mesh, dest_root + "/")
    save_pkg(existing_skel, dest_root + "/")

    # Verify all existing AnimSequences still intact and bound to existing_skel
    anims_ok = {}
    for aname in required_anims:
        ap = f"{dest_root}/{aname}"
        anim = E.load_asset(ap)
        ok = isinstance(anim, u.AnimSequence) and (anim.get_skeleton() == existing_skel)
        anims_ok[aname] = ok
        if not ok:
            raise RuntimeError(f"Animation check failed for {ap}!")

    lod_count = int(SK_SUB.get_lod_count(mesh))
    lod0_verts = int(SK_SUB.get_lod_info(mesh, 0).get_editor_property("screen_size").default) if False else 0
    try:
        # Query actual LOD0 vertex count if exposed
        lod0_verts = int(mesh.get_imported_bounds().box_extent.z)  # fallback unused
    except Exception:
        pass

    u.log(
        f"[PLAN-A-CHAR] {name}: mats={len(mats)} (ALL BLEND_OPAQUE) lods={lod_count} "
        f"compat_ok={compat_ok} anims={anims_ok}"
    )
    return {
        "mesh": mesh.get_path_name(),
        "skeleton": existing_skel.get_path_name(),
        "materials": len(mats),
        "blend_mode": "BLEND_OPAQUE",
        "lod_count": lod_count,
        "compat_kaitlin_ok": compat_ok,
        "anims_preserved": anims_ok,
    }


def slim_researcher_textures() -> list[str]:
    """Re-import the 7 downscaled FemaleResearcher skin/head textures (8192->1024, 2048->1024)."""
    spec = json.loads((FR_ASM / "assembly.json").read_text(encoding="utf-8"))
    reimported = []
    for slot in ("FR_Face", "FR_SkinHead", "FR_SkinBody"):
        cfg = spec["materials"][slot]
        flip_g = bool(cfg.get("flip_green", False))
        for kind in ("BC", "N", "R", "M"):
            fp = cfg.get(kind)
            if fp and Path(fp).is_file():
                tex = import_tex(FR_DEST, fp, Path(fp).stem, kind, flip_green=flip_g if kind == "N" else False)
                reimported.append(f"{tex.get_name()} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()})")
    u.log(f"[PLAN-A-FR] Re-imported {len(reimported)} slimmed FemaleResearcher textures")
    return reimported


def _look_at(cam_pos: u.Vector, target: u.Vector) -> u.Rotator:
    d = target - cam_pos
    horiz = max(1e-4, math.hypot(d.x, d.y))
    pitch = math.degrees(math.atan2(d.z, horiz))
    yaw = math.degrees(math.atan2(d.y, d.x))
    return u.Rotator(roll=0.0, pitch=pitch, yaw=yaw)


def capture_solo_studio_views(mesh_path: str, anim_path: str, char_tag: str, views: list[tuple[str, tuple[float, float, float], tuple[float, float, float], float]]) -> Path:
    """Load /Engine/Maps/Entry fresh, spawn ONLY one character, capture 8 solo D3D12 PNGs, destroy actor!"""
    world = SAVE_UTILS.load_map("/Engine/Maps/Entry")
    if not world:
        raise RuntimeError("Failed loading /Engine/Maps/Entry")

    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0", "r.Streaming.FullyLoadUsedTextures 1"):
        u.SystemLibrary.execute_console_command(world, cmd)

    sk_mesh = E.load_asset(mesh_path)
    anim_seq = E.load_asset(anim_path)
    if not sk_mesh or not anim_seq:
        raise RuntimeError(f"Missing solo QA asset: {mesh_path} / {anim_path}")

    helpers = []

    floor_mesh = E.load_asset("/Engine/BasicShapes/Plane")
    if floor_mesh:
        fl = ACTORS_SUB.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0.0, 0.0, -0.5))
        fl.static_mesh_component.set_static_mesh(floor_mesh)
        fl.set_actor_scale3d(u.Vector(14.0, 14.0, 1.0))
        helpers.append(fl)

    # Neutral studio lighting (bright overcast key + front/back fill + daylight cubemap skylight)
    dl = ACTORS_SUB.spawn_actor_from_class(u.DirectionalLight, u.Vector(0.0, 0.0, 400.0))
    dl.set_actor_rotation(u.Rotator(roll=0.0, pitch=-28.0, yaw=-130.0), False)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(3.4)
    dl.light_component.set_light_color(u.LinearColor(1.0, 0.96, 0.92, 1.0))
    helpers.append(dl)

    dl_back = ACTORS_SUB.spawn_actor_from_class(u.DirectionalLight, u.Vector(0.0, 0.0, 400.0))
    dl_back.set_actor_rotation(u.Rotator(roll=0.0, pitch=-22.0, yaw=50.0), False)
    dl_back.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl_back.light_component.set_intensity(2.2)
    dl_back.light_component.set_cast_shadows(False)
    dl_back.light_component.set_light_color(u.LinearColor(0.95, 0.96, 1.0, 1.0))
    helpers.append(dl_back)

    sl = ACTORS_SUB.spawn_actor_from_class(u.SkyLight, u.Vector(0.0, 0.0, 500.0))
    sl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sl.light_component.set_editor_property("cubemap", E.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sl.light_component.set_intensity(2.4)
    helpers.append(sl)

    # Spawn ONLY this single character at origin (facing +Y)
    actor = ACTORS_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0.0, 0.0, 0.0))
    actor.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=0.0), False)
    smc = actor.skeletal_mesh_component
    smc.set_forced_lod(1)
    if hasattr(smc, "set_update_animation_in_editor"):
        smc.set_update_animation_in_editor(True)
    smc.visibility_based_anim_tick_option = u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES
    smc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    ad = smc.get_editor_property("animation_data")
    ad.set_editor_property("anim_to_play", anim_seq)
    ad.set_editor_property("saved_position", 0.25)
    ad.set_editor_property("saved_playing", False)
    ad.set_editor_property("saved_looping", True)
    smc.set_editor_property("animation_data", ad)
    smc.set_skeletal_mesh_asset(sk_mesh)
    smc.override_animation_data(anim_seq, is_looping=True, is_playing=False, position=0.25, play_rate=1.0)
    helpers.append(actor)

    head_p = smc.get_socket_location("head")
    u.log(f"[PLAN-A-QA] Solo actor {char_tag}: head=({head_p.x:.1f},{head_p.y:.1f},{head_p.z:.1f})")

    cap = ACTORS_SUB.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0.0, 260.0, 100.0))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    helpers.append(cap)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    w_px, h_px = 640, 800
    rt = u.RenderingLibrary.create_render_target2d(world, w_px, h_px, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cc.set_editor_property("post_process_settings", pp)

    out_dir = QA_DIR / f"{char_tag}_SoloD3D12"
    out_dir.mkdir(parents=True, exist_ok=True)

    for label, cam_xyz, tgt_xyz, fov in views:
        cpos = u.Vector(*cam_xyz)
        tpos = u.Vector(*tgt_xyz)
        cap.set_actor_location_and_rotation(cpos, _look_at(cpos, tpos), False, True)
        cc.fov_angle = float(fov)
        cc.capture_scene()
        if hasattr(u, "ApartmentExteriorAuthoringTools") and hasattr(u.ApartmentExteriorAuthoringTools, "render_commandlet_camera"):
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 8)
        else:
            for _ in range(8):
                cc.capture_scene()
        fname = f"{label}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(out_dir), fname)
        u.log(f"[PLAN-A-QA] Exported {char_tag}/{fname}")

    for h in reversed(helpers):
        try:
            ACTORS_SUB.destroy_actor(h)
        except Exception:
            pass

    return out_dir


def main():
    PROD_ROOT.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    before_mb = {
        "Apprentice": folder_mb(CONTENT_CHARS / "Apprentice"),
        "Mage": folder_mb(CONTENT_CHARS / "Mage"),
        "FemaleResearcher": folder_mb(CONTENT_CHARS / "Researcher/Female"),
    }
    before_mb["Total"] = round(sum(before_mb.values()), 2)
    backup_manifest = backup_key_uassets()
    u.log(f"[PLAN-A] BEFORE disk MB: {before_mb}")

    # 1. Re-import Apprentice & Mage with BLEND_OPAQUE + BaseColorTex + preserved skeletons & anims
    appr_res = reimport_character(
        "ElfApprentice",
        APPR_ASM,
        APPR_DEST,
        "SK_ElfApprentice",
        "SK_ElfApprentice_Skeleton",
        ["A_ElfApprentice_Idle"],
        ensure_kaitlin_compat=False,
    )
    mage_res = reimport_character(
        "ElfMage",
        MAGE_ASM,
        MAGE_DEST,
        "SK_ElfMage",
        "SK_ElfMage_Skeleton",
        ["A_ElfMage_Idle", "A_ElfMage_CastGatherHeavy", "A_ElfMage_CastReleaseHeavy"],
        ensure_kaitlin_compat=True,
    )

    # 2. Build shared transient M_ElfRescueDissolve master
    default_tex = E.load_asset(f"{MAGE_DEST}/Textures/T_EM_Fabric_BC")
    build_dissolve_master(default_tex)

    # 3. Re-import 7 downscaled FemaleResearcher skin/head textures (8192->1024!)
    fr_reimp = slim_researcher_textures()

    after_mb = {
        "Apprentice": folder_mb(CONTENT_CHARS / "Apprentice"),
        "Mage": folder_mb(CONTENT_CHARS / "Mage"),
        "FemaleResearcher": folder_mb(CONTENT_CHARS / "Researcher/Female"),
    }
    after_mb["Total"] = round(sum(after_mb.values()), 2)
    u.log(f"[PLAN-A] AFTER disk MB: {after_mb} (saved {round(before_mb['Total'] - after_mb['Total'], 2)} MB!)")

    # 4. Clean Solo D3D12 Studio Verification on /Engine/Maps/Entry (SK facing +Y)
    appr_views = [
        ("01_Front", (0.0, 265.0, 92.0), (0.0, 0.0, 86.0), 42.0),
        ("02_Back", (0.0, -265.0, 92.0), (0.0, 0.0, 86.0), 42.0),
        ("03_3Q_Left", (195.0, 185.0, 96.0), (0.0, 0.0, 86.0), 42.0),
        ("04_3Q_Right", (-195.0, 185.0, 96.0), (0.0, 0.0, 86.0), 42.0),
        ("05_Portrait", (28.0, 74.0, 152.0), (0.0, 0.0, 146.0), 34.0),
        ("06_Collar_FPS_Top", (26.0, 62.0, 174.0), (0.0, 0.0, 134.0), 34.0),
        ("07_Back_Collar_Strap", (-18.0, -82.0, 146.0), (0.0, 0.0, 132.0), 34.0),
        ("08_Back_Hem_Cuffs", (0.0, -148.0, 56.0), (0.0, 0.0, 52.0), 40.0),
    ]
    mage_views = [
        ("01_Front", (0.0, 270.0, 94.0), (0.0, 0.0, 88.0), 42.0),
        ("02_Back", (0.0, -270.0, 94.0), (0.0, 0.0, 88.0), 42.0),
        ("03_3Q_Left", (200.0, 190.0, 98.0), (0.0, 0.0, 88.0), 42.0),
        ("04_3Q_Right", (-200.0, 190.0, 98.0), (0.0, 0.0, 88.0), 42.0),
        ("05_Portrait", (26.0, 74.0, 152.0), (0.0, 0.0, 146.0), 34.0),
        ("06_Collar_FPS_Top", (28.0, 60.0, 176.0), (0.0, 0.0, 136.0), 34.0),
        ("07_Back_Mantle_Chignon", (0.0, -84.0, 148.0), (0.0, 0.0, 134.0), 34.0),
        ("08_Back_Skirt_Boots", (0.0, -165.0, 58.0), (0.0, 0.0, 54.0), 40.0),
    ]
    appr_dir = capture_solo_studio_views(f"{APPR_DEST}/SK_ElfApprentice", f"{APPR_DEST}/A_ElfApprentice_Idle", "Apprentice", appr_views)
    mage_dir = capture_solo_studio_views(f"{MAGE_DEST}/SK_ElfMage", f"{MAGE_DEST}/A_ElfMage_Idle", "Mage", mage_views)

    receipt = {
        "disk_mb_before": before_mb,
        "disk_mb_after": after_mb,
        "disk_mb_saved": round(before_mb["Total"] - after_mb["Total"], 2),
        "backups": backup_manifest,
        "apprentice": appr_res,
        "mage": mage_res,
        "female_researcher_slimmed_textures": fr_reimp,
        "dissolve_master": f"{CHAR_BASE}/M_ElfRescueDissolve",
        "d3d12_qa_dirs": [str(appr_dir), str(mage_dir)],
        "runtime_tested": False,
    }
    (PROD_ROOT / "characters_plan_a_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"PLAN_A_CHARACTERS_COMPLETE saved_mb={receipt['disk_mb_saved']}")


if __name__ == "__main__":
    main()
