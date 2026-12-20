"""Publish only the named V7 packages. Prior versions must still match the private input snapshot."""
from pathlib import Path
import os,shutil,hashlib,json,datetime
z=Path(__file__).resolve().parent;P=z.parents[2];O=P/'Work'/z.parent.name/z.name
B=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/z.parent.name/z.name
stage=B/'Native/Content';dst=P/'Content'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
base=read(O/'input.json');seq=read(O/'final_saved.json');catalog=read(O/'changes.json');mesh=read(O/'mesh_saved.json')
if read(O/'build_receipt.json')['exit']!=0:raise RuntimeError('Editor target missing')
todo=[]
for pkg in mesh:
 if not pkg.startswith(('/Game/Weapons/Saiga12K/Photo07/','/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.','/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_saiga12k.')):raise RuntimeError(pkg)
 todo.append(pkg.split('.')[0])
for f,bank in catalog.items():
 for c in bank['clips']:
  k=c['path']
  if not k.startswith('/Game/Weapons/Saiga12K/AKM_R2/'+f+'/A_S12K_'):raise RuntimeError(k)
  if seq[k]['source']!=c['sha256'] or seq[k]['keys']!=c['keys']:raise RuntimeError('Wrong authoring source '+k)
  todo.append(k)
if len(set(todo))!=len(todo) or len(mesh)!=11:raise RuntimeError('Unexpected package list')
receipt={'name':'S12K Photo07','editor':read(O/'build_receipt.json'),'packages':{},'before':str(B/'Before'),'runtime_tested':False}
d=receipt['packages']
for p,oldhash in base.items():
 if sha(dst/p)!=oldhash and (not (stage/p).exists() or sha(dst/p)!=sha(stage/p)):raise RuntimeError('Concurrent edit '+p)
for key in sorted(todo,key=lambda p:0 if '/Photo07/M_' in p else 1 if '/Photo07/' in p else 3 if '/SK_' in p else 2):
 rel=key[6:]+'.uasset';target=dst/rel;x=stage/rel
 if '..' in rel or not x.resolve().is_relative_to(stage.resolve()) or not target.resolve().is_relative_to(dst.resolve()):raise RuntimeError(rel)
 digest=sha(x);current=sha(target)if target.exists()else None
 if current not in (base.get(rel),digest):raise RuntimeError('Different live asset '+key)
 if base.get(rel) and sha(B/'Before'/rel)!=base[rel]:raise RuntimeError('Recovery mismatch '+key)
 d[rel]=dict(before=base.get(rel),after=digest,bytes=x.stat().st_size)
undo=[]
try:
 for rel,row in d.items():
  path=dst/rel;path.parent.mkdir(exist_ok=True,parents=True)
  if path.exists() and sha(path)==row['after']:continue
  tmp=path.with_suffix('.v7stage')
  if tmp.exists():raise RuntimeError('Pending copy '+rel)
  shutil.copy2(stage/rel,tmp)
  if sha(tmp)!=row['after'] or (sha(path)if path.exists()else None)!=row['before']:raise RuntimeError('Conflict '+rel)
  os.replace(tmp,path);undo.append(rel)
 for p,val in d.items():
  if sha(dst/p)!=val['after']:raise RuntimeError('Copy failed '+p)
except Exception:
 for rel in undo[::-1]:
  path=dst/rel
  if sha(path)!=d[rel]['after']:continue
  if d[rel]['before']:shutil.copy2(B/'Before'/rel,path)
  else:
   out=B/'Rollback'/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.move(path,out)
 raise
receipt['time']=datetime.datetime.now().astimezone().isoformat()
receipt['size']=sum(v['bytes']for v in d.values())
receipt['animations']=len(seq)
(B/'published.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=1),'utf8')
print('Photo07',len(d),receipt['size'],len(seq),'animation assets written')
