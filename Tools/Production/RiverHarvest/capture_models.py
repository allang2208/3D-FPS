"""Individual UE orthographic portraits of the meshes in the published harvest catalogue."""
from pathlib import Path
import json, math, os
import unreal as u
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Use a rendering commandlet.")
O=Path(os.environ["RIVER_SHOTS"])/"Models"
src=Path(os.environ["RIVER_RAW"])
catalog=json.loads((src/'models.json').read_text(encoding='utf-8'))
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
def frame(name,aim,width,pitch,components,target):
    cap.texture_target=target
    cap.clear_show_only_components()
    cap.show_only_component(plane)
    for part in components:cap.show_only_component(part)
    cap.ortho_width=width
    rad=math.radians(pitch)
    cam.set_actor_location(aim+V(-1450*math.cos(rad),0,1450*math.sin(rad)),False,True)
    cam.set_actor_rotation(R(pitch=-pitch,yaw=0,roll=0),False)
    if not u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap,21):
        raise RuntimeError('capture failed '+name)
    u.RenderingLibrary.export_render_target(W,target,str(O),name+".png")
    u.log("RIVERHARVEST rendered "+name)
def rt(w,h):
    return u.RenderingLibrary.create_render_target2d(W,w,h,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB,u.LinearColor(.16,.17,.18,1))
try:
    u.SystemLibrary.execute_console_command(W,'r.Streaming.FullyLoadUsedTextures 1')
    u.SystemLibrary.execute_console_command(W,'r.Shadow.Virtual.Enable 0')
    for pitch,yaw,energy,shadows in [(-43,46,5.6,True),(-17,139,1.3,False),(-36,-135,2.7,False)]:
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
    cap.projection_type=u.CameraProjectionMode.ORTHOGRAPHIC
    cap.primitive_render_mode=u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
    cap.capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property('override_custom_near_clipping_plane',True)
    cap.set_editor_property('custom_near_clipping_plane',.5)
    pp=cap.post_process_settings
    for k,v in [('auto_exposure_method',u.AutoExposureMethod.AEM_MANUAL),('auto_exposure_apply_physical_camera_exposure',False),('auto_exposure_bias',.12),('bloom_intensity',0.),('motion_blur_amount',0.),('vignette_intensity',.16)]:
        pp.set_editor_property('override_'+k,True)
        pp.set_editor_property(k,v)
    cap.post_process_settings=pp
    _,plane=mesh('/Engine/BasicShapes/Cube',P+V(0,0,-5))
    plane.set_world_scale3d(V(88,88,.1))
    plane.set_cast_shadow(False)
    mat=plane.create_dynamic_material_instance(0,u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    mat.set_vector_parameter_value('Color',u.LinearColor(.155,.176,.20,1))
    target=rt(1400,960)
    for entry in catalog:
        code=entry['code']
        actor,c=mesh(entry['path'],P)
        box=c.static_mesh.get_bounding_box()
        lo,hi=box.min,box.max
        angle=math.radians(entry['yaw'])
        rock_pitch=entry['pitch']
        ca,sa=math.cos(angle),math.sin(angle)
        pitch=math.radians(rock_pitch)
        # Keep the imported ground collar for rooted rocks. Float-free floor for scans.
        foot=0. if entry['rooted'] else lo.z+.025*(hi.z-lo.z)
        px=(lo.x+hi.x)/2
        py=(lo.y+hi.y)/2
        actor.set_actor_rotation(R(pitch=0,roll=0,yaw=entry['yaw']),False)
        actor.set_actor_location(P+V(-px*ca+py*sa,-px*sa-py*ca,-foot),False,True)
        xspan=hi.x-lo.x
        yspan=hi.y-lo.y
        h=hi.z-foot
        entry["size_cm"]=[xspan,yspan,hi.z if entry["rooted"] else hi.z-lo.z]
        entry["image"]=str(O/(code+".png"))
        w=abs(sa)*xspan+abs(ca)*yspan
        d=abs(ca)*xspan+abs(sa)*yspan
        width=max(w*1.115,(h*math.cos(pitch)+.75*d*math.sin(pitch))*1.17*1400/960)
        focus=max(0.,.47*h-.065*d*math.tan(pitch))
        frame(code,P+V(0,0,focus),width,rock_pitch,[c],target)
        actor.set_actor_location(P+V(10000,10000,-8000),False,True)
    (src/'portraits.json').write_text(json.dumps(catalog,indent=2,ensure_ascii=False),encoding='utf8')
finally:
    for obj in reversed(spawned):
        if obj:A.destroy_actor(obj)
