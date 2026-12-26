"""Reload the live BP. No preview hand actors or material overrides."""
import json,math
from pathlib import Path
import unreal as u
OUT=Path('F:/FPSGAMEData/ArtReviews/Monsters/HandBrain_R9Live_20261226')
OUT.mkdir(parents=True,exist_ok=True)
world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
V=u.Vector
R=u.Rotator
def msg(s):u.log('HB9LIVE '+str(s))
def load(s):
    obj=u.load_asset(s)
    if not obj:raise RuntimeError(s)
    return obj
def setp(obj,**kw):
    for k,v in kw.items():obj.set_editor_property(k,v)
def obj(cls,loc,rot=None):
    return actors.spawn_actor_from_class(cls,V(*loc),rot or R(),transient=True)
def rgb(col):return u.LinearColor(*col,1.)
def cmd(s):u.SystemLibrary.execute_console_command(world,s)
bp=load('/Game/Monsters/HandBrain/BP_HandBrain')
cdo=u.get_default_object(bp.generated_class())
prop=cdo.get_editor_property
ROOT=Path(__file__).resolve().parents[3]
work=ROOT/'Work/HandBrainR9Live'
folder=work/'frames'
folder.mkdir(exist_ok=True,parents=True)
style=prop('spectral_assets')
if not style:raise RuntimeError('No R5 assets')
msg('Binding '+style.get_path_name())
for key in ('hand','curl','apparition','fingers','pulse','wind','dust','chip','pebble'):
    msg(key+' '+style.get_editor_property(key).get_path_name())
for line in ('r.MotionBlurQuality 0','r.AntiAliasingMethod 1','r.FXAA.Quality 5','r.Streaming.PoolSize 1200','r.Tonemapper.GrainQuantization 0',
             'r.Shadow.Virtual.Enable 0','r.Shadow.MaxResolution 2048','r.SSR.Quality 0',
             'r.DynamicGlobalIlluminationMethod 0','r.ReflectionMethod 0','r.AmbientOcclusionLevels 3',
             'r.LensFlareQuality 0','r.EyeAdaptationQuality 0','r.ScreenPercentage 100'):
    cmd(line)
def light(p,y,i,color,shadow):
    dl=obj(u.DirectionalLight,(0,0,580),R(0,p,y)).get_component_by_class(u.DirectionalLightComponent)
    dl.set_mobility(u.ComponentMobility.MOVABLE)
    setp(dl,intensity=i,light_color=u.Color(*color,255),cast_shadows=shadow,specular_scale=.21 if shadow else .10)
    if shadow:setp(dl,light_source_angle=4.,dynamic_shadow_distance_movable_light=2200.)
    return dl
key=light(-36,143,5.9,(255,239,223),True)
fill=light(-11,224,2.3,(207,236,255),False)
rim=light(-26,-39,6.3,(169,209,255),False)
kick=light(12,150,1.6,(255,224,217),False)
edge=light(-10,52,2.1,(253,212,188),False)
sky=obj(u.SkyLight,(0,0,510)).get_component_by_class(u.SkyLightComponent)
sky.set_mobility(u.ComponentMobility.MOVABLE)
setp(sky,intensity=1.4,source_type=u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP,
     cubemap=load('/Game/UI/GunsmithWorkbench/T_StudioEnvironment'))
sky.recapture_sky()
def prop_mesh(asset,mat,loc,scale):
    a=obj(u.StaticMeshActor,loc)
    c=a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(asset)
    c.set_world_scale3d(V(*scale))
    c.set_cast_shadow(False)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    return c,c.create_dynamic_material_instance(0,mat)
cube=load('/Engine/BasicShapes/Cube')
basic=load('/Engine/BasicShapes/BasicShapeMaterial')
room=[]
for loc,scale,color in [((0,0,-2),(100,100,.04),(.044,.052,.061)),((-1350,0,600),(.1,80,16),(.016,.023,.035)),((0,1400,600),(80,.1,16),(.016,.023,.035)),((0,-1400,600),(80,.1,16),(.016,.023,.035))]:
    c,m=prop_mesh(cube,basic,loc,scale)
    m.set_vector_parameter_value('Color',rgb((.021,.026,.033) if loc[2]<0 else (.028,.033,.042)))
    room.append(m)
