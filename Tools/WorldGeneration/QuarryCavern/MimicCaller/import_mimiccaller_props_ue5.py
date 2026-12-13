"""UE 5.8 headless importer for mimicCaller (「模仿声音的求救者」) cavern props — called from
Tools/Monsters/MimicSprite/disguise_import_ue5.py (single -nullrhi session, batch-mutex wrapper run_disguise_import.ps1).

Packages:
  /Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Materials/M_CAV_MimicCaller_Charred
  /Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes/SM_CAV_MimicCaller_CharredRemains
  /Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Materials/M_MimicCaller_HallucinationEyes
  /Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes/SM_MimicCaller_HallucinationEyes
"""
from __future__ import annotations

from pathlib import Path

import unreal as u

PROPS_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MimicCaller/Props")
ROOT = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller"
DST_MAT = f"{ROOT}/Materials"
DST_MESH = f"{ROOT}/Meshes"

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)  # subsystem is None in -run=pythonscript


def save_strict(asset, label):
    if not asset or not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"save_loaded_asset FAILED: {label}")
    u.log_warning(f"[SAVED] {label} -> {asset.get_path_name()}")


def fresh_material(folder, name):
    EAL.make_directory(folder)
    path = f"{folder}/{name}"
    m = u.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    return m


def node(m, cls, x, y, **props):
    n = MEL.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def scalar(m, name, val, x, y):
    return node(m, u.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=float(val))


def vector(m, name, rgb, x, y):
    return node(m, u.MaterialExpressionVectorParameter, x, y, parameter_name=name, default_value=u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))


def custom(m, desc, code, inputs, width, x, y):
    n = node(m, u.MaterialExpressionCustom, x, y)
    n.set_editor_property("description", desc)
    n.set_editor_property("code", code)
    n.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
    pins = []
    for k in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    n.set_editor_property("inputs", pins)
    for k, (src, outp) in inputs.items():
        if not MEL.connect_material_expressions(src, outp, n, k):
            raise RuntimeError(f"wire {desc}.{k} failed")
    return n


def out(n, prop):
    if not MEL.connect_material_property(n, "", getattr(u.MaterialProperty, prop)):
        raise RuntimeError(f"output {prop} failed")


def compile_check(m, label):
    errs = MEL.recompile_material(m)
    if errs:
        raise RuntimeError(f"{label}: material compile errors: {errs}")
    st = MEL.get_statistics(m)
    ps = int(st.get_editor_property("num_pixel_shader_instructions"))
    vs = int(st.get_editor_property("num_vertex_shader_instructions"))
    # NullRHI cannot finish a shader map, so instruction counts are 0 here; translation errors are caught above
    return {"compile_errors": [], "ps_instructions": ps, "vs_instructions": vs,
            "note": "NullRHI session: HLSL translation clean; SM6 instruction counts need a real RHI (not run)" if ps <= 0 else "SM6 compiled"}


NOISE_HLSL = r"""
float3 p = P * 0.085;
float3 i = floor(p); float3 f = frac(p); float3 w = f*f*(3.0-2.0*f);
#define H(q) frac(sin(dot(q, float3(127.1,311.7,74.7)))*43758.5453)
float n000=H(i), n100=H(i+float3(1,0,0)), n010=H(i+float3(0,1,0)), n110=H(i+float3(1,1,0));
float n001=H(i+float3(0,0,1)), n101=H(i+float3(1,0,1)), n011=H(i+float3(0,1,1)), n111=H(i+float3(1,1,1));
float nA = lerp(lerp(lerp(n000,n100,w.x), lerp(n010,n110,w.x), w.y), lerp(lerp(n001,n101,w.x), lerp(n011,n111,w.x), w.y), w.z);
float3 p2 = p * 2.37 + 5.1; float3 i2 = floor(p2); float3 f2 = frac(p2); float3 w2 = f2*f2*(3.0-2.0*f2);
float m000=H(i2), m100=H(i2+float3(1,0,0)), m010=H(i2+float3(0,1,0)), m110=H(i2+float3(1,1,0));
float m001=H(i2+float3(0,0,1)), m101=H(i2+float3(1,0,1)), m011=H(i2+float3(0,1,1)), m111=H(i2+float3(1,1,1));
float nB = lerp(lerp(lerp(m000,m100,w2.x), lerp(m010,m110,w2.x), w2.y), lerp(lerp(m001,m101,w2.x), lerp(m011,m111,w2.x), w2.y), w2.z);
#undef H
float n = nA * 0.65 + nB * 0.35;
float crack = pow(saturate(1.0 - abs(n * 2.0 - 1.0) * 7.0), 3.0);
return float3(n, crack, nB);
"""


