r"""Step 1 — Extract Real Host Pistol Grip Meshes (with Material IDs) + Old Surface Footprints + Full SHA-256 Backup.

Pure Python stdlib (no numpy required inside UE embedded Python).
Exports compact binary meshes (.bin: uint32 nv, uint32 nt, float32[3*nv] UE-cm xyz, uint32[3*nt] tris, int32[nt] mat_ids)
for all 4 host pistols, 2 RSH-12 replacement grip bodies, and all 7 current grip surface meshes, AND backs up all
target .uasset / .png / gunsmith.json files with SHA-256 hashes + one-click PowerShell restore script.
"""
import hashlib, json, shutil, struct
from pathlib import Path
import unreal as u

PROJ = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226")
REF_DIR = PROD_ROOT / "RefTruth"
BEFORE_DIR = PROD_ROOT / "Before"
REF_DIR.mkdir(parents=True, exist_ok=True)
BEFORE_DIR.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# 1. Full SHA-256 Backup BEFORE touching any project file
# ---------------------------------------------------------------------------
BACKUP_FILES = [
    PROJ / "Content/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface.uasset",
    PROJ / "Content/Weapons/G18/Integrated20260929/Attachments/SM_G18_GripSurface.uasset",
    PROJ / "Content/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_GripSurface.uasset",
    PROJ / "Content/Weapons/PitViper2011/VipGrip20261002/SM_PitViper2011_VipViperGrip.uasset",
    PROJ / "Content/Weapons/RSH12/GripSurfaces20261004/SM_RSH12_GripSurface.uasset",
    PROJ / "Content/Weapons/RSH12/HeavyGrip20261005/Meshes/SM_RSH12_HeavyGrip_Surface.uasset",
    PROJ / "Content/Weapons/RSH12/QuickDrawGrip20261005/Meshes/SM_RSH12_QuickDrawGrip_Surface.uasset",
    PROJ / "Content/ColdSteelData/gunsmith.json",
    PROJ / "Source/FPSGAME/Weapons/PistolGripSurface.cpp",
    PROJ / "Source/FPSGAME/Weapons/RSH12HeavyGrip.cpp",
    PROJ / "Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp",
]

# Also back up all existing pistol grip icons (.png & .uasset)
ICON_ROOT = PROJ / "Content/ColdSteelData/AttachmentIcons20260913"
for p in sorted(ICON_ROOT.rglob("*")):
    if p.is_file() and any(
        k in p.name for k in (
            "pistol_grip_granular", "pistol_grip_diamond", "pistol_grip_quickdot",
            "pit_viper_vip_scales",
        )
    ):
        BACKUP_FILES.append(p)
# Also legacy VipGrip icon if present
for extra in (
    PROJ / "Content/Weapons/PitViper2011/VipGrip20261002/Icons/T_ue_pit_viper2011_reargrip_pit_viper_vip_scales.uasset",
    PROJ / "Content/Weapons/PistolGripSurface20260927/Icons/T_ue_m1911_reargrip_pistol_grip_granular.uasset",
    PROJ / "Content/Weapons/PistolGripSurface20260927/Icons/T_ue_m1911_reargrip_pistol_grip_diamond.uasset",
    PROJ / "Content/Weapons/PistolGripSurface20260927/Icons/T_ue_m1911_reargrip_pistol_grip_quickdot.uasset",
):
    if extra.exists():
        BACKUP_FILES.append(extra)

manifest = []
ps_lines = [
    "$ErrorActionPreference = 'Stop'",
    f"$BackupRoot = '{BEFORE_DIR}'",
]
seen = set()
for src in BACKUP_FILES:
    if not src.exists():
        continue
    rel = src.relative_to(PROJ)
    if str(rel) in seen:
        continue
    seen.add(str(rel))
    dst = BEFORE_DIR / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    h_src = sha256_file(src)
    h_dst = sha256_file(dst)
    assert h_src == h_dst, f"Backup hash mismatch: {src}"
    manifest.append({
        "rel": str(rel).replace("\\", "/"),
        "bytes": src.stat().st_size,
        "sha256": h_src,
    })
    ps_lines.append(f"Copy-Item -Force (Join-Path $BackupRoot '{rel}') '{src}'")

