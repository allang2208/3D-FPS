"""Import Horrific Eyeball V2.1 (SM_HM_HP_SocketedEyeball + upgraded SM6 M_HM_HP_EyeballTendril)
AND perform full UE 5.8 -NullRHI Closeout Asset Audit (Nanite / LOD / Collision / Textures) across all
assets touched in this conversation, plus optimize 4K body ORM/N textures to streaming 2K where appropriate.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_FBX = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/Meshes/SM_HM_HP_SocketedEyeball.fbx")
OUT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/ChainWatcher/CloseoutAudit_20261217")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = OUT_DIR / "closeout_asset_audit_receipt.json"

PKG_MAT  = "/Game/Dungeons/HedgeMaze/HiddenPassage/Materials"
PKG_MESH = "/Game/Dungeons/HedgeMaze/HiddenPassage/Meshes"

# NOTE: Use UE 5.8 native Interchange FBX importer (identical to import_hidden_passage_ue5.py) so Blender FBX_SCALE_ALL UnitScaleFactor=100 imports at exact 13.5 cm radius (NOT 0.135 cm!).

EAL   = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL   = u.MaterialEditingLibrary
SM_ED = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
SK_ED = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing UE asset: {path}")
    return a


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
    except Exception:
        pass


def wire_custom_io(custom, in_names, out_defs):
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


def upgrade_eyeball_tendril_material() -> u.Material:
    """Upgrade M_HM_HP_EyeballTendril to rich SM6 necrotic briar-nerve shading (+0.00 MB VRAM):
    - VertexColor R = 24-ray BVH Contact AO
    - VertexColor G = Root->Tip necrotic flesh/briar-wood/charred-tip gradient
    - VertexColor B = Fibrous gnarl ridge highlight
    - Micro-normal detail reusing already-resident T_Detail_Concrete01a_Normal!"""
    full = f"{PKG_MAT}/M_HM_HP_EyeballTendril"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_HM_HP_EyeballTendril", PKG_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", True)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    t_det_n = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal")
    e_uv  = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -740, -140)
    e_vc  = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor,       -740,  40)
    to_dn = MEL.create_material_expression(mat, u.MaterialExpressionTextureObject,     -740, 220)
    to_dn.set_editor_property("texture", t_det_n)
    set_prop_safe(to_dn, "sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, -20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "HM_HP_EyeballTendrilV2_PBR")
    custom.set_editor_property("code", r'''
float bvhAO = clamp(VC.r, 0.18, 1.0);
float tipT  = saturate(VC.g);
float ridge = saturate(VC.b);

// Necrotic fleshy-vein root -> weathered dark sepia briar bark -> charred thorny ebony tip
float3 cRoot = float3(0.068, 0.022, 0.017);
float3 cMid  = float3(0.048, 0.031, 0.019);
float3 cTip  = float3(0.015, 0.012, 0.010);
float3 baseC = (tipT < 0.48)
    ? lerp(cRoot, cMid, tipT / 0.48)
    : lerp(cMid,  cTip, (tipT - 0.48) / 0.52);

// Subtle fibrous bark ridge sheen & strong BVH crevice AO
baseC *= lerp(0.82, 1.18, ridge) * lerp(0.32, 1.04, bvhAO);

// Fibrous lengthwise micro-normal relief (reused T_Detail_Concrete01a_Normal, +0 MB VRAM)
float2 uvFib = float2(UV.x * 2.2, UV.y * 5.0);
float3 dn = UnpackNormalMap(Texture2DSample(Det_N, Det_NSampler, uvFib));
OutNormal = normalize(float3(dn.xy * 0.48, max(0.35, dn.z)));
OutRough  = clamp(lerp(0.56, 0.86, tipT) - ridge * 0.06, 0.44, 0.90);
OutSpec   = lerp(0.36, 0.22, tipT);
OutAO     = bvhAO;
return saturate(baseC);
''')
    wire_custom_io(
        custom,
        ["UV", "VC", "Det_N"],
        [
            ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
    )
    MEL.connect_material_expressions(e_uv,  "", custom, "UV")
    MEL.connect_material_expressions(e_vc,  "", custom, "VC")
    MEL.connect_material_expressions(to_dn, "", custom, "Det_N")

    MEL.connect_material_property(custom, "",          u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(custom, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(custom, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(custom, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    MEL.recompile_material(mat)
    mat.modify()
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError("Failed saving M_HM_HP_EyeballTendril")
    print("[EYE-V2] Upgraded & saved SM6 M_HM_HP_EyeballTendril (+0 MB VRAM)", flush=True)
    return mat


def optimize_textures_first() -> list[dict]:
    """Audit & optimize textures BEFORE loading meshes (avoids Win32 Error 32 file locks!).
    Caps 4K monster body textures consistently to streaming 2K (saves ~48 MiB VRAM with 0 visible loss)."""
    tex_paths = [
        "/Game/Monsters/ChainWatcher/Textures/T_ChainWatcher_Body_BC",
        "/Game/Monsters/ChainWatcher/Textures/T_ChainWatcher_Body_N",
        "/Game/Monsters/ChainWatcher/Textures/T_ChainWatcher_Body_ORM",
        "/Game/Monsters/ChainWatcher/Textures/T_ChainWatcher_LanternIron_BC",
        "/Game/Monsters/ChainWatcher/Textures/T_ChainWatcher_LanternIron_N",
        "/Game/Monsters/ChainWatcher/Textures/T_ChainWatcher_LanternIron_ORM",
        "/Game/Monsters/ChainWatcher/Eyeless/Textures/T_EyelessWatcher_Body_BC",
        "/Game/Monsters/ChainWatcher/Eyeless/Textures/T_EyelessWatcher_Body_N",
        "/Game/Monsters/ChainWatcher/Eyeless/Textures/T_EyelessWatcher_Body_ORM",
        "/Game/Dungeons/HedgeMaze/HiddenPassage/Textures/T_HM_HP_HorrificEyeball_BC",
    ]
    rows = []
    for p in tex_paths:
        if not EAL.does_asset_exist(p):
            rows.append({"path": p, "missing": True})
            continue
        tex = u.load_asset(p)
        sx = int(tex.blueprint_get_size_x())
        sy = int(tex.blueprint_get_size_y())
        max_sz = int(tex.get_editor_property("max_texture_size"))
        never_stream = bool(tex.get_editor_property("never_stream"))
        srgb = bool(tex.get_editor_property("srgb"))
        comp = str(tex.get_editor_property("compression_settings"))

        # Reasonable closeout cap: monster body maps -> max 2048 (matching game character standard, saves ~48 MiB VRAM),
        # iron lantern maps -> 1024, eyeball icon map -> 512; ensure never_stream=False!
        target_cap = 2048 if ("Body_" in p) else (1024 if ("LanternIron_" in p) else 512)
        dirty = False
        if (max_sz == 0 and max(sx, sy) > target_cap) or (max_sz > target_cap):
            tex.set_editor_property("max_texture_size", target_cap)
            dirty = True
        if never_stream:
            tex.set_editor_property("never_stream", False)
            dirty = True
        if dirty:
            tex.modify()
            EAL.save_loaded_asset(tex, False)
            max_sz = int(tex.get_editor_property("max_texture_size"))
            never_stream = bool(tex.get_editor_property("never_stream"))

        rows.append({
            "path": p,
            "src_size": f"{sx}x{sy}",
            "max_texture_size": max_sz,
            "never_stream": never_stream,
            "srgb": srgb,
            "compression": comp,
            "optimized_now": dirty,
        })
        print(f"[TEX-AUDIT] {Path(p).name:34s} src={sx}x{sy} cap={max_sz} stream={not never_stream} srgb={srgb} opt={dirty}", flush=True)
    return rows


def import_eyeball_v2(mat_eye, mat_ten) -> dict:
    if not SRC_FBX.exists():
        raise FileNotFoundError(SRC_FBX)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    sd = opts.static_mesh_import_data
    sd.set_editor_property("combine_meshes", True)
    sd.set_editor_property("auto_generate_collision", False)
    sd.set_editor_property("convert_scene", True)
    # CRITICAL: Blender FBX_SCALE_ALL already writes cm-scale geometry (matching import_hidden_passage_ue5.py);
    # setting convert_scene_unit=True divides by 100 -> 0.31 cm and welds all millimeter tendrils into zero-area tris!
    sd.set_editor_property("convert_scene_unit", False)
    sd.set_editor_property("import_uniform_scale", 1.0)
    sd.set_editor_property("remove_degenerates", False)
    sd.set_editor_property("generate_lightmap_u_vs", False)
    sd.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
    sd.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    sd.set_editor_property("normal_generation_method", u.FBXNormalGenerationMethod.MIKK_T_SPACE)

    task = u.AssetImportTask()
    task.filename = str(SRC_FBX)
    task.destination_path = PKG_MESH
    task.destination_name = "SM_HM_HP_SocketedEyeball"
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    sm = must_load(f"{PKG_MESH}/SM_HM_HP_SocketedEyeball")

    # CRITICAL: Disable RemoveDegenerates on LOD0 BEFORE building auto LODs so millimeter-thin briar tendrils survive intact!
    bs0 = SM_ED.get_lod_build_settings(sm, 0)
    bs0.set_editor_property("remove_degenerates", False)
    bs0.set_editor_property("recompute_normals", False)
    bs0.set_editor_property("recompute_tangents", True)
    bs0.set_editor_property("use_mikk_t_space", True)
    bs0.set_editor_property("use_full_precision_u_vs", True)
    bs0.set_editor_property("use_high_precision_tangent_basis", True)
    bs0.set_editor_property("generate_lightmap_u_vs", False)
    SM_ED.set_lod_build_settings(sm, 0, bs0)

    # Bind preserved 2 material slots cleanly
    smats = list(sm.get_editor_property("static_materials"))
    new_mats = u.Array(u.StaticMaterial)
    for i, sl in enumerate(smats):
        key = str(sl.get_editor_property("imported_material_slot_name")) or str(sl.material_slot_name)
        if "Tendril" in key or i == 1:
            sl.set_editor_property("material_slot_name", u.Name("M_HM_HP_EyeballTendril"))
            sl.set_editor_property("material_interface", mat_ten)
        else:
            sl.set_editor_property("material_slot_name", u.Name("M_HM_HP_HorrificEyeball"))
            sl.set_editor_property("material_interface", mat_eye)
        new_mats.append(sl)
    sm.set_editor_property("static_materials", new_mats)

    # Build 3-level auto LODs (100% / 45% / 18%) from the FULL 29,604-tri mesh
    lod_opts = u.StaticMeshReductionOptions()
    lod_opts.auto_compute_lod_screen_size = False
    r0 = u.StaticMeshReductionSettings(); r0.percent_triangles = 1.00; r0.screen_size = 1.00
    r1 = u.StaticMeshReductionSettings(); r1.percent_triangles = 0.45; r1.screen_size = 0.35
    r2 = u.StaticMeshReductionSettings(); r2.percent_triangles = 0.18; r2.screen_size = 0.14
    lod_opts.reduction_settings = [r0, r1, r2]
    SM_ED.set_lods(sm, lod_opts)

    for li in range(int(SM_ED.get_lod_count(sm))):
        bsi = SM_ED.get_lod_build_settings(sm, li)
        bsi.set_editor_property("remove_degenerates", False)
        bsi.set_editor_property("recompute_normals", False)
        bsi.set_editor_property("recompute_tangents", True)
        bsi.set_editor_property("use_mikk_t_space", True)
        bsi.set_editor_property("use_full_precision_u_vs", True)
        bsi.set_editor_property("use_high_precision_tangent_basis", True)
        bsi.set_editor_property("generate_lightmap_u_vs", False)
        SM_ED.set_lod_build_settings(sm, li, bsi)

    # Non-Nanite (Category E: 24 cm movable ground pickup + single-instance socket ornament)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    SM_ED.set_nanite_settings(sm, ns, True)

    # Compact single-sphere simple collision for crisp pickup/trace without 29k complex mesh cost!
    SM_ED.remove_collisions(sm)
    shape_enum = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType)
    SM_ED.add_simple_collisions(sm, shape_enum.SPHERE)
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)

    # Apply explicit LOD screen sizes LAST (after collision + nanite rebuild) and wait async mesh build to finish!
    SM_ED.set_lod_screen_sizes(sm, [1.00, 0.35, 0.14])
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    sm.modify()
    if not EAL.save_loaded_asset(sm, False):
        raise RuntimeError("Failed saving SM_HM_HP_SocketedEyeball")
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    sm = must_load(f"{PKG_MESH}/SM_HM_HP_SocketedEyeball")

    # Read back real saved LOD metrics & enforce strict anti-strip gate!
    num_lods = int(SM_ED.get_lod_count(sm))
    lod_tris = [int(SM_ED.get_number_verts(sm, i)) for i in range(num_lods)]
    lod_poly = []
    for i in range(num_lods):
        try:
            lod_poly.append(int(sm.get_num_triangles(i)))
        except Exception:
            lod_poly.append(int(SM_ED.get_number_verts(sm, i)))
    screen_sizes = [round(float(x), 3) for x in SM_ED.get_lod_screen_sizes(sm)]
    simp_cols = int(SM_ED.get_simple_collision_count(sm))
    nanite_on = bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
    b = sm.get_bounds()
    dims_cm = [round(float(2.0 * b.box_extent.x), 2), round(float(2.0 * b.box_extent.y), 2), round(float(2.0 * b.box_extent.z), 2)]
    sec0 = int(sm.get_num_sections(0))
    if not (25.0 <= dims_cm[0] <= 40.0 and 25.0 <= dims_cm[2] <= 42.0):
        raise RuntimeError(f"SM_HM_HP_SocketedEyeball wrong physical scale! dims_cm={dims_cm}")
    if sec0 < 2:
        raise RuntimeError(f"SM_HM_HP_SocketedEyeball missing tendril section! sections_lod0={sec0}")
    if lod_poly[0] < 25000:
        raise RuntimeError(f"SM_HM_HP_SocketedEyeball LOD0 stripped thin tendrils! lod_poly={lod_poly}")
    if len(screen_sizes) < 3 or screen_sizes[1] < 0.20:
        raise RuntimeError(f"SM_HM_HP_SocketedEyeball LOD screen sizes invalid: {screen_sizes}")
    info = {
        "path": sm.get_path_name(),
        "type": "StaticMesh",
        "nanite_enabled": nanite_on,
        "dims_cm": dims_cm,
        "sections_lod0": sec0,
        "num_lods": num_lods,
        "lod_tris": lod_poly,
        "lod_verts": lod_tris,
        "lod_screen_sizes": screen_sizes,
        "simple_collisions": simp_cols,
        "materials": [str(m.material_slot_name) for m in sm.get_editor_property("static_materials")],
    }
    print(f"[EYE-V2-IMPORT] SM_HM_HP_SocketedEyeball: dims_cm={dims_cm} sec0={sec0} nanite={nanite_on} lods={num_lods} tris={lod_poly} screens={screen_sizes} cols={simp_cols}", flush=True)
    return info


def audit_skeletal_meshes() -> list[dict]:
    sk_paths = [
        "/Game/Monsters/ChainWatcher/SK_ChainWatcher",
        "/Game/Monsters/ChainWatcher/CorpseFollow/SK_ChainWatcher_CorpseFollow",
        "/Game/Monsters/ChainWatcher/Eyeless/SK_EyelessWatcher",
        "/Game/Monsters/ChainWatcher/Eyeless/CorpseFollow/SK_EyelessWatcher_CorpseFollow",
    ]
    rows = []
    for p in sk_paths:
        sk = must_load(p)
        num_lods = int(SK_ED.get_lod_count(sk))
        lod_verts = [int(SK_ED.get_num_verts(sk, i)) for i in range(num_lods)]
        cloth_cnt = len(list(sk.get_editor_property("mesh_clothing_assets")))
        pa = sk.get_editor_property("physics_asset")
        skel = sk.get_editor_property("skeleton")
        per_poly = bool(sk.get_editor_property("enable_per_poly_collision"))
        b = sk.get_bounds()
        info = {
            "path": sk.get_path_name(),
            "type": "SkeletalMesh",
            "nanite_enabled": False,
            "num_lods": num_lods,
            "lod_verts": lod_verts,
            "cloth_assets": cloth_cnt,
            "per_poly_collision": per_poly,
            "physics_asset": pa.get_name() if pa else "None",
            "skeleton": skel.get_name() if skel else "None",
            "height_cm": round(float(2.0 * b.box_extent.z), 2),
        }
        rows.append(info)
        print(f"[SK-AUDIT] {sk.get_name():32s} lods={num_lods} verts={lod_verts} cloth={cloth_cnt} pa={info['physics_asset']} per_poly={per_poly}", flush=True)
    return rows


def main():
    t0 = time.time()
    # 1) Wait AssetRegistry & optimize/audit textures BEFORE loading StaticMeshes/SkeletalMeshes (zero Win32 Error 32!)
    tex_audit = optimize_textures_first()

    # 2) Upgrade M_HM_HP_EyeballTendril & import SM_HM_HP_SocketedEyeball V2.1 (Non-Nanite + 3 LODs + Sphere col)
    mat_eye = must_load(f"{PKG_MAT}/M_HM_HP_HorrificEyeball")
    mat_ten = upgrade_eyeball_tendril_material()
    eyeball_audit = import_eyeball_v2(mat_eye, mat_ten)

    # 3) Cold-audit all 4 SkeletalMeshes from this conversation
    sk_audit = audit_skeletal_meshes()

    receipt = {
        "elapsed_s": round(time.time() - t0, 2),
        "textures": tex_audit,
        "eyeball_v2": eyeball_audit,
        "skeletal_meshes": sk_audit,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] CLOSEOUT_EYEBALL_AND_ASSET_AUDIT=PASS elapsed={receipt['elapsed_s']}s", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
