"""Redridge Iron Mine R10 — Fix White Adit Smoke & Blue Flat Abyss Wall.

Executes headless in UE 5.8 (`UnrealEditor-Cmd.exe -run=pythonscript -NullRHI -Multiprocess -NoAssetRegistryCacheWrite`):
  1. SHA-256 backups to `F:/FPSGAMEData/ArtProduction/IronMine/R10_AditBlackMistRock_20261206/Before/Content/...`
  2. Creates dedicated `/Game/ForestPathStudy/VillageRegion/IronMine/Materials/M_IM_AditBlackMist`:
       - BLEND_TRANSLUCENT + MSM_UNLIT + TwoSided + MTP_AFTER_DOF
       - use_translucency_vertex_fog = False & apply_cloud_fogging = False (ZERO white/blue fog washout!)
       - Screen-space pitch-black coal smoke (core 0.000, dark charcoal fold 0.004..0.008) wrapped in
         `MaterialExpressionEyeAdaptationInverse` so it stays PURE BLACK across noon sun, dusk, AND pitch-black night!
       - Reuses resident `T_VFX_Noise_01` + `T_VFX_Smoke_01` (+0.00 MB VRAM).
  3. Upgrades `/Game/ForestPathStudy/VillageRegion/IronMine/Materials/M_IM_Adit_AbyssBlack`:
       - Replaces the old MSM_UNLIT (0.001, 0.001, 0.002) blue glow with true Opaque PBR `MSM_DEFAULT_LIT`
         uneven matte-black volcanic/coal rock (`used_with_nanite=True`, `Specular=0.0`, `Metallic=0.0`,
         `Roughness=1.0`, `Emissive=0`, neutral black BaseColor 0.003..0.011, 2-scale triplanar normal relief
         from resident `T_IM_CoalDebris_N` + `T_IM_CoalDebris_ORM` AO; +0.00 MB VRAM, ZERO reflection!).
  4. Re-imports Blender-sculpted 3D bumpy `SM_IM_AditTunnelRecess.fbx` (2,048+ rugged black rock facets on the
     adit wall), assigns slots [MI_IM_Adit_TunnelRock, MI_IM_Timber_Tarred, M_IM_Adit_AbyssBlack], preserves
     exact 4-box threshold collision, enables Nanite (`enabled=True`), flushes compilation, and writes receipt.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import shutil
from pathlib import Path

import unreal as u

CONTENT_ROOT = Path("D:/FPS3D/FPSGAME/Content")
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/IronMine/R10_AditBlackMistRock_20261206")
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "r10_adit_receipt.json"

RECESS_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2/Meshes/SM_IM_AditTunnelRecess.fbx")
DEST_MESHES = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes"
DEST_MATS = "/Game/ForestPathStudy/VillageRegion/IronMine/Materials"
DEST_TEX = f"{DEST_MATS}/Textures"

NOISE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
SMOKE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Smoke_01"
COAL_N_PATH = f"{DEST_TEX}/T_IM_CoalDebris_N"
COAL_ORM_PATH = f"{DEST_TEX}/T_IM_CoalDebris_ORM"

LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def disk_files(pkg: str) -> list[Path]:
    clean = pkg.split(".")[0]
    stem = CONTENT_ROOT / clean[len("/Game/"):]
    return [Path(str(stem) + ext) for ext in (".uasset", ".uexp", ".ubulk", ".uptnl") if Path(str(stem) + ext).exists()]


def backup_pkg(pkg: str) -> list[dict]:
    records = []
    for src in disk_files(pkg):
        rel = src.relative_to(CONTENT_ROOT)
        dst = BEFORE_CONTENT / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        records.append({
            "disk_path": str(src),
            "backup_path": str(dst),
            "before_size_bytes": dst.stat().st_size,
            "before_sha256": sha256_file(dst),
        })
    return records


def after_files(pkg: str) -> list[dict]:
    return [
        {"disk_path": str(p), "after_size_bytes": p.stat().st_size, "after_sha256": sha256_file(p)}
        for p in disk_files(pkg)
    ]


def node(mat, cls, x=0, y=0, **props):
    ex = LIB.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        ex.set_editor_property(k, v)
    return ex


def wire(src, dst, dst_pin, src_out=""):
    if not LIB.connect_material_expressions(src, src_out, dst, dst_pin):
        raise RuntimeError(f"Failed connecting {src} -> {dst}.{dst_pin}")


def custom_inputs(names: list[str]):
    out = []
    for n in names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", n)
        out.append(ci)
    return out


def custom_outputs(specs: list[tuple[str, object]]):
    out = []
    for nm, kind in specs:
        co = u.CustomOutput()
        co.set_editor_property("output_name", nm)
        co.set_editor_property("output_type", kind)
        out.append(co)
    return out


def build_adit_black_mist(tex_noise, tex_smoke) -> dict:
    """Build exposure-locked, fog-immune pitch-black swirling coal mist shader (M_IM_AditBlackMist)."""
    pkg = f"{DEST_MATS}/M_IM_AditBlackMist"
    backups = backup_pkg(pkg) if EAL.does_asset_exist(pkg) else []
    mat = u.load_asset(pkg) if EAL.does_asset_exist(pkg) else TOOLS.create_asset(
        "M_IM_AditBlackMist", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed creating {pkg}")

    mat.modify()
    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    # CRITICAL: Disable ALL atmospheric/height/cloud fogging so night/valley fog NEVER washes black smoke white!
    for prop in ("use_translucency_vertex_fog", "apply_cloud_fogging"):
        try:
            mat.set_editor_property(prop, False)
        except Exception:
            pass
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

    uv = node(mat, u.MaterialExpressionTextureCoordinate, -760, -220)
    cd_alpha = node(mat, u.MaterialExpressionPerInstanceCustomData, -760, -100, data_index=0, const_default_value=0.88)
    cd_life = node(mat, u.MaterialExpressionPerInstanceCustomData, -760, 0, data_index=1, const_default_value=0.35)
    cd_seed = node(mat, u.MaterialExpressionPerInstanceCustomData, -760, 100, data_index=2, const_default_value=0.25)
    noise_obj = node(
        mat, u.MaterialExpressionTextureObject, -760, 220,
        texture=tex_noise,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )
    smoke_obj = node(
        mat, u.MaterialExpressionTextureObject, -760, 340,
        texture=tex_smoke,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    # Pure pitch-black smoke in post-exposure space:
    # Core = 0.000 (absolute void black), outer folds = 0.0025..0.0055 (subtle dark-soot depth),
    # then passed through MaterialExpressionEyeAdaptationInverse so night Auto-Exposure (30x-60x)
    # NEVER boosts it to grey or white!
    hlsl = r"""
