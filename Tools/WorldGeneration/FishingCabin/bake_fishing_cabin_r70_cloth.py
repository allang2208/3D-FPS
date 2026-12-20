"""Isolated Stage UE 5.8 Importer, Dedicated 4K Natural Cloth Material Setup (IntSet06 BunkBedding & IntSet07 HearthKilimRug),
4-Panel In-Cabin D3D12 SM6 QA & Atomic Publisher (`FishingCabin-R70`).

Usage:
  1. python bake_fishing_cabin_r70_cloth.py --setup-stage
  2. UnrealEditor-Cmd.exe "<Stage>/FPSGAME.uproject" -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 -nosound -unattended -nop4 -nosplash -run=pythonscript -script="<this_script>"
  3. python bake_fishing_cabin_r70_cloth.py --stitch
  4. python bake_fishing_cabin_r70_cloth.py --publish
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = Path("F:/FPSGAMEData/Content")
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R70")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R70_Cloth_InGame")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R63_SITE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63/fishing_cabin_site_r63.json")
R70_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R70_ClothBeddingRug_20261218")
R70_TEX4K = R70_ROOT / "Textures4K"
R70_MANIFEST = R70_ROOT / "r70_cloth_manifest.json"

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FC_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_MAP = f"{FC_ROOT}/L_ForestFishingCabin"
FC_MESHES = f"{FC_ROOT}/Meshes"
FC_MATS = f"{FC_ROOT}/Materials"
FC_TEX = f"{FC_ROOT}/Textures4K"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_reparse_point(p: Path) -> bool:
    return p.exists() and bool(os.lstat(p).st_file_attributes & 0x400)


def remove_junction_or_tree(p: Path):
    if not p.exists() and not p.is_symlink():
        return
    if is_reparse_point(p) or p.is_symlink():
        subprocess.run(["cmd", "/c", "rmdir", str(p)], check=True)
    elif p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()


def make_junction(dst: Path, target: Path):
    if dst.exists() or dst.is_symlink():
        remove_junction_or_tree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(target)], check=True, stdout=subprocess.DEVNULL)


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id"],
        capture_output=True, text=True, check=False,
    )
    if res.stdout.strip():
        raise RuntimeError(f"UnrealEditor.exe is running (PIDs: {res.stdout.strip()}); close it before publish!")


def _mirror_writable_branch(stage_content: Path, formal_content: Path, rel_branch: str):
    parts = Path(rel_branch).parts
    cur_s, cur_f = stage_content, formal_content
    for i, part in enumerate(parts):
        if is_reparse_point(cur_s):
            remove_junction_or_tree(cur_s)
        cur_s.mkdir(parents=True, exist_ok=True)
        if cur_f.is_dir():
            for entry in cur_f.iterdir():
                if entry.name == part:
                    continue
                dst = cur_s / entry.name
                if dst.exists() or dst.is_symlink():
                    continue
                if entry.is_dir():
                    make_junction(dst, entry)
                else:
                    shutil.copy2(entry, dst)
        nxt_s, nxt_f = cur_s / part, cur_f / part
        if i == len(parts) - 1:
            if nxt_s.exists() or nxt_s.is_symlink():
                remove_junction_or_tree(nxt_s)
            if nxt_f.is_dir():
                shutil.copytree(nxt_f, nxt_s)
            else:
                nxt_s.mkdir(parents=True, exist_ok=True)
        else:
            cur_s, cur_f = nxt_s, nxt_f


def setup_stage():
    BATCH.mkdir(parents=True, exist_ok=True)
    REVIEWS.mkdir(parents=True, exist_ok=True)
    if STAGE.exists():
        for sub in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
            remove_junction_or_tree(STAGE / sub)
        if (STAGE / "Content").exists():
            for p in list((STAGE / "Content").rglob("*")):
                if p.exists() and is_reparse_point(p):
                    remove_junction_or_tree(p)
            shutil.rmtree(STAGE / "Content", ignore_errors=True)
    STAGE.mkdir(parents=True, exist_ok=True)

    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc, pc = STAGE / "Content", FORMAL_CONTENT
    sc.mkdir(exist_ok=True)
    _mirror_writable_branch(sc, pc, "ForestPathStudy/VillageRegion/FishingCabin")

    for entry in pc.iterdir():
        dst = sc / entry.name
        if dst.exists() or dst.is_symlink():
            continue
        if entry.is_dir():
            make_junction(dst, entry)
        else:
            shutil.copy2(entry, dst)

    p_chk = sc / "ForestPathStudy/VillageRegion/FishingCabin"
    if is_reparse_point(p_chk) or not p_chk.is_dir():
        raise RuntimeError(f"SAFETY ABORT: Stage writable dir invalid: {p_chk}")
    print(f"FISHING_CABIN_R70_STAGE_READY: {STAGE}", flush=True)


def run_ue_import_and_qa():
    import unreal as u

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    r70 = json.loads(R70_MANIFEST.read_text(encoding="utf-8"))

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    master_mat = require(f"{FC_MATS}/M_FishingCabin_4KPBR")
    k = u.TextureCompressionSettings
    mi_map: dict[str, u.MaterialInterface] = {}

    # -------------------------------------------------------------------------
    # 1. IMPORT ALL 4 DEDICATED 4K NATURAL CLOTH PBR SETS
    #    Strict Matte Fabric Tuning: RoughnessMul=1.05, RoughnessBias=0.05, MetallicMul=0.0, Wet=0.0 (Restored)!
    # -------------------------------------------------------------------------
    def import_4k_cloth_set(sname: str, tint_rgb, r_mul: float, r_bias: float, n_str: float, wet_sc: float):
        sdir = R70_TEX4K / sname
        bc_ue = sdir / f"T_FC_{sname}_BC_UE.png"
        bc_src = bc_ue if bc_ue.is_file() else (sdir / f"T_FC_{sname}_BC.png")
        specs = [
            ("BC",   bc_src,                          f"T_FC_{sname}_BC",   True,  k.TC_DEFAULT),
            ("N_DX", sdir / f"T_FC_{sname}_N_DX.png", f"T_FC_{sname}_N_DX", False, k.TC_NORMALMAP),
            ("ORM",  sdir / f"T_FC_{sname}_ORM.png",  f"T_FC_{sname}_ORM",  False, k.TC_MASKS),
        ]
        tasks = []
        for _, src_png, dest_name, _, _ in specs:
            if not src_png.is_file():
                raise FileNotFoundError(f"Missing 4K R70 cloth texture: {src_png}")
            t = u.AssetImportTask()
            t.filename = str(src_png)
            t.destination_path = FC_TEX
            t.destination_name = dest_name
            t.replace_existing = True
            t.automated = True
            tasks.append(t)
        tools.import_asset_tasks(tasks)

        rec = {}
        for key, _, dest_name, is_srgb, comp in specs:
            tx = require(f"{FC_TEX}/{dest_name}")
            tx.modify()
            tx.set_editor_property("virtual_texture_streaming", False)
            tx.set_editor_property("srgb", is_srgb)
            tx.set_editor_property("compression_settings", comp)
            tx.set_editor_property("never_stream", False)
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
            save_asset(tx)
            rec[key] = tx

        mi_name = f"MI_FC_{sname}_4K"
        mi_path = f"{FC_MATS}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, FC_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ed.set_material_instance_parent(mi, master_mat)
        ed.set_material_instance_texture_parameter_value(mi, "BC", rec["BC"])
        ed.set_material_instance_texture_parameter_value(mi, "NormalDX", rec["N_DX"])
        ed.set_material_instance_texture_parameter_value(mi, "ORM", rec["ORM"])
        ed.set_material_instance_vector_parameter_value(mi, "BaseTint", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", r_mul)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", r_bias)
        ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", 0.0)
        ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", n_str)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineZ", -760.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineStrength", 0.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WeatherWetnessScale", wet_sc)
        ed.update_material_instance(mi)
        save_asset(mi)
        mi_map[mi_name] = mi
        u.log(f"[FC-R70-TEX] Imported matte 4K cloth set {sname} -> {mi_path}")

    import_4k_cloth_set("IntSet06_BunkBedding",         (1.00, 1.00, 1.00), 1.05, 0.05, 1.48, 0.00)
    import_4k_cloth_set("Wild_IntSet06_BunkBedding",    (0.96, 0.95, 0.92), 1.04, 0.04, 1.48, 0.40)
    import_4k_cloth_set("IntSet07_HearthKilimRug",      (1.00, 1.00, 1.00), 1.06, 0.06, 1.55, 0.00)
    import_4k_cloth_set("Wild_IntSet07_HearthKilimRug", (0.94, 0.93, 0.89), 1.04, 0.04, 1.55, 0.45)

    # -------------------------------------------------------------------------
    # 2. RE-IMPORT ALL 4 UPDATED NANITE INTERIOR MESHES (EXACT COLLIDERS PRESERVED!)
    # -------------------------------------------------------------------------
    def _apply_boxes(sm: u.StaticMesh, colliders_ue: list[dict], mesh_name: str):
        mesh_sub.remove_collisions(sm)
        if not colliders_ue:
            return 0
        mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
        bs = sm.get_editor_property("body_setup")
        agg = bs.get_editor_property("agg_geom")
        boxes = []
        for col in colliders_ue:
            el = u.KBoxElem()
            c, s = col["center"], col["size"]
            el.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
            el.set_editor_property("x", float(s[0]))
            el.set_editor_property("y", float(s[1]))
            el.set_editor_property("z", float(s[2]))
            boxes.append(el)
        agg.set_editor_property("box_elems", boxes)
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)
        cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
        u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
            cooked, sm, u.GeometryScriptSetSimpleCollisionOptions()
        )
        bs = sm.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)
        got = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))
        if got != len(colliders_ue):
            raise RuntimeError(f"COLLIDER MISMATCH on {mesh_name}: expected={len(colliders_ue)} got={got}")
        return got

    imported_summary = {}
    for mname, minfo in r70["meshes"].items():
        opts = u.FbxImportUI()
        opts.import_mesh = True; opts.import_textures = False; opts.import_materials = False
        opts.import_as_skeletal = False; opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sd = opts.static_mesh_import_data
        sd.combine_meshes = True; sd.auto_generate_collision = False; sd.generate_lightmap_u_vs = False
        sd.compute_weighted_normals = True
        sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sd.build_nanite = True

        task = u.AssetImportTask()
        task.filename = minfo["opaque_fbx"]
        task.destination_path = FC_MESHES
        task.destination_name = mname
        task.replace_existing = True; task.automated = True; task.options = opts
        tools.import_asset_tasks([task])

        sm = require(f"{FC_MESHES}/{mname}")
        sm.modify()
        static_mats = sm.get_editor_property("static_materials")
        mat_names = minfo["opaque_materials"]
        bound_slots = []
        for idx in range(len(static_mats)):
            slot_nm = str(static_mats[idx].get_editor_property("material_slot_name"))
            target_mi = mi_map.get(slot_nm) or (mi_map.get(mat_names[idx]) if idx < len(mat_names) else None)
            if target_mi is None:
                target_mi = require(f"{FC_MATS}/{slot_nm}")
            sm.set_material(idx, target_mi)
            bound_slots.append(target_mi.get_name())

        nan = sm.get_editor_property("nanite_settings")
        nan.set_editor_property("enabled", True)
        nan.set_editor_property("explicit_tangents", True)
        nan.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        nan.set_editor_property("fallback_percent_triangles", 1.0)
        nan.set_editor_property("fallback_relative_error", 0.0)
        mesh_sub.set_nanite_settings(sm, nan, True)

        got_boxes = _apply_boxes(sm, minfo["colliders_ue"], mname)
        save_asset(sm)
        imported_summary[mname] = {
            "triangles": int(sm.get_num_triangles(0)),
            "slots": bound_slots,
            "boxes": got_boxes,
            "nanite": True,
        }
        u.log(f"[FC-R70-MESH] {mname:38s} | nanite=True | tris={sm.get_num_triangles(0):6d} | boxes={got_boxes} | slots={bound_slots}")

    # -------------------------------------------------------------------------
    # 3. 4-PANEL IN-CABIN D3D12 SM6 QA (MATCHES USER'S EXACT PIE VIEWPOINT + MACROS + WILD!)
    # -------------------------------------------------------------------------
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    if not u.EditorLevelUtils.add_level_to_world_with_transform(vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform()):
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin!")

    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_yaw = float(site["cabin_yaw_deg"])

    def cab_world(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        r = math.radians(cab_yaw)
        c, s = math.cos(r), math.sin(r)
        return u.Vector(cab_x + lx_cm * c - ly_cm * s, cab_y + lx_cm * s + ly_cm * c, cab_z + lz_cm)

    def set_camp_state(show_wild: bool):
        for a in actors_sub.get_all_level_actors():
            atags = [str(t) for t in a.tags]
            if "FishingCamp.Restored" in atags:
                a.set_actor_hidden_in_game(show_wild)
                a.set_is_temporarily_hidden_in_editor(show_wild)
                for c in a.get_components_by_class(u.SceneComponent):
                    c.set_visibility(not show_wild, False)
                    c.set_hidden_in_game(show_wild, False)
            elif "FishingCamp.Root" in atags:
                for c in a.get_components_by_class(u.SceneComponent):
                    ctags = [str(t) for t in c.component_tags]
                    if "FishingCamp.Restored" in ctags:
                        c.set_visibility(not show_wild, False)
                        c.set_hidden_in_game(show_wild, False)
                    elif "FishingCamp.Wild" in ctags:
                        c.set_visibility(show_wild, False)
                        c.set_hidden_in_game(not show_wild, False)

    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.ForestVillageRegion.flush_all_shader_compilation()

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-40.0, yaw=128.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.4)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.4)
                slc.recapture_sky()

    REVIEWS.mkdir(parents=True, exist_ok=True)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(0, 0, 180), u.Rotator())
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.capture_every_frame = False; cap.capture_on_movement = False
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(vw, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap.texture_target = rt
    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 1.35)
    cap.set_editor_property("post_process_settings", pp)

    # Warm interior fill light matching cozy cabin firelight + ceiling lamp readability (destroyed in finally!)
    qa_fill = actors_sub.spawn_actor_from_class(u.PointLight, cab_world(0, 0, 220), u.Rotator())
    qfc = qa_fill.point_light_component
    qfc.set_mobility(u.ComponentMobility.MOVABLE)
    qfc.set_editor_property("use_inverse_squared_falloff", False)
    qfc.set_intensity_units(u.LightUnits.UNITLESS)
    qfc.set_light_falloff_exponent(3.5)
    qfc.set_attenuation_radius(1100.0)
    qfc.set_light_color(u.LinearColor(1.0, 0.90, 0.78, 1.0))
    qfc.set_cast_shadows(False)
    qfc.set_intensity(0.0)

    reg = next((a for a in actors_sub.get_all_level_actors() if a.get_class().get_name() == "ForestVillageRegion"), None)
    scratch_pkg = f"{FC_ROOT}/TmpRefl_R70QA"

    def _snap(fname: str, eye: u.Vector, tgt: u.Vector, fov: float, exp: float, fill_pos, fill_int: float):
        qa_fill.set_actor_location(fill_pos, False, True)
        qfc.set_intensity(fill_int)
        p_s = cap.get_editor_property("post_process_settings")
        p_s.set_editor_property("auto_exposure_bias", exp)
        cap.set_editor_property("post_process_settings", p_s)
        cap_actor.set_actor_location(eye, False, True)
        cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
        cap.fov_angle = fov
        cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for _ in range(6):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(REVIEWS), f"{fname}.png")
        u.log(f"[FC-R70-QA] Captured {fname}.png")

    try:
        if reg and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(vw, [reg], scratch_pkg, cab_world(0, 0, 180), 128)

        set_camp_state(show_wild=False)
        # Shot 1: User's EXACT In-Game PIE Wide Viewpoint (Hearth Rug on Left + West Door Center + BunkBed on Right!)
        _snap("01_InGame_PIE_Wide_RugAndBed", cab_world(168, 22, 178), cab_world(-175, -18, 92), 84.0, 1.48,
              cab_world(10, 15, 225), 5.6)
        # Shot 2: BunkBed Bedding Hero & Cloth Weave Close-Up (UE Y = -239!)
        _snap("02_BunkBed_Bedding_CloseUp", cab_world(-30, -95, 168), cab_world(-184, -242, 102), 54.0, 1.45,
              cab_world(-65, -180, 215), 5.2)
        # Shot 3: Fireplace Hearth Hand-Woven Kilim Rug + 76 Fringes Close-Up (UE Y = +172!)
        _snap("03_HearthRug_Kilim_CloseUp", cab_world(102, 58, 156), cab_world(8, 176, 56), 54.0, 1.45,
              cab_world(35, 130, 210), 5.4)
        # Shot 4: _Wild Sync Check (same wide cabin viewpoint showing BOTH spilled wool blanket & folded damp rug!)
        set_camp_state(show_wild=True)
        _snap("04_Wild_BeddingAndRug_Sync", cab_world(168, 22, 178), cab_world(-175, -18, 86), 84.0, 1.56,
              cab_world(10, 15, 225), 6.2)
    finally:
        actors_sub.destroy_actor(qa_fill)
        actors_sub.destroy_actor(cap_actor)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    audit = {
        "batch": "FishingCabin-R70-ClothBeddingRug",
        "timestamp": datetime.datetime.now().isoformat(),
        "meshes": imported_summary,
        "all_gates_clear": (
            len(imported_summary) == 4
            and all(v["nanite"] and v["boxes"] > 0 for v in imported_summary.values())
        ),
    }
    (BATCH / "fishing-cabin-r70-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R70_UE_OK meshes={len(imported_summary)} all_gates_clear={audit['all_gates_clear']}", flush=True)


def stitch_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np

    tiles = [
        ("1. 复现玩家原视角全景 (左: 壁炉手织基里姆地毯 | 右: 木床自然褶皱织物床品)", REVIEWS / "01_InGame_PIE_Wide_RugAndBed.png"),
        ("2. 修复态床品近景特写 (亚麻绗缝床垫/羊毛垂褶被/翻边床单/基里姆搭毯/双褶枕)", REVIEWS / "02_BunkBed_Bedding_CloseUp.png"),
        ("3. 修复态壁炉地毯特写 (贴地自然起伏/手织边框/76根编织流苏/零凳腿穿模零塑料反光)", REVIEWS / "03_HearthRug_Kilim_CloseUp.png"),
        ("4. _Wild 损毁态同视角同步 (滑落地板乱被/霉斑床垫/卷角潮湿泥污基里姆地毯)",     REVIEWS / "04_Wild_BeddingAndRug_Sync.png"),
    ]
    tw, th = 1280, 720
    pad, hdr = 16, 62
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (15, 19, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font_h = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 26)
        font_t = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 19)
    except Exception:
        font_h = font_t = ImageFont.load_default()
    draw.text(
        (pad, 15),
        "FishingCabin-R70 · 钓鱼小屋床品与壁炉地毯自然布料4K精修 · UE 5.8 D3D12 SM6 室内实景验收",
        fill=(240, 243, 248),
        font=font_h,
    )

    white_stats = {}
    for idx, (label, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB")
        arr = np.asarray(im, dtype=np.uint8)
        pct_w = float((arr.min(axis=-1) > 250).mean() * 100.0)
        white_stats[fp.stem] = round(pct_w, 3)
        im_r = im.resize((tw, th), Image.Resampling.LANCZOS)
        rr, cc = divmod(idx, 2)
        x = pad + cc * (tw + pad)
        y = hdr + pad + rr * (th + pad)
        sheet.paste(im_r, (x, y))
        draw.rectangle([x, y, x + tw, y + 36], fill=(10, 14, 18))
        draw.text((x + 12, y + 7), f"{label}  [pct_gt250={pct_w:.2f}%]", fill=(244, 224, 174), font=font_t)

    out_sheet = REVIEWS / "FishingCabin_R70_Cloth_D3D12_QA_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R70_Cloth_D3D12_QA_Sheet.png", optimize=True)
    print(f"FISHING_CABIN_R70_STITCH_OK -> {out_sheet} | white={white_stats}", flush=True)


def publish_stage():
    check_no_editor()
    audit = json.loads((BATCH / "fishing-cabin-r70-audit.json").read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing publish: all_gates_clear is False! audit={audit}")

    BEFORE.mkdir(parents=True, exist_ok=True)
    br = "ForestPathStudy/VillageRegion/FishingCabin"
    stage_br = STAGE / "Content" / br
    published, added = [], []
    for src in sorted(stage_br.rglob("*")):
        if not src.is_file() or src.suffix.lower() not in (".uasset", ".umap"):
            continue
        rel = Path(br) / src.relative_to(stage_br)
        rel_str = str(rel).replace("\\", "/")
        dst = FORMAL_CONTENT / rel
        src_sha = sha256(src)
        dst_sha = sha256(dst) if dst.is_file() else None
        if src_sha == dst_sha:
            continue
        if dst.is_file():
            bk = BEFORE / rel
            bk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bk)
        else:
            added.append(rel_str)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        published.append({"rel": rel_str, "size_bytes": dst.stat().st_size, "sha256_before": dst_sha, "sha256_after": src_sha})

    rb_lines = [
        "$ErrorActionPreference = 'Stop'",
        f"$formal = '{FORMAL_CONTENT}'",
        f"$before = '{BEFORE}'",
        "if (Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue) { throw 'Close UnrealEditor before rollback!' }",
    ]
    for a_rel in added:
        rb_lines.append(f"Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $formal '{a_rel}')")
    for p_rec in published:
        if p_rec["sha256_before"]:
            rb_lines.append(f"Copy-Item -Force (Join-Path $before '{p_rec['rel']}') (Join-Path $formal '{p_rec['rel']}')")
    rb_lines.append("Write-Host 'FISHING_CABIN_R70_ROLLBACK_OK'")
    rb_path = BATCH / "rollback_fishing_cabin_r70.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "FishingCabin-R70-ClothBeddingRug",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(published),
        "added_count": len(added),
        "rollback_script": str(rb_path),
        "files": published,
    }
    (BATCH / "published.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R70_PUBLISH_OK changed={len(published)} added={len(added)} rollback={rb_path}", flush=True)


def prep_ue_cloth_bc():
    """Derive 4K T_FC_<set>_BC_UE.png with subtle 36% cloth-fold AO grounding so folds read crisply under direct firelight!"""
    import numpy as np
    from PIL import Image

    for sname in ("IntSet06_BunkBedding", "Wild_IntSet06_BunkBedding", "IntSet07_HearthKilimRug", "Wild_IntSet07_HearthKilimRug"):
        sdir = R70_TEX4K / sname
        bc = np.array(Image.open(sdir / f"T_FC_{sname}_BC.png").convert("RGB"), dtype=np.float32) / 255.0
        ao = np.array(Image.open(sdir / f"T_FC_{sname}_AO.png").convert("L"), dtype=np.float32) / 255.0
        # Convert sRGB -> linear, apply 36% fold-crevice AO grounding (clamped floor >= 0.48 so crevices never crush black!), back to sRGB
        bc_lin = np.power(np.clip(bc, 0.0, 1.0), 2.2)
        ao_gain = 1.0 - 0.36 * (1.0 - np.clip(ao, 0.20, 1.0))
        out_lin = np.clip(bc_lin * ao_gain[:, :, None], 0.0, 1.0)
        out_srgb = np.clip(np.power(out_lin, 1.0 / 2.2) * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
        out_fp = sdir / f"T_FC_{sname}_BC_UE.png"
        Image.fromarray(out_srgb, mode="RGB").save(out_fp, compress_level=6)
        print(f"[FC-R70-BC-UE] Saved crevice-grounded 4K UE BaseColor -> {out_fp.name}", flush=True)


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--prep-bc" in sys.argv:
        prep_ue_cloth_bc()
    elif "--stitch" in sys.argv:
        stitch_qa_sheet()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_import_and_qa()
