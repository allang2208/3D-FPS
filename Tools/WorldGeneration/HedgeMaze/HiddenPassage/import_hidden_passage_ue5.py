"""UE 5.8 Headless V2 Importer & SM6 Material Assembler for HedgeMaze Exclusive Event #1: Hidden Passage (Step 1).

V2 Upgrades:
  - 33 Streaming SM6 Textures (0 NeverStream, 0 VT, 0 TC_Grayscale):
      * SentinelPortal 2K BC/N/ORM (3)
      * SentinelDoor 2K BC/N/ORM w/ forged-iron metallic mask (3)
      * CryptWall v3.2 4-Variant Broken/Missing Bricks pack: 2K Height4_RGBA + 4x 1K BC/N/ORM (13)
      * CryptFloor v3.2 4-Variant pack: 2K Height4_RGBA + 4x 1K BC/N/ORM (13)
      * HorrificEyeball 512 BC (1)
  - 6 Zero-Error SM6 Materials:
      * M_HM_HP_SentinelPortal
      * M_HM_HP_SentinelDoor (2K carved stone + metallic forged-iron hinges/rings + BVH AO vertex color + 38cm stone grain)
      * M_HM_HP_CryptWallV32 (Lock-Phase 4-Variant Single-Sampler Tangent POM locked 0.00mm to 3D Nanite missing-brick cavities!)
      * M_HM_HP_CryptFloorV32 (Upgraded 4.0cm Lock-Phase 4-Variant Single-Sampler Tangent POM w/ stronger broken/chipped relief)
      * M_HM_HP_HorrificEyeball + M_HM_HP_EyeballTendril
  - 7 StaticMeshes w/ exact analytical Chaos KBoxElem collisions (GeometryScript cook) & nanite-decision-rules.md compliance!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage")
SENT_TEX    = SRC_ROOT / "SentinelTextures"
DOOR_TEX    = SRC_ROOT / "DoorRelief" / "03_BakedPBR" / "UE5_Ready"
WALL_TEX    = SRC_ROOT / "WallV32" / "03_BakedPBR" / "UE5_Ready"
FLOOR_TEX   = SRC_ROOT / "FloorV32" / "03_BakedPBR" / "UE5_Ready"
EYE_TEX     = SRC_ROOT / "HorrificEyeball" / "horrific_eyeball_512.png"
TOME_TEX    = SRC_ROOT / "CryptTome" / "02_UE5_Ready"
MESH_SRC    = SRC_ROOT / "Meshes"
RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-HiddenPassage")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Dungeons/HedgeMaze/HiddenPassage"
PKG_TEX  = f"{PKG_ROOT}/Textures"
PKG_MAT  = f"{PKG_ROOT}/Materials"
PKG_MESH = f"{PKG_ROOT}/Meshes"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed       = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val) -> bool:
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def must_wire(src_expr, src_pin: str, dst_expr, dst_pin: str):
    if not ed.connect_material_expressions(src_expr, src_pin, dst_expr, dst_pin):
        raise RuntimeError(f"Failed wiring {src_expr.get_name()}.{src_pin} -> {dst_expr.get_name()}.{dst_pin}")


def must_wire_prop(src_expr, src_pin: str, mat_prop):
    if not ed.connect_material_property(src_expr, src_pin, mat_prop):
        raise RuntimeError(f"Failed wiring {src_expr.get_name()}.{src_pin} -> MaterialProperty {mat_prop}")


def import_tex(png_path: Path, asset_name: str, kind: str, max_size: int) -> u.Texture2D:
    if not png_path.exists():
        raise FileNotFoundError(f"Missing texture source: {png_path}")
    lib.make_directory(PKG_TEX)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = PKG_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{PKG_TEX}/{asset_name}")
    set_prop_safe(tex, "never_stream", False)
    set_prop_safe(tex, "virtual_texture_streaming", False)
    set_prop_safe(tex, "max_texture_size", max_size)

    if kind == "height4":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "compression_no_alpha", False)
        set_prop_safe(tex, "compression_quality", u.TextureCompressionQuality.TCQ_HIGHEST)
    elif kind == "bc":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
    elif kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    elif kind == "orm":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)

    tex.modify()
    lib.save_loaded_asset(tex, False)
    print(f"[HP-TEX] {asset_name:38s} | kind={kind:7s} | max={max_size}")
    return tex


def create_or_reset_material(name: str) -> u.Material:
    lib.make_directory(PKG_MAT)
    path = f"{PKG_MAT}/{name}"
    if lib.does_asset_exist(path):
        mat = must_load(path)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "two_sided", False)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)
    return mat


def wire_custom_io(custom, in_names: list[str], out_defs: list[tuple[str, object]]):
    cis = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        cis.append(ci)
    custom.set_editor_property("inputs", cis)
    if out_defs:
        cos = []
        for nm, ot in out_defs:
            co = u.CustomOutput()
            co.set_editor_property("output_name", nm)
            co.set_editor_property("output_type", ot)
            cos.append(co)
        custom.set_editor_property("additional_outputs", cos)


def build_sentinel_portal_material(t_bc, t_n, t_orm) -> u.Material:
    mat = create_or_reset_material("M_HM_HP_SentinelPortal")
    mat.set_editor_property("tangent_space_normal", True)
    s_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -640, -240)
    s_bc.set_editor_property("texture", t_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -640, 180)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    s_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -640, -30)
    s_orm.set_editor_property("texture", t_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -260, 40)
    c_spec.set_editor_property("r", 0.44)
    must_wire_prop(s_bc,   "RGB", u.MaterialProperty.MP_BASE_COLOR)
    must_wire_prop(s_n,    "RGB", u.MaterialProperty.MP_NORMAL)
    must_wire_prop(s_orm,  "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    must_wire_prop(s_orm,  "G",   u.MaterialProperty.MP_ROUGHNESS)
    must_wire_prop(s_orm,  "B",   u.MaterialProperty.MP_METALLIC)
    must_wire_prop(c_spec, "",    u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(mat); mat.modify(); lib.save_loaded_asset(mat, False)
    print("[HP-MAT] Built & compiled M_HM_HP_SentinelPortal")
    return mat


def build_sentinel_door_material(t_bc, t_n, t_orm, t_det_n) -> u.Material:
    """V2 Sculpted Gothic Stone Double Door Material:
      - 2K calibrated carved slate stone + Cycles baked AO + metallic forged-iron scroll hinges & rings
      - Multiplies Blender BVHTree VertexColor AO into crevices for razor-sharp Gothic tracery relief
      - Blends 38cm micro-stone normal detail strictly on stone (masked off forged iron!)"""
    mat = create_or_reset_material("M_HM_HP_SentinelDoor")
    mat.set_editor_property("tangent_space_normal", True)

    s_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, -260)
    s_bc.set_editor_property("texture", t_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 140)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    s_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, -60)
    s_orm.set_editor_property("texture", t_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -760, 320)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor,       -760, 400)
    to_dn = ed.create_material_expression(mat, u.MaterialExpressionTextureObject,     -760, 490)
    to_dn.set_editor_property("texture", t_det_n)
    set_prop_safe(to_dn, "sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -320, -40)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "HM_HP_SentinelDoor_PBR")
    custom.set_editor_property("code", r'''
float bvhAO  = clamp(VC.r, 0.35, 1.0);
float cavAO  = clamp(ORM.r * lerp(0.55, 1.0, bvhAO), 0.14, 1.0);
float ironM  = saturate(ORM.b);
float rgh    = clamp(ORM.g, 0.28, 0.95);

// Crisp 38 cm chiseled stone micro-grain detail strictly on carved stone (not forged iron!)
float3 detN = UnpackNormalMap(Texture2DSample(Det_N, Det_NSampler, UV * 7.5));
float3 nOut = normalize(float3(N_in.xy * 1.25 + detN.xy * (0.28 * (1.0 - ironM)), max(0.18, N_in.z)));

// Deepen carved tracery & crack cavities subtly via combined Cycles + BVH AO
float3 col = BC * lerp(0.62, 1.04, cavAO);

OutNormal = nOut;
OutRough  = rgh;
OutMetal  = ironM;
OutAO     = cavAO;
OutSpec   = lerp(0.45, 0.62, ironM);
return saturate(col);
''')
    wire_custom_io(
        custom,
        ["BC", "N_in", "ORM", "UV", "VC", "Det_N"],
        [
            ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutMetal",  u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
    )
    must_wire(s_bc,  "RGB", custom, "BC")
    must_wire(s_n,   "RGB", custom, "N_in")
    must_wire(s_orm, "RGB", custom, "ORM")
    must_wire(e_uv,  "",    custom, "UV")
    must_wire(e_vc,  "",    custom, "VC")
    must_wire(to_dn, "",    custom, "Det_N")

    must_wire_prop(custom, "",          u.MaterialProperty.MP_BASE_COLOR)
    must_wire_prop(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
    must_wire_prop(custom, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    must_wire_prop(custom, "OutMetal",  u.MaterialProperty.MP_METALLIC)
    must_wire_prop(custom, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    must_wire_prop(custom, "OutSpec",   u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat); mat.modify(); lib.save_loaded_asset(mat, False)
    print("[HP-MAT] Built & compiled M_HM_HP_SentinelDoor (2K carved stone + metallic forged iron)")
    return mat


def build_v32_4variant_pom_material(
    name: str,
    t_pack: dict,
    caps: list[str],
    t_det_bc, t_det_n, t_pud_m,
    mode: str,  # "wall" | "floor"
) -> u.Material:
    """Authors exact ue5-hard-surface-relief-v32 Lock-Phase 4-Variant Single-Sampler Tangent-Space POM!
      - mode=='wall'  -> M_HM_HP_CryptWallV32: 1.20m quadrant hash matching Blender 3D Nanite missing-brick displacement 0.00mm!
      - mode=='floor' -> M_HM_HP_CryptFloorV32: 60cm tile hash + 4.0cm deep POM + puddle mirrors + chipped/gravel boost!"""
    mat = create_or_reset_material(name)
    mat.set_editor_property("tangent_space_normal", True)

    e_uv   = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1000, -340)
    e_cam  = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS,  -1000, -260)
    e_pos  = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition,     -1000, -180)
    e_cws  = ed.create_material_expression(mat, u.MaterialExpressionCameraVectorWS,    -1200, -100)
    e_vts  = ed.create_material_expression(mat, u.MaterialExpressionTransform,         -1000, -100)
    e_vts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    e_vts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    must_wire(e_cws, "", e_vts, "")
    e_vc   = ed.create_material_expression(mat, u.MaterialExpressionVertexColor,       -1000,  -20)
    e_wn   = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS,    -1000, -420)

    tex_defs = [("Height4", t_pack["height4"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)]
    for vi, cap in enumerate(caps):
        tex_defs.append((f"V{vi}_BC",  t_pack[f"{cap}_BC"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR))
        tex_defs.append((f"V{vi}_N",   t_pack[f"{cap}_N"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL))
        tex_defs.append((f"V{vi}_ORM", t_pack[f"{cap}_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS))
    tex_defs += [
        ("Det_BC", t_det_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("Det_N",  t_det_n,  u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("Pud_M",  t_pud_m,  u.MaterialSamplerType.SAMPLERTYPE_COLOR),
    ]

    tex_objs = {}
    for idx, (nm, tex, stype) in enumerate(tex_defs):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -1000, 70 + idx * 72)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        tex_objs[nm] = to

    if mode == "wall":
        weight_block = r'''
// V3 Natural Elevation-Aware Quadrant Hash matching Blender 3D Nanite relief 0.00 mm!
// Overhead vault ceilings (|WN.z| > 0.52) strictly suppress heavy spalling -> ZERO ceiling blotches!
float2 quadCell = floor(uvBase * 2.0);
float h1 = T.Hash21(quadCell);
float h2 = T.Hash21(quadCell + float2(19.7, 43.1));
float h3 = T.Hash21(quadCell + float2(71.3, 11.9));
float macroClust = 0.5 + 0.5 * sin(uvBase.x * 0.85 + 0.7) * cos(uvBase.y * 0.72 - 1.1);
float allowSpall = step(abs(WN.z), 0.52);

float4 w4 = float4(1.0, 0.0, 0.0, 0.0);
if (allowSpall > 0.5 && h1 > 0.76 && macroClust > 0.36) w4 = float4(0.0, 0.0, 1.0, 0.0); // V2 Natural Spalled Slate
else if (h2 > 0.52)                                     w4 = float4(0.0, 1.0, 0.0, 0.0); // V1 Cracked/Chipped
else if (h3 > 0.58)                                     w4 = float4(0.0, 0.0, 0.0, 1.0); // V3 Cool Damp Seepage

float pud1 = Texture2DSample(Pud_M, Height4Sampler, pCm / 680.0 + float2(0.23, 0.41)).r;
float pud2 = Texture2DSample(Pud_M, Height4Sampler, pCm / 290.0 + float2(0.61, 0.17)).r;
float wetMask    = smoothstep(0.46, 0.78, saturate(pud1 * 0.62 + pud2 * 0.38)) * 0.56;
float puddleCore = 0.0;
float basePomCm  = 2.6;
// Macro ~8m world-space tonal break prevents any repetitive striping across the 40.8 m Boss Arena!
float macroTone  = 0.86 + 0.24 * (0.5 + 0.5 * sin(P.x / 420.0 + 0.4) * cos(P.y / 380.0 - 0.7));
float albedoGain = 0.96 * macroTone;
'''
    else:
        weight_block = r'''
// Per-Tile 60 cm Deterministic Hash across 4 same-basis broken/chipped/damp/gravel floor slabs!
float2 tileCell = floor(uvBase * 4.0);
float h1 = T.Hash21(tileCell);
float h2 = T.Hash21(tileCell + float2(19.7, 43.1));
float h3 = T.Hash21(tileCell + float2(71.3, 11.9));

float dampBias = saturate(0.32 + VC.g * 0.50);
float wDam = step(0.42, h1);
float wMos = step(1.0 - dampBias, h2) * (1.0 - wDam * 0.40);
float wGrv = step(0.58, h3) * (1.0 - saturate(wDam + wMos) * 0.50);
float wCln = max(0.04, 1.0 - saturate(wDam + wMos + wGrv));
float4 w4 = float4(wCln, wDam, wMos, wGrv);
w4 /= max(1e-4, w4.x + w4.y + w4.z + w4.w);

float pud1 = Texture2DSample(Pud_M, Height4Sampler, pCm / 540.0 + float2(0.17, 0.31)).r;
float pud2 = Texture2DSample(Pud_M, Height4Sampler, pCm / 245.0 + float2(0.59, 0.11)).r;
float wetMask    = smoothstep(0.44, 0.72, saturate(pud1 * 0.64 + pud2 * 0.44) * (0.62 + 0.52 * VC.r)) * 0.84;
float puddleCore = smoothstep(0.66, 0.88, wetMask);
float basePomCm  = 4.0;
float macroTone  = 0.88 + 0.20 * (0.5 + 0.5 * sin(P.x / 520.0 + 1.1) * cos(P.y / 480.0 - 0.5));
float albedoGain = 0.78 * macroTone;
'''

    hlsl = r'''
struct FV32Crypt
{
    float Hash21(float2 p)
    {
        p = frac(p * float2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return frac(p.x * p.y);
    }
    float EvalH(float4 h4, float4 w4)
    {
        float hAvg = dot(h4, w4);
        float hMax = max(max(h4.r * step(0.02, w4.x), h4.g * step(0.02, w4.y)),
                         max(h4.b * step(0.02, w4.z), h4.a * step(0.02, w4.w)));
        return lerp(hAvg, hMax, 0.25);
    }
};

FV32Crypt T;
float distCam = length(P - Cam);
float2 uvBase = UV0;
float2 pCm    = UV0 * 240.0;
''' + weight_block + r'''

float2 uvHit = uvBase;
float4 hHit  = float4(0.5, 0.5, 0.5, 0.5);
float  hitH  = 0.5;
float  pomShadow = 1.0;
float2 gradUV = float2(0.0, 0.0);

float3 bc = float3(0.10, 0.11, 0.12), nBl = float3(0,0,1), orm = float3(0.85, 0.72, 0.0);
float3 detBC = float3(0.5, 0.5, 0.5), detN = float3(0,0,1);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx = ddx(uvBase);
    float2 gy = ddy(uvBase);
    float2 gxH = gx * 1.45;
    float2 gyH = gy * 1.45;

    float3 vTS = normalize(CamTS);
    float viewN = saturate(vTS.z);
    float distFade  = 1.0 - smoothstep(1050.0, 2400.0, distCam);
    float grazeFade = smoothstep(0.10, 0.34, viewN);
    float waterCalm = lerp(1.0, 0.18, puddleCore);
    float pomDepthCm = basePomCm * distFade * grazeFade * waterCalm;

    [branch] if (pomDepthCm > 0.12)
    {
        float2 maxOffCm = -(vTS.xy) * (pomDepthCm / max(0.36, viewN));
        float offLen = length(maxOffCm);
        if (offLen > 7.8) maxOffCm *= (7.8 / offLen);
        float2 maxOffUV = maxOffCm / 240.0;

        const int COARSE_STEPS = 16;
        float invS = 1.0 / (float)COARSE_STEPS;
        float prevT = 0.0, curT = 1.0;
        float4 curH4 = hHit; float curH = 0.5; bool hitFound = false;

        [loop] for (int i = 0; i <= COARSE_STEPS; ++i)
        {
            float t = (float)i * invS;
            float2 uT = uvBase + (t - 0.45) * maxOffUV;
            float4 hm = Texture2DSampleGrad(Height4, Height4Sampler, uT, gxH, gyH);
            float hTest = T.EvalH(hm, w4);
            if ((1.0 - t) <= hTest) { curT = t; curH4 = hm; curH = hTest; hitFound = true; break; }
            prevT = t; curH = hTest;
        }
        float hitT = curT;
        if (hitFound && curT > 0.0)
        {
            float loT = prevT, hiT = curT;
            [unroll] for (int b = 0; b < 4; ++b)
            {
                float midT = 0.5 * (loT + hiT);
                float2 uM = uvBase + (midT - 0.45) * maxOffUV;
                float4 hm = Texture2DSampleGrad(Height4, Height4Sampler, uM, gxH, gyH);
                float hM = T.EvalH(hm, w4);
                if (hM >= (1.0 - midT)) { hiT = midT; curH4 = hm; curH = hM; } else { loT = midT; }
            }
            hitT = 0.5 * (loT + hiT);
        }
        uvHit = uvBase + (hitT - 0.45) * maxOffUV;
        hHit  = curH4;
        hitH  = curH;

        float2 shDirUV = float2(0.011, -0.013) * distFade * waterCalm;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {
            float sf = (float)s * 0.25;
            float hSh = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + shDirUV * sf, gxH, gyH), w4);
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.16)) * 2.4);
        }
        pomShadow = clamp(1.0 - shOcc * 0.48 * distFade, 0.44, 1.0);
    }
    else
    {
        hHit = Texture2DSampleGrad(Height4, Height4Sampler, uvBase, gxH, gyH);
        hitH = T.EvalH(hHit, w4);
    }

    float eps = 0.0020;
    float hXp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(eps, 0.0), gxH, gyH), w4);
    float hYp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(0.0, eps), gxH, gyH), w4);
    gradUV = float2(hitH - hXp, hitH - hYp) * (0.90 * (0.45 + 0.55 * distFade));

    float3 b0=0, n0=float3(0,0,1), o0=float3(0.85,0.72,0);
    float3 b1=0, n1=float3(0,0,1), o1=float3(0.85,0.72,0);
    float3 b2=0, n2=float3(0,0,1), o2=float3(0.85,0.72,0);
    float3 b3=0, n3=float3(0,0,1), o3=float3(0.85,0.72,0);
    [branch] if (w4.x > 0.01) { b0 = Texture2DSampleGrad(V0_BC, Height4Sampler, uvHit, gx, gy).rgb; n0 = UnpackNormalMap(Texture2DSampleGrad(V0_N, Height4Sampler, uvHit, gx, gy)); o0 = Texture2DSampleGrad(V0_ORM, Height4Sampler, uvHit, gx, gy).rgb; }
    [branch] if (w4.y > 0.01) { b1 = Texture2DSampleGrad(V1_BC, Height4Sampler, uvHit, gx, gy).rgb; n1 = UnpackNormalMap(Texture2DSampleGrad(V1_N, Height4Sampler, uvHit, gx, gy)); o1 = Texture2DSampleGrad(V1_ORM, Height4Sampler, uvHit, gx, gy).rgb; }
    [branch] if (w4.z > 0.01) { b2 = Texture2DSampleGrad(V2_BC, Height4Sampler, uvHit, gx, gy).rgb; n2 = UnpackNormalMap(Texture2DSampleGrad(V2_N, Height4Sampler, uvHit, gx, gy)); o2 = Texture2DSampleGrad(V2_ORM, Height4Sampler, uvHit, gx, gy).rgb; }
    [branch] if (w4.w > 0.01) { b3 = Texture2DSampleGrad(V3_BC, Height4Sampler, uvHit, gx, gy).rgb; n3 = UnpackNormalMap(Texture2DSampleGrad(V3_N, Height4Sampler, uvHit, gx, gy)); o3 = Texture2DSampleGrad(V3_ORM, Height4Sampler, uvHit, gx, gy).rgb; }

    bc  = b0 * w4.x + b1 * w4.y + b2 * w4.z + b3 * w4.w;
    nBl = normalize(n0 * w4.x + n1 * w4.y + n2 * w4.z + n3 * w4.w);
    orm = o0 * w4.x + o1 * w4.y + o2 * w4.z + o3 * w4.w;

    float2 detUV = pCm / 38.0;
    detBC = Texture2DSample(Det_BC, Height4Sampler, detUV).rgb;
    detN  = UnpackNormalMap(Texture2DSample(Det_N, Height4Sampler, detUV));
}
#else
{
    bc = Texture2DSampleLevel(V0_BC, Height4Sampler, uvBase, 1.0).rgb;
}
#endif

float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float slabTone = (0.88 + 0.22 * h1) * lerp(0.90, 1.10, saturate(detLum * 1.25));
float3 slabCool = lerp(float3(0.94, 0.98, 1.04), float3(1.01, 1.00, 0.98), h3);
float3 col = bc * albedoGain * slabTone * slabCool;
col *= lerp(0.68, 1.14, smoothstep(0.08, 0.85, hitH));
col *= lerp(1.0, 0.68, wetMask);

float2 pertXY = (nBl.xy * 1.55 + gradUV * 0.65 + detN.xy * 0.36) * lerp(1.0, 0.20, puddleCore);
OutNormal = normalize(float3(pertXY.x, pertXY.y, 1.0));

float rgh = clamp(orm.g, 0.36, 0.94);
rgh = lerp(rgh, 0.26, wetMask * 0.68);
rgh = lerp(rgh, 0.13, puddleCore);

float finalAO = clamp(orm.r * pomShadow, 0.22, 1.0);
col *= lerp(0.62, 1.04, finalAO);

OutRough = clamp(rgh, 0.12, 0.96);
OutSpec  = lerp(lerp(0.44, 0.60, wetMask), 0.72, puddleCore);
OutAO    = finalAO;
return saturate(col);
'''

    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -360, -80)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", f"V32_LockPhase_{mode.capitalize()}_POM")
    custom.set_editor_property("code", hlsl)
    wire_custom_io(
        custom,
        ["UV0", "Cam", "P", "CamTS", "VC", "WN"] + [nm for nm, _, _ in tex_defs],
        [
            ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
    )
    must_wire(e_uv,  "", custom, "UV0")
    must_wire(e_cam, "", custom, "Cam")
    must_wire(e_pos, "", custom, "P")
    must_wire(e_vts, "", custom, "CamTS")
    must_wire(e_vc,  "", custom, "VC")
    must_wire(e_wn,  "", custom, "WN")
    for nm, to in tex_objs.items():
        must_wire(to, "", custom, nm)

    must_wire_prop(custom, "",          u.MaterialProperty.MP_BASE_COLOR)
    must_wire_prop(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
    must_wire_prop(custom, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    must_wire_prop(custom, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    must_wire_prop(custom, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    ed.recompile_material(mat); mat.modify(); lib.save_loaded_asset(mat, False)
    print(f"[HP-MAT] Built & compiled {name} (v3.2 Lock-Phase 4-Variant Single-Sampler POM)")
    return mat


def build_crypt_arch_stone_material(wall_pack: dict, t_det_bc, t_det_n, t_pud_m) -> u.Material:
    """Authors V6 Dressed Cut-Stone Arch Material (M_HM_HP_CryptArchStone) w/ +0 MB extra VRAM!
      - Reuses the exact cool-slate quarry textures of M_HM_HP_CryptWallV32 (Weathered / Cracked / DampEroded)
      - VC.r = 16-ray Blender BVHTree contact AO against barrel vault & side walls
      - VC.g = Per-voussoir/quoin deterministic quarry tone & variant selector
      - VC.b = 0.0 recessed mortar collar / 0.52 dressed stone face / 0.94..1.0 45-deg beveled edge catchlight
      - Strict TwoSided=False, Nanite-enabled, single shared wrap sampler, precomputed ddx/ddy for zero mip seam!"""
    mat = create_or_reset_material("M_HM_HP_CryptArchStone")
    mat.set_editor_property("tangent_space_normal", True)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1000, -340)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition,     -1000, -250)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor,       -1000, -160)
    e_wn  = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS,    -1000,  -70)

    tex_defs = [
        ("V0_BC",  wall_pack["Weathered_BC"],   u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("V0_N",   wall_pack["Weathered_N"],    u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("V0_ORM", wall_pack["Weathered_ORM"],  u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("V1_BC",  wall_pack["Cracked_BC"],     u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("V1_N",   wall_pack["Cracked_N"],      u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("V1_ORM", wall_pack["Cracked_ORM"],    u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("V3_BC",  wall_pack["DampEroded_BC"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("V3_N",   wall_pack["DampEroded_N"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("V3_ORM", wall_pack["DampEroded_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("Det_BC", t_det_bc,                    u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("Det_N",  t_det_n,                     u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("Pud_M",  t_pud_m,                     u.MaterialSamplerType.SAMPLERTYPE_COLOR),
    ]
    tex_objs = {}
    for idx, (nm, tex, stype) in enumerate(tex_defs):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -1000, 40 + idx * 72)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        tex_objs[nm] = to

    hlsl = r'''
float bvhAO    = clamp(VC.r, 0.36, 1.0);
float hBlock   = saturate(VC.g);
float edgeCode = saturate(VC.b);
float isMortar = 1.0 - smoothstep(0.06, 0.22, edgeCode);
float isBevel  = smoothstep(0.62, 0.76, edgeCode);

float3 bc    = float3(0.11, 0.12, 0.13);
float3 nBl   = float3(0.0, 0.0, 1.0);
float3 orm   = float3(0.85, 0.72, 0.0);
float3 detBC = float3(0.5, 0.5, 0.5);
float3 detN  = float3(0.0, 0.0, 1.0);
float  pud1  = 0.0;
float  pud2  = 0.0;

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx = ddx(UV0);
    float2 gy = ddy(UV0);
    [branch] if (hBlock < 0.48)
    {
        bc  = Texture2DSampleGrad(V0_BC,  V0_BCSampler, UV0, gx, gy).rgb;
        nBl = UnpackNormalMap(Texture2DSampleGrad(V0_N,   V0_BCSampler, UV0, gx, gy));
        orm = Texture2DSampleGrad(V0_ORM, V0_BCSampler, UV0, gx, gy).rgb;
    }
    else if (hBlock < 0.78)
    {
        bc  = Texture2DSampleGrad(V1_BC,  V0_BCSampler, UV0, gx, gy).rgb;
        nBl = UnpackNormalMap(Texture2DSampleGrad(V1_N,   V0_BCSampler, UV0, gx, gy));
        orm = Texture2DSampleGrad(V1_ORM, V0_BCSampler, UV0, gx, gy).rgb;
    }
    else
    {
        bc  = Texture2DSampleGrad(V3_BC,  V0_BCSampler, UV0, gx, gy).rgb;
        nBl = UnpackNormalMap(Texture2DSampleGrad(V3_N,   V0_BCSampler, UV0, gx, gy));
        orm = Texture2DSampleGrad(V3_ORM, V0_BCSampler, UV0, gx, gy).rgb;
    }

    // 38 cm physical chiseled stone micro-grain matching M_HM_HP_CryptWallV32 texel density
    float2 detUV = UV0 * 6.35;
    detBC = Texture2DSample(Det_BC, V0_BCSampler, detUV).rgb;
    detN  = UnpackNormalMap(Texture2DSample(Det_N, V0_BCSampler, detUV));

    // World-space subterranean seepage matching adjacent walls continuously across pilasters & arches
    float2 wPudUV1 = float2((P.x + P.y) / 680.0 + 0.23, P.z / 540.0 + 0.41);
    float2 wPudUV2 = float2((P.x - P.y) / 290.0 + 0.61, P.z / 290.0 + 0.17);
    pud1 = Texture2DSample(Pud_M, V0_BCSampler, wPudUV1).r;
    pud2 = Texture2DSample(Pud_M, V0_BCSampler, wPudUV2).r;
}
#else
{
    bc = Texture2DSampleLevel(V0_BC, V0_BCSampler, UV0, 1.0).rgb;
}
#endif

// Match exact M_HM_HP_CryptWallV32 quarry palette, macro world-space tone & subterranean humidity
float macroTone = 0.86 + 0.24 * (0.5 + 0.5 * sin(P.x / 420.0 + 0.4) * cos(P.y / 380.0 - 0.7));
float detLum    = dot(detBC, float3(0.299, 0.587, 0.114));
float blockTone = (0.90 + 0.18 * hBlock) * lerp(0.90, 1.10, saturate(detLum * 1.25));
float hCool     = frac(hBlock * 17.31 + 0.19);
float3 coolTint = lerp(float3(0.94, 0.98, 1.04), float3(1.01, 1.00, 0.98), hCool);
float wetMask   = smoothstep(0.48, 0.80, saturate(pud1 * 0.62 + pud2 * 0.38)) * 0.40 * (1.0 - isMortar);

// Base dressed stone luminance calibrated directly to M_HM_HP_CryptWallV32 raised stone faces
float3 col = bc * (1.00 * macroTone) * blockTone * coolTint;
col *= lerp(1.0, 0.72, wetMask);

// Natural ash-lime mortar (matches adjacent CryptWall mortar tone!) & whisper-subtle real 45-deg edge catch (0 white stripes!)
col *= lerp(1.0, 0.58, isMortar);
col *= lerp(1.0, 1.03, isBevel);

// Combine texture cavity AO with 16-ray full-room Blender BVHTree contact AO (natural shadow in vault creases, never pitch black!)
float finalAO = clamp(orm.r * lerp(0.56, 1.0, bvhAO) * lerp(1.0, 0.72, isMortar), 0.30, 1.0);
col *= lerp(0.64, 1.04, finalAO);

// Crisp tangent normal: strong quarry face chiseling + micro-grain, softer recessed mortar
float nStr = lerp(1.38, 0.75, isMortar);
float2 pertXY = nBl.xy * nStr + detN.xy * lerp(0.36, 0.22, isMortar);
OutNormal = normalize(float3(pertXY.x, pertXY.y, 1.0));

float rgh = clamp(orm.g, 0.42, 0.94);
rgh = lerp(rgh, max(0.42, rgh - 0.05), isBevel);
rgh = lerp(rgh, 0.30, wetMask * 0.58);
rgh = lerp(rgh, 0.94, isMortar);

OutRough = clamp(rgh, 0.26, 0.96);
OutSpec  = lerp(lerp(0.42, 0.54, wetMask), 0.28, isMortar);
OutAO    = finalAO;
return saturate(col);
'''

    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -360, -80)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "HM_HP_CryptArchStone_V6")
    custom.set_editor_property("code", hlsl)
    wire_custom_io(
        custom,
        ["UV0", "P", "VC", "WN"] + [nm for nm, _, _ in tex_defs],
        [
            ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
    )
    must_wire(e_uv,  "", custom, "UV0")
    must_wire(e_pos, "", custom, "P")
    must_wire(e_vc,  "", custom, "VC")
    must_wire(e_wn,  "", custom, "WN")
    for nm, to in tex_objs.items():
        must_wire(to, "", custom, nm)

    must_wire_prop(custom, "",          u.MaterialProperty.MP_BASE_COLOR)
    must_wire_prop(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
    must_wire_prop(custom, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    must_wire_prop(custom, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    must_wire_prop(custom, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    ed.recompile_material(mat); mat.modify(); lib.save_loaded_asset(mat, False)
    print("[HP-MAT] Built & compiled M_HM_HP_CryptArchStone (+0 MB VRAM dressed-stone arch material)")
    return mat


def build_eyeball_materials(t_eye_bc) -> tuple[u.Material, u.Material]:
    mat_eye = create_or_reset_material("M_HM_HP_HorrificEyeball")
    s_bc = ed.create_material_expression(mat_eye, u.MaterialExpressionTextureSample, -620, -180)
    s_bc.set_editor_property("texture", t_eye_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    e_time = ed.create_material_expression(mat_eye, u.MaterialExpressionTime, -620, 120)
    e_uv   = ed.create_material_expression(mat_eye, u.MaterialExpressionTextureCoordinate, -620, 220)
    em_c = ed.create_material_expression(mat_eye, u.MaterialExpressionCustom, -280, 120)
    em_c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    em_c.set_editor_property("code", r'''
float d = length(UV - float2(0.5, 0.5));
float irisRing = smoothstep(0.26, 0.16, d) * smoothstep(0.04, 0.09, d);
float pulse = 0.65 + 0.35 * sin(T * 1.85);
return BC * float3(1.15, 0.82, 0.38) * (irisRing * 1.45 * pulse);
''')
    wire_custom_io(em_c, ["BC", "T", "UV"], [])
    must_wire(s_bc, "RGB", em_c, "BC"); must_wire(e_time, "", em_c, "T"); must_wire(e_uv, "", em_c, "UV")
    c_rgh = ed.create_material_expression(mat_eye, u.MaterialExpressionConstant, -280, -40); c_rgh.set_editor_property("r", 0.16)
    c_spc = ed.create_material_expression(mat_eye, u.MaterialExpressionConstant, -280, 30);  c_spc.set_editor_property("r", 0.68)
    must_wire_prop(s_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR); must_wire_prop(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    must_wire_prop(c_spc, "", u.MaterialProperty.MP_SPECULAR);     must_wire_prop(em_c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.recompile_material(mat_eye); mat_eye.modify(); lib.save_loaded_asset(mat_eye, False)

    mat_ten = create_or_reset_material("M_HM_HP_EyeballTendril")
    c_col = ed.create_material_expression(mat_ten, u.MaterialExpressionConstant3Vector, -360, -100)
    c_col.set_editor_property("constant", u.LinearColor(0.042, 0.030, 0.024, 1.0))
    c_r2 = ed.create_material_expression(mat_ten, u.MaterialExpressionConstant, -360, 40);  c_r2.set_editor_property("r", 0.84)
    c_s2 = ed.create_material_expression(mat_ten, u.MaterialExpressionConstant, -360, 120); c_s2.set_editor_property("r", 0.24)
    must_wire_prop(c_col, "", u.MaterialProperty.MP_BASE_COLOR); must_wire_prop(c_r2, "", u.MaterialProperty.MP_ROUGHNESS); must_wire_prop(c_s2, "", u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(mat_ten); mat_ten.modify(); lib.save_loaded_asset(mat_ten, False)
    print("[HP-MAT] Built & compiled M_HM_HP_HorrificEyeball + M_HM_HP_EyeballTendril")
    return mat_eye, mat_ten


def build_crypt_tome_materials(t_pg_bc, t_pg_n, t_pg_orm, t_cv_bc, t_cv_n, t_cv_orm) -> dict:
    """Authors 4 zero-error SM6 materials for SM_HM_HP_CryptTome_Open (Pages, Cover, Brass Metal, Crimson Ribbon)."""
    def make_textured_tome_mat(mat_name: str, t_bc, t_n, t_orm, ao_str: float):
        mat = create_or_reset_material(mat_name)
        s_bc  = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, -240)
        s_bc.set_editor_property("texture", t_bc);  s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        s_n   = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -680,   40)
        s_n.set_editor_property("texture", t_n);    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        s_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -680,  320)
        s_orm.set_editor_property("texture", t_orm); s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor,   -680,  580)

        c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -300, -40)
        c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        c.set_editor_property("code", f'''
float ao = clamp(ORM.r * lerp(1.0 - {ao_str:.2f}, 1.0, saturate(VC.r)), 0.20, 1.0);
OutRough = clamp(ORM.g, 0.24, 0.94);
OutMetal = saturate(ORM.b);
OutAO    = ao;
return BC * lerp(0.55, 1.0, ao);
''')
        f1 = u.CustomMaterialOutputType.CMOT_FLOAT1
        wire_custom_io(c, ["BC", "ORM", "VC"], [("OutRough", f1), ("OutMetal", f1), ("OutAO", f1)])
        must_wire(s_bc, "RGB", c, "BC"); must_wire(s_orm, "RGB", c, "ORM"); must_wire(e_vc, "", c, "VC")
        must_wire_prop(c, "",         u.MaterialProperty.MP_BASE_COLOR)
        must_wire_prop(s_n, "RGB",    u.MaterialProperty.MP_NORMAL)
        must_wire_prop(c, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
        must_wire_prop(c, "OutMetal", u.MaterialProperty.MP_METALLIC)
        must_wire_prop(c, "OutAO",    u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        ed.recompile_material(mat); mat.modify(); lib.save_loaded_asset(mat, False)
        return mat

    m_pages = make_textured_tome_mat("M_HM_HP_CryptTome_Pages", t_pg_bc, t_pg_n, t_pg_orm, ao_str=0.68)
    m_cover = make_textured_tome_mat("M_HM_HP_CryptTome_Cover", t_cv_bc, t_cv_n, t_cv_orm, ao_str=0.62)

    # Antique Tarnished Brass / Bronze Hardware (corners & unlatched clasps)
    f1 = u.CustomMaterialOutputType.CMOT_FLOAT1
    m_metal = create_or_reset_material("M_HM_HP_CryptTome_Metal")
    e_vc_m  = ed.create_material_expression(m_metal, u.MaterialExpressionVertexColor, -520, -40)
    c_m = ed.create_material_expression(m_metal, u.MaterialExpressionCustom, -260, -40)
    c_m.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_m.set_editor_property("code", r'''
float ao = lerp(0.32, 1.0, saturate(VC.r));
OutRough = lerp(0.58, 0.36, ao);
OutMetal = 0.88;
OutAO    = ao;
return float3(0.24, 0.16, 0.075) * lerp(0.45, 1.08, ao);
''')
    wire_custom_io(c_m, ["VC"], [("OutRough", f1), ("OutMetal", f1), ("OutAO", f1)])
    must_wire(e_vc_m, "", c_m, "VC")
    must_wire_prop(c_m, "",         u.MaterialProperty.MP_BASE_COLOR)
    must_wire_prop(c_m, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    must_wire_prop(c_m, "OutMetal", u.MaterialProperty.MP_METALLIC)
    must_wire_prop(c_m, "OutAO",    u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.recompile_material(m_metal); m_metal.modify(); lib.save_loaded_asset(m_metal, False)

    # Dark Oxblood-Crimson Silk Bookmark Ribbon
    m_rib = create_or_reset_material("M_HM_HP_CryptTome_Ribbon")
    set_prop_safe(m_rib, "two_sided", True)
    e_vc_r = ed.create_material_expression(m_rib, u.MaterialExpressionVertexColor, -520, -40)
    c_r = ed.create_material_expression(m_rib, u.MaterialExpressionCustom, -260, -40)
    c_r.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_r.set_editor_property("code", r'''
float ao = lerp(0.36, 1.0, saturate(VC.r));
OutRough = 0.80;
OutAO    = ao;
return float3(0.095, 0.010, 0.014) * lerp(0.48, 1.05, ao);
''')
    wire_custom_io(c_r, ["VC"], [("OutRough", f1), ("OutAO", f1)])
    must_wire(e_vc_r, "", c_r, "VC")
    must_wire_prop(c_r, "",         u.MaterialProperty.MP_BASE_COLOR)
    must_wire_prop(c_r, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    must_wire_prop(c_r, "OutAO",    u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.recompile_material(m_rib); m_rib.modify(); lib.save_loaded_asset(m_rib, False)

    print("[HP-MAT] Built & compiled 4 CryptTome SM6 materials (Pages, Cover, Metal, Ribbon)")
    return {
        "M_HM_HP_CryptTome_Pages":  m_pages,
        "M_HM_HP_CryptTome_Cover":  m_cover,
        "M_HM_HP_CryptTome_Metal":  m_metal,
        "M_HM_HP_CryptTome_Ribbon": m_rib,
    }


def box_mm(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> dict:
    return {"center": ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), "size": (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))}


def apply_kbox_collisions(sm: u.StaticMesh, colliders: list[dict]) -> int:
    sm.modify()
    mesh_sub.remove_collisions(sm)
    if not colliders:
        body = sm.get_editor_property("body_setup")
        if body:
            set_prop_safe(body, "collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
            sm.set_editor_property("body_setup", body)
        return 0

    body = sm.get_editor_property("body_setup")
    if body is None:
        mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
        body = sm.get_editor_property("body_setup")
        mesh_sub.remove_collisions(sm)

    agg = body.get_editor_property("agg_geom")
    boxes = []
    for col in colliders:
        box = u.KBoxElem()
        c, s = col["center"], col["size"]
        box.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
        box.set_editor_property("x", float(s[0]))
        box.set_editor_property("y", float(s[1]))
        box.set_editor_property("z", float(s[2]))
        pitch, yaw, roll = float(col.get("pitch", 0.0)), float(col.get("yaw", 0.0)), float(col.get("roll", 0.0))
        if abs(pitch) > 0.01 or abs(yaw) > 0.01 or abs(roll) > 0.01:
            box.set_editor_property("rotation", u.Rotator(pitch=pitch, yaw=yaw, roll=roll))
        boxes.append(box)
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm.set_editor_property("body_setup", body)

    cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
    u.GeometryScript_Collision.set_simple_collision_of_static_mesh(cooked, sm, u.GeometryScriptSetSimpleCollisionOptions())
    actual = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))
    if actual != len(colliders):
        raise RuntimeError(f"Collision cook mismatch on {sm.get_name()}: expected {len(colliders)}, got {actual}")
    return actual


def import_static_mesh(fbx_name: str, asset_name: str, mat_map: dict, enable_nanite: bool, fallback_pct: float, num_auto_lods: int, colliders: list[dict]) -> dict:
    lib.make_directory(PKG_MESH)
    src = MESH_SRC / fbx_name
    if not src.exists():
        raise FileNotFoundError(str(src))

    opts = u.FbxImportUI()
    opts.import_mesh = True; opts.import_textures = False; opts.import_materials = False; opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sd = opts.static_mesh_import_data
    sd.combine_meshes = True; sd.auto_generate_collision = False; sd.one_convex_hull_per_ucx = True
    sd.generate_lightmap_u_vs = False; sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(src); task.destination_path = PKG_MESH; task.destination_name = asset_name
    task.replace_existing = True; task.automated = True; task.save = False; task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{PKG_MESH}/{asset_name}")
    bound_slots = []
    num_slots = len(sm.static_materials)
    for si in range(max(1, num_slots)):
        sname = str(sm.static_materials[si].material_slot_name) if si < num_slots else ""
        chosen = mat_map.get(sname)
        if chosen is None:
            low = sname.lower()
            if "sentinelportal" in low:    chosen = mat_map["M_HM_HP_SentinelPortal"]
            elif "sentineldoor" in low:    chosen = mat_map["M_HM_HP_SentinelDoor"]
            elif "cryptarchstone" in low:  chosen = mat_map["M_HM_HP_CryptArchStone"]
            elif "cryptfloor" in low:      chosen = mat_map["M_HM_HP_CryptFloorV32"]
            elif "horrificeyeball" in low: chosen = mat_map["M_HM_HP_HorrificEyeball"]
            elif "tendril" in low:         chosen = mat_map["M_HM_HP_EyeballTendril"]
            elif "hedgewoodycore" in low:  chosen = mat_map["M_HM_V7_HedgeWoodyCore"]
            elif "boxwoodmantle" in low:   chosen = mat_map["M_HM_V7_BoxwoodMantle"]
            elif "deadshrubtwigs" in low:  chosen = mat_map["M_HM_V7_DeadShrubTwigs"]
            else:                          chosen = mat_map["M_HM_HP_CryptWallV32"]
        sm.set_material(si, chosen)
        bound_slots.append({"slot": si, "name": sname, "mat": chosen.get_path_name()})

    simple_count = apply_kbox_collisions(sm, colliders)

    ns = sm.get_editor_property("nanite_settings")
    if enable_nanite:
        ns.set_editor_property("enabled", True)
        set_prop_safe(ns, "explicit_tangents", True)
        set_prop_safe(ns, "fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        set_prop_safe(ns, "fallback_percent_triangles", float(fallback_pct))
        sm.set_editor_property("nanite_settings", ns)
    else:
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
        if num_auto_lods >= 3:
            set_prop_safe(sm, "auto_compute_lod_screen_size", True)
            lod_opts = u.StaticMeshReductionOptions()
            lod_opts.auto_compute_lod_screen_size = True
            l0 = u.StaticMeshReductionSettings(); l0.percent_triangles = 1.00; l0.screen_size = 1.00
            l1 = u.StaticMeshReductionSettings(); l1.percent_triangles = 0.50; l1.screen_size = 0.42
            l2 = u.StaticMeshReductionSettings(); l2.percent_triangles = 0.22; l2.screen_size = 0.16
            lod_opts.reduction_settings = [l0, l1, l2]
            mesh_sub.set_lods(sm, lod_opts)

    sm.modify()
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parents[3]/'Fluids/HedgeWaterCloseout/mesh_policy.py'))['apply'](sm)
    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving StaticMesh package: {PKG_MESH}/{asset_name}")
    sm2 = must_load(f"{PKG_MESH}/{asset_name}")
    ns2 = sm2.get_editor_property("nanite_settings")
    num_lods = mesh_sub.get_lod_count(sm2)
    lod_tris = [int(sm2.get_num_triangles(li)) for li in range(num_lods)]
    info = {
        "asset": sm2.get_path_name(),
        "nanite_enabled": bool(ns2.get_editor_property("enabled")),
        "fallback_pct": round(float(ns2.get_editor_property("fallback_percent_triangles")), 3) if ns2.get_editor_property("enabled") else None,
        "num_lods": num_lods,
        "lod_tris": lod_tris,
        "simple_collisions": simple_count,
        "slots": bound_slots,
    }
    print(f"[HP-MESH-V2] {asset_name:30s} | Nanite={str(info['nanite_enabled']):5s} | LODs={num_lods} {lod_tris} | Col={simple_count}")
    return info


def main():
    import os
    import sys
    if os.environ.get("FPSGAME_QUEUE_BATCH"):
        build_dir = Path(__file__).resolve().parents[3] / "Build"
        if str(build_dir) not in sys.path:
            sys.path.insert(0, str(build_dir))
        import ue_python_queue
        ue_python_queue.require_ue_ticket(__file__, writes=True)
    meshes_only = ("--meshes-only" in sys.argv)
    pedestal_tome_only = ("--pedestal-tome-only" in sys.argv)
    portal_surround_only = ("--portal-surround-only" in sys.argv)
    arches_only = ("--arches-only" in sys.argv)
    descent_only = ("--descent-only" in sys.argv) or (os.environ.get("HP_IMPORT_MODE", "").strip().lower() == "descent-only")

    # Reuse approved HedgeMaze V8 carved stone & forged-iron materials + native V7 HedgeMaze foliage materials (0 extra VRAM!)
    v8_ped_mats = {
        "M_HM_V8_GothicStoneV32":   must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_GothicStoneV32"),
        "M_HM_V8_RuneTabletV32":    must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_RuneTabletV32"),
        "M_HM_V8_ForgedGothicIron": must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron"),
        "M_HM_V7_HedgeWoodyCore":   must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V7_HedgeWoodyCore"),
        "M_HM_V7_BoxwoodMantle":    must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V7_BoxwoodMantle"),
        "M_HM_V7_DeadShrubTwigs":   must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V7_DeadShrubTwigs"),
    }

    if arches_only:
        t_det_bc = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo")
        t_det_n  = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal")
        t_pud_m  = must_load("/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M")
        wall_pack = {}
        for cap in ("Weathered", "Cracked", "DampEroded"):
            wall_pack[f"{cap}_BC"]  = must_load(f"{PKG_TEX}/T_HM_HP_CryptWall_{cap}_BC")
            wall_pack[f"{cap}_N"]   = must_load(f"{PKG_TEX}/T_HM_HP_CryptWall_{cap}_N")
            wall_pack[f"{cap}_ORM"] = must_load(f"{PKG_TEX}/T_HM_HP_CryptWall_{cap}_ORM")
        m_arch = build_crypt_arch_stone_material(wall_pack, t_det_bc, t_det_n, t_pud_m)
        mat_map = {
            "M_HM_HP_SentinelPortal":   must_load(f"{PKG_MAT}/M_HM_HP_SentinelPortal"),
            "M_HM_HP_SentinelDoor":     must_load(f"{PKG_MAT}/M_HM_HP_SentinelDoor"),
            "M_HM_HP_CryptWallV32":     must_load(f"{PKG_MAT}/M_HM_HP_CryptWallV32"),
            "M_HM_HP_CryptArchStone":   m_arch,
            "M_HM_HP_CryptFloorV32":    must_load(f"{PKG_MAT}/M_HM_HP_CryptFloorV32"),
            "M_HM_HP_HorrificEyeball":  must_load(f"{PKG_MAT}/M_HM_HP_HorrificEyeball"),
            "M_HM_HP_EyeballTendril":   must_load(f"{PKG_MAT}/M_HM_HP_EyeballTendril"),
            "M_HM_HP_CryptTome_Pages":  must_load(f"{PKG_MAT}/M_HM_HP_CryptTome_Pages"),
            "M_HM_HP_CryptTome_Cover":  must_load(f"{PKG_MAT}/M_HM_HP_CryptTome_Cover"),
            "M_HM_HP_CryptTome_Metal":  must_load(f"{PKG_MAT}/M_HM_HP_CryptTome_Metal"),
            "M_HM_HP_CryptTome_Ribbon": must_load(f"{PKG_MAT}/M_HM_HP_CryptTome_Ribbon"),
            **v8_ped_mats,
        }
    elif meshes_only or portal_surround_only or descent_only:
        mat_map = {
            "M_HM_HP_SentinelPortal":   must_load(f"{PKG_MAT}/M_HM_HP_SentinelPortal"),
            "M_HM_HP_SentinelDoor":     must_load(f"{PKG_MAT}/M_HM_HP_SentinelDoor"),
            "M_HM_HP_CryptWallV32":     must_load(f"{PKG_MAT}/M_HM_HP_CryptWallV32"),
            "M_HM_HP_CryptArchStone":   must_load(f"{PKG_MAT}/M_HM_HP_CryptArchStone"),
            "M_HM_HP_CryptFloorV32":    must_load(f"{PKG_MAT}/M_HM_HP_CryptFloorV32"),
            "M_HM_HP_HorrificEyeball":  must_load(f"{PKG_MAT}/M_HM_HP_HorrificEyeball"),
            "M_HM_HP_EyeballTendril":   must_load(f"{PKG_MAT}/M_HM_HP_EyeballTendril"),
            "M_HM_HP_CryptTome_Pages":  must_load(f"{PKG_MAT}/M_HM_HP_CryptTome_Pages"),
            "M_HM_HP_CryptTome_Cover":  must_load(f"{PKG_MAT}/M_HM_HP_CryptTome_Cover"),
            "M_HM_HP_CryptTome_Metal":  must_load(f"{PKG_MAT}/M_HM_HP_CryptTome_Metal"),
            "M_HM_HP_CryptTome_Ribbon": must_load(f"{PKG_MAT}/M_HM_HP_CryptTome_Ribbon"),
            **v8_ped_mats,
        }
    elif pedestal_tome_only:
        # Import 6 new 2K streaming CryptTome textures + author 4 CryptTome SM6 materials + load existing crypt materials!
        t_pg_bc  = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Pages_BC.png",  "T_HM_HP_CryptTome_Pages_BC",  "bc",     2048)
        t_pg_n   = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Pages_N.png",   "T_HM_HP_CryptTome_Pages_N",   "normal", 2048)
        t_pg_orm = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Pages_ORM.png", "T_HM_HP_CryptTome_Pages_ORM", "orm",    2048)
        t_cv_bc  = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Cover_BC.png",  "T_HM_HP_CryptTome_Cover_BC",  "bc",     2048)
        t_cv_n   = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Cover_N.png",   "T_HM_HP_CryptTome_Cover_N",   "normal", 2048)
        t_cv_orm = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Cover_ORM.png", "T_HM_HP_CryptTome_Cover_ORM", "orm",    2048)
        tome_mats = build_crypt_tome_materials(t_pg_bc, t_pg_n, t_pg_orm, t_cv_bc, t_cv_n, t_cv_orm)
        mat_map = {
            "M_HM_HP_SentinelPortal":  must_load(f"{PKG_MAT}/M_HM_HP_SentinelPortal"),
            "M_HM_HP_SentinelDoor":    must_load(f"{PKG_MAT}/M_HM_HP_SentinelDoor"),
            "M_HM_HP_CryptWallV32":    must_load(f"{PKG_MAT}/M_HM_HP_CryptWallV32"),
            "M_HM_HP_CryptFloorV32":   must_load(f"{PKG_MAT}/M_HM_HP_CryptFloorV32"),
            "M_HM_HP_HorrificEyeball": must_load(f"{PKG_MAT}/M_HM_HP_HorrificEyeball"),
            "M_HM_HP_EyeballTendril":  must_load(f"{PKG_MAT}/M_HM_HP_EyeballTendril"),
            **tome_mats,
            **v8_ped_mats,
        }
    else:
        t_det_bc = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo")
        t_det_n  = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal")
        t_pud_m  = must_load("/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M")

        # 1) Import 39 SM6 streaming textures (33 crypt + 6 CryptTome)
        t_portal_bc  = import_tex(SENT_TEX / "T_HM_HP_SentinelPortal_BC.png",  "T_HM_HP_SentinelPortal_BC",  "bc",     2048)
        t_portal_n   = import_tex(SENT_TEX / "T_HM_HP_SentinelPortal_N.png",   "T_HM_HP_SentinelPortal_N",   "normal", 2048)
        t_portal_orm = import_tex(SENT_TEX / "T_HM_HP_SentinelPortal_ORM.png", "T_HM_HP_SentinelPortal_ORM", "orm",    2048)

        t_door_bc    = import_tex(DOOR_TEX / "T_HM_HP_SentinelDoor_BC.png",    "T_HM_HP_SentinelDoor_BC",    "bc",     2048)
        t_door_n     = import_tex(DOOR_TEX / "T_HM_HP_SentinelDoor_N.png",     "T_HM_HP_SentinelDoor_N",     "normal", 2048)
        t_door_orm   = import_tex(DOOR_TEX / "T_HM_HP_SentinelDoor_ORM.png",   "T_HM_HP_SentinelDoor_ORM",   "orm",    2048)

        t_eye_bc     = import_tex(EYE_TEX, "T_HM_HP_HorrificEyeball_BC", "bc", 512)
        t_pg_bc      = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Pages_BC.png",  "T_HM_HP_CryptTome_Pages_BC",  "bc",     2048)
        t_pg_n       = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Pages_N.png",   "T_HM_HP_CryptTome_Pages_N",   "normal", 2048)
        t_pg_orm     = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Pages_ORM.png", "T_HM_HP_CryptTome_Pages_ORM", "orm",    2048)
        t_cv_bc      = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Cover_BC.png",  "T_HM_HP_CryptTome_Cover_BC",  "bc",     2048)
        t_cv_n       = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Cover_N.png",   "T_HM_HP_CryptTome_Cover_N",   "normal", 2048)
        t_cv_orm     = import_tex(TOME_TEX / "T_HM_HP_CryptTome_Cover_ORM.png", "T_HM_HP_CryptTome_Cover_ORM", "orm",    2048)

        wall_caps = ["Weathered", "Cracked", "MissingBricks", "DampEroded"]
        wall_pack = {"height4": import_tex(WALL_TEX / "T_HM_HP_CryptWall_Height4_RGBA.png", "T_HM_HP_CryptWall_Height4_RGBA", "height4", 2048)}
        for cap in wall_caps:
            wall_pack[f"{cap}_BC"]  = import_tex(WALL_TEX / f"T_HM_HP_CryptWall_{cap}_BC.png",  f"T_HM_HP_CryptWall_{cap}_BC",  "bc",     1024)
            wall_pack[f"{cap}_N"]   = import_tex(WALL_TEX / f"T_HM_HP_CryptWall_{cap}_N.png",   f"T_HM_HP_CryptWall_{cap}_N",   "normal", 1024)
            wall_pack[f"{cap}_ORM"] = import_tex(WALL_TEX / f"T_HM_HP_CryptWall_{cap}_ORM.png", f"T_HM_HP_CryptWall_{cap}_ORM", "orm",    1024)

        floor_caps = ["Clean", "Chipped", "DampSeam", "Gravel"]
        floor_pack = {"height4": import_tex(FLOOR_TEX / "T_HM_HP_CryptFloor_Height4_RGBA.png", "T_HM_HP_CryptFloor_Height4_RGBA", "height4", 2048)}
        for cap in floor_caps:
            floor_pack[f"{cap}_BC"]  = import_tex(FLOOR_TEX / f"T_HM_HP_CryptFloor_{cap}_BC.png",  f"T_HM_HP_CryptFloor_{cap}_BC",  "bc",     1024)
            floor_pack[f"{cap}_N"]   = import_tex(FLOOR_TEX / f"T_HM_HP_CryptFloor_{cap}_N.png",   f"T_HM_HP_CryptFloor_{cap}_N",   "normal", 1024)
            floor_pack[f"{cap}_ORM"] = import_tex(FLOOR_TEX / f"T_HM_HP_CryptFloor_{cap}_ORM.png", f"T_HM_HP_CryptFloor_{cap}_ORM", "orm",    1024)

        # 2) Author 11 Zero-Error SM6 Materials
        m_portal   = build_sentinel_portal_material(t_portal_bc, t_portal_n, t_portal_orm)
        m_door     = build_sentinel_door_material(t_door_bc, t_door_n, t_door_orm, t_det_n)
        m_wall_v32 = build_v32_4variant_pom_material("M_HM_HP_CryptWallV32",  wall_pack,  wall_caps,  t_det_bc, t_det_n, t_pud_m, mode="wall")
        m_arch     = build_crypt_arch_stone_material(wall_pack, t_det_bc, t_det_n, t_pud_m)
        m_floor    = build_v32_4variant_pom_material("M_HM_HP_CryptFloorV32", floor_pack, floor_caps, t_det_bc, t_det_n, t_pud_m, mode="floor")
        m_eye, m_ten = build_eyeball_materials(t_eye_bc)
        tome_mats  = build_crypt_tome_materials(t_pg_bc, t_pg_n, t_pg_orm, t_cv_bc, t_cv_n, t_cv_orm)

        mat_map = {
            "M_HM_HP_SentinelPortal":  m_portal,
            "M_HM_HP_SentinelDoor":    m_door,
            "M_HM_HP_CryptWallV32":    m_wall_v32,
            "M_HM_HP_CryptArchStone":  m_arch,
            "M_HM_HP_CryptFloorV32":   m_floor,
            "M_HM_HP_HorrificEyeball": m_eye,
            "M_HM_HP_EyeballTendril":  m_ten,
            **tome_mats,
            **v8_ped_mats,
        }

    # 3) Import all 12 V3 StaticMeshes (7 upgraded Step 1 + 5 new Step 2 Boss Arena & Treasure Vault!)
    stair_pitch_deg = -27.75854
    boss_pier_boxes = []
    for px in (4460, 5300, 6140, 6980):
        for py in (-1320, +1320):
            boss_pier_boxes.append(box_mm(px - 102, py - 102, -365, px + 102, py + 102, 560))

    mesh_colliders = {
        "SM_HM_HP_SentinelPortalFrame": [
            box_mm(-35, -325, -20, 185, -130, 426),
            box_mm(-35, +130, -20, 185, +325, 426),
            box_mm(-35, -130, 330, 185, +130, 426),
            box_mm(-36, -175, -22, 185, +175, +1.5),
        ],
        "SM_HM_HP_HedgeSurroundWall": [
            # Clean 3-box wall collision leaving the 268x334 cm Stone Sentinel doorway 100% open & passable!
            box_mm(12, -320, -20, 148, -134, 642),
            box_mm(12, +134, -20, 148, +320, 642),
            box_mm(12, -136, 334, 148, +136, 642),
        ],
        "SM_HM_HP_SentinelDoor_L": [box_mm(-12, 0, 0, +12, +129, 330)],
        "SM_HM_HP_SentinelDoor_R": [box_mm(-12, -129, 0, +12, 0, 330)],
        "SM_HM_HP_SocketedEyeball": [],
        "SM_HM_HP_DescentCorridor": [
            box_mm(145, -190, -45, 242, +190, 0),
            {"center": (570.36, 0.0, -202.12), "size": (776.0, 380.0, 50.0), "pitch": stair_pitch_deg},
            box_mm(920, -190, -415, 1115, +190, -360),
            box_mm(145, -228, -415, 1115, -156, 465),
            box_mm(145, +156, -415, 1115, +228, 465),
            box_mm(145, -190, 415, 250, +190, 475),
            {"center": (593.64, 0.0, 262.12), "size": (795.0, 380.0, 50.0), "pitch": stair_pitch_deg},
            box_mm(918, -190, 55, 1115, +190, 115),
        ],
        "SM_HM_HP_Room01_Shell": [
            box_mm(1030, -672, -420, 2610, -586, 275),
            box_mm(1030, +586, -420, 2610, +672, 275),
            box_mm(1030, -672, -420, 1114, -170, 275),
            box_mm(1030, +170, -420, 1114, +672, 275),
            box_mm(1030, -175,   45, 1114, +175, 275),
            # Opened East Archway into Corridor 2 (Y in [-220..+220], Z <= +105 clear!)
            box_mm(2520, -672, -420, 2610, -220, 275),
            box_mm(2520, +220, -420, 2610, +672, 275),
            box_mm(2520, -225,  105, 2610, +225, 275),
            box_mm(1030, -672,  165, 2610, +672, 275),
        ],
        "SM_HM_HP_Room01_Pedestal": [
            # Walkable 2-tier octagonal dais steps (+14/+12 cm) + solid chest-high carved Gothic altar shaft & mensa!
            box_mm(-155, -155,  -4, +155, +155,  +14),
            box_mm(-112, -112, +14, +112, +112,  +26),
            box_mm( -56,  -56, +26,  +56,  +56, +122),
        ],
        "SM_HM_HP_CryptTome_Open": [],
        "SM_HM_HP_Room01_FloorV32": [
            box_mm(1090, -610, -410, 2550, +610, -360),
            box_mm( 920, -180, -410, 1110, +180, -360),
        ],
        "SM_HM_HP_Corridor02": [
            box_mm(2535, -240, -410, 3745, +240, -360),
            box_mm(2535, -288, -410, 3500, -214,  180),
            box_mm(2535, +214, -410, 3500, +288,  180),
            box_mm(3500, -288, -410, 3745, -186,  180),
            box_mm(3500, +186, -410, 3745, +288,  180),
            box_mm(2535, -240,  100, 3500, +240,  180),
            box_mm(3500, -240,   14, 3745, +240,  180),
        ],
        "SM_HM_HP_BossArena_Shell": [
            box_mm(3660, -2005, -425, 7905, -1910, 685),
            box_mm(3660, +1910, -425, 7905, +2005, 685),
            box_mm(3660, -2005, -425, 3750,  -186, 685),
            box_mm(3660,  +186, -425, 3750, +2005, 685),
            box_mm(3660,  -200,   14, 3750,  +200, 685),
            box_mm(7810, -2005, -425, 7905,  -186, 685),
            box_mm(7810,  +186, -425, 7905, +2005, 685),
            box_mm(7810,  -200,   14, 7905,  +200, 685),
            box_mm(3660, -2005,  595, 7905, +2005, 685),
        ] + boss_pier_boxes,
        "SM_HM_HP_BossArena_FloorV32": [
            box_mm(3730, -1930, -420, 7830, +1930, -360),
        ],
        "SM_HM_HP_TreasureVault_Shell": [
            box_mm(7815,  -315, -420,  8305, -186, 395),
            box_mm(7815,  +186, -420,  8305, +315, 395),
            box_mm(7815,  -240,   14,  8305, +240, 395),
            box_mm(8220,  -798, -425, 10058, -714, 395),
            box_mm(8220,  +714, -425, 10058, +798, 395),
            box_mm(9974,  -798, -425, 10058, +798, 395),
            box_mm(8220,  -798, -425,  8308, -186, 395),
            box_mm(8220,  +186, -425,  8308, +798, 395),
            box_mm(8220,  -200,   14,  8308, +200, 395),
            box_mm(8220,  -798,  310, 10058, +798, 395),
            # Stepped Treasure Dais (+18/+18 cm walkable steps) + Boss Chest Plinth
            box_mm(9080,  -465, -365,  9980, +465, -342),
            box_mm(9140,  -420, -342,  9980, +420, -324),
            box_mm(9385,  -155, -324,  9615, +155, -280),
        ],
        "SM_HM_HP_TreasureVault_FloorV32": [
            box_mm(7810, -200, -420,  8310, +200, -360),
            box_mm(8290, -730, -420,  9990, +730, -360),
        ],
    }

    mesh_specs = [
        ("SM_HM_HP_SentinelPortalFrame.fbx",     "SM_HM_HP_SentinelPortalFrame",     True,  0.35, 1),
        ("SM_HM_HP_HedgeSurroundWall.fbx",       "SM_HM_HP_HedgeSurroundWall",       True,  0.08, 1),
        ("SM_HM_HP_SentinelDoor_L.fbx",          "SM_HM_HP_SentinelDoor_L",          False, 1.00, 3),
        ("SM_HM_HP_SentinelDoor_R.fbx",          "SM_HM_HP_SentinelDoor_R",          False, 1.00, 3),
        ("SM_HM_HP_SocketedEyeball.fbx",         "SM_HM_HP_SocketedEyeball",         False, 1.00, 3),
        ("SM_HM_HP_DescentCorridor.fbx",         "SM_HM_HP_DescentCorridor",         True,  0.40, 1),
        ("SM_HM_HP_Room01_Shell.fbx",            "SM_HM_HP_Room01_Shell",            True,  0.45, 1),
        ("SM_HM_HP_Room01_Pedestal.fbx",         "SM_HM_HP_Room01_Pedestal",         False, 1.00, 3),
        ("SM_HM_HP_CryptTome_Open.fbx",          "SM_HM_HP_CryptTome_Open",          False, 1.00, 3),
        ("SM_HM_HP_Room01_FloorV32.fbx",         "SM_HM_HP_Room01_FloorV32",         False, 1.00, 1),
        ("SM_HM_HP_Corridor02.fbx",              "SM_HM_HP_Corridor02",              True,  0.45, 1),
        ("SM_HM_HP_BossArena_Shell.fbx",         "SM_HM_HP_BossArena_Shell",         True,  0.45, 1),
        ("SM_HM_HP_BossArena_FloorV32.fbx",      "SM_HM_HP_BossArena_FloorV32",      False, 1.00, 1),
        ("SM_HM_HP_TreasureVault_Shell.fbx",     "SM_HM_HP_TreasureVault_Shell",     True,  0.45, 1),
        ("SM_HM_HP_TreasureVault_FloorV32.fbx",  "SM_HM_HP_TreasureVault_FloorV32",  False, 1.00, 1),
    ]
    out_json = RECEIPT_DIR / "ue5_hidden_passage_import_receipt.json"
    mesh_receipts = {}
    if (pedestal_tome_only or portal_surround_only or arches_only or descent_only) and out_json.exists():
        prev = json.loads(out_json.read_text(encoding="utf-8"))
        mesh_receipts = prev.get("meshes", {})
        if descent_only:
            target_set = {"SM_HM_HP_DescentCorridor"}
        elif arches_only:
            target_set = {"SM_HM_HP_Room01_Shell", "SM_HM_HP_Corridor02", "SM_HM_HP_BossArena_Shell", "SM_HM_HP_TreasureVault_Shell"}
        elif portal_surround_only:
            target_set = {"SM_HM_HP_SentinelPortalFrame", "SM_HM_HP_HedgeSurroundWall", "SM_HM_HP_SentinelDoor_L", "SM_HM_HP_SentinelDoor_R"}
        else:
            target_set = {"SM_HM_HP_Room01_Shell", "SM_HM_HP_Room01_Pedestal", "SM_HM_HP_CryptTome_Open"}
        for fbx_nm, asset_nm, b_nanite, fb_pct, n_lods in mesh_specs:
            if asset_nm in target_set:
                mesh_receipts[asset_nm] = import_static_mesh(fbx_nm, asset_nm, mat_map, b_nanite, fb_pct, n_lods, mesh_colliders[asset_nm])
    elif descent_only:
        for fbx_nm, asset_nm, b_nanite, fb_pct, n_lods in mesh_specs:
            if asset_nm == "SM_HM_HP_DescentCorridor":
                mesh_receipts[asset_nm] = import_static_mesh(fbx_nm, asset_nm, mat_map, b_nanite, fb_pct, n_lods, mesh_colliders[asset_nm])
    elif arches_only:
        target_set = {"SM_HM_HP_Room01_Shell", "SM_HM_HP_Corridor02", "SM_HM_HP_BossArena_Shell", "SM_HM_HP_TreasureVault_Shell"}
        for fbx_nm, asset_nm, b_nanite, fb_pct, n_lods in mesh_specs:
            if asset_nm in target_set:
                mesh_receipts[asset_nm] = import_static_mesh(fbx_nm, asset_nm, mat_map, b_nanite, fb_pct, n_lods, mesh_colliders[asset_nm])
    else:
        for fbx_nm, asset_nm, b_nanite, fb_pct, n_lods in mesh_specs:
            mesh_receipts[asset_nm] = import_static_mesh(fbx_nm, asset_nm, mat_map, b_nanite, fb_pct, n_lods, mesh_colliders[asset_nm])

    # Strict post-import audit on fixed doors, 3-slot vestibule portal & V6 solid voussoir vault arches
    sm_dl = must_load(f"{PKG_MESH}/SM_HM_HP_SentinelDoor_L")
    sm_dr = must_load(f"{PKG_MESH}/SM_HM_HP_SentinelDoor_R")
    sm_pf = must_load(f"{PKG_MESH}/SM_HM_HP_SentinelPortalFrame")
    dl_oy = float(sm_dl.get_bounds().origin.y)
    dr_oy = float(sm_dr.get_bounds().origin.y)
    pf_slots = [str(m.material_slot_name) for m in sm_pf.static_materials]
    arch_audit = {}
    for arch_nm in ("SM_HM_HP_Room01_Shell", "SM_HM_HP_Corridor02", "SM_HM_HP_BossArena_Shell", "SM_HM_HP_TreasureVault_Shell"):
        sm_a = must_load(f"{PKG_MESH}/{arch_nm}")
        a_mats = [m.material_interface.get_name() if m.material_interface else "NONE" for m in sm_a.static_materials]
        arch_audit[arch_nm] = a_mats
        if "M_HM_HP_CryptArchStone" not in a_mats:
            raise RuntimeError(f"V6 Arch material audit FAILED on {arch_nm}: mats={a_mats}")
    print(f"[HP-AUDIT-V6] Door_L origin.y={dl_oy:+.1f}, Door_R origin.y={dr_oy:+.1f}, PortalFrame slots={pf_slots}, ArchMats={arch_audit}", flush=True)
    if not (dl_oy > 50.0 and dr_oy < -50.0):
        raise RuntimeError(f"Sentinel Door leaf Y-axis flip audit FAILED! Door_L={dl_oy}, Door_R={dr_oy}")
    if len(pf_slots) < 3:
        raise RuntimeError(f"SentinelPortalFrame material slot audit FAILED! slots={pf_slots}")

    receipt = {
        "version": "V6_SolidVoussoirVaultArches_CryptArchStone",
        "package_root": PKG_ROOT,
        "textures_imported": 39,
        "materials_built": [k for k in mat_map.keys() if k.startswith("M_HM_HP_")],
        "materials_reused_approved": [k for k in mat_map.keys() if not k.startswith("M_HM_HP_")],
        "meshes": mesh_receipts,
        "audit": {"door_l_origin_y": round(dl_oy, 2), "door_r_origin_y": round(dr_oy, 2), "portal_slots": pf_slots, "arch_mats": arch_audit},
        "status": "PASS",
    }
    out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[HP-UE5-IMPORT-V6-DONE] Saved {len(mesh_receipts)} meshes -> {out_json}")


if __name__ == "__main__":
    main()
