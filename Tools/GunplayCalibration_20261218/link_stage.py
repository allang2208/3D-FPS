"""Use the module's current ordinary link recipe with a private set of replacement objects.
Never install this side build over the live editor. The project build remains authoritative."""
from pathlib import Path
import subprocess,json
tool=Path(__file__).resolve().parent;project=tool.parents[1]
mod=project/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME'
dest=project/'Work'/tool.name/'Native'
objects={unit+'.obj':dest/(unit+'.obj') for unit in json.loads((dest/'units.json').read_text())}
recipe=mod/'UnrealEditor-FPSGAME.dll.rsp'
lines=recipe.read_text(encoding='utf-8-sig').splitlines()
out=[];matched=[]
for line in lines:
    p=Path(line.strip('"'))
    if p.name in objects and p.parent==mod:
        line='"'+objects[p.name].as_posix()+'"'
        matched.append(p.name)
    if line.startswith('/OUT:'):line='/OUT:"'+(dest/'UnrealEditor-FPSGAME.dll').as_posix()+'"'
    if line.startswith('/PDB:'):line='/PDB:"'+(dest/'UnrealEditor-FPSGAME.pdb').as_posix()+'"'
    out.append(line)
new='GunplayRecoilMotion.cpp.obj'
if new in objects and new not in matched:
    out.append('"'+objects[new].as_posix()+'"')
    matched.append(new)
if set(objects)!=set(matched):raise RuntimeError(set(objects)-set(matched))
rsp=dest/recipe.name;rsp.write_text('\n'.join(out)+'\n',encoding='utf-8')
compiler='C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64/link.exe'
code=subprocess.call([compiler,'@'+str(rsp)],cwd='E:/Program Files (x86)/UE_5.8/Engine/Source')
(dest/'link.json').write_text(json.dumps(dict(changed=matched,exit=code,installed=False),indent=2))
print('Linked isolated module:',code,len(matched))
raise SystemExit(code)
