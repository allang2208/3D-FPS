from pathlib import Path
import shutil,json,re,hashlib
project=Path(__file__).resolve().parents[4]
stage=project/"Work/HedgeMazeCamp/A37Stage"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA37")
for file in ("UnrealEditor.modules","UnrealEditor-FPSGAME.dll","UnrealEditor-ResidentHairStencil.dll"):
    rel="Binaries/Win64/"+file
    shutil.copy2(project/rel,stage/rel)
# The shared config contains an unsupported hair CVar. Remove only from this disposable host.
cfg=stage/"Config/DefaultScalability.ini"
if cfg.resolve().is_relative_to(stage.resolve()) and cfg.is_file():
    cfg.write_bytes(re.sub(rb'(?m)^r\.HairStrands\.[^\n]*\n?',b'',cfg.read_bytes()))
catalog="Content/ColdSteelData/hedgemaze_catalog.json"
data=(batch/"Before"/catalog).read_bytes()
name=json.loads((batch/'saved.json').read_text())['path']
anchor=b'    "portal_cheek_68x960":'
if data.count(anchor)!=1:raise RuntimeError('Catalog changed')
sep=b'\r\n' if b'\r\n' in data else b'\n'
data=data.replace(anchor,b'    "sundial_arch_header": '+json.dumps(name).encode()+b','+sep+anchor)
(stage/catalog).write_bytes(data)
(batch/'bindings.json').write_text(json.dumps(dict(sha256=hashlib.sha256(data).hexdigest(),asset=name,stage=str(stage)),indent=2))
print("HM37 bound",name)
