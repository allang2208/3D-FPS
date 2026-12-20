"""Re-use the local room photo module. It lives solely in Review, not in game targets."""
import sys,os,json,shutil,subprocess
from pathlib import Path
project=Path.cwd()
here=Path(__file__).resolve().parent
base=Path(os.environ['T8_JOB'])/'Review'
base.mkdir(exist_ok=True)
prev=base.parents[1]/'20261219-BriarCloisterR1/Review'
src=here.parents[1]/'PlanA50/Review'
out=Path(sys.argv[1])
text=(prev/'CourtObserver.cpp').read_text(encoding='utf8')
i=text.index('static const FView Views[]')
j=text.index('struct FRun',i)
text=text[:i]+"""static const FView Views[]={
 {TEXT("Entrance"),{-1320.,450.,174.},{32.,325.,212.},73.f},
 {TEXT("Bed"),{-1010.,253.,173.},{0.,0.,243.},57.f},
 {TEXT("Branches"),{-871.,591.,221.},{7.,-24.,242.},58.f},
 {TEXT("Foot"),{144.,1085.,176.},{-17.,-19.,246.},54.f},
 {TEXT("Reverse"),{1013.,-250.,179.},{-6.,3.,251.},59.f},
 {TEXT("Court"),{-1278.,1274.,824.},{67.,349.,57.},82.f},
 {TEXT("Joint"),{-529.,98.,112.},{-72.,-28.,53.},69.f},
 {TEXT("Shade"),{-312.,-178.,170.},{-2.,-62.,207.},84.f},
 {TEXT("Plan"),{31.,461.,2290.},{-52.,455.,0.},94.f}
};
""" + text[j:]
text=text.replace('SM_BC1_Font','SM_CR2_Rest').replace('T2','T8')
text=text.replace('if(View==15)for(auto& C:Peers)if(C.IsValid())C->SetVisibility(false);','')
text=text.replace('if(++Frame<28)','if(++Frame<36)').replace('7.:1.7','13.:1.8')
text=text.replace('Record(TEXT("T8 ")+T.GetLocation().ToString());','Record(TEXT("T8 ")+T.GetLocation().ToString()+TEXT(" mesh=")+Pool->GetStaticMesh()->GetPathName());')
(base/'CourtObserver.cpp').write_text(text,encoding='utf8')
s=(src/'host.py').read_text(encoding='utf-8-sig')
exec('here=base\nwork=base\nbuild=work/"Probe"\ngame=work/"Final"\n'+s[s.index('out.mkdir'):])
shutil.copy2(prev/'attach.py',base/'attach.py')
obj='Intermediate/Build/Win64/x64/UnrealEditor/Development/CourtObserver'
compiler=Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64')
folder=build/obj
folder.mkdir(parents=True,exist_ok=True)
(build/'Binaries/Win64').mkdir(parents=True,exist_ok=True)
for file,exe in [('CourtObserver.cpp.obj.rsp','cl.exe'),('UnrealEditor-CourtObserver.dll.rsp','link.exe')]:
    raw=(prev/'Probe'/obj/file).read_text(encoding='utf-8-sig')
    for item in ('Source/CourtObserver/CourtObserver.cpp','Binaries/Win64/UnrealEditor-CourtObserver.',obj+'/CourtObserver.cpp.'):
        raw=raw.replace((prev/'Probe'/item).as_posix(),(build/item).as_posix())
    rsp=folder/file;rsp.write_text(raw)
    subprocess.run([compiler/exe,'@'+str(rsp)],cwd=Path(sys.argv[2])/'Source',check=True)
subprocess.run([sys.executable,base/'attach.py'],check=True)
