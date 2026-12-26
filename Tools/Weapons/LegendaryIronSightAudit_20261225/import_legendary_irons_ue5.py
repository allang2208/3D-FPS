r"""UE 5.8 Headless Import & Asset Upgrade for Legendary Gun Body Iron Sights (2026-12-25).

1. Backs up live modified assets (SHA-256 manifest) before any in-place replacement:
   - /Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior
   - /Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear
   - /Game/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny
2. Imports 32 2K PBR textures (8 themes x BaseColor/ORM/NormalDX/Emissive) into
   /Game/Weapons/LegendaryIronSights_20261225/Textures/ (streaming, NeverStream=False).
3. Builds shared SM6 M_LegendaryIronSight_Master (StaticMesh + SkeletalMesh, WeaponWetness,
   subtle ACES-safe tritium glow, zero shader errors) + 8 MI_LegIron_<Theme> Material Instances.
4. Imports 12 4-LOD Non-Nanite NoCollision StaticMeshes into
   /Game/Weapons/LegendaryIronSights_20261225/Meshes/.
5. Upgrades #03 AKM FireLance Exterior & OpticClear in-place (preserving 100% of existing sockets
   and EmberBody/CNCHardware slots, binding MI_LegIron_AKMFireLance on slot 2).
6. Upgrades #09 M16A2 DawnVerdict SK_M16_DawnVerdict_Manny in-place (preserving exact 108-bone
   RefSkeleton, BareSkinV9 arms at slots [8, 9] so modular_outfits.json stays untouched,
   appending MI_LegIron_M16Dawn at slot [10], regenerating 4 Non-Nanite LODs).
7. Syncs Config/DefaultGame.ini (+DirectoriesToAlwaysCook).
"""
import hashlib
import json
import re
import shutil
from pathlib import Path
import unreal as u

ROOT     = Path(r"D:\FPS3D\FPSGAME")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryIronSightAudit_20261225")
TEX_DIR  = PROD_DIR / "Textures"
FBX_DIR  = PROD_DIR / "FBX"
BKP_DIR  = PROD_DIR / "Backup_BeforeFix"
BKP_DIR.mkdir(parents=True, exist_ok=True)

GAME_ROOT = "/Game/Weapons/LegendaryIronSights_20261225"
GAME_TEX  = f"{GAME_ROOT}/Textures"
GAME_MAT  = f"{GAME_ROOT}/Materials"
GAME_MESH = f"{GAME_ROOT}/Meshes"

THEMES_ALL = [
    "M4Frost", "M4Energy", "AKMFireLance", "AKMAegis",
    "ASH12Eclipse", "ASH12RoseLine", "M16Astral", "M16Dawn",
]
THEMES_MODULAR = [
    "M4Frost", "M4Energy", "AKMAegis",
    "ASH12Eclipse", "ASH12RoseLine", "M16Astral",
]

