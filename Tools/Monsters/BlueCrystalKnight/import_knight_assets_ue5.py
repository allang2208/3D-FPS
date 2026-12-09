"""Headless UE 5.8 Asset Importer for Boss 「侵蚀骑士·Анна」 (BlueCrystalKnight)
& Phase 2 Companion 「被侵蚀的左手」 (BlueCrystalSeveredHand)
& Corrupted 6-Mod Highland Greatsword Overlay + Death Rigid Crystal Shards.

Run with:
  UnrealEditor-Cmd.exe FPSGAME.uproject -run=pythonscript -script=... -nullrhi -ExecCmds="Interchange.FeatureFlags.Import.FBX 0"
"""
from __future__ import annotations

import gc
import gzip
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import unreal as u

REPO_ROOT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(REPO_ROOT / "Tools/ModernTacticalSet"))

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalKnight\V1_20261208")
PROD_DIR.mkdir(parents=True, exist_ok=True)

ROOT = "/Game/Monsters/MineZombies/BlueCrystalKnight"
DONOR_KAITLIN = "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base"
KAITLIN_SKEL = "/Game/Characters/KaitlinPlayer20261023/Native/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel"
KNIGHT_LOD_POLICY = f"{ROOT}/Meshes/DA_BlueCrystalKnight_LOD"

CRYSTAL_MAT = "/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal"
SPIDER_CRYSTAL_FALLBACK = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal"
HOSTROCK_MAT = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock"

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def save_asset_strict(asset, label: str):
    if not asset:
        raise RuntimeError(f"Null asset for {label}")
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}: {asset.get_path_name()}")
    u.log_warning(f"[SAVED] {label} -> {asset.get_path_name()}")