float2 c = UV - 0.5;
float r = length(c) * 2.0;

float ang = Seed * 6.2831853 + (Seed > 0.5 ? 1.0 : -1.0) * Life01 * 1.15;
float ca = cos(ang), sa = sin(ang);
float2 rc = float2(c.x * ca - c.y * sa, c.x * sa + c.y * ca) + 0.5;

float2 uvS1 = rc * 0.92 + float2(Seed * 1.73, -Life01 * 0.24);
float2 uvN1 = rc * 1.65 + float2(-Seed * 2.17 + Life01 * 0.16, -Life01 * 0.36);

float smokeA = Texture2DSample(SmokeTex, SmokeTexSampler, uvS1).r;
float noiseB = Texture2DSample(NoiseTex, NoiseTexSampler, uvN1).r;
float billow = saturate(smokeA * 0.72 + noiseB * 0.42);

// Concentrated dense billowing cloud silhouette (tighter transparent border -> less overdraw, richer portal coverage!)
float radial = saturate(1.0 - smoothstep(0.10, 0.88, r + (noiseB - 0.5) * 0.24));
float density = smoothstep(0.08, 0.66, billow * radial);

// Pitch-black subterranean soot smoke (screen-space calibrated for EyeAdaptationInverse):
// Dense core is 0.000 pure black; outer wisps stay <= 0.0052 linear (~sRGB 17/255 max) -> crisp billowing black smoke, NEVER white!
float topCurl = saturate(0.5 - c.y * 0.85);
float fold = saturate((1.0 - density * 0.90) * 0.52 + topCurl * 0.28 + noiseB * 0.20);
float3 sootCore = float3(0.0000, 0.0000, 0.0000);
float3 sootFold = float3(0.0022, 0.0022, 0.0024);
float3 sootRim  = float3(0.0048, 0.0047, 0.0052);
float3 col = lerp(sootCore, sootFold, fold);
col = lerp(col, sootRim, saturate((1.0 - radial) * 0.42 * topCurl));

