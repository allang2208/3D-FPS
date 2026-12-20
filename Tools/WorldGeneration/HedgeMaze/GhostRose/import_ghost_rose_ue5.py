"""Headless UE 5.8 (-NullRHI) importer for HedgeMaze Gold Event #8:
  「幽灵蔷薇 · Pale Thorn Rose Tree (`ghostRose`)」

Creates formal packages under /Game/Dungeons/HedgeMaze/GhostRose/
(covered by Config/DefaultGame.ini AlwaysCook /Game/Dungeons/HedgeMaze):
  - Textures/T_HM_GRS_Tree_{BC(2K), N(2K DX), ORM(1K)}       (NeverStream=False, VT=False)
  - Materials/M_HM_GRS_GhostRoseTree (SM6 Opaque, used_with_nanite, Emissive = VertexColor.R (petals) x cyan x slow breathing pulse)
  - Meshes/SM_HM_GRS_GhostRoseTree   (Nanite ON, 2 analytical KBoxElems, sculpted front faces +X, 240 cm tall)
  - Meshes/SM_HM_GRS_PetalMotes      (Non-Nanite, no collision; reuses approved M_HM_EGT_WispMote -> +0 new material)
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261218-GhostRose")
MANIFEST_PATH = PROD / "ue_export_manifest_v1.json"
RECEIPT_PATH = PROD / "ue5_import_receipt.json"

DST_ROOT = "/Game/Dungeons/HedgeMaze/GhostRose"
SHARED_MOTE_MAT = "/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Materials/M_HM_EGT_WispMote"
DST_TEX = f"{DST_ROOT}/Textures"
DST_MAT = f"{DST_ROOT}/Materials"
DST_MESH = f"{DST_ROOT}/Meshes"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
ATS = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
CYAN = u.LinearColor(0.10, 0.95, 0.85, 1.0)


def wire(src, src_pin, dst, dst_pin):
    if not MEL.connect_material_expressions(src, src_pin, dst, dst_pin):
        raise RuntimeError(f"wire {src.get_name()}.{src_pin} -> {dst.get_name()}.{dst_pin}")


def wire_prop(src, src_pin, prop):
    if not MEL.connect_material_property(src, src_pin, prop):
        raise RuntimeError(f"wire {src.get_name()}.{src_pin} -> {prop}")


def expr(mat, cls, x, y, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def scalar(mat, name, val, x, y):
    return expr(mat, u.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=val)


def const(mat, val, x, y):
    return expr(mat, u.MaterialExpressionConstant, x, y, r=val)


def binop(mat, cls, a, b, x, y, a_pin="", b_pin=""):
    n = MEL.create_material_expression(mat, cls, x, y)
    wire(a, a_pin, n, "A")
    wire(b, b_pin, n, "B")
    return n


def sine_wave(mat, time_node, rate, phase_node, x, y, phase_pin=""):
    """sin(2*pi*(Time*rate + phase)) using a period=1 Sine node."""
    r = const(mat, rate, x - 220, y)
    tm = binop(mat, u.MaterialExpressionMultiply, time_node, r, x - 110, y)
    src = tm
    if phase_node is not None:
        src = binop(mat, u.MaterialExpressionAdd, tm, phase_node, x - 40, y, b_pin=phase_pin)
    s = expr(mat, u.MaterialExpressionSine, x, y, period=1.0)
    wire(src, "", s, "")
    return s


def new_or_reset_material(name):
    pkg = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = ATS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    return mat, pkg


def import_texture(src_file, dst_name, srgb, compression, max_size):
    pkg = f"{DST_TEX}/{dst_name}"
    task = u.AssetImportTask()
    task.filename = src_file
    task.destination_path = DST_TEX
    task.destination_name = dst_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    ATS.import_asset_tasks([task])
    tex = u.load_asset(pkg)
    if not tex:
        raise RuntimeError(f"Texture import failed: {pkg}")
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("virtual_texture_streaming", False)
    tex.set_editor_property("max_texture_size", max_size)
    if compression == u.TextureCompressionSettings.TC_NORMALMAP:
        tex.set_editor_property("flip_green_channel", False)  # already DirectX in Blender
    tex.modify()
    EAL.save_loaded_asset(tex, False)
    print(f"[TEX] {pkg} srgb={srgb} max={max_size}", flush=True)
    return tex


def build_tree_material(tex_bc, tex_n, tex_orm):
    mat, pkg = new_or_reset_material("M_HM_GRS_GhostRoseTree")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", True)

    bc = expr(mat, u.MaterialExpressionTextureSample, -900, -300, texture=tex_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mul = binop(mat, u.MaterialExpressionMultiply, bc, scalar(mat, "AlbedoMul", 0.90, -700, -380), -460, -300, a_pin="RGB")
    wire_prop(mul, "", u.MaterialProperty.MP_BASE_COLOR)

    orm = expr(mat, u.MaterialExpressionTextureSample, -900, -40, texture=tex_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire_prop(orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    wire_prop(orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    wire_prop(orm, "B", u.MaterialProperty.MP_METALLIC)

    nrm = expr(mat, u.MaterialExpressionTextureSample, -900, 220, texture=tex_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire_prop(nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    # Emissive = pow(VC.R, GlowPow) * GlowColor * GlowIntensity * GlowEnabled * Pulse
    vc = expr(mat, u.MaterialExpressionVertexColor, -1300, 520)
    pw = expr(mat, u.MaterialExpressionPower, -1080, 520)
    wire(vc, "R", pw, "Base")
    wire(scalar(mat, "GlowPow", 1.15, -1300, 640), "", pw, "Exp")
    col = expr(mat, u.MaterialExpressionVectorParameter, -1080, 700, parameter_name="GlowColor", default_value=CYAN)
    e1 = binop(mat, u.MaterialExpressionMultiply, pw, col, -860, 560, b_pin="RGB")
    e2 = binop(mat, u.MaterialExpressionMultiply, e1, scalar(mat, "GlowIntensity", 5.0, -1080, 820), -700, 580)
    e3 = binop(mat, u.MaterialExpressionMultiply, e2, scalar(mat, "GlowEnabled", 1.0, -1080, 900), -560, 600)
    # Slow ghost-light breathing: 0.80 + 0.16*sin(2pi*0.17t) + 0.05*sin(2pi*0.61t)
    t = expr(mat, u.MaterialExpressionTime, -1700, 1000)
    w1 = sine_wave(mat, t, 0.17, None, -1300, 1000)
    w2 = sine_wave(mat, t, 0.61, None, -1300, 1120)
    a1 = binop(mat, u.MaterialExpressionMultiply, w1, const(mat, 0.16, -1150, 1060), -1040, 1000)
    a2 = binop(mat, u.MaterialExpressionMultiply, w2, const(mat, 0.05, -1150, 1180), -1040, 1120)
    s1 = binop(mat, u.MaterialExpressionAdd, a1, a2, -900, 1060)
    pulse = binop(mat, u.MaterialExpressionAdd, s1, const(mat, 0.80, -1000, 1240), -760, 1080)
    em = binop(mat, u.MaterialExpressionMultiply, e3, pulse, -400, 700)
    wire_prop(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    mat.modify()
    EAL.save_loaded_asset(mat, False)
    print(f"[MAT] {pkg} nanite={mat.get_editor_property('used_with_nanite')} exprs={MEL.get_num_material_expressions(mat)}", flush=True)
    return mat, pkg


def build_mote_material():
    mat, pkg = new_or_reset_material("M_HM_EGT_WispMote")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    try:
        mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    except Exception:
        pass

    vc = expr(mat, u.MaterialExpressionVertexColor, -1500, 300)
    t = expr(mat, u.MaterialExpressionTime, -1700, 600)

    # Soft round core: (1 - Fresnel(exp=1.6))^2
    fr = expr(mat, u.MaterialExpressionFresnel, -1100, -200, exponent=1.6, base_reflect_fraction=0.0)
    inv = expr(mat, u.MaterialExpressionOneMinus, -950, -200)
    wire(fr, "", inv, "")
    core = binop(mat, u.MaterialExpressionMultiply, inv, inv, -820, -200)
    # Per-wisp flicker: 0.62 + 0.38*sin(2pi*(0.45t + phase))
    fl = sine_wave(mat, t, 0.45, vc, -1100, 0, phase_pin="G")
    fla = binop(mat, u.MaterialExpressionMultiply, fl, const(mat, 0.38, -980, 60), -900, 0)
    flk = binop(mat, u.MaterialExpressionAdd, fla, const(mat, 0.62, -900, 100), -780, 20)
    col = expr(mat, u.MaterialExpressionVectorParameter, -900, -380, parameter_name="GlowColor", default_value=CYAN)
    e1 = binop(mat, u.MaterialExpressionMultiply, col, scalar(mat, "MoteIntensity", 14.0, -900, -460), -650, -380, a_pin="RGB")
    e2 = binop(mat, u.MaterialExpressionMultiply, e1, core, -500, -300)
    e3 = binop(mat, u.MaterialExpressionMultiply, e2, flk, -380, -200)
    e4 = binop(mat, u.MaterialExpressionMultiply, e3, scalar(mat, "GlowEnabled", 1.0, -500, -120), -260, -160)
    wire_prop(e4, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    # WPO drift (cm): A = DriftCm * (0.4 + B); X=sin(2pi(0.11t+G)), Y=sin(2pi(0.083t+G+0.25)), Z=1.6*sin(2pi(0.15t+G+0.5))
    amp0 = binop(mat, u.MaterialExpressionAdd, vc, const(mat, 0.4, -1400, 820), -1300, 760, a_pin="B")
    amp = binop(mat, u.MaterialExpressionMultiply, amp0, scalar(mat, "DriftCm", 7.0, -1400, 900), -1180, 780)
    ph1 = binop(mat, u.MaterialExpressionAdd, vc, const(mat, 0.25, -1400, 1000), -1300, 980, a_pin="G")
    ph2 = binop(mat, u.MaterialExpressionAdd, vc, const(mat, 0.50, -1400, 1120), -1300, 1100, a_pin="G")
    sx = sine_wave(mat, t, 0.11, vc, -1000, 700, phase_pin="G")
    sy = sine_wave(mat, t, 0.083, ph1, -1000, 900)
    sz0 = sine_wave(mat, t, 0.15, ph2, -1000, 1100)
    sz = binop(mat, u.MaterialExpressionMultiply, sz0, const(mat, 1.6, -900, 1180), -860, 1100)
    xy = binop(mat, u.MaterialExpressionAppendVector, sx, sy, -760, 800)
    xyz = binop(mat, u.MaterialExpressionAppendVector, xy, sz, -620, 900)
    wpo = binop(mat, u.MaterialExpressionMultiply, xyz, amp, -480, 900)
    wire_prop(wpo, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    mat.modify()
    EAL.save_loaded_asset(mat, False)
    print(f"[MAT] {pkg} additive unlit exprs={MEL.get_num_material_expressions(mat)}", flush=True)
    return mat, pkg


def fbx_options(nanite: bool):
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    smd = opts.static_mesh_import_data
    smd.combine_meshes = True
    smd.auto_generate_collision = False
    smd.remove_degenerates = False
    smd.build_nanite = nanite
    smd.generate_lightmap_u_vs = nanite
    smd.convert_scene = True
    smd.convert_scene_unit = False
    smd.import_uniform_scale = 100.0
    smd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    smd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    smd.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    return opts


def import_mesh(fbx_path, name, nanite):
    pkg = f"{DST_MESH}/{name}"
    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)
    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DST_MESH
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = fbx_options(nanite)
    ATS.import_asset_tasks([task])
    sm = u.load_asset(pkg)
    if not sm:
        raise RuntimeError(f"StaticMesh import failed: {pkg}")
    return sm, pkg


def size_of(sm):
    b = sm.get_bounds()
    mn = [round(float(b.origin.x - b.box_extent.x), 2), round(float(b.origin.y - b.box_extent.y), 2), round(float(b.origin.z - b.box_extent.z), 2)]
    sz = [round(float(b.box_extent.x * 2.0), 2), round(float(b.box_extent.y * 2.0), 2), round(float(b.box_extent.z * 2.0), 2)]
    return mn, sz


def import_tree(man, mat):
    sm, pkg = import_mesh(man["fbx_path"], man["mesh_name"], True)
    sm.modify()
    for i in range(len(sm.get_editor_property("static_materials"))):
        sm.set_material(i, mat)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    try:
        ns.set_editor_property("explicit_tangents", True)
    except Exception:
        pass
    ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.RELATIVE_ERROR)
    ns.set_editor_property("fallback_relative_error", 1.5)
    SM_SUB.set_nanite_settings(sm, ns, apply_changes=True)

    SM_SUB.remove_collisions(sm)
    body = sm.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    agg = body.get_editor_property("agg_geom")
    boxes = []
    for cx, cy, cz, hx, hy, hz in man["collision_boxes_cm"]:
        b = u.KBoxElem()
        b.set_editor_property("center", u.Vector(cx, cy, cz))
        b.set_editor_property("x", hx * 2.0)
        b.set_editor_property("y", hy * 2.0)
        b.set_editor_property("z", hz * 2.0)
        boxes.append(b)
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    sm.set_editor_property("body_setup", body)
    sm.modify()
    EAL.save_loaded_asset(sm, False)

    mn, sz = size_of(sm)
    assert 232.0 <= sz[2] <= 248.0, f"Unexpected tree height_cm: {sz}"
    assert -2.0 <= mn[2] <= 2.0, f"Tree not grounded at Z=0: {mn}"
    assert sm.get_editor_property("nanite_settings").get_editor_property("enabled"), "Nanite did not enable"
    cols = int(SM_SUB.get_simple_collision_count(sm))
    assert cols == 2, f"Expected 2 simple boxes, got {cols}"
    fb = int(sm.get_num_triangles(0))
    print(f"[MESH] {pkg} nanite=True fallback_tris={fb} size_cm={sz} min_cm={mn} simple_cols={cols}", flush=True)
    return {"asset": pkg, "nanite": True, "fallback_tris": fb, "fallback_relative_error": 1.5,
            "simple_collisions": cols, "size_cm": sz, "min_cm": mn}


def import_motes(man, mat):
    sm, pkg = import_mesh(man["motes_fbx_path"], man["motes_name"], False)
    sm.modify()
    for i in range(len(sm.get_editor_property("static_materials"))):
        sm.set_material(i, mat)
    SM_SUB.remove_collisions(sm)
    body = sm.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm.set_editor_property("body_setup", body)
    # WPO drift keeps motes within ~12 cm; pad bounds so they are never frustum-culled mid-drift.
    try:
        sm.set_editor_property("positive_bounds_extension", u.Vector(16.0, 16.0, 22.0))
        sm.set_editor_property("negative_bounds_extension", u.Vector(16.0, 16.0, 22.0))
    except Exception as exc:
        print(f"[MOTES] bounds extension unavailable: {exc}", flush=True)
    sm.modify()
    EAL.save_loaded_asset(sm, False)
    mn, sz = size_of(sm)
    tris = int(sm.get_num_triangles(0))
    print(f"[MESH] {pkg} nanite=False tris={tris} size_cm={sz} min_cm={mn}", flush=True)
    return {"asset": pkg, "nanite": False, "tris": tris, "size_cm": sz, "min_cm": mn}


def main():
    t0 = time.time()
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for d in (DST_TEX, DST_MAT, DST_MESH):
        EAL.make_directory(d)
    tex_bc = import_texture(man["textures"]["bc"], "T_HM_GRS_Tree_BC", True, u.TextureCompressionSettings.TC_DEFAULT, 2048)
    tex_n = import_texture(man["textures"]["n_dx"], "T_HM_GRS_Tree_N", False, u.TextureCompressionSettings.TC_NORMALMAP, 2048)
    tex_orm = import_texture(man["textures"]["orm"], "T_HM_GRS_Tree_ORM", False, u.TextureCompressionSettings.TC_MASKS, 1024)
    tree_mat, tree_mat_pkg = build_tree_material(tex_bc, tex_n, tex_orm)
    mote_mat = u.load_asset(SHARED_MOTE_MAT)
    if not mote_mat:
        raise RuntimeError(f"Shared mote material missing: {SHARED_MOTE_MAT}")
    mote_mat_pkg = SHARED_MOTE_MAT
    tree = import_tree(man, tree_mat)
    motes = import_motes(man, mote_mat)
    receipt = {
        "status": "PASS",
        "elapsed_sec": round(time.time() - t0, 1),
        "destination_root": DST_ROOT,
        "textures": [f"{DST_TEX}/T_HM_GRS_Tree_BC", f"{DST_TEX}/T_HM_GRS_Tree_N", f"{DST_TEX}/T_HM_GRS_Tree_ORM"],
        "materials": [tree_mat_pkg, mote_mat_pkg],
        "tree": tree,
        "motes": motes,
        "bloom_light_anchors_cm": man["bloom_light_anchors_cm"],
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("GHOST_ROSE_UE5_IMPORT_PASS", flush=True)


if __name__ == "__main__":
    main()