def build_charred_material():
    m = fresh_material(DST_MAT, "M_CAV_MimicCaller_Charred")
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    pos = node(m, u.MaterialExpressionLocalPosition, -900, -100)
    vc = node(m, u.MaterialExpressionVertexColor, -900, 60)
    tm = node(m, u.MaterialExpressionTime, -900, 200)
    ember = scalar(m, "EmberStrength", 0.55, -900, 300)
    pulse = scalar(m, "EmberPulseSpeed", 0.9, -900, 380)
    ecol = vector(m, "EmberColor", (1.0, 0.26, 0.04), -900, 460)
    nz = custom(m, "MimicCaller_CharNoise", NOISE_HLSL, {"P": (pos, "")}, 3, -560, -60)
    bc = custom(m, "MimicCaller_CharBase",
                "float3 charc = lerp(float3(0.010,0.009,0.008), float3(0.034,0.029,0.024), saturate(N.x*1.3-0.15));\n"
                "float3 bone = lerp(float3(0.060,0.052,0.042), float3(0.120,0.104,0.082), N.z);\n"
                "return lerp(charc, bone, saturate(VC.g)) * (1.0 - 0.6*N.y*(1.0-VC.g));",
                {"N": (nz, ""), "VC": (vc, "")}, 3, -260, -160)
    rough = custom(m, "MimicCaller_CharRough", "return lerp(lerp(0.93, 0.62, N.y), 0.78, saturate(VC.g));",
                   {"N": (nz, ""), "VC": (vc, "")}, 1, -260, -40)
    em = custom(m, "MimicCaller_EmberCracks",
                "float flick = 0.70 + 0.30*sin(T*S*6.283 + N.z*9.0);\n"
                "return C.rgb * E * N.y * saturate(VC.r) * (1.0 - saturate(VC.g)) * flick * 2.2;",
                {"N": (nz, ""), "VC": (vc, ""), "T": (tm, ""), "S": (pulse, ""), "E": (ember, ""), "C": (ecol, "")}, 3, -260, 120)
    out(bc, "MP_BASE_COLOR")
    out(rough, "MP_ROUGHNESS")
    out(em, "MP_EMISSIVE_COLOR")
    out(node(m, u.MaterialExpressionConstant, -260, 260, r=0.3), "MP_SPECULAR")
    stats = compile_check(m, "M_CAV_MimicCaller_Charred")
    save_strict(m, "M_CAV_MimicCaller_Charred")
    return m, stats


PER_INSTANCE_NOTE = [""]