def ensure_knight_materials() -> dict[str, str]:
    """Create 3 zero-texture SM6 materials (+0 MB VRAM):
      1. M_BlueCrystalKnight_VisorGlow   — Cold sapphire glowing templar visor core & elbow tear glow
      2. M_BlueCrystalKnight_HiddenMask  — Masked OpacityMask=0 material to instantaneously hide body crystals on death shatter
      3. M_BlueCrystalKnight_SwordTrail  — Translucent additive glowing sapphire crystal trail for Great Whirlwind
    """
    mat_dir = f"{ROOT}/Materials"
    out = {}

    # 1. Visor Glow (DefaultLit + intense cold sapphire emissive, SkeletalMesh + StaticMesh compatible)
    p_visor = f"{mat_dir}/M_BlueCrystalKnight_VisorGlow"
    m_visor = EAL.load_asset(p_visor) if EAL.does_asset_exist(p_visor) else TOOLS.create_asset("M_BlueCrystalKnight_VisorGlow", mat_dir, u.Material, u.MaterialFactoryNew())
    m_visor.set_editor_property("used_with_skeletal_mesh", True)
    m_visor.set_editor_property("two_sided", True)
    MEL.delete_all_material_expressions(m_visor)
    bc = MEL.create_material_expression(m_visor, u.MaterialExpressionConstant3Vector, -300, -120)
    bc.set_editor_property("constant", u.LinearColor(0.03, 0.16, 0.65, 1.0))
    MEL.connect_material_property(bc, "", u.MaterialProperty.MP_BASE_COLOR)
    em = MEL.create_material_expression(m_visor, u.MaterialExpressionVectorParameter, -340, 80)
    em.set_editor_property("parameter_name", "GlowColor")
    em.set_editor_property("default_value", u.LinearColor(0.18, 0.62, 1.0, 1.0))
    sc = MEL.create_material_expression(m_visor, u.MaterialExpressionScalarParameter, -340, 260)
    sc.set_editor_property("parameter_name", "EmissiveStrength")
    sc.set_editor_property("default_value", 9.0)
    mul = MEL.create_material_expression(m_visor, u.MaterialExpressionMultiply, -120, 120)
    MEL.connect_material_expressions(em, "", mul, "A")
    MEL.connect_material_expressions(sc, "", mul, "B")
    MEL.connect_material_property(mul, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    rough = MEL.create_material_expression(m_visor, u.MaterialExpressionConstant, -200, 360)
    rough.set_editor_property("r", 0.14)
    MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m_visor)
    save_asset_strict(m_visor, "M_BlueCrystalKnight_VisorGlow")
    out["VisorGlow"] = m_visor.get_path_name()

    # 2. Hidden Mask (Masked OpacityMask = 0.0 -> hides attached body crystals cleanly on death shatter!)
    p_hide = f"{mat_dir}/M_BlueCrystalKnight_HiddenMask"
    m_hide = EAL.load_asset(p_hide) if EAL.does_asset_exist(p_hide) else TOOLS.create_asset("M_BlueCrystalKnight_HiddenMask", mat_dir, u.Material, u.MaterialFactoryNew())
    m_hide.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    m_hide.set_editor_property("used_with_skeletal_mesh", True)
    m_hide.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    MEL.delete_all_material_expressions(m_hide)
    z0 = MEL.create_material_expression(m_hide, u.MaterialExpressionConstant, -220, 0)
    z0.set_editor_property("r", 0.0)
    MEL.connect_material_property(z0, "", u.MaterialProperty.MP_OPACITY_MASK)
    MEL.recompile_material(m_hide)
    save_asset_strict(m_hide, "M_BlueCrystalKnight_HiddenMask")
    out["HiddenMask"] = m_hide.get_path_name()

    # 3. Sword Trail (Additive Unlit Sapphire Energy Arc + UV edge fade & crystal shimmer for Great Whirlwind!)
    p_trail = f"{mat_dir}/M_BlueCrystalKnight_SwordTrail"
    m_trail = EAL.load_asset(p_trail) if EAL.does_asset_exist(p_trail) else TOOLS.create_asset("M_BlueCrystalKnight_SwordTrail", mat_dir, u.Material, u.MaterialFactoryNew())
    m_trail.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m_trail.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_trail.set_editor_property("two_sided", True)
    MEL.delete_all_material_expressions(m_trail)
    uv = MEL.create_material_expression(m_trail, u.MaterialExpressionTextureCoordinate, -780, 0)
    u_mask = MEL.create_material_expression(m_trail, u.MaterialExpressionComponentMask, -600, -80)
    u_mask.set_editor_property("r", True); u_mask.set_editor_property("g", False)
    MEL.connect_material_expressions(uv, "", u_mask, "")
    v_mask = MEL.create_material_expression(m_trail, u.MaterialExpressionComponentMask, -600, 120)
    v_mask.set_editor_property("r", False); v_mask.set_editor_property("g", True)
    MEL.connect_material_expressions(uv, "", v_mask, "")
    # U = age fade (1 - U)^1.6, V = blade width (strong bright outer tip edge!)
    one_m_u = MEL.create_material_expression(m_trail, u.MaterialExpressionOneMinus, -440, -80)
    MEL.connect_material_expressions(u_mask, "", one_m_u, "")
    u_pow = MEL.create_material_expression(m_trail, u.MaterialExpressionPower, -280, -80)
    MEL.connect_material_expressions(one_m_u, "", u_pow, "Base")
    c_exp = MEL.create_material_expression(m_trail, u.MaterialExpressionConstant, -440, 20)
    c_exp.set_editor_property("r", 1.75)
    MEL.connect_material_expressions(c_exp, "", u_pow, "Exp")
    # Smooth tip highlight across V (bright sapphire edge near blade tip)
    v_pow = MEL.create_material_expression(m_trail, u.MaterialExpressionPower, -420, 140)
    MEL.connect_material_expressions(v_mask, "", v_pow, "Base")
    c_vexp = MEL.create_material_expression(m_trail, u.MaterialExpressionConstant, -560, 220)
    c_vexp.set_editor_property("r", 0.65)
    MEL.connect_material_expressions(c_vexp, "", v_pow, "Exp")
    alpha = MEL.create_material_expression(m_trail, u.MaterialExpressionMultiply, -120, 40)
    MEL.connect_material_expressions(u_pow, "", alpha, "A")
    MEL.connect_material_expressions(v_pow, "", alpha, "B")
    # Color ramp: deep royal sapphire core -> electric ice-blue blade tip!
    c_deep = MEL.create_material_expression(m_trail, u.MaterialExpressionConstant3Vector, -460, -320)
    c_deep.set_editor_property("constant", u.LinearColor(0.06, 0.32, 1.45, 1.0))
    c_tip = MEL.create_material_expression(m_trail, u.MaterialExpressionConstant3Vector, -460, -200)
    c_tip.set_editor_property("constant", u.LinearColor(0.65, 1.55, 3.60, 1.0))
    lerp_col = MEL.create_material_expression(m_trail, u.MaterialExpressionLinearInterpolate, -220, -260)
    MEL.connect_material_expressions(c_deep, "", lerp_col, "A")
    MEL.connect_material_expressions(c_tip, "", lerp_col, "B")
    MEL.connect_material_expressions(v_pow, "", lerp_col, "Alpha")
    em_out = MEL.create_material_expression(m_trail, u.MaterialExpressionMultiply, 40, -140)
    MEL.connect_material_expressions(lerp_col, "", em_out, "A")
    MEL.connect_material_expressions(alpha, "", em_out, "B")
    MEL.connect_material_property(em_out, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_trail)
    save_asset_strict(m_trail, "M_BlueCrystalKnight_SwordTrail")
    out["SwordTrail"] = m_trail.get_path_name()

    return out


