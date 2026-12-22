"""Combined UE 5.8 Headless Importer & D3D12 Verifier for:
  1) 「定神熏香油 (calming_incense_oil)」 Formal 3-LOD V2 Bottle + Materials + 1x2 Icon
  2) 「圣泉白鸢尾 (sunken_spring_iris)」 Split SM_HM_A40_Bank (with backup!) + 8 Harvestable Stalks + Pickup + 1x2 Icon

Run via (with UnrealEditor closed):
  UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject
    "-ExecutePythonScript=D:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/SunkenSpringIris/import_calming_and_iris_ue5.py"
    -RenderOffscreen -D3D12 -unattended -nop4 -nosplash -NoSound -stdout -FullStdOutLogOutput
"""
import json
import os
import shutil
import time
from pathlib import Path
import unreal as u

INCENSE_SRC  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/CalmingIncenseOil_20261221")
IRIS_SRC     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/SunkenSpringIris")
INCENSE_REV  = Path(r"F:/FPSGAMEData/ArtReviews/Items/CalmingIncenseOil_20261221")
IRIS_REV     = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261221-SunkenSpringIris")
BACKUP_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/HedgeMaze/20261221-SunkenSpringIris/Before")
CONTENT_ROOT = Path(r"D:/FPS3D/FPSGAME/Content")

for d in (INCENSE_REV, IRIS_REV, BACKUP_DIR):
    d.mkdir(parents=True, exist_ok=True)

TOOLS  = u.AssetToolsHelpers.get_asset_tools()
LIB    = u.MaterialEditingLibrary
EAL    = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

POTION_DEST     = "/Game/Items/Consumables/PotionTiersV1"
POTION_DEST_MAT = POTION_DEST + "/Materials"
POTION_DEST_TEX = POTION_DEST + "/Textures"

IRIS_DEST       = "/Game/Dungeons/HedgeMaze/SunkenSpringIris"
IRIS_DEST_MESH  = IRIS_DEST + "/Meshes"
IRIS_DEST_MAT   = IRIS_DEST + "/Materials"


def save_asset(asset):
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")


def import_tex(src_file: str, dest_folder: str, name: str, kind: str, max_size: int = 1024):
    EAL.make_directory(dest_folder)
    path = f"{dest_folder}/{name}"
    task = u.AssetImportTask()
    task.filename = src_file
    task.destination_path = dest_folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = u.load_asset(path)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {path}")
    if kind == "UI":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    elif kind == "BC":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("max_texture_size", max_size)
    elif kind == "ORM":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("max_texture_size", max_size)
    elif kind == "N":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("max_texture_size", max_size)
    save_asset(tex)
    return tex


