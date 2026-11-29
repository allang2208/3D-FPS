"""Import EastBridge-R1 Blender 5.1 FBX meshes and author zero-VRAM weathered wood-floor & masonry bridge shaders.

Reuses the project's resident wooden plank floor material (`M_VillageR2_Oak`) and resident rotten/dented wood
weathering maps (`T_RottenWoodSurface_00A_*`, `T_WoodSurface_Dents_Mask_00A` -> +0.00 MB extra Texture Pool!)
to create weathered, eroded, wheel-worn, water-stained bridge surfaces:
  - /Game/ForestPathStudy/VillageRegion/RiverBridge/Materials/M_BridgeWeatheredWood  -> MI_BridgeDeckFloor
  - /Game/ForestPathStudy/VillageRegion/RiverBridge/Materials/M_BridgeHeavyTimber    -> MI_BridgeHeavyTimber
  - /Game/ForestPathStudy/VillageRegion/RiverBridge/Materials/M_BridgeMasonry        -> MI_BridgeMasonry
  - /Game/ForestPathStudy/VillageRegion/RiverBridge/Materials/M_BridgeCapstone       -> MI_BridgeCapstone
  - Reuses resident M_CarpenterIron & M_StableWeatheredRope directly.
"""
import json
from pathlib import Path

import unreal as u

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

BRIDGE_BASE = "/Game/ForestPathStudy/VillageRegion/RiverBridge"
BRIDGE_MESHES = f"{BRIDGE_BASE}/Meshes"
BRIDGE_MATS = f"{BRIDGE_BASE}/Materials"

# Resident materials (+0.00 MB extra Texture VRAM!)
RESIDENT_SRC = {
    "WoodFloor":   "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak",
    "HeavyTimber": "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber",
    "Masonry":     "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting",
    "Capstone":    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_HearthStone",
    "Iron":        "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron",
    "Rope":        "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableWeatheredRope",
}

ROTTEN_WOOD_BC = "/Game/UnrealNormandy/Textures/T_RottenWoodSurface_00A_BaseColor"
ROTTEN_WOOD_N  = "/Game/UnrealNormandy/Textures/T_RottenWoodSurface_00A_Normal"
ROTTEN_WOOD_RM = "/Game/UnrealNormandy/Textures/T_RottenWoodSurface_00A_RHAOM"
DENTS_MASK_TEX = "/Game/UnrealNormandy/Textures/T_WoodSurface_Dents_Mask_00A"
WEATHER_MPC    = "/Game/Weather/Materials/MPC_FPS_Weather"

# Weathering & erosion presets tuned per bridge structural role
BRIDGE_MAT_PRESETS = {
    "WoodFloor": {
        "master": "M_BridgeWeatheredWood",
        "mi": "MI_BridgeDeckFloor",
        "params": dict(
            RotErosionAmount=0.58,   # Rich weathered wood rot & fiber erosion over reused M_VillageR2_Oak floor!
            DentWearAmount=0.52,     # Surface dents, nail scars & cart-hoof gouges
            BleachAmount=0.34,       # Sun/rain silver-brown outdoor wood aging
            WheelWearAmount=0.52,    # Twin iron-rimmed wagon wheel-runner pale wood polish (VCol.b)
            MossAmount=0.30,         # Damp greenish moss tucked into plank seams & near curbs
            MudAmount=0.46,          # Earthy gravel road mud tracked onto bridgehead planks (VCol.g)
            WaterlineAmount=0.25,    # Damp darkening near creek level
            MacroVar=0.28,           # Strong plank-to-plank & across-span tonal breakup
            DarkenMul=0.80,          # Rich aged Normandy weathered oak value (never bright interior floor!)
            WaterZCm=-655.0,
        ),
    },
    "HeavyTimber": {
        "master": "M_BridgeHeavyTimber",
        "mi": "MI_BridgeHeavyTimber",
        "params": dict(
            RotErosionAmount=0.66,   # Deeper structural timber checking, rot & river-spray weathering
            DentWearAmount=0.45,
            BleachAmount=0.26,
            WheelWearAmount=0.32,    # Hand-rubbed handrail & truss arris highlights
            MossAmount=0.52,         # Lush damp moss on river piles, knee braces & lower curb logs
            MudAmount=0.38,
            WaterlineAmount=0.85,    # Strong dark wet-rot capillary ring on oak pier piles above WaterZ!
            MacroVar=0.26,
            DarkenMul=0.86,
            WaterZCm=-655.0,
        ),
    },
    "Masonry": {
        "master": "M_BridgeMasonry",
        "mi": "MI_BridgeMasonry",
        "params": dict(
            RotErosionAmount=0.22,   # Subtle weathered stone pitting/pockmarks
            DentWearAmount=0.18,
            BleachAmount=0.12,
            WheelWearAmount=0.16,
            MossAmount=0.68,         # Rich river-bank moss & lichen on cutwaters & wing walls
            MudAmount=0.36,
            WaterlineAmount=0.95,    # Deep dark capillary river waterline & algae band on stone cutwaters!
            MacroVar=0.24,
            DarkenMul=0.92,
            WaterZCm=-655.0,
        ),
    },
    "Capstone": {
        "master": "M_BridgeCapstone",
        "mi": "MI_BridgeCapstone",
        "params": dict(
            RotErosionAmount=0.18,
            DentWearAmount=0.22,
            BleachAmount=0.10,
            WheelWearAmount=0.26,
            MossAmount=0.44,
            MudAmount=0.42,          # Road dust & mud across approach threshold stone aprons
            WaterlineAmount=0.75,
            MacroVar=0.22,
            DarkenMul=0.94,
            WaterZCm=-655.0,
        ),
    },
}

