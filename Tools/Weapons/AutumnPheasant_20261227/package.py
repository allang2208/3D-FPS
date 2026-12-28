"""Collect the edited model, 4K maps and inspection images. Never rewrite a published version."""
import json,hashlib,zipfile,sys
from pathlib import Path
from PIL import Image
from form import HERE,WORK,BASE,SHEETS
review=WORK/'Review'
previews=['Hero','Chase','Stock','Fore','Reverse','Portrait','Side','Opening','Profiles','UV',
          'Blender_Workspace','Blender_Relief','Blender_PBR']
parts=json.loads((BASE/'GeometryAndBinding.json').read_text(encoding='utf8'))
if not parts['opened'].endswith('AutumnPheasant.blend'):raise ValueError(parts['opened'])
if any(x['boundary'] or x['flipped'] or x['flat'] or x['zero_uv'] or not x['weighted'] for x in parts['objects'].values()):
    raise ValueError("Geometry or skin issues")
if len(parts['textures'])!=12 or not all(x['packed'] for x in parts['textures'].values()):
    raise ValueError('Please pack shader sources')
report={}
for sheet in SHEETS:
    for kind in ['BaseColor','AO','Coat','Curvature','Height16','MaterialID','Metallic','NormalDX','NormalGL','ORM','Roughness']:
        p=BASE/'Textures'/sheet/f'AP_{sheet}_{kind}_4K.png'
        with Image.open(p) as im:
            if im.size!=(4096,4096):raise ValueError(p)
            if kind=='Height16' and '16' not in im.mode:raise ValueError('Height is not 16bit')
            report[p.name]=dict(size=im.size,mode=im.mode,range=im.getextrema(),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
print('verified',len(report),'textures')
(BASE/'Maps.json').write_text(json.dumps(report,indent=2))
receipt={}
for f in previews:
    p=review/(f+'.png')
    with Image.open(p) as im:
        receipt[f]=im.size
        im.verify()
print(receipt)
(BASE/'Images.json').write_text(json.dumps(receipt,indent=2))
p=WORK/'AutumnPheasant_R3.zip'
with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
    for f in BASE.rglob('*'):
        if f.is_file() and f.suffix in ['.blend','.png','.json']:z.write(f,f.relative_to(WORK))
    for f in previews:z.write(review/(f+'.png'),'Review/'+f+'.png')
    z.write(HERE/'README.md','README.md')
print(p,p.stat().st_size)
