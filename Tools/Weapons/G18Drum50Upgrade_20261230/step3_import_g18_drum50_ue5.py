r"""
FPSGAME // G18 50-Round Stamped Blued-Steel Drum Upgrade (Scheme B Final)
Step 3: UE 5.8 Headless Production Importer (MUST run via V4.2 Invoke-UEPython.ps1!).
  1. Backs up live SM_G18_Drum50, M_G18_Drum50_PBR, T_G18_Drum50_* and icon .uasset BEFORE overwrite.
  2. Re-imports 3x 4K TC_BC7 / TC_NORMALMAP PBR textures in-place into `/Game/Weapons/G18/Drum50_20261003/Textures/`.
  3. Rebuilds & compiles `/Game/Weapons/G18/Drum50_20261003/Materials/M_G18_Drum50_PBR`
     (SM6 Opaque DefaultLit, `used_with_static_lighting=True`, native `WeaponWetness` scalar param, `ps > 0`).
  4. Imports 4-LOD Non-Nanite NoCollision `SM_G18_Drum50` in-place to
     `/Game/Weapons/G18/Drum50_20261003/Meshes/SM_G18_Drum50` (1 slot: `M_G18_Drum50_PBR`, MikkTSpace).
  5. Re-imports refreshed 1254x1254 framed medallion icon into
     `/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_g18_magazine_g18_drum_50`.
"""
import json, os, shutil, sys
from pathlib import Path
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__, writes=True)

A  = u.AssetToolsHelpers.get_asset_tools()
E  = u.EditorAssetLibrary
L  = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

PROJ      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtProduction\SourceAssets\Weapons\G18Drum50Upgrade_20261230\Production"
BK_DIR    = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtProduction\SourceAssets\Weapons\G18Drum50Upgrade_20261230\Backup_BeforeUpgrade"
TEX_DIR   = PROD_ROOT / "Textures"
FBX_DIR   = PROD_ROOT / "FBX"
PKG_ROOT  = "/Game/Weapons/G18/Drum50_20261003"
BK_DIR.mkdir(parents=True, exist_ok=True)

# 0) Safe one-time backup of all live .uasset files BEFORE overwrite!
for rel in [
    r"Content\Weapons\G18\Drum50_20261003\Meshes\SM_G18_Drum50.uasset",
    r"Content\Weapons\G18\Drum50_20261003\Materials\M_G18_Drum50_PBR.uasset",
    r"Content\Weapons\G18\Drum50_20261003\Textures\T_G18_Drum50_BaseColor.uasset",
    r"Content\Weapons\G18\Drum50_20261003\Textures\T_G18_Drum50_Normal_DirectX.uasset",
    r"Content\Weapons\G18\Drum50_20261003\Textures\T_G18_Drum50_ORM.uasset",
    r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\ue_g18_magazine_g18_drum_50.uasset",
]:
    src = PROJ / rel
    dst = BK_DIR / Path(rel).name
    if src.exists() and not dst.exists():
        shutil.copy2(src, dst)
        u.log(f"BACKED_UP: {dst}")


def persist(obj):
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError("Save failed: " + obj.get_path_name())
    return obj


def import_task(fn, dst_path, dst_name, opt=None):
    item = u.AssetImportTask()
    item.filename = str(fn)
    item.destination_name = dst_name
    item.destination_path = dst_path
    item.automated = True
    item.replace_existing = True
    item.replace_existing_settings = True
    item.save = False
    if opt:
        item.options = opt
        item.factory = u.FbxFactory()
    A.import_asset_tasks([item])
    if not item.imported_object_paths:
        raise RuntimeError("Import failed: " + str(fn))
    o = u.load_asset(dst_path + "/" + dst_name)
    if not o:
        raise RuntimeError("Load failed: " + str(item.imported_object_paths))
    return o