BRIDGE_WEATHERING_HLSL = r'''
struct FBrNoise
{
    float Hash2(float2 p)
    {
        float3 v = frac(p.xyx * float3(.1031, .1030, .0973));
        v += dot(v, v.yxz + 33.33);
        return frac((v.x + v.y) * v.z);
    }
    float Noise2(float2 p)
    {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(Hash2(i), Hash2(i + float2(1.0, 0.0)), f.x),
                    lerp(Hash2(i + float2(0.0, 1.0)), Hash2(i + 1.0), f.x), f.y);
    }
    float Fbm2(float2 p)
    {
        float a = 0.54 * Noise2(p);
        a += 0.28 * Noise2(p * 2.09 + float2(13.7, -8.3));
        a += 0.18 * Noise2(p * 4.21 - float2(6.1, 15.9));
        return a;
    }
};

FBrNoise bn;
float3 wp = P * 0.01;
float3 nrmWS = normalize(N + float3(0.0, 0.0, 1e-4));

// Multi-scale organic breakup so no plank or stone course ever repeats uniformly across the 18.6m span
float macroA = bn.Fbm2(wp.xy * 0.26 + wp.z * 0.19);
float macroB = bn.Fbm2(float2(wp.x * 0.85 - wp.y * 0.62, wp.z * 0.72 + wp.x * 0.31));
float fineN  = bn.Fbm2(wp.xy * 2.40 + wp.z * 1.15);

// World-projected erosion UV (blends seamlessly over top deck & vertical sides)
float2 erUV = (abs(nrmWS.z) > 0.55) ? (wp.xy * 0.62 + float2(macroA * 0.18, macroB * 0.14))
                                    : (float2(wp.x + wp.y, wp.z) * 0.58 + float2(macroB * 0.15, macroA * 0.12));
float2 dtUV = erUV * 1.45 + float2(0.37, 0.71);

float3 rotBC  = Texture2DSample(RotBC, RotBCSampler, erUV).rgb;
float3 rotNrm = UnpackNormalMap(Texture2DSample(RotN, RotNSampler, erUV));
float3 rotRM  = Texture2DSample(RotRM, RotRMSampler, erUV).rgb; // R=Roughness, G=Height/AO, B=Mask
float dentM   = Texture2DSample(DentMask, DentMaskSampler, dtUV).r;

// Vertex colors baked by build_river_bridge_r1.py:
//   R = crevice/plank-seam/underdeck grime & rot
//   G = waterline dampness & bridgehead approach mud
//   B = twin wagon wheel-track abrasion & hand-rubbed handrail polish
float vCav  = saturate(VCol.r);
float vDamp = saturate(VCol.g);
float vWear = saturate(VCol.b);
float upFace = smoothstep(0.35, 0.88, nrmWS.z);

// 1) Aged outdoor wood / stone base color + silver-grey sun/rain bleaching
float3 col = BaseCol * DarkenMul;
float luma0 = dot(col, float3(0.30, 0.59, 0.11));
float bleachMask = saturate((upFace * 0.65 + (1.0 - vCav) * 0.45) * (0.55 + 0.65 * macroA) * BleachAmount);
float3 silverGrey = float3(luma0 * 0.96, luma0 * 0.94, luma0 * 0.88);
col = lerp(col, silverGrey, bleachMask * 0.75);
col *= lerp(1.0 - MacroVar * 0.50, 1.0 + MacroVar * 0.45, macroA);

// 2) Weathered wood rot, fiber erosion & surface dent pitting (reusing resident T_RottenWoodSurface_00A + Dents!)
float rotNoise = smoothstep(0.26, 0.78, macroB * 0.65 + fineN * 0.35);
float rotMask = saturate((vCav * 0.72 + rotNoise * 0.58 + (1.0 - rotRM.g) * 0.30) * RotErosionAmount);
float dentPit = smoothstep(0.32, 0.82, dentM * (0.60 + 0.55 * fineN)) * saturate(DentWearAmount);
col = lerp(col, rotBC * lerp(0.55, 0.95, macroA), rotMask * 0.68);
col *= lerp(1.0, 0.68, dentPit * 0.65);

// 3) Wagon iron-tire abrasion & hand-rubbed worn timber highlights (VCol.b)
float wearMask = saturate(vWear * (0.62 + 0.50 * macroB) * WheelWearAmount);
float3 wornOak = col * 1.28 + float3(0.055, 0.044, 0.028);
col = lerp(col, wornOak, wearMask * 0.65);

// 4) Earthy Normandy road mud & grit tracked onto bridgehead aprons & outer plank edges (VCol.g)
float mudMask = saturate(vDamp * (0.45 + 0.65 * upFace) * (0.55 + 0.55 * macroB) * MudAmount);
float3 mudCol = float3(0.18, 0.14, 0.095) * lerp(0.84, 1.15, fineN);
col = lerp(col, mudCol, mudMask * 0.62);

// 5) River capillary waterline wet-rot & damp olive-green Normandy moss/algae creep!
float hWaterCm = P.z - WaterZCm;
float capRing = (1.0 - smoothstep(4.0, 108.0, hWaterCm)) * saturate(WaterlineAmount);
float algaeBand = (1.0 - smoothstep(8.0, 74.0, hWaterCm)) * smoothstep(-35.0, 12.0, hWaterCm) * saturate(WaterlineAmount);
float mossPatch = smoothstep(0.30, 0.76, bn.Fbm2(wp.xy * 1.15 + wp.z * 0.65 + float2(7.3, -5.2)));
float mossMask = saturate((vCav * 0.62 + algaeBand * 0.95 + upFace * 0.28) * mossPatch * MossAmount);
float3 mossCol = float3(0.09, 0.145, 0.055) * lerp(0.75, 1.22, macroB);
col = lerp(col, mossCol, mossMask * 0.80);

// Darken wet capillary waterline ring on river piers & submerged stonework
col *= lerp(1.0, 0.44, capRing * 0.85);

// Blend eroded normal map gently into base tangent normal
float3 outN = normalize(lerp(BaseNrm, rotNrm, saturate(rotMask * 0.58 + dentPit * 0.42)));

// Roughness & AO refinement + capillary river sheen + live RainWetness!
float rough = clamp(BaseRough + rotMask * 0.16 + dentPit * 0.10 + mossMask * 0.14 + mudMask * 0.10 - wearMask * 0.14, 0.24, 0.97);
rough = lerp(rough, 0.20, capRing * 0.78);
float ao = saturate(BaseAO * lerp(1.0, 0.44, vCav * 0.55 + rotMask * 0.45 + dentPit * 0.35 + capRing * 0.30));

float wet = saturate(RainWetness);
col *= lerp(1.0, 0.64, wet);
rough = lerp(rough, 0.24, wet * 0.84);

OutNormal = outN;
OutRough  = rough;
OutAO     = ao;
return col;
'''


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")


