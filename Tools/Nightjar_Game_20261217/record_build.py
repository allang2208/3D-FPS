"""Collect the actual FPSGAMEEditor linker output after a concurrent incremental build consumes our objects."""
import datetime,json,hashlib,re
from pathlib import Path
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
native=job/'Native';receipt=job/'build_receipt.json'
log=Path.home()/'AppData/Local/UnrealBuildTool/Log.txt'
source=log.read_text(encoding='utf8',errors='replace')
dll=project/'Binaries/Win64/UnrealEditor-FPSGAME.dll';target=dll.with_name('FPSGAMEEditor.target')
if not (('FPSGAMEEditor Win64 Development' in source) and (str(project) in source) and 'Result: Succeeded' in source and 'Link [x64] UnrealEditor-FPSGAME.dll' in source and 'WriteMetadata FPSGAMEEditor.target' in source):raise RuntimeError('Different build')
rsp=project/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME/UnrealEditor-FPSGAME.dll.rsp'
files=json.loads((native/'link.json').read_text())['changed']
cmd=rsp.read_text(encoding='utf-8-sig').lower()
objs={n:(rsp.parent/n).stat().st_mtime for n in files if n.lower() in cmd}
if len(objs)!=len(files) or dll.stat().st_mtime < max(objs.values()):raise RuntimeError('Link inputs changed')
previous=json.loads(receipt.read_text())
if previous['exit']==0:raise RuntimeError('Already completed')
(job/'first_build.json').write_text(json.dumps(previous,indent=2))
(job/'editor-shared.log').write_text(source,encoding='utf8')
def stamp(x):return datetime.datetime.fromtimestamp(x).isoformat()
r=dict(exit=0,target='FPSGAMEEditor',config='Win64 Development',producer='shared incremental UBT after first link contention',log='editor-shared.log',dll=str(dll),bytes=dll.stat().st_size,link=stamp(dll.stat().st_mtime),metadata=stamp(target.stat().st_mtime),objects={k:stamp(v) for k,v in objs.items()})
receipt.write_text(json.dumps(r,indent=2))
print(r['link'],r['bytes'],len(objs))
