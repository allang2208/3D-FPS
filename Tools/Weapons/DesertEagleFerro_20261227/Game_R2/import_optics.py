# Ferro MK.IV, background UE asset authoring. No changes to the factory skeleton or shared attachments.
import os
import json
from pathlib import Path
import unreal as u

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Must run inside UnrealEditor-Cmd -run=pythonscript")


PROD_DIR=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R2'
TEX_SRC=PROD_DIR/'Textures'
FBX_SRC=PROD_DIR/'FBX'
ICON_SRC=PROD_DIR/'IconsOut'
PKG_ROOT='/Game/Weapons/DesertEagle/FerroMKIV_20261228'
PKG_TEX  = f"{PKG_ROOT}/Textures"
PKG_MAT  = f"{PKG_ROOT}/Materials"

E       = u.EditorAssetLibrary
AT      = u.AssetToolsHelpers.get_asset_tools()
L       = u.MaterialEditingLibrary
SK_SUB  = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)

DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
MI_BARESKIN_V10    = u.load_asset("/Game/Characters/ModularOutfit20260924/BareSkinV10/MI_BareSkinV10")
assert MI_BARESKIN_V10 is not None, "Missing MI_BareSkinV10!"


import sys,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from env import guide
def backup(pkg):
    path=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/(pkg[len('/Game/'):]+'.uasset')
    target=PROD_DIR/'Before'/path.name
    target.parent.mkdir(exist_ok=True)
    if path.exists() and not target.exists():shutil.copy2(path,target)
def import_tex(src_path: Path, dest_dir: str, dest_name: str, kind: str):
    assert src_path.is_file(), f"Missing texture {src_path}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(src_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    tex = u.load_asset(f"{dest_dir}/{dest_name}")
    assert isinstance(tex, u.Texture2D), f"Failed texture load {dest_dir}/{dest_name}"
    if kind == "BC":
        # Use TC_BC7 (high-precision 8-bit BC7) instead of blocky 4-bit DXT1 so fine display text and grip highlights stay razor-crisp!
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("never_stream", False)
    elif kind == "ORM":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("never_stream", False)
    elif kind == "N":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tex.set_editor_property("never_stream", False)
    elif kind == "UI":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("never_stream", True)
    assert E.save_loaded_asset(tex, False)
    return tex



def create_mi(name: str, bc_tex, orm_tex, n_tex, em_tex):
    full = f"{PKG_MAT}/{name}"
    if E.does_asset_exist(full):
        mi = u.load_asset(full)
    else:
        mi = AT.create_asset(name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi, m_master)
    L.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc_tex)
    L.set_material_instance_texture_parameter_value(mi, "ORMTex", orm_tex)
    L.set_material_instance_texture_parameter_value(mi, "NormalTex", n_tex)
    L.set_material_instance_texture_parameter_value(mi,"EmissionTex",em_tex)
    L.update_material_instance(mi)
    assert E.save_loaded_asset(mi, False)
    return mi




m_master=u.load_asset(PKG_MAT+'/M_DE50_Ferro_Master')
dark=u.load_asset(PKG_TEX+'/T_Ferro_Hardware_Emissive')
def tx(kind):
    name='T_HX10_DE_Saddle_'+kind
    return import_tex(TEX_SRC/(name+'.png'),PKG_TEX,name,'N' if kind=='N_DX' else kind)
adapter=create_mi('MI_HX10_DE_Saddle',tx('BC'),tx('ORM'),tx('N_DX'),dark)
SM_SUB=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
FBX_DIR=FBX_SRC
REV_TAG='Ferro_Game_R2'
def import_fitted_fbx(part_info: dict):
    fbx_path = FBX_DIR / part_info["fbx"]
    assert fbx_path.exists(), f"Missing FBX: {fbx_path}"
    ue_path = part_info["ue_path"]
    dest_dir, asset_name = ue_path.rsplit("/", 1)
    backup(ue_path)

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    sm_data = opts.static_mesh_import_data
    sm_data.set_editor_property("combine_meshes", True)
    sm_data.set_editor_property("auto_generate_collision", False)
    sm_data.set_editor_property("generate_lightmap_u_vs", False)
    sm_data.set_editor_property("remove_degenerates", False)
    sm_data.set_editor_property("build_nanite", False)
    sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sm = u.load_asset(ue_path)
    assert sm is not None, f"Failed importing FBX -> {ue_path}"

    # Preserve the original UE slot order including glass and reticle.
    want_slots = part_info["slots"]
    cur_mats = list(sm.static_materials)
    assert len(cur_mats) == len(want_slots), (
        f"Material slot mismatch on {ue_path}: imported {len(cur_mats)} ({[str(m.material_slot_name) for m in cur_mats]}) vs expected {len(want_slots)}"
    )
    for idx, sinfo in enumerate(want_slots):
        mat_obj = u.load_asset(sinfo["mat"])
        assert mat_obj is not None, f"Missing existing master material: {sinfo['mat']}"
        cur_mats[idx].set_editor_property("material_interface", mat_obj)
        cur_mats[idx].set_editor_property("material_slot_name", u.Name(sinfo["name"]))
    sm.set_editor_property("static_materials", cur_mats)

    # Non-Nanite, NoCollision, allow_cpu_access=False
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)

    # Set clean 3 explicit LODs matching existing HX10/RD01/NT4S/RL01/ext_mag attachments
    lods = [
        u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
        u.StaticMeshReductionSettings(percent_triangles=0.45, screen_size=0.25),
        u.StaticMeshReductionSettings(percent_triangles=0.22, screen_size=0.08),
    ]
    SM_SUB.set_lods_with_notification(
        sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True
    )
    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("remove_degenerates", False)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", False)
        SM_SUB.set_lod_build_settings(sm, li, cfg)

    # Remove stale sockets & author exact sockets from fitted_manifest.json
    for sname in list(part_info.get("sockets", {}).keys()):
        old_s = sm.find_socket(sname)
        if old_s:
            sm.remove_socket(old_s)
    for sname, sdata in part_info.get("sockets", {}).items():
        sock = u.StaticMeshSocket(sm)
        sock.set_editor_property("socket_name", u.Name(sname))
        loc = sdata["loc"]
        rot = sdata.get("rot", [0.0, 0.0, 0.0])
        sock.set_editor_property("relative_location", u.Vector(float(loc[0]), float(loc[1]), float(loc[2])))
        sock.set_editor_property("relative_rotation", u.Rotator(float(rot[0]), float(rot[1]), float(rot[2])))
        sock.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))
        sm.add_socket(sock)

    E.set_metadata_tag(sm, "DE50GunsmithRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed on {ue_path}"


    slots=[str(m.material_slot_name) for m in sm.static_materials]
    assert slots==[m['name'] for m in want_slots]
    sockets={}
    for n in part_info['sockets']:
        p=sm.find_socket(n).relative_location
        sockets[n]=[p.x,p.y,p.z]
    return dict(path=ue_path,lods=[sm.get_num_triangles(i) for i in range(sm.get_num_lods())],slots=slots,sockets=sockets)
report={}
for optic in ['hx10','rd01']:
    spec=guide['parts'][optic].copy()
    if optic=='hx10':
        spec['slots']=spec['slots']+[dict(name='M_HX10_DE_Saddle',mat=adapter.get_path_name())]
    report[optic]=import_fitted_fbx(spec)
    u.log('HX_PUBLISHED '+str(report[optic]))
    (PROD_DIR/'optics_import.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
