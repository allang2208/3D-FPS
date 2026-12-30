r"""
FPSGAME // HK416 Default & Extended Magazine Top Cutout / Hole Repair (HK416MagTopSealFix_20261230)
Step 1: SHA-256 Pre-Edit Backup + Live UE 5.8 FBX & Material/Texture Export (read-only on UE assets).
Covers ALL 6 live HK416 default/extended magazine carriers:
  SK x3: SK_HK416_Manny, SK_HK416_SilentHunter_Manny, SK_HK416_HeavyHydraulic_Manny
  SM x3: SM_HK416_ext_mag, SM_HK416_factory_magazine, SM_DropMag_hk416
"""
import hashlib, json, os, shutil, sys
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(ROOT / "Tools/Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__, writes=False)

PROD_DIR   = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtProduction\SourceAssets\Weapons\HK416MagTopSealFix_20261230"
BEFORE_DIR = PROD_DIR / "Before"
EXPORT_DIR = PROD_DIR / "LiveExport"
TEX_DIR    = EXPORT_DIR / "Textures"
for d in (BEFORE_DIR, EXPORT_DIR, TEX_DIR):
    d.mkdir(parents=True, exist_ok=True)

SK_TARGETS = {
    "hk416_factory":      "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny",
    "hk416_silenthunter": "/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny",
    "hk416_hydraulic":    "/Game/Weapons/HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny",
}
SM_TARGETS = {
    "hk416_ext_mag":      "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_ext_mag",
    "hk416_factory_mag":  "/Game/Weapons/HK416/Reworked20260930/Attachments/SM_HK416_factory_magazine",
    "hk416_drop_mag":     "/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_hk416",
}
SKELETON_LOCKS = [
    "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny_Skeleton",
]

SK_SUB    = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB    = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
ACTOR_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
MEL       = u.MaterialEditingLibrary


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def uasset_disk_path(ue_path: str) -> Path:
    assert ue_path.startswith("/Game/")
    return ROOT / "Content" / (ue_path[len("/Game/"):].replace("/", "\\") + ".uasset")


def backup_asset(tag: str, ue_path: str, bucket: dict):
    src = uasset_disk_path(ue_path)
    assert src.exists(), f"Missing uasset on disk: {src}"
    rel = ue_path[len("/Game/"):].replace("/", "\\") + ".uasset"
    dst = BEFORE_DIR / "Content" / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    bucket[tag] = {
        "ue_path": ue_path,
        "disk_path": str(src),
        "backup_path": str(dst),
        "size": src.stat().st_size,
        "sha256": sha256_file(src),
    }


def export_fbx(asset, out_fbx: Path, is_skeletal: bool):
    task = u.AssetExportTask()
    task.set_editor_property("object", asset)
    task.set_editor_property("filename", str(out_fbx))
    task.set_editor_property("automated", True)
    task.set_editor_property("prompt", False)
    task.set_editor_property("replace_identical", True)
    opt = u.FbxExportOption()
    opt.set_editor_property("ascii", False)
    opt.set_editor_property("collision", False)
    opt.set_editor_property("level_of_detail", False)
    opt.set_editor_property("vertex_color", False)
    opt.set_editor_property("force_front_x_axis", False)
    if is_skeletal:
        opt.set_editor_property("export_morph_targets", True)
    task.set_editor_property("options", opt)
    ok = u.Exporter.run_asset_export_task(task)
    assert ok and out_fbx.exists() and out_fbx.stat().st_size > 1000, f"FBX export failed: {out_fbx}"


exported_tex = {}
def dump_material_textures(mat_obj) -> dict:
    if not mat_obj:
        return {}
    info = {"mat_path": mat_obj.get_path_name(), "class": mat_obj.get_class().get_name(), "textures": {}}
    tex_list = []
    try:
        if isinstance(mat_obj, u.MaterialInstance):
            for pname in MEL.get_texture_parameter_names(mat_obj):
                t = MEL.get_material_instance_texture_parameter_value(mat_obj, pname)
                if t:
                    tex_list.append((str(pname), t))
        else:
            for t in MEL.get_used_textures(mat_obj):
                if t:
                    tex_list.append((t.get_name(), t))
    except Exception as ex:
        info["tex_err"] = str(ex)

    for pname, tex in tex_list:
        tname = tex.get_name()
        tpath = tex.get_path_name()
        out_tga = TEX_DIR / f"{tname}.tga"
        if tname not in exported_tex:
            try:
                task = u.AssetExportTask()
                task.set_editor_property("object", tex)
                task.set_editor_property("filename", str(out_tga))
                task.set_editor_property("automated", True)
                task.set_editor_property("prompt", False)
                task.set_editor_property("replace_identical", True)
                ok = u.Exporter.run_asset_export_task(task)
                exported_tex[tname] = str(out_tga) if (ok and out_tga.exists()) else ""
            except Exception as ex:
                exported_tex[tname] = f"ERR:{ex}"
        info["textures"][pname] = {"name": tname, "path": tpath, "file": exported_tex[tname]}
    return info


def main():
    backup = {"skeletal": {}, "static": {}, "skeleton_locks": {}}
    manifest = {"skeletal": {}, "static": {}}

    for sp in SKELETON_LOCKS:
        backup_asset(sp, sp, backup["skeleton_locks"])

    # 1. SkeletalMeshes
    for key, ue_path in SK_TARGETS.items():
        backup_asset(key, ue_path, backup["skeletal"])
        sk = u.load_asset(ue_path)
        assert sk is not None, f"Failed to load SK {ue_path}"
        fbx_out = EXPORT_DIR / f"{key}.fbx"
        export_fbx(sk, fbx_out, is_skeletal=True)

        act = ACTOR_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
        comp = act.skeletal_mesh_component
        comp.set_skeletal_mesh_asset(sk)
        nb = int(comp.get_num_bones())
        bnames = [str(comp.get_bone_name(i)) for i in range(nb)]
        mag_bone_idx = bnames.index("WPN_SOCKET_Magazine") if "WPN_SOCKET_Magazine" in bnames else -1
        ACTOR_SUB.destroy_actor(act)

        mats = []
        for idx, m in enumerate(sk.materials):
            sn = str(m.material_slot_name)
            mi = m.material_interface
            mp = mi.get_path_name() if mi else ""
            row_m = {"idx": idx, "slot": sn, "mat": mp}
            if "mag" in sn.lower() or "mag" in mp.lower():
                row_m["tex_info"] = dump_material_textures(mi)
            mats.append(row_m)

        morphs = [str(x) for x in sk.get_all_morph_target_names()]
        skel_p = sk.skeleton.get_path_name() if sk.skeleton else ""
        lod_cnt = int(SK_SUB.get_lod_count(sk))
        manifest["skeletal"][key] = {
            "ue_path": ue_path,
            "fbx": str(fbx_out),
            "skeleton": skel_p,
            "num_bones": nb,
            "root_bone": bnames[0] if bnames else "",
            "mag_bone_idx": mag_bone_idx,
            "morph_count": len(morphs),
            "morph_names": morphs,
            "lod_count": lod_cnt,
            "materials": mats,
        }
        u.log(f"EXPORT_SK_OK {key:20s} bones={nb} morphs={len(morphs)} lods={lod_cnt} mats={len(mats)}")

    # 2. StaticMeshes
    for key, ue_path in SM_TARGETS.items():
        backup_asset(key, ue_path, backup["static"])
        sm = u.load_asset(ue_path)
        assert sm is not None, f"Failed to load SM {ue_path}"
        fbx_out = EXPORT_DIR / f"{key}.fbx"
        export_fbx(sm, fbx_out, is_skeletal=False)

        mats = []
        for idx, m in enumerate(sm.static_materials):
            sn = str(m.material_slot_name)
            mi = m.material_interface
            mp = mi.get_path_name() if mi else ""
            mats.append({
                "idx": idx,
                "slot": sn,
                "mat": mp,
                "tex_info": dump_material_textures(mi),
            })

        lods = int(sm.get_num_lods())
        lod_tris = [int(sm.get_num_triangles(i)) for i in range(lods)]
        nanite = bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
        n_simp = int(SM_SUB.get_simple_collision_count(sm))
        n_conv = int(SM_SUB.get_convex_collision_count(sm))
        sockets = []
        try:
            for si in range(int(sm.get_num_sockets())):
                # Fallback via get_editor_property("sockets") below if needed
                pass
        except Exception:
            pass
        try:
            for s in list(sm.get_editor_property("sockets") or []):
                loc = s.get_editor_property("relative_location")
                rot = s.get_editor_property("relative_rotation")
                scl = s.get_editor_property("relative_scale")
                sockets.append({
                    "name": str(s.get_editor_property("socket_name")),
                    "loc": [float(loc.x), float(loc.y), float(loc.z)],
                    "rot": [float(rot.pitch), float(rot.yaw), float(rot.roll)],
                    "scl": [float(scl.x), float(scl.y), float(scl.z)],
                })
        except Exception:
            pass

        manifest["static"][key] = {
            "ue_path": ue_path,
            "fbx": str(fbx_out),
            "lod_count": lods,
            "lod_tris": lod_tris,
            "nanite": nanite,
            "simple_collisions": n_simp,
            "convex_collisions": n_conv,
            "sockets": sockets,
            "materials": mats,
        }
        u.log(f"EXPORT_SM_OK {key:20s} lod_tris={lod_tris} nanite={nanite} col=({n_simp},{n_conv}) mats={len(mats)}")

    (BEFORE_DIR / "backup_manifest.json").write_text(json.dumps(backup, indent=2, ensure_ascii=False), encoding="utf-8")
    (EXPORT_DIR / "live_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("STEP1_BACKUP_AND_EXPORT_PASS")


if __name__ == "__main__":
    main()
