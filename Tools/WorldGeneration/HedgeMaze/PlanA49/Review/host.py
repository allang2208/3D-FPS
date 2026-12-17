"""Non-production FPSGAMEEditor target. Compare two wall kits on the same T6 instance."""
from pathlib import Path
import shutil, subprocess, json, hashlib
here=Path(__file__).resolve().parent
project=here.parents[4]
work=project/'Work/HedgeMazeCamp/A49Play'
build=work/'Probe'
game=work/'Final'
out=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49')
out.mkdir(exist_ok=True,parents=True)
def junction(dst,src):
    if dst.exists():
        if dst.resolve()!=src.resolve():raise RuntimeError(str(dst))
        return
    subprocess.run(['cmd.exe','/d','/c','mklink','/J',str(dst),str(src.resolve())],check=True)
md=dict(Name='CourtObserver',Type='Runtime',LoadingPhase='PostEngineInit')
folder=build/'Source/CourtObserver'
folder.mkdir(exist_ok=True,parents=True)
(build/'FPSGAME.uproject').write_text(json.dumps(dict(FileVersion=3,EngineAssociation='5.8',Modules=[md])))
(build/'Source/FPSGAMEEditor.Target.cs').write_text((project/'Source/FPSGAMEEditor.Target.cs').read_text(encoding='utf-8-sig').replace('ExtraModuleNames.Add("FPSGAME")','ExtraModuleNames.Add("CourtObserver")'))
(folder/'CourtObserver.Build.cs').write_text('''using UnrealBuildTool;
public class CourtObserver : ModuleRules {
    public CourtObserver(ReadOnlyTargetRules Target):base(Target) {
        PCHUsage=PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","Json","InputCore","RHI","RenderCore"});
    }
}''')
shutil.copy2(here/'CourtObserver.cpp',folder/'CourtObserver.cpp')
if not game.exists():
    game.mkdir(parents=True)
    for f in ('Config','Shaders'):shutil.copytree(project/f,game/f)
    junction(game/'Content',project/'Content')
    junction(game/'Plugins',project/'Plugins')
    d=json.loads((project/'FPSGAME.uproject').read_text(encoding='utf-8-sig'))
    d['Modules'].append(md)
    (game/'FPSGAME.uproject').write_text(json.dumps(d))
    (game/'Binaries/Win64').mkdir(parents=True)
    for f in ('UnrealEditor-ResidentHairStencil.dll','UnrealEditor.modules'):
        shutil.copy2(project/'Binaries/Win64'/f,game/'Binaries/Win64'/f)
    for part in ('CachedAssetRegistry','CachedAssetRegistryDiscovery.bin'):
        cache=project/'Intermediate'/part
        dst=game/'Intermediate'/part
        dst.parent.mkdir(exist_ok=True,parents=True)
        if cache.is_dir():shutil.copytree(cache,dst)
        elif cache.is_file():shutil.copy2(cache,dst)
print('Prepared isolated review game',game)
