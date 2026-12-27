"""R26 camera contract. Render only after saving the variant to the same isolated map package."""
from level import *
import re
import time,ctypes,struct
def pressure():
    # Leave system-wide settings alone. Defer the next render target when Windows runs short of commit.
    status=ctypes.create_string_buffer(64)
    struct.pack_into('<I',status,0,64)
    start=time.monotonic()
    while ctypes.windll.kernel32.GlobalMemoryStatusEx(status):
        available=struct.unpack_from('<Q',status,32)[0]
        if available>6*1024**3:return
        print('AP29 deferred for commit',available,flush=True)
        if time.monotonic()-start>600:raise RuntimeError('Defer camera batch until commit is available')
        time.sleep(10)
def record(w,dest,keys):
    dest.mkdir(exist_ok=True,parents=True)
    live=dict(published=sha(host/scene),files={})
    shots=read(r/'cameras.json')
    done={}
    if (dest/'shots.json').is_file():
        previous=read(dest/'scene.json')
        if previous['source_sha']!=live['published'] or previous['sky']['time']!=2130:raise RuntimeError('Stale prior capture')
        done=read(dest/'shots.json')
        if list(done)!=keys[:len(done)]:raise RuntimeError('Camera order changed')
        for k,view in done.items():
            data=(dest/(k+'.png')).read_bytes()
            # The native render target exporter reserves trailing zeroes after IEND.
            if view!=shots[k] or not data.startswith(b'\x89PNG') or b'\x00\x00\x00\x00IEND\xaeB\x60\x82' not in data:raise RuntimeError('Incomplete image '+k)
        write(dest/'initial-session.json',previous)
        print('AP29 RESUME',dest.name,len(done),flush=True)
    aa=u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    lookup={a.get_actor_label():a for a in actors(w)}
    sky=lookup['AP6_UDS_Sky']
    amb=lookup['AP7_Atmosphere']
    def prop(obj,k,fall=None):
        try:return obj.get_editor_property(k)
        except Exception:return fall
    def setp(obj,k,v):
        try:obj.set_editor_property(k,v);return True
        except Exception as ex:print('AP29 optional property',k,str(ex));return False
    def sky_info():
        return dict(time=prop(sky,'Time Of Day'),night=str(prop(sky,'Cached Night Filter')),suns=[dict(name=c.get_name(),intensity=prop(c,'intensity'),visible=prop(c,'visible'),rotation=str(c.get_world_rotation())) for c in sky.get_components_by_class(u.DirectionalLightComponent)])
    details=dict(source_sha=live['published'],source_baseline=read(base/'baseline.json')['sha256'],map=level,original_sky=sky_info(),game_run=False,lighting=[],device_materials=[],unchanged_map=True)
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
    print('AP29 NIGHT',str(details['sky']),len(details['lighting']),str(dest),flush=True)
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
            print('AP29 SHOT',name,fn.stat().st_size,flush=True)
        finally:
            c.texture_target=None
            aa.destroy_actor(actor)
            u.RenderingLibrary.release_render_target2d(rt)
    print('AP29 scene flush',flush=True)
    warm=u.ApartmentExteriorAuthoringTools.bake_city_reflection(w,[lookup['AP_Living_Sofa']],'/Game/ApartmentReviewOnly/Warm'+dest.name,u.Vector(1350,-735,165),64)
    if not warm:raise RuntimeError('Cannot flush scene proxy transforms')
    daytime=False
    for k in keys:
        if k in done:continue
        if k.startswith('day_') and not daytime:
            sky.set_editor_property("Time Of Day",900.)
            info=sky_info()
            details['day']=info
            write(dest/'scene.json',details)
            print('AP29 DAY',info,flush=True)
            daytime=True
        if daytime and not k.startswith('day_'):raise ValueError('Day views last')
        pressure()
        if k not in shots:raise KeyError(k)
        if (dest/(k+'.png')).exists():
            (dest/(k+'.png')).rename(dest/(k+'.incomplete-'+str(int(time.time()))+'.png'))
        take(shots[k])
        done[k]=shots[k]
        write(dest/'shots.json',done)
        # Drop transient capture views regularly rather than holding all viewpoints in the editor batch.
        if len(done)%4==0:
            import gc
            gc.collect();u.SystemLibrary.collect_garbage()
    if sha(host/scene)!=live['published']:raise ValueError('Unexpected disk change')
