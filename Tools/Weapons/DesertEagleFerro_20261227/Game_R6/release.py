# Ferro MK.IV, background UE asset authoring. No changes to the factory skeleton or shared attachments.
import os
import json
from pathlib import Path
import unreal as u

# Fail before opening assets on an unqueued launch. The outer runner owns the wait.
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Must run inside UnrealEditor-Cmd -run=pythonscript")


PROD_DIR=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R6/F'
TEX_SRC=PROD_DIR/'Textures'
FBX_SRC=PROD_DIR/'FBX_Published'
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
from counts import read
def table(name):
    return json.loads((PROD_DIR/name).read_text('utf8'))
previous=table('../original.json')
fbx_meta=table('blender_bake_transplant_receipt.json')
def path_for(pkg):
    return Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/(pkg[6:]+'.uasset')
def backup(pkg):
    path=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/(pkg[len('/Game/'):]+'.uasset')
    target=PROD_DIR/'Before'/path.name
    target.parent.mkdir(exist_ok=True)
    if path.exists() and not target.exists():shutil.copy2(path,target)

mi_body=u.load_asset(PKG_MAT+'/MI_DE50_Ferro_Shell')
mi_mag=u.load_asset(PKG_MAT+'/MI_DE50_Ferro_Hardware')
SK_SPECS = [
    (
        "SK_DE50_Ferro_Manny",
        "/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny",
        "/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny_Skeleton",
        93,
        [
            ("M_DE50_Manny_UpperArm",  MI_BARESKIN_V10),
            ("M_DE50_Manny_Forearm",   MI_BARESKIN_V10),
            ("M_DE50_Manny_Hand",      MI_BARESKIN_V10),
            ("M_DE50_Ferro_Shell",       mi_body),
            ("M_DE50_Ferro_Hardware",       mi_mag),
            ("M_DE50_Magazine",        mi_mag),
            ("M_DE50_ReserveMagazine", mi_mag),
        ],
    ),
    (
        "SK_Dual_DE50_Ferro_r",
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r",
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r_Skeleton",
        11,
        [
            ("M_DE50_Manny_UpperArm", MI_BARESKIN_V10),
            ("M_DE50_Manny_Forearm",  MI_BARESKIN_V10),
            ("M_DE50_Manny_Hand",     MI_BARESKIN_V10),
            ("M_DE50_Ferro_Shell",      mi_body),
            ("M_DE50_Ferro_Hardware",      mi_mag),
            ("M_DE50_Magazine",       mi_mag),
        ],
    ),
    (
        "SK_Dual_DE50_Ferro_l",
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l",
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l_Skeleton",
        11,
        [
            ("M_DE50_Manny_UpperArm", MI_BARESKIN_V10),
            ("M_DE50_Manny_Forearm",  MI_BARESKIN_V10),
            ("M_DE50_Manny_Hand",     MI_BARESKIN_V10),
            ("M_DE50_Ferro_Shell",      mi_body),
            ("M_DE50_Ferro_Hardware",      mi_mag),
            ("M_DE50_Magazine",       mi_mag),
        ],
    ),
]

for name,*_ in SK_SPECS:
    pkg=PKG_ROOT+'/'+name
    if not path_for(pkg).is_file():raise RuntimeError(pkg)
    backup(pkg)
    if not (FBX_SRC/(name+'.fbx')).is_file():raise RuntimeError(name)
