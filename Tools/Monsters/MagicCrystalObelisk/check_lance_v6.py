"""Inspect V5 and V6 from the same transient M26 camera positions. No PIE or level writes."""
import json
from pathlib import Path
import unreal as u

content=(Path(__file__).resolve().parents[3]/"Content").resolve()
out=content.parent/"ArtReviews/MagicCrystalObelisk/LanceV6_20261212"
out.mkdir(exist_ok=True,parents=True)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
V=u.Vector
def spawn(cls,loc,pyr=(0,0,0)):
    return actors.spawn_actor_from_class(cls,loc,u.Rotator(pitch=pyr[0],yaw=pyr[1],roll=pyr[2]),transient=True)

catalog=json.loads((content/"ColdSteelData/mine_cavern_catalog.json").read_text(encoding="utf-8-sig"))
room=next(r for r in catalog["small_rooms"] if r["code"]=="M26")
def place(item,xf):
    sm=spawn(u.StaticMeshActor,V(*xf["loc"]),xf["rot_pyr"]).static_mesh_component
    sm.set_static_mesh(u.load_asset(item["mesh"]))
    sm.set_world_scale3d(V(*xf["scale"]))
    for i,m in enumerate(item["mat_overrides"]):
        if m:sm.set_material(i,u.load_asset(m))
for item in room["meshes"]:
    place(item,item)
for item in room["his_instances"]:
    for xf in item["instances"]:place(item,xf)
for socket in (room["entry_socket"],room["exit_socket"]):
    seal=next(m for m in catalog['boss_room']['meshes'] if 'EntryRockSeal' in m['label'])
    place(seal,dict(loc=socket["pos"],rot_pyr=(0,socket["yaw"],0),scale=(1.45,1.5,1.5)))

x,y,z=room["event_anchors"]["E_Center"]
def local(a,b,h):return V(x-a,y-b,z+h)
rock=u.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
for dx in (-1210,1210):
    stop=spawn(u.StaticMeshActor,local(dx,0,180)).static_mesh_component
    stop.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
    stop.set_world_scale3d(V(1.,15.,14.))
    stop.set_material(0,rock)
sky=spawn(u.SkyLight,local(0,0,540)).get_component_by_class(u.SkyLightComponent)
sky.set_mobility(u.ComponentMobility.MOVABLE)
sky.set_editor_property("source_type",u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
sky.set_editor_property("cubemap",u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment"))
sky.set_editor_property("intensity",.52)
sky.recapture_sky()
for pitch,yaw,power,col in [(-32,28,3.4,(.82,.91,1.)),(-25,-127,2.45,(.48,.66,1.))]:
    c=spawn(u.DirectionalLight,local(0,0,600),(pitch,yaw,0)).get_component_by_class(u.DirectionalLightComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_editor_property("intensity",power)
    c.set_editor_property("cast_shadows",False)
    c.set_editor_property("specular_scale",.18)
    c.set_light_color(u.LinearColor(*col,1.))
fog=spawn(u.ExponentialHeightFog,local(0,0,150)).component
fog.set_editor_property("fog_density",.073)
fog.set_editor_property("fog_inscattering_luminance",u.LinearColor(.14,.25,.45,1.))
boss=spawn(u.MagicCrystalObelisk,local(0,0,360),(0,180,0))
eye=boss.get_eye_location()
impact=local(705,0,39)
parts={p.get_name():p for p in boss.get_components_by_class(u.StaticMeshComponent)}
u.log("LANCE_EYE "+str(eye)+" parts "+str(list(parts)))
views={
 "side":(local(375,-513,404),local(342,0,267),92.),
 "flank":(local(629,-525,370),local(310,0,277),88.),
 "player":(local(590,0,169),local(0,0,348),82.),
 "axis":(local(503,0,170),eye,82.),
}
def render(name,view):
    pos,aim,fov=views[view]
    actor=spawn(u.SceneCapture2D,pos)
    actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap=actor.capture_component2d
    rt=u.RenderingLibrary.create_render_target2d(world,1280,720,u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    for k,v in dict(texture_target=rt,capture_every_frame=False,capture_on_movement=False,
            capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,post_process_blend_weight=1.,
            always_persist_rendering_state=True,fov_angle=fov).items():cap.set_editor_property(k,v)
    pp=cap.get_editor_property("post_process_settings")
    for k,v in dict(auto_exposure_method=u.AutoExposureMethod.AEM_MANUAL,
            auto_exposure_apply_physical_camera_exposure=False,auto_exposure_bias=.12,
            bloom_intensity=.26,bloom_threshold=1.1,vignette_intensity=.18).items():
        pp.set_editor_property("override_"+k,True)
        pp.set_editor_property(k,v)
    cap.set_editor_property("post_process_settings",pp)
    actor.set_actor_location_and_rotation(pos,u.MathLibrary.find_look_at_rotation(pos,aim),False,True)
    if not u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap,16):raise RuntimeError(name)
    filename=name+"_"+view+".png"
    if name!="Warm":
        u.RenderingLibrary.export_render_target(world,rt,str(out),filename)
        u.log("LANCE_FRAME "+filename)
    cap.set_editor_property("texture_target",None)
    actors.destroy_actor(actor)
    u.RenderingLibrary.release_render_target2d(rt)

# V5 used one single-sided material and no moving wavefronts.
old=u.load_asset("/Game/Monsters/MineZombies/MagicCrystalObelisk/CombatV5/Materials/M_MCO_AzureBeam")
cylinder=u.load_asset("/Engine/BasicShapes/Cylinder")
sphere=u.load_asset("/Engine/BasicShapes/Sphere")
ray=impact-eye
length=(ray.x**2+ray.y**2+ray.z**2)**.5
for n,sm,pos,scale in [("AzureLance",cylinder,eye+ray*.5,V(.88,.88,length/100)),
                        ("EyeCharge",sphere,eye,V(1.05,1.05,1.05)),
                        ("LanceContact",sphere,impact,V(1.12,1.12,1.12))]:
    piece=parts[n]
    piece.set_static_mesh(sm)
    piece.set_material(0,old)
    piece.set_world_location(pos,False,True)
    piece.set_world_scale3d(scale)
    piece.set_visibility(True)
parts["AzureLance"].set_world_rotation(u.MathLibrary.make_rot_from_z(ray),False,True)
boss.get_component_by_class(u.PointLightComponent).set_intensity(1090.)
render("Warm","side")
for v in views:render("V5",v)

for label,age,frames in [("Gather",1.32,("player",)),("V6",2.62,views),("Travel",2.78,("side","flank")),("Stop",6.51,("player",))]:
    if not boss.preview_lance(impact,age):raise RuntimeError("Could not preview "+label)
    for v in frames:render(label,v)
