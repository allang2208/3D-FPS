"""Six V39 cameras, in a transient V35 dusk rig with no changes to the saved map."""
import ast, json, math, os, traceback, time
from pathlib import Path
import unreal as u
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
actors_sub=u.get_editor_subsystem(u.EditorActorSubsystem)
def look_rot(eye, target):
    dx, dy, dz = target[0] - eye[0], target[1] - eye[1], target[2] - eye[2]
    horiz = math.hypot(dx, dy)
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, max(horiz, 1e-4)))
    return (pitch, yaw, 0.0)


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




out=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA41')/os.getenv('HM41_SET','Dusk')
out.mkdir(exist_ok=True,parents=True)
seed=int(os.getenv('HM41_SEED','73109'))
views=[]
# The X axis is shared. UE's right-handed image basis requires Y to be mirrored from Blender.
def offset(point):return (point[0]*100,-point[1]*100,point[2]*100)
def camera(label,eye,aim,lens,width=None):
    return dict(eye=offset(eye),aim=offset(aim),fov=math.degrees(2*math.atan(18/lens)),ortho=(100*width if width else None))
tree=ast.parse((recipe.parent/'PlanA39/presentation.py').read_text(encoding='utf8'))
for node in tree.body:
    if isinstance(node,ast.Assign) and getattr(node.targets[0],'id','')=='cams':
        for call in node.value.elts:
            cam,name,w,h,_=call.elts
            v=camera(*[ast.literal_eval(p) for p in cam.args])
            views.append(dict(v,name=name.value,w=w.value,h=h.value))
assert len(views)==6
views.insert(3,dict(views[2],name='03_Waves'))
views.append(dict(camera('Door',(-2.1,0.,2.06),(12.,0.,4.68),41.),name='07_Header',w=2048,h=1440))
if os.getenv('HM41_TRIM'):
    views += [dict(views[0],name='TrimLOD'),dict(views[0],name='TrimOff')]
if os.getenv('HM41_DIAG'):
    views.append(dict(views[2],name='DryProbe'))
if os.getenv('HM41_VIEWS'):views=[v for v in views if v['name'] in os.getenv('HM41_VIEWS').split()]
scale=float(os.getenv('HM41_SCALE','1.0'))
record={'seed':seed,'frames':[]}
handle=None
frame=-1
def quit_script(error=''):
    if handle:u.unregister_slate_post_tick_callback(handle)
    record['error']=error
    (out/'capture.json').write_text(json.dumps(record,indent=2),encoding='utf8')
    print('HM41 END',len(record['frames']),error,flush=True)
    u.EditorPythonScripting.set_keep_python_script_alive(False)
