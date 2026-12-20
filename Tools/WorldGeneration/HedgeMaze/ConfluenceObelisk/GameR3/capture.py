from pathlib import Path
import sys,shutil,subprocess,json
project=Path.cwd()
here=Path(__file__).resolve().parent
base=Path(sys.argv[1])/'Review'
base.mkdir(exist_ok=True,parents=True)
prev=base.parents[1]/'20261219-BriarCloisterR1/Review'
src=here.parents[1]/'PlanA50/Review'
out=Path(sys.argv[2])/'UE_R3'
# Reuse the garden project's offscreen-only free camera module, never deployed to the game.
text=(prev/'CourtObserver.cpp').read_text(encoding='utf8')
i=text.index('static const FView Views[]')
j=text.index('struct FRun',i)
text=text[:i]+'''static const FView Views[]={
 {TEXT("Approach"),{-1026.,707.,166.},{399.,104.,321.},64.f},
 {TEXT("Court"),{-1030.,-821.,765.},{140.,-18.,142.},79.f},
 {TEXT("Threshold"),{233.,2.,164.},{1290.,0.,304.},78.f},
 {TEXT("Halo"),{-791.,236.,251.},{0.,0.,347.},75.f},
 {TEXT("Plumb"),{-342.,86.,204.},{-5.,-5.,274.},56.f},
 {TEXT("Stone"),{-304.,-119.,88.},{-75.,-37.,61.},61.f},
 {TEXT("Silk_01"),{-253.,-337.,345.},{0.,-154.,363.},64.f},
 {TEXT("Silk_02"),{-253.,-337.,345.},{0.,-154.,363.},64.f},
 {TEXT("Silk_03"),{-253.,-337.,345.},{0.,-154.,363.},64.f},
 {TEXT("FromWest"),{-1135.,-449.,157.},{349.,-57.,361.},70.f},
 {TEXT("Plan"),{-530.,0.,2755.},{22.,0.,40.},91.f},
 {TEXT("Aerial"),{-1043.,435.,1562.},{113.,-54.,24.},91.f}
};
''' + text[j:]
text=text.replace('SM_BC1_Font','SM_HC_Obelisk').replace('TeleportRoom T2','TeleportRoom HubConv').replace('T2','HC3')
text=text.replace('if(View==15)for(auto& C:Peers)if(C.IsValid())C->SetVisibility(false);','').replace('// Last shot only: suppress the additive V50 branch layer to isolate its contribution.','')
text=text.replace('if(++Frame<28)','if(++Frame<(View==7||View==8?12:34))').replace('7.:1.7','11.:(View==7||View==8?.25:1.65)')
text=text.replace('Record(TEXT("HC3 ")+T.GetLocation().ToString());','Record(TEXT("HC3 ")+T.GetLocation().ToString()+TEXT(" mesh=")+Pool->GetStaticMesh()->GetPathName());')
(base/'CourtObserver.cpp').write_text(text,encoding='utf8')
s=(src/'host.py').read_text(encoding='utf-8-sig')
block='here=base\nwork=base\nbuild=work/"Probe"\ngame=work/"Final"\n'+s[s.index('out.mkdir'):]
exec(block)
shutil.copy2(prev/'attach.py',base/'attach.py')
(base/'shoot.ps1').write_text((prev/'shoot.ps1').read_text(encoding='utf-8-sig').replace('T2_BriarCloister_V1/UE_R1','HubConv_ObeliskCourt_V1/UE_R3'),encoding='utf8')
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
shot.write_text(shot.read_text().replace("-WallSeed=73109","-WallSeed=73109").replace("'-game',","'-game','-NoAutoSDK','-NoTurnkey','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback','-Multiprocess','-NoAssetRegistryCacheWrite','-NoCrashDialog','-NoLiveCoding','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False',"))
