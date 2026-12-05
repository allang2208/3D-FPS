"""Create/update the 4 Black Falcon rail-mounted foregrip StaticMeshes and 4 UWeaponGripProfile assets.

Strictly creates NEW packages under /Game/Weapons/AKMBlackFalcon/R5/{Grips,GripProfiles}/.
NEVER modifies any existing Factory AKM foregrip mesh or approved AKM animation/profile asset.
"""
import hashlib
import json
import traceback
from collections import defaultdict, deque
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
CONTENT = (ROOT / "Content").resolve()
PROD = Path(r"F:\FPSGAMEData\ArtProduction\AKMBlackFalcon\R5_Grips")
(PROD / "Receipts").mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
G = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LS = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
TF = u.GeometryScript_MeshTransforms

GRIP_SPECS = [
    ("vertical", "/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_vertical", -1.10),
    ("tactical_vertical", "/Game/Weapons/TacticalVerticalForegrip20260919/AKM/SM_TacticalVerticalForegrip", -1.10),
    ("canted", "/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_canted_CompactMount", -1.10),
    ("prism", "/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_prism", -1.10),
]
GRIP_DST_DIR = "/Game/Weapons/AKMBlackFalcon/R5/Grips"
PROF_DST_DIR = "/Game/Weapons/AKMBlackFalcon/R5/GripProfiles"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_adapter_triangle_ids(dm):
    """Find the exact 3x108-tri AKM wooden-handguard adapter components by spatial vertex connectivity."""
    _, pts, _ = Q.get_all_vertex_positions(dm, False)
    pts = [(v.x, v.y, v.z) for v in LS.convert_vector_list_to_array(pts)]
    tid_list = next(v for v in Q.get_all_triangle_i_ds(dm) if isinstance(v, u.GeometryScriptIndexList))
    tids = list(LS.convert_index_list_to_array(tid_list))

    # Map quantized vertex coordinates to incident triangle indices so split-UV seams stay connected
    pos_to_tris = defaultdict(list)
    tri_keys = {}
    tri_zrange = {}
    _, tris, _ = Q.get_all_triangle_indices(dm, False)
    tris = list(LS.convert_triangle_list_to_array(tris))
    assert len(tris) == len(tids), f"len mismatch {len(tris)} vs {len(tids)}"

    for idx, (tid, tri) in enumerate(zip(tids, tris)):
        ks = []
        zs = []
        for vi in (tri.x, tri.y, tri.z):
            x, y, z = pts[vi]
            k = (round(x, 3), round(y, 3), round(z, 3))
            ks.append(k)
            zs.append(z)
            pos_to_tris[k].append(idx)
        tri_keys[idx] = ks
        tri_zrange[idx] = (min(zs), max(zs))

    visited = [False] * len(tids)
    components = []
    for start in range(len(tids)):
        if visited[start]:
            continue
        q = deque([start])
        visited[start] = True
        comp = []
        zmin, zmax = 1e9, -1e9
        while q:
            cur = q.popleft()
            comp.append(tids[cur])
            a, b = tri_zrange[cur]
            if a < zmin:
                zmin = a
            if b > zmax:
                zmax = b
            for k in tri_keys[cur]:
                for nb in pos_to_tris[k]:
                    if not visited[nb]:
                        visited[nb] = True
                        q.append(nb)
        components.append({"tids": comp, "count": len(comp), "zmin": zmin, "zmax": zmax})

    components.sort(key=lambda c: -c["zmax"])
    top3 = components[:3]
    for i, c in enumerate(top3):
        if c["count"] != 108 or c["zmin"] < 1.84 or c["zmax"] < 2.64:
            raise RuntimeError(f"Unexpected adapter component #{i}: count={c['count']} z=[{c['zmin']:.3f},{c['zmax']:.3f}]")
    remove_ids = [tid for c in top3 for tid in c["tids"]]
    return remove_ids, len(tids), [(c["count"], round(c["zmin"], 4), round(c["zmax"], 4)) for c in top3]


