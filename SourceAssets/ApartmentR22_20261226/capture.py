"""Actual UE level SceneCapture2D review. No saved world, package or lighting changes."""
from pathlib import Path
import json,sys,os,math,time,re,traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from level import *
guard(u)
dest=base.parents[2]/'ArtReviews/Apartment'/r.name/'UE_Night'
dest.mkdir(exist_ok=True,parents=True)
queue=work/'ShotRequests'
queue.mkdir(exist_ok=True)
live=read(base/'published.json')
if sha(project/scene)!=sha(host/scene) or sha(host/scene)!=live['published']:raise RuntimeError("The isolated map differs from current production")
for rel,h in live['files'].items():
    if sha(host/rel)!=h or sha(project/rel)!=h:raise RuntimeError("Production asset differs: "+rel)
w=get_world()
aa=u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
lookup={a.get_actor_label():a for a in actors(w)}
sky=lookup['AP6_UDS_Sky']
amb=lookup['AP7_Atmosphere']
def prop(obj,k,fall=None):
    try:return obj.get_editor_property(k)
    except Exception:return fall
def setp(obj,k,v):
    try:obj.set_editor_property(k,v);return True
    except Exception as ex:print('AP22 optional property',k,str(ex));return False
def sky_info():
    return dict(time=prop(sky,'Time Of Day'),night=str(prop(sky,'Cached Night Filter')),suns=[dict(name=c.get_name(),intensity=prop(c,'intensity'),visible=prop(c,'visible'),rotation=str(c.get_world_rotation())) for c in sky.get_components_by_class(u.DirectionalLightComponent)])
details=dict(source_sha=live['published'],identical_packages=len(live['files']),map=level,original_sky=sky_info(),game_run=False,lighting=[],device_materials=[],unchanged_map=True)
sky.set_editor_property("Time Of Day",2130.)
details['sky']=sky_info()
details['additional_lights']=0
materials={}
def material_param(actor,field,value):
    if not actor:return
    for c in actor.get_components_by_class(u.StaticMeshComponent):
        for i in range(c.get_num_materials()):
            uid=(c.get_path_name(),i)
            if uid not in materials:
                m=c.get_material(i)
                if not m or field not in [str(x) for x in L.get_scalar_parameter_names(m)]:continue
                mid=c.create_dynamic_material_instance(i)
                if not mid:continue
                materials[uid]=mid
            materials[uid].set_scalar_parameter_value(field,value)
for binding in prop(amb,'lights',[]):
    a=prop(binding,'actor')
    if not a:continue
    c=a.get_component_by_class(u.LightComponent)
    factor=prop(binding,'night_factor',1.)
    base_level=prop(binding,'base_intensity',prop(c,'intensity'))
    details['lighting'].append([a.get_actor_label(),prop(c,'intensity'),factor,base_level*factor])
    c.set_intensity(base_level*factor)
    for f in prop(binding,'fixtures',[]):material_param(f,'FixtureLevel',factor)
for dev in prop(amb,'devices',[]):
    station=prop(dev,'station');label=station.get_actor_label() if station else ''
    for a in [station,prop(dev,'control')]+list(prop(dev,'material_actors',[])):
        if not a:continue
        for k,v in [('DeviceActive',1.),('DevicePower',1.),('DevicePhase',36.),('DeviceElapsed',36.)]:material_param(a,k,v)
    details['device_materials'].append(label)
write(dest/'scene.json',details)
print('AP22 NIGHT',str(details['sky']),len(details['lighting']),str(dest),flush=True)
def override(pp,k,v):
    if setp(pp,'override_'+k,True):setp(pp,k,v)
def take(view):
    name,eye,target,fov,ev=view[:5]
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',name):raise ValueError(name)
    if (dest/(name+'.png')).exists():raise ValueError('Duplicate output '+name)
    eye=u.Vector(*eye);aim=u.Vector(*target)
    rot=u.MathLibrary.find_look_at_rotation(eye,aim)
    actor=aa.spawn_actor_from_class(u.SceneCapture2D,eye,rot,transient=True)
    c=actor.capture_component2d
    c.capture_every_frame=False;c.capture_on_movement=False;c.always_persist_rendering_state=True
    c.fov_angle=float(fov);c.capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    setp(c,'show_flag_settings',[u.EngineShowFlagsSetting(k,True) for k in ('EyeAdaptation','LocalExposure','GlobalIllumination','LumenGlobalIllumination','LumenReflections','DynamicShadows')])
    setp(c,'use_ray_tracing_if_enabled',True)
    rt=u.RenderingLibrary.create_render_target2d(w,1920,1080,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB,u.LinearColor(0,0,0,1),False)
    c.texture_target=rt
    pp=prop(c,'post_process_settings')
    override(pp,'motion_blur_amount',0.)
    override(pp,'dynamic_global_illumination_method',u.DynamicGlobalIlluminationMethod.LUMEN)
    override(pp,'reflection_method',u.ReflectionMethod.LUMEN)
    override(pp,'auto_exposure_method',u.AutoExposureMethod.AEM_HISTOGRAM)
    if ev is not None:
        override(pp,'auto_exposure_min_brightness',float(ev))
        override(pp,'auto_exposure_max_brightness',float(ev))
        override(pp,'auto_exposure_bias',0.)
    c.set_editor_property('post_process_settings',pp);c.set_editor_property('post_process_blend_weight',1.)
    actor.set_actor_location_and_rotation(eye,rot,False,False)
    try:
        if not u.ApartmentExteriorAuthoringTools.render_commandlet_camera(c,42):raise RuntimeError(name)
        u.RenderingLibrary.export_render_target(w,rt,str(dest),name+'.png')
        fn=dest/(name+'.png')
        if not fn.is_file():raise RuntimeError('No output for '+name)
        print('AP22 SHOT',name,fn.stat().st_size,flush=True)
    finally:
        c.texture_target=None
        aa.destroy_actor(actor)
        u.RenderingLibrary.release_render_target2d(rt)
print('AP22 scene flush',flush=True)
warm=u.ApartmentExteriorAuthoringTools.bake_city_reflection(w,[lookup['AP_Living_Sofa']],'/Game/ApartmentReviewOnly/Warm',u.Vector(1350,-735,165),64)
if not warm:raise RuntimeError('Cannot flush scene proxy transforms')
ids=set();done={};start=time.monotonic()
while time.monotonic()-start<700:
    orders=sorted(p for p in queue.glob('*.json') if p.stem not in ids)
    if not orders:time.sleep(.5);continue
    p=orders[0];ids.add(p.stem)
    batch=read(p)
    if batch.get('end'):break
    for v in batch.get('views',[]):
        try:take(v);done[v[0]]=v
        except Exception:print('AP22 SHOT FAILED',traceback.format_exc(),flush=True)
        write(dest/'shots.json',done)
    start=time.monotonic()
    print('AP22 BATCH DONE',p.stem,len(done),flush=True)
print('AP22 DONE',len(done),flush=True)
