"""Headless UE 5.8 Importer for Blue Crystal Symbiont Researcher (/Game/Monsters/MineZombies/BlueCrystalResearcher/).

Imports & wires into /Game/Monsters/MineZombies/BlueCrystalResearcher/ (auto-covered by DefaultGame.ini Cook!):
  - 5x 2K PBR Texture Sets (Skin [derived from MinerZombie], Coat, Shirt, Trousers, Leather/Brass/Paper Atlas)
  - 4K OptiX-Baked Crystal Maps (SculptN, BakeMask, 2K WorldAO) + 3x 1K Prop Crystal Bake Sets
  - Zero-Shader-Duplication Master Reuse:
      * MI_CrystalResearcher_Crystal     -> inherits /Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal
      * MI_CrystalResearcher_HostRock    -> inherits /Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock
      * MI_CrystalResearcher_Prop{Needle,Spike,Debris} -> inherit M_BlueCrystalSpider_Crystal w/ dedicated 1K baked maps
      * 5x SkeletalMesh-compatible PBR Materials (Skin, Coat, Shirt, Trousers, LeatherBoot)
      * M_CrystalResearcher_VialGlass    -> Translucent specimen glass vial material
  - SK_BlueCrystalResearcher (70-bone scaled 1.12x SKM_Jason_body skeleton, explicit LOD0/LOD1/LOD2, REPLACE VertexColors)
  - 3x Combat StaticMeshes: SM_CrystalResearcher_{Needle,VeinSpike,HeadDebris}
  - 8x 60fps AnimSequences: Idle, Walk, NeedleVolley, VeinErupt, ResonancePulse, Hit, Stagger, Death
  - 5x 48kHz/24-bit SoundWaves: NeedleCharge, NeedleFire, VeinErupt, ResonancePulse, DeathShatter
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC       = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher")
TEX_DIR   = SRC / "Textures"
CHAR_DIR  = SRC / "Exports" / "Character"
PROP_DIR  = SRC / "Exports" / "Props"
ANIM_DIR  = SRC / "Exports" / "Animations"
AUDIO_DIR = SRC / "Audio" / "Master48k"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalResearcher\V1_20261208")
PROD_DIR.mkdir(parents=True, exist_ok=True)

DEST = "/Game/Monsters/MineZombies/BlueCrystalResearcher"
SPIDER_MATS = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB   = u.MaterialEditingLibrary
EAL   = u.EditorAssetLibrary

receipt = {
    "feature": "BlueCrystalResearcher_V1_20261208",
    "package_root": DEST,
    "textures": {},
    "materials": {},
    "skeletal_mesh": {},
    "static_meshes": {},
    "animations": {},
    "audio": {},
    "runtime_tested": False,
    "timestamp": time.time(),
}


def must_load(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required UE asset missing: {path}")
    return obj


def save_asset(asset, retries: int = 6):
    for i in range(retries):
        if EAL.save_loaded_asset(asset, only_if_is_dirty=False):
            return
        if i + 1 < retries:
            time.sleep(1.5)
    raise RuntimeError(f"Failed saving asset: {asset.get_path_name()}")


def node(mat, kind, x=0, y=0, **props):
    n = LIB.create_material_expression(mat, kind, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(a, b, pin=None, output=""):
    names = [str(n) for n in LIB.get_material_expression_input_names(b)]
    if pin is None:
        pin = names[0]
    if pin not in names:
        pin = next((n for n in names if n.replace(" ", "") == pin.replace(" ", "")), pin)
    if not LIB.connect_material_expressions(a, output, b, pin):
        raise RuntimeError(f"Failed wiring {output} -> {pin} (available: {names})")


def prop(n, mp, output=""):
    if not LIB.connect_material_property(n, output, mp):
        raise RuntimeError(f"Failed connecting material property {mp}")


def import_texture(src_path: Path, asset_name: str, is_srgb: bool, is_normal: bool, max_size: int = 2048):
    if not src_path.exists():
        raise RuntimeError(f"Missing texture file: {src_path}")
    dest_dir = f"{DEST}/Textures"
    EAL.make_directory(dest_dir)
    t = u.AssetImportTask()
    t.filename = str(src_path)
    t.destination_name = asset_name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    TOOLS.import_asset_tasks([t])

    tex = u.load_asset(f"{dest_dir}/{asset_name}")
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed importing Texture2D: {asset_name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", max_size)
    if is_normal:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", False)
    elif not is_srgb:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    save_asset(tex)
    receipt["textures"][asset_name] = tex.get_path_name()
    return tex


def make_or_reset_mat(name: str, is_skeletal: bool = True, two_sided: bool = False):
    pkg_dir = f"{DEST}/Materials"
    EAL.make_directory(pkg_dir)
    pkg = f"{pkg_dir}/{name}"
    if EAL.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        LIB.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed creating material: {pkg}")
    mat.set_editor_property("two_sided", two_sided)
    if is_skeletal:
        mat.set_editor_property("used_with_skeletal_mesh", True)
    return mat


def make_mi(name: str, parent_mat, tex_params: dict | None = None, scalar_params: dict | None = None):
    pkg_dir = f"{DEST}/Materials"
    EAL.make_directory(pkg_dir)
    pkg = f"{pkg_dir}/{name}"
    if EAL.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
    else:
        mi = TOOLS.create_asset(name, pkg_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent_mat)
    if tex_params:
        for k, v in tex_params.items():
            LIB.set_material_instance_texture_parameter_value(mi, k, v)
    if scalar_params:
        for k, v in scalar_params.items():
            LIB.set_material_instance_scalar_parameter_value(mi, k, float(v))
    LIB.update_material_instance(mi)
    save_asset(mi)
    receipt["materials"][name] = mi.get_path_name()
    return mi


def build_pbr_mat(
    name: str,
    t_bc,
    t_n,
    t_orm,
    two_sided: bool = False,
    normal_str: float = 1.0,
    specular: float = 0.36,
    cloth_sheen: float = 0.0,
    sheen_tint: tuple[float, float, float] = (0.34, 0.34, 0.31),
):
    mat = make_or_reset_mat(name, is_skeletal=True, two_sided=two_sided)
    s_bc = node(mat, u.MaterialExpressionTextureSample, -620, -260, texture=t_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_n  = node(mat, u.MaterialExpressionTextureSample, -620,    0, texture=t_n,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    s_o  = node(mat, u.MaterialExpressionTextureSample, -620,  260, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    c_sp = node(mat, u.MaterialExpressionConstant, -220, 140, r=float(specular))

    if cloth_sheen > 1e-3:
        # SM6 Cloth Micro-Fiber Velvet Sheen: subtle grazing Fresnel dust/nap rim lift -> tactile woven cloth!
        fres = node(mat, u.MaterialExpressionFresnel, -620, -480, exponent=3.8, base_reflect_fraction=0.02)
        c_sh = node(mat, u.MaterialExpressionConstant, -620, -370, r=float(cloth_sheen))
        mul_s = node(mat, u.MaterialExpressionMultiply, -410, -430)
        wire(fres, mul_s, "A")
        wire(c_sh, mul_s, "B")
        c_tint = node(mat, u.MaterialExpressionConstant3Vector, -410, -560, constant=u.LinearColor(float(sheen_tint[0]), float(sheen_tint[1]), float(sheen_tint[2]), 1.0))
        lerp_bc = node(mat, u.MaterialExpressionLinearInterpolate, -210, -320)
        wire(s_bc, lerp_bc, "A", "RGB")
        wire(c_tint, lerp_bc, "B")
        wire(mul_s, lerp_bc, "Alpha")
        prop(lerp_bc, u.MaterialProperty.MP_BASE_COLOR, "")
    else:
        prop(s_bc, u.MaterialProperty.MP_BASE_COLOR, "RGB")

    if abs(normal_str - 1.0) > 1e-3:
        mul_n = node(mat, u.MaterialExpressionMultiply, -220, 0)
        sc_n  = node(mat, u.MaterialExpressionConstant3Vector, -380, 90, constant=u.LinearColor(float(normal_str), float(normal_str), 1.0, 1.0))
        wire(s_n,  mul_n, "A", "RGB")
        wire(sc_n, mul_n, "B", "")
        prop(mul_n, u.MaterialProperty.MP_NORMAL, "")
    else:
        prop(s_n, u.MaterialProperty.MP_NORMAL, "RGB")
    prop(c_sp, u.MaterialProperty.MP_SPECULAR)
    prop(s_o, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
    prop(s_o, u.MaterialProperty.MP_ROUGHNESS, "G")
    prop(s_o, u.MaterialProperty.MP_METALLIC, "B")

    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["materials"][name] = mat.get_path_name()
    return mat


def build_vial_glass_mat():
    mat = make_or_reset_mat("M_CrystalResearcher_VialGlass", is_skeletal=True, two_sided=True)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    c_col = node(mat, u.MaterialExpressionConstant3Vector, -360, -180, constant=u.LinearColor(0.68, 0.80, 0.90, 1.0))
    c_rgh = node(mat, u.MaterialExpressionConstant, -360, -40, r=0.10)
    c_spc = node(mat, u.MaterialExpressionConstant, -360,  40, r=0.92)
    fres  = node(mat, u.MaterialExpressionFresnel, -420, 180, exponent=3.4, base_reflect_fraction=0.10)
    lerp  = node(mat, u.MaterialExpressionLinearInterpolate, -180, 180, const_a=0.16, const_b=0.68)
    wire(fres, lerp, "Alpha")
    prop(c_col, u.MaterialProperty.MP_BASE_COLOR)
    prop(c_rgh, u.MaterialProperty.MP_ROUGHNESS)
    prop(c_spc, u.MaterialProperty.MP_SPECULAR)
    prop(lerp,  u.MaterialProperty.MP_OPACITY)
    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["materials"]["M_CrystalResearcher_VialGlass"] = mat.get_path_name()
    return mat


def bind_skeletal_materials(sk: u.SkeletalMesh, slot_map: dict[str, object]):
    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    bound = []
    for idx, osm in enumerate(old_mats):
        sn = str(osm.get_editor_property("material_slot_name"))
        target = slot_map.get(sn)
        if target is None:
            for k, v in slot_map.items():
                if k.lower() in sn.lower():
                    target = v
                    break
        if target is None:
            raise RuntimeError(f"Unmapped SkeletalMesh material slot[{idx}] = {sn}")
        sm = u.SkeletalMaterial()
        sm.set_editor_property("material_interface", target)
        sm.set_editor_property("material_slot_name", u.Name(sn))
        try:
            sm.set_editor_property("imported_material_slot_name", u.Name(sn))
        except Exception:
            pass
        new_mats.append(sm)
        bound.append({"idx": idx, "slot": sn, "material": target.get_path_name()})
    sk.set_editor_property("materials", new_mats)
    save_asset(sk)
    return bound


def import_researcher_skeletal(slot_map: dict[str, object]):
    dest_dir = f"{DEST}/Meshes"
    EAL.make_directory(dest_dir)
    asset_name = "SK_BlueCrystalResearcher"

    # Clean prior animations & mesh/skeleton on clean re-import
    for fbx_a in sorted(ANIM_DIR.glob("A_CrystalResearcher_*.fbx")):
        ap = f"{DEST}/Animations/{fbx_a.stem}"
        if EAL.does_asset_exist(ap):
            EAL.delete_asset(ap)
    for suf in ("", "_Skeleton", "_PhysicsAsset"):
        p = f"{dest_dir}/{asset_name}{suf}"
        if EAL.does_asset_exist(p):
            EAL.delete_asset(p)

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
    t.filename = str(CHAR_DIR / "SK_BlueCrystalResearcher_LOD0.fbx")
    t.destination_name = asset_name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sk = u.load_asset(f"{dest_dir}/{asset_name}")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError("Failed importing SK_BlueCrystalResearcher")

    lod_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_imported = []
    for lod_idx, lod_file in [(1, CHAR_DIR / "SK_BlueCrystalResearcher_LOD1.fbx"), (2, CHAR_DIR / "SK_BlueCrystalResearcher_LOD2.fbx")]:
        if lod_sub and lod_file.exists():
            res = lod_sub.import_lod(sk, lod_idx, str(lod_file))
            lod_imported.append({"lod": lod_idx, "result": int(res)})

    bound = bind_skeletal_materials(sk, slot_map)
    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if skel:
        save_asset(skel)
    if phys:
        save_asset(phys)
    save_asset(sk)

    b = sk.get_bounds()
    receipt["skeletal_mesh"] = {
        "path": sk.get_path_name(),
        "skeleton": skel.get_path_name() if skel else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "bounds_origin": [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)],
        "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
        "lods_imported": lod_imported,
        "materials": bound,
    }
    print("[OK] SkeletalMesh imported:", json.dumps(receipt["skeletal_mesh"], ensure_ascii=False))
    return sk, skel


def import_static_prop(fbx_path: Path, name: str, m_rock, m_crystal):
    dest_dir = f"{DEST}/Props"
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
    sd.auto_generate_collision = True
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE

    t = u.AssetImportTask()
    t.filename = str(fbx_path)
    t.destination_name = name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = u.load_asset(f"{dest_dir}/{name}")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {name}")

    old_mats = list(sm.get_editor_property("static_materials"))
    new_mats = u.Array(u.StaticMaterial)
    for idx, osm in enumerate(old_mats):
        sn = str(osm.get_editor_property("material_slot_name"))
        target = m_crystal if ("crystal" in sn.lower() or len(old_mats) == 1) else m_rock
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", target)
        nsm.set_editor_property("material_slot_name", u.Name(sn))
        new_mats.append(nsm)
    sm.set_editor_property("static_materials", new_mats)
    save_asset(sm)

    b = sm.get_bounds()
    receipt["static_meshes"][name] = {
        "path": sm.get_path_name(),
        "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
    }
    print(f"[OK] StaticMesh {name}: extent={receipt['static_meshes'][name]['bounds_extent']}")
    return sm


def import_animations(skel: u.Skeleton):
    dest_dir = f"{DEST}/Animations"
    EAL.make_directory(dest_dir)
    fbx_files = sorted(ANIM_DIR.glob("A_CrystalResearcher_*.fbx"))
    if len(fbx_files) != 8:
        raise RuntimeError(f"Expected 8 animations, found {len(fbx_files)}")
    for fbx_path in fbx_files:
        name = fbx_path.stem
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
        at.filename = str(fbx_path)
        at.destination_name = name
        at.destination_path = dest_dir
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])
        aseq = u.load_asset(f"{dest_dir}/{name}")
        if not isinstance(aseq, u.AnimSequence):
            raise RuntimeError(f"AnimSequence import failed: {name}")
        for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
            try:
                aseq.set_editor_property(k, v)
            except Exception:
                pass
        save_asset(aseq)
        dur = float(aseq.get_play_length())
        receipt["animations"][name] = {"path": aseq.get_path_name(), "seconds": round(dur, 3)}
        print(f"[OK] Anim {name}: {dur:.2f}s")


def import_audio():
    dest_dir = f"{DEST}/Audio"
    EAL.make_directory(dest_dir)
    for wav in sorted(AUDIO_DIR.glob("S_CrystalResearcher_*.wav")):
        name = wav.stem
        t = u.AssetImportTask()
        t.filename = str(wav)
        t.destination_name = name
        t.destination_path = dest_dir
        t.automated = True
        t.replace_existing = True
        t.save = False
        TOOLS.import_asset_tasks([t])
        sw = u.load_asset(f"{dest_dir}/{name}")
        if not isinstance(sw, u.SoundWave):
            raise RuntimeError(f"Audio import failed: {name}")
        save_asset(sw)
        receipt["audio"][name] = sw.get_path_name()
        print(f"[OK] Audio {name}")


def main():
    # 1) Load existing V7.4 Master Shaders from BlueCrystalOreSpider (+0 shader duplication!)
    m_spider_cry  = must_load(f"{SPIDER_MATS}/M_BlueCrystalSpider_Crystal")
    m_spider_rock = must_load(f"{SPIDER_MATS}/M_BlueCrystalSpider_HostRock")

    # 2) Import 4K Crystal Bakes + 3x 1K Prop Crystal Bakes
    t_cry_n  = import_texture(TEX_DIR / "T_CrystalResearcher_Crystal_SculptN.png",  "T_CrystalResearcher_Crystal_SculptN",  False, True,  4096)
    t_cry_bm = import_texture(TEX_DIR / "T_CrystalResearcher_Crystal_BakeMask.png", "T_CrystalResearcher_Crystal_BakeMask", False, False, 4096)
    t_cry_ao = import_texture(TEX_DIR / "T_CrystalResearcher_Crystal_WorldAO.png",  "T_CrystalResearcher_Crystal_WorldAO",  False, False, 2048)

    t_nd_n  = import_texture(TEX_DIR / "T_CrystalResearcher_PropNeedle_SculptN.png",  "T_CrystalResearcher_PropNeedle_SculptN",  False, True,  1024)
    t_nd_bm = import_texture(TEX_DIR / "T_CrystalResearcher_PropNeedle_BakeMask.png", "T_CrystalResearcher_PropNeedle_BakeMask", False, False, 1024)
    t_nd_ao = import_texture(TEX_DIR / "T_CrystalResearcher_PropNeedle_WorldAO.png",  "T_CrystalResearcher_PropNeedle_WorldAO",  False, False,  512)

    t_sp_n  = import_texture(TEX_DIR / "T_CrystalResearcher_PropSpike_SculptN.png",  "T_CrystalResearcher_PropSpike_SculptN",  False, True,  1024)
    t_sp_bm = import_texture(TEX_DIR / "T_CrystalResearcher_PropSpike_BakeMask.png", "T_CrystalResearcher_PropSpike_BakeMask", False, False, 1024)
    t_sp_ao = import_texture(TEX_DIR / "T_CrystalResearcher_PropSpike_WorldAO.png",  "T_CrystalResearcher_PropSpike_WorldAO",  False, False,  512)

    t_db_n  = import_texture(TEX_DIR / "T_CrystalResearcher_PropDebris_SculptN.png",  "T_CrystalResearcher_PropDebris_SculptN",  False, True,  1024)
    t_db_bm = import_texture(TEX_DIR / "T_CrystalResearcher_PropDebris_BakeMask.png", "T_CrystalResearcher_PropDebris_BakeMask", False, False, 1024)
    t_db_ao = import_texture(TEX_DIR / "T_CrystalResearcher_PropDebris_WorldAO.png",  "T_CrystalResearcher_PropDebris_WorldAO",  False, False,  512)

    # 3) Import ALL 8x V5 Scanned-Donor PBR Character Texture Sets (calibrated specular & SM6 cloth sheen!)
    pbr_mats = {}
    pbr_specs = [
        # (key, two_sided, max_size, normal_str, specular, cloth_sheen, sheen_tint)
        ("Skin",      False, 2048, 0.92, 0.36, 0.00, (0.0, 0.0, 0.0)),
        ("Coat",      True,  2048, 1.18, 0.22, 0.28, (0.31, 0.33, 0.29)),
        ("Shirt",     True,  2048, 1.08, 0.20, 0.24, (0.58, 0.54, 0.48)),
        ("Trousers",  True,  2048, 1.22, 0.22, 0.25, (0.27, 0.29, 0.33)),
        ("Leather",   False, 2048, 1.08, 0.42, 0.00, (0.0, 0.0, 0.0)),
        ("BootUpper", False, 2048, 1.08, 0.38, 0.00, (0.0, 0.0, 0.0)),
        ("BootSole",  False, 1024, 1.02, 0.32, 0.00, (0.0, 0.0, 0.0)),
        ("Brass",     False, 1024, 0.90, 0.58, 0.00, (0.0, 0.0, 0.0)),
    ]
    for key, two_sided, max_sz, n_str, spec_v, sh_v, sh_tint in pbr_specs:
        t_bc  = import_texture(TEX_DIR / f"T_CrystalResearcher_{key}_BC.png",  f"T_CrystalResearcher_{key}_BC",  True,  False, max_sz)
        t_n   = import_texture(TEX_DIR / f"T_CrystalResearcher_{key}_N.png",   f"T_CrystalResearcher_{key}_N",   False, True,  max_sz)
        t_orm = import_texture(TEX_DIR / f"T_CrystalResearcher_{key}_ORM.png", f"T_CrystalResearcher_{key}_ORM", False, False, max_sz)
        pbr_mats[key] = build_pbr_mat(
            f"M_CrystalResearcher_{key}", t_bc, t_n, t_orm,
            two_sided=two_sided, normal_str=n_str, specular=spec_v,
            cloth_sheen=sh_v, sheen_tint=sh_tint,
        )

    # 4) Build Material Instances & Vial Glass
    mi_rock = make_mi("MI_CrystalResearcher_HostRock", m_spider_rock)
    mi_cry  = make_mi(
        "MI_CrystalResearcher_Crystal", m_spider_cry,
        tex_params={"SculptN": t_cry_n, "BakeMask": t_cry_bm, "WorldAO": t_cry_ao},
        scalar_params={"EmissiveStrength": 0.65, "RootFrostAmt": 0.28},
    )
    mi_prop_needle = make_mi("MI_CrystalResearcher_PropNeedle", m_spider_cry, {"SculptN": t_nd_n, "BakeMask": t_nd_bm, "WorldAO": t_nd_ao}, {"EmissiveStrength": 0.72, "RootFrostAmt": 0.15})
    mi_prop_spike  = make_mi("MI_CrystalResearcher_PropSpike",  m_spider_cry, {"SculptN": t_sp_n, "BakeMask": t_sp_bm, "WorldAO": t_sp_ao}, {"EmissiveStrength": 0.56, "RootFrostAmt": 0.90})
    mi_prop_debris = make_mi("MI_CrystalResearcher_PropDebris", m_spider_cry, {"SculptN": t_db_n, "BakeMask": t_db_bm, "WorldAO": t_db_ao}, {"EmissiveStrength": 0.42, "RootFrostAmt": 0.85})
    m_glass = build_vial_glass_mat()

    slot_map = {
        "Mat_CrystalResearcher_HostRock":  mi_rock,
        "Mat_CrystalResearcher_Crystal":   mi_cry,
        "Mat_CrystalResearcher_Skin":      pbr_mats["Skin"],
        "Mat_CrystalResearcher_Coat":      pbr_mats["Coat"],
        "Mat_CrystalResearcher_Shirt":     pbr_mats["Shirt"],
        "Mat_CrystalResearcher_Trousers":  pbr_mats["Trousers"],
        "Mat_CrystalResearcher_Leather":   pbr_mats["Leather"],
        "Mat_CrystalResearcher_BootUpper": pbr_mats["BootUpper"],
        "Mat_CrystalResearcher_BootSole":  pbr_mats["BootSole"],
        "Mat_CrystalResearcher_Brass":     pbr_mats["Brass"],
        "Mat_CrystalResearcher_VialGlass": m_glass,
    }

    # 5) Import SkeletalMesh (LOD0/1/2), 3 Combat StaticMesh Props, 8x 60fps AnimSequences & 5x 48kHz Audio
    sk, skel = import_researcher_skeletal(slot_map)
    import_static_prop(PROP_DIR / "SM_CrystalResearcher_Needle.fbx",     "SM_CrystalResearcher_Needle",     mi_rock, mi_prop_needle)
    import_static_prop(PROP_DIR / "SM_CrystalResearcher_VeinSpike.fbx",  "SM_CrystalResearcher_VeinSpike",  mi_rock, mi_prop_spike)
    import_static_prop(PROP_DIR / "SM_CrystalResearcher_HeadDebris.fbx", "SM_CrystalResearcher_HeadDebris", mi_rock, mi_prop_debris)
    import_animations(skel)
    import_audio()

    rec_path = PROD_DIR / "assets_import_receipt.json"
    rec_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[ALL DONE] BlueCrystalResearcher UE 5.8 import complete! Receipt:", rec_path)


if __name__ == "__main__":
    main()
