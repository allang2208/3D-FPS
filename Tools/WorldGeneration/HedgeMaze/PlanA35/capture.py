"""Hedge maze V35. Standalone read-only SceneCapture2D plates based on the V18 preview rig."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA35")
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


def setup_preview_lighting():
    global dl,dl_fill,sl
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



import traceback, os
out_base=OUT_DIR
SEED=int(os.getenv("HM35_REVIEW_SEED","73109"))
OUT_DIR=out_base/os.getenv("HM35_REVIEW_PASS","Court")
OUT_DIR.mkdir(parents=True,exist_ok=True)
day=os.getenv('HM35_DAY')=='1'
hour=12. if day else 18.
version=os.environ['HM35_COPY']
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if root!=Path("D:/FPS3D/FPSGAME/Work/HedgeMazeCamp/A35Review"+version).resolve():raise RuntimeError("Not private")
# Keep one camera list in local cm for both copies.
views=[
('01_Pavilion',(-560,0,163),(0,-35,190),89.,1680,1344),
('02_Brazier',(338,644,164),(360,785,68),76.,1680,1344),
('03_Candelabrum',(-234,665,161),(-247,838,101),65.,1472,1536),
('04_Stoop',(-366,32,140),(-159,113,75),73.,1920,1200),
('05_Lantern',(-232,19,187),(0,2,341),60.,1536,1536),
('06_Wax',(-279,761,171),(-248,838,153),61.,1680,1344),
('07_Full',(-820,-42,166),(0,0,320),68.,1920,1200),
('08_Iron',(290,680,132),(362,785,111),52.,1680,1344)]
names=os.getenv("HM35_VIEWS","").split() or [v[0] for v in views]
frames={}
fire_group=[]
fire_ready=False
handle=None
stage=0
clock=0
ready=0
results=[]
def done(error=''):
    if handle:u.unregister_slate_post_tick_callback(handle)
    (OUT_DIR/'end.json').write_text(json.dumps({'frames':len(results),'error':error},indent=1))
    print("HM35 FINAL",len(results),error,flush=True)
    u.EditorPythonScripting.set_keep_python_script_alive(False)
def tick(dt):
    global stage,clock,ready,rt,fire_ready
    try:
        clock+=1
        if time.monotonic()-start_time>520:raise RuntimeError('Render time exceeded')
        if stage==1 and not fire_ready:
            # Let pending Niagara jobs finish and give the editor the real camera position.
            if time.monotonic()-start_time<12.:
                if clock%60==0: cc.capture_scene()
                return
            state=[]
            for nc in fire_group:
                nc.set_visibility(True,False)
                nc.activate(True)
                nc.set_paused(False)
                nc.advance_simulation(34,.033)
                state.append([nc.get_name(),nc.is_active()])
            print("HM35 fire prewarm",state,flush=True)
            fire_ready=True
            ready=clock+(13 if os.getenv("HM35_LIMIT_VRAM") else 32)
        if clock<ready:
            if stage%2:cc.capture_scene()
            return
        if stage%2==0:
            if stage//2>=len(names):return done()
            f=frames[names[stage//2]]
            p,y,r=look_rot(f["eye"],f["target"])
            location=u.Vector(*f["eye"])
            angle=u.Rotator(pitch=p,yaw=y,roll=r)
            cam.set_actor_location_and_rotation(location,angle,False,True)
            width,height=f["size"]
            if (rt.size_x,rt.size_y)!=(width,height):
                rt=u.RenderingLibrary.create_render_target2d(world,width,height,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
                cc.set_editor_property("texture_target",rt)
            v=math.radians(y)
            lamp.set_actor_location(location+u.Vector(24*math.cos(v)-24*math.sin(v),24*math.cos(v)+24*math.sin(v),-8),False,True)
            lamp.point_light_component.set_visibility(f["torch"],False)
            cc.set_editor_property("fov_angle",float(f["fov"]))
            u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(location,angle)
            cc.set_editor_property("camera_cut_this_frame",True)
            ready=clock+(64 if stage==0 else (13 if os.getenv('HM35_LIMIT_VRAM') else 25))
        else:
            k=names[stage//2]
            state=[]
            for nc in fire_group:
                if not nc.is_active():
                    nc.activate(True)
                    nc.set_paused(False)
                    nc.advance_simulation(31,.033)
                state.append(nc.is_active())
            frames[k]['fire_active']=state
            print("HM35 fire frame",k,state,flush=True)
            mount=OUT_DIR/'mounted.json'
            summary=json.loads(mount.read_text())
            summary['fires']=[f[:4]+[on] for f,on in zip(summary['initial_fire_state'],state)]
            mount.write_text(json.dumps(summary,indent=2))
            cc.capture_scene()
            u.RenderingLibrary.export_render_target(world,rt,str(OUT_DIR),k+".png")
            results.append(dict(frames[k],photo=str(OUT_DIR/(k+".png"))))
            (OUT_DIR/"cameras.json").write_text(json.dumps(dict(seed=SEED,frames=results,day=day,garden_hour=hour),indent=1))
            print("HM35 PHOTO",k,flush=True)
            ready=clock+1
        stage+=1
    except Exception:
        done(traceback.format_exc())

def main():
    global world,cam,cc,rt,handle,gen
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
        if "/Dungeons/HedgeMaze/" in mp or "/QuarryCavern/" in mp or "/WoodenTorch20261122/" in mp or "Forest" in mp:
            ed.get_statistics(base)
    report={'seed':SEED,'copy':version,'instances':{},'fires':[],'lights':[]}
    center=None
    for h in gen.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
        if not h.static_mesh:continue
        name=h.get_name()
        if not any(q in name for q in ('OssuaryPavilion','OssuaryCryptBrazier','OssuaryCandelabra','SecretBraziers','SecretCandelabra')):continue
        positions=[]
        for i in range(h.get_instance_count()):
            pos=h.get_instance_transform(i,True).translation
            positions.append([pos.x,pos.y,pos.z])
        if 'OssuaryPavilion' in name and positions:center=positions[0]
        report['instances'][name]=dict(mesh=h.static_mesh.get_name(),xyz=positions,count=len(positions),
            slots=[h.get_material(i).get_name() if h.get_material(i) else None for i in range(h.get_num_materials())])
    if center is None:raise RuntimeError('T1 not generated')
    print("HM35 center",center,flush=True)
    def local(comp):
        v=comp.get_world_location()
        return [round(x-a,3) for x,a in zip((v.x,v.y,v.z),center)]
    for nc in gen.get_components_by_class(u.NiagaraComponent):
        x,y,z=local(nc)
        if abs(abs(x)-365.)<1 and abs(abs(y)-785.)<1:
            fire_group.append(nc)
            report['fires'].append([x,y,z,nc.get_asset().get_name() if hasattr(nc,"get_asset") else "Niagara",nc.is_active()])
    for light in gen.get_components_by_class(u.PointLightComponent):
        x,y,z=local(light)
        if abs(x)<540 and abs(y)<940:report['lights'].append([x,y,z,round(light.intensity,3)])
    report['initial_fire_state']=report.pop('fires')
    (OUT_DIR/'mounted.json').write_text(json.dumps(report,indent=2))
    print("HM35 T1",report["initial_fire_state"],flush=True)
    for k,eye,aim,fov,width,height in views:
        frames[k]=dict(id=k,eye=[a+b for a,b in zip(center,eye)],target=[a+b for a,b in zip(center,aim)],fov=fov,size=[width,height],torch=False)
    if hasattr(u,'AssetCompilingManager'):
        acm=u.AssetCompilingManager
        (acm.get() if hasattr(acm,'get') else acm.get_asset_compiling_manager()).finish_all_compilation()
    if os.getenv('HM35_LIMIT_VRAM'):
        # Budgeted isolated copy. Stream distant foliage and pin only the three subjects.
        u.SystemLibrary.execute_console_command(world,"r.Streaming.PoolSize 640")
        u.SystemLibrary.execute_console_command(world,"r.Streaming.MaxTempMemoryAllowed 40")
        for h in gen.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
            if not h.static_mesh or not h.static_mesh.get_name().startswith('SM_HM_A35_'):continue
            if hasattr(h,'prestream_textures'):h.prestream_textures(95.,True,0)
    else:
        u.SystemLibrary.execute_console_command(world,"r.TextureStreaming 0")
        u.SystemLibrary.execute_console_command(world,"r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(world, "r.Nanite 1")
    (OUT_DIR/"layout.json").write_text(str(gen.get_editor_property("layout_manifest_json")),encoding="utf8")
    global start_time,lamp
    lamp=actors_sub.spawn_actor_from_class(u.PointLight,u.Vector(0,0,0),u.Rotator(0,0,0))
    plc=lamp.point_light_component
    plc.set_mobility(u.ComponentMobility.MOVABLE)
    plc.set_editor_property("use_inverse_squared_falloff",False)
    plc.set_editor_property("intensity_units",u.LightUnits.UNITLESS)
    plc.set_editor_property("light_falloff_exponent",4.5)
    plc.set_editor_property("intensity",8.)
    plc.set_editor_property("attenuation_radius",560.)
    plc.set_editor_property("light_color",u.Color(r=255,g=186,b=118,a=255))
    plc.set_cast_shadows(False)
    if day:
        dl.set_actor_rotation(u.Rotator(pitch=-50.,yaw=-34.,roll=0.),False)
        dl.light_component.set_intensity(4.45)
        dl.light_component.set_editor_property("light_color",u.Color(r=255,g=237,b=206,a=255))
        dl_fill.light_component.set_intensity(2.32)
        dl_fill.light_component.set_editor_property("light_color",u.Color(r=186,g=207,b=226,a=255))
        sl.light_component.set_intensity(1.45)
    mpc=u.load_asset("/Game/Dungeons/HedgeMaze/PlanA30/MPC_HM_GardenLight")
    if not mpc:raise RuntimeError('Missing garden clock')
    u.MaterialLibrary.set_scalar_parameter_value(world,mpc,"HM_GardenHour",hour)
    print('HM35 clock',hour,flush=True)
    rt=u.RenderingLibrary.create_render_target2d(world,1680,1344,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam=actors_sub.spawn_actor_from_class(u.SceneCapture2D,u.Vector(4940,-90,178),u.Rotator(0,0,0))
    cc=cam.capture_component2d
    cc.set_editor_property("texture_target",rt)
    if hasattr(u,'EngineShowFlagsSetting'):
        flags=[]
        for k,on in [('TemporalAA',True),('AntiAliasing',True),('MotionBlur',False),('FilmGrain',False)]:
            flag=u.EngineShowFlagsSetting()
            flag.set_editor_property('show_flag_name',k)
            flag.set_editor_property('enabled',on)
            flags.append(flag)
        cc.set_editor_property('show_flag_settings',flags)
    cc.set_editor_property("capture_source",u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("capture_on_movement",False)
    cc.set_editor_property("always_persist_rendering_state",True)
    cc.set_editor_property("capture_every_frame",False)
    u.SystemLibrary.execute_console_command(world,"r.Tonemapper.GrainQuantization 0")
    u.SystemLibrary.execute_console_command(world,"r.AntiAliasingMethod 2")
    u.SystemLibrary.execute_console_command(world,"r.TemporalAA.Quality 2")
    start_time=time.monotonic()
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    handle=u.register_slate_post_tick_callback(tick)
    print('HM35 warmup',len(names),flush=True)
if __name__=="__main__":
    try:main()
    except Exception:
        (OUT_DIR/'error.txt').write_text(traceback.format_exc(),encoding='utf8')
        raise
