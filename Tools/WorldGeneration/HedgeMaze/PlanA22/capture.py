"""Hedge maze V22. Standalone read-only SceneCapture2D plates based on the V18 preview rig."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA22-R2")
OUT_DIR.mkdir(parents=True,exist_ok=True)
MAP_PATH = "/Game/GameMaps/Design/L_HedgeMaze_Subject"
SEED = 73109

actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def look_rot(eye, target):
    dx, dy, dz = target[0] - eye[0], target[1] - eye[1], target[2] - eye[2]
    horiz = math.hypot(dx, dy)
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, max(horiz, 1e-4)))
    return (pitch, yaw, 0.0)


def room_world_box(r: dict):
    gx0, gy0 = float(r["x0"]), float(r["y0"])
    gw, gh = float(r["cells_w"]), float(r["cells_h"])
    x0 = 4660.0 + gx0 * 320.0
    x1 = 4660.0 + (gx0 + gw) * 320.0
    y0 = gy0 * 320.0
    y1 = (gy0 + gh) * 320.0
    return x0, y0, x1, y1, 0.5 * (x0 + x1), 0.5 * (y0 + y1)


def capture_shot(world, name: str, eye, target, fov: float = 74.0, with_1p_torch: bool = False):
    rot_pyr = look_rot(eye, target)
    torch_actor = None
    if with_1p_torch:
        yaw_r = math.radians(float(rot_pyr[1]))
        fwd = u.Vector(math.cos(yaw_r), math.sin(yaw_r), 0.0)
        right = u.Vector(-math.sin(yaw_r), math.cos(yaw_r), 0.0)
        tloc = u.Vector(*eye) + fwd * 24.0 + right * 24.0 + u.Vector(0.0, 0.0, -8.0)
        torch_actor = actors_sub.spawn_actor_from_class(u.PointLight, tloc, u.Rotator(0, 0, 0))
        plc = torch_actor.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_editor_property("use_inverse_squared_falloff", False)
        plc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        plc.set_editor_property("light_falloff_exponent", 4.5)
        plc.set_editor_property("intensity", 8.0)
        plc.set_editor_property("attenuation_radius", 560.0)
        plc.set_editor_property("light_color", u.Color(r=255, g=186, b=118, a=255))
        plc.set_cast_shadows(False)

    rt = u.RenderingLibrary.create_render_target2d(world, 1920, 1080, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam = actors_sub.spawn_actor_from_class(
        u.SceneCapture2D, u.Vector(*eye),
        u.Rotator(pitch=float(rot_pyr[0]), yaw=float(rot_pyr[1]), roll=float(rot_pyr[2])),
    )
    cc = cam.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("fov_angle", fov)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    for _ in range(6):
        cc.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{name}.png")
    actors_sub.destroy_actor(cam)
    if torch_actor:
        actors_sub.destroy_actor(torch_actor)

    out_png = OUT_DIR / f"{name}.png"
    stats = {"file": str(out_png), "exists": out_png.exists(), "bytes": out_png.stat().st_size if out_png.exists() else 0}
    print(f"[V22] {name:46s} | {stats}")
    return stats


def setup_preview_lighting():
    # Read-only Dark Gothic Twilight preview lighting matching runtime UDS (NEVER saves map!)
    atmo = actors_sub.spawn_actor_from_class(u.SkyAtmosphere, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    try:
        atmo.sky_atmosphere_component.set_editor_property("rayleigh_scattering", u.LinearColor(0.06, 0.11, 0.19, 1.0))
        atmo.sky_atmosphere_component.set_editor_property("mie_scattering", u.LinearColor(0.012, 0.016, 0.020, 1.0))
        atmo.sky_atmosphere_component.set_editor_property("ground_albedo", u.Color(r=22, g=30, b=28, a=255))
    except Exception:
        pass
    dl = actors_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 1200), u.Rotator(pitch=-42.0, yaw=32.0, roll=0.0))
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(2.25)
    dl.light_component.set_editor_property("light_color", u.Color(r=182, g=202, b=222, a=255))
    dl.light_component.set_editor_property("atmosphere_sun_light", True)
    dl_fill = actors_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 1200), u.Rotator(pitch=-64.0, yaw=-148.0, roll=0.0))
    dl_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl_fill.light_component.set_intensity(1.50)
    dl_fill.light_component.set_editor_property("light_color", u.Color(r=126, g=156, b=186, a=255))
    dl_fill.light_component.set_cast_shadows(False)
    sl = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 1200), u.Rotator(0, 0, 0))
    sl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sl.light_component.set_intensity(1.15)
    sl.light_component.set_editor_property("real_time_capture", True)
    sl.light_component.set_editor_property("lower_hemisphere_is_black", False)
    sl.light_component.set_editor_property("lower_hemisphere_color", u.LinearColor(0.06, 0.09, 0.10, 1.0))
    sl.light_component.recapture_sky()
    pp = actors_sub.spawn_actor_from_class(u.PostProcessVolume, u.Vector(0, 0, 400), u.Rotator(0, 0, 0))
    pp.set_editor_property("unbound", True)
    pp.set_editor_property("priority", 50.0)
    pps = pp.get_editor_property("settings")
    pps.set_editor_property("override_auto_exposure_min_brightness", True)
    pps.set_editor_property("auto_exposure_min_brightness", 0.72)
    pps.set_editor_property("override_auto_exposure_max_brightness", True)
    pps.set_editor_property("auto_exposure_max_brightness", 1.15)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", -0.10)
    pp.set_editor_property("settings", pps)


def main():
    u.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    setup_preview_lighting()

    gen = None
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.HedgeMazeDungeonGenerator):
            gen = a
            break
    if not gen:
        raise RuntimeError("Missing AHedgeMazeDungeonGenerator in L_HedgeMaze_Subject!")

    if not bool(gen.generate_with_seed(SEED)):
        raise RuntimeError(f"GenerateWithSeed({SEED}) failed!")

    # Wake all managed point lights + flame volumes + pre-warm all Niagara flames (both static T1 and generated urns!)
    for plc in gen.get_components_by_class(u.PointLightComponent):
        plc.set_visibility(True, False)
    for smc in gen.get_components_by_class(u.StaticMeshComponent):
        if smc.static_mesh and "HearthFlameVolume" in smc.static_mesh.get_path_name():
            smc.set_visibility(True, False)
    for a in actors_sub.get_all_level_actors():
        for nc in a.get_components_by_class(u.NiagaraComponent):
            try:
                nc.set_visibility(True, False)
                nc.set_paused(False)
                nc.activate(True)
                nc.advance_simulation(28, 0.033)
            except Exception:
                pass

    # Recreate primitives with their complete SM6 shaders before the first frame in a commandlet.
    ed = u.MaterialEditingLibrary
    seen_bases = {}
    for a in actors_sub.get_all_level_actors():
        for comp in a.get_components_by_class(u.StaticMeshComponent):
            for si in range(comp.get_num_materials()):
                m = comp.get_material(si)
                if m:
                    base = m.get_base_material() if hasattr(m,"get_base_material") else m
                    if base and isinstance(base, u.Material):
                        seen_bases[base.get_path_name()] = base
    for mp, base in sorted(seen_bases.items()):
        if "/Dungeons/HedgeMaze/" in mp or "/QuarryCavern/" in mp or "/WoodenTorch20261122/" in mp:
            ed.recompile_material(base)
            ed.get_statistics(base)
    print("SM6 capture materials ready")
    if hasattr(u,"AssetCompilingManager"):
        acm=u.AssetCompilingManager
        (acm.get() if hasattr(acm,'get') else acm.get_asset_compiling_manager()).finish_all_compilation()
    time.sleep(1.0)
    u.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.ViewDistanceScale 5")

    manifest = json.loads(str(gen.get_editor_property("layout_manifest_json")))
    hub_split = boss_room = t1_room = None
    for r in manifest.get("rooms", []):
        if r.get("role") == "divergence_hub" or r.get("code") == "HM_Hub_Split":
            hub_split = r
        elif r.get("role") == "stage_boss":
            boss_room = r
        elif r.get("code") == "T1" or r.get("theme_id") == "HM_Theme_Ossuary" or r.get("centerpiece") == "ossuary_pavilion":
            t1_room = r


    frames=[]
    def shot(name,eye,target,fov,torch=False):
        frame=capture_shot(world,name,eye,target,fov,torch)
        frames.append(dict(id=name,eye=eye,target=target,fov=fov,torch=torch,photo=frame))
        (OUT_DIR/"cameras.json").write_text(json.dumps(dict(seed=SEED,level=MAP_PATH,frames=frames),indent=2),encoding="utf-8")
        print("V22 PHOTO",name,frame)
    old=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA21-R2")
    for file in ("cameras.json",):
        source=json.loads((old/file).read_text(encoding="utf8"))
        if source["seed"]!=SEED or source["level"]!=MAP_PATH: raise RuntimeError("Mismatched camera source")
        for f in source["frames"]:
            shot(f["id"],f["eye"],f["target"],f["fov"],f["torch"])
    shot("23_Lancet",(7025.,229.,151.),(7185.,221.,155.),50,True)
    shot("24_LeafStem",(6905.,507.,245.),(7212.,503.,228.),54,True)
    shot("25_Spill",(6845.,-690.,690.),(7200.,-765.,756.),61,True)
    print("V22 completed",len(frames))
if __name__=="__main__":
    main()
