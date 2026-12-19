from pathlib import Path
import json,hashlib
here=Path(__file__).resolve().parent
stage=here.parents[1]/'Work'/here.name
dest=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V9_Retarget_Base_A')
tasks=[(stage/'Output'/n,n) for n in ['V9_DE50X_Target_A.blend','SK_V9_DE50X_Target_A.fbx','Target.json']]
tasks+=[(here/'Rig.md','Rig.md'),(stage/'surface.npz','Recipe/surface.npz')]
tasks.extend([(here/n,'Recipe/'+n) for n in ('README.md','calibration.py','rig.py','Rig.md','publish.py')])
dest.mkdir(exist_ok=False)
receipt=[]
for src,rel in tasks:
    target=dest/rel
    target.parent.mkdir(exist_ok=True,parents=True)
    sha=hashlib.sha256()
    with src.open('rb') as fp,target.open('xb') as out:
        while piece:=fp.read(2**20):
            sha.update(piece);out.write(piece)
        receipt.append(dict(path=rel,bytes=out.tell(),sha256=sha.hexdigest()))
with (dest/'Files.json').open('x',encoding='utf8') as f:json.dump(dict(name='V9 DE50X target A',animation=False,files=receipt),f,indent=2)
print('SAVED',dest,len(receipt),sum(i['bytes'] for i in receipt))
