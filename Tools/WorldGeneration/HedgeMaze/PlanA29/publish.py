from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA29")
src=base/"PlanA29"

stage=project/"Work/HedgeMazeCamp/A29Stage"
relmap="Content/GameMaps/Design/L_HedgeMaze_Subject.umap"
catalog="Content/ColdSteelData/hedgemaze_catalog.json"
leaf="Content/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf.uasset"
packages=[*json.loads((batch/"meshes.json").read_text()).values(),"/Game/Dungeons/HedgeMaze/PlanA29/Materials/M_HM_A29_Undergrowth"]
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def protect():
    for rel in [relmap,catalog,leaf]:
        now=sha(project/rel)
        if now not in (sha(batch/"Before"/rel),sha(stage/rel)):raise RuntimeError("Concurrent revision "+rel)
    if sha(stage/relmap)!=json.loads((batch/"map.json").read_text())["sha256"]:raise RuntimeError("Stage map changed")
    if sha(stage/catalog)!=json.loads((batch/"bindings.json").read_text())["sha256"]:raise RuntimeError("Stage catalog changed")
    if not (stage/leaf).resolve().is_relative_to(stage.resolve()):raise RuntimeError("Private material required")
    if len(packages)!=13 or len(set(packages))!=13:raise RuntimeError("Incomplete import manifest")
    for package in packages:
        if not package.startswith("/Game/Dungeons/HedgeMaze/PlanA29/") or ".." in package:raise RuntimeError(package)
        rel="Content/"+package[6:]+".uasset"
        if not (stage/rel).resolve().is_relative_to(stage.resolve()):raise RuntimeError("Not private: "+rel)
        if (project/rel).exists() and sha(project/rel)!=sha(stage/rel):raise RuntimeError("Package collision "+rel)
def install(rel):
    a=stage/rel;b=project/rel
    b.parent.mkdir(parents=True,exist_ok=True)
    if b.exists() and sha(a)==sha(b):return
    temp=b.with_name(b.name+".hm27-new")
    if temp.exists():raise RuntimeError("Existing pending package "+str(temp))
    with a.open('rb') as fi,temp.open('xb') as fo:
        shutil.copyfileobj(fi,fo)
        fo.flush();os.fsync(fo.fileno())
    if sha(temp)!=sha(a):raise RuntimeError("Incomplete transfer "+rel)
    if b.exists() and (rel not in (leaf,relmap,catalog) or sha(b)!=sha(batch/"Before"/rel)):raise RuntimeError("Concurrent save "+rel)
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
    if u.find_object(None,"/Game/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf.M_HM_A28_DryLeaf"):raise RuntimeError("Loaded leaf material, preserve editor work")
    for path in packages:
        if u.find_object(None,path+"."+path.rsplit("/",1)[-1]):raise RuntimeError("Already in memory "+path)
    print("HM29 Using closed map, no editor switch. Game world active:",bool(world))
def publish(bridge):
    if bridge:protect_editor()
    protect()
    receipt={}
    for package in packages:
        rel="Content/"+package[6:]+".uasset"
        install(rel)
        receipt[rel]=sha(project/rel)
    for rel in (leaf,relmap,catalog):
        install(rel)
        receipt[rel]=sha(project/rel)
    (batch/"published.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
    print("HM29 Published",len(packages),"assets, map, catalog")
if __name__=="__main__":
    import sys
    if "unreal" not in sys.modules:
        import subprocess
        check=subprocess.run(["powershell.exe","-NoProfile","-Command","if(Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue){exit 2}"],creationflags=subprocess.CREATE_NO_WINDOW)
        if check.returncode:raise RuntimeError("Use loaded project bridge")
        publish(False)
    else:publish(True)
