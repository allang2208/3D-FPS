from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA24"
src=source/"PlanA24"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24")
garden=hm+"/PlanA24"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA23"

files=["Source/FPSGAME/Dungeons/"+f for f in ("HedgeMazeDungeonGenerator.cpp","HedgeMazeDungeonGenerator.h","HedgeMazeLeafLitter.cpp","HedgeMazeLeafLitter.h","HedgeMazeGardenArt.h")]
files+=["Content/GameMaps/Design/L_HedgeMaze_Subject.umap","Content/ColdSteelData/hedgemaze_catalog.json"]
shaders={}
for k,short in dict(Paving="M_HM_V6_FlagstoneRelief",Soil="M_HM_V18_GardenBedSoil").items():
    path=hm+"/Materials/"+short
    m=must(path)
    n=custom(m)
    shaders[k]=dict(path=path,code=n.get_editor_property('code'),inputs=[str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')])
    files.append("Content/"+path[6:]+".uasset")
for rel in files:
    p=batch/"Before"/rel
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():shutil.copy2(root/rel,p)
receipt("shaders",shaders)
catalog=json.loads((batch/"Before/Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8-sig"))
def xyz(v):return [v.x,v.y,v.z]
def mesh(sm):
    b=sm.get_bounding_box()
    return dict(path=sm.get_path_name().split('.')[0],lo=xyz(b.min),hi=xyz(b.max),mats=[s.material_interface.get_path_name().split('.')[0] if s.material_interface else None for s in sm.get_editor_property("static_materials")],lod=sm.get_num_lods(),nanite=sm.get_editor_property("nanite_settings").enabled)
data={}
for k in ("garden_soil_bed_a","floor_flagstone_320","wall_core_320x960","wall_end_160","wall_clad_a","corner_core_160x960","portal_cheek_68x960","shrub_low","shrub_mid","shrub_wild","curb_320","pilaster_960","gate_pillar"):
    data[k]=mesh(must(catalog["meshes"][k]))
receipt("meshes23",data)
hills="/Game/WorldGeneration/TemperateHills"
da=must(hills+"/DA_TemperateHillsStreaming")
pal=[]
for sm in da.get_editor_property('shrubs'):
    if isinstance(sm,u.StaticMesh):pal.append(mesh(sm))
    elif sm and str(sm).startswith("/"):pal.append(mesh(must(str(sm))))
print("Active Hills static shrubs",len(pal),str(da.get_editor_property('shrubs'))[:470])
for letter in "ABCD":
    name=hills+"/ForestSpecies20261110/Meshes/SM_Hazel_"+letter
    if not any(t["path"]==name for t in pal) and lib.does_asset_exist(name):pal.append(mesh(must(name)))
receipt("hills",pal)
for t in pal[:8]:print("SHRUB",t)
if "-run=pythonscript" in u.SystemLibrary.get_command_line().lower():
    world=u.EditorLoadingAndSavingUtils.load_map("/Game/GameMaps/Design/L_HedgeMaze_Subject")
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    placements=[]
    for a in actors.get_all_level_actors():
        if not isinstance(a,u.StaticMeshActor):continue
        c=a.static_mesh_component
        sm=c.static_mesh
        if not sm or "/Dungeons/HedgeMaze/" not in sm.get_path_name():continue
        ang=a.get_actor_rotation()
        b=sm.get_bounding_box()
        placements.append(dict(name=sm.get_name(),label=a.get_actor_label(),p=xyz(a.get_actor_location()),angles=[ang.pitch,ang.yaw,ang.roll],scale=xyz(a.get_actor_scale3d()),lo=xyz(b.min),hi=xyz(b.max)))
    receipt("static_input",placements)
    print("HM24 sources",len(placements))
