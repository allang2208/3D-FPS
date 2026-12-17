"""Hedge maze V29. Standalone read-only SceneCapture2D plates based on the V18 preview rig."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA29")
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
SEED=int(os.getenv("HM29_REVIEW_SEED","73109"))
OUT_DIR=out_base/os.getenv("HM29_REVIEW_PASS","Court")
OUT_DIR.mkdir(parents=True,exist_ok=True)
files=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA24-Review")
frames={f['id']:f for f in json.loads((files/'cameras.json').read_text())['frames']}
frames['36_NearBed']=dict(id='36_NearBed',eye=[5962,-900,109],target=[5715,-1132,58],fov=66,torch=False)
frames['37_StoneCurb']=dict(id='37_StoneCurb',eye=[5860,-700,102],target=[6105,-947,13],fov=53,torch=False)
frames['38_UrnFoot']=dict(id='38_UrnFoot',eye=[6508,178,96],target=[6290,300,23],fov=53,torch=False)
frames['39_Bench']=dict(id='39_Bench',eye=[5840,-558,83],target=[5620,-498,19],fov=60,torch=False)
frames['40_Passage']=dict(id='40_Passage',eye=[6648,-662,181],target=[6580,-1777,285],fov=81,torch=False)
frames['41_Hedge']=dict(id='41_Hedge',eye=[5840,138,165],target=[7005,698,212],fov=83,torch=False)
frames['42_Paving']=dict(id='42_Paving',eye=[5250,62,106],target=[5139,281,0],fov=53,torch=False)
frames['43_Arch']=dict(id='43_Arch',eye=[6342,137,165],target=[7210,0,285],fov=78,torch=False)
frames['44_BenchFoot']=dict(id='44_BenchFoot',eye=[5700,-658,70],target=[5610,-555,9],fov=54,torch=False)
frames['45_Lane']=dict(id='45_Lane',eye=[6550,-1348,155],target=[6340,-1900,298],fov=87,torch=False)
frames['46_BedLip']=dict(id='46_BedLip',eye=[6510,686,91],target=[6910,828,34],fov=63,torch=False)
frames['47_Joint']=dict(id='47_Joint',eye=[5350,-556,135],target=[5007,-897,6],fov=65,torch=False)
frames['48_BothFeet']=dict(id='48_BothFeet',eye=[5402,-664,116],target=[5596,-496,17],fov=72,torch=False)
frames['49_Font']=dict(id='49_Font',eye=[5760,167,106],target=[5956,7,10],fov=63,torch=False)
frames['50_EastSoil']=dict(id='50_EastSoil',eye=[6540,-641,296],target=[7024,-782,25],fov=69,torch=False)
frames['51_Gate']=dict(id='51_Gate',eye=[5544,-75,153],target=[7220,5,248],fov=72,torch=False)
frames['52_Profile']=dict(id='52_Profile',eye=[5865,-815,44],target=[6152,-942,10],fov=61,torch=False)
frames['53_Gutter']=dict(id='53_Gutter',eye=[5380,-708,117],target=[5250,-956,8],fov=71,torch=False)
frames['54_Sill']=dict(id='54_Sill',eye=[5575,-773,80],target=[5580,-950,11],fov=58,torch=False)
frames['55_Slope']=dict(id='55_Slope',eye=[6185,555,69],target=[6284,352,16],fov=57,torch=False)
frames['56_Garden']=dict(id='56_Garden',eye=[5950,-467,153],target=[5350,-950,32],fov=72,torch=False)
frames['57_Arrival']=dict(id='57_Arrival',eye=[2790,-89,157],target=[2615,-486,41],fov=72,torch=False)
frames['58_Door']=dict(id='58_Door',eye=[6630,-649,148],target=[6370,-1140,92],fov=71,torch=False)
frames['59_Corner']=dict(id='59_Corner',eye=[5245,-751,69],target=[5000,-928,16],fov=55,torch=False)
frames["60_Torch"]=dict(id="60_Torch",eye=[5575,-665,168],target=[5638,-1092,36],fov=80,torch=True)
frames["61_Corner"]=dict(id="61_Corner",eye=[5310,-607,158],target=[4950,-997,40],fov=79,torch=True)
frames["62_Close"]=dict(id="62_Close",eye=[5690,-829,101],target=[5825,-1114,32],fov=65,torch=True)
frames["63_Fire"]=dict(id="63_Fire",eye=[5836,-746,125],target=[6081,-980,10],fov=65,torch=True)
frames["64_Gap"]=dict(id="64_Gap",eye=[5448,-668,164],target=[5716,-1091,26],fov=77,torch=False)
names=os.getenv("HM29_VIEWS","06_Court 36_NearBed 09_Ossuary 11_SplitInlay 26_Bench 10_ThreePaths 29_Nursery 37_StoneCurb 38_UrnFoot 39_Bench 40_Passage 41_Hedge 31_BrokenStone 42_Paving 43_Arch 44_BenchFoot 07_Warmup 08_Fountain").split()
day=os.getenv('HM29_DAY')=='1'
handle=None
stage=0
clock=0
ready=0
results=[]
def done(error=''):
    if handle:u.unregister_slate_post_tick_callback(handle)
    (OUT_DIR/'end.json').write_text(json.dumps({'frames':len(results),'error':error},indent=1))
    print("HM29 FINAL",len(results),error,flush=True)
    u.EditorPythonScripting.set_keep_python_script_alive(False)
def tick(dt):
    global stage, clock, ready
    try:
        clock+=1
        if time.monotonic()-start_time>360:raise RuntimeError('Render time exceeded')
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
            v=math.radians(y)
            lamp.set_actor_location(location+u.Vector(24*math.cos(v)-24*math.sin(v),24*math.cos(v)+24*math.sin(v),-8),False,True)
            lamp.point_light_component.set_visibility(f["torch"],False)
            cc.set_editor_property("fov_angle",float(f["fov"]))
            u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(location,angle)
            cc.set_editor_property("camera_cut_this_frame",True)
            ready=clock+(72 if stage==0 else 29)
        else:
            k=names[stage//2]
            cc.capture_scene()
            u.RenderingLibrary.export_render_target(world,rt,str(OUT_DIR),k+".png")
            results.append(dict(frames[k],photo=str(OUT_DIR/(k+".png"))))
            (OUT_DIR/"cameras.json").write_text(json.dumps(dict(seed=SEED,frames=results,day=day),indent=1))
            print("HM29 PHOTO",k,flush=True)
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
            ed.recompile_material(base)
            ed.get_statistics(base)
    hm="/Game/Dungeons/HedgeMaze"
    foliage=hm+"/PlanA28/Materials/M_HM_A28_DryLeaf"
    mat=u.load_asset(foliage)
    graph=ed.get_material_property_input_node(mat,u.MaterialProperty.MP_BASE_COLOR)
    if isinstance(graph,u.MaterialExpressionCustom):
        (OUT_DIR/"saved_leaf.ush").write_text(graph.get_editor_property("code"),encoding="utf8")
    slots={}
    for inst in gen.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
        if inst.static_mesh and any(t in inst.get_name() for t in ("Shrub","leaf_","herb_","GardenSoil","GroundCover")):
            slots[inst.get_name()]=dict(count=inst.get_instance_count(),mesh=inst.static_mesh.get_name(),material=[inst.get_material(i).get_name() if inst.get_material(i) else "" for i in range(inst.get_num_materials())])
    (OUT_DIR/"bound.json").write_text(json.dumps(slots,indent=1))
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
    if os.getenv("HM29_FALLBACK")=='1':u.SystemLibrary.execute_console_command(world,"r.Nanite 0")
    rt=u.RenderingLibrary.create_render_target2d(world,1920,1080,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam=actors_sub.spawn_actor_from_class(u.SceneCapture2D,u.Vector(4940,-90,178),u.Rotator(0,0,0))
    cc=cam.capture_component2d
    cc.set_editor_property("texture_target",rt)
    cc.set_editor_property("capture_source",u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("capture_on_movement",False)
    cc.set_editor_property("always_persist_rendering_state",True)
    cc.set_editor_property("capture_every_frame",False)
    start_time=time.monotonic()
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    handle=u.register_slate_post_tick_callback(tick)
    print('HM29 warmup',len(names),flush=True)
if __name__=="__main__": main()
