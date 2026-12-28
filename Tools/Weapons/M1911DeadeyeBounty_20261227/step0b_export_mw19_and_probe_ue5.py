"""Step 0b: Export the 2 live MW19 Dual Akimbo M1911 reference FBXs (r / l) + dump exact UE5 bone-local
coordinates of WPN_root / WPN_Slide / WPN_RearSight / WPN_FrontSight / WPN_SOCKET_Muzzle so C++
ADS sight points and muzzle offset match UE5 reference skeleton space to 0.001 mm!
"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\RefExport")
OUT.mkdir(parents=True, exist_ok=True)

MW19_REFS = [
    ("SK_Dual_N9_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]

info = {"mw19": {}, "bone_probe": {}}
for stem, pkg in MW19_REFS:
    sk = u.load_asset(pkg)
    assert isinstance(sk, u.SkeletalMesh), f"Missing MW19 ref: {pkg}"
    fbx_out = OUT / f"{stem}.fbx"
    task = u.AssetExportTask()
    task.set_editor_property("object", sk)
    task.set_editor_property("filename", str(fbx_out))
    task.set_editor_property("automated", True)
    task.set_editor_property("prompt", False)
    task.set_editor_property("replace_identical", True)
    opts = u.FbxExportOption()
    opts.set_editor_property("ascii", False)
    opts.set_editor_property("vertex_color", False)
    opts.set_editor_property("collision", False)
    opts.set_editor_property("export_morph_targets", True)
    task.set_editor_property("options", opts)
    ok = u.Exporter.run_asset_export_task(task)
    assert ok and fbx_out.is_file(), f"Export failed: {pkg}"
    info["mw19"][stem] = {
        "pkg": pkg,
        "skeleton": sk.get_editor_property("skeleton").get_path_name(),
        "morphs": len(sk.get_all_morph_target_names()),
        "slots": [str(m.material_slot_name) for m in sk.materials],
        "slot_mats": [m.material_interface.get_path_name() if m.material_interface else "" for m in sk.materials],
        "fbx_bytes": fbx_out.stat().st_size,
    }
    u.log(f"N9DE_MW19_EXPORT_OK {stem} morphs={info['mw19'][stem]['morphs']} skel={info['mw19'][stem]['skeleton']}")

# Probe exact UE5 component-space & WPN_root-local & WPN_Slide-local bone coordinates on Single & Left rigs!
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
for tag, pkg in [
    ("Single", "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Manny"),
    ("Left", "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Left"),
]:
    sk = u.load_asset(pkg)
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk)
    t_root = c.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
    t_slide = c.get_socket_transform("WPN_Slide", u.RelativeTransformSpace.RTS_COMPONENT)
    bones = {}
    for bn in ("WPN_root", "WPN_Slide", "WPN_Barrel", "WPN_RearSight", "WPN_FrontSight", "WPN_SOCKET_Muzzle"):
        t = c.get_socket_transform(bn, u.RelativeTransformSpace.RTS_COMPONENT)
        p_comp = t.translation
        p_root = t_root.inverse_transform_location(p_comp)
        p_slide = t_slide.inverse_transform_location(p_comp)
        bones[bn] = {
            "comp_cm": [round(p_comp.x, 4), round(p_comp.y, 4), round(p_comp.z, 4)],
            "root_local": [round(p_root.x, 5), round(p_root.y, 5), round(p_root.z, 5)],
            "slide_local": [round(p_slide.x, 5), round(p_slide.y, 5), round(p_slide.z, 5)],
            "scale": [round(t.scale3d.x, 4), round(t.scale3d.y, 4), round(t.scale3d.z, 4)],
        }
    # Compute exact Deadeye R3b sight points in WPN_root-local AND WPN_Slide-local space!
    # In component space (cm), verify basis from WPN_RearSight -> WPN_FrontSight & WPN_root Z:
    p_rear_f = c.get_socket_location("WPN_RearSight")
    p_front_f = c.get_socket_location("WPN_FrontSight")
    fwd = (p_front_f - p_rear_f).normal()
    up = t_root.rotation.get_up_vector().normal()
    # Deadeye R3b sights vs factory WPN_RearSight (Y=+35.0, Z=43.40 mm) and WPN_FrontSight (Y=-140.0, Z=43.40 mm):
    #   Rear ghost ring center:  Y=+41.20 mm (-0.62 cm back from WPN_RearSight),  Z=45.20 mm (+0.18 cm up!)
    #   Front ivory target bead: Y=-203.78 mm (+6.378 cm fwd from WPN_FrontSight), Z=45.20 mm (+0.18 cm up!)
    #   Front blade tip:         Y=-204.00 mm (+6.400 cm fwd from WPN_FrontSight), Z=45.78 mm (+0.238 cm up)
    de_rear_comp = p_rear_f - fwd * 0.62 + up * 0.18
    de_front_comp = p_front_f + fwd * 6.378 + up * 0.18
    de_rear_root = t_root.inverse_transform_location(de_rear_comp)
    de_front_root = t_root.inverse_transform_location(de_front_comp)
    de_rear_slide = t_slide.inverse_transform_location(de_rear_comp)
    de_front_slide = t_slide.inverse_transform_location(de_front_comp)
    up_slide = t_slide.inverse_transform_vector(up)
    info["bone_probe"][tag] = {
        "bones": bones,
        "fwd_comp": [round(fwd.x, 5), round(fwd.y, 5), round(fwd.z, 5)],
        "up_comp": [round(up.x, 5), round(up.y, 5), round(up.z, 5)],
        "de_rear_root": [round(de_rear_root.x, 6), round(de_rear_root.y, 6), round(de_rear_root.z, 6)],
        "de_front_root": [round(de_front_root.x, 6), round(de_front_root.y, 6), round(de_front_root.z, 6)],
        "de_rear_slide": [round(de_rear_slide.x, 6), round(de_rear_slide.y, 6), round(de_rear_slide.z, 6)],
        "de_front_slide": [round(de_front_slide.x, 6), round(de_front_slide.y, 6), round(de_front_slide.z, 6)],
        "up_slide": [round(up_slide.x, 6), round(up_slide.y, 6), round(up_slide.z, 6)],
    }
    ACT_SUB.destroy_actor(act)

(OUT / "mw19_and_ads_probe.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP0B_MW19_AND_ADS_PROBE_DONE")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