def create_or_update_mi(dest_folder: str, name: str, parent):
    path = f"{dest_folder}/{name}"
    mi = u.load_asset(path)
    if not mi:
        mi = TOOLS.create_asset(name, dest_folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    LIB.set_material_instance_parent(mi, parent)
    return mi


def import_calming_incense():
    manifest = json.loads((INCENSE_SRC / "manifest_calming_incense.json").read_text(encoding="utf-8"))
    tex_man  = json.loads((INCENSE_SRC / "textures_manifest.json").read_text(encoding="utf-8"))["CalmingIncense"]

    # 1. Import 1024x256 waistband PBR textures
    bc  = import_tex(tex_man["bc"],     POTION_DEST_TEX, "T_PotionLabel_CalmingIncense_BC",  "BC",  1024)
    orm = import_tex(tex_man["orm"],    POTION_DEST_TEX, "T_PotionLabel_CalmingIncense_ORM", "ORM", 1024)
    nrm = import_tex(tex_man["normal"], POTION_DEST_TEX, "T_PotionLabel_CalmingIncense_N",   "N",   1024)

    # 2. Build MI_Potion_Label_CalmingIncense, MI_Potion_Wax_Jade, MI_Potion_CalmingIncense
    m_label = u.load_asset(f"{POTION_DEST_MAT}/M_Potion_Label")
    m_wax   = u.load_asset(f"{POTION_DEST_MAT}/M_Potion_Wax")
    ref_liq = u.load_asset(f"{POTION_DEST_MAT}/MI_Potion_Purify") or u.load_asset(f"{POTION_DEST_MAT}/MI_Potion_Health")
    if not (m_label and m_wax and ref_liq):
        raise RuntimeError("Missing shared PotionTiersV1 master materials!")

    mi_label = create_or_update_mi(POTION_DEST_MAT, "MI_Potion_Label_CalmingIncense", m_label)
    LIB.set_material_instance_texture_parameter_value(mi_label, "BaseColorTex", bc)
    LIB.set_material_instance_texture_parameter_value(mi_label, "OrmTex", orm)
    LIB.set_material_instance_texture_parameter_value(mi_label, "NormalTex", nrm)
    LIB.update_material_instance(mi_label)
    save_asset(mi_label)

    mi_wax_jade = create_or_update_mi(POTION_DEST_MAT, "MI_Potion_Wax_Jade", m_wax)
    LIB.set_material_instance_vector_parameter_value(mi_wax_jade, "WaxColor", u.LinearColor(0.032, 0.25, 0.135, 1.0))
    LIB.set_material_instance_scalar_parameter_value(mi_wax_jade, "WaxRoughness", 0.24)
    LIB.update_material_instance(mi_wax_jade)
    save_asset(mi_wax_jade)

    # Liquid MI cloned from MI_Potion_Purify -> rich deep celadon-jade herbal oil with warm luminous rim!
    liq_pkg = f"{POTION_DEST_MAT}/MI_Potion_CalmingIncense"
    mi_liq = u.load_asset(liq_pkg) if EAL.does_asset_exist(liq_pkg) else TOOLS.duplicate_asset("MI_Potion_CalmingIncense", POTION_DEST_MAT, ref_liq)
    vec_params = [str(vp.parameter_info.name) for vp in ref_liq.get_editor_property("vector_parameter_values")]
    for vname in vec_params:
        ln = vname.lower()
        col = (0.14, 0.72, 0.42, 1.0) if any(k in ln for k in ("emiss", "glow", "rim", "scatter", "bright", "edge", "top")) else (0.04, 0.44, 0.24, 1.0)
        LIB.set_material_instance_vector_parameter_value(mi_liq, vname, u.LinearColor(*col))
    LIB.update_material_instance(mi_liq)
    save_asset(mi_liq)

    shared_mats = {
        "Glass":  u.load_asset(f"{POTION_DEST_MAT}/M_Potion_Glass"),
        "Liquid": mi_liq,
        "Cork":   u.load_asset(f"{POTION_DEST_MAT}/M_Potion_Cork"),
        "Trim":   u.load_asset(f"{POTION_DEST_MAT}/MI_Potion_Trim_Bronze"),
        "Brass":  u.load_asset(f"{POTION_DEST_MAT}/M_Potion_Brass"),
        "Wax":    mi_wax_jade,
        "Label":  mi_label,
    }
    for k, v in shared_mats.items():
        if v is None:
            raise RuntimeError(f"Missing shared material for slot {k}")

    # 3. Import all 4 LODGroup meshes (Shell, Liquid, Stopper, Closed)
    mesh_report = {}
    for part_name, pinfo in manifest["parts"].items():
        mname = pinfo["name"]
        mpath = f"{POTION_DEST}/{mname}"
        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_materials = False
        opts.import_textures = False
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

        imp = opts.static_mesh_import_data
        imp.combine_meshes = False
        imp.import_mesh_lo_ds = True
        imp.auto_generate_collision = False
        imp.one_convex_hull_per_ucx = True
        imp.generate_lightmap_u_vs = False
        imp.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

        task = u.AssetImportTask()
        task.filename = pinfo["file"]
        task.destination_path = POTION_DEST
        task.destination_name = mname
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = opts
        TOOLS.import_asset_tasks([task])

        sm = u.load_asset(mpath)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"StaticMesh import failed: {mpath}")

        slots = []
        for idx, slot in enumerate(sm.static_materials):
            sn = str(slot.material_slot_name)
            slots.append(sn)
            if sn not in shared_mats:
                raise RuntimeError(f"Unexpected slot '{sn}' on {mname}")
            sm.set_material(idx, shared_mats[sn])

        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
        if SM_SUB and sm.get_num_lods() >= 3:
            SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.25, 0.10])
        save_asset(sm)
        mesh_report[mname] = {"lods": sm.get_num_lods(), "slots": slots, "tris": pinfo["lods_tris"]}
        u.log(f"[CalmingIncense] IMPORTED {mname} lods={sm.get_num_lods()} slots={slots}")

    # 4. Import 512x1024 RGBA icon to /Game/ColdSteelData/Icons/calming_incense_oil
    import_tex(str(CONTENT_ROOT / "ColdSteelData/Icons/calming_incense_oil.png"), "/Game/ColdSteelData/Icons", "calming_incense_oil", "UI")
    u.log("[CalmingIncense] IMPORTED icon /Game/ColdSteelData/Icons/calming_incense_oil")
    return mesh_report


