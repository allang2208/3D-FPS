"""Hedge maze V24. Standalone read-only SceneCapture2D plates based on the V18 preview rig."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA24-Review")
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
    print(f"[V24] {name:46s} | {stats}")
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
    # Keep project Nanite, distance culling and authored LODs.
    entries={}
    for inst in gen.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
        if not inst.static_mesh:continue
        name=inst.get_name()
        count=inst.get_instance_count()
        record={"mesh":inst.static_mesh.get_name(),"count":count}
        if "Shrub" in name or "Pilaster" in name or "Curb" in name or "StoneBench" in name or "SoilBed" in name or "leaf_" in name:
            xy=[]
            for i in range(count):
                tr=inst.get_instance_transform(i,True)
                v=tr.translation
                if v.x<9100 and abs(v.y)<2020:xy.append([round(v.x,2),round(v.y,2),round(v.z,2)])
            record["near"]=xy
        entries[name]=record
    (OUT_DIR/"placed.json").write_text(json.dumps(entries,indent=1))
    (OUT_DIR/"layout.json").write_text(str(gen.get_editor_property("layout_manifest_json")),encoding="utf8")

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
        print("V24 PHOTO",name,frame)
    source=json.loads(Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA22-R2/cameras.json").read_text(encoding="utf8"))
    def take(f):
        shot(f["id"],f["eye"],f["target"],f["fov"],f["torch"])
    for k in ["06_Court","10_ThreePaths","11_SplitInlay","12_WestLeaves","21_Edge","18_Pavement","15B_TwinArch","07_Warmup","09_Ossuary","08_Fountain"]:
        take(next(f for f in source["frames"] if f['id']==k))
    shot("26_Bench",(5295.,-420.,127.),(5595.,-490.,24.),57.)
    shot("27_Urn",(6025.,451.,113.),(6288.,324.,26.),54.)
    shot("28_Border",(5620.,-680.,138.),(5460.,-958.,8.),61.)
    shot("29_Nursery",(5730.,-730.,273.),(5520.,-1115.,36.),73.)
    shot("30_Corridor",(7180.,-58.,165.),(8230.,73.,275.),84.)
    shot("31_BrokenStone",(5990.,718.,115.),(6150.,530.,4.),60.)
    shot("32_Split",(4836.,-104.,165.),(6100.,0.,115.),90.)
    shot("33_CurbCorner",(6540.,-650.,148.),(6881.,-965.,26.),64.)
    shot("34_BenchToe",(5460.,-505.,64.),(5573.,-551.,7.),53.)
    shot("35_West",(6090.,-345.,159.),(5590.,-1050.,173.),88.)
    print("V24 completed",len(frames))
if __name__=="__main__":
    main()
