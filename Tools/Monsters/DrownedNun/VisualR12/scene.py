"""No PIE, no level save. Off-screen checks on the production skeletal mesh, six cloth sections and water."""
import unreal as u
from pathlib import Path
import os,time,json,math
base='/Game/Monsters/DrownedNun/'
phase=os.environ['DN_STAGE']
after=phase=='After'
out=Path(os.environ['DN_REVIEW'])/phase
out.mkdir(parents=True,exist_ok=True)
ed=u.get_editor_subsystem(u.EditorActorSubsystem)
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
lib=u.MaterialEditingLibrary
cmd=lambda text:u.SystemLibrary.execute_console_command(world,text)
# Advance every requested pose even though the commandlet has no live game world.
cmd('a.URO.Enable 0')
mesh=u.load_asset(base+'SK_DrownedNun')
cmd("Editor.AsyncAssetCompilationFinishAll")
report={'materials':{},'textures':{},'slots':[],'frames':[],'lods':S.get_lod_count(mesh)}
def prop(o,k):
    try:return str(o.get_editor_property(k))
    except Exception:return 'n/a'
for slot in mesh.get_editor_property('materials'):
    mat=slot.material_interface
    report['slots'].append([str(slot.material_slot_name),mat.get_name()])
    if mat.get_name() in report['materials']:continue
    interface=mat
    while isinstance(mat,u.MaterialInstanceConstant):mat=mat.get_editor_property('parent')
    rec={k:prop(mat,k) for k in ['used_with_clothing','used_with_skeletal_mesh','two_sided','blend_mode','shading_model','translucency_lighting_mode']}
    report['materials'][mat.get_name()]=rec
    used=lib.get_used_textures(mat)
    rec['maps']=[t.get_name() for t in used]
    for tex in used:
        if '/Monsters/DrownedNun/' not in tex.get_path_name():continue
        report['textures'][tex.get_name()]=[tex.blueprint_get_size_x(),tex.blueprint_get_size_y(),prop(tex,'srgb'),prop(tex,'compression_settings'),prop(tex,'lod_bias'),prop(tex,'max_texture_size')]
    print('DNR12 MAT',mat.get_name(),rec,flush=True)
for texname in report['textures']:
    tx=u.load_asset(base+'Textures/'+texname)
    if tx:
        report['textures'][texname][:2]=[tx.blueprint_get_size_x(),tx.blueprint_get_size_y()]
(out/'materials.json').write_text(json.dumps(report,indent=2))
# Neutral backdrop and matched lighting in this transient commandlet world.
def spawn(cls,p,ang=(0,0,0)):
    return ed.spawn_actor_from_class(cls,u.Vector(*p),u.Rotator(*ang),transient=True)
for p,y,i,rgb in [(-35,143,3.15,(1,.92,.83)),(-27,-108,2.28,(.7,.84,1)),(-32,42,3.8,(.78,.95,1)),(-17,88,1.82,(.68,.85,.94))]:
    act=spawn(u.DirectionalLight,(0,0,450),(0,p,y));lc=act.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_property('intensity',i);lc.set_editor_property('cast_shadows',False)
    lc.set_editor_property('light_color',u.Color(*[int(q*255) for q in rgb],255))
