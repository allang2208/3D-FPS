"""Publish the 191-specific game mesh and icons. Do not change stats, shared parents, or other rifles."""
from pathlib import Path
import json, hashlib, shutil, os, tempfile
t=Path(__file__).resolve().parent;root=t.parents[2]
base=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name/t.name
stage=base/'Stage';before=base/'Before'
before.mkdir(exist_ok=True)
saved=json.loads((base/'saved.json').read_text(encoding='utf8'))
mesh='/Game/Weapons/QBZ191/Skeleton20261218/SM_QBZ191_Skeleton_R2.SM_QBZ191_Skeleton_R2'
if mesh not in saved['packages'] or saved['lods']!=4:raise RuntimeError('Import has not finished')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
files=[]
for obj in saved['packages']:
 if not obj.startswith(('/Game/Weapons/QBZ191/Skeleton20261218/','/Game/ColdSteelData/AttachmentIcons20260913/')):raise RuntimeError(obj)
 rel=Path('Content')/(obj.split('.')[0][6:]+'.uasset')
 files.append(rel)
 if 'AttachmentIcons' in obj:files.append(rel.with_suffix('.png'))
records={}
for file in files:
 src=stage/file;dst=root/file
 if not src.is_file():raise RuntimeError(src)
 if dst.is_file() and sha(dst)!=sha(src):raise RuntimeError('Unexpected existing asset '+str(file))
 records[file.as_posix()]=sha(src)
for file in files:
 dst=root/file
 if not dst.exists():
  dst.parent.mkdir(parents=True,exist_ok=True)
  shutil.copy2(stage/file,dst)
path=root/'Content/ColdSteelData/gunsmith.json'
raw=path.read_bytes()
enc='utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
nl='\r\n' if b'\r\n' in raw else '\n'
s=raw.decode(enc).replace('\r\n','\n')
guns=json.loads(s)
weapon=next(v for v in guns['weapons'] if v['id']=='ue_qbz191')
stocks=weapon['options']['stock']
new=[]
for opt in stocks:
 if opt['id']=='qbz191_obsidian_stock_bare':continue
 if opt['id']=='skeleton':
  opt['mesh']=mesh
  opt['appearance']='石墨色双杆 · 双镂空框架 · 人字纹肩垫'
  opt['description']='上梁覆有细纹托腮面，侧板带有 191 铭印和橙色标记。'
 new.append(opt)
if not any(r['id']=='qbz191_obsidian_stock' for r in new):raise RuntimeError('Missing cheek version')
start=s.index('"id": "ue_qbz191"')
a=s.index('[',s.index('"stock":',s.index('"options":',start)))
orig,count=json.JSONDecoder().raw_decode(s[a:])
if [v['id'] for v in orig]!=[v['id'] for v in stocks]:raise RuntimeError('Ambiguous stock list')
depth=len(s[s.rfind('\n',0,a)+1:a].split('"')[0])
text=s[:a]+json.dumps(new,ensure_ascii=False,indent=2).replace('\n','\n'+' '*depth)+s[a+count:]
json.loads(text)
if not (before/path.name).exists():(before/path.name).write_bytes(raw)
if path.read_bytes()!=raw:raise RuntimeError('Parallel edit')
with tempfile.NamedTemporaryFile('wb',dir=path.parent,delete=False,suffix='.191sk') as f:f.write(text.replace('\n',nl).encode(enc))
os.replace(f.name,path)
(base/'release.json').write_text(json.dumps(dict(weapon='ue_qbz191',slot='stock',option='skeleton',mesh=mesh,
 migrated={'qbz191_obsidian_stock_bare':'qbz191_obsidian_stock'},files=records),indent=2))
print('Registered',len(files),'files')