def move():
    global frame,rt,remaining,started
    frame+=1
    if frame>=len(views):return quit_script()
    v=views[frame]
    if v['name']=='TrimLOD':
        u.SystemLibrary.execute_console_command(world,'r.Nanite.MaxPixelsPerEdge 0.22')
    if v['name']=='TrimOff':
        steps.set_visibility(False,False)
    if v['name']=='DryProbe':
        for surface in water_meshes:surface.set_visibility(False,False)
    size=(round(v['w']*scale),round(v['h']*scale))
    loc=center+u.Vector(*v['eye'])
    pitch,yaw,roll=look_rot(v['eye'],v['aim'])
    angle=u.Rotator(pitch=pitch,yaw=yaw,roll=roll)
    if frame==0 or (rt.size_x,rt.size_y)!=size:
        rt=u.RenderingLibrary.create_render_target2d(world,*size,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cc.set_editor_property('texture_target',rt)
    cam.set_actor_location_and_rotation(loc,angle,False,True)
    mode=u.CameraProjectionMode.ORTHOGRAPHIC if v['ortho'] else u.CameraProjectionMode.PERSPECTIVE
    cc.set_editor_property('projection_type',mode)
    if v['ortho']:cc.set_editor_property('ortho_width',v['ortho'])
    cc.set_editor_property('fov_angle',v['fov'])
    u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(loc,angle)
    cc.set_editor_property('camera_cut_this_frame',True)
    remaining=50 if frame==0 else 31
    started=time.monotonic()
    print('HM41 AIM',v['name'],loc,angle,flush=True)
def tick(dt):
    global remaining
    try:
        if frame<0:return move()
        v=views[frame]
        if time.monotonic()-origin>650.: raise RuntimeError('Slate timeout')
        if frame==0 and time.monotonic()-started<12.:
            if int((time.monotonic()-started)*20)%5==0:cc.capture_scene()
            return
        for nc in fires:
            if not nc.is_active() or remaining in (45,22):
                nc.set_visibility(True,False);nc.activate(True);nc.set_paused(False);nc.advance_simulation(45,.033)
        if remaining>0:
            cc.capture_scene();remaining-=1
            return
        cc.capture_scene()
        u.RenderingLibrary.export_render_target(world,rt,str(out),v['name']+'.png')
        record['frames'].append(dict(v,elapsed=time.monotonic()-origin,fires=[n.is_active() for n in fires]))
        print('HM41 PHOTO',v['name'],flush=True)
        move()
    except Exception:quit_script(traceback.format_exc())

def main():
    global world,gen,cam,cc,center,origin,handle,fires,water_meshes,steps
    u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/Design/L_HedgeMaze_Subject')
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    setup_preview_lighting()
    # Match the approved V39 cloud break. No lights or camera actors are saved.
    dl.set_actor_rotation(u.Rotator(pitch=-49.,yaw=132.,roll=0.),False)
    dl.light_component.set_intensity(3.45)
    dl.light_component.set_editor_property('light_color',u.Color(r=218,g=228,b=242,a=255))
    dl_fill.set_actor_rotation(u.Rotator(pitch=-37.,yaw=-39.,roll=0.),False)
    dl_fill.light_component.set_intensity(2.12)
    dl_fill.light_component.set_editor_property('light_color',u.Color(r=189,g=202,b=212,a=255))
    sl.light_component.set_intensity(1.34)
    gen=next(a for a in actors_sub.get_all_level_actors() if isinstance(a,u.HedgeMazeDungeonGenerator))
    if not gen.generate_with_seed(seed):raise RuntimeError("Failed room generation")
    steps=next(h for h in gen.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent) if h.get_name().startswith('HISM_SpringSteps'))
    center=steps.get_instance_transform(0,True).translation
    layout=json.loads(str(gen.get_editor_property('layout_manifest_json')))
    for gate in layout['gates']:
        gx=4660.+gate['gx']*320.-center.x;gy=gate['gy']*320.-center.y
        if gate['room']=='T3' and gx>1100.:
            for v in views:
                if v['name']=='07_Header':v.update(eye=(gx-968.,gy-94.,194.),aim=(gx,gy,485.),fov=64.)
    record['center']=[center.x,center.y,center.z]
    (out/'layout.json').write_text(str(gen.get_editor_property('layout_manifest_json')),encoding='utf8')
    fires=[]
    for obj in gen.get_components_by_class(u.PointLightComponent):
        if (obj.get_world_location()-center).length()<2450.:obj.set_visibility(True,False)
    for nc in gen.get_components_by_class(u.NiagaraComponent):
        if (nc.get_world_location()-center).length()<860.:
            nc.set_visibility(True,False);nc.activate(True);nc.set_paused(False)
            fires.append(nc)
    mpc=must('/Game/Dungeons/HedgeMaze/PlanA30/MPC_HM_GardenLight')
    u.MaterialLibrary.set_scalar_parameter_value(world,mpc,'HM_GardenHour',18.)
    record['fires']=len(fires)
    water_meshes=[h for h in gen.get_components_by_class(u.StaticMeshComponent) if h.static_mesh and h.static_mesh.get_name() in ('SM_HM_A40_Pool','SM_HM_A40_Bowl')]
    record['water']=[(c.static_mesh.get_name(),c.is_visible(),c.get_material(0).get_path_name()) for c in water_meshes]
    # Apply the same streaming treatment to every camera.
    u.SystemLibrary.execute_console_command(world,'r.Nanite 1')
    u.SystemLibrary.execute_console_command(world,'r.Streaming.PoolSize 2304')
    u.SystemLibrary.execute_console_command(world,'r.ScreenPercentage 100')
    u.SystemLibrary.execute_console_command(world,'r.Water.SingleLayer.SSR 1')
    for mesh in gen.get_components_by_class(u.StaticMeshComponent):
        if mesh.static_mesh and mesh.static_mesh.get_name().startswith(('SM_HM_A40_','SM_HM_A41_')) and hasattr(mesh,'prestream_textures'):mesh.prestream_textures(170.,True,0)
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
        if "/Props/RomanFountain" in mp or "/Dungeons/HedgeMaze/" in mp or "/QuarryCavern/" in mp or "/WoodenTorch20261122/" in mp or "Forest" in mp:
            ed.get_statistics(base)

    if hasattr(u,'AssetCompilingManager'):
        acm=u.AssetCompilingManager
        (acm.get() if hasattr(acm,'get') else acm.get_asset_compiling_manager()).finish_all_compilation()
    cam=actors_sub.spawn_actor_from_class(u.SceneCapture2D,center+u.Vector(-980,0,240),u.Rotator(0,0,0))
    cc=cam.capture_component2d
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

    origin=time.monotonic()
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    handle=u.register_slate_post_tick_callback(tick)
    print('HM41 CAPTURE',center,len(views),len(fires),flush=True)
try:main()
except Exception:
    (out/'error.txt').write_text(traceback.format_exc(),encoding='utf8')
    raise