EYES_HLSL = r"""
float2 uv = UV;
float2 c1 = float2(0.30, 0.52), c2 = float2(0.70, 0.52);
float2 s = float2(1.0, 2.8);
float d1 = length((uv - c1) * s * float2(1.0, 1.0)), d2 = length((uv - c2) * s);
float core = exp(-pow(d1 / 0.045, 2.0)) + exp(-pow(d2 / 0.045, 2.0));
float halo = exp(-pow(d1 / 0.13, 2.0)) + exp(-pow(d2 / 0.13, 2.0));
float slit1 = exp(-pow((uv.x - c1.x) / 0.012, 2.0)) * exp(-pow((uv.y - c1.y) / 0.16, 2.0));
float slit2 = exp(-pow((uv.x - c2.x) / 0.012, 2.0)) * exp(-pow((uv.y - c2.y) / 0.16, 2.0));
float mask = core * 1.4 + halo * 0.35 - (slit1 + slit2) * 0.9 * core;
float ph = R * 37.0;
float wave = 0.55 + 0.45 * sin(T * (7.0 + R * 9.0) + ph) * sin(T * (2.3 + R * 3.1) + ph * 1.7);
float blink = step(0.06, frac(T * (0.17 + R * 0.11) + R));
float flick = lerp(1.0, saturate(wave) * blink, saturate(F));
return Col.rgb * saturate(mask) * G * saturate(O) * saturate(CD) * flick;
"""


def build_eyes_material():
    m = fresh_material(DST_MAT, "M_MimicCaller_HallucinationEyes")
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    uv = node(m, u.MaterialExpressionTextureCoordinate, -900, -120)
    tm = node(m, u.MaterialExpressionTime, -900, -20)
    rnd = node(m, u.MaterialExpressionPerInstanceRandom, -900, 60)
    cd = node(m, u.MaterialExpressionPerInstanceCustomData, -900, 140)
    cd.set_editor_property("data_index", 0)
    one = node(m, u.MaterialExpressionConstant, -1100, 140, r=1.0)
    if not any(MEL.connect_material_expressions(one, "", cd, pin) for pin in ("DefaultValue", "Default Value")):
        cd = one  # no default pin exposed -> skip per-instance opacity (avoid 0 default on ISMs without custom data)
    op = scalar(m, "Opacity", 1.0, -900, 240)
    fl = scalar(m, "Flicker", 0.6, -900, 320)
    gi = scalar(m, "GlowIntensity", 4.0, -900, 400)
    col = vector(m, "GlowColor", (0.32, 0.66, 1.0), -900, 480)
    em = custom(m, "MimicCaller_EyeGlints", EYES_HLSL,
                {"UV": (uv, ""), "T": (tm, ""), "R": (rnd, ""), "CD": (cd, ""), "O": (op, ""), "F": (fl, ""), "G": (gi, ""), "Col": (col, "")},
                3, -360, 100)
    out(em, "MP_EMISSIVE_COLOR")
    PER_INSTANCE_NOTE[0] = ("PerInstanceRandom = flicker/blink phase; PerInstanceCustomData[0] = opacity multiplier (default 1.0 when ISM has no custom data)"
                            if cd is not one else "PerInstanceRandom = flicker/blink phase; per-instance opacity not wired (use global Opacity)")
    stats = compile_check(m, "M_MimicCaller_HallucinationEyes")
    save_strict(m, "M_MimicCaller_HallucinationEyes")
    return m, stats


def import_static(fbx: Path, name: str, folder: str):
    if not fbx.exists():
        raise FileNotFoundError(fbx)
    EAL.make_directory(folder)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sd = opts.static_mesh_import_data
    for k, v in (("combine_meshes", True), ("auto_generate_collision", False), ("generate_lightmap_u_vs", False),
                 ("vertex_color_import_option", u.VertexColorImportOption.REPLACE), ("convert_scene", True),
                 ("convert_scene_unit", False), ("import_uniform_scale", 1.0), ("remove_degenerates", True),
                 ("build_nanite", False)):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass
    task = u.AssetImportTask()
    task.filename = str(fbx)
    task.destination_path = folder
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    sm = u.load_asset(f"{folder}/{name}")
    if sm is None:
        raise RuntimeError(f"Import failed: {folder}/{name}")
    return sm


def set_nanite(sm, enabled):
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(enabled))
    sm.set_editor_property("nanite_settings", ns)


