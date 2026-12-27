"""Read-only offscreen studio on /Engine/Maps/Entry. Read the live player definitions."""
import os,sys,math,time,json,traceback,gc
from pathlib import Path
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
job=os.environ['PG_REVIEW_PASS']
root=Path(os.environ['PG_REVIEW'])
out=root/job
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():raise RuntimeError('Use review.ps1')
actor_sub=u.get_editor_subsystem(u.EditorActorSubsystem)
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
if world.get_name() not in ('Entry','Untitled'):raise RuntimeError(world.get_name())
V=u.Vector
R=u.Rotator
mo=read(DATA/'modular_outfits.json')
pb=read(DATA/'player_body.json')
log={}
def record(key,d):
    log[key]=d
    write(out/'poses.json',log)
def spawn(t,p=V(0,0,0),rot=R(0,0,0)):
    return actor_sub.spawn_actor_from_class(t,p,rot)
def asset(ref):
    a=u.load_asset(ref)
    if not a:raise RuntimeError('Missing '+ref)
    return a
def vector(a):return [round(x,5) for x in (a.x,a.y,a.z)]
def norm(a):
    m=math.sqrt(a.x*a.x+a.y*a.y+a.z*a.z)
    if m<.00001:raise ValueError('Invalid axis')
    return a*(1./m)
def cross(a,b):return V(a.y*b.z-b.y*a.z,a.z*b.x-b.z*a.x,a.x*b.y-b.x*a.y)
def console(s):u.SystemLibrary.execute_console_command(world,s)
for cmd in ['r.ScreenPercentage 100','r.Streaming.FullyLoadUsedTextures 1','r.MotionBlurQuality 0','r.DepthOfFieldQuality 0','r.SSR.Quality 0']:
    console(cmd)
for pitch,yaw,energy,rgb,shadow,angle in [
    (-33,-128,3.0,(255,239,211),True,8.),(-12,-46,1.55,(188,221,255),False,16.),
    (-21,52,2.7,(198,221,255),False,9.),(-14,149,1.8,(254,233,213),False,15.),
    (31,-90,1.95,(200,219,255),False,21.),(-4,-87,2.5,(255,245,237),False,35.),(-6,89,2.6,(224,236,255),False,36.),(-1,175,2.25,(240,244,255),False,34.)]:
    l=spawn(u.DirectionalLight,V(0,0,350),R(pitch=pitch,yaw=yaw,roll=0)).get_component_by_class(u.DirectionalLightComponent)
    l.set_mobility(u.ComponentMobility.MOVABLE)
    for k,v in dict(intensity=energy,light_color=u.Color(*rgb,255),cast_shadows=shadow,light_source_angle=angle).items():
        l.set_editor_property(k,v)
