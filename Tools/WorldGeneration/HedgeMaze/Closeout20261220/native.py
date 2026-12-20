"""Use the current FPSGAMEEditor response files and keep all compiler writes private."""
from pathlib import Path
import sys,subprocess,time,json
proj=Path.cwd()
dst=Path(sys.argv[1])/'Native'
dst.mkdir(exist_ok=True,parents=True)
mod=proj/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME'
cc=Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64')
cwd=Path(sys.argv[2])/'Source'
targets=['HedgeThornBell.cpp','HedgeWhisperStele.cpp','HedgeMazeDungeonGenerator.cpp']
glue=[p.name for p in mod.glob('Module.FPSGAME.*.cpp') if 'HedgeWhisperStele.gen.cpp' in p.read_text(encoding='utf-8-sig')]
if len(glue)!=1: raise RuntimeError('Regenerate FPSGAMEEditor build recipes before linking')
targets.extend(glue)
for item in targets:
    recipe=item+'.obj.rsp'
    rsp=(mod/recipe).read_text(encoding='utf-8-sig')
    rsp=rsp.replace((mod/item).as_posix()+'.',(dst/item).as_posix()+'.')
    (dst/recipe).write_text(rsp,encoding='utf8')
    subprocess.run([cc/'cl.exe','@'+str(dst/recipe)],cwd=cwd,check=True)
r='UnrealEditor-FPSGAME.dll.rsp'
lines=(mod/r).read_text(encoding='utf-8-sig')
for item in targets:
    assert (mod/(item+'.obj')).as_posix() in lines
    lines=lines.replace((mod/(item+'.obj')).as_posix(),(dst/(item+'.obj')).as_posix())
lines=lines.replace((proj/'Binaries/Win64/UnrealEditor-FPSGAME').as_posix(),(dst/'UnrealEditor-FPSGAME').as_posix())
assert '/OUT:"'+dst.as_posix()+'/' in lines
(dst/r).write_text(lines,encoding='utf8')
subprocess.run([cc/'link.exe','@'+str(dst/r)],cwd=cwd,check=True)
(dst/'built.json').write_text(json.dumps(dict(linked=True,installed=False,units=targets),indent=2))