receipt = {"complete": False, "grips": [], "profiles": [], "runtime_tested": False}
try:
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    E.make_directory(GRIP_DST_DIR)
    E.make_directory(PROF_DST_DIR)

    # 1. Build 4 clean rail-mounted foregrip StaticMeshes
    for key, src_path, dz in GRIP_SPECS:
        dst_name = f"SM_AKM_BF_{key}"
        dst_path = f"{GRIP_DST_DIR}/{dst_name}"
        if E.does_asset_exist(dst_path):
            E.delete_asset(dst_path)
        if not E.duplicate_asset(src_path, dst_path):
            raise RuntimeError(f"Failed duplicating {src_path} -> {dst_path}")
        mesh = u.load_asset(dst_path)
        if not mesh:
            raise RuntimeError(f"Failed loading {dst_path}")

        dm, status = G.copy_mesh_from_static_mesh(
            mesh,
            u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=True),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL),
        )
        if status != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"Failed reading DynamicMesh from {dst_path}")

        remove_ids, orig_tris, comp_info = find_adapter_triangle_ids(dm)
        ED.delete_triangles_from_mesh(dm, LS.convert_array_to_index_list(remove_ids), True)
        TF.transform_mesh(dm, u.Transform(location=u.Vector(0.0, 0.0, dz)))

        _, status = G.copy_mesh_to_static_mesh(
            dm,
            mesh,
            u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=False, enable_recompute_tangents=True),
            u.GeometryScriptMeshWriteLOD(),
        )
        if status != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"Failed writing DynamicMesh to {dst_path}")

        opts = u.StaticMeshReductionOptions()
        opts.auto_compute_lod_screen_size = False
        opts.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=r, screen_size=s)
            for r, s in ((1.0, 1.0), (0.5, 0.18), (0.25, 0.075))
        ]
        sm_sub.set_lods(mesh, opts)
        if hasattr(u, "ASH12AttachmentAssetTools"):
            u.ASH12AttachmentAssetTools.disable_runtime_fast_build(mesh)
        E.set_metadata_tag(
            mesh,
            "AKMBlackFalconGripFit",
            f"R5.6 2026-12-05: removed 324-tri AKM handguard adapter, lowered {dz:.2f} cm onto LowerRailFaceZ=0.76",
        )
        if not E.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed saving {dst_path}")

        bb = mesh.get_bounding_box()
        disk = CONTENT / (dst_path.removeprefix("/Game/") + ".uasset")
        row = {
            "key": key,
            "source": src_path,
            "asset": dst_path,
            "removed_adapter_components": comp_info,
            "orig_tris": orig_tris,
            "new_tris": orig_tris - len(remove_ids),
            "dz_cm": dz,
            "bbox_min": [round(bb.min.x, 4), round(bb.min.y, 4), round(bb.min.z, 4)],
            "bbox_max": [round(bb.max.x, 4), round(bb.max.y, 4), round(bb.max.z, 4)],
            "lods": int(sm_sub.get_lod_count(mesh)),
            "bytes": disk.stat().st_size,
            "sha256": sha256_file(disk),
        }
        receipt["grips"].append(row)
        print("BF_GRIP_SAVED", key, row["new_tris"], "zmax=", row["bbox_max"][2], "lods=", row["lods"], flush=True)

    # 2. Build 4 Black Falcon UWeaponGripProfile assets
    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    for fam in ("vertical", "canted", "prism", "angled"):
        name = f"DA_BF_{fam}"
        dst_path = f"{PROF_DST_DIR}/{name}"
        spec_path = PROD / "Profiles" / f"{name}.json"
        spec = json.loads(spec_path.read_text(encoding="utf8"))

        if E.does_asset_exist(dst_path):
            asset = u.load_asset(dst_path)
        else:
            factory = u.DataAssetFactory()
            factory.set_editor_property("data_asset_class", u.WeaponGripProfile)
            asset = asset_tools.create_asset(name, PROF_DST_DIR, u.WeaponGripProfile, factory)
        if not asset:
            raise RuntimeError(f"Failed creating/loading {dst_path}")
        if not asset.set_shared_clips_from_json(json.dumps(spec)):
            raise RuntimeError(f"set_shared_clips_from_json failed for {dst_path}")
        if str(asset.get_editor_property("family")) != f"bf_{fam}":
            raise RuntimeError(f"Family mismatch for {dst_path}: {asset.get_editor_property('family')}")
        E.set_metadata_tag(
            asset,
            "AKMBlackFalconGripFit",
            f"R5.6 2026-12-05: native support chain follows Black Falcon lower-rail {fam} grip; fingers/right-hand/reloads/sprint retained",
        )
        if not E.save_loaded_asset(asset, False):
            raise RuntimeError(f"Failed saving {dst_path}")

        disk = CONTENT / (dst_path.removeprefix("/Game/") + ".uasset")
        row = {
            "family": f"bf_{fam}",
            "asset": dst_path,
            "clips": len(asset.get_editor_property("clips")),
            "bytes": disk.stat().st_size,
            "sha256": sha256_file(disk),
        }
        receipt["profiles"].append(row)
        print("BF_PROFILE_SAVED", fam, "clips=", row["clips"], "bytes=", row["bytes"], flush=True)

    receipt["complete"] = True
except Exception:
    receipt["fatal"] = traceback.format_exc()
    print(receipt["fatal"], flush=True)
finally:
    (PROD / "Receipts" / "ue_install.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    u.log("BF_GRIP_UE_INSTALL=" + json.dumps({"complete": receipt["complete"], "grips": len(receipt["grips"]), "profiles": len(receipt["profiles"])}))
    u.SystemLibrary.quit_editor()