(BEFORE_DIR / "backup_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(BEFORE_DIR / "restore_before.ps1").write_text("\n".join(ps_lines) + "\n", encoding="utf-8")
u.log(f"SHA256_BACKUP_COMPLETE: {len(manifest)} files -> {BEFORE_DIR}")


# ---------------------------------------------------------------------------
# 2. Export Real Host Meshes & Old Surfaces via UE GeometryScript (exact component space!)
# ---------------------------------------------------------------------------
def _pick(res, cls):
    if isinstance(res, tuple):
        for x in res:
            if isinstance(x, cls):
                return x
    return res


def export_dm_to_bin(dm: u.DynamicMesh, out_path: Path, slot_names=None):
    v_list = _pick(u.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False), u.GeometryScriptVectorList)
    verts = u.GeometryScript_List.convert_vector_list_to_array(v_list)
    t_list = _pick(u.GeometryScript_MeshQueries.get_all_triangle_indices(dm, False), u.GeometryScriptTriangleList)
    tris = u.GeometryScript_List.convert_triangle_list_to_array(t_list)
    nv = len(verts)
    nt = len(tris)
    try:
        mid_list = _pick(u.GeometryScript_MeshMaterialFunctions.get_all_triangle_material_i_ds(dm), u.GeometryScriptIndexList)
        mat_ids = [int(m) for m in u.GeometryScript_List.convert_index_list_to_array(mid_list)]
        if len(mat_ids) != nt:
            mat_ids = [0] * nt
    except Exception:
        mat_ids = [0] * nt

    min_v = [1e9, 1e9, 1e9]
    max_v = [-1e9, -1e9, -1e9]
    with out_path.open("wb") as f:
        f.write(struct.pack("<II", nv, nt))
        buf_v = bytearray(nv * 12)
        for i, v in enumerate(verts):
            x, y, z = float(v.x), float(v.y), float(v.z)
            struct.pack_into("<fff", buf_v, i * 12, x, y, z)
            if x < min_v[0]: min_v[0] = x
            if y < min_v[1]: min_v[1] = y
            if z < min_v[2]: min_v[2] = z
            if x > max_v[0]: max_v[0] = x
            if y > max_v[1]: max_v[1] = y
            if z > max_v[2]: max_v[2] = z
        f.write(buf_v)
        buf_t = bytearray(nt * 12)
        for i, t in enumerate(tris):
            struct.pack_into("<III", buf_t, i * 12, int(t.x), int(t.y), int(t.z))
        f.write(buf_t)
        buf_m = bytearray(nt * 4)
        for i, m in enumerate(mat_ids):
            struct.pack_into("<i", buf_m, i * 4, int(m))
        f.write(buf_m)

    mat_counts = {}
    for m in mat_ids:
        mat_counts[str(m)] = mat_counts.get(str(m), 0) + 1
    return {
        "file": out_path.name,
        "verts": nv,
        "tris": nt,
        "bbox_min_cm": [round(x, 4) for x in min_v],
        "bbox_max_cm": [round(x, 4) for x in max_v],
        "mat_counts": mat_counts,
        "slot_names": slot_names or [],
    }


def export_sk(ue_path: str, out_name: str):
    sk = u.load_asset(ue_path)
    assert sk is not None, f"Failed to load SK: {ue_path}"
    dm = u.DynamicMesh()
    _, outcome = u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
        sk, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
    )
    slots = [f"{i}:{m.material_slot_name}" for i, m in enumerate(sk.materials)]
    info = export_dm_to_bin(dm, REF_DIR / out_name, slots)
    info["ue_path"] = ue_path
    u.log(f"EXPORTED_SK {out_name}: V={info['verts']} T={info['tris']}")
    return info


def export_sm(ue_path: str, out_name: str):
    sm = u.load_asset(ue_path)
    assert sm is not None, f"Failed to load SM: {ue_path}"
    dm = u.DynamicMesh()
    _, outcome = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(
        sm, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
    )
    slots = [f"{i}:{m.material_slot_name}" for i, m in enumerate(sm.static_materials)]
    info = export_dm_to_bin(dm, REF_DIR / out_name, slots)
    info["ue_path"] = ue_path
    u.log(f"EXPORTED_SM {out_name}: V={info['verts']} T={info['tris']}")
    return info


truth = {"hosts": {}, "old_surfaces": {}}
for k, path, fn in [
    ("m1911",       "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny",               "host_m1911.bin"),
    ("g18",         "/Game/Weapons/G18/X13_R2_20261218/Single/SK_G18_Manny",                "host_g18.bin"),
    ("pv2011",      "/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny", "host_pv2011.bin"),
    ("rsh12",       "/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny",          "host_rsh12.bin"),
]:
    truth["hosts"][k] = export_sk(path, fn)

for k, path, fn in [
    ("rsh12_heavy", "/Game/Weapons/RSH12/HeavyGrip20261005/Meshes/SM_RSH12_HeavyGrip",         "host_rsh12_heavy.bin"),
    ("rsh12_qd",    "/Game/Weapons/RSH12/QuickDrawGrip20261005/Meshes/SM_RSH12_QuickDrawGrip", "host_rsh12_qd.bin"),
]:
    truth["hosts"][k] = export_sm(path, fn)

for k, path, fn in [
    ("m1911_surf",     "/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface",                 "old_m1911_surf.bin"),
    ("g18_surf",       "/Game/Weapons/G18/Integrated20260929/Attachments/SM_G18_GripSurface",                "old_g18_surf.bin"),
    ("pv2011_surf",    "/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_GripSurface",         "old_pv2011_surf.bin"),
    ("pv2011_vip",     "/Game/Weapons/PitViper2011/VipGrip20261002/SM_PitViper2011_VipViperGrip",            "old_pv2011_vip.bin"),
    ("rsh12_surf",     "/Game/Weapons/RSH12/GripSurfaces20261004/SM_RSH12_GripSurface",                      "old_rsh12_surf.bin"),
    ("rsh12_heavy_surf","/Game/Weapons/RSH12/HeavyGrip20261005/Meshes/SM_RSH12_HeavyGrip_Surface",           "old_rsh12_heavy_surf.bin"),
    ("rsh12_qd_surf",  "/Game/Weapons/RSH12/QuickDrawGrip20261005/Meshes/SM_RSH12_QuickDrawGrip_Surface",    "old_rsh12_qd_surf.bin"),
]:
    truth["old_surfaces"][k] = export_sm(path, fn)

(REF_DIR / "truth_metrics.json").write_text(json.dumps(truth, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP1_EXTRACT_TRUTH_DONE")
