"""Step 5c (Game R3): Import ONLY standalone separated optic SM_SB2_MicroReflex_M1911
(3 explicit LODs, Non-Nanite, 0 collisions, clean 3 slots M_SB2_OpticHousing / M_SB2_OpticGlass / M_SB2_OpticReticle,
4 exact ballistic sockets SightRear / SightFront / SightUp / AimCenter).
Updates ue5_import_receipt.json cleanly!
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227")
OPTIC_MANIFEST = json.loads((PROD / "Game_R3" / "optic_manifest.json").read_text(encoding="utf-8"))
REC_PATH = PROD / "Game_R3" / "ue5_import_receipt.json"
receipt = json.loads(REC_PATH.read_text(encoding="utf-8"))

PKG_ROOT = "/Game/Weapons/M1911/SplitBolt_20261227"
PKG_MAT  = f"{PKG_ROOT}/Materials"
PKG_MESH = f"{PKG_ROOT}/Meshes"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

mi_main = u.load_asset(f"{PKG_MAT}/MI_SB2_MainBody_4K")
mog     = u.load_asset(f"{PKG_MAT}/M_SB2_OpticGlass")
mor     = u.load_asset(f"{PKG_MAT}/M_SB2_OpticReticle")
assert mi_main and mog and mor, "Missing optic materials!"

opt_name = OPTIC_MANIFEST["asset_name"]
opt_pkg = f"{PKG_MESH}/{opt_name}"
if E.does_asset_exist(opt_pkg):
    E.delete_asset(opt_pkg)

opt = u.FbxImportUI()
opt.automated_import_should_detect_type = False
opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
opt.import_mesh = True
opt.import_as_skeletal = False
opt.import_materials = False
opt.import_textures = False
opt.import_animations = False
opt.override_full_name = True
sd = opt.static_mesh_import_data
sd.combine_meshes = True
sd.auto_generate_collision = False
sd.remove_degenerates = False
sd.generate_lightmap_u_vs = False
sd.build_nanite = False
sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

lod_files = OPTIC_MANIFEST["lods"]
task = u.AssetImportTask()
task.filename = lod_files[0]["file"]
task.destination_path = PKG_MESH
task.destination_name = opt_name
task.automated = True
task.replace_existing = True
task.replace_existing_settings = True
task.save = False
task.options = opt
task.factory = u.FbxFactory()
AT.import_asset_tasks([task])

sm_opt = u.load_asset(opt_pkg)
assert isinstance(sm_opt, u.StaticMesh), opt_pkg

for j, lf in enumerate(lod_files[1:], 1):
    assert SM_SUB.import_lod(sm_opt, j, lf["file"]) == j, f"Optic LOD {j} import failed"
assert SM_SUB.set_lod_screen_sizes(sm_opt, [1.0, 0.08, 0.032]), "Optic LOD screen sizes failed"

# Match slots by canonical prefix (handles Blender .001 auto-suffix -> _001 cleanly) and normalize slot names!
CANONICAL = [
    ("M_SB2_OpticHousing", mi_main),
    ("M_SB2_OpticGlass",   mog),
    ("M_SB2_OpticReticle", mor),
]
s_mats = list(sm_opt.get_editor_property("static_materials"))
assert len(s_mats) == 3, f"Expected 3 slots on optic, got {len(s_mats)}"
for idx, smat in enumerate(s_mats):
    raw_name = str(smat.material_slot_name)
    matched = None
    for canon_name, mat_obj in CANONICAL:
        if raw_name == canon_name or raw_name.startswith(canon_name + "_"):
            matched = (canon_name, mat_obj)
            break
    assert matched is not None, f"Unexpected optic slot {raw_name}"
    smat.material_slot_name = matched[0]
    smat.material_interface = matched[1]
sm_opt.set_editor_property("static_materials", s_mats)

# Author all 4 exact ballistic sockets (SightRear, SightFront, SightUp, AimCenter)!
for sock_name, loc_cm in OPTIC_MANIFEST["sockets_ue_cm"].items():
    vec = u.Vector(float(loc_cm[0]), float(loc_cm[1]), float(loc_cm[2]))
    sock = sm_opt.find_socket(sock_name)
    if sock:
        sock.set_editor_property("relative_location", vec)
    else:
        sock = u.StaticMeshSocket(outer=sm_opt)
        sock.set_editor_property("socket_name", sock_name)
        sock.set_editor_property("relative_location", vec)
        sm_opt.add_socket(sock)

if SM_SUB.get_simple_collision_count(sm_opt) or SM_SUB.get_convex_collision_count(sm_opt):
    SM_SUB.remove_collisions(sm_opt)

sm_opt.modify()
assert E.save_loaded_asset(sm_opt, False)

receipt["optic"] = {
    "pkg": opt_pkg,
    "lods": int(SM_SUB.get_lod_count(sm_opt)),
    "lod_tris": [int(SM_SUB.get_number_verts(sm_opt, i)) for i in range(int(SM_SUB.get_lod_count(sm_opt)))],
    "slots": [str(m.material_slot_name) for m in sm_opt.get_editor_property("static_materials")],
    "slot_materials": [m.material_interface.get_path_name() for m in sm_opt.get_editor_property("static_materials")],
    "sockets": {k: list(v) for k, v in OPTIC_MANIFEST["sockets_ue_cm"].items()},
    "collisions": int(SM_SUB.get_simple_collision_count(sm_opt)) + int(SM_SUB.get_convex_collision_count(sm_opt)),
}
receipt["errors"] = [e for e in receipt.get("errors", []) if not e.startswith("Optic:")]
REC_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP5C_OPTIC_ONLY_OK {opt_pkg} lods={receipt['optic']['lods']} slots={receipt['optic']['slots']} errors={len(receipt['errors'])}")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
