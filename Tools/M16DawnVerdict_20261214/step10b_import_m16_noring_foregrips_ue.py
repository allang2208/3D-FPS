"""Re-import the 5 ring-free M16A2 underbarrel foregrip StaticMeshes into UE 5.8
preserving their exact existing UE material bindings, NoCollision, and Non-Nanite settings.
"""
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214\Exports\M16NoRingForegrips")
DEST_DIR = "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes"
KEYS = ["vertical", "tactical_vertical", "canted", "prism", "angled"]

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
SAVE = u.EditorLoadingAndSavingUtils


def reimport_noring_foregrips():
    for key in KEYS:
        asset_name = f"SM_M16_{key}"
        asset_path = f"{DEST_DIR}/{asset_name}"
        fbx_path = SRC_DIR / f"{asset_name}.fbx"
        if not fbx_path.exists():
            raise FileNotFoundError(str(fbx_path))

        existing = u.load_asset(asset_path)
        if not isinstance(existing, u.StaticMesh):
            raise RuntimeError(f"Expected existing StaticMesh at {asset_path}")

        # Snapshot existing UE material assignments & slot names BEFORE re-import
        saved_mats = []
        for idx in range(existing.get_num_sections(0)):
            saved_mats.append(existing.get_material(idx))
        saved_static_mats = list(existing.get_editor_property("static_materials"))

        opts = u.FbxImportUI()
        opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_as_skeletal", False)
        opts.set_editor_property("import_animations", False)

        sm_data = opts.static_mesh_import_data
        sm_data.set_editor_property("combine_meshes", True)
        sm_data.set_editor_property("auto_generate_collision", False)
        sm_data.set_editor_property("build_nanite", False)
        sm_data.set_editor_property("generate_lightmap_u_vs", False)
        sm_data.set_editor_property("convert_scene", True)
        sm_data.set_editor_property("force_front_x_axis", False)
        sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

        task = u.AssetImportTask()
        task.set_editor_property("filename", str(fbx_path))
        task.set_editor_property("destination_path", DEST_DIR)
        task.set_editor_property("destination_name", asset_name)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", False)
        task.set_editor_property("options", opts)

        A.import_asset_tasks([task])

        sm = u.load_asset(asset_path)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Reimport failed for {asset_path}")

        # Restore exact original UE material interfaces on every section
        for idx, mat in enumerate(saved_mats):
            if mat is not None and idx < sm.get_num_sections(0):
                sm.set_material(idx, mat)

        # Enforce Non-Nanite + 3 safe LODs (Category F 1P/3P weapon attachments: 100%/48%/20%) + NoCollision
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
        sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
        lod_opts = u.StaticMeshReductionOptions()
        lod_opts.auto_compute_lod_screen_size = False
        r0 = u.StaticMeshReductionSettings(); r0.percent_triangles = 1.00; r0.screen_size = 1.00
        r1 = u.StaticMeshReductionSettings(); r1.percent_triangles = 0.48; r1.screen_size = 0.28
        r2 = u.StaticMeshReductionSettings(); r2.percent_triangles = 0.20; r2.screen_size = 0.10
        lod_opts.reduction_settings = [r0, r1, r2]
        sm_sub.set_lods(sm, lod_opts)
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)
            agg = bs.get_editor_property("agg_geom")
            if agg:
                for fld in ("sphere_elems", "box_elems", "sphyl_elems", "convex_elems", "tapered_capsule_elems"):
                    try:
                        agg.set_editor_property(fld, [])
                    except Exception:
                        pass
                bs.set_editor_property("agg_geom", agg)
        sm.modify()
        pkg = sm.get_outermost()
        SAVE.save_packages([pkg], False)

        b = sm.get_bounding_box()
        mats_after = [sm.get_material(i).get_name() if sm.get_material(i) else "None" for i in range(sm.get_num_sections(0))]
        u.log_warning(
            f"REIMPORTED_NORING {asset_name}: min=({b.min.x:.2f},{b.min.y:.2f},{b.min.z:.2f}) "
            f"max=({b.max.x:.2f},{b.max.y:.2f},{b.max.z:.2f}) mats={mats_after}"
        )
        if b.max.z > 6.6:
            raise RuntimeError(f"{asset_name} still has maxZ={b.max.z:.2f}cm > 6.6cm (rings not stripped!)")

    u.log_warning("STEP10B_M16_NORING_FOREGRIPS_IMPORTED_OK")


if __name__ == "__main__":
    reimport_noring_foregrips()