def ensure_crystal_skeletal_usage():
    for mp in (CRYSTAL_MAT, SPIDER_CRYSTAL_FALLBACK, HOSTROCK_MAT):
        m = u.load_asset(mp) if EAL.does_asset_exist(mp) else None
        if m and not m.get_editor_property("used_with_skeletal_mesh"):
            m.set_editor_property("used_with_skeletal_mesh", True)
            MEL.recompile_material(m)
            EAL.save_loaded_asset(m, False)


def build_dynamic_with_colors(data: dict, native) -> u.DynamicMesh:
    """Build UE 5.8 DynamicMesh preserving exact normals, UV0, skin weights, material IDs AND linear VertexColors!"""
    positions = []
    normals = []
    uvs = []
    vcolors = []
    weights = []
    faces = []
    lookup = {}
    has_colors = bool(data.get("colors"))
    for fi, face in enumerate(data["triangles"]):
        row = []
        for ci, vi in enumerate(face):
            normal = data["normals"][fi][ci]
            uv = data["uv"][fi][ci]
            col = data["colors"][fi][ci] if has_colors else [0.0, 0.5, 0.5, 0.5]
            key = (vi, *[round(x, 6) for x in (*normal, *uv, *col)])
            if key not in lookup:
                lookup[key] = len(positions)
                positions.append(u.Vector(*data["positions"][vi]))
                normals.append(u.Vector(*normal))
                uvs.append(u.Vector2D(*uv))
                vcolors.append(u.LinearColor(float(col[0]), float(col[1]), float(col[2]), float(col[3])))
                weights.append(data["weights"][vi])
            row.append(lookup[key])
        faces.append(u.IntVector(*row))

    dm = u.DynamicMesh()
    buf = u.GeometryScriptSimpleMeshBuffers(vertices=positions, normals=normals, uv0=uvs, triangles=faces)
    vc_set_via_buf = False
    for attr in ("vertex_colors", "colors"):
        if hasattr(buf, attr):
            try:
                setattr(buf, attr, vcolors)
                vc_set_via_buf = True
                break
            except Exception:
                pass
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, buf, 0, True)

    if not vc_set_via_buf and has_colors:
        # Fallback: set vertex colors explicitly via UE 5.8 GeometryScript_MeshVertexColorFunctions!
        vc_lib = getattr(u, "GeometryScript_MeshVertexColorFunctions", None)
        if vc_lib is not None and hasattr(vc_lib, "set_mesh_per_vertex_colors"):
            clist = u.GeometryScript_List.convert_array_to_color_list(vcolors)
            vc_lib.set_mesh_per_vertex_colors(dm, clist)
            vc_set_via_buf = True
    u.log_warning(f"[KNIGHT DYNAMIC MESH] verts={len(positions)} tris={len(faces)} has_colors={has_colors} vc_applied={vc_set_via_buf}")

    B = u.GeometryScript_BoneWeights
    B.copy_bones_from_mesh(native, dm)
    B.mesh_create_bone_weights(dm)
    for vi, bindings in enumerate(weights):
        B.set_vertex_bone_weights(dm, vi, [u.GeometryScriptBoneWeight(bone_index=bi, weight=w) for bi, w in bindings])
    for ti, slot in enumerate(data["triangle_materials"]):
        u.GeometryScript_Materials.set_triangle_material_id(dm, ti, slot, True)
    return dm


