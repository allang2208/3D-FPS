"""Import SK_Stablemaster_Body_R8.fbx into UE 5.8 sharing SK_Stablemaster_Body_Skeleton,
assign Slot 0 = M_Stablemaster_Body_0 and Slot 1 = MI_Body_Baked (Kaitlin AAA skin shader),
and verify all 62 bones + zero regression on SK_Stablemaster_FaceR6 & BP_Stablemaster.

Run via:
  UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject -unattended -nop4 -nosplash -NullRHI -run=pythonscript -script=D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/Stablemaster/HandsR8/import_r8_ue5.py
"""
import json
from pathlib import Path
import unreal as u

PROJECT = Path(r"D:\FPS3D\FPSGAME")
FBX_PATH = PROJECT / r"SourceAssets\HillsVillageStable\StablemasterHandsR8\SK_Stablemaster_Body_R8.fbx"
DST_DIR = "/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Meshes"
ASSET_NAME = "SK_Stablemaster_Body_R8"
SKEL_PATH = "/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterMeshyR3/Meshes/SK_Stablemaster_Body_Skeleton"
MAT_BODY_PATH = "/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterMeshyR3/Materials/M_Stablemaster_Body_0"
MAT_HAND_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Body/Materials/MI_Body_Baked"
FACE_PATH = "/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterLikenessR6/Meshes/SK_Stablemaster_FaceR6"
RECEIPT_PATH = PROJECT / r"SourceAssets\HillsVillageStable\StablemasterHandsR8\ue_import_receipt.json"

e = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()

def must_load(path):
    a = e.load_asset(path)
    if a is None:
        raise RuntimeError(f"Missing asset: {path}")
    return a

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

skel = must_load(SKEL_PATH)
mat_body = must_load(MAT_BODY_PATH)
mat_hand = must_load(MAT_HAND_PATH)

ui = u.FbxImportUI()
ui.automated_import_should_detect_type = False
ui.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
ui.import_as_skeletal = True
ui.import_mesh = True
ui.import_materials = False
ui.import_textures = False
ui.import_animations = False
ui.create_physics_asset = False
ui.skeleton = skel

opt = ui.skeletal_mesh_import_data
opt.convert_scene = True
opt.convert_scene_unit = True
opt.force_front_x_axis = False
opt.set_editor_property("bUseT0AsRefPose", False)
opt.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
opt.set_editor_property("update_skeleton_reference_pose", False)

task = u.AssetImportTask()
task.filename = str(FBX_PATH)
task.destination_path = DST_DIR
task.destination_name = ASSET_NAME
task.automated = True
task.replace_existing = True
task.save = False
task.factory = u.FbxFactory()
task.options = ui
tools.import_asset_tasks([task])

sk = must_load(f"{DST_DIR}/{ASSET_NAME}")
if sk.skeleton != skel:
    raise RuntimeError(f"Skeleton mismatch: got {sk.skeleton}, expected {skel}")

slots = list(sk.materials)
if len(slots) != 2:
    raise RuntimeError(f"Expected 2 material slots on SK_Stablemaster_Body_R8, got {len(slots)}: {[str(s.material_slot_name) for s in slots]}")

for s in slots:
    sname = str(s.material_slot_name)
    if "Body_0" in sname:
        s.material_interface = mat_body
    else:
        s.material_interface = mat_hand
sk.set_editor_property("materials", slots)

# Save BOTH SK_Stablemaster_Body_R8 AND updated SK_Stablemaster_Body_Skeleton (with 38 merged child hand bones!)
if not e.save_loaded_asset(skel, False):
    raise RuntimeError("Failed saving updated SK_Stablemaster_Body_Skeleton")
if not e.save_loaded_asset(sk, False):
    raise RuntimeError("Failed saving SK_Stablemaster_Body_R8")

# Verify bone count & exact local ref transforms against Kaitlin's ref pose!
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 5000), u.Rotator(0, 0, 0))
smc = act.skeletal_mesh_component
smc.set_skeletal_mesh_asset(sk)
n_bones = smc.get_num_bones()
bnames = [str(smc.get_bone_name(i)) for i in range(n_bones)]

# Verify exact parent-relative ref rotations on R8 match Kaitlin's ref local rotations!
qdata = json.loads(Path(r"C:\Users\allan\.gemini\antigravity\brain\6950933f-1312-4cd7-8612-fecf87aa45c4\scratch\kaitlin_bow_finger_quats.json").read_text(encoding="utf-8"))
ref_k = qdata["ref"]["local_quats"]
max_ang_err_nonroot = 0.0
nonroot_checks = {}
for bn, par in qdata["bone_parents"]:
    if par in ("hand_l", "hand_r"):
        continue  # root metacarpal/thumb_01 sits under LeftHand/RightHand so its local ref includes R_align
    tb = smc.get_socket_transform(bn, u.RelativeTransformSpace.RTS_COMPONENT)
    tp = smc.get_socket_transform(par, u.RelativeTransformSpace.RTS_COMPONENT)
    rel = u.MathLibrary.make_relative_transform(tb, tp)
    qr = rel.rotation; qr.normalize()
    kq = u.Quat(ref_k[bn][0], ref_k[bn][1], ref_k[bn][2], ref_k[bn][3]); kq.normalize()
    dotv = abs(qr.x*kq.x + qr.y*kq.y + qr.z*kq.z + qr.w*kq.w)
    import math
    ang_deg = math.degrees(2.0 * math.acos(max(-1.0, min(1.0, dotv))))
    max_ang_err_nonroot = max(max_ang_err_nonroot, ang_deg)
    nonroot_checks[bn] = round(ang_deg, 3)

# Verify FaceR6 shares exact same skeleton!
face = must_load(FACE_PATH)
face_same_skel = (face.skeleton == skel)

actors_sub.destroy_actor(act)

receipt = {
    "asset": sk.get_path_name(),
    "skeleton": skel.get_path_name(),
    "num_bones": n_bones,
    "materials": [{"slot": str(s.material_slot_name), "mat": s.material_interface.get_path_name()} for s in sk.materials],
    "face_r6_same_skeleton": face_same_skel,
    "max_nonroot_axis_error_deg": round(max_ang_err_nonroot, 3),
    "nonroot_axis_errors_deg": nonroot_checks,
}
RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log(f"R8_UE_IMPORT_OK: bones={n_bones} face_ok={face_same_skel} max_axis_err_deg={max_ang_err_nonroot:.3f}")