def _splice_bridge_weathering(key: str):
    cfg = BRIDGE_MAT_PRESETS[key]
    src_path = RESIDENT_SRC[key]
    master_name = cfg["master"]
    mi_name = cfg["mi"]
    master_path = f"{BRIDGE_MATS}/{master_name}"

    if lib.does_asset_exist(master_path):
        lib.delete_asset(master_path)
    if not lib.duplicate_asset(src_path, master_path):
        raise RuntimeError(f"Failed duplicating {src_path} -> {master_path}")
    mat = u.load_asset(master_path)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Expected u.Material at {master_path}")

    bc_node = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_BASE_COLOR)
    bc_pin  = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_BASE_COLOR) or ""
    nm_node = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_NORMAL)
    nm_pin  = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_NORMAL) or ""
    rg_node = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_ROUGHNESS)
    rg_pin  = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_ROUGHNESS) or ""
    ao_node = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ao_pin  = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_AMBIENT_OCCLUSION) or ""

    if bc_node is None:
        raise RuntimeError(f"Material {src_path} has no direct MP_BASE_COLOR input!")
    if nm_node is None:
        nm_node = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, 220, 120)
        nm_node.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 1.0))
        nm_pin = ""
    if rg_node is None:
        rg_node = ed.create_material_expression(mat, u.MaterialExpressionConstant, 220, 240)
        rg_node.set_editor_property("r", 0.78)
        rg_pin = ""
    if ao_node is None:
        ao_node = ed.create_material_expression(mat, u.MaterialExpressionConstant, 220, 320)
        ao_node.set_editor_property("r", 1.0)
        ao_pin = ""

    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, 560, 0)
    custom.set_editor_property("desc", "Bridge_ErosionWeathering_R1")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", BRIDGE_WEATHERING_HLSL)

    in_names = (
        "BaseCol", "BaseNrm", "BaseRough", "BaseAO",
        "P", "N", "VCol", "RainWetness",
        "RotBC", "RotN", "RotRM", "DentMask",
        "RotErosionAmount", "DentWearAmount", "BleachAmount", "WheelWearAmount",
        "MossAmount", "MudAmount", "WaterlineAmount", "MacroVar", "DarkenMul", "WaterZCm",
    )
    pins = []
    for pname in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", pname)
        pins.append(ci)
    custom.set_editor_property("inputs", pins)

    outs = []
    for oname, otype in (("OutNormal", "FLOAT3"), ("OutRough", "FLOAT1"), ("OutAO", "FLOAT1")):
        co = u.CustomOutput()
        co.set_editor_property("output_name", oname)
        co.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, "CMOT_" + otype))
        outs.append(co)
    custom.set_editor_property("additional_outputs", outs)

    def wire(a, apin, dst):
        if not ed.connect_material_expressions(a, apin, custom, dst):
            raise RuntimeError(f"{master_name}: failed connecting {apin} -> {dst}")

    wire(bc_node, bc_pin, "BaseCol")
    wire(nm_node, nm_pin, "BaseNrm")
    wire(rg_node, rg_pin, "BaseRough")
    wire(ao_node, ao_pin, "BaseAO")

    wp = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, 160, -320)
    wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    wire(wp, "", "P")

    vn = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, 160, -220)
    wire(vn, "", "N")

    vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, 160, -120)
    wire(vc, "", "VCol")

    rain = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, 160, -20)
    rain.set_editor_property("collection", u.load_asset(WEATHER_MPC))
    rain.set_editor_property("parameter_name", "WeatherWetness")
    wire(rain, "", "RainWetness")

    def _auto_sampler_type(tex):
        cs = tex.get_editor_property("compression_settings")
        srgb = bool(tex.get_editor_property("srgb"))
        if cs == u.TextureCompressionSettings.TC_NORMALMAP:
            return u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        if cs == u.TextureCompressionSettings.TC_MASKS:
            return u.MaterialSamplerType.SAMPLERTYPE_MASKS
        if cs == u.TextureCompressionSettings.TC_GRAYSCALE:
            return u.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE if srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
        if cs == u.TextureCompressionSettings.TC_ALPHA:
            return u.MaterialSamplerType.SAMPLERTYPE_ALPHA
        return u.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR

    tex_defs = (
        ("RotBC", ROTTEN_WOOD_BC),
        ("RotN", ROTTEN_WOOD_N),
        ("RotRM", ROTTEN_WOOD_RM),
        ("DentMask", DENTS_MASK_TEX),
    )
    for ti, (tpin, tpath) in enumerate(tex_defs):
        tex = u.load_asset(tpath)
        if not isinstance(tex, u.Texture2D):
            raise RuntimeError(f"Missing resident weathering texture: {tpath}")
        tn = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -140, 260 + ti * 130)
        tn.set_editor_property("texture", tex)
        tn.set_editor_property("sampler_type", _auto_sampler_type(tex))
        wire(tn, "", tpin)

    params = cfg["params"]
    for pi, (pname, pval) in enumerate(params.items()):
        sp = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, 160, 420 + pi * 64)
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(pval))
        wire(sp, "", pname)

    ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(custom, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(custom, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"{master_name} shader compile failed: {errs}")
    save(mat)

    mi_path = f"{BRIDGE_MATS}/{mi_name}"
    mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
        mi_name, BRIDGE_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    mi.set_editor_property("parent", mat)
    for pname, pval in params.items():
        ed.set_material_instance_scalar_parameter_value(mi, pname, float(pval))
    ed.update_material_instance(mi)
    save(mi)

    st = ed.get_statistics(mat)
    print(f"[BRIDGE-MAT] {master_name} -> {mi_name} | PS={st.get_editor_property('num_pixel_shader_instructions')} | samplers={st.get_editor_property('num_samplers')} (+0.00 MB VRAM)")
    return mi


def build_bridge_material_cache():
    lib.make_directory(BRIDGE_MATS)
    cache = {}
    for key in ("WoodFloor", "HeavyTimber", "Masonry", "Capstone"):
        cache[key] = _splice_bridge_weathering(key)
    for key in ("Iron", "Rope"):
        m = u.load_asset(RESIDENT_SRC[key])
        if not m:
            raise RuntimeError(f"Missing resident bridge material {key}: {RESIDENT_SRC[key]}")
        cache[key] = m
    return cache


def _import_single_fbx(entry: dict, mat_cache: dict, *, is_hero_bridge: bool):
    name = entry["name"]
    fbx_path = Path(entry["lods"][0]["file"])
    dest_asset = f"{BRIDGE_MESHES}/{name}"

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.import_uniform_scale = 1.0

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = BRIDGE_MESHES
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    mesh = u.load_asset(dest_asset)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Failed importing {name} from {fbx_path}")

    # Assign weathered wood-floor / heavy-timber / masonry / capstone / iron / rope material slots!
    slots = list(mesh.get_editor_property("static_materials"))
    assigned = []
    for idx, slot in enumerate(slots):
        sname = str(slot.get_editor_property("imported_material_slot_name") or slot.get_editor_property("material_slot_name"))
        base_key = sname.split(".")[0]
        mat = mat_cache.get(base_key) or mat_cache["HeavyTimber"]
        mesh.set_material(idx, mat)
        assigned.append(f"{base_key}->{mat.get_name()}")

    # Collision & Nanite configuration:
    # - Hero bridge SM_RiverBridge_Main: non-Nanite + CTF_USE_COMPLEX_AS_SIMPLE (exact cambered plank/apron/curb/railing walkability!) + 3 LODs
    # - Bridgehead props: Nanite ON + simple box collision
    mesh.modify()
    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = not is_hero_bridge
    mesh.set_editor_property("nanite_settings", ns)

    if is_hero_bridge:
        mesh_sub.remove_collisions(mesh)
        body = mesh.get_editor_property("body_setup")
        if body is None:
            mesh_sub.add_simple_collisions(mesh, u.ScriptingCollisionShapeType.BOX)
            body = mesh.get_editor_property("body_setup")
            mesh_sub.remove_collisions(mesh)
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        mesh.set_editor_property("body_setup", body)
        try:
            lod_opts = u.StaticMeshReductionOptions()
            r0 = u.StaticMeshReductionSettings(); r0.percent_triangles = 1.0;  r0.screen_size = 1.0
            r1 = u.StaticMeshReductionSettings(); r1.percent_triangles = 0.55; r1.screen_size = 0.25
            r2 = u.StaticMeshReductionSettings(); r2.percent_triangles = 0.26; r2.screen_size = 0.08
            lod_opts.reduction_settings = [r0, r1, r2]
            lod_opts.auto_compute_lod_screen_size = False
            mesh_sub.set_lods(mesh, lod_opts)
        except Exception as exc:
            print(f"[BRIDGE-LOD-WARN] {name}: {exc}")
    else:
        mesh_sub.remove_collisions(mesh)
        mesh_sub.add_simple_collisions(mesh, u.ScriptingCollisionShapeType.BOX)
        body = mesh.get_editor_property("body_setup")
        if body is not None:
            body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            mesh.set_editor_property("body_setup", body)

    save(mesh)

    bb = mesh.get_bounding_box()
    sz = bb.max - bb.min
    rep = {
        "name": name,
        "asset": mesh.get_path_name(),
        "size_cm": [round(float(sz.x), 1), round(float(sz.y), 1), round(float(sz.z), 1)],
        "min_cm": [round(float(bb.min.x), 1), round(float(bb.min.y), 1), round(float(bb.min.z), 1)],
        "max_cm": [round(float(bb.max.x), 1), round(float(bb.max.y), 1), round(float(bb.max.z), 1)],
        "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        "materials": assigned,
    }
    print(f"[BRIDGE-FBX] {name:28s} | size={rep['size_cm']} | nanite={rep['nanite']} | mats={assigned}")
    return rep


def import_bridge_collision_and_bind(src_root: Path):
    """Import smooth gap-free SM_RiverBridge_Collision and bind it as SM_RiverBridge_Main.complex_collision_mesh."""
    manifest_path = src_root / "BridgeFBX/bridge-fbx-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    col_entry = manifest.get("collision")
    if not col_entry:
        raise RuntimeError(f"Missing 'collision' entry in {manifest_path}")
    fbx_path = Path(col_entry["lods"][0]["file"])
    col_name = col_entry["name"]
    col_asset = f"{BRIDGE_MESHES}/{col_name}"
    lib.make_directory(BRIDGE_MESHES)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    sm_data.import_uniform_scale = 1.0

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = BRIDGE_MESHES
    task.destination_name = col_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm_col = u.load_asset(col_asset)
    if not isinstance(sm_col, u.StaticMesh):
        raise RuntimeError(f"Failed importing collision mesh {col_asset} from {fbx_path}")
    sm_col.modify()
    ns = sm_col.get_editor_property("nanite_settings")
    ns.enabled = False
    sm_col.set_editor_property("nanite_settings", ns)
    mesh_sub.remove_collisions(sm_col)
    body_c = sm_col.get_editor_property("body_setup")
    if body_c is None:
        mesh_sub.add_simple_collisions(sm_col, u.ScriptingCollisionShapeType.BOX)
        body_c = sm_col.get_editor_property("body_setup")
        mesh_sub.remove_collisions(sm_col)
    body_c.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    sm_col.set_editor_property("body_setup", body_c)
    save(sm_col)

    sm_main = u.load_asset(f"{BRIDGE_MESHES}/SM_RiverBridge_Main")
    if not isinstance(sm_main, u.StaticMesh):
        raise RuntimeError(f"Missing hero bridge mesh {BRIDGE_MESHES}/SM_RiverBridge_Main")
    sm_main.modify()
    sm_main.set_editor_property("complex_collision_mesh", sm_col)
    body_m = sm_main.get_editor_property("body_setup")
    if body_m is not None:
        body_m.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm_main.set_editor_property("body_setup", body_m)
    save(sm_main)

    bound = sm_main.get_editor_property("complex_collision_mesh")
    if not bound or bound.get_path_name() != sm_col.get_path_name():
        raise RuntimeError(f"Failed binding complex_collision_mesh on SM_RiverBridge_Main (got {bound})")
    print(f"[BRIDGE-COL] Imported {col_asset} & bound SM_RiverBridge_Main.complex_collision_mesh (gap-free smooth arch!)")
    return sm_col


def import_all(src_root: Path):
    manifest_path = src_root / "BridgeFBX/bridge-fbx-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    lib.make_directory(BRIDGE_MESHES)
    mat_cache = build_bridge_material_cache()
    out = {}
    out[manifest["bridge"]["name"]] = _import_single_fbx(manifest["bridge"], mat_cache, is_hero_bridge=True)
    if manifest.get("collision"):
        import_bridge_collision_and_bind(src_root)
    for prop in manifest["props"]:
        out[prop["name"]] = _import_single_fbx(prop, mat_cache, is_hero_bridge=False)
    (src_root / "bridge-imported-catalog.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out