def ensure_knight_lod_policy():
    """Dedicated SkeletalMeshLODSettings preserving authored Blender LOD0/1/2 verbatim (recalc_normals=False, zero section drops!)."""
    folder, name = KNIGHT_LOD_POLICY.rsplit("/", 1)
    if EAL.does_asset_exist(KNIGHT_LOD_POLICY):
        policy = u.load_asset(KNIGHT_LOD_POLICY)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = TOOLS.create_asset(name, folder, u.SkeletalMeshLODSettings, factory)
    groups = []
    for lod, screen in enumerate((1.0, 0.25, 0.09)):
        group = u.SkeletalMeshLODGroupSettings()
        reduction = group.get_editor_property("reduction_settings")
        for key, value in (
            ("base_lod", lod),
            ("num_of_triangles_percentage", 1.0),
            ("num_of_vert_percentage", 1.0),
            ("max_bones_per_vertex", 4),
            ("lock_edges", True),
            ("enforce_bone_boundaries", True),
            ("merge_coincident_vert_bones", False),
            ("welding_threshold", 0.0),
            ("recalc_normals", False),
        ):
            try:
                reduction.set_editor_property(key, value)
            except Exception:
                pass
        group.set_editor_property("reduction_settings", reduction)
        group.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
        groups.append(group)
    policy.set_editor_property("lod_groups", groups)
    save_asset_strict(policy, "DA_BlueCrystalKnight_LOD")
    return policy


