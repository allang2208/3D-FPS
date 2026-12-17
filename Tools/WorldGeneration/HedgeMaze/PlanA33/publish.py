from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33")
src=base/"PlanA33"

stage=project/"Work/HedgeMazeCamp/A33Stage"

changed=["Content/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf.uasset","Content/Dungeons/HedgeMaze/PlanA32/Materials/M_HM_A32_Pavilion.uasset","Content/Dungeons/HedgeMaze/PlanA32/Materials/M_HM_A32_CourtVotives.uasset","Content/Dungeons/HedgeMaze/Materials/MI_HM_T1_OssuarySarcophagus.uasset","Content/Dungeons/HedgeMaze/Materials/MI_HM_T1_OssuaryGateWall.uasset"]
newmaster="Content/Dungeons/HedgeMaze/PlanA33/M_HM_A33_CourtStone.uasset"
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def guard():
    report=json.loads((batch/"materials.json").read_text(encoding="utf8"))
    for rel in [newmaster,*changed]:
        f=stage/rel
        if not f.resolve().is_relative_to(stage.resolve()):raise RuntimeError("Not private: "+rel)
        if rel==newmaster:
            if (project/rel).exists() and sha(project/rel)!=sha(f):raise RuntimeError("Court master collision")
        elif sha(project/rel) not in (sha(batch/"Before"/rel),sha(f)):raise RuntimeError("Concurrent material edit "+rel)
        if sha(f)!=report["/Game/"+rel[8:-7]]["sha256"]:raise RuntimeError("Changed after material save "+rel)
def install(rel):
    a=stage/rel;b=project/rel
    b.parent.mkdir(parents=True,exist_ok=True)
    if b.exists() and sha(a)==sha(b):return
    temp=b.with_name(b.name+".hm33-new")
    if temp.exists():raise RuntimeError("Existing pending package "+str(temp))
    with a.open('rb') as fi,temp.open('xb') as fo:
        shutil.copyfileobj(fi,fo)
        fo.flush();os.fsync(fo.fileno())
    if sha(temp)!=sha(a):raise RuntimeError("Incomplete transfer "+rel)
    if b.exists() and (rel not in changed or sha(b)!=sha(batch/"Before"/rel)):raise RuntimeError("Concurrent save "+rel)
    os.replace(temp,b)
def protect_editor():
    import unreal as u
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=project.resolve():raise RuntimeError("Not the production editor")
    ed=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    world=ed.get_game_world()
    dirty=list(u.EditorLoadingAndSavingUtils.get_dirty_content_packages())+list(u.EditorLoadingAndSavingUtils.get_dirty_map_packages())
    if any("HedgeMaze" in p.get_name() for p in dirty):raise RuntimeError("Preserved unsaved HedgeMaze work")
    if u.find_object(None,"/Game/GameMaps/Design/L_HedgeMaze_Subject.L_HedgeMaze_Subject"):raise RuntimeError("Maze map in memory")
    if world and "HedgeMaze" in world.get_path_name():raise RuntimeError("Maze in play")
    if world and u.GameplayStatics.get_all_actors_of_class(world,u.HedgeMazeDungeonGenerator):raise RuntimeError("Live maze in play")
    for rel in [newmaster,*changed]:
        package="/Game/"+rel[8:-7]
        if u.find_object(None,package+"."+package.rsplit("/",1)[-1]):raise RuntimeError("Package already in memory "+package)
def publish(bridge):
    if bridge:protect_editor()
    guard()
    hashes={}
    for rel in [newmaster,*changed]:
        install(rel)
        hashes[rel]=sha(project/rel)
    (batch/"published.json").write_text(json.dumps(hashes,indent=2),encoding="utf8")
    print("HM33 Published",len(hashes),"packages")
if __name__=="__main__":
    import sys
    if "unreal" not in sys.modules:
        import subprocess
        check=subprocess.run(["powershell.exe","-NoProfile","-Command","if(Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue){exit 2}"],creationflags=subprocess.CREATE_NO_WINDOW)
        if check.returncode:raise RuntimeError("Use production editor bridge")
        publish(False)
    else:publish(True)
