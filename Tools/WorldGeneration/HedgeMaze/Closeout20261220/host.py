"""Isolated module and project, not installed. Bind the original project's content read-only."""
import sys,shutil,subprocess,json
from pathlib import Path
project=Path.cwd()
here=Path(__file__).resolve().parent
work=Path(sys.argv[1])/('ProbeRun' if '--side' in sys.argv else 'MainRun');work.mkdir(parents=True,exist_ok=True)
prev=work.parents[1]/'20261219-BriarCloisterR1/Review'
src=here.parent/'PlanA50/Review'
base=work;build=work/'Probe';game=work/'Final';out=work
pre=(prev/'CourtObserver.cpp').read_text(encoding='utf8').split('namespace CourtObservation')[0]
code=(here/'observer.inl').read_text(encoding='utf8')
(work/'CourtObserver.cpp').write_text(pre+code,encoding='utf8')
s=(src/'host.py').read_text(encoding='utf-8-sig')
exec('here=base\n'+s[s.index('out.mkdir'):])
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
subprocess.run([sys.executable,work/'attach.py'],check=True)
if '--side' in sys.argv:shutil.copy2(work.parent/'Native/UnrealEditor-FPSGAME.dll',game/'Binaries/Win64/UnrealEditor-FPSGAME.dll')
print('Ready',flush=True)
