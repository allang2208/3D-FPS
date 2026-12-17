from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA23"
src=source/"PlanA23"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA23")
garden=hm+"/PlanA23"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA22"

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():raise RuntimeError("Read in a separate commandlet only")
map_path="/Game/GameMaps/Design/L_HedgeMaze_Subject"
world=u.EditorLoadingAndSavingUtils.load_map(map_path)
if not world or world.get_path_name().split('.')[0]!=map_path:raise RuntimeError("Missing subject")
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
placements=[]
def xyz(v):return [v.x,v.y,v.z]
for a in actors.get_all_level_actors():
    if not isinstance(a,u.StaticMeshActor): continue
    comp=a.static_mesh_component
    sm=comp.static_mesh
    if not sm or "/Dungeons/HedgeMaze/" not in sm.get_path_name():continue
    name=sm.get_name()
    if not any(f in name for f in ("Paving","Curb","Terrain","GatePillar","Pilaster","Monument","UrnPedestal","CryptBrazier","CloisterFont","StoneBench","Obelisk","WeatheredStele","BotanicalVineArch","StoneWallPlinth","StonePlinth","Shrine","Tent_","Root","HedgePanel","Core_wall")):continue
    b=sm.get_bounding_box()
    angle=a.get_actor_rotation()
    placements.append(dict(name=name,label=a.get_actor_label(),p=xyz(a.get_actor_location()),angles=[angle.pitch,angle.yaw,angle.roll],scale=xyz(a.get_actor_scale3d()),lo=xyz(b.min),hi=xyz(b.max)))
receipt("static_input",placements)
print("Read static placement anchors",len(placements))