monster=obj(bp.generated_class(),(0,0,102))
body=monster.mesh
body.set_forced_lod(1)
body.set_update_animation_in_editor(True)
setp(body,visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
gun=obj(u.SkeletalMeshActor,(0,0,0))
vm=gun.skeletal_mesh_component
vm.set_skeletal_mesh_asset(load('/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny'))
vm.set_forced_lod(1);vm.set_update_animation_in_editor(True);vm.set_cast_shadow(False)
vm.set_mobility(u.ComponentMobility.MOVABLE)
vm.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
setp(vm,bounds_scale=5.)
idle=load('/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle')
cam=obj(u.SceneCapture2D,(600,0,120))
cap=cam.capture_component2d
setp(cap,capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,
     capture_on_movement=False,always_persist_rendering_state=True)
pp=cap.get_editor_property('post_process_settings')
for k,v in dict(auto_exposure_method=u.AutoExposureMethod.AEM_MANUAL,auto_exposure_apply_physical_camera_exposure=False,
                auto_exposure_bias=0.,bloom_intensity=.24,motion_blur_amount=0.,vignette_intensity=.32,
                ambient_occlusion_intensity=1.05,ambient_occlusion_radius=30.).items():
    setp(pp,**{'override_'+k:True,k:v})
setp(cap,post_process_settings=pp)
u.ForestVillageRegion.flush_all_shader_compilation()
u.AutomationLibrary.finish_loading_before_screenshot()
resolution=(1536,864)
ratio=resolution[0]/resolution[1]
rt=u.RenderingLibrary.create_render_target2d(world,*resolution,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
setp(cap,texture_target=rt)
def shoot(target,passes):
    for _ in range(passes):cap.capture_scene()
    u.RenderingLibrary.export_render_target(world,rt,str(target.parent),target.name)
    with target.open('r+b') as f:
        buf=f.read()
        end=buf.find(bytes.fromhex('0000000049454e44ae426082'))
        if end<0:raise RuntimeError('Incomplete render '+str(target))
        f.truncate(end+12)
def prime():
    cap.capture_scene()
    u.ForestVillageRegion.flush_all_shader_compilation()
    u.AutomationLibrary.finish_loading_before_screenshot()


# An editor capture has no PlayerCameraManager. Read only the cooked camera
# values; the live monster itself must instantiate and drive both hands.
lens=u.MathLibrary
def play(key,j):
    t=j/120.
    row=tracks[key][j]
    prop=row.get_editor_property
    pull=prop('pull')
    tilt=prop('tilt')
    kick=prop('kick')
    fov=prop('vertical_fov')
    shade=prop('shade')
    miss=key=='escape_frames'
    step=max(0.,min(1.,(t-.452)/.594))
    dx=290.*step*step*(3.-2.*step) if miss else 0.
    pos=V(446.-pull.x,-dx-pull.y,170.+pull.z)
    aim=lens.compose_rotators(tilt,lens.find_look_at_rotation(pos,V(0,0,105)))
    setp(cap,fov_angle=math.degrees(2*math.atan(math.tan(math.radians(fov*.5))*ratio)))
    cam.set_actor_location_and_rotation(pos,aim,False,True)
    gun.set_actor_location_and_rotation(pos+V(0.,0.,-kick*1.4),lens.compose_rotators(R(kick*.6,-kick*3.,-90.),aim),False,True)
    u.VillageTailorClerk.evaluate_preview_animation_and_cloth(vm,idle,t%max(.02,idle.get_play_length()),0.,1)
    setp(pp,vignette_intensity=.32+shade*.67,override_scene_fringe_intensity=True,scene_fringe_intensity=1.15*shade,
         override_color_saturation=True,color_saturation=u.Vector4(1.,1.,1.,1.-.22*shade),
         override_color_gain=True,color_gain=u.Vector4(1.+.11*shade,1.-.13*shade,1.-.10*shade,1.))
    setp(cap,post_process_settings=pp)
    monster.review_hand_brain_attack(0,t,pos,aim,fov,V(502.,0.,0.),V(),1,1 if t>=1. and not miss else 0,True)
    return [(str(c.get_editor_property('translucency_sort_priority')),c.is_visible()) for c in monster.get_components_by_class(u.SkeletalMeshComponent)
        if c.get_skeletal_mesh_asset()==style.get_editor_property('hand') and c.get_editor_property('translucency_sort_priority')>=20]
tracks={k:style.get_editor_property(k) for k in ['grip_frames','escape_frames']}
if any(len(rows)!=257 for rows in tracks.values()):raise RuntimeError('Track reload')
msg('View grip '+style.get_editor_property('view_grip').get_path_name())
report={}
for key in tracks:
    take='caught' if key=='grip_frames' else 'escape'
    dest=folder/take
    dest.mkdir(exist_ok=True,parents=True)
    seen=[]
    for j in range(0,257,2):
        slots=play(key,j)
        if not j:prime()
        n=sum(int(shown) for slot,shown in slots)
        if len(slots)>2:raise RuntimeError('unexpected third hand')
        if n:seen.append(j)
        if (j in (80,88) or (j in (126,156,200) and take=='caught')) and n!=2:raise RuntimeError((take,j,slots))
        if (j>=248 or (take=='escape' and j>=130)) and n:raise RuntimeError((take,j,slots))
        shoot(dest/('%04d.png'%(j//2)),3 if j==0 else 1)
        if j%48==0:msg(take+' '+str(j)+' '+str(slots))
    report[take]=dict(fps=60,first=seen[0]/120.,last=seen[-1]/120.,frames=129)
(OUT/'capture.json').write_text(json.dumps(report,indent=2))
msg('CAPTURE COMPLETE')
