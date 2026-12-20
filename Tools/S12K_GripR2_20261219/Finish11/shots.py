"""Transient scene captures of the saved UE model. No level or animation asset is modified."""
from pathlib import Path
import unreal as u, json,math,os
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():raise RuntimeError('Commandlet only')
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
O=Path(os.environ['S12K_CAPTURE'])
O.mkdir(exist_ok=True,parents=True)
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
created=[]
sk=u.load_asset('/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny')
if not sk:raise RuntimeError('Saved S12K skeletal mesh required')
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
    sky.light_component.set_intensity(1.27)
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
                       ('override_auto_exposure_bias',True),('auto_exposure_bias',.61),
                       ('override_bloom_intensity',True),('bloom_intensity',0.),
                       ('override_motion_blur_amount',True),('motion_blur_amount',0.)]:
        pp.set_editor_property(key,value)
    capture.post_process_settings = pp
    target=u.RenderingLibrary.create_render_target2d(world,2304,1296,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB,u.LinearColor(.028,.032,.039,1.))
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
    for name in ('MI_Manny_01','MI_Manny_02'):visibility(name,False)
    def wait():
        u.AutomationLibrary.finish_loading_before_screenshot()
        for k in range(6):
            capture.capture_scene()
            u.RenderingLibrary.read_render_target_raw_pixel(world,target,1152,648,False)
    # Put the camera and studio lights in the same reference frame regardless of the active pose.
    matte=spawn(u.StaticMeshActor,u.Vector()).static_mesh_component
    matte.set_mobility(u.ComponentMobility.MOVABLE)
    matte.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
    matte.set_world_scale3d(u.Vector(.04,28,28))
    matte.set_cast_shadow(False)
    flat=matte.create_dynamic_material_instance(0,u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    flat.set_vector_parameter_value('Color',u.LinearColor(.076,.088,.102,1.))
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
        lc.set_intensity(power*.63)
        lamps.append((xyz,lc))

    boxes=[]
    for side,dx,dy,dz,energy,wide,tall in [(1,111.,46.,53.,9.1,100.,84.),(-1,111.,46.,53.,9.1,100.,84.),(1,80.,-56.,-38.,3.4,74.,58.),(-1,80.,-56.,-38.,3.4,74.,58.)]:
        lamp=spawn(u.RectLight,u.Vector()).get_component_by_class(u.RectLightComponent)
        lamp.set_mobility(u.ComponentMobility.MOVABLE)
        lamp.set_editor_property('intensity_units',u.LightUnits.LUMENS)
        lamp.set_editor_property('cast_shadows',False)
        lamp.set_editor_property('source_width',wide)
        lamp.set_editor_property('source_height',tall)
        lamp.set_editor_property('attenuation_radius',480.)
        lamp.set_intensity(energy)
        boxes.append((lamp,(side*dx,dy,dz)))
    def shot(name,clip,t,look,eye,up,field=0,span=0):
        asset='/Game/Weapons/Saiga12K/AKM_R2/base/A_S12K_base_'+clip
        anim=u.load_asset(asset)
        if not anim:raise RuntimeError(asset)
        body.override_animation_data(anim,is_looping=False,is_playing=True,position=t,play_rate=0.)
        body.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE,True)
        body.set_position(t,False)
        body.set_skeletal_mesh_asset(None)
        body.set_skeletal_mesh_asset(sk)
        body.set_position(t,False)
        for slot in ['MI_Manny_01','MI_Manny_02']:visibility(slot,field>0 and name in ('Idle','Inspect','ForeMaster'))
        if hasattr(body,'refresh_bone_transforms'):body.refresh_bone_transforms()
        u.AutomationLibrary.finish_loading_before_screenshot()
        xf=body.get_socket_transform('WPN_root',u.RelativeTransformSpace.RTS_WORLD)
        basis=xf.rotation
        def rel(q):return basis.get_axis_x()*q[0]+basis.get_axis_y()*q[1]+basis.get_axis_z()*q[2]
        org=xf.translation
        for xyz,lc in lamps:lc.set_world_location(org+rel(xyz),False,False)
        for lamp,offset in boxes:
            lamp.set_world_location(org+rel(offset),False,False)
            lamp.set_world_rotation(u.MathLibrary.make_rot_from_xz(unit(rel((0,10,3))-rel(offset)),rel((0,0,1))),False,False)
        forward=unit(rel(look)-rel(eye))
        pos=org+rel(eye)
        rot=u.MathLibrary.make_rot_from_xz(forward,rel(up))
        matte.set_world_location(org+rel(look)+forward*100.,False,False)
        matte.set_world_rotation(rot,False,False)
        camera.set_actor_location(pos,False,True);camera.set_actor_rotation(rot,False)
        capture.projection_type=u.CameraProjectionMode.PERSPECTIVE if field else u.CameraProjectionMode.ORTHOGRAPHIC
        if field:capture.fov_angle=field
        else:capture.ortho_width=span
        wait()
        u.RenderingLibrary.export_render_target(world,target,str(O),'S12K_F11_'+name+'.png')
        # UE may leave allocation padding after the PNG end marker. Keep the original stream.
        exported=O/('S12K_F11_'+name+'.png')
        data=exported.read_bytes()
        end=data.find(bytes.fromhex('0000000049454E44AE426082'))
        if end>0 and len(data)>end+12:
            with exported.open('r+b') as fh:fh.truncate(end+12)
        report['captures'].append(dict(name=name,pose=asset,t=t,camera=eye,center=look))
        u.log('S12K_UE_SHOT '+name)
    shot('LeftAngle','idle',0.,(1.48,1.15,2.25),(163,-29,42),(0,0,1),span=20.9)
    shot('LeftDetail','idle',0.,(1.48,1.15,2.25),(151,12,-26),(0,0,1),span=21.9)
    shot('LeftStudio','idle',0.,(0,14.15,-4.17),(173,14.15,14),(0,0,1),span=99.8)
    shot('RightStudio','idle',0.,(0,14.15,-4.17),(-173,14.15,14),(0,0,1),span=99.8)
    shot('RightDetail','idle',0.,(-1.48,2.5,2.85),(-150,8,25),(0,0,1),span=27.4)
    shot('Idle','idle',0.,(1.,7.7,5.01),(7.,-21.5,11.5),(.052,0,1.),field=76.1)
    shot('Inspect','inspect',1.05,(.08,5.47,4.97),(23.7,-16.1,4.4),(.442,.372,.616),field=61.93)
    shot('ForeMaster','idle',0.,(0,29.88,5.14),(-30.,22.,22.),(0.,0.,1.),field=42.7405)
    # Unobstructed design-matching angle after all original unchanged lighting views.
    capture.fov_angle=42.7405
    for lamp,offset in boxes:
        lamp.set_intensity(0.)
    boxes=[]
    def box(where,energy,width,height,c):
        lamp=spawn(u.RectLight,u.Vector()).get_component_by_class(u.RectLightComponent)
        lamp.set_mobility(u.ComponentMobility.MOVABLE)
        lamp.set_editor_property('intensity_units',u.LightUnits.LUMENS)
        lamp.set_editor_property('cast_shadows',False)
        lamp.set_editor_property('source_width',width)
        lamp.set_editor_property('source_height',height)
        lamp.set_editor_property('attenuation_radius',420.)
        lamp.set_light_color(u.LinearColor(*c,1.))
        lamp.set_intensity(energy)
        boxes.append((lamp,where))
    box((-70,60,28),13.,61.,38.,(.99,.94,.87))
    box((-35,15,72),22.,60.,25.,(.80,.88,1.))
    box((-62,67,39),12.,17.,28.,(1.,.82,.59))
    box((-57,6,-24),8.,64.,25.,(.68,.81,1.))
    flat.set_vector_parameter_value('Color',u.LinearColor(.078,.072,.055,1.))
    for i,ev in [(2,.326)]:
        capture.capture_every_frame=False
        for (light,offset),basePower in zip(boxes,[13.,22.,12.,8.]):light.set_intensity(ev*basePower)
        pp.set_editor_property('auto_exposure_bias',.61)
        capture.post_process_settings=pp
        shot('Forelight'+str(i),'idle',0.,(0,29.88,5.14),(-30.,22.,22.),(0.,0.,1.),field=42.7405)
    # Smaller warm key towards the muzzle and a lower cool fill match the two stripes on Photo08.
    for lamp,offset in boxes:lamp.set_intensity(0.)
    boxes=[]
    box((-48,58,26),6.3,24.,11.,(1.,.90,.78))
    box((-32,25,54),2.8,35.,14.,(.97,.96,1.))
    box((-42,10,-25),2.2,53.,13.,(.65,.83,1.))
    box((-78,20,23),2.4,45.,36.,(1.,.98,.96))
    flat.set_vector_parameter_value('Color',u.LinearColor(.134,.120,.085,1.))
    shot('ForeStrip','idle',0.,(0,29.88,5.14),(-30.,22.,22.),(0.,0.,1.),field=42.7405)
finally:
    for obj in reversed(created):actors.destroy_actor(obj)
    (O/'S12K_F11_Views.json').write_text(json.dumps(report,indent=2),'utf8')
