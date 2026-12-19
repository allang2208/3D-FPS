"""R5-only release. Never merge into existing projects, directories or old motion versions."""
from pathlib import Path
import hashlib,json,shutil,os
here=Path(__file__).resolve().parent
stage=here.parents[1]/'Work'/here.name
output=stage/'Output'
bake=stage/'Bake'
src_root=Path(os.environ.get('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
dest=src_root/'MotionLibrary_R5'
manifest=json.loads((output/'Library.json').read_text(encoding='utf8'))
tasks=[]
for file in ('DE50X_R5_Library.blend','Library.json','Layers.json','Correctives.json','Correctives.csv','Clips.csv','SourceStats.json','Index.html','README.md'):
    tasks.append((output/file,file))
for name in ('SK_AW5_Bind','SK_AW5_Performance'):
    tasks.append((output/'FBX'/(name+'.fbx'),'FBX/'+name+'.fbx'))
for item in manifest['entries']:
    k=item['id']
    tasks.append((output/'FBX'/(k+'.fbx'),'FBX/'+k+'.fbx'))
    for field in ('id','delta_action'):
        if field in item:
            clip=item[field]+'.npz'
            tasks.append((bake/clip,'Authoring/Bake/'+clip))
for key in ('poses.npz','skin.npz'):
    tasks.append((bake/key,'Authoring/Bake/'+key))
for script in ('README.md','Guide.md','fit.py','author.py','library.py','export.py','catalogue.py','catalogue.html','publish.py'):
    tasks.append((here/script,'Authoring/Tools/'+here.name+'/'+script))
tasks.append((here.parent/'GModMotion/study.py','Authoring/Tools/GModMotion/study.py'))
dest.mkdir(exist_ok=False)
files=[]
for inp,rel in tasks:
    dst=dest/rel
    dst.parent.mkdir(exist_ok=True,parents=True)
    h=hashlib.sha256()
    with inp.open('rb') as a,dst.open('xb') as b:
        while chunk:=a.read(2**20):
            b.write(chunk);h.update(chunk)
        files.append(dict(path=rel,bytes=b.tell(),sha256=h.hexdigest()))
with (dest/'Files.json').open('x',encoding='utf8') as file:
    json.dump(dict(release='DE50X_R5',fps=manifest['fps'],timeline=manifest['total_samples'],files=files),file,indent=2,ensure_ascii=False)
print('R5_ARCHIVE',dest,len(files),sum(x['bytes'] for x in files),flush=True)
