"""Step 3 (M1911MagAndWindow_20261227):
Import into UE 5.8 (run via UnrealEditor.exe -RenderOffscreen -d3d12 so SkeletalMesh LODs & materials build cleanly!):
  1. 9 PBR textures + 4 SM6 materials under /Game/Weapons/M1911/PolymerMag_20261227/
     (M_M1911_PolymerShell, M_M1911_ExtMag_Steel, M_M1911_PolymerWindow, M_M1911_PolymerCounter w/ CPD[15] UV1.x!)
  2. Upgraded M_SB2_WitnessGlass (crystal-clear curved dome smoked polycarbonate lens w/ Fresnel & WeaponWetness)
  3. 3 Non-Nanite 4-LOD StaticMeshes:
     - /Game/Weapons/PistolFamily/R3/M1911/SM_M1911_Ext (19.20-deg aligned brushed blued-steel extended mag)
     - /Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Standard (7-rd translucent polymer mag)
     - /Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Long (10-rd extended translucent polymer mag)
  4. 6 Dual-Format Gunsmith icon textures (.uasset)
  5. 6 upgraded Split-Bolt SkeletalMeshes (curved arched side grip window + solid frontstrap + 19.2-deg live mag)
  6. 6 upgraded Deadeye Bounty SkeletalMeshes (19.2-deg aligned native 7-rd mag)
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227")
TEX_SRC = PROD / "Textures_4K"
MAG_FBX_SRC = PROD / "FBX_Mags"
SB2_FBX_SRC = PROD / "FBX_SplitBolt_Upgraded"
DE_FBX_SRC = PROD / "FBX_Deadeye_Upgraded"
ICON_SRC = PROD / "IconsOut"

PKG_POLY = "/Game/Weapons/M1911/PolymerMag_20261227"
PKG_PTEX = f"{PKG_POLY}/Textures"
PKG_PMAT = f"{PKG_POLY}/Materials"
PKG_PMESH = f"{PKG_POLY}/Meshes"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

receipt = {"rev": "M1911MagAndWindow_20261227", "textures": [], "materials": [], "static_meshes": {}, "skeletal": {}, "icons": [], "errors": []}

WEAPON_BEADS_HLSL = """
float w = saturate(Wet);
if (w <= 0.0001) return float4(0.0, 0.0, 0.0, 0.0);
float2 slope = 0.0;
float beads = 0.0;
float beadGate = smoothstep(0.0, 0.08, w);
[unroll] for (int layer = 0; layer < 2; layer++)
{
    float2 q = UV * (layer == 0 ? float2(78.0, 78.0) : float2(31.0, 31.0));
    float2 id = floor(q);
    float3 h = frac(sin(float3(
        dot(id, float2(127.1, 311.7)),
        dot(id, float2(269.5, 183.3)),
        dot(id, float2(419.2, 371.9))) + layer * 11.0) * 43758.5453);
    float2 p = frac(q) - lerp(0.24, 0.76, h.xy);
    float radius = lerp(0.085, 0.19, h.z);
    float2 shape = p / float2(radius, radius * lerp(1.0, 1.3, h.x));
    float r2 = dot(shape, shape);
    float birth = smoothstep(h.z - 0.08, h.z + 0.08, w * 0.92) * beadGate;
    float bead = (1.0 - smoothstep(0.7, 1.0, r2)) * birth;
    slope += shape * sqrt(saturate(1.0 - r2)) * bead * 0.50;
    beads = max(beads, bead);
}
return float4(slope, beads, w);
""".strip()
BC_HLSL  = "return Base * (1.0 - Data.a * 0.14);"
RGH_HLSL = "return lerp(lerp(Base, max(0.085, Base * 0.58), Data.a), 0.055, Data.b * 0.82);"
NRM_HLSL = "if (Data.a <= 0.0001) return Base; return normalize(float3(Base.xy * (1.0 - Data.b * 0.35) + Data.xy, max(0.25, Base.z)));"


def custom(mat, desc, code, inputs, dim, x, y):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", code)
    ex.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{dim}"))
    ins = []
    for k in inputs:
        ci = u.CustomInput(); ci.set_editor_property("input_name", k); ins.append(ci)
    ex.set_editor_property("inputs", ins)
    for k, (src, pin) in inputs.items():
        assert L.connect_material_expressions(src, pin, ex, k), f"wire {desc}.{k}"
    return ex


def import_tex(name, kind):
    src = TEX_SRC / f"{name}.png"
    assert src.is_file(), src
    t = u.AssetImportTask()
    t.set_editor_property("filename", str(src))
    t.set_editor_property("destination_path", PKG_PTEX)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    tex = u.load_asset(f"{PKG_PTEX}/{name}")
    assert isinstance(tex, u.Texture2D), name
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    tex.set_editor_property("never_stream", False)
    if kind == "BC":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("srgb", True)
    elif kind == "ORM":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", False)
    assert E.save_loaded_asset(tex, False)
    receipt["textures"].append(tex.get_path_name())
    return tex


def new_or_reset_mat(pkg_dir, name, skel=True, morph=True):
    full = f"{pkg_dir}/{name}"
    if E.does_asset_exist(full):
        m = u.load_asset(full); L.delete_all_material_expressions(m)
    else:
        m = AT.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("used_with_static_lighting", True)
    m.set_editor_property("used_with_skeletal_mesh", skel)
    m.set_editor_property("used_with_morph_targets", morph)
    return m


def make_opaque_wet_pbr(name, t_bc, t_orm, t_n):
    m = new_or_reset_mat(PKG_PMAT, name, skel=True, morph=True)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    def tsam(tex, stype, x, y):
        n = L.create_material_expression(m, u.MaterialExpressionTextureSample, x, y)
        n.set_editor_property("texture", tex); n.set_editor_property("sampler_type", stype)
        return n
    sbc = tsam(t_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR, -600, -240)
    sorm = tsam(t_orm, u.MaterialSamplerType.SAMPLERTYPE_MASKS, -600, 40)
    sn = tsam(t_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -600, 320)
    uv0 = L.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -600, 620)
    pw = L.create_material_expression(m, u.MaterialExpressionScalarParameter, -600, 720)
    pw.set_editor_property("parameter_name", "WeaponWetness"); pw.set_editor_property("default_value", 0.0)
    beads = custom(m, "WeaponWetnessBeads", WEAPON_BEADS_HLSL, {"UV": (uv0, ""), "Wet": (pw, "")}, 4, -260, 640)
    nbc = custom(m, "WetBC", BC_HLSL, {"Base": (sbc, "RGB"), "Data": (beads, "")}, 3, 120, -200)
    nrg = custom(m, "WetRgh", RGH_HLSL, {"Base": (sorm, "G"), "Data": (beads, "")}, 1, 120, 60)
    nnm = custom(m, "WetNrm", NRM_HLSL, {"Base": (sn, "RGB"), "Data": (beads, "")}, 3, 120, 300)
    assert L.connect_material_property(nbc, "", u.MaterialProperty.MP_BASE_COLOR)
    assert L.connect_material_property(sorm, "B", u.MaterialProperty.MP_METALLIC)
    assert L.connect_material_property(nrg, "", u.MaterialProperty.MP_ROUGHNESS)
    assert L.connect_material_property(nnm, "", u.MaterialProperty.MP_NORMAL)
    assert L.connect_material_property(sorm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.recompile_material(m)
    assert E.save_loaded_asset(m, False)
    receipt["materials"].append(m.get_path_name())
    return m


def make_smoked_glass_mat(pkg_dir, name, base_rgb, op_min, op_max, rough=0.11, two_sided=False):
    m = new_or_reset_mat(pkg_dir, name, skel=True, morph=True)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    m.set_editor_property("two_sided", two_sided)
    c_bc = L.create_material_expression(m, u.MaterialExpressionConstant3Vector, -360, -200)
    c_bc.set_editor_property("constant", u.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0))
    c_sp = L.create_material_expression(m, u.MaterialExpressionConstant, -360, -20); c_sp.set_editor_property("r", 0.78)
    c_rg = L.create_material_expression(m, u.MaterialExpressionConstant, -360, 80); c_rg.set_editor_property("r", rough)
    fr = L.create_material_expression(m, u.MaterialExpressionFresnel, -560, 260)
    fr.set_editor_property("exponent", 2.8); fr.set_editor_property("base_reflect_fraction", 0.04)
    c_a = L.create_material_expression(m, u.MaterialExpressionConstant, -560, 420); c_a.set_editor_property("r", op_min)
    c_b = L.create_material_expression(m, u.MaterialExpressionConstant, -560, 500); c_b.set_editor_property("r", op_max)
    lrp = L.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -240, 320)
    assert L.connect_material_expressions(c_a, "", lrp, "A")
    assert L.connect_material_expressions(c_b, "", lrp, "B")
    assert L.connect_material_expressions(fr, "", lrp, "Alpha")
    assert L.connect_material_property(c_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    assert L.connect_material_property(c_sp, "", u.MaterialProperty.MP_SPECULAR)
    assert L.connect_material_property(c_rg, "", u.MaterialProperty.MP_ROUGHNESS)
    assert L.connect_material_property(lrp, "", u.MaterialProperty.MP_OPACITY)
    L.recompile_material(m)
    assert E.save_loaded_asset(m, False)
    receipt["materials"].append(m.get_path_name())
    return m


def make_polymer_counter_mat(t_bc, t_orm, t_n):
    """Exact 191-compatible M_M1911_PolymerCounter: Masked PBR driven by CustomPrimitiveData[15] & UV1.x!"""
    m = new_or_reset_mat(PKG_PMAT, "M_M1911_PolymerCounter", skel=True, morph=True)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    m.set_editor_property("opacity_mask_clip_value", 0.333)
    def tsam(tex, stype, x, y):
        n = L.create_material_expression(m, u.MaterialExpressionTextureSample, x, y)
        n.set_editor_property("texture", tex); n.set_editor_property("sampler_type", stype)
        return n
    sbc = tsam(t_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR, -600, -240)
    sorm = tsam(t_orm, u.MaterialSamplerType.SAMPLERTYPE_MASKS, -600, 40)
    sn = tsam(t_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -600, 320)
    assert L.connect_material_property(sbc, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    assert L.connect_material_property(sorm, "B", u.MaterialProperty.MP_METALLIC)
    assert L.connect_material_property(sorm, "G", u.MaterialProperty.MP_ROUGHNESS)
    assert L.connect_material_property(sn, "RGB", u.MaterialProperty.MP_NORMAL)
    assert L.connect_material_property(sorm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    # CustomPrimitiveData[15] (VisibleRounds64) - UV1.x, scaled by 64 -> OpacityMask
    inp = L.create_material_expression(m, u.MaterialExpressionScalarParameter, -840, 640)
    inp.set_editor_property("parameter_name", "VisibleRounds64")
    inp.set_editor_property("default_value", 0.0)
    inp.set_editor_property("use_custom_primitive_data", True)
    inp.set_editor_property("primitive_data_index", 15)
    uv1 = L.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -840, 820)
    uv1.set_editor_property("coordinate_index", 1)
    pick = L.create_material_expression(m, u.MaterialExpressionComponentMask, -620, 820)
    pick.set_editor_property("r", True); pick.set_editor_property("g", False); pick.set_editor_property("b", False); pick.set_editor_property("a", False)
    assert L.connect_material_expressions(uv1, "", pick, "")
    subtr = L.create_material_expression(m, u.MaterialExpressionSubtract, -400, 700)
    assert L.connect_material_expressions(inp, "", subtr, "A")
    assert L.connect_material_expressions(pick, "", subtr, "B")
    mul = L.create_material_expression(m, u.MaterialExpressionMultiply, -180, 700)
    mul.set_editor_property("const_b", 64.0)
    assert L.connect_material_expressions(subtr, "", mul, "A")
    assert L.connect_material_property(mul, "", u.MaterialProperty.MP_OPACITY_MASK)

    L.recompile_material(m)
    assert E.save_loaded_asset(m, False)
    receipt["materials"].append(m.get_path_name())
    return m


# 1. Import textures & build materials
T_ps_bc  = import_tex("T_M1911_PolyShell_BC", "BC")
T_ps_orm = import_tex("T_M1911_PolyShell_ORM", "ORM")
T_ps_n   = import_tex("T_M1911_PolyShell_N", "N")
T_pc_bc  = import_tex("T_M1911_PolyCounter_BC", "BC")
T_pc_orm = import_tex("T_M1911_PolyCounter_ORM", "ORM")
T_pc_n   = import_tex("T_M1911_PolyCounter_N", "N")
T_es_bc  = import_tex("T_M1911_ExtSteel_BC", "BC")
T_es_orm = import_tex("T_M1911_ExtSteel_ORM", "ORM")
T_es_n   = import_tex("T_M1911_ExtSteel_N", "N")

M_poly_shell = make_opaque_wet_pbr("M_M1911_PolymerShell", T_ps_bc, T_ps_orm, T_ps_n)
M_ext_steel  = make_opaque_wet_pbr("M_M1911_ExtMag_Steel", T_es_bc, T_es_orm, T_es_n)
M_poly_win   = make_smoked_glass_mat(PKG_PMAT, "M_M1911_PolymerWindow", (0.04, 0.045, 0.055), 0.22, 0.56, rough=0.12)
M_poly_cnt   = make_polymer_counter_mat(T_pc_bc, T_pc_orm, T_pc_n)

# Upgrade M_SB2_WitnessGlass to crystal-clear curved dome smoked polycarbonate lens!
M_sb2_glass = make_smoked_glass_mat(
    "/Game/Weapons/M1911/SplitBolt_20261227/Materials",
    "M_SB2_WitnessGlass", (0.03, 0.045, 0.062), 0.16, 0.48, rough=0.08,
)
u.log("M1911_MAG_MATERIALS_OK")


# 2. Import 3 Non-Nanite 4-LOD StaticMeshes
def import_mag_sm(fbx_name, dest_pkg_dir, asset_name, slot_map):
    fbx_path = MAG_FBX_SRC / f"{fbx_name}.fbx"
    assert fbx_path.is_file(), fbx_path
    opt = u.FbxImportUI()
    opt.set_editor_property("automated_import_should_detect_type", False)
    opt.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    opt.set_editor_property("import_as_skeletal", False)
    opt.set_editor_property("import_mesh", True)
    opt.set_editor_property("import_materials", False)
    opt.set_editor_property("import_animations", False)
    opt.set_editor_property("import_textures", False)
    im = opt.static_mesh_import_data
    im.set_editor_property("combine_meshes", True)
    im.set_editor_property("auto_generate_collision", False)
    im.set_editor_property("generate_lightmap_u_vs", False)
    im.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    task = u.AssetImportTask()
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_pkg_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("options", opt)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])

    sm = u.load_asset(f"{dest_pkg_dir}/{asset_name}")
    assert isinstance(sm, u.StaticMesh), f"{dest_pkg_dir}/{asset_name}"
    slots = list(sm.static_materials)
    for i, sl in enumerate(slots):
        sn = str(sl.material_slot_name)
        mat = slot_map.get(sn) or list(slot_map.values())[min(i, len(slot_map) - 1)]
        sl.material_interface = mat
        slots[i] = sl
    sm.set_editor_property("static_materials", slots)
    ns = sm.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=p, screen_size=s)
        for p, s in ((1.0, 1.0), (0.55, 0.22), (0.24, 0.09), (0.11, 0.035))
    ]
    SM_SUB.set_lods(sm, red)
    for li in range(SM_SUB.get_lod_count(sm)):
        bs = SM_SUB.get_lod_build_settings(sm, li)
        bs.set_editor_property("use_full_precision_u_vs", True)
        bs.set_editor_property("use_high_precision_tangent_basis", True)
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("recompute_normals", False)
        bs.set_editor_property("recompute_tangents", True)
        SM_SUB.set_lod_build_settings(sm, li, bs)
    SM_SUB.remove_collisions(sm)
    assert E.save_loaded_asset(sm, False)
    receipt["static_meshes"][asset_name] = {
        "pkg": sm.get_path_name(),
        "lods": SM_SUB.get_lod_count(sm),
        "slots": [f"{m.material_slot_name} -> {m.material_interface.get_path_name()}" for m in sm.static_materials],
    }
    u.log(f"SM_IMPORT_OK {asset_name} lods={SM_SUB.get_lod_count(sm)}")


import_mag_sm("SM_M1911_Ext", "/Game/Weapons/PistolFamily/R3/M1911", "SM_M1911_Ext",
              {"M_M1911_ExtMag_Steel": M_ext_steel})
import_mag_sm("SM_M1911_Polymer_Standard", PKG_PMESH, "SM_M1911_Polymer_Standard",
              {"M_M1911_PolymerShell": M_poly_shell, "M_M1911_PolymerWindow": M_poly_win, "M_M1911_PolymerCounter": M_poly_cnt})
import_mag_sm("SM_M1911_Polymer_Long", PKG_PMESH, "SM_M1911_Polymer_Long",
              {"M_M1911_PolymerShell": M_poly_shell, "M_M1911_PolymerWindow": M_poly_win, "M_M1911_PolymerCounter": M_poly_cnt})


# 3. Import 6 Dual-Format Gunsmith Icons
for stem in ("ue_m1911_magazine_ext_mag", "ue_m1911_magazine_m1911_polymer_mag", "ue_m1911_magazine_m1911_polymer_ext_mag"):
    for sub_dir, pkg_dir in (("", "/Game/ColdSteelData/AttachmentIcons20260913"),
                             ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms")):
        src_png = (ICON_SRC / sub_dir / f"{stem}.png") if sub_dir else (ICON_SRC / f"{stem}.png")
        assert src_png.is_file(), src_png
        t = u.AssetImportTask()
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("filename", str(src_png))
        t.set_editor_property("destination_path", pkg_dir)
        t.set_editor_property("destination_name", stem)
        t.set_editor_property("save", False)
        AT.import_asset_tasks([t])
        tx = u.load_asset(f"{pkg_dir}/{stem}")
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tx.set_editor_property("never_stream", True)
        tx.set_editor_property("srgb", True)
        assert E.save_loaded_asset(tx, False)
        receipt["icons"].append(tx.get_path_name())
u.log("M1911_MAG_ICONS_OK")


# 4. Re-import ALL 6 upgraded Split-Bolt rigs + ALL 6 upgraded Deadeye Bounty rigs!
def bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names


def reimport_sk_rig(fbx_path, dest_pkg_dir, dest_name, ref_path, slot_overrides):
    assert fbx_path.is_file(), fbx_path
    ref = u.load_asset(ref_path)
    assert isinstance(ref, u.SkeletalMesh), ref_path
    skel = ref.get_editor_property("skeleton")
    dest_pkg = f"{dest_pkg_dir}/{dest_name}"
    # Preserve existing asset in-place via replace_existing so all external references stay 100% intact!
    opts = u.FbxImportUI()
    opts.set_editor_property("automated_import_should_detect_type", False)
    opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_SKELETAL_MESH)
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    so = opts.skeletal_mesh_import_data
    so.set_editor_property("import_morph_targets", True)
    so.set_editor_property("update_skeleton_reference_pose", False)
    so.set_editor_property("preserve_smoothing_groups", True)
    so.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_pkg_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(dest_pkg)
    assert isinstance(sk, u.SkeletalMesh), dest_pkg
    sk.set_editor_property("lod_settings", ref.get_editor_property("lod_settings") or DEFAULT_WEAPON_LOD)
    for prop in ("physics_asset", "post_process_anim_blueprint"):
        if ref.get_editor_property(prop) is not None:
            sk.set_editor_property(prop, ref.get_editor_property(prop))
    sk.set_editor_property("positive_bounds_extension", ref.get_editor_property("positive_bounds_extension"))
    sk.set_editor_property("negative_bounds_extension", ref.get_editor_property("negative_bounds_extension"))

    ref_mats = {str(m.material_slot_name): m.material_interface for m in ref.materials}
    mats = list(sk.materials)
    for i, m in enumerate(mats):
        sn = str(m.material_slot_name)
        if sn in slot_overrides:
            m.material_interface = slot_overrides[sn]
        elif sn in ref_mats:
            m.material_interface = ref_mats[sn]
        mats[i] = m
    sk.set_editor_property("materials", mats)
    if int(SK_SUB.get_lod_count(sk)) < 4:
        SK_SUB.regenerate_lod(sk, 4, True)
    assert E.save_loaded_asset(sk, False)

    got_b = bone_names(sk); ref_b = bone_names(ref)
    bad001 = [b for b in got_b if b.endswith("_001")]
    morphs = len(sk.get_editor_property("morph_targets"))
    ref_morphs = len(ref.get_editor_property("morph_targets"))
    assert got_b == ref_b, f"Bone mismatch {dest_name}"
    assert not bad001, f"Bad _001 bones {dest_name}: {bad001}"
    assert morphs == ref_morphs, f"Morph mismatch {dest_name}: {morphs} vs {ref_morphs}"

    lods_n = int(SK_SUB.get_lod_count(sk))
    receipt["skeletal"][dest_name] = {
        "pkg": sk.get_path_name(), "bones": len(got_b), "morphs": morphs,
        "lods": lods_n, "bad_001": bad001,
        "slots": [str(m.material_slot_name) for m in sk.materials],
    }
    u.log(f"SK_IMPORT_OK {dest_name} bones={len(got_b)} morphs={morphs} lods={lods_n}")


# Load Split-Bolt materials
sb2_mat_root = "/Game/Weapons/M1911/SplitBolt_20261227/Materials"
SB2_OVERRIDES = {
    "M_N9_Crown": u.load_asset(f"{sb2_mat_root}/MI_SB2_MainBody_4K"),
    "M_N9_Chassis": u.load_asset(f"{sb2_mat_root}/MI_SB2_MainBody_4K"),
    "M_N9_Walnut": u.load_asset(f"{sb2_mat_root}/MI_SB2_GripPanels_2K"),
    "M_N9_Magazine": u.load_asset(f"{sb2_mat_root}/MI_SB2_MainBody_4K"),
    "M_SB2_Emissive": u.load_asset(f"{sb2_mat_root}/M_SB2_Emissive"),
    "M_SB2_OLED_Display": u.load_asset(f"{sb2_mat_root}/M_SB2_OLED_Display"),
    "M_SB2_WitnessGlass": M_sb2_glass,
    "M_N9_MagCounter": M_poly_cnt,
}
assert all(v is not None for v in SB2_OVERRIDES.values()), "Missing Split-Bolt material"

SB2_SPECS = [
    ("SK_N9_SplitBolt_Manny",       "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_SplitBolt_Left",        "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_SplitBolt_r",      "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_l",      "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_SplitBolt_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]
for name, ref_p in SB2_SPECS:
    reimport_sk_rig(SB2_FBX_SRC / f"{name}.fbx", "/Game/Weapons/M1911/SplitBolt_20261227", name, ref_p, SB2_OVERRIDES)

# Load Deadeye Bounty materials
de_mat_root = "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials"
DE_OVERRIDES = {
    "M_N9_Crown": u.load_asset(f"{de_mat_root}/MI_N9DE_Crown"),
    "M_N9_Chassis": u.load_asset(f"{de_mat_root}/MI_N9DE_Chassis"),
    "M_N9_Walnut": u.load_asset(f"{de_mat_root}/MI_N9DE_Ivory"),
    "M_N9_Magazine": M_ext_steel,
    "M_N9_DeadeyePips": u.load_asset(f"{de_mat_root}/M_N9DE_TallyPips"),
}
assert all(v is not None for v in DE_OVERRIDES.values()), "Missing Deadeye material"

DE_SPECS = [
    ("SK_N9_DeadeyeBounty_Manny",       "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_DeadeyeBounty_Left",        "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_DeadeyeBounty_r",      "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_DeadeyeBounty_l",      "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]
for name, ref_p in DE_SPECS:
    reimport_sk_rig(DE_FBX_SRC / f"{name}.fbx", "/Game/Weapons/M1911/DeadeyeBounty_20261227", name, ref_p, DE_OVERRIDES)

(PROD / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("STEP3_UE5_IMPORT_ALL_COMPLETE")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
