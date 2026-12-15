"""UE 5.8 Headless Importer — HedgeMaze Theme Room #1 Gothic Misc Props (5 Meshes + 3 Zero-VRAM SM6 Procedural Shaders):
Imports:
  - SM_HM_T1_GothicCryptBrazier    (BOX collision, 3 slots: V8 Stone + V8 Iron + Pulsing Charred-Coal Embers)
  - SM_HM_T1_IronCandelabra        (NoCollision,   3 slots: V8 Iron + Votive Wax + Flickering Candle Flame)
  - SM_HM_T1_VotiveCandleCluster   (NoCollision,   3 slots: V8 Stone + Votive Wax + Flickering Candle Flame)
  - SM_HM_T1_GraveIronFence_280    (BOX collision, 2 slots: V8 Stone + V8 Iron)
  - SM_HM_T1_GothicGraveCross      (NoCollision,   1 slot : V8 Stone)
All 5 are <4.5K tris (Non-Nanite Category B per nanite-decision-rules.md, ISM-batched, 0 new textures, 0 MB extra VRAM).
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_DIR     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshyTheme01/MiscProps")
PKG_MAT     = "/Game/Dungeons/HedgeMaze/Materials"
PKG_MESH    = "/Game/Dungeons/HedgeMaze/MeshesTheme01"
RECEIPT_OUT = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-Theme01_Ossuary/theme01_misc_props_import_receipt.json")
RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed       = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def create_or_reset_mat(name: str) -> u.Material:
    lib.make_directory(PKG_MAT)
    mp = f"{PKG_MAT}/{name}"
    if lib.does_asset_exist(mp):
        mat = must_load(mp)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)
    set_prop_safe(mat, "used_with_nanite", True)
    return mat


def build_votive_wax_mat() -> u.Material:
    """Aged ivory beeswax with subtle warm subsurface-like top sheen (0 extra lights!)."""
    mat = create_or_reset_mat("M_HM_T1_VotiveWax")
    bc = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, -180)
    bc.set_editor_property("constant", u.LinearColor(0.28, 0.23, 0.15, 1.0))
    ed.connect_material_property(bc, "", u.MaterialProperty.MP_BASE_COLOR)

    rgh = ed.create_material_expression(mat, u.MaterialExpressionConstant, -420, 40)
    rgh.set_editor_property("r", 0.58)
    ed.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -420, 140)
    spec.set_editor_property("r", 0.32)
    ed.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)

    # Gentle warm inner candle-lit aged tallow glow (controlled so >240 stays 0.000%!)
    em = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 260)
    em.set_editor_property("constant", u.LinearColor(0.052, 0.028, 0.008, 1.0))
    ed.connect_material_property(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-MISC] Built {mat.get_path_name()}")
    return mat


def build_brazier_ember_mat() -> u.Material:
    """Photorealistic charred dark coal chunks with 3D world-space pulsing crimson-amber ember veins (pure native nodes, 0 VRAM!)."""
    mat = create_or_reset_mat("M_HM_T1_BrazierEmber")

    # Charred obsidian charcoal base
    bc = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -620, -260)
    bc.set_editor_property("constant", u.LinearColor(0.020, 0.014, 0.012, 1.0))
    ed.connect_material_property(bc, "", u.MaterialProperty.MP_BASE_COLOR)

    rgh = ed.create_material_expression(mat, u.MaterialExpressionConstant, -620, -80)
    rgh.set_editor_property("r", 0.90)
    ed.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    # 3D world-space procedural coal/ember crack mask via native Noise node (zero texture, 100% SM6 clean!)
    wp = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, 140)
    noise = ed.create_material_expression(mat, u.MaterialExpressionNoise, -720, 140)
    noise.set_editor_property("scale", 0.085)
    noise.set_editor_property("quality", 1)
    noise.set_editor_property("levels", 3)
    noise.set_editor_property("output_min", 0.0)
    noise.set_editor_property("output_max", 1.0)
    ed.connect_material_expressions(wp, "", noise, "Position")

    # Sharpen cracks: crack = pow(noise, 2.2), hot = pow(noise, 4.8)
    exp_crack = ed.create_material_expression(mat, u.MaterialExpressionConstant, -720, 320)
    exp_crack.set_editor_property("r", 2.2)
    pow_crack = ed.create_material_expression(mat, u.MaterialExpressionPower, -500, 140)
    ed.connect_material_expressions(noise, "", pow_crack, "Base")
    ed.connect_material_expressions(exp_crack, "", pow_crack, "Exp")

    exp_hot = ed.create_material_expression(mat, u.MaterialExpressionConstant, -720, 420)
    exp_hot.set_editor_property("r", 4.8)
    pow_hot = ed.create_material_expression(mat, u.MaterialExpressionPower, -500, 300)
    ed.connect_material_expressions(noise, "", pow_hot, "Base")
    ed.connect_material_expressions(exp_hot, "", pow_hot, "Exp")

    col_char = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -520, -10)
    col_char.set_editor_property("constant", u.LinearColor(0.025, 0.004, 0.001, 1.0))
    col_red = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -520, 480)
    col_red.set_editor_property("constant", u.LinearColor(1.55, 0.24, 0.02, 1.0))
    col_amber = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -300, 480)
    col_amber.set_editor_property("constant", u.LinearColor(2.75, 0.86, 0.12, 1.0))

    lerp1 = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -280, 140)
    ed.connect_material_expressions(col_char, "", lerp1, "A")
    ed.connect_material_expressions(col_red, "", lerp1, "B")
    ed.connect_material_expressions(pow_crack, "", lerp1, "Alpha")

    lerp2 = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -80, 220)
    ed.connect_material_expressions(lerp1, "", lerp2, "A")
    ed.connect_material_expressions(col_amber, "", lerp2, "B")
    ed.connect_material_expressions(pow_hot, "", lerp2, "Alpha")

    # Slow breathing pulse: 0.78 + 0.22 * sin(Time * 0.45)
    tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -760, 620)
    spd = ed.create_material_expression(mat, u.MaterialExpressionConstant, -760, 720)
    spd.set_editor_property("r", 0.42)
    tm_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -560, 640)
    ed.connect_material_expressions(tm, "", tm_mul, "A")
    ed.connect_material_expressions(spd, "", tm_mul, "B")

    sn = ed.create_material_expression(mat, u.MaterialExpressionSine, -380, 640)
    ed.connect_material_expressions(tm_mul, "", sn, "")

    amp = ed.create_material_expression(mat, u.MaterialExpressionConstant, -380, 740)
    amp.set_editor_property("r", 0.22)
    sn_amp = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -220, 640)
    ed.connect_material_expressions(sn, "", sn_amp, "A")
    ed.connect_material_expressions(amp, "", sn_amp, "B")

    bias = ed.create_material_expression(mat, u.MaterialExpressionConstant, -220, 760)
    bias.set_editor_property("r", 0.78)
    pulse = ed.create_material_expression(mat, u.MaterialExpressionAdd, -60, 640)
    ed.connect_material_expressions(sn_amp, "", pulse, "A")
    ed.connect_material_expressions(bias, "", pulse, "B")

    out_em = ed.create_material_expression(mat, u.MaterialExpressionMultiply, 140, 260)
    ed.connect_material_expressions(lerp2, "", out_em, "A")
    ed.connect_material_expressions(pulse, "", out_em, "B")
    ed.connect_material_property(out_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-MISC] Built {mat.get_path_name()}")
    return mat


def build_candle_flame_mat() -> u.Material:
    """Gentle flickering warm amber votive candle flame (pure native nodes, zero bloom blowout, 0 extra lights!)."""
    mat = create_or_reset_mat("M_HM_T1_CandleFlame")

    bc = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -520, -200)
    bc.set_editor_property("constant", u.LinearColor(0.95, 0.62, 0.18, 1.0))
    ed.connect_material_property(bc, "", u.MaterialProperty.MP_BASE_COLOR)

    rgh = ed.create_material_expression(mat, u.MaterialExpressionConstant, -520, -20)
    rgh.set_editor_property("r", 0.35)
    ed.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    # Gentle warm candle flicker: (2.30, 1.15, 0.25) * (0.86 + 0.14 * sin(Time * 1.15))
    col = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, 140)
    col.set_editor_property("constant", u.LinearColor(2.30, 1.15, 0.25, 1.0))

    tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -760, 300)
    spd = ed.create_material_expression(mat, u.MaterialExpressionConstant, -760, 400)
    spd.set_editor_property("r", 1.15)
    tm_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -580, 320)
    ed.connect_material_expressions(tm, "", tm_mul, "A")
    ed.connect_material_expressions(spd, "", tm_mul, "B")

    sn = ed.create_material_expression(mat, u.MaterialExpressionSine, -400, 320)
    ed.connect_material_expressions(tm_mul, "", sn, "")

    amp = ed.create_material_expression(mat, u.MaterialExpressionConstant, -400, 420)
    amp.set_editor_property("r", 0.14)
    sn_amp = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -240, 320)
    ed.connect_material_expressions(sn, "", sn_amp, "A")
    ed.connect_material_expressions(amp, "", sn_amp, "B")

    bias = ed.create_material_expression(mat, u.MaterialExpressionConstant, -240, 440)
    bias.set_editor_property("r", 0.86)
    flk = ed.create_material_expression(mat, u.MaterialExpressionAdd, -80, 320)
    ed.connect_material_expressions(sn_amp, "", flk, "A")
    ed.connect_material_expressions(bias, "", flk, "B")

    out_em = ed.create_material_expression(mat, u.MaterialExpressionMultiply, 100, 200)
    ed.connect_material_expressions(col, "", out_em, "A")
    ed.connect_material_expressions(flk, "", out_em, "B")
    ed.connect_material_property(out_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-MISC] Built {mat.get_path_name()}")
    return mat


def import_misc_mesh(fbx_name: str, asset_name: str, mat_map: dict, collision_mode: str) -> dict:
    lib.make_directory(PKG_MESH)
    src = SRC_DIR / fbx_name
    if not src.exists():
        raise FileNotFoundError(str(src))

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = PKG_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{PKG_MESH}/{asset_name}")
    bindings = []
    num_slots = len(sm.static_materials)
    for si in range(max(1, num_slots)):
        sname = str(sm.static_materials[si].material_slot_name) if si < num_slots else ""
        low = sname.lower()
        if "ember" in low:
            chosen = mat_map["ember"]
        elif "flame" in low:
            chosen = mat_map["flame"]
        elif "wax" in low:
            chosen = mat_map["wax"]
        elif "iron" in low:
            chosen = mat_map["iron"]
        else:
            chosen = mat_map["stone"]
        sm.set_material(si, chosen)
        bindings.append({"slot": si, "slot_name": sname, "material": chosen.get_path_name()})

    # Strict Category B (<4.5K tris): Non-Nanite for zero cluster overhead + crisp custom shaders
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    mesh_sub.remove_collisions(sm)
    if collision_mode == "simple_box":
        mesh_sub.add_simple_collisions(sm, u.ScriptCollisionShapeType.BOX)

    sm.modify()
    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    info = {
        "asset_path": f"{PKG_MESH}/{asset_name}",
        "source_fbx": str(src),
        "size_cm": [round(float(b.max.x - b.min.x), 1), round(float(b.max.y - b.min.y), 1), round(float(b.max.z - b.min.z), 1)],
        "min_z_cm": round(float(b.min.z), 2),
        "nanite_enabled": bool(sm.get_editor_property("nanite_settings").enabled),
        "lod0_tris": int(sm.get_num_triangles(0)),
        "simple_collision_count": int(mesh_sub.get_simple_collision_count(sm)),
        "slot_bindings": bindings,
    }
    print(f"[MISC-UE] {asset_name:32s} | tris={info['lod0_tris']:5d} size={info['size_cm']} minZ={info['min_z_cm']} slots={num_slots}")
    return info


def main():
    mat_stone = must_load(f"{PKG_MAT}/M_HM_V8_GothicStoneV32")
    mat_iron  = must_load(f"{PKG_MAT}/M_HM_V8_ForgedGothicIron")
    mat_wax   = build_votive_wax_mat()
    mat_ember = build_brazier_ember_mat()
    mat_flame = build_candle_flame_mat()

    mat_map = {
        "stone": mat_stone,
        "iron":  mat_iron,
        "wax":   mat_wax,
        "ember": mat_ember,
        "flame": mat_flame,
    }

    specs = [
        ("ossuary_crypt_brazier", "SM_HM_T1_GothicCryptBrazier.fbx",  "SM_HM_T1_GothicCryptBrazier",  "simple_box"),
        ("ossuary_candelabra",    "SM_HM_T1_IronCandelabra.fbx",      "SM_HM_T1_IronCandelabra",      "none"),
        ("ossuary_votive_candles","SM_HM_T1_VotiveCandleCluster.fbx", "SM_HM_T1_VotiveCandleCluster", "none"),
        ("ossuary_grave_fence",   "SM_HM_T1_GraveIronFence_280.fbx",  "SM_HM_T1_GraveIronFence_280",  "simple_box"),
        ("ossuary_grave_cross",   "SM_HM_T1_GothicGraveCross.fbx",    "SM_HM_T1_GothicGraveCross",    "none"),
    ]

    meshes = {}
    for key, fbx, name, col in specs:
        meshes[key] = import_misc_mesh(fbx, name, mat_map, col)

    receipt = {
        "theme": "HM_Theme_Ossuary",
        "feature": "Theme01_GothicMiscProps_5AssetUpgrade",
        "new_materials": [mat_wax.get_path_name(), mat_ember.get_path_name(), mat_flame.get_path_name()],
        "meshes": meshes,
    }
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-MISC-UE] Wrote receipt -> {RECEIPT_OUT}")


if __name__ == "__main__":
    main()
