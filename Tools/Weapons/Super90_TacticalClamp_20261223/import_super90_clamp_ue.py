"""Import Super90 3 o'clock CNC Figure-8 Dual-Tube Tactical Clamp + FL-01 / RL-01 / BL-01 into UE 5.8,
with SHA-256 backup of original .uassets, new clamp materials with used_with_static_lighting=True,
3 Non-Nanite LODs, NoCollision, exact Emitter/AimGuide sockets, AND 4-LOD generation on SM_Super90_qr_performance.
"""
import unreal as u
import json, hashlib, shutil
from pathlib import Path

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Super90_TacticalClamp_20261223")
BACKUP_DIR = SRC_ROOT / "Backup_BeforeReplace"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
CONTENT_DIR = Path(r"D:\FPS3D\FPSGAME\Content")

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
M = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def backup_uasset(pkg_path: str, records: dict):
    rel = pkg_path.replace("/Game/", "") + ".uasset"
    src_file = CONTENT_DIR / rel
    if not src_file.is_file():
        raise RuntimeError(f"Missing uasset to backup: {src_file}")
    dst_file = BACKUP_DIR / rel
    dst_file.parent.mkdir(parents=True, exist_ok=True)
    if not dst_file.exists():
        shutil.copy2(src_file, dst_file)
    records[pkg_path] = {
        "source": str(src_file),
        "backup": str(dst_file),
        "sha256_before": sha256_file(src_file),
        "bytes_before": src_file.stat().st_size,
    }

def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Failed to save " + asset.get_path_name())

def make_clamp_material(name: str, folder: str, rgb, met: float, rough: float):
    pkg = f"{folder}/{name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_static_lighting", True)

    def c1(v, y):
        n = M.create_material_expression(mat, u.MaterialExpressionConstant, -380, y)
        n.set_editor_property("r", float(v))
        return n

    col = M.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -380, -240)
    col.set_editor_property("constant", u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    M.connect_material_property(col, "", u.MaterialProperty.MP_BASE_COLOR)
    M.connect_material_property(c1(met, -60), "", u.MaterialProperty.MP_METALLIC)
    M.connect_material_property(c1(rough, 80), "", u.MaterialProperty.MP_ROUGHNESS)
    M.connect_material_property(c1(0.55, 220), "", u.MaterialProperty.MP_SPECULAR)

    M.layout_material_expressions(mat)
    M.recompile_material(mat)
    persist(mat)
    return mat

def import_fbx(fbx_path: Path, dst_folder: str, dst_name: str):
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = False
    d.generate_lightmap_u_vs = False
    d.build_nanite = False
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_name = dst_name
    task.destination_path = dst_folder
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"FBX import failed: {fbx_path}")
    mesh = u.load_asset(f"{dst_folder}/{dst_name}")
    if not mesh:
        raise RuntimeError(f"Load failed: {dst_folder}/{dst_name}")
    return mesh

