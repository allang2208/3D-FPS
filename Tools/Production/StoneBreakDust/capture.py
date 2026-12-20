"""Frame-accurate in-engine preview of the two rock events, no gameplay world or map saves."""
from pathlib import Path
import json, math, os
import unreal as u
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Use a rendering commandlet.")
O=Path(os.environ["STONE_FRAMES"])
O.mkdir(exist_ok=True,parents=True)
W=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
A=u.get_editor_subsystem(u.EditorActorSubsystem)
V=u.Vector
R=u.Rotator
P=V(0,0,12500)
spawned=[]
def spawn(cls,p,r=R()):
    obj=A.spawn_actor_from_class(cls,p,r,transient=True)
    spawned.append(obj)
    return obj
def mesh(path,position):
    m=u.load_asset(path)
    if not m:raise RuntimeError(path)
    ob=spawn(u.StaticMeshActor,position)
    c=ob.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(m)
    c.set_forced_lod_model(1)
    return ob,c
def rt(w,h):
    return u.RenderingLibrary.create_render_target2d(W,w,h,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB,u.LinearColor(.16,.17,.18,1))
try:
    u.SystemLibrary.execute_console_command(W,'r.Streaming.FullyLoadUsedTextures 1')
    u.SystemLibrary.execute_console_command(W,'r.Shadow.Virtual.Enable 0')
    for pitch,yaw,energy,shadows in [(-39,46,4.7,True),(-23,-32,1.7,False),(-32,-129,2.1,False)]:
        sun=spawn(u.DirectionalLight,P+V(0,0,1100),R(pitch=pitch,yaw=yaw,roll=0))
        sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
        sun.light_component.set_intensity(energy)
        sun.light_component.set_editor_property('cast_shadows',shadows)
    sky=spawn(u.SkyLight,P+V(0,0,900)).light_component
    sky.set_mobility(u.ComponentMobility.MOVABLE)
    sky.set_editor_property('source_type',u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.set_cubemap(u.load_asset('/Game/UI/GunsmithWorkbench/T_StudioEnvironment'))
    sky.set_intensity(1.8)
    sky.recapture_sky()
    cam=spawn(u.SceneCapture2D,P)
    cap=cam.capture_component2d
    cap.capture_every_frame=False
    cap.capture_on_movement=False
    cap.projection_type=u.CameraProjectionMode.PERSPECTIVE
    cap.primitive_render_mode=u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
    cap.capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property('override_custom_near_clipping_plane',True)
    cap.set_editor_property('custom_near_clipping_plane',.5)
    pp=cap.post_process_settings
    for k,v in [('auto_exposure_method',u.AutoExposureMethod.AEM_MANUAL),('auto_exposure_apply_physical_camera_exposure',False),('auto_exposure_bias',.24),('bloom_intensity',0.),('motion_blur_amount',0.),('vignette_intensity',.16)]:
        pp.set_editor_property('override_'+k,True)
        pp.set_editor_property(k,v)
    cap.post_process_settings=pp
    _,plane=mesh('/Engine/BasicShapes/Cube',P+V(0,0,-5))
    plane.set_world_scale3d(V(88,88,.1))
    plane.set_cast_shadow(False)
    mat=plane.create_dynamic_material_instance(0,u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    mat.set_vector_parameter_value('Color',u.LinearColor(.155,.176,.20,1))
    soil=u.load_asset(os.environ.get("STONE_SOIL",'/Game/UnrealNormandy/MaterialInstances/MI_Ground_01A'))
    if soil:plane.set_material(0,soil)
    plane.set_collision_profile_name('BlockAll')
    loaded=[u.load_asset(x) for x in ('/Engine/BasicShapes/Plane','/Game/Items/ProductionTools/StoneBreakDust/M_StonePowder',
        '/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip04')]
    if not all(loaded):raise RuntimeError('Missing stone effect asset')
    target=rt(1080,608)
    cap.texture_target=target
    cap.fov_angle=47.
    eye=P+V(-425,3,175)
    aim=P+V(0,0,47)
    cam.set_actor_location(eye,False,True)
    cam.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye,aim),False)
    cap.clear_show_only_components()
    cap.show_only_component(plane)
    granite,rock=mesh('/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_00A_Stone',P+V(0,0,-9))
    granite.set_actor_rotation(R(pitch=0,yaw=70,roll=0),False)
    rock.set_world_scale3d(V(.57,.57,.57))
    rock.set_collision_profile_name('BlockAll')
    cap.show_only_component(rock)
    radius=round(.47*354.719*.57)
    pickups=[]
    def smallstone(k,x,y,span,angle):
        a,c=mesh('/Game/RuralAustralia/StaticMeshes/Rocks/Rock_S_0'+str(k)+'/SM_Rock_S_0'+str(k),P)
        box=c.static_mesh.get_bounding_box()
        sc=span/max(box.max.x-box.min.x,box.max.y-box.min.y)
        c.set_world_scale3d(V(sc,sc,sc))
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        a.set_actor_location(P+V(x,y,-box.min.z*sc-1.0),False,True)
        a.set_actor_rotation(R(pitch=0,yaw=angle,roll=0),False)
        return c
    for x,y,w,spin in [(102,-195,35,47),(83,-157,16,21),(76,-167,8,110),(-76,154,23,20),
                       (-88,175,36,113),(-55,145,9,330),(136,98,12,46),(124,83,5,266),
                       (28,118,6,280),(-81,-127,8,321),(-87,-135,4,14)]:
        cap.show_only_component(smallstone(1,x,y,w,spin))
    for x,y,w,spin in [(-15,25,28,65),(7,-21,24,150)]:
        finding=smallstone(2,x,y,w,spin)
        finding.set_visibility(False)
        pickups.append(finding)
    if not u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap,22):raise RuntimeError('Camera unavailable')
    hit=P+V(-37,-21,72)
    normal=V(-1,0,0)
    try:
        ray=u.SystemLibrary.line_trace_single(W,eye,P+V(2,-24,52),u.TraceTypeQuery.TRACE_TYPE_QUERY1,False,
                                             [],u.DrawDebugTrace.NONE,True)
        if ray:
            fields=ray.to_tuple()
            if fields[0] and (fields[5]-P).length()<180:
                hit=fields[5]
                normal=fields[7]
    except Exception as exc:u.log('STONEDUST contact '+str(exc))
    u.log("STONEDUST contact "+str(hit-P))
    def start(at,minor,offset):
        effect=spawn(u.ProductionBreakEffect,at)
        effect.step_stone_capture(2279,minor,offset,radius,eye,0.)
        parts=effect.get_components_by_class(u.InstancedStaticMeshComponent)
        for c in parts:cap.show_only_component(c)
        u.log("STONEDUST parts "+str([(c.get_name(),c.get_instance_count()) for c in parts]))
        return effect
    tap=final=None
    # Two actual game-event calls, sampled at 25 fps to align with 1.16 s between contacts.
    for idx in range(96):
        if idx==8:tap=start(hit+normal*8.,True,V())
        if 8<=idx<28:tap.step_stone_capture(2279,True,V(),radius,eye,(idx-8)/25.)
        if idx==28:tap.set_actor_hidden_in_game(True)
        if idx==37:
            rock.set_visibility(False)
            rock.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            final=start(P,False,hit-P)
        if idx>=37:final.step_stone_capture(2279,False,hit-P,radius,eye,(idx-37)/25.)
        if idx==44:
            for c in pickups:
                c.set_visibility(True)
                cap.show_only_component(c)
        if not u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap,3):raise RuntimeError('Frame '+str(idx))
        u.RenderingLibrary.export_render_target(W,target,str(O),'stone_%03d.png'%idx)
        if idx%20==0:u.log('STONEDUST frame '+str(idx))
finally:
    for a in reversed(spawned):
        if a:A.destroy_actor(a)
