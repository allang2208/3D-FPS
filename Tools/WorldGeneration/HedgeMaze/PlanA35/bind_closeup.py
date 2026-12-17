from pathlib import Path
import json,hashlib,shutil,sys
project=Path(__file__).resolve().parents[4]
stage=project/'Work/HedgeMazeCamp/A35ReviewCurrent'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35')/"Closeup"
catalog="Content/ColdSteelData/hedgemaze_catalog.json"
backup=batch/"Before"/catalog
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
if not stage.exists() or (stage/"Content/Dungeons/HedgeMaze/PlanA35").resolve().is_relative_to(stage.resolve())==False:raise RuntimeError("Host")
if not (batch/'meshes.json').exists():
    backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists():
        if sha(project/catalog)!=sha(stage/catalog):raise RuntimeError("Production catalog changed")
        shutil.copy2(project/catalog,backup)
    for name in ["UnrealEditor.modules","UnrealEditor-FPSGAME.dll","UnrealEditor-ResidentHairStencil.dll"]:
        f="Binaries/Win64/"+name
        shutil.copy2(project/f,stage/f)
        if sha(stage/f)!=sha(project/f):raise RuntimeError("DLL changed")
    module=stage/"Binaries/Win64/UnrealEditor-FPSGAME.dll"
    (batch/'module.json').write_text(json.dumps({'file':str(module),'mtime':module.stat().st_mtime,'sha256':sha(module)},indent=2))
    print('V35 built module synchronized')
else:
    raw=backup.read_bytes()
    data=json.loads(raw.decode('utf-8-sig'))
    meshes=json.loads((batch/'meshes.json').read_text())
    for k,path in meshes.items():
        before=data["meshes"][k].encode()
        if raw.count(before)!=1:raise RuntimeError("Unknown role "+k)
        raw=raw.replace(before,path.encode())
    raw=raw.replace(b'"V35_MoonCourt"',b'"V35_MoonCourt_Closeup"')
    (stage/catalog).write_bytes(raw)
    (batch/'bindings.json').write_text(json.dumps(dict(sha256=sha(stage/catalog),meshes=meshes),indent=2))
    print('V35 closeups bound')