def main():
    manifest = json.loads((SRC_ROOT / "super90_clamp_manifest.json").read_text(encoding="utf-8"))
    backups = {}

    # 1. Create dedicated Super90 CNC clamp materials (with used_with_static_lighting=True!)
    clamp_mat_folder = "/Game/Weapons/Super90_MW22_20261222/Materials"
    m_clamp_body = make_clamp_material("M_Super90_TacticalClamp_Body", clamp_mat_folder, (0.035, 0.038, 0.043), 0.90, 0.36)
    m_clamp_steel = make_clamp_material("M_Super90_TacticalClamp_Steel", clamp_mat_folder, (0.28, 0.30, 0.32), 0.96, 0.24)

    # Known production device materials (preserve exact existing 4K PBR bindings!)
    DEV_MATS = {
        "FL01": {
            "M_FL01_Housing_4K": u.load_asset("/Game/Weapons/TacticalDevices20260913/FL01_R3/Materials/M_FL01_Housing"),
            "M_FL01_Optics_4K":  u.load_asset("/Game/Weapons/TacticalDevices20260913/FL01_R3/Materials/M_FL01_Optics"),
            "M_FL01_Lens_AR":    u.load_asset("/Game/Weapons/TacticalDevices20260913/FL01_R3/Materials/M_FL01_Lens_AR"),
        },
        "RL01": {
            "M_RL01_Graphite_4K": u.load_asset("/Game/Weapons/TacticalDevices20260913/RL01_R4/Materials/M_RL01_Graphite"),
        },
        "BL01": {
            "M_BL01_Graphite_4K": u.load_asset("/Game/Weapons/TacticalDevices20260913/BL01_R3/Materials/M_BL01_Graphite"),
        },
    }
    # Ensure RL01 & BL01 base materials also have used_with_static_lighting=True (hygiene fix!)
    for dkey, dmap in DEV_MATS.items():
        for mkey, mobj in dmap.items():
            if not mobj:
                raise RuntimeError(f"Missing device material {dkey}:{mkey}")
            if isinstance(mobj, u.Material) and not mobj.get_editor_property("used_with_static_lighting"):
                mobj.set_editor_property("used_with_static_lighting", True)
                M.recompile_material(mobj)
                persist(mobj)
                u.log(f"HYGIENE_STATIC_LIGHTING_ENABLED {mobj.get_path_name()}")

    receipt = {"backups": backups, "imported": {}, "qr_stock_lod": {}}

    # 2. Backup & reimport SM_FL01_SUPER90_1, SM_RL01_SUPER90_1, SM_BL01_SUPER90_1
    for key, row in manifest["devices"].items():
        pkg = row["ue_pkg"]
        backup_uasset(pkg, backups)
        dst_folder = pkg.rsplit("/", 1)[0]
        dst_name = pkg.rsplit("/", 1)[1]
        fbx_paths = [SRC_ROOT / f["file"] for f in row["files"]]

        mesh = import_fbx(fbx_paths[0], dst_folder, dst_name)
        for j, p in enumerate(fbx_paths[1:], 1):
            res_idx = SM.import_lod(mesh, j, str(p))
            if res_idx != j:
                raise RuntimeError(f"LOD {j} import failed for {dst_name}: got {res_idx}")
        if not SM.set_lod_screen_sizes(mesh, [1.0, 0.061, 0.019]):
            raise RuntimeError(f"set_lod_screen_sizes failed for {dst_name}")

        # Disable collision explicitly
        SM.remove_collisions(mesh)

        # Bind materials by exact slot name
        dmap = DEV_MATS[key]
        bound_slots = []
        for idx, slot in enumerate(mesh.static_materials):
            sname = str(slot.material_slot_name)
            target = None
            if "TacticalClamp_Steel" in sname:
                target = m_clamp_steel
            elif "TacticalClamp_Body" in sname:
                target = m_clamp_body
            else:
                for mk, mv in dmap.items():
                    if mk in sname or sname in mk:
                        target = mv
                        break
            if not target:
                raise RuntimeError(f"Unmatched slot '{sname}' on {dst_name}")
            mesh.set_material(idx, target)
            bound_slots.append((sname, target.get_path_name()))

        # Set exact Emitter / AimGuide sockets
        for sname, loc in row["sockets_ue_cm"].items():
            sock = mesh.find_socket(sname)
            if not sock:
                sock = u.StaticMeshSocket(outer=mesh)
                sock.set_editor_property("socket_name", sname)
                mesh.add_socket(sock)
            sock.set_editor_property("relative_location", u.Vector(loc[0], loc[1], loc[2]))
            sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))

        mesh.modify()
        persist(mesh)

        # Verify saved stats
        lod_tris = [SM.get_number_verts(mesh, i) for i in range(SM.get_lod_count(mesh))]
        bb = mesh.get_bounding_box()
        receipt["imported"][key] = {
            "pkg": pkg,
            "lods": SM.get_lod_count(mesh),
            "lod_verts": lod_tris,
            "bbox_min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
            "bbox_max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
            "sockets_cm": row["sockets_ue_cm"],
            "slots": bound_slots,
            "sha256_after": sha256_file(CONTENT_DIR / (pkg.replace("/Game/", "") + ".uasset")),
        }
        u.log(f"SUPER90_CLAMP_IMPORTED {key} lods={SM.get_lod_count(mesh)} bb_min={receipt['imported'][key]['bbox_min_cm']} bb_max={receipt['imported'][key]['bbox_max_cm']}")

    # 3. Hygiene upgrade: Add 4 Non-Nanite LODs (100% / 35% / 12% / 4%) to SM_Super90_qr_performance (568k tris 1-LOD -> 4-LOD!)
    qr_pkg = "/Game/Weapons/Super90/CommonStocks20261013/Meshes/SM_Super90_qr_performance"
    if E.does_asset_exist(qr_pkg):
        backup_uasset(qr_pkg, backups)
        qr_mesh = u.load_asset(qr_pkg)
        if SM.get_lod_count(qr_mesh) < 4:
            opts = u.StaticMeshReductionOptions()
            opts.auto_compute_lod_screen_size = False
            s_list = []
            for pct, sz in [(1.0, 1.0), (0.35, 0.35), (0.12, 0.14), (0.04, 0.05)]:
                s = u.StaticMeshReductionSettings()
                s.percent_triangles = pct
                s.screen_size = sz
                s_list.append(s)
            opts.reduction_settings = s_list
            SM.set_lods(qr_mesh, opts)
            qr_mesh.modify()
            persist(qr_mesh)
        receipt["qr_stock_lod"] = {
            "pkg": qr_pkg,
            "lods": SM.get_lod_count(qr_mesh),
            "lod_verts": [SM.get_number_verts(qr_mesh, i) for i in range(SM.get_lod_count(qr_mesh))],
        }
        u.log(f"QR_STOCK_LODS {receipt['qr_stock_lod']}")

    (SRC_ROOT / "super90_clamp_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("SUPER90_CLAMP_UE_IMPORT_DONE")

if __name__ == "__main__":
    main()
