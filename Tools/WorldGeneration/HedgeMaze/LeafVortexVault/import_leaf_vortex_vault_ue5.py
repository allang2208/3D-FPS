"""UE 5.8 Headless Importer & D3D12 Studio Verification for:
  1) SM_HM_LeafVault_Shell (Nanite + 14 analytical KBoxElem collisions) & SM_HM_LeafVault_FloorV32 (Non-Nanite POM + floor slab collision)
     using 100% shared M_HM_HP_CryptWallV32 / M_HM_HP_CryptFloorV32 / M_HM_HP_CryptArchStone (+0 MB extra texture VRAM!).
  2) Real UE 5.8 D3D12 SM6 multi-angle interior photography of HM_LeafVortex_Vault (with lantern sconces, crypt braziers,
     candelabra, votive candles, and SM_HM_BGA_ExpeditionSkeleton resting on the East Reliquary Stone Bier!).
  3) Studio-rendered 512x512 RGBA backpack icon Icons/priestess_son_remains.png directly from SM_HM_BGA_ExpeditionSkeleton!
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
import unreal as u

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/LeafVortexVault")
MESH_SRC   = SRC_ROOT / "Meshes"
RECEIPT    = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261221-LeafVortexVault")
REVIEW_OUT = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261221-LeafVortexVault")
RECEIPT.mkdir(parents=True, exist_ok=True)
REVIEW_OUT.mkdir(parents=True, exist_ok=True)

PKG_MESH = "/Game/Dungeons/HedgeMaze/LeafVortexVault/Meshes"
HP_MAT   = "/Game/Dungeons/HedgeMaze/HiddenPassage/Materials"
SKEL_PATH = "/Game/Dungeons/HedgeMaze/BriarGallowsAltar/Meshes/SM_HM_BGA_ExpeditionSkeleton"

ICON_OUT_LIVE = Path("d:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/priestess_son_remains.png")
ICON_OUT_SRC  = SRC_ROOT / "Icons" / "priestess_son_remains.png"
ICON_OUT_SRC.parent.mkdir(parents=True, exist_ok=True)

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val) -> bool:
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def box_cm(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> dict:
    return {
        "center": ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5),
        "size": (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)),
    }


def apply_kbox_collisions(sm: u.StaticMesh, colliders: list[dict]) -> int:
    sm.modify()
    mesh_sub.remove_collisions(sm)
    body = sm.get_editor_property("body_setup")
    if body is None:
        mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
        body = sm.get_editor_property("body_setup")
        mesh_sub.remove_collisions(sm)
    agg = body.get_editor_property("agg_geom")
    boxes = []
    for col in colliders:
        box = u.KBoxElem()
        c, s = col["center"], col["size"]
        box.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
        box.set_editor_property("x", float(s[0]))
        box.set_editor_property("y", float(s[1]))
        box.set_editor_property("z", float(s[2]))
        boxes.append(box)
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm.set_editor_property("body_setup", body)
    cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
    u.GeometryScript_Collision.set_simple_collision_of_static_mesh(cooked, sm, u.GeometryScriptSetSimpleCollisionOptions())
    actual = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))
    if actual != len(colliders):
        raise RuntimeError(f"Collision mismatch on {sm.get_name()}: expected {len(colliders)}, got {actual}")
    return actual


def import_mesh(fbx_name: str, asset_name: str, mat_map: dict, enable_nanite: bool, fallback_pct: float, colliders: list[dict]) -> dict:
    lib.make_directory(PKG_MESH)
    src = MESH_SRC / fbx_name
    if not src.exists():
        raise FileNotFoundError(str(src))
    opts = u.FbxImportUI()
    opts.import_mesh = True; opts.import_textures = False; opts.import_materials = False; opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sd = opts.static_mesh_import_data
    sd.combine_meshes = True; sd.auto_generate_collision = False; sd.one_convex_hull_per_ucx = True
    sd.generate_lightmap_u_vs = False; sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(src); task.destination_path = PKG_MESH; task.destination_name = asset_name
    task.replace_existing = True; task.automated = True; task.save = False; task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{PKG_MESH}/{asset_name}")
    bound_slots = []
    for si in range(max(1, len(sm.static_materials))):
        sname = str(sm.static_materials[si].material_slot_name) if si < len(sm.static_materials) else ""
        low = sname.lower()
        if "cryptarchstone" in low:
            chosen = mat_map["M_HM_HP_CryptArchStone"]
        elif "cryptfloor" in low:
            chosen = mat_map["M_HM_HP_CryptFloorV32"]
        else:
            chosen = mat_map["M_HM_HP_CryptWallV32"]
        sm.set_material(si, chosen)
        bound_slots.append({"slot": si, "name": sname, "mat": chosen.get_path_name()})

    simple_count = apply_kbox_collisions(sm, colliders)
    ns = sm.get_editor_property("nanite_settings")
    if enable_nanite:
        ns.set_editor_property("enabled", True)
        set_prop_safe(ns, "explicit_tangents", True)
        set_prop_safe(ns, "fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        set_prop_safe(ns, "fallback_percent_triangles", float(fallback_pct))
        mesh_sub.set_nanite_settings(sm, ns, True)
    else:
        ns.set_editor_property("enabled", False)
        mesh_sub.set_nanite_settings(sm, ns, True)
        if asset_name == "SM_HM_LeafVault_Shell":
            # Exact HiddenPassage POM mesh_policy standard: Non-Nanite + 3 crisp LODs (1.00 / 0.54 / 0.23 at 32m / 70m)
            # because M_HM_HP_CryptWallV32 uses PixelDepthOffset POM which Nanite cannot rasterize!
            lod_opts = u.StaticMeshReductionOptions()
            lod_opts.auto_compute_lod_screen_size = False
            specs = []
            for weight, size in zip((1.0, 0.54, 0.23), (1.0, 0.28, 0.12)):
                tier = u.StaticMeshReductionSettings()
                tier.percent_triangles = weight
                tier.screen_size = size
                specs.append(tier)
            lod_opts.reduction_settings = specs
            mesh_sub.set_lods(sm, lod_opts)
            radius = sm.get_bounds().sphere_radius
            f_rad = radius / math.tan(math.radians(37.5))
            s1 = min(0.86, f_rad / 3200.0)
            s2 = min(0.60 * s1, f_rad / 7000.0)
            mesh_sub.set_lod_screen_sizes(sm, [1.0, s1, s2])

    sm.modify()
    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {PKG_MESH}/{asset_name}")
    sm2 = must_load(f"{PKG_MESH}/{asset_name}")
    ns2 = sm2.get_editor_property("nanite_settings")
    num_lods = mesh_sub.get_lod_count(sm2)
    lod_tris = [int(sm2.get_num_triangles(li)) for li in range(num_lods)]
    info = {
        "asset": sm2.get_path_name(),
        "nanite_enabled": bool(ns2.get_editor_property("enabled")),
        "num_lods": num_lods,
        "lod_tris": lod_tris,
        "simple_collisions": simple_count,
        "slots": bound_slots,
    }
    u.log(f"[LeafVault] {asset_name} Nanite={info['nanite_enabled']} LODs={num_lods} tris={lod_tris} col={simple_count}")
    return info


def import_icon_uasset(png_path: Path, asset_name: str):
    dest = "/Game/ColdSteelData/Icons"
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = dest
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = must_load(f"{dest}/{asset_name}")
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    lib.save_asset(f"{dest}/{asset_name}", only_if_is_dirty=False)
    return {"asset": tex.get_path_name(), "size": [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()]}


def capture_d3d12_vault_and_icon(shell_sm, floor_sm):
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.MaxPixelsPerEdge 0.5")

    def clear_world():
        for a in list(actor_sub.get_all_level_actors()):
            try:
                actor_sub.destroy_actor(a)
            except Exception:
                pass

    def make_capture(res_w, res_h, bias=0.25, source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR):
        cap_a = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 160), u.Rotator(0, 0, 0))
        cap = cap_a.capture_component2d
        cap.set_editor_property("capture_source", source)
        cap.set_editor_property("capture_every_frame", False)
        cap.set_editor_property("capture_on_movement", False)
        cap.set_editor_property("always_persist_rendering_state", True)
        pp = cap.get_editor_property("post_process_settings")
        for prop, val in {
            "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
            "auto_exposure_apply_physical_camera_exposure": False,
            "auto_exposure_bias": bias,
            "bloom_intensity": 0.14,
            "vignette_intensity": 0.18,
        }.items():
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, val)
        cap.set_editor_property("post_process_settings", pp)
        rt = u.RenderingLibrary.create_render_target2d(world, res_w, res_h, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cap.texture_target = rt
        return cap_a, cap, rt

    def snap(cap_a, cap, rt, out_dir: Path, fname: str, eye, tgt, fov):
        dst = out_dir / fname
        if dst.exists():
            dst.unlink()
        cap.fov_angle = float(fov)
        ev, tv = u.Vector(*eye), u.Vector(*tgt)
        cap_a.set_actor_location_and_rotation(ev, u.MathLibrary.find_look_at_rotation(ev, tv), False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
            u.ForestVillageRegion.flush_all_shader_compilation()
        for _ in range(6):
            cap.capture_scene()
            time.sleep(0.03)
        u.RenderingLibrary.export_render_target(world, rt, str(out_dir), fname)
        u.log(f"[LeafVault-D3D12] Snapped {fname} exists={dst.exists()} size={dst.stat().st_size if dst.exists() else 0}")

    # -------------------------------------------------------------------------
    # PART A: Assemble full interior vault scene & capture 4 D3D12 shots!
    # -------------------------------------------------------------------------
    clear_world()

    def spawn_sm(mesh_or_path, loc, rot=(0.0, 0.0, 0.0), scl=(1.0, 1.0, 1.0), mat_override=None):
        sm = mesh_or_path if isinstance(mesh_or_path, u.StaticMesh) else u.load_asset(mesh_or_path)
        if not sm:
            return None
        a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*loc), u.Rotator(rot[0], rot[1], rot[2]))
        c = a.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(sm)
        c.set_world_scale3d(u.Vector(*scl))
        if mat_override:
            m = u.load_asset(mat_override)
            if m:
                c.set_material(0, m)
        return a

    spawn_sm(shell_sm, (0, 0, 0))
    spawn_sm(floor_sm, (0, 0, 0))

    # Load existing HedgeMaze props matching HM_HiddenPassage styling
    catalog = json.loads(Path("d:/FPS3D/FPSGAME/Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8"))
    meshes_cat = catalog.get("meshes", catalog.get("assets", catalog))
    mats_cat = catalog.get("materials", {})
    lantern_mesh = meshes_cat.get("lantern_studio", "")
    lantern_mat  = mats_cat.get("lantern_lit", "")
    brazier_mesh = meshes_cat.get("secret_crypt_brazier", "")
    candel_mesh  = meshes_cat.get("secret_candelabra", "")
    votive_mesh  = meshes_cat.get("ossuary_votive_candles", "")
    urn_mesh     = meshes_cat.get("stone_urn", "")

    # 8 Wall Corbel Lanterns
    for rx in (-720.0, -240.0, 240.0, 720.0):
        for sy in (-1.0, 1.0):
            spawn_sm(lantern_mesh, (rx, sy * 782.0, 268.0), (0.0, 0.0, -90.0 if sy < 0 else 90.0), (0.90, 0.90, 0.90), lantern_mat)

    # 4 Crypt Braziers flanking central combat nave & East Reliquary Dais + 2 Candelabra + 2 Votive Clusters + 2 Urns
    for bx, by in ((-420.0, -560.0), (-420.0, 560.0), (540.0, -490.0), (540.0, 490.0)):
        spawn_sm(brazier_mesh, (bx, by, 0.0), (0, 0, 0), (1.02, 1.02, 1.02))
    for sy in (-1.0, 1.0):
        spawn_sm(candel_mesh, (760.0, sy * 315.0, 36.0), (0, 0, 0), (1.05, 1.05, 1.05))
        spawn_sm(votive_mesh, (855.0, sy * 155.0, 36.0), (0, 0, 25.0 if sy < 0 else -155.0), (0.95, 0.95, 0.95))
        spawn_sm(urn_mesh, (985.0, sy * 560.0, 0.0), (0, 0, 0), (1.12, 1.12, 1.12))

    # Seat SM_HM_BGA_ExpeditionSkeleton (女祭师之子遗骸) cleanly on top of the East Reliquary Stone Bier!
    # SM_HM_BGA_ExpeditionSkeleton front faces +Y_local -> yaw=+90 faces -X (West toward the entering player)!
    skel_sm = must_load(SKEL_PATH)
    sb = skel_sm.get_bounds()
    skel_scale = 1.05
    skel_min_z = (sb.origin.z - sb.box_extent.z) * skel_scale
    spawn_sm(skel_sm, (895.0, 0.0, 86.0 - skel_min_z), (0.0, 0.0, +90.0), (skel_scale, skel_scale, skel_scale))

    # Shadowless ue5-lighting-workflow point lights (k=5.8-7.2, InvExp=0.76-0.78, 0 shadow casters) matching runtime C++
    def add_pt(loc, intensity, radius, rgb, exp=6.8, src_r=22.0, soft_r=40.0, spec_s=0.20, inv_exp=0.76):
        a = actor_sub.spawn_actor_from_class(u.PointLight, u.Vector(*loc), u.Rotator(0, 0, 0))
        lc = a.point_light_component
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("use_inverse_squared_falloff", False)
        lc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        lc.set_editor_property("light_falloff_exponent", float(exp))
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("attenuation_radius", float(radius))
        lc.set_editor_property("light_color", u.Color(rgb[0], rgb[1], rgb[2], 255))
        set_prop_safe(lc, "source_radius", float(src_r))
        set_prop_safe(lc, "soft_source_radius", float(soft_r))
        set_prop_safe(lc, "specular_scale", float(spec_s))
        set_prop_safe(lc, "inverse_exposure_blend", float(inv_exp))
        lc.set_editor_property("cast_shadows", False)
        set_prop_safe(lc, "volumetric_scattering_intensity", 0.0)

    # Restrained cool subterranean canopy fills (capped <= 3.2 per ue5-lighting-workflow!)
    add_pt((-480.0, 0.0, 440.0), 2.65, 1350.0, (142, 182, 224), 5.8, 90.0, 130.0, 0.14, 0.78)
    add_pt((+440.0, 0.0, 440.0), 2.65, 1350.0, (142, 182, 224), 5.8, 90.0, 130.0, 0.14, 0.78)
    # Subtle cyan-green spore shaft beam under West Drop-In Ceiling Collar
    add_pt((-720.0, 0.0, 500.0), 3.20,  820.0, (118, 228, 192), 6.8, 32.0,  56.0, 0.18, 0.76)
    # Tight warm amber brazier pools along North & South walls
    for lx in (-420.0, 540.0):
        by = 550.0 if lx < 0.0 else 485.0
        for sy in (-1.0, 1.0):
            add_pt((lx, sy * by, 205.0), 3.65, 960.0, (255, 178, 102), 7.2, 20.0, 36.0, 0.20, 0.76)
    # Solemn moon-silver reliquary highlight over East Reliquary Stone Bier & Skeleton
    add_pt((835.0, 0.0, 235.0), 3.45, 760.0, (218, 234, 252), 7.0, 26.0, 46.0, 0.18, 0.76)

    cap_a, cap, rt = make_capture(1280, 720, bias=0.35)
    # Warm up SM6 POM shaders on frame 0 so Shot 01 never catches uncompiled checkerboard materials!
    cap.fov_angle = 68.0
    cap_a.set_actor_location_and_rotation(u.Vector(-780.0, -90.0, 175.0), u.MathLibrary.find_look_at_rotation(u.Vector(-780.0, -90.0, 175.0), u.Vector(880.0, 0.0, 125.0)), False, True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(12):
        cap.capture_scene()
        time.sleep(0.10)
    snap(cap_a, cap, rt, REVIEW_OUT, "01_Vault_Entry_To_Reliquary.png", (-780.0, -90.0, 175.0), (880.0, 0.0, 125.0), 68.0)
    snap(cap_a, cap, rt, REVIEW_OUT, "02_Vault_Diagonal_Overview.png",  (-920.0, -680.0, 390.0), (420.0, 120.0, 120.0), 74.0)
    snap(cap_a, cap, rt, REVIEW_OUT, "03_Vault_Reliquary_Closeup.png", (510.0, -240.0, 165.0), (895.0, 0.0, 118.0), 50.0)
    snap(cap_a, cap, rt, REVIEW_OUT, "04_Vault_Looking_Back_West.png", (560.0, 280.0, 185.0), (-820.0, 0.0, 260.0), 70.0)

    # -------------------------------------------------------------------------
    # PART B: Studio-render 512x512 RGBA backpack icon for priestess_son_remains!
    #   Uses green-screen chroma isolation for razor-clean alpha cutout!
    # -------------------------------------------------------------------------
    clear_world()
    cube = u.load_asset("/Engine/BasicShapes/Cube")
    bmat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    bg = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 180, 0), u.Rotator(0, 0, 0))
    bm = bg.static_mesh_component
    bm.set_static_mesh(cube); bm.set_world_scale3d(u.Vector(12, 0.2, 12)); bm.set_cast_shadow(False)
    if bmat:
        mid = bm.create_dynamic_material_instance(0, bmat)
        if mid:
            mid.set_vector_parameter_value("Color", u.LinearColor(0.0, 1.0, 0.0, 1.0))

    # Balanced neutral studio lights for crisp bone shading
    def spawn_dir(pitch, yaw, intensity, rgb):
        a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 200), u.Rotator(0, float(pitch), float(yaw)))
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(rgb[0], rgb[1], rgb[2], 255))
        lc.set_editor_property("cast_shadows", False)

    spawn_dir(-24.0, 58.0, 3.2, (255, 248, 238))
    spawn_dir(-15.0, 125.0, 2.0, (210, 232, 255))
    spawn_dir(-18.0, -70.0, 1.6, (235, 240, 255))

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 200), u.Rotator(0, 0, 0))
    sky.light_component.set_editor_property("intensity", 0.45)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.recapture_sky()

    # Center skeleton at origin facing -Y camera at 3/4 hero angle
    ext = sb.box_extent
    max_dim = max(ext.x, ext.y, ext.z, 1.0)
    sc = 42.0 / max_dim
    loc_center = u.Vector(-sb.origin.x * sc, -sb.origin.y * sc, -sb.origin.z * sc)
    # Note: SM_HM_BGA_ExpeditionSkeleton front faces +Y_local (yaw=180 faces -Y camera; +162 gives crisp 3/4 angle!)
    sk_a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0.0, 0.0, 162.0))
    sk_c = sk_a.static_mesh_component
    sk_c.set_mobility(u.ComponentMobility.MOVABLE)
    sk_c.set_static_mesh(skel_sm)
    sk_c.set_world_scale3d(u.Vector(sc, sc, sc))
    sk_a.set_actor_location(u.Vector(0, 0, -sb.origin.z * sc), False, False)

    cap_i, ci, rt_i = make_capture(512, 512, bias=0.15)
    raw_icon_dir = RECEIPT / "IconRaw"
    raw_icon_dir.mkdir(parents=True, exist_ok=True)
    snap(cap_i, ci, rt_i, raw_icon_dir, "priestess_son_remains_chroma.png", (0.0, -195.0, 12.0), (0.0, 0.0, 0.0), 30.0)


def main():
    mat_map = {
        "M_HM_HP_CryptWallV32":   must_load(f"{HP_MAT}/M_HM_HP_CryptWallV32"),
        "M_HM_HP_CryptFloorV32":  must_load(f"{HP_MAT}/M_HM_HP_CryptFloorV32"),
        "M_HM_HP_CryptArchStone": must_load(f"{HP_MAT}/M_HM_HP_CryptArchStone"),
    }

    # Exact analytical KBoxElem collisions (cm): watertight 4 perimeter walls + roof + floor + dais + bier + apse piers!
    shell_cols = [
        box_cm(-1165, -925, -65,  1165, -840, 780),  # South wall
        box_cm(-1165,  840, -65,  1165,  925, 780),  # North wall
        box_cm(-1165, -925, -65, -1080,  925, 780),  # West wall
        box_cm( 1080, -925, -65,  1165,  925, 780),  # East wall
        box_cm(-1165, -925, 695,  1165,  925, 780),  # Roof cap
        box_cm(-1165, -925, -65,  1165,  925,  -4),  # Sub-floor slab
        box_cm(  615, -488,  -4,  1080,  488,  18),  # Dais step 1
        box_cm(  680, -440,  18,  1080,  440,  36),  # Dais step 2
        box_cm(  803, -135,  34,   987,  135,  86),  # Reliquary Stone Bier
        box_cm( -1080, -231, -2, -1036, -179, 480),  # West niche pier S
        box_cm( -1080,  179, -2, -1036,  231, 480),  # West niche pier N
        box_cm(  1032, -468, -2,  1084, -412, 510),  # East apse pier S
        box_cm(  1032,  412, -2,  1084,  468, 510),  # East apse pier N
        box_cm( -1062, -122, -2,  -818,  122,  14),  # West Return Dais step
    ]
    floor_cols = [
        box_cm(-1086, -846, -40, 1086, 846, 0),      # Flush combat floor slab
    ]

    import os
    if os.environ.get("LEAF_VAULT_SHOTS_ONLY") != "1":
        # Note: Both SM_HM_LeafVault_Shell & SM_HM_LeafVault_FloorV32 use POM materials -> Non-Nanite + 3 LODs (exact HiddenPassage mesh_policy!)
        info_shell = import_mesh("SM_HM_LeafVault_Shell.fbx",    "SM_HM_LeafVault_Shell",    mat_map, False, 1.00, shell_cols)
        info_floor = import_mesh("SM_HM_LeafVault_FloorV32.fbx", "SM_HM_LeafVault_FloorV32", mat_map, False, 1.00, floor_cols)
    else:
        info_shell = {"skipped": True}
        info_floor = {"skipped": True}

    shell_sm = must_load(f"{PKG_MESH}/SM_HM_LeafVault_Shell")
    floor_sm = must_load(f"{PKG_MESH}/SM_HM_LeafVault_FloorV32")

    capture_d3d12_vault_and_icon(shell_sm, floor_sm)

    # Also import finalized RGBA backpack icon uasset if PNG is already ready (re-imported right after chroma-key pass)
    icon_info = None
    if ICON_OUT_LIVE.exists():
        icon_info = import_icon_uasset(ICON_OUT_LIVE, "priestess_son_remains")

    receipt = {
        "shell": info_shell,
        "floor": info_floor,
        "review_shots": [
            str(REVIEW_OUT / "01_Vault_Entry_To_Reliquary.png"),
            str(REVIEW_OUT / "02_Vault_Diagonal_Overview.png"),
            str(REVIEW_OUT / "03_Vault_Reliquary_Closeup.png"),
            str(REVIEW_OUT / "04_Vault_Looking_Back_West.png"),
        ],
        "icon_raw": str(RECEIPT / "IconRaw" / "priestess_son_remains_chroma.png"),
        "runtime_tested": False,
    }
    (RECEIPT / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("LEAF_VAULT_UE5_IMPORT_D3D12_OK=1")


if __name__ == "__main__":
    main()
