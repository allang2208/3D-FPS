"""Compile the touched editor translation units into an isolated directory while the editor holds its DLL."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,sys
tool=Path(__file__).resolve().parent;project=tool.parents[1]

mod=project/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME'
dest=project/'Work'/tool.name/'Native'
dest.mkdir(exist_ok=True,parents=True)
# The per-instance motion state lives in a native field: compile the consumers, including generated units.
units=[]
for entry in (mod/'UnrealEditor-FPSGAME.dll.rsp').read_text(encoding='utf-8-sig').splitlines():
    obj=Path(entry.strip('"'))
    if obj.parent!=mod or not obj.name.endswith('.cpp.obj'): continue
    dep=obj.with_suffix('.dep.json')
    if not dep.is_file(): continue
    if 'fpsgunplayaniminstance.h' in dep.read_text(encoding='utf-8-sig').lower() or obj.stem in ['PistolDualWieldCombat.cpp','PistolDualWieldComponent.cpp','FPSGAMECharacterFiring.cpp']:
        units.append(obj.stem)
if 'GunplayRecoilMotion.cpp' not in units:units.insert(0,'GunplayRecoilMotion.cpp')
if not {'FPSGunplayAnimInstance.cpp','PistolDualWieldComponent.cpp','PistolDualWieldCombat.cpp','FPSGAMECharacterFiring.cpp'} <= set(units):
    raise RuntimeError("Editor dependency data unavailable")
print('Building',len(units),'editor units',flush=True)
(dest/'units.json').write_text(json.dumps(units,indent=2))
vs=Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64')
cwd='E:/Program Files (x86)/UE_5.8/Engine/Source'
def build(unit):
    rsp=mod/(unit+'.obj.rsp')
    if unit=='GunplayRecoilMotion.cpp' and not rsp.exists():rsp=mod/'PistolTacticalSprint.cpp.obj.rsp'
    if not rsp.exists():return (unit,'No response')
    lines=rsp.read_text(encoding='utf-8-sig').splitlines()
    if unit=='GunplayRecoilMotion.cpp':
        lines[0]='"'+(project/'Source/FPSGAME/Weapons'/unit).as_posix()+'"'
    opts=[]
    for l in lines:
        if l.startswith(('/experimental:log','/sourceDependencies')):continue
        if l.startswith('/Fo'):l='/Fo"'+(dest/(unit+'.obj')).as_posix()+'"'
        opts.append(l)
    response=dest/(unit+'.obj.rsp')
    response.write_text('\n'.join(opts)+'\n',encoding='utf8')
    out=dest/(unit+'.log')
    with out.open('wb') as log:ret=subprocess.run([str(vs/'cl.exe'),'@'+str(response)],cwd=cwd,stdout=log,stderr=subprocess.STDOUT).returncode
    print(unit,ret,flush=True)
    return (unit,ret)
with ThreadPoolExecutor(5) as p:failed=[x for x in p.map(build,sys.argv[1:] or units) if x[1]]
print(failed)
if failed:sys.exit(1)
