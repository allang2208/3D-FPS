"""Hedge maze V22. Standalone SceneCapture2D with the project's dynamic moon and sky, without saving the map."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA22-R2/Moon")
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

    rt = u.RenderingLibrary.create_render_target2d(world, 3840, 2160, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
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
    # UDS construction in a transient commandlet world. Do not double-light with the old study rig.
    sky_cls=u.load_class(None,"/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky.Ultra_Dynamic_Sky_C")
    sky=actors_sub.spawn_actor_from_class(sky_cls,u.Vector())
    fog=next((actor for actor in actors_sub.get_all_level_actors() if isinstance(actor,u.ExponentialHeightFog)),None)
    if fog: sky.set_editor_property("Custom Height Fog Actor",fog)
    for k,v in [
        ("Animate Time Of Day",False),("Render Moon",True),("Render Moon Directional Light",True),
        ("Sun Light Intensity",2.15),("Sky Light Intensity",.72),("Moon Light Intensity",.43),
        ("Moon Indirect Lighting Intensity",1.32),("Moon Source Angle Scale",2.30),
        ("Moon Source Angle Softness",.76),("Sun Source Angle Scale",2.60),("Sun Source Angle Softness",.92),
        ("Exposure Bias Night",-.60),("Cloud Coverage",2.7),("Base Fog Density",.026),
        ("Base Height Fog Falloff",.30),("Volumetric Fog Extinction",1.48),("Volumetric Fog Distance",7500.),
        ("Cloud Wisps Opacity (Clear)",.34),("Cloud Wisps Opacity (Cloudy)",.68),
        ("Cloud Wisps Color Intensity",1.21),("Cloud Shadows Softness",.24),
        ("Cloud Shadows Intensity When Sunny",.61),("Volumetric Cloud Ambient Light Intensity",1.17),
        ("Time Of Day",2240.)]:
        sky.set_editor_property(k,v)
    for c in sky.get_components_by_class(u.StaticMeshComponent):
        if c.get_editor_property("hidden_in_game") or getattr(c,"is_editor_only",False):
            c.set_visibility(False,False)
    for c in sky.get_components_by_class(u.PostProcessComponent):
        c.set_editor_property("enabled",False)
    for c in sky.get_components_by_class(u.SkyLightComponent):
        c.recapture_sky()
    for c in sky.get_components_by_class(u.DirectionalLightComponent):
        print("Night rig",c.get_name(),c.get_editor_property('intensity'),str(c.get_world_rotation()))
    if fog:
        component=fog.get_component_by_class(u.ExponentialHeightFogComponent)
        component.set_fog_inscattering_color(u.LinearColor(.032,.049,.068,1.))
        component.set_editor_property("fog_max_opacity",.80)
        component.set_editor_property("start_distance",120.)
        component.set_editor_property("volumetric_fog_extinction_scale",1.48)
        component.set_editor_property("volumetric_fog_scattering_distribution",.49)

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
        if "/Dungeons/HedgeMaze/" in mp or "/QuarryCavern/" in mp or "/WoodenTorch20261122/" in mp or "/UltraDynamicSky/" in mp:
            ed.recompile_material(base)
            ed.get_statistics(base)
    print("SM6 capture materials ready")
    if hasattr(u,"AssetCompilingManager"):
        acm=u.AssetCompilingManager
        (acm.get() if hasattr(acm,'get') else acm.get_asset_compiling_manager()).finish_all_compilation()
    for a in actors_sub.get_all_level_actors():
        for c in a.get_components_by_class(u.SkyLightComponent):
            c.recapture_sky()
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
    old=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA21-R2/Moon")
    for file in ("cameras.json",):
        source=json.loads((old/file).read_text(encoding="utf8"))
        if source["seed"]!=SEED or source["level"]!=MAP_PATH: raise RuntimeError("Mismatched camera source")
        for f in source["frames"]:
            if f["id"] not in ("10_ThreePaths","07_Warmup","11_SplitInlay","22_CourtAtEyeLevel","08_Fountain","18_Pavement","15B_TwinArch","13_UpperYew"): continue
            shot(f["id"],f["eye"],f["target"],f["fov"],f["torch"])
    print("V22 completed",len(frames))
if __name__=="__main__":
    main()