def build_pickup_simple_mat(name: str, rgb, rough: float, subsurf: bool = False):
    EAL.make_directory(IRIS_DEST_MAT)
    path = f"{IRIS_DEST_MAT}/{name}"
    m = u.load_asset(path)
    if not m:
        m = TOOLS.create_asset(name, IRIS_DEST_MAT, u.Material, u.MaterialFactoryNew())
    LIB.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", True)

    c = LIB.create_material_expression(m, u.MaterialExpressionConstant3Vector, -320, -120)
    c.constant = u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)
    LIB.connect_material_property(c, "", u.MaterialProperty.MP_BASE_COLOR)

    r = LIB.create_material_expression(m, u.MaterialExpressionConstant, -260, 40)
    r.r = rough
    LIB.connect_material_property(r, "", u.MaterialProperty.MP_ROUGHNESS)

    sp = LIB.create_material_expression(m, u.MaterialExpressionConstant, -260, 140)
    sp.r = 0.35
    LIB.connect_material_property(sp, "", u.MaterialProperty.MP_SPECULAR)

    if subsurf:
        em = LIB.create_material_expression(m, u.MaterialExpressionConstant3Vector, -320, 260)
        em.constant = u.LinearColor(rgb[0] * 0.08, rgb[1] * 0.08, rgb[2] * 0.08, 1.0)
        LIB.connect_material_property(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    errs = LIB.recompile_material(m)
    if errs:
        raise RuntimeError(f"Material compile error on {name}: {errs}")
    save_asset(m)
    return m


def import_spring_iris():
    manifest = json.loads((IRIS_SRC / "spring_iris_manifest.json").read_text(encoding="utf-8"))
    EAL.make_directory(IRIS_DEST_MESH)
    EAL.make_directory(IRIS_DEST_MAT)

    # 1. Non-destructive backup of original SM_HM_A40_Bank.uasset before updating
    orig_bank_file = CONTENT_ROOT / "Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Bank.uasset"
    bak_bank_file  = BACKUP_DIR / "SM_HM_A40_Bank.uasset"
    if orig_bank_file.exists() and not bak_bank_file.exists():
        shutil.copy2(orig_bank_file, bak_bank_file)
        u.log(f"[SpringIris] Backed up original SM_HM_A40_Bank.uasset -> {bak_bank_file}")

    # Load exact shared T3 bank material (M_HM_A41_Tideline; runtime also swaps M_CW2_Stone when ClearwaterV2 active!)
    mat_bank = u.load_asset("/Game/Dungeons/HedgeMaze/PlanA41/Materials/M_HM_A41_Tideline")
    if not mat_bank:
        mat_bank = u.load_asset("/Game/Dungeons/HedgeMaze/PlanA40/Materials/M_HM_A40_Court")
    if not mat_bank:
        raise RuntimeError("Missing M_HM_A41_Tideline / M_HM_A40_Court!")

    def import_static(fbx_path: str, dest_dir: str, name: str, enable_nanite: bool):
        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_materials = False
        opts.import_textures = False
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

        imp = opts.static_mesh_import_data
        imp.combine_meshes = True
        imp.import_mesh_lo_ds = False
        imp.auto_generate_collision = False
        imp.generate_lightmap_u_vs = False
        imp.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

        task = u.AssetImportTask()
        task.filename = fbx_path
        task.destination_path = dest_dir
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = opts
        TOOLS.import_asset_tasks([task])

        sm = u.load_asset(f"{dest_dir}/{name}")
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Failed importing {dest_dir}/{name}")
        sm.modify()
        SM_SUB.remove_collisions(sm)
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = enable_nanite
        if enable_nanite:
            ns.explicit_tangents = True
            ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
            ns.fallback_percent_triangles = 0.22
        sm.set_editor_property("nanite_settings", ns)
        return sm

    # 2. Re-import SM_HM_A40_Bank (without the 8 extracted white iris stalks; all 423 sedges/ferns/stones intact!)
    sm_bank = import_static(manifest["bank_fbx"], "/Game/Dungeons/HedgeMaze/PlanA40/Meshes", "SM_HM_A40_Bank", True)
    sm_bank.set_material(0, mat_bank)
    save_asset(sm_bank)
    u.log(f"[SpringIris] UPDATED SM_HM_A40_Bank tris={sm_bank.get_num_triangles(0)} nanite=True")

    # 3. Import the 8 individual harvestable stalk meshes (Non-Nanite for crisp green CustomDepth outline!)
    stalk_report = []
    for st in manifest["stalks"]:
        sm = import_static(st["fbx"], IRIS_DEST_MESH, st["name"], False)
        sm.set_material(0, mat_bank)
        save_asset(sm)
        b = sm.get_bounding_box()
        stalk_report.append({
            "index": st["index"],
            "name": st["name"],
            "asset": sm.get_path_name(),
            "tris": int(sm.get_num_triangles(0)),
            "lo": [round(float(b.min.x), 2), round(float(b.min.y), 2), round(float(b.min.z), 2)],
            "hi": [round(float(b.max.x), 2), round(float(b.max.y), 2), round(float(b.max.z), 2)],
            # Verified UE transform from PlanA40 slots.json vs kit.json: UE = (+X*100, -Y*100, +Z*100)
            "ue_root_cm": [round(st["blender_root_m"][0] * 100.0, 2), round(-st["blender_root_m"][1] * 100.0, 2), 0.0],
            "ue_blossom_local_cm": [
                round(st["blender_blossom_local_m"][0] * 100.0, 2),
                round(-st["blender_blossom_local_m"][1] * 100.0, 2),
                round(st["blender_blossom_local_m"][2] * 100.0, 2),
            ],
            "ue_blossom_z_cm": [round(st["blender_blossom_z_m"][0] * 100.0, 2), round(st["blender_blossom_z_m"][1] * 100.0, 2)],
        })
        u.log(f"[SpringIris] IMPORTED {st['name']} tris={sm.get_num_triangles(0)} ue_root={stalk_report[-1]['ue_root_cm']}")

    # 4. Import Hero Ground-Pickup Mesh SM_HM_T3_SpringIris_Pickup + lightweight opaque botanical materials
    pick_mats = {
        "PetalIvory":     build_pickup_simple_mat("M_HM_SpringIris_PetalIvory",     (0.84, 0.86, 0.82), 0.36, True),
        "PetalBlueWhite": build_pickup_simple_mat("M_HM_SpringIris_PetalBlueWhite", (0.66, 0.78, 0.84), 0.34, True),
        "BeardHoney":     build_pickup_simple_mat("M_HM_SpringIris_BeardHoney",     (0.86, 0.48, 0.05), 0.42, True),
        "StemReed":       build_pickup_simple_mat("M_HM_SpringIris_StemReed",       (0.08, 0.21, 0.07), 0.50, False),
        "LeafBlueGreen":  build_pickup_simple_mat("M_HM_SpringIris_LeafBlueGreen",  (0.06, 0.19, 0.12), 0.46, False),
    }
    sm_pick = import_static(manifest["pickup_fbx"], IRIS_DEST_MESH, "SM_HM_T3_SpringIris_Pickup", False)
    for idx, slot in enumerate(sm_pick.static_materials):
        sn = str(slot.material_slot_name)
        if sn in pick_mats:
            sm_pick.set_material(idx, pick_mats[sn])
    save_asset(sm_pick)
    u.log(f"[SpringIris] IMPORTED SM_HM_T3_SpringIris_Pickup tris={sm_pick.get_num_triangles(0)}")

    # 5. Import official 512x1024 RGBA icon to /Game/ColdSteelData/Icons/Forageables/sunken_spring_iris
    import_tex(
        str(CONTENT_ROOT / "ColdSteelData/Icons/Forageables/sunken_spring_iris.png"),
        "/Game/ColdSteelData/Icons/Forageables",
        "sunken_spring_iris",
        "UI",
    )
    u.log("[SpringIris] IMPORTED icon /Game/ColdSteelData/Icons/Forageables/sunken_spring_iris")

    (IRIS_SRC / "ue_stalks_table.json").write_text(json.dumps(stalk_report, indent=2), encoding="utf-8")
    return stalk_report


def snap_d3d12_verification(stalk_report):
    """Capture real UE 5.8 D3D12 SM6 verification renders for BOTH Calming Incense Oil & Sunken Spring Irises."""
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    ed_sub    = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    world     = ed_sub.get_editor_world()
    u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")

    def clear_world():
        for a in list(actor_sub.get_all_level_actors()):
            try:
                actor_sub.destroy_actor(a)
            except Exception:
                pass

    def make_capture(res_x, res_y, bias=0.25):
        rt = u.RenderingLibrary.create_render_target2d(world, res_x, res_y, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
        cap = cap_actor.capture_component2d
        cap.texture_target = rt
        cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cap.set_editor_property("capture_every_frame", False)
        cap.set_editor_property("capture_on_movement", False)
        cap.set_editor_property("always_persist_rendering_state", True)
        pp = cap.get_editor_property("post_process_settings")
        for prop, val in {
            "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
            "auto_exposure_apply_physical_camera_exposure": False,
            "auto_exposure_bias": bias,
            "bloom_intensity": 0.12,
            "vignette_intensity": 0.14,
        }.items():
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, val)
        cap.set_editor_property("post_process_settings", pp)
        return cap_actor, cap, rt

    def warmup_and_snap(cap_actor, cap, rt, cam_loc, target, fov, out_path: Path):
        if out_path.exists():
            out_path.unlink()
        rot = u.MathLibrary.find_look_at_rotation(cam_loc, target)
        cap_actor.set_actor_location_and_rotation(cam_loc, rot, False, True)
        cap.fov_angle = float(fov)
        u.AutomationLibrary.finish_loading_before_screenshot()
        # Trigger visibility & shader requests FIRST, then synchronously flush ALL shader compilation!
        cap.capture_scene()
        if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
            u.ForestVillageRegion.flush_all_shader_compilation()
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(6):
            cap.capture_scene()
            time.sleep(0.04)
        u.RenderingLibrary.export_render_target(world, rt, str(out_path.parent), out_path.name)
        sz = out_path.stat().st_size if out_path.exists() else 0
        u.log(f"[D3D12-Verify] Snapped {out_path.name} size={sz}")

    # --- SHOT A: Calming Incense Oil side-by-side with Purify Elixir & HP Special in UE 5.8 D3D12 ---
    clear_world()
    cube = u.load_asset("/Engine/BasicShapes/Cube")
    bmat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl, col in (
        (u.Vector(0, 0, -2.0),     u.Vector(8.0, 5.0, 0.04), (0.14, 0.15, 0.18)),
        (u.Vector(0, 140.0, 60.0), u.Vector(8.0, 0.1, 3.0),  (0.18, 0.20, 0.24)),
        (u.Vector(-220, 0, 60.0),  u.Vector(0.1, 5.0, 3.0),  (0.15, 0.17, 0.21)),
        (u.Vector( 220, 0, 60.0),  u.Vector(0.1, 5.0, 3.0),  (0.15, 0.17, 0.21)),
    ):
        a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        a.static_mesh_component.set_static_mesh(cube)
        a.static_mesh_component.set_world_scale3d(scl)
        a.static_mesh_component.set_cast_shadow(False)
        if bmat:
            mid = a.static_mesh_component.create_dynamic_material_instance(0, bmat)
            if mid:
                mid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))

    # Match exact PotionTiersV2 studio lighting from verify_potions_v2_d3d12.py!
    for pitch, yaw, inten, rgb, sh in (
        (-26.0,  62.0, 3.2, (1.00, 0.97, 0.92), True),
        (-14.0, 118.0, 2.3, (0.94, 0.97, 1.00), False),
        (-20.0, -72.0, 2.2, (0.96, 0.98, 1.00), False),
    ):
        dl = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 260), u.Rotator(0, pitch, yaw))
        lc = dl.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(inten))
        lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
        lc.set_editor_property("cast_shadows", bool(sh))
    sl = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 200), u.Rotator(0, 0, 0))
    sl.light_component.set_editor_property("intensity", 0.65)
    sl.light_component.set_editor_property("real_time_capture", False)
    sl.light_component.recapture_sky()

    def spawn_bottle(mesh_path, x_cm, yaw_deg, height_cm, overrides):
        a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(x_cm, 0, 0), u.Rotator(0, 0, yaw_deg))
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        sm = u.load_asset(mesh_path)
        smc.set_static_mesh(sm)
        for sname, mpath in overrides.items():
            idx = smc.get_material_index(u.Name(sname))
            if idx >= 0:
                mat = u.load_asset(mpath)
                if mat:
                    smc.set_material(idx, mat)
        b = sm.get_bounds()
        sc = height_cm / max(2.0 * b.box_extent.z, 0.01)
        a.set_actor_scale3d(u.Vector(sc, sc, sc))
        min_z = (b.origin.z - b.box_extent.z) * sc
        a.set_actor_location(u.Vector(x_cm, 0.0, -min_z), False, False)

    # Note: From camera at -Y looking +Y, screen-left is +X, screen-right is -X, and yaw=180 faces camera!
    # Screen Left -> Right: purify_elixir | calming_incense_oil (front) | calming_incense_oil (3/4 angle) | hp_potion_special
    spawn_bottle(f"{POTION_DEST}/SM_Potion_Purify_Closed", 21.0, 180.0, 19.0, {
        "Liquid": f"{POTION_DEST_MAT}/MI_Potion_Purify",
        "Label":  f"{POTION_DEST_MAT}/MI_Potion_Label_Purify",
    })
    spawn_bottle(f"{POTION_DEST}/SM_Potion_CalmingIncense_Closed",  7.0, 180.0, 19.0, {})
    spawn_bottle(f"{POTION_DEST}/SM_Potion_CalmingIncense_Closed", -7.0, 138.0, 19.0, {})
    spawn_bottle(f"{POTION_DEST}/SM_Potion_Special_Closed", -21.0, 180.0, 19.0, {
        "Liquid": f"{POTION_DEST_MAT}/MI_Potion_Health",
        "Label":  f"{POTION_DEST_MAT}/MI_Potion_Label_HpT4",
        "Wax":    f"{POTION_DEST_MAT}/MI_Potion_Wax_Crimson",
    })

    cap_a, cap_c, rt = make_capture(1600, 900, bias=0.22)
    warmup_and_snap(cap_a, cap_c, rt, u.Vector(0.0, -98.0, 14.5), u.Vector(0.0, 0.0, 9.5), 32.0, INCENSE_REV / "CalmingIncenseOil_UE5_D3D12_Verify.png")

    # --- SHOT B: T3 Sunken Fountain Pool Assembly (split SM_HM_A40_Bank + 8 individual SM_HM_T3_SpringIris_01..08 + Steps/Font/Water!) ---
    clear_world()
    sl2 = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500), u.Rotator(0, 0, 0))
    sl2.light_component.set_editor_property("intensity", 2.0)
    sl2.light_component.set_editor_property("real_time_capture", False)
    sl2.light_component.recapture_sky()
    for pitch, yaw, inten, rgb, sh in (
        (-38.0,  42.0, 4.8, (0.94, 0.97, 1.00), True),
        (-28.0, -140.0, 2.2, (1.00, 0.88, 0.72), False),
    ):
        dl2 = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 600), u.Rotator(0, pitch, yaw))
        lc2 = dl2.get_component_by_class(u.DirectionalLightComponent)
        lc2.set_mobility(u.ComponentMobility.MOVABLE)
        lc2.set_editor_property("intensity", float(inten))
        lc2.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
        lc2.set_editor_property("cast_shadows", bool(sh))

    mat_tide = u.load_asset("/Game/Fluids/ClearwaterV2/M_CW2_Stone") or u.load_asset("/Game/Dungeons/HedgeMaze/PlanA41/Materials/M_HM_A41_Tideline")
    mat_water = u.load_asset("/Game/Fluids/ClearwaterV2/MI_CW2_Spring") or u.load_asset("/Game/Dungeons/HedgeMaze/PlanA41/Materials/MI_HM_A41_Spring")

    def spawn_part(mesh_path, loc, mat_override=None):
        a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        sm = u.load_asset(mesh_path)
        if sm:
            a.static_mesh_component.set_static_mesh(sm)
            if mat_override:
                a.static_mesh_component.set_material(0, mat_override)
        return a

    spawn_part("/Game/Dungeons/HedgeMaze/PlanA41/Meshes/SM_HM_A41_Steps", u.Vector(0, 0, 0), mat_tide)
    spawn_part("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Font",  u.Vector(0, 0, 0), mat_tide)
    spawn_part("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Rose",  u.Vector(0, 0, 0), mat_tide)
    spawn_part("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Bank",  u.Vector(0, 0, 0), mat_tide)
    spawn_part("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Pool",  u.Vector(0, 0, -32.1), mat_water)

    # Spawn all 8 separated harvestable iris stalks at their exact ue_root_cm positions!
    for st in stalk_report:
        rx, ry, rz = st["ue_root_cm"]
        spawn_part(f"{IRIS_DEST_MESH}/{st['name']}", u.Vector(rx, ry, rz), mat_tide)

    # Also place the dropped pickup sprig on the dry stone apron beside the SW clump for direct inspection!
    spawn_part(f"{IRIS_DEST_MESH}/SM_HM_T3_SpringIris_Pickup", u.Vector(-475.0, 215.0, 1.0), None)

    cap_a2, cap_c2, rt2 = make_capture(1600, 900, bias=0.45)
    # Shot B1: Close-up on the 4-stalk SW clump + dry pickup sprig on apron
    warmup_and_snap(cap_a2, cap_c2, rt2, u.Vector(-590.0, 390.0, 145.0), u.Vector(-375.0, 212.0, 12.0), 46.0, IRIS_REV / "01_SunkenSpringIris_SW_Clump_D3D12.png")
    # Shot B2: Diagonal full sunken pool overview showing all 4 corners
    warmup_and_snap(cap_a2, cap_c2, rt2, u.Vector(-620.0, 560.0, 310.0), u.Vector(0.0, 0.0, -15.0), 56.0, IRIS_REV / "02_SunkenSpringIris_Pool_Overview_D3D12.png")


def main():
    if os.getenv("INCENSE_REIMPORT_SHOT") == "1":
        incense_rep = import_calming_incense()
        iris_rep = json.loads((IRIS_SRC / "ue_stalks_table.json").read_text(encoding="utf-8"))
        snap_d3d12_verification(iris_rep)
        u.log(f"INCENSE_REIMPORT_SHOT_OK=1 incense_meshes={len(incense_rep)}")
        return
    if os.getenv("SHOTS_ONLY") == "1":
        iris_rep = json.loads((IRIS_SRC / "ue_stalks_table.json").read_text(encoding="utf-8"))
        snap_d3d12_verification(iris_rep)
        u.log(f"COMBINED_UE5_SHOTS_OK=1 iris_stalks={len(iris_rep)}")
        return
    incense_rep = import_calming_incense()
    iris_rep = import_spring_iris()
    if os.getenv("SKIP_D3D12_SHOTS") != "1":
        snap_d3d12_verification(iris_rep)
    u.log(f"COMBINED_UE5_IMPORT_OK=1 incense_meshes={len(incense_rep)} iris_stalks={len(iris_rep)}")


main()
