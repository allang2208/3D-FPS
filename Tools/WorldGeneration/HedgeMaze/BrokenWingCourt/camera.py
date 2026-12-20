from pathlib import Path
import sys,shutil,subprocess,json
project=Path.cwd()
here=Path(__file__).resolve().parent
base=Path(sys.argv[1])/'Review'
base.mkdir(exist_ok=True,parents=True)
prev=base.parents[1]/'20261219-BriarCloisterR1/Review'
src=here.parent/'PlanA50/Review'
out=Path(sys.argv[2])/'UE_R1'
# Reuse the garden project's offscreen-only free camera module, never deployed to the game.
text=(prev/'CourtObserver.cpp').read_text(encoding='utf8')
i=text.index('static const FView Views[]')
j=text.index('struct FRun',i)
text=text[:i]+'''static const FView Views[]={
 {TEXT("Entrance"),{-1217.,-14.,175.},{45.,5.,234.},74.f},
 {TEXT("Court"),{-1124.,-234.,811.},{-21.,-16.,143.},80.f},
 {TEXT("Bird"),{-865.,-529.,211.},{-39.,-436.,268.},68.f},
 {TEXT("Eyes"),{-231.,-99.,387.},{-57.,-255.,395.},47.f},
 {TEXT("Shoulder"),{-364.,-425.,327.},{-110.,-357.,285.},63.f},
 {TEXT("Feathers"),{-600.,164.,172.},{-156.,404.,56.},69.f},
 {TEXT("Fracture"),{-245.,-13.,118.},{-157.,198.,55.},61.f},
 {TEXT("Aerial"),{-615.,-8.,1610.},{0.,0.,9.},88.f},
 {TEXT("Profile"),{-1184.,-253.,162.},{-12.,-4.,241.},75.f},
 {TEXT("Front"),{-161.,96.,371.},{-58.,-252.,381.},36.f}
};
''' + text[j:]
text=text.replace('SM_BC1_Font','SM_BW_Plinth').replace('T2','T7').replace('Basis=FTransform(T.GetLocation());','Basis=FTransform(T.GetLocation()+FVector(30.,356.,0.));')
text=text.replace('if(!Setup(Gen)){++Fail;return End(TEXT("T7 not spawned"));}', '''if (!Setup(Gen))
            {
                if(++Pass>4){++Fail;return End(TEXT("T7 absent"));}
                ++Seed;Record(FString::Printf(TEXT("Seed %d"),Seed));
                PC->ConsoleCommand(FString::Printf(TEXT("fps.HedgeMaze.RerollSeed %d"),Seed),false);
                After=Now+5.;return true;
            }''')
text=text.replace('if(View==15)for(auto& C:Peers)if(C.IsValid())C->SetVisibility(false);','').replace('// Last shot only: suppress the additive V50 branch layer to isolate its contribution.','')
text=text.replace('if(++Frame<28)','if(++Frame<42)').replace('7.:1.7','10.:2.3')
if '--live-layout' in sys.argv:
 gen=(project/'Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp').read_text(encoding='utf-8-sig')
 place=gen.split('else if (R.ThemeId == TEXT("HM_Theme_BrokenWingCourt"))',1)[1].split('else if (R.ThemeId == TEXT("HM_Theme_ObsidianSundial"))',1)[0]
 bridge=(here/'live_layout.inl').read_text().replace('// COURT_LAYOUT',place)
 text='#include "Components/HierarchicalInstancedStaticMeshComponent.h"\n'+text
 text=text.replace('    bool Setup(AActor* Gen)',bridge+'\n    bool Setup(AActor* Gen)')
 text=text.replace('if (!Setup(Gen))','if (!Setup(Gen) && !(InstallInRolledCourt(Gen) && Setup(Gen)))')
(base/'CourtObserver.cpp').write_text(text,encoding='utf8')
s=(src/'host.py').read_text(encoding='utf-8-sig')
block='here=base\nwork=base\nbuild=work/"Probe"\ngame=work/"Final"\n'+s[s.index('out.mkdir'):]
exec(block)
shutil.copy2(prev/'attach.py',base/'attach.py')
(base/'shoot.ps1').write_text((prev/'shoot.ps1').read_text(encoding='utf-8-sig').replace('T2_BriarCloister_V1','T7_BrokenWingCourt_V1'),encoding='utf8')
# Compile this observer in isolation against the identical engine/editor ABI; old PCH read only.
obj='Intermediate/Build/Win64/x64/UnrealEditor/Development/CourtObserver'
compiler=Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64')
folder=build/obj
folder.mkdir(parents=True,exist_ok=True)
(build/'Binaries/Win64').mkdir(parents=True,exist_ok=True)
for file,exe in [('CourtObserver.cpp.obj.rsp','cl.exe'),('UnrealEditor-CourtObserver.dll.rsp','link.exe')]:
 raw=(prev/'Probe'/obj/file).read_text(encoding='utf-8-sig')
 for item in ('Source/CourtObserver/CourtObserver.cpp','Binaries/Win64/UnrealEditor-CourtObserver.',obj+'/CourtObserver.cpp.'):
  raw=raw.replace((prev/'Probe'/item).as_posix(),(build/item).as_posix())
 rsp=folder/file
 rsp.write_text(raw)
 subprocess.run([compiler/exe,'@'+str(rsp)],cwd=Path(sys.argv[3])/'Source',check=True)


shot=base/"shoot.ps1"
shot.write_text(shot.read_text().replace("-WallSeed=73109","-WallSeed=73112").replace("'-game',","'-game','-NoAutoSDK','-NoTurnkey','-NoZenAutoLaunch','-Multiprocess','-NoAssetRegistryCacheWrite','-NoCrashDialog','-NoLiveCoding','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False',"))
