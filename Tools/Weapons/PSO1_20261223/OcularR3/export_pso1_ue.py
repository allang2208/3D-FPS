"""Export all 5 active PSO-1 StaticMeshes + SK_SVD_ModularStock & SK_SVD_Modular to FBX for
surgical 72-segment ocular eyepiece upgrade, recording exact sockets, material slots & transforms!"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"D:\FPS3D\FPSGAME\Work\PSO1_20261223\OcularR3\ExportedUE")
OUT.mkdir(parents=True, exist_ok=True)

SM_LIST = [
    ("SM_PSO1_AKM",          "/Game/Weapons/PSO1Russian20260923/AKM/SM_PSO1_AKM"),
    ("SM_PSO1_A762",         "/Game/Weapons/PSO1Russian20260923/A762/SM_PSO1_A762"),
    ("SM_PSO1_PKM",          "/Game/Weapons/PSO1Russian20260923/PKM/SM_PSO1_PKM"),
    ("SM_AKM_RedRidge_PSO1", "/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_PSO1"),
    ("SM_RSH12_PSO1",        "/Game/Weapons/RSH12/PSO20261004/Meshes/SM_RSH12_PSO1"),
]
SK_LIST = [
    ("SK_SVD_ModularStock",  "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock"),
    ("SK_SVD_Modular",       "/Game/Weapons/SVDDragunov20260922/Accessories20260923/SK_SVD_Modular"),
]

report = {"sm": {}, "sk": {}}

for tag, path in SM_LIST:
    sm = u.load_asset(path)
    if not sm:
        raise RuntimeError(f"Missing {path}")
    fbx_path = OUT / f"{tag}.fbx"
    task = u.AssetExportTask()
    task.object = sm
    task.filename = str(fbx_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    task.exporter = u.StaticMeshExporterFBX()
    opt = u.FbxExportOption()
    opt.collision = False
    opt.level_of_detail = False
    task.options = opt
    if not u.Exporter.run_asset_export_task(task):
        raise RuntimeError(f"Export failed {path}")
    socks = {}
    for sn in ("AimCenter", "SightRear", "SightFront", "SightUp"):
        s = sm.find_socket(sn)
        if s:
            loc = s.relative_location
            rot = s.relative_rotation
            socks[sn] = {"loc": [loc.x, loc.y, loc.z], "rot": [rot.pitch, rot.yaw, rot.roll]}
    slots = [
        {"idx": i, "slot": str(m.material_slot_name),
         "mat": m.material_interface.get_path_name() if m.material_interface else ""}
        for i, m in enumerate(sm.static_materials)
    ]
    report["sm"][tag] = {"path": path, "fbx": str(fbx_path), "sockets": socks, "slots": slots, "num_lods": sm.get_num_lods()}
    u.log(f"EXPORTED_SM {tag} lods={sm.get_num_lods()} slots={len(slots)}")

for tag, path in SK_LIST:
    sk = u.load_asset(path)
    if not sk:
        raise RuntimeError(f"Missing {path}")
    fbx_path = OUT / f"{tag}.fbx"
    task = u.AssetExportTask()
    task.object = sk
    task.filename = str(fbx_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    task.exporter = u.SkeletalMeshExporterFBX()
    opt = u.FbxExportOption()
    opt.collision = False
    opt.level_of_detail = False
    opt.export_morph_targets = True
    task.options = opt
    if not u.Exporter.run_asset_export_task(task):
        raise RuntimeError(f"Export failed {path}")
    skel = sk.get_editor_property("skeleton")
    slots = [
        {"idx": i, "slot": str(m.material_slot_name),
         "mat": m.material_interface.get_path_name() if m.material_interface else ""}
        for i, m in enumerate(sk.materials)
    ]
    # Read WPN_RearSight, WPN_FrontSight, WPN_root socket/bone locations via a transient SkeletalMeshComponent!
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
    comp = a.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    socks = {}
    for sn in ("WPN_RearSight", "WPN_FrontSight", "WPN_root"):
        t = comp.get_socket_transform(sn, u.RelativeTransformSpace.RTS_COMPONENT)
        loc = t.translation
        z_ax = t.rotation.get_up_vector()
        socks[sn] = {"loc": [loc.x, loc.y, loc.z], "up": [z_ax.x, z_ax.y, z_ax.z]}
    a.destroy_actor()
    report["sk"][tag] = {
        "path": path, "fbx": str(fbx_path),
        "skeleton": skel.get_path_name() if skel else "",
        "sockets": socks, "slots": slots,
        "num_lods": sk.get_lod_count() if hasattr(sk, "get_lod_count") else 1,
    }
    u.log(f"EXPORTED_SK {tag} slots={len(slots)} skel={skel.get_name() if skel else ''}")

(OUT.parent / "ue_export_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
u.log("PSO1_OCULAR_EXPORT_AUDIT_DONE")
