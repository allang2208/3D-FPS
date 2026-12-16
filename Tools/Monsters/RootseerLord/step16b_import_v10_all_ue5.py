"""Step 16b: UE 5.8 Headless Importer for RootseerLord V10 Waist-Sync + Skill 5 Crooked Briar Suite.

Upgrades:
  - `M_RootseerLord_RootWood`: SM6 DefaultLit Masked (ISM-enabled, TwoSided=False) with:
      * True Top-Down / Radial / Bottom-Up Living Root Growth driven by `UV1` (`GrowUV`) & `GrowthAlpha` (default 1.0)
      * Elastic upper-waist wood-fiber torsion WPO (`WaistTorqueRad`, default 0.0, Z_rel in [56..168 cm])
      * Same-frequency upper-body vibration/flex sync WPO (`WaistJitterVec`, default (0,0,0), Z_rel in [44..168..188 cm],
        0% below Z=44 cm so ground anchor roots remain 100% bolted to the floor!)
      * Muted silver-lavender shelf mushrooms (lossless RGB VC tag) + 20-ray BVH Vertex AO + 1:1 cold charcoal bark
  - Imports ALL 6 V10 Non-Nanite 3-LOD StaticMeshes (preserving UV0 + UV1 GrowUV + REPLACE VertexColors):
      1) `SM_RootseerLord_AnchoredRoots`     (feathered waist-clasping vines + lower cross-braided struts)
      2) `SM_RootseerLord_EntangleRoot`      (Variant A: Hooked Crooked Briar Talon)
      3) `SM_RootseerLord_EntangleRoot_B`    (Variant B: Wide Sweeping Low-Mid Arching Snare Claw)
      4) `SM_RootseerLord_EntangleRoot_C`    (Variant C: Twin-Twisted Double-Helix Spiral Fangs + Shelf Fungi)
      5) `SM_RootseerLord_EntangleGroundWeb` (R=260 cm Ground-Creeping Entangling Briar Web, radial UV1)
      6) `SM_RootseerLord_RootCage`          (V10 Slender Crooked Briar Snare Prison, bottom-up UV1)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_DIR      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord")
EXP_P2_DIR   = SRC_DIR / "Exports" / "Phase2Roots"
BATCH_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/RootseerLord/V10_WaistSyncAndSkill5Briars")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "v10_ue5_import_receipt.json"

DST_TEX  = "/Game/Monsters/RootseerLord/Textures"
DST_MAT  = "/Game/Monsters/RootseerLord/Materials"
DST_MESH = "/Game/Monsters/RootseerLord/Meshes"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

ROOT_WOOD_V10_BASECOLOR_HLSL = r'''
// 20-ray BVH Vertex AO (`VC_RGB.r`) + Muted Silver-Lavender Shelf-Mushroom RGB Tag (`VC_RGB.b - VC_RGB.g`):
// Matches original `02_Torso_Back_Weave.png` exact tone (no bright white glow on mushroom caps!)
float bvhAO    = clamp(VC_RGB.r, 0.16, 1.0);
float3 woodCol = BaseCol * lerp(0.24, 1.14, bvhAO);

float fungiSig = saturate(VC_RGB.b - VC_RGB.g);
float isFungi  = smoothstep(0.20, 0.42, fungiSig);
float isCap    = smoothstep(0.62, 0.88, fungiSig);
float3 capCol  = float3(0.25, 0.21, 0.36) * lerp(0.68, 1.10, bvhAO);
float3 gillCol = float3(0.036, 0.022, 0.065) * lerp(0.50, 1.0, bvhAO);
float3 fungiCol = lerp(gillCol, capCol, isCap);

return lerp(woodCol, fungiCol, isFungi);
'''

ROOT_WOOD_V10_EMISSIVE_HLSL = r'''
// Delicate mycelium glow + Living Growing Tip Arcane Sap Glow (`GrowthAlpha < 0.995`)!
float fungiSig = saturate(VC_RGB.b - VC_RGB.g);
float isFungi  = smoothstep(0.20, 0.42, fungiSig);
float isCap    = smoothstep(0.62, 0.88, fungiSig);
float mycMask  = saturate(MaskRGB.g) * (1.0 - isFungi);
float mycWave  = 0.86 + 0.14 * sin(TimeVal * 1.9 + 0.9);
float mycLum   = saturate(dot(BaseCol, float3(0.24, 0.30, 0.46)) * 2.0);
float3 mycCol  = lerp(float3(0.34, 0.20, 0.78), float3(0.70, 0.56, 1.02), mycLum);

float3 baseMyc  = mycCol * (mycMask * max(0.0, MyceliumPulse) * mycWave * (0.36 + 0.54 * mycLum) * 0.42);
float sapWave   = 0.60 + 0.40 * sin(TimeVal * 4.2 + mycLum * 3.0);
float3 sapPulse = float3(0.48, 0.18, 1.12) * (mycMask * saturate(SapRegenGlow) * sapWave * (0.32 + 0.58 * mycLum) * 0.30);
float3 capSheen = float3(0.024, 0.018, 0.045) * (isFungi * isCap);

// Crisp deep-violet arcane sap rim strictly at the leading growing tip frontier (zero neon-magenta blowout!)
float gAlpha = saturate(GrowthAlpha);
float effT   = saturate(GrowUV.x * 0.88 + GrowUV.y * 0.10 + 0.01);
float lead   = saturate((gAlpha - effT) / 0.09);
float active = smoothstep(0.005, 0.05, gAlpha) * (1.0 - smoothstep(0.93, 0.995, gAlpha));
float tipRim = pow(1.0 - lead, 3.0) * active;
float3 growGlow = float3(0.68, 0.16, 1.68) * tipRim;

float expGuard = clamp(EyeInv.x, 0.30, 1.65);
return (baseMyc + sapPulse + capSheen + growGlow) * expGuard;
'''

ROOT_WOOD_V10_MASK_HLSL = r'''
// Progressive UV1 growth mask (`GrowthAlpha = 1.0` => 100% solid, zero clipping on static spires or settled roots!)
float gAlpha = saturate(GrowthAlpha);
if (gAlpha >= 0.995) return 1.0;
if (gAlpha <= 0.003) return 0.0;
float effT = saturate(GrowUV.x * 0.88 + GrowUV.y * 0.10 + 0.01);
return (effT <= gAlpha) ? 1.0 : 0.0;
'''

ROOT_WOOD_V10_WPO_HLSL = r'''
// 1) Living non-inverting root-tip growth WPO (`GrowthAlpha < 0.995`)
// 2) Elastic upper-waist wood-fiber torsion WPO (`WaistTorqueRad`, Z_rel in [56..168 cm]; 0 on ground!)
// 3) Same-frequency upper-body vibration/flex sync WPO (`WaistJitterVec`, world-space cm, Z_rel in [44..168..188 cm]; 0 on ground!)
float3 wpo = float3(0.0, 0.0, 0.0);

float gAlpha = saturate(GrowthAlpha);
if (gAlpha < 0.995 && gAlpha > 0.003)
{
    float effT   = saturate(GrowUV.x * 0.88 + GrowUV.y * 0.10 + 0.01);
    float lead   = saturate((gAlpha - effT) / 0.13);
    float active = smoothstep(0.005, 0.05, gAlpha) * (1.0 - smoothstep(0.93, 0.995, gAlpha));

    float isThinVine = smoothstep(0.65, 0.70, BaseUV.x);
    float thickScale = lerp(lerp(1.45, 0.45, saturate(GrowUV.x)), 0.14, isThinVine);
    float pinchAmt = pow(1.0 - lead, 1.8) * thickScale * active;
    wpo += -WorldNrm * pinchAmt;

    float wr = pow(1.0 - lead, 1.55) * active;
    float ph = GrowUV.y * 6.283185;
    wpo += float3(
        sin(TimeVal * 11.5 + effT * 24.0 + ph),
        cos(TimeVal * 10.2 + effT * 20.0 + ph * 1.3),
        sin(TimeVal * 8.4  + effT * 17.0 + ph * 0.7) * 0.50
    ) * (wr * 1.25);
}

float3 rel = WorldPos - ObjPos;

if (abs(WaistTorqueRad) > 0.001)
{
    float twistMask = smoothstep(56.0, 168.0, rel.z);
    if (twistMask > 0.001)
    {
        float ang = WaistTorqueRad * twistMask;
        float ca = cos(ang);
        float sa = sin(ang);
        float2 pxy = rel.xy;
        float2 rxy = float2(pxy.x * ca - pxy.y * sa, pxy.x * sa + pxy.y * ca);
        wpo += float3(rxy - pxy, 0.0);
    }
}

float jitSq = dot(WaistJitterVec, WaistJitterVec);
if (jitSq > 1e-6)
{
    float flexMask = pow(smoothstep(44.0, 168.0, rel.z), 1.55);
    float tipBoost = 1.0 + 0.14 * smoothstep(140.0, 188.0, rel.z);
    wpo += WaistJitterVec * (flexMask * tipBoost);
}

return wpo;
'''


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing UE asset: {path}")
    return a


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def build_v10_root_wood_mat() -> u.Material:
    t_bc  = must_load(f"{DST_TEX}/T_RootseerLord_RootWood_BC")
    t_orm = must_load(f"{DST_TEX}/T_RootseerLord_RootWood_ORM")
    t_n   = must_load(f"{DST_TEX}/T_RootseerLord_RootWood_N")
    t_em  = must_load(f"{DST_TEX}/T_RootseerLord_RootWood_EmissiveMask")

    EAL.make_directory(DST_MAT)
    full = f"{DST_MAT}/M_RootseerLord_RootWood"
    if EAL.does_asset_exist(full):
        mat = must_load(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_RootseerLord_RootWood", DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("opacity_mask_clip_value", 0.5)
    try:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
    except Exception:
        pass

    e_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -860, -420); e_bc.texture  = t_bc;  e_bc.sampler_type  = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    e_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -860, -160); e_orm.texture = t_orm; e_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    e_n   = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -860,  120); e_n.texture   = t_n;   e_n.sampler_type   = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    e_em  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -860,  400); e_em.texture  = t_em;  e_em.sampler_type  = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    e_vc  = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor,   -860, -580)

    e_uv0 = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -860, 1060)
    e_uv0.set_editor_property("coordinate_index", 0)
    e_uv1 = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -860, 1140)
    e_uv1.set_editor_property("coordinate_index", 1)
    e_wn  = MEL.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -860, 1260)
    e_wp  = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition,  -860, 1380)
    e_op  = MEL.create_material_expression(mat, u.MaterialExpressionObjectPositionWS, -860, 1500)

    def sc(pname, dval, x, y):
        sp = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(dval))
        return sp

    e_time  = MEL.create_material_expression(mat, u.MaterialExpressionTime, -860, 620)
    p_myc   = sc("MyceliumPulse",  0.85, -860, 720)
    p_sap   = sc("SapRegenGlow",   0.35, -860, 820)
    p_grow  = sc("GrowthAlpha",    1.00, -860, 920)
    p_torq  = sc("WaistTorqueRad", 0.00, -860, 1620)

    p_jit = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -860, 1740)
    p_jit.set_editor_property("parameter_name", "WaistJitterVec")
    p_jit.set_editor_property("default_value", u.LinearColor(0.0, 0.0, 0.0, 0.0))

    e_inv   = MEL.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -860, 1020)
    white   = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1120, 1020)
    white.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.connect_material_expressions(white, "", e_inv, "LightValueInput")

    # BaseColor
    c_bc = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -340, -420)
    c_bc.set_editor_property("description", "RootseerRootWood_V10CharcoalAndFungi")
    c_bc.set_editor_property("code", ROOT_WOOD_V10_BASECOLOR_HLSL)
    c_bc.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_bc.set_editor_property("inputs", [make_ci("BaseCol"), make_ci("VC_RGB")])
    MEL.connect_material_expressions(e_bc, "RGB", c_bc, "BaseCol")
    MEL.connect_material_expressions(e_vc, "",    c_bc, "VC_RGB")

    # AO + Roughness
    n_ao = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -380, -180)
    MEL.connect_material_expressions(e_orm, "R", n_ao, "A")
    MEL.connect_material_expressions(e_vc,  "R", n_ao, "B")

    n_rc = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -380, -40)
    n_rc.set_editor_property("min_default", 0.36); n_rc.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(e_orm, "G", n_rc, "")

    MEL.connect_material_property(c_bc,  "",    u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_ao,  "",    u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_rc,  "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(e_orm, "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(e_n,   "RGB", u.MaterialProperty.MP_NORMAL)

    # Emissive
    c_em = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, 440)
    c_em.set_editor_property("description", "RootseerRootWood_V10Emissive")
    c_em.set_editor_property("code", ROOT_WOOD_V10_EMISSIVE_HLSL)
    c_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_em.set_editor_property("inputs", [make_ci(k) for k in ("MaskRGB", "BaseCol", "VC_RGB", "GrowUV", "TimeVal", "MyceliumPulse", "SapRegenGlow", "GrowthAlpha", "EyeInv")])
    for expr, pin, dst in (
        (e_em, "RGB", "MaskRGB"), (e_bc, "RGB", "BaseCol"), (e_vc, "", "VC_RGB"),
        (e_uv1, "", "GrowUV"), (e_time, "", "TimeVal"), (p_myc, "", "MyceliumPulse"),
        (p_sap, "", "SapRegenGlow"), (p_grow, "", "GrowthAlpha"), (e_inv, "", "EyeInv"),
    ):
        MEL.connect_material_expressions(expr, pin, c_em, dst)
    MEL.connect_material_property(c_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    # OpacityMask
    c_om = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, 860)
    c_om.set_editor_property("description", "RootseerRootWood_V10GrowthMask")
    c_om.set_editor_property("code", ROOT_WOOD_V10_MASK_HLSL)
    c_om.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    c_om.set_editor_property("inputs", [make_ci("GrowUV"), make_ci("GrowthAlpha")])
    MEL.connect_material_expressions(e_uv1,  "", c_om, "GrowUV")
    MEL.connect_material_expressions(p_grow, "", c_om, "GrowthAlpha")
    MEL.connect_material_property(c_om, "", u.MaterialProperty.MP_OPACITY_MASK)

    # WorldPositionOffset
    c_wpo = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, 1180)
    c_wpo.set_editor_property("description", "RootseerRootWood_V10GrowthTorqueAndJitterWPO")
    c_wpo.set_editor_property("code", ROOT_WOOD_V10_WPO_HLSL)
    c_wpo.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_wpo.set_editor_property("inputs", [make_ci(k) for k in ("BaseUV", "GrowUV", "WorldNrm", "WorldPos", "ObjPos", "TimeVal", "GrowthAlpha", "WaistTorqueRad", "WaistJitterVec")])
    for expr, pin, dst in (
        (e_uv0, "", "BaseUV"), (e_uv1, "", "GrowUV"), (e_wn, "", "WorldNrm"), (e_wp, "", "WorldPos"), (e_op, "", "ObjPos"),
        (e_time, "", "TimeVal"), (p_grow, "", "GrowthAlpha"), (p_torq, "", "WaistTorqueRad"), (p_jit, "", "WaistJitterVec"),
    ):
        MEL.connect_material_expressions(expr, pin, c_wpo, dst)
    MEL.connect_material_property(c_wpo, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    print(f"[UE-V10-MAT] M_RootseerLord_RootWood (Masked+WPO Growth+Torque+WaistJitter) -> {mat.get_path_name()}", flush=True)
    return mat


def import_v10_mesh(asset_name: str, mat: u.Material, screen_sizes: list[float]) -> dict:
    lod0 = EXP_P2_DIR / f"{asset_name}_LOD0.fbx"
    lod1 = EXP_P2_DIR / f"{asset_name}_LOD1.fbx"
    lod2 = EXP_P2_DIR / f"{asset_name}_LOD2.fbx"
    for p in (lod0, lod1, lod2):
        if not p.exists():
            raise FileNotFoundError(p)

    EAL.make_directory(DST_MESH)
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
    smd.remove_degenerates = True
    smd.build_nanite = False
    smd.generate_lightmap_u_vs = False  # Strictly preserve UV1 GrowUV!
    smd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    smd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS
    smd.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    task = u.AssetImportTask()
    task.filename = str(lod0)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm = must_load(f"{DST_MESH}/{asset_name}")
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    sm.set_material(0, mat)
    SM_SUB.import_lod(sm, 1, str(lod1))
    SM_SUB.import_lod(sm, 2, str(lod2))
    try:
        sm.set_editor_property("auto_compute_lod_screen_size", False)
        SM_SUB.set_lod_screen_sizes(sm, screen_sizes)
    except Exception:
        pass

    SM_SUB.remove_collisions(sm)
    sm.modify()
    EAL.save_loaded_asset(sm, False)

    sm2 = must_load(f"{DST_MESH}/{asset_name}")
    n_lods = int(SM_SUB.get_lod_count(sm2))
    tris = [int(sm2.get_num_triangles(li)) for li in range(n_lods)]
    n_uvs = int(SM_SUB.get_num_uv_channels(sm2, 0))
    b = sm2.get_bounds()
    info = {
        "asset": sm2.get_path_name(),
        "lods": n_lods,
        "lod_tris": tris,
        "uv_channels": n_uvs,
        "origin": [round(float(b.origin.x), 1), round(float(b.origin.y), 1), round(float(b.origin.z), 1)],
        "extent": [round(float(b.box_extent.x), 1), round(float(b.box_extent.y), 1), round(float(b.box_extent.z), 1)],
    }
    print(f"[UE-V10-SM] {asset_name} lods={n_lods} tris={tris} uvs={n_uvs} ext={info['extent']}", flush=True)
    assert n_lods == 3, f"Expected 3 LODs on {asset_name}, got {n_lods}"
    assert n_uvs >= 2, f"Expected >=2 UV channels (UV0+UV1 GrowUV) on {asset_name}, got {n_uvs}"
    return info


def main() -> None:
    t0 = time.time()
    m_wood = build_v10_root_wood_mat()

    specs = [
        ("SM_RootseerLord_AnchoredRoots",     [1.0, 0.24, 0.08]),
        ("SM_RootseerLord_EntangleRoot",      [1.0, 0.18, 0.06]),
        ("SM_RootseerLord_EntangleRoot_B",    [1.0, 0.18, 0.06]),
        ("SM_RootseerLord_EntangleRoot_C",    [1.0, 0.18, 0.06]),
        ("SM_RootseerLord_EntangleGroundWeb", [1.0, 0.26, 0.09]),
        ("SM_RootseerLord_RootCage",          [1.0, 0.22, 0.07]),
    ]
    imported = {}
    for name, sizes in specs:
        imported[name] = import_v10_mesh(name, m_wood, sizes)

    receipt = {
        "batch": "RootseerLord_V10_WaistSyncAndSkill5Briars_UE5_20261216",
        "elapsed_s": round(time.time() - t0, 2),
        "material": m_wood.get_path_name(),
        "meshes": imported,
        "status": "PASS",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[UE-V10-DONE] Imported V10 WPO WaistJitter + 6 Root Meshes in {receipt['elapsed_s']}s -> {RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
