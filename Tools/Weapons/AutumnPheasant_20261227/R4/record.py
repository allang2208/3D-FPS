"""Record what was packed and assemble the two editable scenes and preview files."""
from paths import *
from PIL import Image
import json,hashlib,zipfile
images=['Hero','Chase','Portrait','Pewter','Side','Reverse','Stock','Fore','Opening','UV','Blender_Workspace','Blender_PBR','Blender_Relief']
def record():
    parts=json.loads((MASTER/'GeometryAndBinding.json').read_text(encoding='utf8'))
    if not parts['opened'].endswith('R4\\Master\\AutumnPheasant.blend'):raise ValueError('check the source master')
    if any(x['boundary'] or x['flipped'] or x['flat'] or x['zero_uv'] or not x['weighted'] for x in parts['objects'].values()):raise ValueError('Geometry or skin issues')
    if len(parts['textures'])!=13 or not all(x['packed'] for x in parts['textures'].values()):raise ValueError('Missing shader source')
    receipt={}
    for tag in ['Walnut','Bluing','Chase']:
        for kind in ['BaseColor','AO','Coat','Curvature','Height16','MaterialID','Metallic','NormalDX','NormalGL','ORM','Roughness']:
            p=MASTER/'Textures'/tag/f'AP_{tag}_{kind}_4K.png'
            with Image.open(p) as im:
                if im.size!=(4096,4096) or (kind=='Height16' and '16' not in im.mode):raise ValueError(p)
                receipt[p.name]=dict(size=im.size,mode=im.mode,range=im.getextrema(),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    (MASTER/'Maps.json').write_text(json.dumps(receipt,indent=2))
    print('maps',len(receipt))
    render={}
    for name in images:
        with Image.open(REVIEW/(name+'.png')) as im:
            im.verify();render[name]=im.size
    (MASTER/'Images.json').write_text(json.dumps(render,indent=2))
    outputs=[f for f in MASTER.rglob('*') if f.suffix in ('.blend','.json','.png') and f.is_file()]
    outputs+=[REVIEW/(name+'.png') for name in images]
    bundle=WORK/'AutumnPheasant_R4.zip'
    with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_STORED) as z:
        for item in outputs:z.write(item,item.relative_to(WORK))
        z.write(HERE/'README.md','README.md')
    outputs.append(bundle)
    print('ZIP',bundle.stat().st_size)
    manifest=[dict(path=f.relative_to(WORK).as_posix(),sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in outputs]
    (WORK/'release.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':record()