def import_knight_skeletal_mesh() -> dict:
    """Import SK_BlueCrystalKnight with dedicated Blender-authored LOD0/LOD1/LOD2 on exact SK_Kaitlin_Base_Skeleton!
    Clears inherited MetaHuman ABP_Body_PostProcess & disables recompute_normals across all 3 LODs to eliminate distant black spikes."""
    import field_pants_wear_save as native
    from coyote_glove_wear_bind import bones, extract
    from coyote_glove_wear_save import remap_weights

    lod_files = [
        SRC_ROOT / "Authored" / "knight_Kaitlin_world.json.gz",
        SRC_ROOT / "Authored" / "knight_Kaitlin_lod1.json.gz",
        SRC_ROOT / "Authored" / "knight_Kaitlin_lod2.json.gz",
    ]
    for lf in lod_files:
        if not lf.is_file():
            raise RuntimeError(f"Missing authored knight LOD file: {lf}")

    donor = u.load_asset(DONOR_KAITLIN)
    policy = ensure_knight_lod_policy()
    if not donor or not policy:
        raise RuntimeError(f"Missing donor {DONOR_KAITLIN} or policy {KNIGHT_LOD_POLICY}")

    dest_folder = f"{ROOT}/Meshes"
    dest_name = "SK_BlueCrystalKnight"
    dest_path = f"{dest_folder}/{dest_name}"

    mesh = extract(donor)
    donor_bones = bones(mesh)
    donor_skel_path = donor.skeleton.get_path_name()

    def load_and_build_lod(src_gz: Path):
        d = json.loads(gzip.decompress(src_gz.read_bytes()))
        d["skeleton"] = donor_skel_path
        remap_weights(d, dict(bones=donor_bones, skeleton=donor_skel_path))
        native.separate_sewn_sheets(d)
        return d, build_dynamic_with_colors(d, mesh)

    data0, dyn0 = load_and_build_lod(lod_files[0])
    # Use Anna's dedicated Mineral-Root-Fusion Glow crystal material on crystal slots!
    knight_crystal_ref = CRYSTAL_MAT if EAL.does_asset_exist(CRYSTAL_MAT) else SPIDER_CRYSTAL_FALLBACK
    mat_refs = [
        knight_crystal_ref if ("Crystal" in sname) else ref
        for sname, ref in zip(data0["material_slots"], data0["materials"])
    ]
    materials = [u.load_asset(ref) for ref in mat_refs]
    if not all(materials):
        missing = [r for r, m in zip(mat_refs, materials) if not m]
        raise RuntimeError(f"Missing Knight materials: {missing}")

    asset = u.load_asset(dest_path) if EAL.does_asset_exist(dest_path) else TOOLS.duplicate_asset(dest_name, dest_folder, donor)
    if not asset:
        raise RuntimeError(f"Could not load or duplicate donor into {dest_path}")

    # CRITICAL FIX: Strip inherited MetaHuman ABP_Body_PostProcess (caused distant LOD bone corruption & black spikes!)
    asset.set_editor_property("post_process_anim_blueprint", None)
    asset.set_editor_property("physics_asset", None)
    asset.set_editor_property("lod_settings", None)
    cnt = SK_SUB.get_lod_count(asset)
    if cnt > 1:
        SK_SUB.remove_lods(asset, list(range(cnt - 1, 0, -1)))

    build0 = SK_SUB.get_lod_build_settings(asset, 0)
    build0.set_editor_property("use_full_precision_u_vs", True)
    build0.set_editor_property("recompute_normals", False)
    SK_SUB.set_lod_build_settings(asset, 0, build0)

    opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=materials,
        new_material_slot_names=data0["material_slots"],
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, status = u.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(
        dyn0, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=0)
    )
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_skeletal_mesh LOD0 failed for {dest_path}")

    lod_tris = [len(data0["triangles"])]
    del dyn0
    # Write dedicated clean Blender LOD1 & LOD2 directly (ZERO destructive auto-reduction, ZERO normal flip!)
    opts_sub = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=False,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    for li in (1, 2):
        d_sub, dyn_sub = load_and_build_lod(lod_files[li])
        if d_sub["material_slots"] != data0["material_slots"]:
            raise RuntimeError(f"LOD{li} material_slots mismatch: {d_sub['material_slots']} vs {data0['material_slots']}")
        _, st_sub = u.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(
            dyn_sub, asset, opts_sub, u.GeometryScriptMeshWriteLOD(lod_index=li)
        )
        if st_sub != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"copy_mesh_to_skeletal_mesh LOD{li} failed for {dest_path}")
        b_sub = SK_SUB.get_lod_build_settings(asset, li)
        b_sub.set_editor_property("use_full_precision_u_vs", True)
        b_sub.set_editor_property("recompute_normals", False)
        SK_SUB.set_lod_build_settings(asset, li, b_sub)
        lod_tris.append(len(d_sub["triangles"]))
        del d_sub, dyn_sub

    asset.set_editor_property("lod_settings", policy)
    # Re-confirm build settings after lod_settings assignment across all 3 LODs
    for li in range(SK_SUB.get_lod_count(asset)):
        b_chk = SK_SUB.get_lod_build_settings(asset, li)
        b_chk.set_editor_property("use_full_precision_u_vs", True)
        b_chk.set_editor_property("recompute_normals", False)
        SK_SUB.set_lod_build_settings(asset, li, b_chk)

    # Bake upgraded 19-body anatomically aligned Chaos ragdoll PhysicsAsset (PA_BlueCrystalKnight + PM_BlueCrystalKnight_ArmoredSoft)!
    phys_path = None
    if hasattr(u, "BlueCrystalKnight") and hasattr(u.BlueCrystalKnight, "prepare_knight_physics"):
        ok_phys = u.BlueCrystalKnight.prepare_knight_physics(asset, True)
        if not ok_phys:
            raise RuntimeError("ABlueCrystalKnight::PrepareKnightPhysics returned False")
        pm = u.load_asset(f"{ROOT}/Physics/PM_BlueCrystalKnight_ArmoredSoft")
        if pm:
            save_asset_strict(pm, "PM_BlueCrystalKnight_ArmoredSoft")
        pa = asset.get_editor_property("physics_asset")
        if pa:
            save_asset_strict(pa, "PA_BlueCrystalKnight")
            phys_path = pa.get_path_name()

    # Bind Plan A V26 Chaos Cloth (`RobeSimulationProxy` -> `RobeSkirt`) using dedicated leg-only collision recipe
    # (ZERO crystal colliders -> skirt swings freely through body crystals while maintaining strictly ZERO thigh clipping!)
    cloth_info = {}
    knight_cloth_recipe = SRC_ROOT / "knight_robe_collision_kaitlin.json"
    if knight_cloth_recipe.is_file() and hasattr(u, "FPSModularOutfitComponent") and hasattr(u.FPSModularOutfitComponent, "build_mage_robe_drape_for_body"):
        ok_cloth = u.FPSModularOutfitComponent.build_mage_robe_drape_for_body(asset, str(knight_cloth_recipe))
        if not ok_cloth:
            raise RuntimeError(f"BuildMageRobeDrapeForBody failed for SK_BlueCrystalKnight with {knight_cloth_recipe}")
        c_assets = list(asset.get_editor_property("mesh_clothing_assets"))
        cloth_info = {
            "recipe": str(knight_cloth_recipe),
            "cloth_assets": [c.get_name() for c in c_assets],
            "cloth_classes": [c.get_class().get_name() for c in c_assets],
        }
        u.log_warning(f"[KNIGHT CHAOS CLOTH BOUND] {json.dumps(cloth_info)}")

    save_asset_strict(asset, "SK_BlueCrystalKnight")

    lod_report = [
        {
            "lod": li,
            "verts": SK_SUB.get_num_verts(asset, li),
            "sections": SK_SUB.get_num_sections(asset, li),
            "recompute_normals": bool(SK_SUB.get_lod_build_settings(asset, li).get_editor_property("recompute_normals")),
            "full_uv": bool(SK_SUB.get_lod_build_settings(asset, li).get_editor_property("use_full_precision_u_vs")),
        }
        for li in range(SK_SUB.get_lod_count(asset))
    ]
    res = {
        "asset": asset.get_path_name(),
        "skeleton": asset.skeleton.get_path_name(),
        "post_process_bp": str(asset.get_editor_property("post_process_anim_blueprint")),
        "physics_asset": phys_path,
        "cloth": cloth_info,
        "lod_tris": lod_tris,
        "lods": lod_report,
        "slots": data0["material_slots"],
    }
    u.log_warning(f"[KNIGHT LOD BAKE VERIFY] {json.dumps(res)}")
    del asset, donor, mesh, data0
    gc.collect()
    u.SystemLibrary.collect_garbage()
    return res