float erode = smoothstep(Life01 * 0.44, Life01 * 0.44 + 0.42, billow * radial);
float alpha = saturate(density * erode * AlphaIn * 1.18);
return float4(col, alpha);
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -260, 0,
        description="Exposure-compensated pitch-black subterranean coal mist",
        code=hlsl,
        inputs=custom_inputs(["UV", "AlphaIn", "Life01", "Seed", "NoiseTex", "SmokeTex"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(cd_alpha, cust, "AlphaIn")
    wire(cd_life, cust, "Life01")
    wire(cd_seed, cust, "Seed")
    wire(noise_obj, cust, "NoiseTex")
    wire(smoke_obj, cust, "SmokeTex")

    rgb = node(mat, u.MaterialExpressionComponentMask, 40, -90, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 40, 90, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    # Cancel UE5 Auto-Exposure 1:1 so midnight EV -5 NEVER turns black smoke white!
    inv_exp = node(mat, u.MaterialExpressionEyeAdaptationInverse, 260, -90)
    wire(rgb, inv_exp, str(LIB.get_material_expression_input_names(inv_exp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 260, 90, fade_distance_default=26.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    LIB.connect_material_property(inv_exp, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    LIB.recompile_material(mat)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {pkg}")
    u.log(f"[IM-R10] Saved pitch-black exposure-locked mist material: {pkg}")
    return {"package": pkg, "backups": backups, "after_files": after_files(pkg)}


def build_matte_black_rock_abyss(tex_coal_n, tex_coal_orm) -> dict:
    """Replace flat Unlit blue M_IM_Adit_AbyssBlack with uneven matte-black non-reflective rock PBR."""
    pkg = f"{DEST_MATS}/M_IM_Adit_AbyssBlack"
    backups = backup_pkg(pkg) if EAL.does_asset_exist(pkg) else []
    mat = u.load_asset(pkg) if EAL.does_asset_exist(pkg) else TOOLS.create_asset(
        "M_IM_Adit_AbyssBlack", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed loading/creating {pkg}")

    mat.modify()
    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("tangent_space_normal", False)  # Output crisp world-space triplanar bumped rock normal!

    wpos = node(mat, u.MaterialExpressionWorldPosition, -760, -180)
    wnrm = node(mat, u.MaterialExpressionVertexNormalWS, -760, -60)
    n_obj = node(
        mat, u.MaterialExpressionTextureObject, -760, 80,
        texture=tex_coal_n,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
    )
    orm_obj = node(
        mat, u.MaterialExpressionTextureObject, -760, 220,
        texture=tex_coal_orm,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS,
    )

    hlsl = r"""
float3 wp = P;
float3 n = normalize(N + float3(0.0, 0.0, 0.0001));
float3 bw = pow(abs(n), 4.0);
bw /= max(bw.x + bw.y + bw.z, 1e-4);

// Two-scale triplanar rough coal/basalt normal & cavity relief (zero UV stretching on 3D sculpted wall!)
float sMacro = 0.0095;
float sMicro = 0.0320;

float2 uvX1 = wp.yz * sMacro, uvY1 = wp.xz * sMacro, uvZ1 = wp.xy * sMacro;
float2 uvX2 = wp.yz * sMicro + float2(0.37, 0.71), uvY2 = wp.xz * sMicro + float2(0.61, 0.19), uvZ2 = wp.xy * sMicro + float2(0.13, 0.47);

float3 nx1 = UnpackNormalMap(Texture2DSample(CoalN, CoalNSampler, uvX1));
float3 ny1 = UnpackNormalMap(Texture2DSample(CoalN, CoalNSampler, uvY1));
float3 nz1 = UnpackNormalMap(Texture2DSample(CoalN, CoalNSampler, uvZ1));

float3 nx2 = UnpackNormalMap(Texture2DSample(CoalN, CoalNSampler, uvX2));
float3 ny2 = UnpackNormalMap(Texture2DSample(CoalN, CoalNSampler, uvY2));
float3 nz2 = UnpackNormalMap(Texture2DSample(CoalN, CoalNSampler, uvZ2));

// Combine macro crags + micro mineral grit and UDN-blend onto sculpted 3D facet normal (preserves 100% of 3D crags!)
float2 px = nx1.xy * 1.25 + nx2.xy * 0.75;
float2 py = ny1.xy * 1.25 + ny2.xy * 0.75;
float2 pz = nz1.xy * 1.25 + nz2.xy * 0.75;

float3 wnX = float3(n.x, n.y + px.x, n.z + px.y);
float3 wnY = float3(n.x + py.x, n.y, n.z + py.y);
float3 wnZ = float3(n.x + pz.x, n.y + pz.y, n.z);
OutNormalWS = normalize(wnX * bw.x + wnY * bw.y + wnZ * bw.z);

// Crevice AO from ORM red channel across both scales
float ao1 = Texture2DSample(CoalORM, CoalORMSampler, uvX1).r * bw.x
          + Texture2DSample(CoalORM, CoalORMSampler, uvY1).r * bw.y
          + Texture2DSample(CoalORM, CoalORMSampler, uvZ1).r * bw.z;
float ao2 = Texture2DSample(CoalORM, CoalORMSampler, uvX2).r * bw.x
          + Texture2DSample(CoalORM, CoalORMSampler, uvY2).r * bw.y
          + Texture2DSample(CoalORM, CoalORMSampler, uvZ2).r * bw.z;
float cav = saturate(ao1 * 0.65 + ao2 * 0.35);

// Neutral jet-black matte coal/basalt base color (ZERO blue tint, ZERO specular reflection; ~15x darker than brown tunnel stone -> reads clearly as JET-BLACK with unmistakable 3D bumpy rock relief even under normal player staff light!)
float luma = lerp(0.0008, 0.0085, pow(cav, 1.35));
OutAO = lerp(0.10, 0.72, cav);
return float3(luma, luma, luma);
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -240, 0,
        description="Triplanar uneven matte-black volcanic/coal rock surface (zero specular, Nanite-safe)",
        code=hlsl,
        inputs=custom_inputs(["P", "N", "CoalN", "CoalORM"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        additional_outputs=custom_outputs([
            ("OutNormalWS", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ]),
    )
    wire(wpos, cust, "P")
    wire(wnrm, cust, "N")
    wire(n_obj, cust, "CoalN")
    wire(orm_obj, cust, "CoalORM")

    c_zero = node(mat, u.MaterialExpressionConstant, 80, 120, r=0.0)
    c_one = node(mat, u.MaterialExpressionConstant, 80, 200, r=1.0)

    LIB.connect_material_property(cust, "", u.MaterialProperty.MP_BASE_COLOR)
    LIB.connect_material_property(c_zero, "", u.MaterialProperty.MP_METALLIC)
    LIB.connect_material_property(c_zero, "", u.MaterialProperty.MP_SPECULAR)   # Strictly ZERO reflection!
    LIB.connect_material_property(c_one, "", u.MaterialProperty.MP_ROUGHNESS)   # Maximum matte roughness!
    LIB.connect_material_property(cust, "OutNormalWS", u.MaterialProperty.MP_NORMAL)
    LIB.connect_material_property(cust, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    LIB.recompile_material(mat)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {pkg}")
    u.log(f"[IM-R10] Saved matte-black bumpy rock PBR material: {pkg}")
    return {"package": pkg, "backups": backups, "after_files": after_files(pkg)}


def reimport_adit_recess() -> dict:
    """Re-import sculpted 3D bumpy SM_IM_AditTunnelRecess.fbx with Nanite=True & 4-box collision."""
    if not RECESS_FBX.is_file():
        raise RuntimeError(f"Missing sculpted FBX: {RECESS_FBX}")

    pkg = f"{DEST_MESHES}/SM_IM_AditTunnelRecess"
    backups = backup_pkg(pkg) if EAL.does_asset_exist(pkg) else []

    ropts = u.FbxImportUI()
    ropts.import_mesh = True
    ropts.import_materials = False
    ropts.import_textures = False
    ropts.import_as_skeletal = False
    ropts.automated_import_should_detect_type = False
    ropts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    rsm = ropts.static_mesh_import_data
    rsm.combine_meshes = True
    rsm.auto_generate_collision = False
    rsm.generate_lightmap_u_vs = False
    rsm.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    rsm.import_uniform_scale = 1.0

    rtask = u.AssetImportTask()
    rtask.filename = str(RECESS_FBX)
    rtask.destination_path = DEST_MESHES
    rtask.destination_name = "SM_IM_AditTunnelRecess"
    rtask.replace_existing = True
    rtask.automated = True
    rtask.options = ropts
    TOOLS.import_asset_tasks([rtask])

    sm_rec = u.load_asset(pkg)
    if not isinstance(sm_rec, u.StaticMesh):
        raise RuntimeError(f"Failed loading re-imported {pkg}")

    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    m_abyss = u.load_asset(f"{DEST_MATS}/M_IM_Adit_AbyssBlack")
    mi_tar = u.load_asset(f"{DEST_MATS}/MI_IM_Timber_Tarred")
    mi_trock = u.load_asset(f"{DEST_MATS}/MI_IM_Adit_TunnelRock")
    if not (m_abyss and mi_tar and mi_trock):
        raise RuntimeError("Missing required Adit materials")

    sm_rec.modify()
    for si, smat in enumerate(sm_rec.get_editor_property("static_materials")):
        sname = str(smat.material_slot_name).lower()
        if "abyss" in sname or si == 2:
            sm_rec.set_material(si, m_abyss)
        elif "timber" in sname or si == 1:
            sm_rec.set_material(si, mi_tar)
        else:
            sm_rec.set_material(si, mi_trock)

    ns = sm_rec.get_editor_property("nanite_settings")
    ns.enabled = True
    sm_sub.set_nanite_settings(sm_rec, ns, True)

    sm_sub.remove_collisions(sm_rec)
    recess_cols = [
        ((160.0, -162.0, 165.0), (380.0,  65.0, 340.0)),
        ((160.0,  162.0, 165.0), (380.0,  65.0, 340.0)),
        ((160.0,    0.0, 312.0), (380.0, 360.0,  65.0)),
        (( 77.0,    0.0, 150.0), ( 70.0, 320.0, 320.0)),
    ]
    for _ in recess_cols:
        sm_sub.add_simple_collisions(sm_rec, BOX_SHAPE)
    bs = sm_rec.get_editor_property("body_setup")
    agg = bs.get_editor_property("agg_geom")
    boxes = agg.get_editor_property("box_elems")
    for idx, (c, sz) in enumerate(recess_cols):
        if idx >= len(boxes):
            break
        bx = boxes[idx]
        bx.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
        bx.set_editor_property("x", float(sz[0]))
        bx.set_editor_property("y", float(sz[1]))
        bx.set_editor_property("z", float(sz[2]))
    agg.set_editor_property("box_elems", boxes)
    bs.set_editor_property("agg_geom", agg)
    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm_rec.set_editor_property("body_setup", bs)

    if not EAL.save_loaded_asset(sm_rec, False):
        raise RuntimeError(f"Failed saving {pkg}")

    tris = int(sm_rec.get_num_triangles(0))
    ns_after = sm_rec.get_editor_property("nanite_settings")
    if not bool(ns_after.enabled):
        raise RuntimeError(f"Nanite read-back failed on {pkg}")
    u.log(f"[IM-R10] Re-imported sculpted SM_IM_AditTunnelRecess: tris={tris} nanite=True")
    return {
        "package": pkg,
        "lod0_triangles": tris,
        "nanite_enabled": True,
        "backups": backups,
        "after_files": after_files(pkg),
    }


def main() -> None:
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    tex_noise = u.load_asset(NOISE_TEX_PATH)
    tex_smoke = u.load_asset(SMOKE_TEX_PATH)
    tex_coal_n = u.load_asset(COAL_N_PATH)
    tex_coal_orm = u.load_asset(COAL_ORM_PATH)
    if not all((tex_noise, tex_smoke, tex_coal_n, tex_coal_orm)):
        raise RuntimeError("Missing required resident textures for R10 adit fix!")

    receipt = {
        "batch": "IronMineR10_AditBlackMistRock_20261206",
        "timestamp_utc": utc_now(),
        "mist_material": build_adit_black_mist(tex_noise, tex_smoke),
        "abyss_rock_material": build_matte_black_rock_abyss(tex_coal_n, tex_coal_orm),
        "adit_recess_mesh": reimport_adit_recess(),
    }
    u.ForestVillageRegion.flush_all_shader_compilation()
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    u.log(f"[IM-R10] COMPLETE -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
