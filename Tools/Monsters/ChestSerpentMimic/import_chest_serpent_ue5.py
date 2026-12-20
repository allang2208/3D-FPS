"""Headless UE 5.8 (-NullRHI) Importer for Elite Monster 「宝箱蛇 (AChestSerpentElite / SK_ChestSerpent)」.

Imports & configures all 27 UE 5.8 packages into `/Game/Monsters/MineZombies/ChestSerpent/`
(covered by existing AlwaysCook `/Game/Monsters/MineZombies` in DefaultGame.ini!):
  1. 12x Streamable PBR Textures (`Textures/`, `NeverStream=False`):
       - `T_ChestSerpent_Chest_{BC,N,ORM}` (4K Meshy Ornate Chest, Fangs, Tongue, Roots & Chains)
       - `T_ChestSerpent_Scale_{BC,N,ORM}` (2K Seam-Calibrated Sculptural Python Scales & Ventral Scutes)
       - `T_ChestSerpent_OralFlesh_{BC,N,ORM}` (2K Gum-Matched Wet Oral Palate & Deep Gullet)
       - `T_ChestSerpent_ParasiticRoot_{BC,N,ORM}` (1K Meshy-Calibrated Crimson Parasitic Vines)
  2. 4x Clean SM6 PBR Materials (`Materials/`, `UsedWithSkeletalMesh=True`):
       - `M_ChestSerpent_Chest`, `M_ChestSerpent_Scale`, `M_ChestSerpent_OralFlesh`, `M_ChestSerpent_ParasiticRoot`
  3. SkeletalMesh + 3-Tier LODs + Skeleton + 17-Body Combat PhysicsAsset (`Meshes/`):
       - `SK_ChestSerpent` (LOD0 ~54k / LOD1 ~23k / LOD2 ~8.5k tris, 4 clean material slots, 32 bones)
       - `SK_ChestSerpent_Skeleton`
       - `SK_ChestSerpent_PhysicsAsset` baked via C++ `AChestSerpentElite::PrepareChestSerpentPhysics`
  4. 8x 60fps Biomechanical AnimSequences (`Animations/`):
       - `A_ChestSerpent_{Idle,Slither,JawBite,LungeBite,TailSweep,Hit,Stagger,Death}`

Run via:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "D:/FPS3D/FPSGAME/FPSGAME.uproject" ^
      -run=pythonscript -script="D:/FPS3D/FPSGAME/Tools/Monsters/ChestSerpentMimic/import_chest_serpent_ue5.py" ^
      -unattended -nop4 -nosplash -nullrhi -stdout -NoLiveCoding -NoAssetRegistryCacheWrite
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC_ROOT     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChestSerpentMimic")
TEX_DIR      = SRC_ROOT / "Textures"
CHAR_EXP_DIR = SRC_ROOT / "Exports" / "Character"
ANIM_EXP_DIR = SRC_ROOT / "Exports" / "Animations"
PROD_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/ChestSerpentMimic/V1_20261212")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_chest_serpent_import_receipt.json"

DEST_ROOT = "/Game/Monsters/MineZombies/ChestSerpent"
DST_TEX   = f"{DEST_ROOT}/Textures"
DST_MAT   = f"{DEST_ROOT}/Materials"
DST_MESH  = f"{DEST_ROOT}/Meshes"
DST_ANIM  = f"{DEST_ROOT}/Animations"

# Classic FBX importer for deterministic 3-tier LODs & 60fps AnimSequences
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

MAT_SPECS = [
    ("M_ChestSerpent_Chest",         "T_ChestSerpent_Chest",         0.10, 1.00, False),
    ("M_ChestSerpent_Scale",         "T_ChestSerpent_Scale",         0.00, 1.15, False),
    ("M_ChestSerpent_OralFlesh",     "T_ChestSerpent_OralFlesh",     0.00, 1.10, True),
    ("M_ChestSerpent_ParasiticRoot", "T_ChestSerpent_ParasiticRoot", 0.00, 1.15, False),
]

ANIM_CLIPS = [
    "A_ChestSerpent_Idle",
    "A_ChestSerpent_Slither",
    "A_ChestSerpent_JawBite",
    "A_ChestSerpent_LungeBite",
    "A_ChestSerpent_TailSweep",
    "A_ChestSerpent_Hit",
    "A_ChestSerpent_Stagger",
    "A_ChestSerpent_Death",
]


def must_load(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required UE asset missing: {path}")
    return obj


def save_strict(asset, label: str) -> None:
    if not asset or not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"save_loaded_asset FAILED: {label}")
    u.log_warning(f"[SAVED] {label} -> {asset.get_path_name()}")


def import_texture(png_path: Path, asset_name: str, kind: str):
    """Import PNG into DST_TEX with exact compression, sRGB, flip_green (for OpenGL normals), and streaming ON."""
    if not png_path.exists():
        raise FileNotFoundError(png_path)
    EAL.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = must_load(f"{DST_TEX}/{asset_name}")
    tex.set_editor_property("never_stream", False)
    if kind == "BC":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
    elif kind == "N":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", True)
    elif kind == "ORM":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    save_strict(tex, asset_name)
    return tex


def build_pbr_material(mat_name: str, tex_bc, tex_n, tex_orm, rough_bias: float, nrm_strength: float, two_sided: bool):
    """Build clean SM6 SkeletalMesh PBR material with BC, R=AO, G=Roughness, B=Metallic, and Normal."""
    EAL.make_directory(DST_MAT)
    m_path = f"{DST_MAT}/{mat_name}"
    m = u.load_asset(m_path) if EAL.does_asset_exist(m_path) else TOOLS.create_asset(
        mat_name, DST_MAT, u.Material, u.MaterialFactoryNew()
    )
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", bool(two_sided))
    MEL.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)

    def node(cls, x=0, y=0):
        return MEL.create_material_expression(m, cls, x, y)

    def wire(src, dst, pin):
        n, outp = src if isinstance(src, tuple) else (src, "")
        if not MEL.connect_material_expressions(n, outp, dst, pin):
            raise RuntimeError(f"[{mat_name}] Failed wiring {outp} -> {pin}")

    def out_mp(src, mp_name: str):
        n, outp = src if isinstance(src, tuple) else (src, "")
        if not MEL.connect_material_property(n, outp, getattr(u.MaterialProperty, "MP_" + mp_name)):
            raise RuntimeError(f"[{mat_name}] Failed output {mp_name}")

    s_bc = node(u.MaterialExpressionTextureSample, -620, -240)
    s_bc.set_editor_property("texture", tex_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    s_orm = node(u.MaterialExpressionTextureSample, -620, 40)
    s_orm.set_editor_property("texture", tex_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    s_nrm = node(u.MaterialExpressionTextureSample, -620, 320)
    s_nrm.set_editor_property("texture", tex_n)
    s_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    out_mp((s_bc, "RGB"), "BASE_COLOR")
    out_mp((s_orm, "R"), "AMBIENT_OCCLUSION")
    out_mp((s_orm, "B"), "METALLIC")

    if abs(rough_bias) > 1e-4:
        add_r = node(u.MaterialExpressionAdd, -300, 80)
        add_r.set_editor_property("const_b", float(rough_bias))
        wire((s_orm, "G"), add_r, "A")
        sat_r = node(u.MaterialExpressionSaturate, -140, 80)
        wire(add_r, sat_r, "")
        out_mp(sat_r, "ROUGHNESS")
    else:
        out_mp((s_orm, "G"), "ROUGHNESS")

    # Normal maps already carry calibrated baked relief strength -> wire directly (lean SM6 shader!)
    out_mp((s_nrm, "RGB"), "NORMAL")

    MEL.recompile_material(m)
    save_strict(m, mat_name)
    return m


def import_skeletal_mesh(mat_map: dict):
    EAL.make_directory(DST_MESH)
    lod0_fbx = CHAR_EXP_DIR / "SK_ChestSerpent_LOD0.fbx"
    if not lod0_fbx.exists():
        raise FileNotFoundError(lod0_fbx)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = True
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH

    sd = opts.skeletal_mesh_import_data
    for k, v in (
        ("import_mesh_lods", False),
        ("vertex_color_import_option", u.VertexColorImportOption.REPLACE),
        ("use_t0_as_ref_pose", True),
        ("preserve_smoothing_groups", True),
        ("convert_scene", True),
        ("convert_scene_unit", False),
        ("import_uniform_scale", 1.0),
    ):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass

    task = u.AssetImportTask()
    task.filename = str(lod0_fbx)
    task.destination_path = DST_MESH
    task.destination_name = "SK_ChestSerpent"
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sk = must_load(f"{DST_MESH}/SK_ChestSerpent")
    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if not skel or not phys:
        raise RuntimeError(f"Skeleton or PhysicsAsset missing: skel={skel} phys={phys}")

    # Assign our 4 clean SM6 PBR materials by slot name!
    mats = list(sk.get_editor_property("materials"))
    assigned = []
    for i, slot in enumerate(mats):
        sname = str(slot.get_editor_property("material_slot_name"))
        chosen = None
        for key, mat_obj in mat_map.items():
            if key in sname:
                chosen = mat_obj
                break
        if chosen is None:
            # Fallback by index order: Chest, Scale, OralFlesh, ParasiticRoot
            fallback_keys = list(mat_map.keys())
            chosen = mat_map[fallback_keys[min(i, len(fallback_keys) - 1)]]
        slot.set_editor_property("material_interface", chosen)
        assigned.append((i, sname, chosen.get_name()))
    sk.set_editor_property("materials", mats)
    u.log_warning(f"[MAT_SLOTS] {assigned}")

    # Import explicit LOD1 & LOD2
    lod_ok = {}
    for lod_i in (1, 2):
        lod_fbx = CHAR_EXP_DIR / f"SK_ChestSerpent_LOD{lod_i}.fbx"
        if lod_fbx.exists():
            ok = bool(SK_SUB.import_lod(sk, lod_i, str(lod_fbx)))
            lod_ok[f"LOD{lod_i}"] = ok
            u.log_warning(f"[LOD_IMPORT] LOD{lod_i} ok={ok} <- {lod_fbx.name}")

    # Bake 17-body CTF_UseSimpleAsComplex Combat Hitbox PhysicsAsset via compiled C++!
    phys_ok = False
    if hasattr(u, "ChestSerpentElite") and hasattr(u.ChestSerpentElite, "prepare_chest_serpent_physics"):
        phys_ok = bool(u.ChestSerpentElite.prepare_chest_serpent_physics(sk, True))
        if not phys_ok:
            raise RuntimeError("AChestSerpentElite::PrepareChestSerpentPhysics returned False!")
        u.log_warning("[PHYS_OK] Baked 17-body combat PhysicsAsset via C++ PrepareChestSerpentPhysics!")
    else:
        raise RuntimeError("ChestSerpentElite.prepare_chest_serpent_physics not found — build FPSGAMEEditor first!")

    save_strict(skel, "SK_ChestSerpent_Skeleton")
    save_strict(phys, "SK_ChestSerpent_PhysicsAsset")
    save_strict(sk, "SK_ChestSerpent")
    return sk, skel, phys, lod_ok, assigned


def import_anim(clip_name: str, skel, sk) -> dict:
    src_fbx = ANIM_EXP_DIR / f"{clip_name}.fbx"
    if not src_fbx.exists():
        raise FileNotFoundError(src_fbx)
    EAL.make_directory(DST_ANIM)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skel
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION

    ao = opts.anim_sequence_import_data
    for k, v in (
        ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
        ("import_meshes_in_bone_hierarchy", False),
        ("use_default_sample_rate", False),
        ("custom_sample_rate", 60),
        ("import_bone_tracks", True),
        ("remove_redundant_keys", False),
        ("convert_scene", True),
        ("convert_scene_unit", False),
        ("import_uniform_scale", 1.0),
    ):
        try:
            ao.set_editor_property(k, v)
        except Exception:
            pass

    task = u.AssetImportTask()
    task.filename = str(src_fbx)
    task.destination_path = DST_ANIM
    task.destination_name = clip_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    anim = must_load(f"{DST_ANIM}/{clip_name}")
    try:
        anim.set_preview_mesh(sk)
    except Exception:
        pass
    play_len = float(anim.get_play_length())
    save_strict(anim, clip_name)
    return {"name": clip_name, "play_length_s": round(play_len, 4), "path": anim.get_path_name()}


def main() -> None:
    t0 = time.time()
    mat_map = {}
    tex_list = []

    for mat_name, tex_prefix, rough_bias, nrm_strength, two_sided in MAT_SPECS:
        t_bc  = import_texture(TEX_DIR / f"{tex_prefix}_BC.png",  f"{tex_prefix}_BC",  "BC")
        t_n   = import_texture(TEX_DIR / f"{tex_prefix}_N.png",   f"{tex_prefix}_N",   "N")
        t_orm = import_texture(TEX_DIR / f"{tex_prefix}_ORM.png", f"{tex_prefix}_ORM", "ORM")
        tex_list.extend([t_bc.get_path_name(), t_n.get_path_name(), t_orm.get_path_name()])
        mat_map[mat_name] = build_pbr_material(mat_name, t_bc, t_n, t_orm, rough_bias, nrm_strength, two_sided)

    sk, skel, phys, lod_ok, assigned = import_skeletal_mesh(mat_map)
    bounds = sk.get_bounds()
    b_org = [round(bounds.origin.x, 2), round(bounds.origin.y, 2), round(bounds.origin.z, 2)]
    b_ext = [round(bounds.box_extent.x, 2), round(bounds.box_extent.y, 2), round(bounds.box_extent.z, 2)]

    anims = [import_anim(c, skel, sk) for c in ANIM_CLIPS]

    receipt = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 2),
        "mesh": sk.get_path_name(),
        "skeleton": skel.get_path_name(),
        "physics_asset": phys.get_path_name(),
        "bounds_origin_cm": b_org,
        "bounds_extent_cm": b_ext,
        "lod_import": lod_ok,
        "material_slots": assigned,
        "textures": tex_list,
        "animations": anims,
        "total_packages_saved": len(tex_list) + len(mat_map) + 3 + len(anims),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log_warning(f"[UE_IMPORT_DONE] packages={receipt['total_packages_saved']} bounds_ext={b_ext} receipt={RECEIPT_PATH}")


if __name__ == "__main__":
    main()