def import_static_prop(fbx_path: Path, dest_folder: str, dest_name: str, slot_mats: list[str], add_convex: bool = False) -> str:
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    sdata = opts.static_mesh_import_data
    for k, v in (
        ("combine_meshes", True),
        ("convert_scene", True),
        ("convert_scene_unit", False),
        ("import_uniform_scale", 1.0),
        ("auto_generate_collision", add_convex),
        ("vertex_color_import_option", u.VertexColorImportOption.REPLACE),
    ):
        try:
            sdata.set_editor_property(k, v)
        except Exception:
            pass

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm = u.load_asset(f"{dest_folder}/{dest_name}")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh {dest_name}")

    # Assign exact UE materials matching slot name (immune to FBX alphabetical slot sorting!)
    visor_path = f"{ROOT}/Materials/M_BlueCrystalKnight_VisorGlow"
    smats = list(sm.get_editor_property("static_materials"))
    for i, smat in enumerate(smats):
        sname = str(smat.material_slot_name)
        if "HostRock" in sname:
            mp = HOSTROCK_MAT
        elif "VisorGlow" in sname:
            mp = visor_path
        elif "Crystal" in sname:
            mp = CRYSTAL_MAT
        else:
            mp = slot_mats[min(i, len(slot_mats) - 1)]
        m = u.load_asset(mp)
        if m:
            smat.material_interface = m
    sm.set_editor_property("static_materials", smats)

    if add_convex:
        SM_SUB.remove_collisions(sm)
        SM_SUB.set_convex_decomposition_collisions(sm, 2, 16, 100000)

    save_asset_strict(sm, dest_name)
    return sm.get_path_name()


