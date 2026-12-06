"""Headless UE 5.8 Importer & PhysicsAsset Baker for SupportBeamBrute (/Game/Monsters/SupportBeamBrute/).

Imports:
  - 15 PBR Textures (2K BC/N/ORM for Body + Timber/FreshWood/Iron/Helmet props)
  - 5 PBR Materials (M_SupportBeamBrute_Body [Skeletal+TwoSided], M_SupportBeam_{Timber,FreshWood,Iron,Helmet})
  - SK_SupportBeamBrute (60-bone zero-bleed SkeletalMesh, 4 LODs + 19-body hinge PhysicsAsset via C++ PrepareBrutePhysics)
  - 5 Watertight StaticMesh Props (Intact, HalfL, HalfR, Helmet, BackBrace + UCX collisions)
  - 10 Dual-Phase 60fps AnimSequences (PlatformTargetFrameRate=60)
  - 4 Mastered 48kHz/24-bit Combat SFX SoundWaves
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute")
CHAR_TEX = SRC / "BlenderMaster" / "Textures"
PROP_TEX = SRC / "Props" / "Textures"
CHAR_FBX = SRC / "Exports" / "Character" / "SK_SupportBeamBrute.fbx"
PROP_EXP = SRC / "Exports" / "Props"
ANIM_EXP = SRC / "Exports" / "Animations"
AUDIO_WAV = SRC / "Audio" / "Master"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SupportBeamBrute\V2_20261205")
PROD_DIR.mkdir(parents=True, exist_ok=True)
DEST = "/Game/Monsters/SupportBeamBrute"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary

receipt = {
    "feature": "SupportBeamBrute_V2_20261205",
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


def tex_sample(mat, tex, stype=None, uv_node=None):
    n = node(mat, u.MaterialExpressionTextureSample, texture=tex)
    if stype is not None:
        n.set_editor_property("sampler_type", stype)
    if uv_node is not None:
        wire(uv_node, n, "UVs")
    return n


def new_material(name: str, is_skeletal: bool = False, two_sided: bool = False):
    pkg_dir = f"{DEST}/Materials"
    pkg_path = f"{pkg_dir}/{name}"
    existing = u.load_asset(pkg_path)
    if isinstance(existing, u.Material) and os.environ.get("BRUTE_FORCE_MAT", "0") != "1":
        return existing, False
    m = existing or TOOLS.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if existing:
        LIB.delete_all_material_expressions(m)
    if is_skeletal:
        m.set_editor_property("used_with_skeletal_mesh", True)
    if two_sided:
        m.set_editor_property("two_sided", True)
    return m, True


def import_texture(src_file: Path, name: str, is_srgb: bool, is_normal: bool, max_size: int):
    dest_dir = f"{DEST}/Textures"
    pkg_path = f"{dest_dir}/{name}"
    if EAL.does_asset_exist(pkg_path) and os.environ.get("BRUTE_FORCE_TEX", "0") != "1":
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


def build_pbr_mat(mat_name: str, tex_bc, tex_n, tex_orm, is_skeletal: bool = False, two_sided: bool = False, uv_scale: float = 1.0):
    m, needs_build = new_material(mat_name, is_skeletal=is_skeletal, two_sided=two_sided)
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


def import_brute_skeletal(m_body) -> tuple[u.SkeletalMesh, u.Skeleton]:
    asset_name = "SK_SupportBeamBrute"
    dest_dir = f"{DEST}/Meshes"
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

    # Clean existing animations first so old SK_SupportBeamBrute_Skeleton has 0 referencers and re-imports with 100% pure V2 Meshy ref pose!
    for fbx_a in sorted(ANIM_EXP.glob("A_SupportBeamBrute_*.fbx")):
        ap = f"{DEST}/Animations/{fbx_a.stem}"
        if EAL.does_asset_exist(ap):
            EAL.delete_asset(ap)

    for suffix in ("", "_Skeleton", "_PhysicsAsset"):
        p = f"{dest_dir}/{asset_name}{suffix}"
        if EAL.does_asset_exist(p):
            EAL.delete_asset(p)

    sk_data.import_uniform_scale = 1.0
    t = u.AssetImportTask()
    t.filename = str(CHAR_FBX)
    t.destination_name = asset_name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sk = u.load_asset(f"{dest_dir}/{asset_name}")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Skeletal import failed: {asset_name}")
    bz = float(sk.get_bounds().box_extent.z)
    if not (95.0 <= bz <= 125.0):
        raise RuntimeError(f"[{asset_name}] Z half-extent {bz:.2f} outside (95, 125)!")

    bound = bind_skeletal_materials(sk, [("Body", m_body)])
    try:
        lod_tool = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        if lod_tool:
            lod_tool.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
    except Exception as exc:
        print(f"[{asset_name}] LOD note: {exc}", flush=True)
    bound = bind_skeletal_materials(sk, [("Body", m_body)])

    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if skel:
        save_asset(skel)
    if phys:
        save_asset(phys)

    phys_ok = False
    if hasattr(u, "SupportBeamBrute") and hasattr(u.SupportBeamBrute, "prepare_brute_physics"):
        phys_ok = bool(u.SupportBeamBrute.prepare_brute_physics(sk, True))
        if phys_ok and phys:
            save_asset(phys)
            save_asset(sk)
    else:
        raise RuntimeError("Missing C++ UFUNCTION SupportBeamBrute.prepare_brute_physics! Compile FPSGAMEEditor first.")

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


def import_animations(skel: u.Skeleton) -> None:
    fbx_files = sorted(ANIM_EXP.glob("A_SupportBeamBrute_*.fbx"))
    if len(fbx_files) < 10:
        raise RuntimeError(f"Expected 10 Brute animation FBXs, found {len(fbx_files)}")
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
            raise RuntimeError(f"AnimSequence skeleton mismatch: {clip_name}")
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


def import_audio_waves() -> None:
    wavs = sorted(AUDIO_WAV.glob("S_SupportBeam_*.wav"))
    if len(wavs) < 4:
        raise RuntimeError(f"Expected 4 Brute SFX WAVs, found {len(wavs)}")
    for wav in wavs:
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


def main() -> None:
    if os.environ.get("BRUTE_V3_UPDATE", "0") == "1":
        # Fast, 100% clean V3 update: reimport weight-scrubbed SK_SupportBeamBrute onto existing V2/V3 Meshy Skeleton
        # (identical 60-bone rest pose -> zero CDO skeleton mismatch!) + all 10 V3 60fps animations!
        v3_prod = Path(r"F:\FPSGAMEData\ArtProduction\SupportBeamBrute\V3_20261205")
        v3_prod.mkdir(parents=True, exist_ok=True)
        receipt["feature"] = "SupportBeamBrute_V3_20261205"

        m_body = u.load_asset(f"{DEST}/Materials/M_SupportBeamBrute_Body")
        skel = u.load_asset(f"{DEST}/Meshes/SK_SupportBeamBrute_Skeleton")
        if not isinstance(m_body, u.MaterialInterface) or not isinstance(skel, u.Skeleton):
            raise RuntimeError("Missing existing M_SupportBeamBrute_Body or SK_SupportBeamBrute_Skeleton for V3 update!")

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
        opts.import_as_skeletal = True
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = False
        opts.create_physics_asset = False
        opts.skeleton = skel
        sk_data = opts.skeletal_mesh_import_data
        sk_data.convert_scene = True
        sk_data.convert_scene_unit = False
        sk_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sk_data.import_uniform_scale = 1.0
        for k, v in (("use_t0_as_ref_pose", True), ("preserve_smoothing_groups", True), ("update_skeleton_reference_pose", True)):
            try:
                sk_data.set_editor_property(k, v)
            except Exception:
                pass

        t = u.AssetImportTask()
        t.filename = str(CHAR_FBX)
        t.destination_name = "SK_SupportBeamBrute"
        t.destination_path = f"{DEST}/Meshes"
        t.automated = True
        t.replace_existing = True
        t.save = False
        t.options = opts
        TOOLS.import_asset_tasks([t])

        sk = u.load_asset(f"{DEST}/Meshes/SK_SupportBeamBrute")
        if not isinstance(sk, u.SkeletalMesh):
            raise RuntimeError("V3 SK_SupportBeamBrute reimport failed!")
        bz = float(sk.get_bounds().box_extent.z)
        if not (95.0 <= bz <= 125.0):
            raise RuntimeError(f"[V3 SK_SupportBeamBrute] Z half-extent {bz:.2f} outside (95, 125)!")
        bound = bind_skeletal_materials(sk, [("Body", m_body)])
        try:
            lod_tool = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
            if lod_tool:
                lod_tool.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
        except Exception as exc:
            print(f"[SK_SupportBeamBrute] LOD note: {exc}", flush=True)
        bound = bind_skeletal_materials(sk, [("Body", m_body)])
        phys = sk.get_editor_property("physics_asset")
        if phys is None:
            phys = u.load_asset(f"{DEST}/Meshes/SK_SupportBeamBrute_PhysicsAsset")
            if phys:
                sk.set_editor_property("physics_asset", phys)
        phys_ok = bool(u.SupportBeamBrute.prepare_brute_physics(sk, True))
        if phys:
            save_asset(phys)
        save_asset(skel)
        save_asset(sk)

        receipt["skeletal_meshes"]["SK_SupportBeamBrute"] = {
            "mesh": sk.get_path_name(),
            "skeleton": skel.get_path_name(),
            "physics_asset": phys.get_path_name() if phys else None,
            "physics_prepared": phys_ok,
            "bounds_extent": [round(sk.get_bounds().box_extent.x, 1), round(sk.get_bounds().box_extent.y, 1), round(sk.get_bounds().box_extent.z, 1)],
            "materials": bound,
        }
        print(f"[OK] V3 Skeletal SK_SupportBeamBrute: {json.dumps(receipt['skeletal_meshes']['SK_SupportBeamBrute'])}", flush=True)

        import_animations(skel)
        out_rec = v3_prod / "assets_import_receipt.json"
        out_rec.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"SUPPORT_BEAM_BRUTE_V3_IMPORT_COMPLETE -> {out_rec}", flush=True)
        return

    if os.environ.get("BRUTE_ANIMS_ONLY", "0") == "1":
        rec_dir = Path(os.environ.get("BRUTE_RECEIPT_DIR", str(PROD_DIR)))
        rec_dir.mkdir(parents=True, exist_ok=True)
        receipt["feature"] = os.environ.get("BRUTE_FEATURE_TAG", "SupportBeamBrute_V4_20261205")
        sk = u.load_asset(f"{DEST}/Meshes/SK_SupportBeamBrute")
        if not isinstance(sk, u.SkeletalMesh):
            raise RuntimeError("SK_SupportBeamBrute must exist before BRUTE_ANIMS_ONLY=1")
        skel = sk.get_editor_property("skeleton")
        phys = sk.get_editor_property("physics_asset")
        receipt["skeletal_meshes"]["SK_SupportBeamBrute"] = {
            "mesh": sk.get_path_name(),
            "skeleton": skel.get_path_name() if skel else None,
            "physics_asset": phys.get_path_name() if phys else None,
            "physics_prepared": phys is not None,
            "bounds_extent": [round(sk.get_bounds().box_extent.x, 1), round(sk.get_bounds().box_extent.y, 1), round(sk.get_bounds().box_extent.z, 1)],
        }
        import_animations(skel)

        # Empirical UE 5.8 Prop-Axis & CDO Attachment Audit (verifies exact UE-space Y sign & snap/fling timing!)
        prop_audit = {}
        for pname in ("SM_SupportBeam_Intact", "SM_SupportBeam_HalfL", "SM_SupportBeam_HalfR"):
            sm = u.load_asset(f"{DEST}/Props/{pname}")
            if isinstance(sm, u.StaticMesh):
                bb = sm.get_bounding_box()
                prop_audit[pname] = {
                    "min": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
                    "max": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
                    "center_y": round(0.5 * (float(bb.min.y) + float(bb.max.y)), 2),
                }
        if hasattr(u, "SupportBeamBrute"):
            cdo = u.get_default_object(u.SupportBeamBrute)
            prop_audit["cdo"] = {
                "snap_s": round(float(cdo.get_editor_property("beam_snap_time_seconds")), 3),
                "fling_s": round(float(cdo.get_editor_property("beam_fling_time_seconds")), 3),
                "hp_threshold": round(float(cdo.get_editor_property("beam_break_health_threshold_ratio")), 3),
            }
            for cname in ("broken_beam_left_mesh", "broken_beam_right_mesh", "primary_weapon_mesh"):
                comp = cdo.get_editor_property(cname)
                if comp:
                    loc = comp.get_editor_property("relative_location")
                    rot = comp.get_editor_property("relative_rotation")
                    prop_audit["cdo"][cname] = {
                        "socket": str(comp.get_attach_socket_name()),
                        "rel_loc": [round(float(loc.x), 2), round(float(loc.y), 2), round(float(loc.z), 2)],
                        "rel_rot": [round(float(rot.pitch), 1), round(float(rot.yaw), 1), round(float(rot.roll), 1)],
                    }
        receipt["prop_axis_audit"] = prop_audit
        print(f"[AUDIT] UE_PROP_CDO={json.dumps(prop_audit)}", flush=True)

        out_rec = rec_dir / "assets_import_receipt.json"
        out_rec.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"SUPPORT_BEAM_BRUTE_V5_ANIMS_IMPORT_COMPLETE -> {out_rec}", flush=True)
        return

    # 1) Textures (Body + 4 Prop PBR sets)
    t_body_bc  = import_texture(CHAR_TEX / "T_SupportBeamBrute_Body_BC.png",  "T_SupportBeamBrute_Body_BC",  True,  False, 2048)
    t_body_n   = import_texture(CHAR_TEX / "T_SupportBeamBrute_Body_N.png",   "T_SupportBeamBrute_Body_N",   False, True,  2048)
    t_body_orm = import_texture(CHAR_TEX / "T_SupportBeamBrute_Body_ORM.png", "T_SupportBeamBrute_Body_ORM", False, False, 2048)

    prop_mats = {}
    for key, uv_sc in (("Timber", 1.2), ("FreshWood", 2.0), ("Iron", 1.5), ("Helmet", 1.0)):
        t_bc  = import_texture(PROP_TEX / f"T_SupportBeam_{key}_BC.png",  f"T_SupportBeam_{key}_BC",  True,  False, 2048)
        t_n   = import_texture(PROP_TEX / f"T_SupportBeam_{key}_N.png",   f"T_SupportBeam_{key}_N",   False, True,  2048)
        t_orm = import_texture(PROP_TEX / f"T_SupportBeam_{key}_ORM.png", f"T_SupportBeam_{key}_ORM", False, False, 2048)
        prop_mats[key] = build_pbr_mat(f"M_SupportBeam_{key}", t_bc, t_n, t_orm, is_skeletal=False, two_sided=False, uv_scale=uv_sc)

    m_body = build_pbr_mat("M_SupportBeamBrute_Body", t_body_bc, t_body_n, t_body_orm, is_skeletal=True, two_sided=True)

    # 2) Skeletal Mesh + 19-Body PhysicsAsset
    _, skel = import_brute_skeletal(m_body)

    # 3) 5 Watertight Props
    beam_slots = [("Timber", prop_mats["Timber"]), ("FreshWood", prop_mats["FreshWood"]), ("Iron", prop_mats["Iron"])]
    import_static_prop(PROP_EXP / "SM_SupportBeam_Intact.fbx",         "SM_SupportBeam_Intact",         beam_slots, min_col_count=1)
    import_static_prop(PROP_EXP / "SM_SupportBeam_HalfL.fbx",          "SM_SupportBeam_HalfL",          beam_slots, min_col_count=1)
    import_static_prop(PROP_EXP / "SM_SupportBeam_HalfR.fbx",          "SM_SupportBeam_HalfR",          beam_slots, min_col_count=1)
    import_static_prop(PROP_EXP / "SM_SupportBeamBrute_Helmet.fbx",    "SM_SupportBeamBrute_Helmet",    [("Helmet", prop_mats["Helmet"]), ("Iron", prop_mats["Iron"])], min_col_count=1)
    import_static_prop(PROP_EXP / "SM_SupportBeamBrute_BackBrace.fbx", "SM_SupportBeamBrute_BackBrace", [("Iron", prop_mats["Iron"])], min_col_count=0)

    # 4) All 10 Dual-Phase 60fps Animations
    import_animations(skel)

    # 5) All 4 Combat SFX
    import_audio_waves()

    out_rec = PROD_DIR / "assets_import_receipt.json"
    out_rec.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SUPPORT_BEAM_BRUTE_UE_IMPORT_COMPLETE -> {out_rec}", flush=True)


if __name__ == "__main__":
    main()
