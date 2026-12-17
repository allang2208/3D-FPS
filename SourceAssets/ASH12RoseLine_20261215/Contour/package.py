"""Collect the Blender games art delivery, keep material paths portable and retain provenance."""
from pathlib import Path
from datetime import datetime
import shutil,hashlib,json,zipfile,sys
from PIL import Image
source=Path(__file__).resolve().parent
root=source.parents[2]
work=root/'Work/ASH12RoseLine_20261215_R3'
P=work/'Release'
base=Path(sys.argv[1])
target=base/'R3'
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def include(p,dst):
 dst.parent.mkdir(parents=True,exist_ok=True)
 if not p.is_file():raise FileNotFoundError(p)
 shutil.copy2(p,dst)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf-8')
for name in ('Side','Tail','Grip'):include(source/'References'/(name+'.png'),P/'References'/(name+'.png'))
for name in ('Review.html','Delivery.md'):include(source/name,P/name)
for p in source.glob('*.py'):
 if p.stem not in ('trace_uv','inspect_edges','tighten'):include(p,P/'Authoring'/p.name)
for n in ('00_Contour','01_Side','R2_Heel','R2_Grip','R3_Heel','R3_Grip','04_HeelArc','05_GripArc','06_End','07_Both','08_ThreeQuarter','10_Other','11_Study','12_Study',
          'Viewport_Studio','Viewport_Grip','Viewport_Tail','Viewport_Wire','UV_Overview'):
 img=work/'Gallery'/(n+'.png')
 with Image.open(img) as im:im.verify()
 include(img,P/'Gallery'/img.name)
reports=['registration.json','projection.json','envelope-error.json','export-uv.json','readback.json','fit-readback.json','lens-contact.json','rest-variant.json']
uv=[]
for d in read(P/'UV/layout.json'):
 key=d['atlas']
 with (work/('uv'+key[0]+'.log')).open() as f:text=f.read().strip()
 if not 'overlap 0' in text or not 'flipped or degenerate 0' in text:raise RuntimeError(text)
 d['audit']=text
 maps={}
 for m in ('BaseColor','NormalGL','NormalDX','Metallic','Roughness','AO','Height16','Emissive','ORM')+(('Transmission',) if key=='C_Medallion' else ()):
  fn=P/'Textures'/key/('T_RL_'+key+'_'+m+'.png')
  with Image.open(fn) as im:
   if im.size!=(4096,4096):raise ValueError(fn)
   if m=='Height16' and not im.mode.startswith('I'):raise ValueError('Not 16bit')
   maps[m]=im.mode;im.verify()
 d['maps']=maps;uv.append(d)
save(work/'export-uv.json',uv)
for name in reports:include(work/name,P/'Records'/name)
models=read(work/'readback.json')
for name,scene in models.items():
 if scene['broken'] or scene['external'] or scene['libraries'] or len(scene['maps'])!=17 or scene['resin_outputs']!=['CYCLES','EEVEE']:raise ValueError('Source issue '+name)
 for ob,row in scene['models'].items():
  if row['nonmanifold'] or row['zero'] or not row['weighted'] or row['uv']<1:raise ValueError((name,ob,row))
fits=read(work/'fit-readback.json')
if len(fits)!=6 or any(r['hits'] or r['pairwise'] for s in fits.values() for r in s.values()):raise ValueError('Fit report')
if any(read(work/'lens-contact.json').values()):raise ValueError('Lens contacts')
for n in ('09  Cell','11  Pillow','16  Resin'):
 if n not in models['ASH12_RoseLine_R3.blend']['models']:raise ValueError(n)
for fn in ('Review.html','Delivery.md'):
 import re
 t=(P/fn).read_text(encoding='utf-8')
 for link in re.findall(r'(?:src|href)="([^"]+)"',t):
  if link.startswith(('Gallery/','References/','ASH12_')) and "'" not in link and not (P/link).is_file():raise ValueError(link)
rows=[]
for p in sorted(P.rglob('*')):
 if p.is_file() and p.suffix!='.blend1' and p.name!='Manifest.json':
  rows.append(dict(path=p.relative_to(P).as_posix(),size=p.stat().st_size,sha256=digest(p)))
manifest=dict(name='ASH-12 / ROSELINE',revision='R3',created=datetime.now().isoformat(),mode='Blender visual asset only',files=rows)
save(P/'Manifest.json',manifest)
target.mkdir(parents=True,exist_ok=False)
files=['Manifest.json']+[r['path'] for r in rows]
for rel in files:include(P/rel,target/rel)
zipfile_path=base/'ASH12_RoseLine_R3.zip'
with zipfile.ZipFile(zipfile_path,'x',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
 for rel in files:z.write(target/rel,'RoseLine/'+rel)
with zipfile.ZipFile(zipfile_path) as z:
 bad=z.testzip()
 if bad:raise ValueError('Damaged member '+bad)
receipt=dict(target=target.as_posix(),archive=zipfile_path.as_posix(),entries=len(files),size=zipfile_path.stat().st_size,sha256=digest(zipfile_path),
             created=manifest['created'],primary_triangles=models['ASH12_RoseLine_R3.blend']['triangles'],sampled_configurations=len(fits),ue=False)
save(source/'release.json',receipt);save(base/'R3_release.json',receipt)
print(json.dumps(receipt))