def set_three_lods(sm, ratios=(1.0, 0.5, 0.25), sizes=(1.0, 0.30, 0.10)):
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [u.StaticMeshReductionSettings(percent_triangles=r, screen_size=s) for r, s in zip(ratios, sizes)]
    n = SM_SUB.set_lods(sm, red)
    if n != len(ratios):
        raise RuntimeError(f"set_lods failed on {sm.get_path_name()} -> {n}")


def assign_material(sm, mat):
    mats = list(sm.get_editor_property("static_materials"))
    for sl in mats:
        sl.set_editor_property("material_interface", mat)
    sm.set_editor_property("static_materials", mats)


def no_collision(sm):
    SM_SUB.remove_collisions(sm)
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        try:
            bi = bs.get_editor_property("default_instance")
            bi.set_editor_property("collision_profile_name", "NoCollision")
            bs.set_editor_property("default_instance", bi)
        except Exception as e:  # noqa: BLE001
            u.log_warning(f"[NOCOLLISION_PROFILE_SKIP] {e}")


def bounds_of(sm):
    bb = sm.get_bounding_box()
    return [[round(bb.min.x, 2), round(bb.min.y, 2), round(bb.min.z, 2)], [round(bb.max.x, 2), round(bb.max.y, 2), round(bb.max.z, 2)]]


def run():
    m_char, st_char = build_charred_material()
    m_eyes, st_eyes = build_eyes_material()

    rem = import_static(PROPS_SRC / "SM_CAV_MimicCaller_CharredRemains.fbx", "SM_CAV_MimicCaller_CharredRemains", DST_MESH)
    assign_material(rem, m_char)
    try:
        tris = int(rem.get_num_triangles(0))
    except Exception:  # noqa: BLE001
        import json as _json
        tris = int(_json.loads((PROPS_SRC / "props_authoring_report.json").read_text(encoding="utf-8"))["charred_remains"]["tris"])
    nanite = tris > 20000
    set_nanite(rem, nanite)
    if not nanite:
        set_three_lods(rem, (1.0, 0.45, 0.2), (1.0, 0.35, 0.12))
    SM_SUB.remove_collisions(rem)
    SM_SUB.set_convex_decomposition_collisions(rem, 4, 16, 200000)
    n_convex = int(SM_SUB.get_convex_collision_count(rem))
    if n_convex < 1:
        raise RuntimeError(f"CharredRemains convex_elems={n_convex} (<1)")
    bs = rem.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    save_strict(rem, "SM_CAV_MimicCaller_CharredRemains")

    eyes = import_static(PROPS_SRC / "SM_MimicCaller_HallucinationEyes.fbx", "SM_MimicCaller_HallucinationEyes", DST_MESH)
    assign_material(eyes, m_eyes)
    set_nanite(eyes, False)
    no_collision(eyes)
    save_strict(eyes, "SM_MimicCaller_HallucinationEyes")

    return {
        "charred_remains": {"mesh": rem.get_path_name(), "material": m_char.get_path_name(), "lod0_tris": tris, "nanite": nanite,
                            "lods": int(SM_SUB.get_lod_count(rem)), "convex_elems": n_convex, "bounds_cm": bounds_of(rem),
                            "material_params": {"EmberStrength": 0.55, "EmberPulseSpeed": 0.9, "EmberColor": [1.0, 0.26, 0.04]},
                            "shader": st_char},
        "hallucination_eyes": {"mesh": eyes.get_path_name(), "material": m_eyes.get_path_name(), "collision": "none",
                               "bounds_cm": bounds_of(eyes), "facing": "+X", "blend": "Additive Unlit two-sided, ISM-ready",
                               "material_params": {"Opacity": 1.0, "Flicker": 0.6, "GlowIntensity": 4.0, "GlowColor": [0.32, 0.66, 1.0]},
                               "per_instance": PER_INSTANCE_NOTE[0],
                               "shader": st_eyes},
    }
