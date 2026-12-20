"""One scoped publication for the approved S12K exterior. Leave historical material packages intact."""
from pathlib import Path
import json,hashlib,datetime,os,shutil,sys
T=Path(__file__).resolve().parent;P=T.parents[2];dst=P/'Content'
O=P/'Work'/T.parent.name/T.name
B=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/T.parent.name/T.name
stage=B/'Native/Content';before=B/'Before'
sk=Path('Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.uasset')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def now():return datetime.datetime.now().astimezone().isoformat()
def write(p,d):
 temp=p.with_suffix('.json.tmp')
 temp.write_text(json.dumps(d,indent=2,ensure_ascii=False),'utf8');os.replace(temp,p)
def copy_one(src,out,from_hash,to_hash):
 out.parent.mkdir(parents=True,exist_ok=True)
 if not out.resolve().is_relative_to(dst.resolve()):raise RuntimeError('Invalid destination '+str(out))
 if out.exists() and sha(out)==to_hash:return
 tmp=out.with_suffix('.stage-photo09')
 with src.open('rb')as a,tmp.open('xb')as b:shutil.copyfileobj(a,b)
 if sha(tmp)!=to_hash or (sha(out)if out.exists()else None)!=from_hash:raise RuntimeError('File changed during transfer '+str(out))
 os.replace(tmp,out)
def finish():
 inputs=read(B/'baseline.json')
 interim=read(B/'RibPass/published.json')['packages'][sk.as_posix()]['after']
 for f in ('model','materials'):
  log=(O/(f+'.log')).read_text('utf8',errors='replace')
  if 'LogInit: Display: Success - 0 error(s)' not in log or 'shaderplatform="PCD3D_SM6"' not in log:raise RuntimeError('Incomplete UE build '+f)
  if any('Failed to compile Material' in s and 'Saiga12K' in s for s in log.splitlines()):raise RuntimeError('Material build incomplete '+f)
  shutil.copy2(O/(f+'.log'),B/(f+'.log'))
 for name in ['surface_saved.json','materials.json','mesh_saved.json','mesh_binding.json','readonly.json']:shutil.copy2(O/name,B/name)
 mi=read(B/'materials.json')
 saved=read(B/'mesh_saved.json')
 if not any(str(name).split('.')[0]=='/Game/'+sk.with_suffix('').as_posix()for name in saved):raise RuntimeError('Mesh authoring incomplete')
 deps=[Path('Weapons/Saiga12K/Finish11/M_S12K_Finish11.uasset')]
 if len(mi)!=14:raise RuntimeError('Incomplete finish set')
 if len(read(B/'mesh_binding.json')['morph_targets'])!=21:raise RuntimeError('Arm shape set incomplete')
 for k,row in mi.items():
  pk='Weapons/Saiga12K/Finish11/MI_Saiga12K_'+k
  if not k.isalnum() or row['path']!='/Game/'+pk:raise RuntimeError(k)
  deps.append(Path(pk+'.uasset'))
 todo=deps+[sk]
 report=dict(revision='Finish11',base='Finish10',created=now(),before=str(before),after=str(stage),ue_build='FPSGAMEEditor / PCD3D_SM6',runtime_tested=False,packages={})
 for k,prev in inputs.items():
  if k==sk.as_posix():continue
  if sha(dst/k)!=prev:raise RuntimeError('Finish10 shared material changed '+k)
 for p in todo:
  src=stage/p;out=dst/p
  if not src.resolve().is_relative_to(stage.resolve()):raise RuntimeError(p)
  digest=sha(src);prev=inputs.get(p.as_posix())
  if (sha(out)if out.exists() else None)not in (prev,digest,interim if p==sk else digest):raise RuntimeError('Concurrent work '+str(p))
  if prev and sha(before/p)!=prev:raise RuntimeError('Finish10 backup mismatch')
  report['packages'][p.as_posix()]=dict(before=prev,after=digest,bytes=src.stat().st_size)
 write(B/'publish-plan.json',report)
 for p in todo:
  row=report['packages'][p.as_posix()]
  copy_one(stage/p,dst/p,interim if p==sk and dst.joinpath(p).exists() and sha(dst/p)==interim else row['before'],row['after'])
  if sha(dst/p)!=row['after']:raise RuntimeError('Incomplete copy '+str(p))
 report['published']=now();write(B/'published.json',report)
 print('S12K_FINISH11',len(todo),'saved packages in',dst,'Finish10 kept in',before)
def restore():
 rec=read(B/'published.json')['packages'][sk.as_posix()]
 if sha(before/sk)!=rec['before']:raise RuntimeError('Original receiver not found')
 copy_one(before/sk,dst/sk,rec['after'],rec['before'])
 write(B/'restored-finish10.json',dict(restored=now(),model=str(dst/sk),sha256=sha(dst/sk)))
 print('Finish10 mesh restored. Separate Finish11 materials kept for reuse.')
if __name__=='__main__':
 if sys.argv[1:]==['--restore-finish10']:restore()
 elif not sys.argv[1:]:finish()
 else:raise RuntimeError('Unknown action')
