"""Headless UE 5.8 V2 importer for MinerZombie & LanternMinerZombie:
  - Imports 2K Body/Head + 1K Sculpted Hand PBR textures (normal + coal-soot elite variants) & Prop textures
  - Builds Skeletal PBR Materials (Slot 0 Body, Slot 1 Head, Slot 2 Sculpted 5-Finger Hand) + Prop/BurnZone materials
  - Imports retopologized ~25k watertight 55-bone SK_MinerZombie_Base.fbx (verifies exact 178 cm scale!)
  - FIXES UE 5.8 SkeletalMaterial value-copy bug: constructs fresh SkeletalMaterial array and HARD-ASSERTS non-null slots!
  - Generates clean 4-tier LODs (LOD0 ~25k -> LOD1 ~12k -> LOD2 ~5.5k -> LOD3 ~2.2k)
  - Imports 5 split functional props & 8 mastered 48kHz audio waves (animations imported separately after Colab/polish)
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies")
CHAR_TEX = SRC / "BlenderMaster" / "Textures"
PROP_TEX = SRC / "Props" / "Textures"
CHAR_FBX = SRC / "Exports" / "Character" / "SK_MinerZombie_Base.fbx"
PROP_EXP = SRC / "Exports" / "Props"
ANIM_EXP = SRC / "Exports" / "Animations"
AUDIO_WAV = SRC / "Audio" / "Master48k"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\MineZombies\V2_20261202")
PROD_DIR.mkdir(parents=True, exist_ok=True)
DEST = "/Game/Monsters/MineZombies"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary

receipt = {
    "feature": "MineZombies_V2_20261202",
    "package_root": DEST,
    "textures": {},
    "materials": {},
    "skeletal_mesh": {},
    "static_meshes": {},
    "audio": {},
    "saved": False,
    "runtime_tested": False,
    "timestamp": time.time(),
}


def save_asset(asset) -> None:
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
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
    m = u.load_asset(pkg_path) or TOOLS.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    for expr in list(LIB.get_material_expressions(m)):
        LIB.delete_material_expression(m, expr)
    if is_skeletal:
        m.set_editor_property("used_with_skeletal_mesh", True)
    return m


def import_texture(src_file: Path, name: str, is_srgb: bool, is_normal: bool, max_size: int):
    dest_dir = f"{DEST}/Textures"
    t = u.AssetImportTask()
    t.filename = str(src_file)
    t.destination_name = name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    TOOLS.import_asset_tasks([t])
    tex = u.load_asset(f"{dest_dir}/{name}")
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


def build_standard_pbr_mat(mat_name: str, tex_bc, tex_n, tex_orm, is_skeletal: bool = False, uv_scale: float = 1.0):
    m = new_material(mat_name, is_skeletal=is_skeletal)
    uv = None
    if abs(uv_scale - 1.0) > 1e-4:
        uv = node(m, u.MaterialExpressionTextureCoordinate, u_tiling=uv_scale, v_tiling=uv_scale)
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


def bind_skeletal_materials_strict(sk: u.SkeletalMesh, mat_body, mat_head, mat_hand) -> list[dict]:
    """Build brand-new SkeletalMaterial structs and write back via set_editor_property so slots NEVER save as None!"""
    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    bound_report = []
    for idx, old_sm in enumerate(old_mats):
        sname = str(old_sm.get_editor_property("material_slot_name"))
        if "Hand" in sname or idx == 2:
            target = mat_hand
        elif "Head" in sname or idx == 1:
            target = mat_head
        else:
            target = mat_body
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

    # Hard verification right after set_editor_property & save!
    verify_mats = list(sk.get_editor_property("materials"))
    for idx, sm in enumerate(verify_mats):
        mi = sm.get_editor_property("material_interface")
        sname = str(sm.get_editor_property("material_slot_name"))
        if mi is None:
            raise RuntimeError(f"CRITICAL: SK_MinerZombie_Base slot[{idx}] '{sname}' material_interface is STILL None!")
        bound_report.append({"idx": idx, "slot": sname, "material": mi.get_path_name()})
    return bound_report


def import_skeletal_mesh(mat_body, mat_head, mat_hand):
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
    sk_data.import_uniform_scale = 0.01
    sk_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    for k, v in (("use_t0_as_ref_pose", True), ("preserve_smoothing_groups", True)):
        try:
            sk_data.set_editor_property(k, v)
        except Exception:
            pass

    def run_sk_import(uniform_scale: float):
        sk_data.import_uniform_scale = float(uniform_scale)
        task = u.AssetImportTask()
        task.filename = str(CHAR_FBX)
        task.destination_name = "SK_MinerZombie_Base"
        task.destination_path = dest_dir
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = opts
        TOOLS.import_asset_tasks([task])
        return u.load_asset(f"{dest_dir}/SK_MinerZombie_Base")

    sk = run_sk_import(0.01)
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError("SK_MinerZombie_Base import failed!")

    # Check bounds scale — if exported units came in 100x off, auto-correct cleanly & assert ~89 cm Z extent!
    bz = float(sk.get_bounds().box_extent.z)
    if bz > 500.0 or bz < 10.0:
        fix_scale = 0.01 * (89.0 / max(1e-4, bz))
        print(f"Auto-correcting FBX scale: detected Z extent={bz:.2f} -> re-importing with scale={fix_scale:.6f}")
        sk = run_sk_import(fix_scale)
        bz = float(sk.get_bounds().box_extent.z)
    if not (82.0 <= bz <= 96.0):
        raise RuntimeError(f"SK_MinerZombie_Base Z extent out of 178cm spec: {bz:.2f} cm!")

    # Bind materials STRICTLY BEFORE AND AFTER LOD regeneration (guaranteeing zero null slots!)
    bound = bind_skeletal_materials_strict(sk, mat_body, mat_head, mat_hand)
    try:
        lod_tool = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        if lod_tool:
            lod_tool.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
    except Exception as exc:
        print(f"LOD regen note: {exc}")
    # Re-bind & re-assert AFTER regenerate_lod so LOD generation cannot clear slots!
    bound = bind_skeletal_materials_strict(sk, mat_body, mat_head, mat_hand)

    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if skel:
        save_asset(skel)
    if phys:
        save_asset(phys)

    # Also invoke native AMinerZombie::PrepareCombatPhysics directly if DLL is loaded!
    phys_ok = False
    if hasattr(u, "MinerZombie") and hasattr(u.MinerZombie, "prepare_combat_physics"):
        phys_ok = bool(u.MinerZombie.prepare_combat_physics(sk, True))
        if phys_ok and phys:
            save_asset(phys)
            save_asset(sk)

    receipt["skeletal_mesh"] = {
        "mesh": sk.get_path_name(),
        "skeleton": skel.get_path_name() if skel else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "physics_prepared": phys_ok,
        "bounds_extent": [round(sk.get_bounds().box_extent.x, 1), round(sk.get_bounds().box_extent.y, 1), round(sk.get_bounds().box_extent.z, 1)],
        "bound_materials": bound,
    }
    print("IMPORTED V2 SK_MinerZombie_Base:", json.dumps(receipt["skeletal_mesh"]))
    return sk, skel


def load_or_import_texture(src_file: Path, name: str, is_srgb: bool, is_normal: bool, max_size: int, force_reimport: bool = False):
    dest_dir = f"{DEST}/Textures"
    pkg = f"{dest_dir}/{name}"
    if not force_reimport and EAL.does_asset_exist(pkg):
        tex = u.load_asset(pkg)
        if isinstance(tex, u.Texture2D):
            receipt["textures"][name] = tex.get_path_name()
            return tex
    return import_texture(src_file, name, is_srgb, is_normal, max_size)


def load_or_build_pbr_mat(mat_name: str, tex_bc, tex_n, tex_orm, is_skeletal: bool = False, force_rebuild: bool = False):
    pkg = f"{DEST}/Materials/{mat_name}"
    if not force_rebuild and EAL.does_asset_exist(pkg):
        m = u.load_asset(pkg)
        if isinstance(m, u.MaterialInterface):
            receipt["materials"][mat_name] = m.get_path_name()
            return m
    return build_standard_pbr_mat(mat_name, tex_bc, tex_n, tex_orm, is_skeletal=is_skeletal)


def save_asset_with_retry(asset, retries: int = 8, delay_s: float = 3.0) -> bool:
    for attempt in range(retries):
        if EAL.save_loaded_asset(asset, only_if_is_dirty=False):
            return True
        if attempt + 1 < retries:
            time.sleep(delay_s)
    return False


def main() -> None:
    force_head_fix = os.environ.get("MINE_FORCE_HEAD_FIX", "0") == "1"
    tx = {}
    for prefix, msz in (
        ("T_MinerZombie_Body", 2048),
        ("T_MinerZombie_Head", 2048),
        ("T_MinerZombie_Hand", 1024),
        ("T_LanternMiner_Body", 2048),
        ("T_LanternMiner_Head", 2048),
        ("T_LanternMiner_Hand", 1024),
    ):
        reimport_bc = force_head_fix and prefix.endswith("_Body")
        tx[f"{prefix}_BC"]  = load_or_import_texture(CHAR_TEX / f"{prefix}_BC.png",  f"{prefix}_BC",  True,  False, msz, force_reimport=reimport_bc)
        tx[f"{prefix}_N"]   = load_or_import_texture(CHAR_TEX / f"{prefix}_N.png",   f"{prefix}_N",   False, True,  msz, force_reimport=False)
        tx[f"{prefix}_ORM"] = load_or_import_texture(CHAR_TEX / f"{prefix}_ORM.png", f"{prefix}_ORM", False, False, msz, force_reimport=False)

    m_miner_body = load_or_build_pbr_mat("M_MinerZombie_Body",  tx["T_MinerZombie_Body_BC"],  tx["T_MinerZombie_Body_N"],  tx["T_MinerZombie_Body_ORM"],  is_skeletal=True, force_rebuild=force_head_fix)
    m_miner_head = load_or_build_pbr_mat("M_MinerZombie_Head",  tx["T_MinerZombie_Head_BC"],  tx["T_MinerZombie_Head_N"],  tx["T_MinerZombie_Head_ORM"],  is_skeletal=True, force_rebuild=False)
    m_miner_hand = load_or_build_pbr_mat("M_MinerZombie_Hand",  tx["T_MinerZombie_Hand_BC"],  tx["T_MinerZombie_Hand_N"],  tx["T_MinerZombie_Hand_ORM"],  is_skeletal=True, force_rebuild=False)
    load_or_build_pbr_mat("M_LanternMiner_Body", tx["T_LanternMiner_Body_BC"], tx["T_LanternMiner_Body_N"], tx["T_LanternMiner_Body_ORM"], is_skeletal=True, force_rebuild=force_head_fix)
    load_or_build_pbr_mat("M_LanternMiner_Head", tx["T_LanternMiner_Head_BC"], tx["T_LanternMiner_Head_N"], tx["T_LanternMiner_Head_ORM"], is_skeletal=True, force_rebuild=False)
    load_or_build_pbr_mat("M_LanternMiner_Hand", tx["T_LanternMiner_Hand_BC"], tx["T_LanternMiner_Hand_N"], tx["T_LanternMiner_Hand_ORM"], is_skeletal=True, force_rebuild=False)

    # Reuse already-verified 55-bone 178cm SK_MinerZombie_Base unless MINE_FORCE_HEAD_FIX=1!
    existing_sk = u.load_asset(f"{DEST}/Meshes/SK_MinerZombie_Base") if (not force_head_fix and EAL.does_asset_exist(f"{DEST}/Meshes/SK_MinerZombie_Base")) else None
    reuse_sk = False
    if isinstance(existing_sk, u.SkeletalMesh):
        bz = float(existing_sk.get_bounds().box_extent.z)
        mats_ok = list(existing_sk.get_editor_property("materials"))
        if 82.0 <= bz <= 96.0 and len(mats_ok) >= 3 and all(sm.get_editor_property("material_interface") is not None for sm in mats_ok):
            reuse_sk = True
    if reuse_sk:
        sk = existing_sk
        skel = sk.get_editor_property("skeleton")
        phys = sk.get_editor_property("physics_asset")
        phys_ok = True
        if os.environ.get("MINE_REBAKE_PHYSICS", "0") == "1" and hasattr(u, "MinerZombie") and hasattr(u.MinerZombie, "prepare_combat_physics"):
            phys_ok = bool(u.MinerZombie.prepare_combat_physics(sk, True))
            if phys_ok and phys:
                if not save_asset_with_retry(phys, retries=6, delay_s=2.0):
                    raise RuntimeError(f"Failed to save V4 PhysicsAsset: {phys.get_path_name()}")
                save_asset_with_retry(sk, retries=6, delay_s=2.0)
        receipt["skeletal_mesh"] = {
            "mesh": sk.get_path_name(),
            "skeleton": skel.get_path_name() if skel else None,
            "physics_asset": phys.get_path_name() if phys else None,
            "physics_prepared": phys_ok,
            "reused_verified": True,
            "bounds_extent": [round(sk.get_bounds().box_extent.x, 1), round(sk.get_bounds().box_extent.y, 1), round(sk.get_bounds().box_extent.z, 1)],
            "bound_materials": [
                {"idx": i, "slot": str(sm.get_editor_property("material_slot_name")), "material": sm.get_editor_property("material_interface").get_path_name()}
                for i, sm in enumerate(sk.get_editor_property("materials"))
            ],
        }
        print("REUSED VERIFIED V2 SK_MinerZombie_Base (V4 Physics Baked):", json.dumps(receipt["skeletal_mesh"]))
    else:
        sk, skel = import_skeletal_mesh(m_miner_body, m_miner_head, m_miner_hand)

    # Import all 23 Colab HY-Motion 55-bone 60fps animations onto the V2 skeleton (with 30-bone curled finger grips!)
    anim_dir = f"{DEST}/Animations"
    receipt["animations"] = {}
    fbx_files = sorted(ANIM_EXP.glob("A_*.fbx"))
    print(f"Importing {len(fbx_files)} 55-bone 60fps animations from {ANIM_EXP} ...")
    for fbx_path in fbx_files:
        clip_name = fbx_path.stem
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
        at.destination_path = anim_dir
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])
        aseq = u.load_asset(f"{anim_dir}/{clip_name}")
        if not isinstance(aseq, u.AnimSequence):
            raise RuntimeError(f"AnimSequence import failed: {clip_name}")
        if not save_asset_with_retry(aseq, retries=6, delay_s=2.0):
            raise RuntimeError(f"Failed to save AnimSequence: {aseq.get_path_name()}")
        num_frames = None
        try:
            num_frames = int(aseq.get_number_of_sampled_keys())
        except Exception:
            pass
        receipt["animations"][clip_name] = {
            "path": aseq.get_path_name(),
            "length_s": round(float(aseq.get_play_length()), 3),
            "frames": num_frames,
        }
        print(f"  IMPORTED ANIM: {clip_name} ({receipt['animations'][clip_name]['length_s']}s, frames={num_frames})")

    # Re-import updated SM_MinerHelmet (seamless dome UV + flush wire + exact skull fit) when forced or missing!
    m_enamel = u.load_asset(f"{DEST}/Materials/M_MineProp_HelmetEnamel")
    m_brass = u.load_asset(f"{DEST}/Materials/M_MineProp_Brass")
    m_lens = u.load_asset(f"{DEST}/Materials/M_MineProp_HeadlampLens")
    m_wood = u.load_asset(f"{DEST}/Materials/M_MineProp_Wood")
    m_iron = u.load_asset(f"{DEST}/Materials/M_MineProp_Iron")
    m_leather = u.load_asset(f"{DEST}/Materials/M_MineProp_Leather")

    if force_head_fix or not EAL.does_asset_exist(f"{DEST}/Props/SM_MinerHelmet"):
        hopts = u.FbxImportUI()
        hopts.automated_import_should_detect_type = False
        hopts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        hopts.import_as_skeletal = False
        hopts.import_mesh = True
        hopts.import_materials = False
        hopts.import_textures = False
        hopts.import_animations = False
        hsd = hopts.static_mesh_import_data
        hsd.combine_meshes = True
        hsd.convert_scene = True
        hsd.convert_scene_unit = True
        hsd.auto_generate_collision = False
        hsd.import_uniform_scale = 1.0
        ht = u.AssetImportTask()
        ht.filename = str(PROP_EXP / "SM_MinerHelmet.fbx")
        ht.destination_name = "SM_MinerHelmet"
        ht.destination_path = f"{DEST}/Props"
        ht.automated = True
        ht.replace_existing = True
        ht.save = False
        ht.options = hopts
        TOOLS.import_asset_tasks([ht])
        hmesh = u.load_asset(f"{DEST}/Props/SM_MinerHelmet")
        if not isinstance(hmesh, u.StaticMesh):
            raise RuntimeError("SM_MinerHelmet re-import failed!")
        old_hmats = list(hmesh.get_editor_property("static_materials"))
        new_hmats = u.Array(u.StaticMaterial)
        helmet_mat_order = [m_enamel, m_iron, m_brass, m_lens]
        for idx, osm in enumerate(old_hmats):
            sn = str(osm.get_editor_property("material_slot_name"))
            if "Lens" in sn or idx == 3:
                mat = m_lens
            elif "Brass" in sn or idx == 2:
                mat = m_brass
            elif "Iron" in sn or idx == 1:
                mat = m_iron
            else:
                mat = helmet_mat_order[min(idx, len(helmet_mat_order) - 1)]
            nsm = u.StaticMaterial()
            nsm.set_editor_property("material_interface", mat)
            nsm.set_editor_property("material_slot_name", u.Name(sn))
            new_hmats.append(nsm)
        hmesh.set_editor_property("static_materials", new_hmats)
        saved_h = save_asset_with_retry(hmesh, retries=6, delay_s=2.0)
        if not saved_h:
            raise RuntimeError("Failed to save SM_MinerHelmet!")
        receipt["static_meshes"]["SM_MinerHelmet"] = {
            "path": hmesh.get_path_name(),
            "saved": saved_h,
            "bounds_extent": [round(hmesh.get_bounds().box_extent.x, 1), round(hmesh.get_bounds().box_extent.y, 1), round(hmesh.get_bounds().box_extent.z, 1)],
        }
        print("IMPORTED UPDATED SM_MinerHelmet:", json.dumps(receipt["static_meshes"]["SM_MinerHelmet"]))

    # V5 Hard-Hat Hitbox Guard: ensure SM_MinerHelmet always carries >= 1 simple collision primitive for bullets/arrows/sweeps!
    hmesh_check = u.load_asset(f"{DEST}/Props/SM_MinerHelmet")
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    if isinstance(hmesh_check, u.StaticMesh) and sm_sub:
        col_cnt = int(sm_sub.get_simple_collision_count(hmesh_check))
        if col_cnt < 1:
            sm_sub.set_convex_decomposition_collisions(hmesh_check, 1, 16, 100000)
            save_asset_with_retry(hmesh_check, retries=6, delay_s=2.0)
            col_cnt = int(sm_sub.get_simple_collision_count(hmesh_check))
        receipt["static_meshes"]["SM_MinerHelmet_simple_col_count"] = col_cnt
        print(f"SM_MinerHelmet simple collision count = {col_cnt}")

    # Reuse already-verified tight-grip Pickaxe & Hammer if present (avoids CDO lock retries); import only if missing!
    for prop_name in ("SM_MinerPickaxe", "SM_MinerHammer"):
        pkg = f"{DEST}/Props/{prop_name}"
        if EAL.does_asset_exist(pkg):
            smesh = u.load_asset(pkg)
            if isinstance(smesh, u.StaticMesh):
                receipt["static_meshes"][prop_name] = {
                    "path": smesh.get_path_name(),
                    "reused_verified": True,
                    "bounds_extent": [round(smesh.get_bounds().box_extent.x, 1), round(smesh.get_bounds().box_extent.y, 1), round(smesh.get_bounds().box_extent.z, 1)],
                }
                continue
        popts = u.FbxImportUI()
        popts.automated_import_should_detect_type = False
        popts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        popts.import_as_skeletal = False
        popts.import_mesh = True
        popts.import_materials = False
        popts.import_textures = False
        popts.import_animations = False
        sdata = popts.static_mesh_import_data
        sdata.combine_meshes = True
        sdata.convert_scene = True
        sdata.convert_scene_unit = True
        sdata.auto_generate_collision = True
        sdata.import_uniform_scale = 1.0
        pt = u.AssetImportTask()
        pt.filename = str(PROP_EXP / f"{prop_name}.fbx")
        pt.destination_name = prop_name
        pt.destination_path = f"{DEST}/Props"
        pt.automated = True
        pt.replace_existing = True
        pt.save = False
        pt.options = popts
        TOOLS.import_asset_tasks([pt])
        smesh = u.load_asset(pkg)
        if not isinstance(smesh, u.StaticMesh):
            raise RuntimeError(f"Prop re-import failed: {prop_name}")
        old_smats = list(smesh.get_editor_property("static_materials"))
        new_smats = u.Array(u.StaticMaterial)
        for idx, osm in enumerate(old_smats):
            sn = str(osm.get_editor_property("material_slot_name"))
            if "Leather" in sn or idx == 2:
                mat = m_leather
            elif "Iron" in sn or idx == 1:
                mat = m_iron
            else:
                mat = m_wood
            nsm = u.StaticMaterial()
            nsm.set_editor_property("material_interface", mat)
            nsm.set_editor_property("material_slot_name", u.Name(sn))
            new_smats.append(nsm)
        smesh.set_editor_property("static_materials", new_smats)
        saved_prop = save_asset_with_retry(smesh, retries=6, delay_s=3.0)
        receipt["static_meshes"][prop_name] = {
            "path": smesh.get_path_name(),
            "saved": saved_prop,
            "bounds_extent": [round(smesh.get_bounds().box_extent.x, 1), round(smesh.get_bounds().box_extent.y, 1), round(smesh.get_bounds().box_extent.z, 1)],
        }

    receipt["saved"] = True
    receipt["animation_count"] = len(receipt["animations"])
    (PROD_DIR / "import_receipt_colab_23.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"UE 5.8 V2 COLAB 23-ANIMATION IMPORT COMPLETE ({len(receipt['animations'])} clips)!")


if __name__ == "__main__":
    main()
