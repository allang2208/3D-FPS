"""Fail-closed 4-LOD upgrade & cold verification for all 8 newly imported DualAkimboMW19_20261220 SkeletalMeshes.

Follows WeaponSessionCloseout_20261220/rigs.py standard:
- Uses project /Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD policy
- Keeps nanite_settings.enabled = False (SkeletalMesh)
- Fails closed if LOD0 tris/verts/slots, materials, skeleton, or RefSkeleton pose_sha changes by even 1 bit
- Separate mode 'verify' performs a cold readback confirming 4 LODs & non-zero screen sizes on disk!
"""
import gc
import hashlib
import json
import os
from pathlib import Path
import unreal as u

PROJ = Path(r"d:\FPS3D\FPSGAME")
WORK = PROJ / "Work/DualAkimboMW19_20261220"
STEP = os.environ.get("AKIMBO_LOD_STEP", "build")
POLICY_PATH = "/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD"

MESHES = [
    "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r",
    "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l",
    "/Game/Weapons/DualAkimboMW19_20261220/PitViper2011/r/SK_Dual_PitViper2011_r",
    "/Game/Weapons/DualAkimboMW19_20261220/PitViper2011/l/SK_Dual_PitViper2011_l",
    "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r",
    "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l",
    "/Game/Weapons/DualAkimboMW19_20261220/G18/r/SK_Dual_G18_r",
    "/Game/Weapons/DualAkimboMW19_20261220/G18/l/SK_Dual_G18_l",
]

sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def loc(obj):
    return obj.get_path_name() if obj else None


def inspect_mesh(sk):
    bones = u.SkeletonModifier()
    if not bones.set_skeletal_mesh(sk):
        raise RuntimeError(f"No skeleton on {sk.get_path_name()}")
    pose = []
    for bn in bones.get_all_bone_names():
        tr = bones.get_bone_transform(bn, False)
        v, r, s = tr.translation, tr.rotation, tr.scale3d
        pose.append([str(bn), str(bones.get_parent_name(bn)), v.x, v.y, v.z, r.x, r.y, r.z, r.w, s.x, s.y, s.z])
    pol = sk.get_editor_property("lod_settings")
    groups = pol.get_editor_property("lod_groups") if pol else []
    screens = [round(float(g.get_editor_property("screen_size").get_editor_property("default")), 4) for g in groups]
    levels = []
    n_lods = int(sub.get_lod_count(sk))
    for i in range(n_lods):
        dm, stat = u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
            sk, u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=i),
        )
        if stat != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"LOD {i} read failed on {sk.get_path_name()}")
        _, ids, _ = u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)
        slot_ids = sorted(set(u.GeometryScript_List.convert_index_list_to_array(ids)))
        levels.append(dict(lod=i, tris=int(dm.get_triangle_count()), verts=int(sub.get_num_verts(sk, i)), slots=slot_ids))
        del dm
    meta = dict(
        skel=loc(sk.skeleton),
        materials=[[str(m.material_slot_name), loc(m.material_interface)] for m in sk.materials],
        physics=loc(sk.get_editor_property("physics_asset")),
        nanite=bool(sk.get_editor_property("nanite_settings").get_editor_property("enabled")),
        bones=len(pose),
        pose_sha=hashlib.sha256(json.dumps(pose).encode()).hexdigest(),
    )
    return dict(meta=meta, num_lods=n_lods, policy=loc(pol), screen_sizes=screens, levels=levels)


pol = u.load_asset(POLICY_PATH)
if not pol:
    raise RuntimeError(f"Missing weapon LOD policy: {POLICY_PATH}")

report = dict(step=STEP, results={}, errors={})
for path in MESHES:
    sk = u.load_asset(path)
    if not sk:
        raise RuntimeError(f"Missing mesh: {path}")
    if STEP == "build":
        pre = inspect_mesh(sk)
        if pre["num_lods"] != 4:
            sk.set_editor_property("lod_settings", pol)
            if not sub.regenerate_lod(sk, 4, True, False):
                raise RuntimeError(f"regenerate_lod failed: {path}")
            post = inspect_mesh(sk)
            if pre["meta"] != post["meta"] or pre["levels"][0] != post["levels"][0]:
                raise RuntimeError(f"LOD0 or RefSkeleton identity mismatch on {path}!")
            if post["num_lods"] != 4 or not post["screen_sizes"] or post["levels"][-1]["tris"] >= post["levels"][0]["tris"]:
                raise RuntimeError(f"Invalid LOD chain on {path}: {post}")
            if not u.EditorLoadingAndSavingUtils.save_packages([sk.get_outermost()], False):
                raise RuntimeError(f"Save failed: {path}")
            report["results"][path] = dict(before=pre, after=post)
        else:
            report["results"][path] = dict(before=pre, after=pre)
        print(f"LOD_BUILT {path}: {[lv['tris'] for lv in report['results'][path]['after']['levels']]}", flush=True)
    else:
        cur = inspect_mesh(sk)
        built = json.loads((WORK / "lod_upgrade_build.json").read_text(encoding="utf8"))["results"][path]["after"]
        if cur != built:
            raise RuntimeError(f"Cold readback mismatch on {path}!")
        if cur["num_lods"] != 4 or cur["meta"]["nanite"] is not False or not cur["screen_sizes"] or all(s == 0 for s in cur["screen_sizes"]):
            raise RuntimeError(f"Cold readback failed gate on {path}!")
        report["results"][path] = cur
        print(f"LOD_VERIFIED_COLD {path}: lods={cur['num_lods']} tris={[lv['tris'] for lv in cur['levels']]} screens={cur['screen_sizes']}", flush=True)
    gc.collect()

out_p = WORK / (f"lod_upgrade_{STEP}.json")
out_p.write_text(json.dumps(report, indent=2), encoding="utf8")
print(f"AKIMBO_LOD_{STEP.upper()}_OK count={len(report['results'])}", flush=True)