def import_severed_hand() -> dict:
    """Import SK_BlueCrystalSeveredHand + 3 60fps animations (Idle, Punch, Death)."""
    hand_dir = SRC_ROOT / "Exports" / "SeveredHand"
    dest_mesh = f"{ROOT}/SeveredHand/Meshes"
    dest_anim = f"{ROOT}/SeveredHand/Animations"

    # Clean old SeveredHand assets so unified 18-bone hierarchy (ZERO detached shard_orbit bones!) imports cleanly!
    for old_p in (
        f"{dest_anim}/A_SeveredHand_Idle",
        f"{dest_anim}/A_SeveredHand_Punch",
        f"{dest_anim}/A_SeveredHand_Hit",
        f"{dest_anim}/A_SeveredHand_Stagger",
        f"{dest_anim}/A_SeveredHand_Death",
        f"{dest_mesh}/SK_BlueCrystalSeveredHand_PhysicsAsset",
        f"{dest_mesh}/SK_BlueCrystalSeveredHand",
        f"{dest_mesh}/SK_BlueCrystalSeveredHand_Skeleton",
    ):
        if EAL.does_asset_exist(old_p):
            EAL.delete_asset(old_p)

    # 1. SkeletalMesh (preserve LINEAR Vertex Colors!)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.create_physics_asset = True
    sdata = opts.skeletal_mesh_import_data
    for k, v in (
        ("convert_scene", True),
        ("convert_scene_unit", True),
        ("import_uniform_scale", 1.0),
        ("vertex_color_import_option", u.VertexColorImportOption.REPLACE),
    ):
        try:
            sdata.set_editor_property(k, v)
        except Exception:
            pass

    task = u.AssetImportTask()
    task.filename = str(hand_dir / "SK_BlueCrystalSeveredHand.fbx")
    task.destination_path = dest_mesh
    task.destination_name = "SK_BlueCrystalSeveredHand"
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sk = u.load_asset(f"{dest_mesh}/SK_BlueCrystalSeveredHand")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError("Failed importing SK_BlueCrystalSeveredHand")

    # Map materials cleanly by slot name
    mat_by_slot = {
        "Anna_LeftArmCrystal": u.load_asset(CRYSTAL_MAT),
        "Anna_HostRock": u.load_asset(HOSTROCK_MAT),
        "Anna_VisorGlow": u.load_asset(f"{ROOT}/Materials/M_BlueCrystalKnight_VisorGlow"),
    }
    sk_mats = list(sk.get_editor_property("materials"))
    for sm in sk_mats:
        sname = str(sm.material_slot_name)
        for key, mat in mat_by_slot.items():
            if key in sname and mat:
                sm.material_interface = mat
                break
        if not sm.material_interface:
            sm.material_interface = mat_by_slot["Anna_LeftArmCrystal"]
    sk.set_editor_property("materials", sk_mats)
    save_asset_strict(sk, "SK_BlueCrystalSeveredHand")
    skel = sk.skeleton
    save_asset_strict(skel, "SK_BlueCrystalSeveredHand_Skeleton")
    phys = sk.get_editor_property("physics_asset")
    if phys:
        save_asset_strict(phys, "SK_BlueCrystalSeveredHand_PhysicsAsset")

    return {"mesh": sk.get_path_name(), "skeleton": skel.get_path_name()}


def main():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    ensure_crystal_skeletal_usage()
    knight = import_knight_skeletal_mesh()
    if os.environ.get("ANNA_KNIGHT_ONLY") == "1":
        out_r = PROD_DIR / "ue5_knight_lod_fix_receipt.json"
        out_r.write_text(json.dumps({"knight": knight, "timestamp": time.time()}, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log_warning(f"[BLUE CRYSTAL KNIGHT LOD-FIX IMPORT PASS] {out_r}")
        return
    mats = ensure_knight_materials()

    prop_dir = SRC_ROOT / "Exports" / "Props"
    props = {}
    props["LeftArmStump"] = import_static_prop(
        prop_dir / "SM_Anna_LeftArmStump.fbx", f"{ROOT}/Props", "SM_Anna_LeftArmStump",
        [CRYSTAL_MAT, HOSTROCK_MAT, f"{ROOT}/Materials/M_BlueCrystalKnight_VisorGlow"], add_convex=False
    )
    props["SwordCorruption"] = import_static_prop(
        prop_dir / "SM_Anna_SwordCrystalCorruption.fbx", f"{ROOT}/Props", "SM_Anna_SwordCrystalCorruption",
        [CRYSTAL_MAT, HOSTROCK_MAT], add_convex=False
    )
    for idx in (1, 2, 3):
        props[f"CrystalChunk_0{idx}"] = import_static_prop(
            prop_dir / f"SM_Anna_CrystalChunk_0{idx}.fbx", f"{ROOT}/Props", f"SM_Anna_CrystalChunk_0{idx}",
            [CRYSTAL_MAT, HOSTROCK_MAT], add_convex=True
        )

    hand = import_severed_hand()

    # Chain V3 Mineral-Root-Fusion Crystal Glow Shader + ALL 5 upgraded 60fps Severed Hand animations!
    sys.path.insert(0, str(REPO_ROOT / "Tools/Monsters/BlueCrystalKnight"))
    import polish_glow_and_hand_anims_ue5 as polish_mod
    polish_mod.rebuild_glow_materials()
    hand_anims = polish_mod.reauthor_severed_hand_anims()
    hand["anims"] = hand_anims

    receipt = {
        "feature": "BlueCrystalKnight_UE5Import_V3_RootFusion_20261208",
        "materials": mats,
        "knight": knight,
        "props": props,
        "severed_hand": hand,
        "timestamp": time.time(),
    }
    out_r = PROD_DIR / "ue5_import_receipt.json"
    out_r.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[BLUE CRYSTAL KNIGHT IMPORT V3 ALL PASS] {out_r}")


if __name__ == "__main__":
    main()