sky=spawn(u.SkyLight,V(0,0,320)).get_component_by_class(u.SkyLightComponent)
sky.set_mobility(u.ComponentMobility.MOVABLE)
sky.set_editor_property('intensity',3.6)
sky.set_editor_property('source_type',u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
sky.set_editor_property('cubemap',asset('/Game/UI/GunsmithWorkbench/T_StudioEnvironment'))
sky.recapture_sky()
for pos,sc,color in [((0,0,-2.3),(20,20,.04),(.052,.064,.08)),((0,-700,275),(20,.1,14),(.045,.055,.067)),((0,700,275),(20,.1,14),(.055,.065,.078)),((-700,0,275),(.1,20,14),(.066,.08,.098)),((700,0,275),(.1,20,14),(.066,.08,.098))]:
    c=spawn(u.StaticMeshActor,V(*pos)).static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(asset('/Engine/BasicShapes/Cube'))
    c.set_world_scale3d(V(*sc))
    c.set_cast_shadow(False)
    mid=c.create_dynamic_material_instance(0,asset('/Engine/BasicShapes/BasicShapeMaterial'))
    mid.set_vector_parameter_value('Color',u.LinearColor(*color,1.))
def target(w,h):return u.RenderingLibrary.create_render_target2d(world,w,h,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
portrait=target(1152,1792)
wide=target(1512,1008)
eye_rt=target(1920,1080)
eye_fov=math.degrees(2*math.atan(math.tan(math.radians(37.5))*16/9))
console('r.SetNearClipPlane 1')
cam=spawn(u.SceneCapture2D,V(0,365,100))
cap=cam.capture_component2d
for k,v in dict(capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,
    capture_on_movement=False,always_persist_rendering_state=True).items():cap.set_editor_property(k,v)
pp=cap.get_editor_property('post_process_settings')
for k,v in dict(auto_exposure_method=u.AutoExposureMethod.AEM_MANUAL,auto_exposure_apply_physical_camera_exposure=False,
    auto_exposure_bias=.37,bloom_intensity=.055,vignette_intensity=.18).items():
    pp.set_editor_property('override_'+k,True)
    pp.set_editor_property(k,v)
cap.set_editor_property('post_process_settings',pp)
def shoot(name,eye,aim,fov=38.,rt=wide):
    cap.set_editor_property('texture_target',rt)
    cap.set_editor_property('fov_angle',float(fov))
    cam.set_actor_location_and_rotation(eye,u.MathLibrary.find_look_at_rotation(eye,aim),False,True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for i in range(9):
        cap.capture_scene()
        time.sleep(.032)
    u.RenderingLibrary.export_render_target(world,rt,str(out),name+'.png')
    u.log('PG_VIEW '+name)
actors=[]
def reset():
    for a in reversed(actors):actor_sub.destroy_actor(a)
    actors.clear()
def hide(c,slots):
    for s in slots:
        if s<c.get_num_materials():c.show_material_section(s,0,False,0)
def skin(path,leader=None,pos=V(0,0,0),yaw=0.):
    a=spawn(u.SkeletalMeshActor,pos,R(pitch=0,yaw=yaw,roll=0))
    actors.append(a)
    c=a.skeletal_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_skeletal_mesh_asset(asset(path))
    c.set_forced_lod(1)
    c.set_bounds_scale(3.)
    c.set_update_animation_in_editor(True)
    c.set_editor_property('disable_post_process_blueprint',True)
    c.set_editor_property('visibility_based_anim_tick_option',u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    if leader:c.set_leader_pose_component(leader,True)
    return c
def pose(c,path,t):
    a=asset(path)
    before=vector(c.get_socket_location('hand_l'))
    u.GuardPoseLibrary.freeze(c,a,t)
    after=vector(c.get_socket_location('hand_l'))
    if before==after:raise RuntimeError('Reference pose was not updated '+path)
    u.log('PG_VIEW pose '+str([before,after]))
    u.AutomationLibrary.finish_loading_before_screenshot()
def world_set(rig):
    b,m=(pb,mo) if rig=='Jason' else (pb['body_variants']['kaitlin'],mo['body_variants']['kaitlin'])
    items=m['items']
    base=b['body_mesh']
    profile=m['profiles'][base]
    leader=skin(base)
    leader.set_visibility(False,False)
    cover=set(profile.get('base_hide_materials',[]))
    body=skin(profile['native_bare_skin'],leader)
    refs=[]
    for key in PIECES[1:]:
        v=items[key]
        cover.update(v.get('rig_world_covers',{}).get(rig,v.get('world_covers',v.get('covers',[]))))
        ref=(v['shoe_fit_meshes'][PIECES[4]] if key==PIECES[2] else v['rig_meshes'])[rig]
        refs.append(ref)
        skin(ref,leader)
    hide(body,cover)
    hd=b['head_equipment'][PIECES[0]]
    helmet=spawn(u.StaticMeshActor)
    actors.append(helmet)
    h=helmet.static_mesh_component
    h.set_mobility(u.ComponentMobility.MOVABLE)
    h.set_static_mesh(asset(hd['static_mesh']))
    h.set_forced_lod_model(1)
    helmet.attach_to_component(leader,u.Name(hd['attach_bone']),u.AttachmentRule.SNAP_TO_TARGET,
       u.AttachmentRule.SNAP_TO_TARGET,u.AttachmentRule.KEEP_RELATIVE,False)
    ref=vector(leader.get_socket_location('hand_l'))
    pose(leader,b['clips']['Unarmed.Idle'],.21)
    record(rig,dict(base=base,skin=profile['native_bare_skin'],cover=sorted(cover),materials=[str(k) for k in body.get_material_slot_names()],
        armor=refs,helmet=hd['static_mesh'],clip=b['clips']['Unarmed.Idle'],hand_before=ref,hand=vector(leader.get_socket_location('hand_l')),
        head=vector(leader.get_socket_location('head')),foot=vector(leader.get_socket_location('foot_l'))))
    for lab,x,y in [('Front',0,418),('Side',418,0),('Back',0,-418),('Quarter',209,362)]:
        shoot(rig+'_'+lab,V(x,y,95),V(0,0,94),20.1,portrait)
    shoot(rig+'_Knees',V(8,91,56),V(0,0,55),39)
    shoot(rig+'_Torso',V(27,115,121),V(0,0,118),35)
    reset()
def arms(rig,anim,t,label):
    m=mo['items']
    src,profile=next((ref,p) for ref,p in mo['profiles'].items() if p['rig_profile']==rig)
    if rig=='Super90':
        src,profile=next((ref,p) for ref,p in mo['profiles'].items() if '/Super90_MW22_' in ref)
        rig=profile['rig_profile']
    if rig=='ASH12':
        src,profile=next((ref,p) for ref,p in mo['profiles'].items() if 'SK_ASH12_Surface.' in ref)
    pos=V(0,0,255)
    driver=skin(src,None,pos,90)
    hide(driver,profile['hide_source_materials'])
    base=skin(profile['native_bare_skin'],driver,pos,90)
    hide(base,profile.get('base_hide_materials',[])+m[PIECES[1]]['covers']+m[PIECES[3]]['covers'])
    sl=skin(m[PIECES[1]]['rig_meshes'][rig],driver,pos,90)
    gl=skin(m[PIECES[3]]['rig_meshes'][rig],driver,pos,90)
    def bones(c):return {b:vector(c.get_socket_location(b)) for s in ('l','r') for b in ('hand_'+s,'lowerarm_'+s,'index_01_'+s,'thumb_01_'+s,'middle_01_'+s,'pinky_01_'+s)}
    ref=bones(driver)
    pose(driver,anim,t)
    hide(driver,profile['hide_source_materials'])
    record(label,dict(src=src,clip=anim,time=t,reference=ref,pose=bones(driver),sleeve=bones(sl),glove=bones(gl),
        skin_slots=[str(k) for k in base.get_material_slot_names()],weapon_slots=[str(k) for k in driver.get_material_slot_names()]))
    origin=pos+V(-3,0,0)
    aim=origin+(V(100,19,-26) if rig=='RuneSword' else V(100,0,-16))
    shoot(label+'_Eye',pos,pos+V(100,0,0),eye_fov,eye_rt)
    if job=='Eye':
        shoot(label+'_Eye',pos,pos+V(100,0,0),eye_fov,eye_rt)
    shoot(label+'_View',origin,aim,87,wide)
    center=(driver.get_socket_location('hand_l')+driver.get_socket_location('hand_r'))*.5
    shoot(label+'_Both',center+V(-56,21,25),center,63,wide)
    for side in ['l','r']:
        elbow,wrist,index,pinky,middle=[driver.get_socket_location(b+'_'+side) for b in ('lowerarm','hand','index_01','pinky_01','middle_01')]
        f=norm(middle-wrist)
        back=norm(elbow-wrist)
        edge=norm(pinky-index)
        d=norm(cross(edge,f))*(1 if side=='l' else -1)
        focus=wrist+back*2
        if side=='r':
            upper=driver.get_socket_location('upperarm_r')
            inside=norm(norm(upper-elbow)+norm(wrist-elbow))
            start=elbow-back*4.
            axis=norm(cross(inside,back))
            shoot(label+'_Elbow',start+inside*21+axis*30,start,49)
            shoot(label+'_Outer',start-inside*30-axis*12,start,52)
        shoot(label+'_'+side+'_upper',focus+d*46+back*10+edge*6,focus,46)
        shoot(label+'_'+side+'_inner',focus-d*38+back*8-edge*9,focus,44)
    def marker(comp,i,tint):
        mat=comp.create_dynamic_material_instance(i,asset('/Engine/BasicShapes/BasicShapeMaterial'))
        if mat:mat.set_vector_parameter_value('Color',u.LinearColor(*tint,1))
    for comp in [base,driver]:
        for i in range(comp.get_num_materials()) if comp==base else profile['hide_source_materials']:
            if i<comp.get_num_materials():marker(comp,i,(2.,0.,1.))
    for comp in [sl,gl]:
        for i in range(comp.get_num_materials()):
            mat=comp.get_material(i).get_name()
            if mat=='M_PG_Leather':marker(comp,i,(.015,.55,.18))
            elif mat=='M_PG_Cloth' or mat=='M_PG_Mail':marker(comp,i,(.05,.38,.95))
    shoot(label+'_ID',origin,aim,87,wide)
    shoot(label+'_EyeID',pos,pos+V(100,0,0),eye_fov,eye_rt)
    driver.set_visibility(False,False)
    center=(wrist+elbow)*.5
    shoot(label+'_Cut',center+inside*24+axis*23,center,66)
    shoot(label+'_CutBack',center-inside*26-axis*20,center,66)
    reset()
if job not in ('RigOnly','Eye'):
    for rig in ('Jason','Kaitlin'):world_set(rig)
if job!='BodyOnly':
    for args in [

       ('AKM','/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_idle',.15,'AKM'),
       ('M4','/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_inspect',1.10,'M4_inspect'),
       ('ASH12','/Game/Weapons/ASH12/Oden_R1/OT/A_ASH12_OT_idle',.15,'ASH12'),
       ('M4','/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_reload_empty',1.22,'M4_reload'),
       ('RuneSword','/Game/Weapons/AzureRunesword20260913/A_RuneSword_Idle',.25,'RuneSword'),
       ('Super90','/Game/Weapons/Super90_MW22_20261222/Animations/A_Super90_MW22_idle',.1,'Super90')]:
        try:arms(*args)
        except Exception:
            u.log_warning('PG_VIEW '+traceback.format_exc())
            reset()
u.log('PG_VIEW done')