pending=[]
receipt = {"rev": "DesertEagleFerro_20261227/Game_R6", "skeletal": {}, "materials": [], "icons": []}
for dest_name, ref_sk_path, skel_path, exp_morphs, slot_spec in SK_SPECS[1:]+SK_SPECS[:1]:
    fbx_file = FBX_SRC / f"{dest_name}.fbx"
    assert fbx_file.is_file(), f"Missing {fbx_file}"
    ref_sk = u.load_asset(ref_sk_path)
    skel   = u.load_asset(skel_path)
    assert ref_sk and skel, f"Missing ref_sk or skel for {dest_name}"

    dest_pkg = f"{PKG_ROOT}/{dest_name}"


    backup(dest_pkg)
    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    s_opt = opts.skeletal_mesh_import_data
    s_opt.set_editor_property("import_morph_targets", True)
    s_opt.set_editor_property("update_skeleton_reference_pose", False)
    s_opt.set_editor_property("preserve_smoothing_groups", True)
    s_opt.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_file))
    task.set_editor_property("destination_path", PKG_ROOT)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(dest_pkg)
    assert isinstance(sk, u.SkeletalMesh), f"Failed load {dest_pkg}"

    # Copy exact LODSettings, PhysicsAsset, PostProcessAnimBP & Bounds extensions from live reference!
    ref_lod = ref_sk.get_editor_property("lod_settings")
    sk.set_editor_property("lod_settings", ref_lod or DEFAULT_WEAPON_LOD)
    if ref_sk.get_editor_property("physics_asset") is not None:
        sk.set_editor_property("physics_asset", ref_sk.get_editor_property("physics_asset"))
    if ref_sk.get_editor_property("post_process_anim_blueprint") is not None:
        sk.set_editor_property("post_process_anim_blueprint", ref_sk.get_editor_property("post_process_anim_blueprint"))
    sk.set_editor_property("positive_bounds_extension", ref_sk.get_editor_property("positive_bounds_extension"))
    sk.set_editor_property("negative_bounds_extension", ref_sk.get_editor_property("negative_bounds_extension"))

    mats = list(sk.materials)
    assert len(mats) == len(slot_spec), f"{dest_name} slot count {len(mats)} != {len(slot_spec)}"
    for i, m in enumerate(mats):
        sn = str(m.material_slot_name)
        mi = dict(slot_spec)[sn]
        mats[i].material_slot_name = u.Name(sn)
        mats[i].material_interface = mi
    sk.materials = mats

    if SK_SUB.get_lod_count(sk)<4 and not SK_SUB.regenerate_lod(sk,4,True,False):
        raise RuntimeError('LOD rebuild failed '+dest_name)

    assert sk.skeleton==skel
    assert len(sk.get_all_morph_target_names())==exp_morphs
    info=read(sk)
    original=previous[dest_name]
    for k in ['materials','skeleton','morphs','policy']:
        if info[k]!=original[k]:raise RuntimeError('Changed '+k+' on '+dest_name+' '+str(info[k])[:200])
    if len(info['lods'])==4 and any(a['tri']>=b['tri'] for a,b in zip(info['lods'][1:],original['lods'][1:])):
        if not SK_SUB.regenerate_lod(sk,4,True,False):
            raise RuntimeError('LOD rebuild failed '+dest_name)
        info=read(sk)
    if len(info['lods'])!=4 or abs(info['lods'][0]['tri']-fbx_meta[dest_name]['tris'])>24:
        raise RuntimeError('Unexpected rendered triangle count '+dest_name+' '+str(info['lods']))
    for slot in (0,1,2,5,6):
        if info['lods'][0]['by_slot'].get(slot)!=original['lods'][0]['by_slot'].get(str(slot)):
            raise RuntimeError('Factory section changed '+dest_name+' '+str(slot))
    pending.append((sk,dest_pkg,info))


    targets=[str(v) for v in sk.get_all_morph_target_names()]
    receipt['skeletal'][dest_name]=dict(lods=SK_SUB.get_lod_count(sk),slots=[str(m.material_slot_name) for m in mats],morph_count=len(targets),mounts=[n for n in targets if 'Seat_' in n])
    u.log('FERRO_READY '+dest_name+' '+str(receipt['skeletal'][dest_name]))
    receipt['materials']=[m.get_path_name() for m in [mi_body,mi_mag]]

for sk,pkg,record in pending:
    target=path_for(pkg)
    if target.read_bytes()!=(PROD_DIR/'Before'/target.name).read_bytes():
        raise RuntimeError('Concurrent change to '+pkg)
for sk,pkg,record in pending:
    if not E.save_loaded_asset(sk, False):raise RuntimeError('Save failed '+pkg)
    receipt['skeletal'][sk.get_name()]['saved']=record
    u.log('FERRO_SAVED '+pkg+' '+str([v['tri'] for v in record['lods']]))
    (PROD_DIR/'published.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