def import_tex(fname, dst_name, comp_key, srgb, is_normal=False, max_sz=4096):
    t = import_task(TEX_DIR / fname, PKG_ROOT + "/Textures", dst_name)
    t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp_key))
    t.set_editor_property("srgb", srgb)
    t.set_editor_property("lod_group", getattr(u.TextureGroup, "TEXTUREGROUP_WEAPON_NORMAL_MAP" if is_normal else "TEXTUREGROUP_WEAPON"))
    t.set_editor_property("max_texture_size", max_sz)
    t.set_editor_property("lod_bias", 0)
    t.set_editor_property("never_stream", False)
    if is_normal:
        t.set_editor_property("flip_green_channel", False)
    return persist(t)


def build_self_wet_pbr_mat(name, t_bc, t_orm, t_nrm):
    folder = PKG_ROOT + "/Materials"
    path = folder + "/" + name
    m = E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("used_with_static_lighting", True)

    def node(kind, x=-400, y=0, **kw):
        n = L.create_material_expression(m, getattr(u, "MaterialExpression" + kind), x, y)
        for k, v in kw.items():
            n.set_editor_property(k, v)
        return n

    s_bc  = node("TextureSample", -640, -240, texture=t_bc,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = node("TextureSample", -640,    0, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    s_nrm = node("TextureSample", -640,  240, texture=t_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    w_param = node("ScalarParameter", -480, -360, parameter_name="WeaponWetness", default_value=0.0)

    bc_dark = node("Multiply", -400, -280)
    L.connect_material_expressions(s_bc, "", bc_dark, "A")
    L.connect_material_expressions(node("Constant", -540, -300, r=0.76), "", bc_dark, "B")
    bc_lerp = node("LinearInterpolate", -220, -240)
    L.connect_material_expressions(s_bc, "", bc_lerp, "A")
    L.connect_material_expressions(bc_dark, "", bc_lerp, "B")
    L.connect_material_expressions(w_param, "", bc_lerp, "Alpha")
    L.connect_material_property(bc_lerp, "", u.MaterialProperty.MP_BASE_COLOR)

    r_wet = node("Multiply", -400, 40)
    L.connect_material_expressions(s_orm, "G", r_wet, "A")
    L.connect_material_expressions(node("Constant", -540, 80, r=0.36), "", r_wet, "B")
    r_lerp = node("LinearInterpolate", -220, 0)
    L.connect_material_expressions(s_orm, "G", r_lerp, "A")
    L.connect_material_expressions(r_wet, "", r_lerp, "B")
    L.connect_material_expressions(w_param, "", r_lerp, "Alpha")
    L.connect_material_property(r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)

    L.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(s_nrm, "", u.MaterialProperty.MP_NORMAL)

    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f"Material compile error {name}: {errs}")
    st = L.get_statistics(m)
    u.log(f"SM6_MAT {name} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property('used_with_static_lighting')}")
    if st.num_pixel_shader_instructions <= 0:
        raise RuntimeError(f"SM6 compile failed (ps=0) on {name}")
    return persist(m), int(st.num_pixel_shader_instructions)


def make_fbx_options():
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    opt.reset_to_fbx_on_material_conflict = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = True
    d.generate_lightmap_u_vs = False
    d.build_nanite = False
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    return opt


# 1) Import 3 x 4K PBR Textures
u.log("=== [1/4] Importing 3 x 4K TC_BC7/BC5 PBR Textures ===")
t_bc  = import_tex("T_G18_Drum50_BaseColor.png",      "T_G18_Drum50_BaseColor",      "TC_BC7",       True,  False, 4096)
t_orm = import_tex("T_G18_Drum50_ORM.png",            "T_G18_Drum50_ORM",            "TC_BC7",       False, False, 4096)
t_nrm = import_tex("T_G18_Drum50_Normal_DirectX.png", "T_G18_Drum50_Normal_DirectX", "TC_NORMALMAP", False, True,  4096)

# 2) Rebuild & Verify SM6 Self-Wet PBR Material
u.log("=== [2/4] Authoring & Compiling M_G18_Drum50_PBR (WeaponWetness=True) ===")
m_pbr, ps_cnt = build_self_wet_pbr_mat("M_G18_Drum50_PBR", t_bc, t_orm, t_nrm)

# 3) Import 4-LOD Non-Nanite NoCollision SM_G18_Drum50 in-place
u.log("=== [3/4] Importing 4-LOD Non-Nanite SM_G18_Drum50 ===")
mesh = import_task(FBX_DIR / "SM_G18_Drum50_LOD0.fbx", PKG_ROOT + "/Meshes", "SM_G18_Drum50", make_fbx_options())
s0 = list(mesh.get_editor_property("static_materials"))
for smat in s0:
    smat.set_editor_property("material_slot_name", "M_G18_Drum50_PBR")
    smat.set_editor_property("material_interface", m_pbr)
mesh.set_editor_property("static_materials", s0)

for lod_i in (1, 2, 3):
    res = SM.import_lod(mesh, lod_i, str(FBX_DIR / f"SM_G18_Drum50_LOD{lod_i}.fbx"))
    if res != lod_i:
        raise RuntimeError(f"SM_G18_Drum50 LOD{lod_i} import failed: got {res}")

try:
    mesh.set_editor_property("auto_compute_lod_screen_size", False)
except Exception:
    pass
if not SM.set_lod_screen_sizes(mesh, [1.0, 0.36, 0.15, 0.05]):
    raise RuntimeError("set_lod_screen_sizes failed on SM_G18_Drum50")

for lod_i in range(SM.get_lod_count(mesh)):
    bset = SM.get_lod_build_settings(mesh, lod_i)
    for pk, pv in {
        "recompute_normals": False,
        "recompute_tangents": True,
        "use_mikk_t_space": True,
        "use_high_precision_tangent_basis": True,
        "use_full_precision_u_vs": True,
        "generate_lightmap_u_vs": False,
    }.items():
        bset.set_editor_property(pk, pv)
    SM.set_lod_build_settings(mesh, lod_i, bset)

try:
    SM.remove_collisions(mesh)
except Exception:
    pass

# Prune any legacy unused material slot (old 2026-10-03 drum had 2 slots: body + neck) & assert exact 1 slot!
try:
    SM.remove_unused_material_slots(mesh)
except Exception:
    pass
s_mats = list(mesh.get_editor_property("static_materials"))
if len(s_mats) > 1:
    s_mats = [s_mats[0]]
if len(s_mats) != 1:
    raise RuntimeError(f"SM_G18_Drum50 expected 1 slot, got {len(s_mats)}")
s_mats[0].set_editor_property("material_slot_name", "M_G18_Drum50_PBR")
s_mats[0].set_editor_property("material_interface", m_pbr)
mesh.set_editor_property("static_materials", s_mats)
mesh.modify()
persist(mesh)

bb = mesh.get_bounding_box()
rec_mesh = {
    "asset": PKG_ROOT + "/Meshes/SM_G18_Drum50",
    "min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
    "max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
    "lod_count": int(SM.get_lod_count(mesh)),
    "lods": [{"lod": i, "tris": int(mesh.get_num_triangles(i)), "verts": int(SM.get_number_verts(mesh, i))} for i in range(SM.get_lod_count(mesh))],
    "slots": [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")],
}
u.log(f"IMPORTED_4LOD SM_G18_Drum50: {rec_mesh}")

# 4) Re-import Refreshed 1254x1254 Framed Gunsmith Icon .uasset
u.log("=== [4/4] Re-importing Refreshed Gunsmith Icon .uasset ===")
icon_png = PROJ / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\ue_g18_magazine_g18_drum_50.png"
assert icon_png.exists(), f"Missing icon PNG: {icon_png}"
ic = import_task(icon_png, "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", "ue_g18_magazine_g18_drum_50")
ic.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
ic.set_editor_property("srgb", True)
ic.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
ic.set_editor_property("never_stream", True)
persist(ic)
u.log("REIMPORTED_ICON_UASSET: ue_g18_magazine_g18_drum_50")

receipt = {"material_ps": ps_cnt, "mesh": rec_mesh, "icon": "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_g18_magazine_g18_drum_50"}
(PROD_ROOT / "step3_ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("G18_DRUM50_SCHEMEB_UE5_IMPORT_PASS")