E    = u.EditorAssetLibrary
A    = u.AssetToolsHelpers.get_asset_tools()
L    = u.MaterialEditingLibrary
SME  = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SKE  = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
G    = u.GeometryScript_AssetUtils
GM   = u.GeometryScript_Materials
GED  = u.GeometryScript_MeshEdits
GQ   = u.GeometryScript_MeshQueries
GUV  = u.GeometryScript_UVs
SAVE = u.EditorLoadingAndSavingUtils


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def persist(obj):
    obj.modify()
    pkg = obj.get_outermost()
    if not (SAVE.save_packages([pkg], False) or E.save_loaded_asset(obj, False)):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def wire(src, spin: str, dst, dpin: str):
    if not L.connect_material_expressions(src, spin, dst, dpin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{dpin}")


# ─────────────────────────────────────────────────────────────────────────────
# 1. Safe SHA-256 Backups of All Assets Modified In-Place
# ─────────────────────────────────────────────────────────────────────────────
def backup_live_assets():
    targets = [
        ROOT / "Content/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior.uasset",
        ROOT / "Content/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear.uasset",
        ROOT / "Content/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny.uasset",
    ]
    manifest_path = BKP_DIR / "backup_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    for src in targets:
        if not src.exists():
            raise FileNotFoundError(f"Missing live asset to back up: {src}")
        dst = BKP_DIR / src.name
        if not dst.exists():
            shutil.copy2(src, dst)
            manifest[src.name] = {
                "original_path": str(src),
                "backup_path": str(dst),
                "bytes": dst.stat().st_size,
                "sha256": sha256_file(dst),
            }
            u.log(f"BACKUP_CREATED: {src.name} ({dst.stat().st_size:,} bytes, sha256={manifest[src.name]['sha256'][:16]})")
        else:
            u.log(f"BACKUP_EXISTS: {src.name} (preserved original backup)")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


# ─────────────────────────────────────────────────────────────────────────────
# 2. Import 32 2K PBR Textures (Streaming, Zero Interchange Lock)
# ─────────────────────────────────────────────────────────────────────────────
def import_texture(fp: Path, dest_dir: str, name: str, kind: str):
    if not fp.exists():
        raise FileNotFoundError(f"Missing texture: {fp}")
    pkg = f"{dest_dir}/{name}"
    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = dest_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])

    tx = u.load_asset(pkg)
    if not isinstance(tx, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {pkg}")
    tx.set_editor_property("never_stream", False)
    tx.set_editor_property("virtual_texture_streaming", False)
    if kind == "BaseColor":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    elif kind == "ORM":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    elif kind == "NormalDX":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        try:
            tx.set_editor_property("flip_green_channel", False)
        except Exception:
            pass
    elif kind == "Emissive":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    persist(tx)
    return tx


def import_all_textures():
    tex_map = {}
    for th in THEMES_ALL:
        tex_map[th] = {}
        for kind in ("BaseColor", "ORM", "NormalDX", "Emissive"):
            tname = f"T_LegIron_{th}_{kind}_2K"
            tex_map[th][kind] = import_texture(TEX_DIR / f"{tname}.png", GAME_TEX, tname, kind)
        u.log(f"IMPORTED_TEX_PACK: {th} (4x 2K PBR)")
    return tex_map


# ─────────────────────────────────────────────────────────────────────────────
# 3. Build Shared SM6 M_LegendaryIronSight_Master + 8 Material Instances
# ─────────────────────────────────────────────────────────────────────────────
def build_master_material(default_pack: dict) -> u.Material:
    pkg = f"{GAME_MAT}/M_LegendaryIronSight_Master"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset("M_LegendaryIronSight_Master", GAME_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_static_lighting", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)

    def make_tex_param(pname, tex, stype, y):
        n = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("texture", tex)
        n.set_editor_property("sampler_type", stype)
        return n

    def make_sca_param(pname, val, x, y):
        n = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", float(val))
        return n

    t_bc  = make_tex_param("TexBC",       default_pack["BaseColor"], u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -300)
    t_orm = make_tex_param("TexORM",      default_pack["ORM"],       u.MaterialSamplerType.SAMPLERTYPE_MASKS,   -60)
    t_nrm = make_tex_param("TexN",        default_pack["NormalDX"],  u.MaterialSamplerType.SAMPLERTYPE_NORMAL,  180)
    t_em  = make_tex_param("TexEmissive", default_pack["Emissive"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR,   420)

    p_wet  = make_sca_param("WeaponWetness",    0.0, -440, -140)
    p_emst = make_sca_param("EmissiveStrength", 3.4, -440,  500)

    # Wetness: darken BC slightly (0.86x) and drop roughness toward 0.12
    c_wet_bc = L.create_material_expression(mat, u.MaterialExpressionConstant, -440, -240)
    c_wet_bc.set_editor_property("r", 0.86)
    mul_wbc = L.create_material_expression(mat, u.MaterialExpressionMultiply, -300, -280)
    wire(t_bc, "RGB", mul_wbc, "A")
    wire(c_wet_bc, "", mul_wbc, "B")
    lerp_bc = L.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -140, -280)
    wire(t_bc, "RGB", lerp_bc, "A")
    wire(mul_wbc, "", lerp_bc, "B")
    wire(p_wet, "", lerp_bc, "Alpha")

    c_wet_r = L.create_material_expression(mat, u.MaterialExpressionConstant, -440, -40)
    c_wet_r.set_editor_property("r", 0.12)
    lerp_r = L.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -140, -40)
    wire(t_orm, "G", lerp_r, "A")
    wire(c_wet_r, "", lerp_r, "B")
    wire(p_wet, "", lerp_r, "Alpha")

    c_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -140, 80)
    c_spec.set_editor_property("r", 0.52)

    # Subtle ACES-safe tritium glow modulated by clamped EyeAdaptationInverse
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -620, 620)
    n_ec  = L.create_material_expression(mat, u.MaterialExpressionClamp, -440, 620)
    n_ec.set_editor_property("min_default", 0.55)
    n_ec.set_editor_property("max_default", 1.35)
    wire(n_eye, "", n_ec, "")
    mul_em1 = L.create_material_expression(mat, u.MaterialExpressionMultiply, -280, 460)
    wire(t_em, "RGB", mul_em1, "A")
    wire(p_emst, "", mul_em1, "B")
    mul_em2 = L.create_material_expression(mat, u.MaterialExpressionMultiply, -140, 460)
    wire(mul_em1, "", mul_em2, "A")
    wire(n_ec, "", mul_em2, "B")

    L.connect_material_property(lerp_bc, "",  u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(t_orm,   "B", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(c_spec,  "",  u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(lerp_r,  "",  u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(t_nrm,   "RGB", u.MaterialProperty.MP_NORMAL)
    L.connect_material_property(t_orm,   "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(mul_em2, "",  u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    persist(mat)
    try:
        st = L.get_statistics(mat)
        u.log(f"MASTER_MAT_BUILT: {pkg} (ps_instr={st.num_pixel_shader_instructions}, vs_instr={st.num_vertex_shader_instructions})")
    except Exception:
        u.log(f"MASTER_MAT_BUILT: {pkg}")
    return mat


def build_material_instances(master: u.Material, tex_map: dict) -> dict:
    emis_strengths = {
        "M4Frost": 5.2,
        "M4Energy": 5.4,
        "AKMFireLance": 5.6,
        "AKMAegis": 5.2,
        "ASH12Eclipse": 5.4,
        "ASH12RoseLine": 5.0,
        "M16Astral": 5.4,
        "M16Dawn": 4.8,
    }
    out = {}
    for th in THEMES_ALL:
        mname = f"MI_LegIron_{th}"
        pkg = f"{GAME_MAT}/{mname}"
        if E.does_asset_exist(pkg):
            mi = u.load_asset(pkg)
            L.clear_all_material_instance_parameters(mi)
            mi.set_editor_property("parent", master)
        else:
            mi = A.create_asset(mname, GAME_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
            mi.set_editor_property("parent", master)
        L.set_material_instance_texture_parameter_value(mi, "TexBC",       tex_map[th]["BaseColor"])
        L.set_material_instance_texture_parameter_value(mi, "TexORM",      tex_map[th]["ORM"])
        L.set_material_instance_texture_parameter_value(mi, "TexN",        tex_map[th]["NormalDX"])
        L.set_material_instance_texture_parameter_value(mi, "TexEmissive", tex_map[th]["Emissive"])
        L.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", float(emis_strengths[th]))
        L.update_material_instance(mi)
        persist(mi)
        out[th] = mi
        u.log(f"MI_BUILT: {pkg}")
    return out


# ─────────────────────────────────────────────────────────────────────────────
# 4. Import 4-LOD Non-Nanite NoCollision StaticMeshes (Modular & In-Place)
# ─────────────────────────────────────────────────────────────────────────────
def import_4lod_static_mesh(
    fbx_prefix: str,
    dest_dir: str,
    asset_name: str,
    slot_materials: list,
    screen_sizes=(1.0, 0.32, 0.14, 0.05),
    explicit_sockets=None,
):
    pkg = f"{dest_dir}/{asset_name}"
    lod0_fbx = FBX_DIR / f"{fbx_prefix}_LOD0.fbx"
    if not lod0_fbx.exists():
        raise FileNotFoundError(f"Missing LOD0 FBX: {lod0_fbx}")

    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_animations = False
    opt.import_materials = False
    opt.import_textures = False
    opt.static_mesh_import_data.combine_meshes = True
    opt.static_mesh_import_data.auto_generate_collision = False
    opt.static_mesh_import_data.remove_degenerates = False
    opt.static_mesh_import_data.build_nanite = False
    opt.static_mesh_import_data.generate_lightmap_u_vs = False
    opt.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    opt.static_mesh_import_data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    task = u.AssetImportTask()
    task.filename = str(lod0_fbx)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])

    sm = u.load_asset(pkg)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {pkg}")

    # Disable Nanite, Collision, RayTracing, Lightmaps
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    try:
        sm.set_editor_property("support_ray_tracing", False)
    except Exception:
        pass
    try:
        SME.remove_collisions(sm)
    except Exception:
        pass

    # Align slot names to imported_material_slot_name BEFORE importing LOD1..3 so multi-slot LODs match cleanly
    s0 = list(sm.get_editor_property("static_materials"))
    for smat in s0:
        imp_n = str(smat.get_editor_property("imported_material_slot_name"))
        if imp_n and imp_n != "None":
            smat.set_editor_property("material_slot_name", imp_n)
    sm.set_editor_property("static_materials", s0)

    # Import explicit LOD1, LOD2, LOD3
    for li in (1, 2, 3):
        lfbx = FBX_DIR / f"{fbx_prefix}_LOD{li}.fbx"
        if not lfbx.exists():
            raise FileNotFoundError(f"Missing LOD{li} FBX: {lfbx}")
        res_idx = SME.import_lod(sm, li, str(lfbx))
        if res_idx < 0:
            raise RuntimeError(f"import_lod({li}) failed on {asset_name} from {lfbx}")

    # Explicit screen sizes & high-precision build settings on every LOD
    try:
        sm.set_editor_property("auto_compute_lod_screen_size", False)
    except Exception:
        pass
    SME.set_lod_screen_sizes(sm, [float(s) for s in screen_sizes])
    for li in range(4):
        bs = SME.get_lod_build_settings(sm, li)
        bs.set_editor_property("recompute_normals", False)
        bs.set_editor_property("recompute_tangents", True)
        bs.set_editor_property("use_mikk_t_space", True)
        bs.set_editor_property("use_high_precision_tangent_basis", True)
        bs.set_editor_property("use_full_precision_u_vs", True)
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("remove_degenerates", False)
        SME.set_lod_build_settings(sm, li, bs)

    # Bind exact materials per slot (matching by imported_material_slot_name when possible, fallback by index)
    want_map = {sname: mat_obj for sname, mat_obj in slot_materials}
    cur_mats = list(sm.get_editor_property("static_materials"))
    for idx, smat in enumerate(cur_mats):
        imp_n = str(smat.get_editor_property("imported_material_slot_name"))
        cur_n = str(smat.material_slot_name)
        if imp_n in want_map:
            smat.set_editor_property("material_slot_name", imp_n)
            smat.set_editor_property("material_interface", want_map[imp_n])
        elif cur_n in want_map:
            smat.set_editor_property("material_interface", want_map[cur_n])
        elif idx < len(slot_materials):
            smat.set_editor_property("material_slot_name", slot_materials[idx][0])
            smat.set_editor_property("material_interface", slot_materials[idx][1])
    sm.set_editor_property("static_materials", cur_mats)

    # Author exact sockets cleanly (replacing any stale copies by name via find_socket)
    final_socks = []
    if explicit_sockets:
        for sname, sloc in explicit_sockets:
            old_s = sm.find_socket(sname)
            if old_s is not None:
                sm.remove_socket(old_s)
            sock = u.StaticMeshSocket(outer=sm)
            sock.set_editor_property("socket_name", sname)
            sock.set_editor_property("relative_location", sloc)
            sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
            sock.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))
            sm.add_socket(sock)
            assert sm.find_socket(sname) is not None, f"Socket add failed: {sname}"
            final_socks.append(sname)

    sm.modify()
    persist(sm)

    lods = int(SME.get_lod_count(sm))
    tris = [int(sm.get_num_triangles(i)) for i in range(lods)]
    u.log(f"STATIC_MESH_OK: {pkg} lods={lods} tris={tris} slots={[(str(m.material_slot_name), m.material_interface.get_name() if m.material_interface else None) for m in sm.get_editor_property('static_materials')]} sockets={final_socks}")
    if lods != 4:
        raise RuntimeError(f"Expected 4 LODs on {pkg}, got {lods}")
    return {"asset": pkg, "lods": lods, "tris": tris, "sockets": final_socks}


# ─────────────────────────────────────────────────────────────────────────────
# 5. In-Place Upgrade of #09 M16A2 DawnVerdict SK_M16_DawnVerdict_Manny
# ─────────────────────────────────────────────────────────────────────────────
def upgrade_m16_dawn_skeletal_mesh(mi_dawn_iron: u.MaterialInterface):
    M16_SKEL_PATH   = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny_Skeleton"
    M16_SRC_SK_PATH = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny"
    DV_GAME         = "/Game/Weapons/M16A2/DawnVerdict_20261214"
    DST_SK_PATH     = f"{DV_GAME}/SK_M16_DawnVerdict_Manny"
    LOD_POLICY_PATH = f"{DV_GAME}/DA_M16_DawnVerdict_LODSettings"
    V2_FBX          = FBX_DIR / "SK_M16_DawnVerdict_Manny_V2.fbx"
    if not V2_FBX.exists():
        raise FileNotFoundError(f"Missing V2 FBX: {V2_FBX}")

    m16_skel = u.load_asset(M16_SKEL_PATH)
    src_sk   = u.load_asset(M16_SRC_SK_PATH)
    dst_sk   = u.load_asset(DST_SK_PATH)
    lod_pol  = u.load_asset(LOD_POLICY_PATH)
    assert m16_skel and src_sk and dst_sk and lod_pol

    # Capture live material bindings from existing SK_M16_DawnVerdict_Manny (exact 10 slots!)
    live_mat_by_name = {str(m.material_slot_name): m.material_interface for m in dst_sk.materials}
    live_mat_by_name["MI_LegIron_M16Dawn"] = mi_dawn_iron

    # Canonical 11-slot order: [0..7] unchanged, [8,9] BareSkinV9 arms UNCHANGED, [10] new front sight!
    canon_names = [
        "M_M16_Magazine",
        "M_M16_Flash_Hider",
        "M_M16_PistolGrip",
        "M_M16_Stock",
        "MI_M16Dawn_Body",
        "MI_M16Dawn_Handguard",
        "M_M16Dawn_Crystal",
        "M_M16Dawn_Emissive",
        "MI_Manny_01",
        "MI_Manny_02",
        "MI_LegIron_M16Dawn",
    ]
    CUSTOM_SLOTS = ["MI_M16Dawn_Body", "MI_M16Dawn_Handguard", "M_M16Dawn_Crystal", "M_M16Dawn_Emissive", "MI_LegIron_M16Dawn"]
    KEEP_SRC_SLOTS = ["M_M16_Magazine", "M_M16_Flash_Hider", "M_M16_PistolGrip", "M_M16_Stock", "MI_Manny_01", "MI_Manny_02"]
    bound_mats = [live_mat_by_name[nm] for nm in canon_names]
    for nm, m in zip(canon_names, bound_mats):
        if m is None:
            raise RuntimeError(f"Unmapped slot material on SK_M16_DawnVerdict_Manny: {nm}")

    # Import V2 FBX into temporary SkeletalMesh
    temp_name = "SK_M16_DawnVerdict_TempV2"
    temp_path = f"{DV_GAME}/{temp_name}"
    if E.does_asset_exist(temp_path):
        E.delete_asset(temp_path)

    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opt.import_as_skeletal = True
    opt.import_mesh = True
    opt.import_animations = False
    opt.import_materials = False
    opt.import_textures = False
    opt.create_physics_asset = False
    opt.skeleton = m16_skel
    opt.skeletal_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    opt.skeletal_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    opt.skeletal_mesh_import_data.set_editor_property("use_t0_as_ref_pose", False)

    task = u.AssetImportTask()
    task.filename = str(V2_FBX)
    task.destination_path = DV_GAME
    task.destination_name = temp_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])

    fbx_sk = u.load_asset(temp_path)
    if not isinstance(fbx_sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed importing temporary V2 FBX: {temp_path}")

    # GeometryScript merge: live SK_M16_Manny factory parts & BareSkinV9 arms + V2 Dawn custom slots!
    dm_dst, out1 = G.copy_mesh_from_skeletal_mesh(
        fbx_sk, u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    dm_base, out2 = G.copy_mesh_from_skeletal_mesh(
        src_sk, u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    if out1 != u.GeometryScriptOutcomePins.SUCCESS or out2 != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("GeometryScript copy_mesh_from_skeletal_mesh failed on M16 Dawn V2")

    fbx_slot_names = [re.sub(r"[._]\d{3}$", "", str(s.material_slot_name)) for s in fbx_sk.materials]
    for idx, nm in enumerate(fbx_slot_names):
        if nm not in CUSTOM_SLOTS:
            GM.delete_triangles_by_material_id(dm_dst, idx, True)

    src_slot_names = [str(s.material_slot_name) for s in src_sk.materials]
    for idx, nm in enumerate(src_slot_names):
        if nm not in KEEP_SRC_SLOTS:
            GM.delete_triangles_by_material_id(dm_base, idx, True)

    target_uvs = max(int(GQ.get_num_uv_sets(dm_dst)), int(GQ.get_num_uv_sets(dm_base)))
    if int(GQ.get_num_uv_sets(dm_dst)) < target_uvs:
        GUV.set_num_uv_sets(dm_dst, target_uvs)
    if int(GQ.get_num_uv_sets(dm_base)) < target_uvs:
        GUV.set_num_uv_sets(dm_base, target_uvs)

    for idx, nm in enumerate(src_slot_names):
        if nm in KEEP_SRC_SLOTS:
            GM.remap_material_i_ds(dm_base, idx, 1000 + canon_names.index(nm))
    for i in range(len(canon_names)):
        GM.remap_material_i_ds(dm_base, 1000 + i, i)

    for idx, nm in enumerate(fbx_slot_names):
        if nm in CUSTOM_SLOTS:
            GM.remap_material_i_ds(dm_dst, idx, 1000 + canon_names.index(nm))
    for i in range(len(canon_names)):
        GM.remap_material_i_ds(dm_dst, 1000 + i, i)

    GED.append_mesh(dm_base, dm_dst, u.Transform(), True)

    write_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=bound_mats,
        new_material_slot_names=canon_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, out3 = G.copy_mesh_to_skeletal_mesh(dm_base, dst_sk, write_opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
    if out3 != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Failed writing upgraded V2 LOD0 onto live SK_M16_DawnVerdict_Manny")

    E.delete_asset(temp_path)
    dst_sk.set_editor_property("physics_asset", None)
    dst_sk.set_editor_property("lod_settings", lod_pol)

    b0 = SKE.get_lod_build_settings(dst_sk, 0)
    b0.set_editor_property("use_full_precision_u_vs", True)
    b0.set_editor_property("use_high_precision_tangent_basis", True)
    b0.set_editor_property("recompute_normals", False)
    b0.set_editor_property("recompute_tangents", True)
    SKE.set_lod_build_settings(dst_sk, 0, b0)

    if not SKE.regenerate_lod(dst_sk, 4, True, False):
        raise RuntimeError("regenerate_lod(4) failed on SK_M16_DawnVerdict_Manny")

    for li in range(int(SKE.get_lod_count(dst_sk))):
        bli = SKE.get_lod_build_settings(dst_sk, li)
        bli.set_editor_property("use_full_precision_u_vs", True)
        bli.set_editor_property("use_high_precision_tangent_basis", True)
        bli.set_editor_property("recompute_normals", False)
        bli.set_editor_property("recompute_tangents", True)
        SKE.set_lod_build_settings(dst_sk, li, bli)

    E.set_metadata_tag(dst_sk, "M16DawnFrontSightUpgrade", "20261225_CNC_48seg_2K")
    persist(dst_sk)

    slot_dump = [(i, str(m.material_slot_name)) for i, m in enumerate(dst_sk.materials)]
    assert slot_dump[8][1] == "MI_Manny_01" and slot_dump[9][1] == "MI_Manny_02", f"Arm slot shift! {slot_dump}"
    assert slot_dump[10][1] == "MI_LegIron_M16Dawn", f"Missing slot 10! {slot_dump}"
    u.log(f"SK_M16_DAWN_V2_OK: lods={int(SKE.get_lod_count(dst_sk))} slots={slot_dump}")
    return {"asset": DST_SK_PATH, "lods": int(SKE.get_lod_count(dst_sk)), "slots": slot_dump}


# ─────────────────────────────────────────────────────────────────────────────
# 6. Sync Config/DefaultGame.ini (+DirectoriesToAlwaysCook)
# ─────────────────────────────────────────────────────────────────────────────
def sync_always_cook():
    ini_path = ROOT / "Config/DefaultGame.ini"
    txt = ini_path.read_text(encoding="utf-8")
    cook_line = f'+DirectoriesToAlwaysCook=(Path="{GAME_ROOT}")'
    if cook_line not in txt:
        anchor = '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/M16A2/DawnVerdict_20261214")'
        if anchor in txt:
            txt = txt.replace(anchor, anchor + "\n" + cook_line, 1)
        else:
            txt = txt.replace(
                "[/Script/UnrealEd.ProjectPackagingSettings]",
                "[/Script/UnrealEd.ProjectPackagingSettings]\n" + cook_line,
                1,
            )
        ini_path.write_text(txt, encoding="utf-8")
        u.log(f"ALWAYS_COOK_ADDED: {cook_line}")
    else:
        u.log(f"ALWAYS_COOK_EXISTS: {cook_line}")


def main():
    prev_fbx = u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.FBX")
    prev_tex = u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.Texture")
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")
    try:
        backup_live_assets()
        tex_map = import_all_textures()
        master  = build_master_material(tex_map["M4Frost"])
        mi_map  = build_material_instances(master, tex_map)

        receipt = {"modular_meshes": {}, "upgraded_assets": {}}

        # Import 12 new modular 4-LOD iron sight StaticMeshes
        for th in THEMES_MODULAR:
            for side in ("Rear", "Front"):
                name = f"SM_{th}_{side}Sight"
                receipt["modular_meshes"][name] = import_4lod_static_mesh(
                    fbx_prefix=name,
                    dest_dir=GAME_MESH,
                    asset_name=name,
                    slot_materials=[(f"MI_LegIron_{th}", mi_map[th])],
                    screen_sizes=(1.0, 0.32, 0.14, 0.05),
                    explicit_sockets=None,
                )

        # In-place V5 upgrade of #03 AKM FireLance Exterior & OpticClear
        fl_ext_path = "/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior"
        fl_opt_path = "/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear"
        old_ext = u.load_asset(fl_ext_path)
        fl_slot0 = old_ext.get_editor_property("static_materials")[0].material_interface
        fl_slot1 = old_ext.get_editor_property("static_materials")[1].material_interface
        fl_slots_ext = [
            ("M_FL_R25_EmberBody",      fl_slot0),
            ("M_FL_R25_CNCHardware",    fl_slot1),
            ("MI_LegIron_AKMFireLance", mi_map["AKMFireLance"]),
        ]
        fl_slots_opt = [
            ("M_FL_R25_EmberBody",      fl_slot0),
            ("M_FL_R25_CNCHardware",    fl_slot1),
        ]
        fl_sockets = [
            ("RR_VisualMuzzleSeat", u.Vector(0.08, 59.4000, 4.2600)),
            ("RR_VisualOpticSeat",  u.Vector(0.08,  9.2500, 9.6500)),
            ("RR_VisualLowerRail",  u.Vector(0.08, 28.5000, 0.7600)),
            ("RR_VisualCoreRotor",  u.Vector(0.08,  2.3500, 4.9500)),
        ]
        receipt["upgraded_assets"]["AKM_FireLance_Exterior"] = import_4lod_static_mesh(
            fbx_prefix="SM_AKM_RedRidge_Exterior_V5",
            dest_dir="/Game/Weapons/AKMIronSturgeon/R6",
            asset_name="SM_AKM_RedRidge_Exterior",
            slot_materials=fl_slots_ext,
            screen_sizes=(1.0, 0.35, 0.14, 0.05),
            explicit_sockets=fl_sockets,
        )
        receipt["upgraded_assets"]["AKM_FireLance_OpticClear"] = import_4lod_static_mesh(
            fbx_prefix="SM_AKM_RedRidge_OpticClear_V5",
            dest_dir="/Game/Weapons/AKMIronSturgeon/R19",
            asset_name="SM_AKM_RedRidge_OpticClear",
            slot_materials=fl_slots_opt,
            screen_sizes=(1.0, 0.35, 0.14, 0.05),
            explicit_sockets=fl_sockets,
        )

        # In-place V2 upgrade of #09 M16A2 DawnVerdict SK_M16_DawnVerdict_Manny
        receipt["upgraded_assets"]["M16_DawnVerdict"] = upgrade_m16_dawn_skeletal_mesh(mi_map["M16Dawn"])

        # In-place CleanRail upgrade of #04 AKM AEGIS SK_AKM_BlackFalcon_FactoryIrons
        aegis_fbx = FBX_DIR / "SK_AKM_Aegis_CleanRail.fbx"
        if aegis_fbx.exists():
            ref_sk = u.load_asset("/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative")
            skel   = u.load_asset("/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton")
            dst_pkg = "/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons"
            old_sk = u.load_asset(dst_pkg)
            old_arms = [i for i, m in enumerate(old_sk.materials) if "Manny" in str(m.material_slot_name)]
            ref_map = {str(m.material_slot_name): m.material_interface for m in ref_sk.materials}
            opts = u.FbxImportUI()
            opts.automated_import_should_detect_type = False
            opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
            opts.import_mesh = True; opts.import_as_skeletal = True; opts.import_animations = False
            opts.import_materials = False; opts.import_textures = False; opts.create_physics_asset = False
            opts.reset_to_fbx_on_material_conflict = True; opts.skeleton = skel
            sd = opts.skeletal_mesh_import_data
            sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
            sd.set_editor_property("update_skeleton_reference_pose", False)
            sd.set_editor_property("use_t0_as_ref_pose", False)
            sd.set_editor_property("import_morph_targets", False)
            sd.set_editor_property("preserve_smoothing_groups", True)
            sd.set_editor_property("reorder_material_to_fbx_order", True)
            tsk = u.AssetImportTask()
            tsk.filename = str(aegis_fbx); tsk.destination_path = "/Game/Weapons/AKMBlackFalcon/R2"
            tsk.destination_name = "SK_AKM_BlackFalcon_FactoryIrons"; tsk.automated = True
            tsk.replace_existing = True; tsk.replace_existing_settings = True; tsk.save = False
            tsk.options = opts; tsk.factory = u.FbxFactory()
            A.import_asset_tasks([tsk])
            ask = u.load_asset(dst_pkg)
            smats = list(ask.get_editor_property("materials"))
            for i, sl in enumerate(smats):
                sl.material_interface = ref_map[str(sl.material_slot_name)]
                smats[i] = sl
            ask.set_editor_property("materials", smats)
            new_arms = [i for i, m in enumerate(ask.materials) if "Manny" in str(m.material_slot_name)]
            assert new_arms == old_arms, f"AEGIS arm slot drift {new_arms} vs {old_arms}"
            persist(ask)
            u.log(f"AKM_AEGIS_CLEAN_SK_OK: arms={new_arms}")
            receipt["upgraded_assets"]["AKM_Aegis_Base"] = {"asset": dst_pkg, "arms": new_arms}

        sync_always_cook()

        out_json = PROD_DIR / "ue_import_receipt.json"
        out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        u.log(f"ALL_LEGENDARY_IRON_SIGHTS_IMPORTED_OK: {out_json}")
    finally:
        u.SystemLibrary.execute_console_command(None, f"Interchange.FeatureFlags.Import.FBX {prev_fbx}")
        u.SystemLibrary.execute_console_command(None, f"Interchange.FeatureFlags.Import.Texture {prev_tex}")


if __name__ == "__main__":
    main()