sky=spawn(u.SkyLight,(0,0,390));sc=sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE);sc.set_editor_property('intensity',1.18)
sc.set_editor_property('source_type',u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
sc.set_editor_property('cubemap',u.load_asset('/Game/UI/GunsmithWorkbench/T_StudioEnvironment'));sc.recapture_sky()
cube=u.load_asset('/Engine/BasicShapes/Cube');flat=u.load_asset('/Engine/BasicShapes/BasicShapeMaterial')
for p,s,col in [((0,0,-3),(32,32,.06),(.255,.304,.333)),((-760,0,350),(.12,48,23),(.141,.203,.227)),((1580,0,300),(.12,48,21),(.125,.174,.262)),((0,1740,300),(50,.1,21),(.141,.203,.227)),((0,-985,300),(50,.1,21),(.148,.322,.583))]:
    bd=spawn(u.StaticMeshActor,p).static_mesh_component;bd.set_static_mesh(cube);bd.set_world_scale3d(u.Vector(*s))
    mid=bd.create_dynamic_material_instance(0,flat);mid.set_vector_parameter_value('Color',u.LinearColor(*col,1.))
cap_a=spawn(u.SceneCapture2D,(300,0,138));cap=cap_a.capture_component2d
cap.set_editor_property('capture_source',u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property('capture_every_frame',False);cap.set_editor_property('capture_on_movement',False)
cap.set_editor_property('always_persist_rendering_state',True)
pp=cap.get_editor_property('post_process_settings')
for k,v in dict(auto_exposure_method=u.AutoExposureMethod.AEM_MANUAL,auto_exposure_apply_physical_camera_exposure=False,
        auto_exposure_bias=.05,bloom_intensity=.09,motion_blur_amount=0.,vignette_intensity=.2).items():
    pp.set_editor_property('override_'+k,True);pp.set_editor_property(k,v)
cap.set_editor_property('post_process_settings',pp)
portrait=u.RenderingLibrary.create_render_target2d(world,1120,1250,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
wide=u.RenderingLibrary.create_render_target2d(world,1392,906,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap.set_editor_property('texture_target',portrait)
def shot(tag,clip,sec,p,aim,fov,active=True):
    rt=wide if tag in ('Volley','Sweep','Surge','Death') else portrait
    cap.set_editor_property('texture_target',rt)
    actor=spawn(u.DrownedNunLord,(0,0,98.15))
    c=actor.get_component_by_class(u.SkeletalMeshComponent);c.set_skeletal_mesh_asset(mesh)
    c.set_relative_rotation(u.Rotator(0,0,-90),False,True)
    c.set_relative_location(u.Vector(0,0,-98.15),False,True)
    c.set_update_animation_in_editor(True)
    if hasattr(c,'set_update_cloth_in_editor'):c.set_update_cloth_in_editor(True)
    c.set_editor_property('visibility_based_anim_tick_option',u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    c.set_forced_lod(0 if tag=='Far' else 1)
    cmd('Editor.AsyncAssetCompilationFinishAll')
    path=base+'Animations/A_DN_'+clip
    a=u.load_asset(path)
    c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    c.override_animation_data(a,is_looping=False,is_playing=True,position=float(sec),play_rate=0.)
    c.play_animation(a,False)
    c.set_play_rate(0.)
    c.set_position(float(sec),False)
    if active:
        c.resume_clothing_simulation()
        c.force_cloth_next_update_teleport_and_reset()
    else:c.suspend_clothing_simulation()
    c.set_editor_property('cloth_blend_weight',.68 if active else 0.)
    simulation=-1
    if after:
        fx=actor.get_component_by_class(u.DNWaterSurface)
        clipid=['Idle','Move','Hit','Stun','Push','Death','Drive','Crescent','Votive','Volley'].index(clip)
        simulation=fx.author_frame(clipid,float(sec),active)
        bowl=c.create_dynamic_material_instance(c.get_material_index('M_DN_Spring'))
        center=c.get_socket_location('spring')
        if bowl:bowl.set_vector_parameter_value('SpringOrigin',u.LinearColor(center.x,center.y,center.z,1.))
        if clip=='Volley':
            event=json.loads((Path(os.environ['DN_BASE'])/'Attacks_R10/Author/ReleaseEvents.json').read_text())['events'][1]
            def ue(x):return u.Vector(-100*x[1],-100*x[0],100*x[2])
            start=ue(event['origin_m']);vel=ue(event['direction']);dist=(sec-event['sec'])*event['speed_mps']
            arrow=spawn(u.StaticMeshActor,(start.x+dist*vel.x,start.y+dist*vel.y,start.z+dist*vel.z))
            tip=u.MathLibrary.find_look_at_rotation(u.Vector(),vel)
            arrow.set_actor_rotation(u.MathLibrary.compose_rotators(u.Rotator(0,0,-90),tip),False)
            arrow.static_mesh_component.set_static_mesh(u.load_asset(base+'Water/SM_DN_Lance'))
    # Force a new skeletal render proxy once both pose and cloth buffer are ready.
    c.set_cast_shadow(False)
    cap.set_editor_property('fov_angle',float(fov))
    pos=u.Vector(*p)
    cap_a.set_actor_location_and_rotation(pos,u.MathLibrary.find_look_at_rotation(pos,u.Vector(*aim)),False,True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        cap.capture_scene()
        time.sleep(.018)
    u.RenderingLibrary.export_render_target(world,rt,str(out),tag+'.png')
    if after and clip=='Volley':ed.destroy_actor(arrow)
    rec=dict(name=tag,simulations=simulation,clip=clip,t=sec,cloth=active,bone=str(c.get_socket_location('hand_r')),head=str(c.get_socket_location('head')))
    rec['spring']=str(c.get_socket_location('spring'))
    report['frames'].append(rec);print('DNR12 FRAME',rec,flush=True)
    ed.destroy_actor(actor)
shot('Front','Idle',.22,(360,0,161),(0,0,97),31)
shot('RightSleeve','Idle',.22,(203,64,137),(15,29,96),30)
shot('NoSim','Idle',.22,(203,64,137),(15,29,96),30,False)
if after:
    shot('Held','Idle',1.32,(148,-59,227),(36,0,131),29)
    shot('Move','Move',.42,(275,212,142),(0,0,96),34)
    shot('Lift','Votive',1.20,(297,152,174),(0,0,114),37)
    shot('Sweep','Crescent',1.27,(786,-41,455),(157,0,65),51)
    shot('Surge','Votive',3.15,(723,988,415),(383,0,95),53)
    shot('Volley','Volley',1.53,(226,432,190),(124,0,114),50)
    shot('Drive','Drive',.68,(170,355,165),(65,0,96),44)
    shot('Hit','Hit',.24,(308,10,135),(0,0,97),36)
    shot('Stun','Stun',1.47,(285,-93,139),(0,0,95),36)
    shot('Push','Push',.39,(253,-223,152),(0,0,99),36)
    shot('Death','Death',1.12,(187,221,207),(18,0,67),43,False)
    shot('Back','Idle',.22,(-354,8,149),(0,0,92),35)
    shot('Far','Idle',.22,(1850,14,165),(0,0,98),6.5,False)
for texname in report['textures']:
    tx=u.load_asset(base+'Textures/'+texname)
    if tx:
        report['textures'][texname][:2]=[tx.blueprint_get_size_x(),tx.blueprint_get_size_y()]
(out/'materials.json').write_text(json.dumps(report,indent=2))
print('DNR12_COMPLETE',phase,flush=True)
