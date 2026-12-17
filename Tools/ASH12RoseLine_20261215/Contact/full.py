"""Transient scene captures of the saved UE model. No level or animation asset is modified."""
from pathlib import Path
import unreal as u, json,math
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():raise RuntimeError('Commandlet only')
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
O=root/'Work/ASH12RoseLine_Contact_20261216/Gallery'
O.mkdir(exist_ok=True,parents=True)
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
created=[]
sk=u.load_asset('/Game/Weapons/ASH12/RoseLine_R3/SK_ASH12_RoseLine_Manny')
if not sk:raise RuntimeError('Saved RoseLine skeletal mesh required')
report={'mesh':sk.get_path_name(),'gameplay':False,'captures':[]}
def unit(v):
    return v*(1./max(1.e-6,math.sqrt(v.x*v.x+v.y*v.y+v.z*v.z)))
def cross(a,b):
    return u.Vector(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x)
def spawn(cls, location, rotation=u.Rotator()):
    actor = actors.spawn_actor_from_class(cls, location, rotation, transient=True)
    if not actor: raise RuntimeError('Preview spawn failed ' + str(cls))
    created.append(actor)
    return actor

try:
    for rotation, intensity in [(u.Rotator(pitch=-36,yaw=48,roll=0),4.4), (u.Rotator(pitch=-23,yaw=-131,roll=0),3.1), (u.Rotator(pitch=29,yaw=118,roll=0),1.2)]:
        light = spawn(u.DirectionalLight, u.Vector(), rotation)
        light.light_component.set_mobility(u.ComponentMobility.MOVABLE)
        light.light_component.set_intensity(intensity*.7)
        light.light_component.set_editor_property("cast_shadows",False)
    sky = spawn(u.SkyLight, u.Vector())
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property('source_type', u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_cubemap(u.load_asset('/Game/UI/GunsmithWorkbench/T_StudioEnvironment'))
    sky.light_component.set_intensity(1.72)
    sky.light_component.recapture_sky()
    camera = spawn(u.SceneCapture2D, u.Vector())
    capture = camera.capture_component2d
    capture.capture_every_frame = False
    capture.capture_on_movement = False
    capture.projection_type = u.CameraProjectionMode.ORTHOGRAPHIC
    capture.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
    capture.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    capture.set_editor_property('override_custom_near_clipping_plane', True)
    capture.set_editor_property('custom_near_clipping_plane', .001)
    pp = capture.post_process_settings
    for key, value in [('override_auto_exposure_method',True),('auto_exposure_method',u.AutoExposureMethod.AEM_MANUAL),
                       ('override_auto_exposure_apply_physical_camera_exposure',True),('auto_exposure_apply_physical_camera_exposure',False),
                       ('override_auto_exposure_bias',True),('auto_exposure_bias',1.24),
                       ('override_bloom_intensity',True),('bloom_intensity',0.),
                       ('override_motion_blur_amount',True),('motion_blur_amount',0.)]:
        pp.set_editor_property(key,value)
    capture.post_process_settings = pp
    target=u.RenderingLibrary.create_render_target2d(world,1920,1080,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB,u.LinearColor(.028,.032,.039,1.))
    capture.texture_target=target
    actor=spawn(u.SkeletalMeshActor,u.Vector(0,0,230))
    body=actor.skeletal_mesh_component
    body.set_mobility(u.ComponentMobility.MOVABLE)
    body.set_skeletal_mesh_asset(sk)
    body.set_forced_lod(1)
    body.set_bounds_scale(3.)
    body.set_update_animation_in_editor(True)
    body.set_editor_property('visibility_based_anim_tick_option',u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    capture.show_only_component(body)
    slots={str(m.material_slot_name):i for i,m in enumerate(sk.materials)}
    def visibility(name,on):
        idx=slots[name];body.show_material_section(idx,0,on,0)
    for name in ('RL_SideL','RL_SideR'):visibility(name,False)
    def wait():
        capture.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world,target,500,320,False)
    def basis():
        rear=body.get_socket_transform('WPN_RearSight',u.RelativeTransformSpace.RTS_WORLD)
        x=unit(body.get_socket_location('WPN_FrontSight')-rear.translation)
        y=unit(cross(rear.rotation.get_axis_z(),x));z=unit(cross(x,y))
        return rear.translation,x,y,z
    # Put the camera and studio lights in the same reference frame regardless of the active pose.
    matte=spawn(u.StaticMeshActor,u.Vector()).static_mesh_component
    matte.set_mobility(u.ComponentMobility.MOVABLE)
    matte.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
    matte.set_world_scale3d(u.Vector(.04,8,8))
    matte.set_cast_shadow(False)
    flat=matte.create_dynamic_material_instance(0,u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    flat.set_vector_parameter_value('Color',u.LinearColor(.044,.052,.064,1.))
    capture.show_only_component(matte)
    lamps=[]
    for xyz,power in [((13,-93,67),3.1),((28,95,56),3.35),((66,-38,-52),1.55),((-45,38,-31),1.9)]:
        lc=spawn(u.PointLight,u.Vector()).get_component_by_class(u.PointLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property('use_inverse_squared_falloff',False)
        lc.set_editor_property('light_falloff_exponent',2.)
        lc.set_editor_property('cast_shadows',False)
        lc.set_editor_property('source_radius',28.)
        lc.set_editor_property('source_length',37.)
        lc.set_editor_property('attenuation_radius',348.)
        lc.set_intensity(power)
        lamps.append((xyz,lc))
    def shot(label,at,axis,span):
        org,x,y,z=basis()
        def rel(v):return x*v[0]+y*v[1]+z*v[2]
        forward=unit(rel(axis)*-1.)
        pos=org+rel(at)-forward*215.
        for xyz,lc in lamps:lc.set_world_location(org+rel(xyz),False,False)
        matte.set_world_location(org+rel(at)+forward*80.,False,False)
        matte.set_world_rotation(u.MathLibrary.make_rot_from_xz(forward,z),False,False)
        camera.set_actor_location(pos,False,True)
        camera.set_actor_rotation(u.MathLibrary.make_rot_from_xz(forward,z),False)
        capture.ortho_width=span
        wait()
        u.RenderingLibrary.export_render_target(world,target,str(O),label+'.png')
        report['captures'].append(label)
        u.log('ROSELINE_SCREEN '+label)
    anim=u.load_asset('/Game/Weapons/ASH12/ReloadReference20260919/A_ASH12_reload_empty')
    def sample(t,fitted=True,out=-1):
        if not u.PreviewPose.sample_frame(body,anim,float(t)/60.,fitted,out):
            raise RuntimeError('Pose not attached')
        for slot in ('RL_SideL','RL_SideR'):visibility(slot,False)
    names=['clavicle_r','upperarm_r','lowerarm_r','hand_r','WPN_ChargingHandle','WPN_root','lowerarm_twist_01_r','lowerarm_twist_02_r','upperarm_twist_01_r','upperarm_twist_02_r']+[f'{d}_0{i}_r' for d in ('index','middle','thumb','ring','pinky') for i in (1,2,3)]
    names+=['WPN_Trigger','WPN_SOCKET_Magazine','index_metacarpal_r','middle_metacarpal_r','ring_metacarpal_r','pinky_metacarpal_r']
    def frame():
        o,x,y,z=basis()
        def local(v):return [v.x*a.x+v.y*a.y+v.z*a.z for a in (x,y,z)]
        data={}
        for name in names:
            tr=body.get_socket_transform(name,u.RelativeTransformSpace.RTS_WORLD)
            q=tr.rotation
            data[name]=[local(tr.translation-o),local(q.get_axis_x()),local(q.get_axis_y()),local(q.get_axis_z())]
        return data
    O=O.parent/'Final'
    O.mkdir(exist_ok=True)
    sample(0)
    u.SystemLibrary.execute_console_command(world,'r.Streaming.FullyLoadUsedTextures 1')
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(5):shot('warm',(0.,0.,-18.),(.35,1.,-.22),42.)
    for i in range(199):
        sample(i)
        shot('Side%03d'%i,(-1.,6.,-19.),(.15,1.,.22),88.)
        if i<=32 or 93<=i<=124:
            aim=frame()['WPN_SOCKET_Magazine'][0]
            center=(-3.8,0.,-24.+max(-8.,(aim[2]+17.6)*.45))
            shot('Hand%03d'%i,center,(.48,1.,-.32),37.)
            shot('Inside%03d'%i,center,(.29,-1.,-.28),37.)
        if 126<=i<=172:
            shot('Action%03d'%i,(17.,6.,-6.),(.65,1.,-.27),37.)
    for i in range(33):
        sample(i,True,-7)
        aim=frame()['WPN_SOCKET_Magazine'][0]
        center=(-3.8,0.,-24.+max(-8.,(aim[2]+17.6)*.45))
        shot('Before%03d'%i,center,(.48,1.,-.32),37.)
    # Screen reference in the distance makes the camera motion visible.
    # The preview samples both transforms directly from the C++ presentation function.
    cards=[]
    def card(h,v,d,width,height,colour,thickness=2.):
        comp=spawn(u.StaticMeshActor,u.Vector()).static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
        comp.set_world_scale3d(u.Vector(thickness/100.,width/100.,height/100.))
        comp.set_cast_shadow(False)
        material=comp.create_dynamic_material_instance(0,u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
        material.set_vector_parameter_value('Color',u.LinearColor(*colour,1.))
        capture.show_only_component(comp)
        cards.append((comp,h,v,d))
    for x in (-220.,-102.,-36.,36.,102.,220.):
        card(x,0,152,2.,370.,(.016,.020,.026))
    for x in (-139.,139.):
        card(x,0,151,61.,330.,(.025,.031,.044))
        card(x,32.,145,36.,1.75,(.47,.26,.255))
        card(x,27.,145,36.,.48,(.24,.125,.125))
    for z in (-57.,37.,95.):
        card(0,z,153,510.,1.,(.012,.017,.024))
    card(0,73.,151,102.,8.,(.24,.29,.34))
    matte.set_world_scale3d(u.Vector(.05,8,8))
    lens=[[float(v) for v in line.split()] for line in (O.parent/'Samples/Lens.txt').read_text().splitlines()]
    def first(label,i,baseline=False):
        v=lens[i][:]
        if baseline:v=lens[120][:]
        def M(o):return u.Vector(v[o+1],-v[o],v[o+2])
        pos=actor.get_actor_location()+M(0)
        forward=M(3);up=M(6);right=unit(cross(up,forward))
        camera.set_actor_location(pos,False,True)
        camera.set_actor_rotation(u.MathLibrary.make_rot_from_xz(forward,up),False)
        eyeF=M(12);eyeU=M(15);eyeR=unit(cross(eyeU,eyeF))
        def local(m):return forward*(m.x*eyeF.x+m.y*eyeF.y+m.z*eyeF.z)+right*(m.x*eyeR.x+m.y*eyeR.y+m.z*eyeR.z)+up*(m.x*eyeU.x+m.y*eyeU.y+m.z*eyeU.z)
        back=pos-local(M(9))
        d=local(u.Vector(0,-1,0));h=local(u.Vector(1,0,0));z=local(u.Vector(0,0,1))
        orientation=u.MathLibrary.make_rot_from_xz(d,z)
        for c,x,y,depth in [*cards,(matte,0.,0.,158.)]:
            c.set_world_location(back+d*depth+h*x+z*y,False,False)
            c.set_world_rotation(orientation,False,False)
        org,xv,yv,zv=basis()
        for xyz,lc in lamps:lc.set_world_location(org+xv*xyz[0]+yv*xyz[1]+zv*xyz[2],False,False)
        capture.projection_type=u.CameraProjectionMode.PERSPECTIVE
        capture.fov_angle=math.degrees(2*math.atan(math.tan(math.radians(v[18]*.5))*16./9.))
        wait()
        u.RenderingLibrary.export_render_target(world,target,str(O),label+'.png')
        report['captures'].append(label)
        if i%10==0:u.log('ROSELINE '+label)
    sample(0)
    for _ in range(6):first('warm',0)
    for i in range(199):
        sample(i)
        first('Pov%03d'%i,i)
        if 131<=i<=172:first('Quiet%03d'%i,i,True)
finally:
    for a in reversed(created):actors.destroy_actor(a)
    (O/'capture.json').write_text(json.dumps(report))
