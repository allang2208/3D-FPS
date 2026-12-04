"""Headless UE 5.8 importer & PhysicsAsset baker for ForemanZombie, continuous 14-bone SK_ForemanWhip,
SM_ForemanHelmet, companion SM_MineCave, 48kHz WAV audio, and 60fps Foreman animations.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie")
CHAR_TEX = SRC / "BlenderMaster" / "Textures"
PROP_TEX = SRC / "Props" / "Textures"
CHAR_FBX = SRC / "Exports" / "Character" / "SK_ForemanZombie.fbx"
PROP_EXP = SRC / "Exports" / "Props"
ANIM_EXP = SRC / "Exports" / "Animations"
AUDIO_WAV = SRC / "Audio" / "Master"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\ForemanZombie\V1_20261204")
PROD_DIR.mkdir(parents=True, exist_ok=True)
DEST = "/Game/Monsters/ForemanZombie"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary

receipt = {
    "feature": "ForemanZombie_V1_20261204",
    "package_root": DEST,
    "textures": {},
    "materials": {},
    "skeletal_meshes": {},
    "static_meshes": {},
    "audio": {},
    "animations": {},
    "runtime_tested": False,
    "timestamp": time.time(),
}


def save_asset(asset, retries: int = 6) -> None:
    for i in range(retries):
        if EAL.save_loaded_asset(asset, only_if_is_dirty=False):
            return
        if i + 1 < retries:
            time.sleep(2.0)
    raise RuntimeError(f"Failed to save asset: {asset.get_path_name()}")


def node(mat, kind, **props):
    n = LIB.create_material_expression(mat, kind)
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


def scalar(mat, val: float):
    return node(mat, u.MaterialExpressionConstant, r=float(val))


def vec3(mat, rgb: tuple[float, float, float]):
    return node(mat, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))


def tex_sample(mat, tex, stype=None, uv_node=None):
    n = node(mat, u.MaterialExpressionTextureSample, texture=tex)
    if stype is not None:
        n.set_editor_property("sampler_type", stype)
    if uv_node is not None:
        wire(uv_node, n, "UVs")
    return n


def new_material(name: str, is_skeletal: bool = False):
    pkg_dir = f"{DEST}/Materials"
    pkg_path = f"{pkg_dir}/{name}"
    existing = u.load_asset(pkg_path)
    if isinstance(existing, u.Material) and os.environ.get("FOREMAN_FORCE_MAT", "0") != "1":
        return existing, False
    m = existing or TOOLS.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if existing:
        LIB.delete_all_material_expressions(m)
    if is_skeletal:
        m.set_editor_property("used_with_skeletal_mesh", True)
    return m, True


def import_texture(src_file: Path, name: str, is_srgb: bool, is_normal: bool, max_size: int):
    dest_dir = f"{DEST}/Textures"
    pkg_path = f"{dest_dir}/{name}"
    if EAL.does_asset_exist(pkg_path) and os.environ.get("FOREMAN_FORCE_TEX", "0") != "1":
        tex = u.load_asset(pkg_path)
        if isinstance(tex, u.Texture2D):
            receipt["textures"][name] = tex.get_path_name()
            return tex
    t = u.AssetImportTask()
    t.filename = str(src_file)
    t.destination_name = name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    TOOLS.import_asset_tasks([t])
    tex = u.load_asset(pkg_path)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("max_texture_size", max_size)
    if is_normal:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    elif not is_srgb:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    save_asset(tex)
    receipt["textures"][name] = tex.get_path_name()
    return tex


def build_pbr_mat(mat_name: str, tex_bc, tex_n, tex_orm, is_skeletal: bool = False, uv_scale: float = 1.0,
                  tex_em=None, em_strength: float = 0.0):
    m, needs_build = new_material(mat_name, is_skeletal=is_skeletal)
    if not needs_build:
        receipt["materials"][mat_name] = m.get_path_name()
        return m
    uv = node(m, u.MaterialExpressionTextureCoordinate, u_tiling=uv_scale, v_tiling=uv_scale) if abs(uv_scale - 1.0) > 1e-4 else None
    s_bc = tex_sample(m, tex_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
    s_orm = tex_sample(m, tex_orm, u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    s_n = tex_sample(m, tex_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    prop(s_bc, u.MaterialProperty.MP_BASE_COLOR, "RGB")
    prop(s_orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
    prop(s_orm, u.MaterialProperty.MP_ROUGHNESS, "G")
    prop(s_orm, u.MaterialProperty.MP_METALLIC, "B")
    prop(s_n, u.MaterialProperty.MP_NORMAL, "RGB")
    if tex_em is not None and em_strength > 0.0:
        s_em = tex_sample(m, tex_em, u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
        mul = node(m, u.MaterialExpressionMultiply)
        wire(s_em, mul, "A", "RGB")
        wire(scalar(m, em_strength), mul, "B")
        prop(mul, u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.recompile_material(m)
    save_asset(m)
    receipt["materials"][mat_name] = m.get_path_name()
    return m


def build_emissive_mat(mat_name: str, rgb: tuple[float, float, float], strength: float, rough: float = 0.14):
    m, needs_build = new_material(mat_name, is_skeletal=False)
    if not needs_build:
        receipt["materials"][mat_name] = m.get_path_name()
        return m
    c = vec3(m, rgb)
    prop(c, u.MaterialProperty.MP_BASE_COLOR)
    prop(scalar(m, rough), u.MaterialProperty.MP_ROUGHNESS)
    mul = node(m, u.MaterialExpressionMultiply)
    wire(c, mul, "A")
    wire(scalar(m, strength), mul, "B")
    prop(mul, u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.recompile_material(m)
    save_asset(m)
    receipt["materials"][mat_name] = m.get_path_name()
    return m


def build_void_mat(mat_name: str):
    m, needs_build = new_material(mat_name, is_skeletal=False)
    if not needs_build:
        receipt["materials"][mat_name] = m.get_path_name()
        return m
    prop(vec3(m, (0.008, 0.010, 0.010)), u.MaterialProperty.MP_BASE_COLOR)
    prop(scalar(m, 0.98), u.MaterialProperty.MP_ROUGHNESS)
    prop(scalar(m, 0.0), u.MaterialProperty.MP_METALLIC)
    LIB.recompile_material(m)
    save_asset(m)
    receipt["materials"][mat_name] = m.get_path_name()
    return m


def bind_skeletal_materials(sk: u.SkeletalMesh, slot_map: list[tuple[str, object]]) -> list[dict]:
    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    bound = []
    for idx, osm in enumerate(old_mats):
        sname = str(osm.get_editor_property("material_slot_name"))
        target = None
        for key, mat in slot_map:
            if key.lower() in sname.lower():
                target = mat
                break
        if target is None:
            target = slot_map[min(idx, len(slot_map) - 1)][1]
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
    for idx, sm in enumerate(sk.get_editor_property("materials")):
        mi = sm.get_editor_property("material_interface")
        if mi is None:
            raise RuntimeError(f"Null material slot[{idx}] on {sk.get_name()}")
        bound.append({"idx": idx, "slot": str(sm.get_editor_property("material_slot_name")), "material": mi.get_path_name()})
    return bound


def import_skeletal_asset(fbx_path: Path, asset_name: str, dest_dir: str,
                          expected_half_z_range: tuple[float, float],
                          slot_map: list[tuple[str, object]],
                          gen_lods: bool, physics_fn_name: str) -> tuple[u.SkeletalMesh, u.Skeleton]:
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.create_physics_asset = True

    sk_data = opts.skeletal_mesh_import_data
    sk_data.convert_scene = True
    sk_data.convert_scene_unit = False
    sk_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    for k, v in (("use_t0_as_ref_pose", True), ("preserve_smoothing_groups", True)):
        try:
            sk_data.set_editor_property(k, v)
        except Exception:
            pass

    def clean_existing():
        for suffix in ("", "_Skeleton", "_PhysicsAsset"):
            p = f"{dest_dir}/{asset_name}{suffix}"
            if EAL.does_asset_exist(p):
                EAL.delete_asset(p)

    def run_once(scale_val: float, allow_delete: bool = True):
        if allow_delete:
            clean_existing()
        sk_data.import_uniform_scale = float(scale_val)
        t = u.AssetImportTask()
        t.filename = str(fbx_path)
        t.destination_name = asset_name
        t.destination_path = dest_dir
        t.automated = True
        t.replace_existing = True
        t.save = False
        t.options = opts
        TOOLS.import_asset_tasks([t])
        return u.load_asset(f"{dest_dir}/{asset_name}")

    in_place = os.environ.get("FOREMAN_R2_UPDATE", "0") == "1"
    if in_place:
        existing_sk = u.load_asset(f"{dest_dir}/{asset_name}")
        if isinstance(existing_sk, u.SkeletalMesh):
            ex_skel = existing_sk.get_editor_property("skeleton")
            if ex_skel:
                opts.skeleton = ex_skel
                opts.create_physics_asset = False
                for prop_k in ("update_skeleton_reference_pose", "import_morph_targets"):
                    try:
                        sk_data.set_editor_property(prop_k, True)
                    except Exception:
                        pass
    sk = run_once(1.0, allow_delete=(not in_place))
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Skeletal import failed: {asset_name}")
    bz = float(sk.get_bounds().box_extent.z)
    target_mid = 0.5 * (expected_half_z_range[0] + expected_half_z_range[1])
    if bz > expected_half_z_range[1] * 2.5 or bz < expected_half_z_range[0] * 0.4:
        fix_s = 1.0 * (target_mid / max(1e-4, bz))
        print(f"[{asset_name}] Auto-correcting scale: bz={bz:.2f} -> scale={fix_s:.6f}", flush=True)
        sk = run_once(fix_s)
        bz = float(sk.get_bounds().box_extent.z)
    if not (expected_half_z_range[0] <= bz <= expected_half_z_range[1]):
        raise RuntimeError(f"[{asset_name}] Z half-extent {bz:.2f} outside {expected_half_z_range}!")

    bound = bind_skeletal_materials(sk, slot_map)
    if gen_lods:
        try:
            lod_tool = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
            if lod_tool:
                lod_tool.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
        except Exception as exc:
            print(f"[{asset_name}] LOD note: {exc}", flush=True)
        bound = bind_skeletal_materials(sk, slot_map)

    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if skel:
        save_asset(skel)
    if phys:
        save_asset(phys)

    phys_ok = False
    if hasattr(u, "ForemanZombie") and hasattr(u.ForemanZombie, physics_fn_name):
        phys_ok = bool(getattr(u.ForemanZombie, physics_fn_name)(sk, True))
        if phys_ok and phys:
            save_asset(phys)
            save_asset(sk)
    else:
        raise RuntimeError(f"Missing C++ UFUNCTION ForemanZombie.{physics_fn_name}!")

    receipt["skeletal_meshes"][asset_name] = {
        "mesh": sk.get_path_name(),
        "skeleton": skel.get_path_name() if skel else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "physics_prepared": phys_ok,
        "bounds_extent": [round(sk.get_bounds().box_extent.x, 1), round(sk.get_bounds().box_extent.y, 1), round(sk.get_bounds().box_extent.z, 1)],
        "materials": bound,
    }
    print(f"[OK] Skeletal {asset_name}: {json.dumps(receipt['skeletal_meshes'][asset_name])}", flush=True)
    return sk, skel


def import_static_prop(fbx_path: Path, asset_name: str, slot_map: list[tuple[str, object]], min_col_count: int = 1) -> u.StaticMesh:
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
    sd.convert_scene_unit = True
    sd.auto_generate_collision = False
    sd.one_convex_hull_per_ucx = True
    sd.import_uniform_scale = 1.0

    t = u.AssetImportTask()
    t.filename = str(fbx_path)
    t.destination_name = asset_name
    t.destination_path = f"{DEST}/Props"
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    smesh = u.load_asset(f"{DEST}/Props/{asset_name}")
    if not isinstance(smesh, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {asset_name}")

    old_mats = list(smesh.get_editor_property("static_materials"))
    new_mats = u.Array(u.StaticMaterial)
    bound = []
    for idx, osm in enumerate(old_mats):
        sn = str(osm.get_editor_property("material_slot_name"))
        target = None
        for key, mat in slot_map:
            if key.lower() in sn.lower():
                target = mat
                break
        if target is None:
            target = slot_map[min(idx, len(slot_map) - 1)][1]
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", target)
        nsm.set_editor_property("material_slot_name", u.Name(sn))
        new_mats.append(nsm)
        bound.append({"idx": idx, "slot": sn, "material": target.get_path_name()})
    smesh.set_editor_property("static_materials", new_mats)

    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    col_cnt = (int(sm_sub.get_simple_collision_count(smesh)) + int(sm_sub.get_convex_collision_count(smesh))) if sm_sub else 0
    if col_cnt < min_col_count and sm_sub:
        sm_sub.set_convex_decomposition_collisions(smesh, max(1, min_col_count), 16, 100000)
        col_cnt = int(sm_sub.get_simple_collision_count(smesh)) + int(sm_sub.get_convex_collision_count(smesh))
    save_asset(smesh)

    receipt["static_meshes"][asset_name] = {
        "path": smesh.get_path_name(),
        "simple_col_count": col_cnt,
        "bounds_extent": [round(smesh.get_bounds().box_extent.x, 1), round(smesh.get_bounds().box_extent.y, 1), round(smesh.get_bounds().box_extent.z, 1)],
        "materials": bound,
    }
    print(f"[OK] Static {asset_name}: col={col_cnt}, extent={receipt['static_meshes'][asset_name]['bounds_extent']}", flush=True)
    return smesh


def import_audio_waves() -> None:
    if not AUDIO_WAV.exists():
        return
    for wav in sorted(AUDIO_WAV.glob("S_ForemanZombie_*.wav")):
        t = u.AssetImportTask()
        t.filename = str(wav)
        t.destination_name = wav.stem
        t.destination_path = f"{DEST}/Audio"
        t.automated = True
        t.replace_existing = True
        t.save = False
        TOOLS.import_asset_tasks([t])
        sw = u.load_asset(f"{DEST}/Audio/{wav.stem}")
        if not isinstance(sw, u.SoundWave):
            raise RuntimeError(f"SoundWave import failed: {wav.stem}")
        save_asset(sw)
        receipt["audio"][wav.stem] = {"path": sw.get_path_name(), "duration_s": round(float(sw.get_editor_property("duration")), 3)}
        print(f"[OK] Audio {wav.stem}: {receipt['audio'][wav.stem]['duration_s']}s", flush=True)


def import_animations(skel: u.Skeleton) -> None:
    if not ANIM_EXP.exists():
        return
    fbx_files = sorted(ANIM_EXP.glob("A_ForemanZombie_*.fbx"))
    if not fbx_files:
        print("[NOTE] No Foreman animation FBX files found yet (pending Colab L4 run).", flush=True)
        return
    for fbx_path in fbx_files:
        clip_name = fbx_path.stem
        existing_anim = f"{DEST}/Animations/{clip_name}"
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
        at.destination_name = clip_name
        at.destination_path = f"{DEST}/Animations"
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])
        aseq = u.load_asset(existing_anim)
        if not isinstance(aseq, u.AnimSequence):
            raise RuntimeError(f"AnimSequence import failed: {clip_name}")
        if aseq.get_editor_property("skeleton") != skel:
            raise RuntimeError(f"AnimSequence skeleton mismatch after import: {clip_name}")
        # Prevent UE 5.8 platform 30 Hz resampling (night-warden-retarget-lessons.md)!
        try:
            aseq.get_editor_property("platform_target_frame_rate").set_editor_property("default", u.FrameRate(60, 1))
        except Exception as exc:
            print(f"[WARN] frame_rate_60 on {clip_name}: {exc}", flush=True)
        save_asset(aseq)
        receipt["animations"][clip_name] = {
            "path": aseq.get_path_name(),
            "length_s": round(float(aseq.get_play_length()), 3),
            "skeleton_ok": True,
        }
        print(f"[OK] Anim {clip_name}: {receipt['animations'][clip_name]['length_s']}s", flush=True)


def main() -> None:
    r2_update = os.environ.get("FOREMAN_R2_UPDATE", "0") == "1"
    if r2_update:
        m_body = u.load_asset(f"{DEST}/Materials/M_ForemanZombie_Body")
        m_head = u.load_asset(f"{DEST}/Materials/M_ForemanZombie_Head")
        m_whip_leather = u.load_asset(f"{DEST}/Materials/M_Foreman_WhipLeather")
        m_brass = u.load_asset(f"{DEST}/Materials/M_Foreman_Brass")
        sk_foreman, skel_foreman = import_skeletal_asset(
            CHAR_FBX, "SK_ForemanZombie", f"{DEST}/Meshes",
            expected_half_z_range=(108.0, 122.0),
            slot_map=[("Body", m_body), ("Head", m_head)],
            gen_lods=True,
            physics_fn_name="prepare_foreman_physics",
        )
        import_skeletal_asset(
            PROP_EXP / "SK_ForemanWhip.fbx", "SK_ForemanWhip", f"{DEST}/Props",
            expected_half_z_range=(95.0, 130.0),
            slot_map=[("WhipLeather", m_whip_leather), ("Brass", m_brass)],
            gen_lods=False,
            physics_fn_name="prepare_whip_physics",
        )
        import_animations(skel_foreman)
        (PROD_DIR / "r2_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        print("FOREMAN_R2_IMPORT_COMPLETE", flush=True)
        return

    anims_only = os.environ.get("FOREMAN_ANIMS_ONLY", "0") == "1"
    if anims_only:
        sk = u.load_asset(f"{DEST}/Meshes/SK_ForemanZombie")
        if not isinstance(sk, u.SkeletalMesh):
            raise RuntimeError("SK_ForemanZombie must exist before FOREMAN_ANIMS_ONLY=1")
        import_animations(sk.get_editor_property("skeleton"))
        (PROD_DIR / "anim_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        print("FOREMAN_ANIMS_ONLY_IMPORT_OK", flush=True)
        return

    # 1) Character 2K PBR textures
    tx = {}
    for prefix, folder, msz in (
        ("T_ForemanZombie_Body", CHAR_TEX, 2048),
        ("T_ForemanZombie_Head", CHAR_TEX, 2048),
        ("T_ForemanHelmet", PROP_TEX, 2048),
        ("T_ForemanBrass", PROP_TEX, 1024),
        ("T_ForemanWhipLeather", PROP_TEX, 2048),
        ("T_MineCave_Rock", PROP_TEX, 2048),
        ("T_MineCave_Timber", PROP_TEX, 2048),
        ("T_MineCave_Iron", PROP_TEX, 1024),
        ("T_MineCave_Crystal", PROP_TEX, 1024),
    ):
        tx[f"{prefix}_BC"]  = import_texture(folder / f"{prefix}_BC.png",  f"{prefix}_BC",  True,  False, msz)
        tx[f"{prefix}_N"]   = import_texture(folder / f"{prefix}_N.png",   f"{prefix}_N",   False, True,  msz)
        tx[f"{prefix}_ORM"] = import_texture(folder / f"{prefix}_ORM.png", f"{prefix}_ORM", False, False, msz)
    tx["T_MineCave_Crystal_E"] = import_texture(PROP_TEX / "T_MineCave_Crystal_E.png", "T_MineCave_Crystal_E", True, False, 1024)

    # 2) UE5 Materials
    m_body = build_pbr_mat("M_ForemanZombie_Body", tx["T_ForemanZombie_Body_BC"], tx["T_ForemanZombie_Body_N"], tx["T_ForemanZombie_Body_ORM"], is_skeletal=True)
    m_head = build_pbr_mat("M_ForemanZombie_Head", tx["T_ForemanZombie_Head_BC"], tx["T_ForemanZombie_Head_N"], tx["T_ForemanZombie_Head_ORM"], is_skeletal=True)
    m_whip_leather = build_pbr_mat("M_Foreman_WhipLeather", tx["T_ForemanWhipLeather_BC"], tx["T_ForemanWhipLeather_N"], tx["T_ForemanWhipLeather_ORM"], is_skeletal=True)
    m_brass = build_pbr_mat("M_Foreman_Brass", tx["T_ForemanBrass_BC"], tx["T_ForemanBrass_N"], tx["T_ForemanBrass_ORM"], is_skeletal=True, uv_scale=1.6)
    m_helmet_shell = build_pbr_mat("M_Foreman_HelmetShell", tx["T_ForemanHelmet_BC"], tx["T_ForemanHelmet_N"], tx["T_ForemanHelmet_ORM"], is_skeletal=False, uv_scale=1.6)
    m_lens = build_emissive_mat("M_Foreman_HeadlampLens", (1.0, 0.84, 0.48), 11.0)
    m_rock = build_pbr_mat("M_MineCave_Rock", tx["T_MineCave_Rock_BC"], tx["T_MineCave_Rock_N"], tx["T_MineCave_Rock_ORM"], is_skeletal=False, uv_scale=4.2)
    m_timber = build_pbr_mat("M_MineCave_Timber", tx["T_MineCave_Timber_BC"], tx["T_MineCave_Timber_N"], tx["T_MineCave_Timber_ORM"], is_skeletal=False, uv_scale=1.8)
    m_iron = build_pbr_mat("M_MineCave_Iron", tx["T_MineCave_Iron_BC"], tx["T_MineCave_Iron_N"], tx["T_MineCave_Iron_ORM"], is_skeletal=False, uv_scale=2.0)
    m_crystal = build_pbr_mat("M_MineCave_Crystal", tx["T_MineCave_Crystal_BC"], tx["T_MineCave_Crystal_N"], tx["T_MineCave_Crystal_ORM"], is_skeletal=False, uv_scale=1.4,
                              tex_em=tx["T_MineCave_Crystal_E"], em_strength=5.8)
    m_void = build_void_mat("M_MineCave_Void")

    # 3) Skeletal Meshes + Native C++ PhysicsAssets (Foreman 19-body hinge + Whip 14-body/13-PhysicsConstraint!)
    sk_foreman, skel_foreman = import_skeletal_asset(
        CHAR_FBX, "SK_ForemanZombie", f"{DEST}/Meshes",
        expected_half_z_range=(108.0, 122.0),
        slot_map=[("Body", m_body), ("Head", m_head)],
        gen_lods=True,
        physics_fn_name="prepare_foreman_physics",
    )
    import_skeletal_asset(
        PROP_EXP / "SK_ForemanWhip.fbx", "SK_ForemanWhip", f"{DEST}/Props",
        expected_half_z_range=(95.0, 130.0),
        slot_map=[("WhipLeather", m_whip_leather), ("Brass", m_brass)],
        gen_lods=False,
        physics_fn_name="prepare_whip_physics",
    )

    # 4) Static Props with UCX Collision Hulls
    import_static_prop(
        PROP_EXP / "SM_ForemanHelmet.fbx", "SM_ForemanHelmet",
        slot_map=[("HelmetShell", m_helmet_shell), ("Brass", m_brass), ("HeadlampLens", m_lens), ("WhipLeather", m_whip_leather)],
        min_col_count=1,
    )
    import_static_prop(
        PROP_EXP / "SM_MineCave.fbx", "SM_MineCave",
        slot_map=[("Rock", m_rock), ("Timber", m_timber), ("Iron", m_iron), ("Crystal", m_crystal), ("Void", m_void)],
        min_col_count=4,
    )

    # 5) 48kHz Audio Waves & any ready 60fps animations
    import_audio_waves()
    import_animations(skel_foreman)

    (PROD_DIR / "import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FOREMAN_FULL_IMPORT_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
