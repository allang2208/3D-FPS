from pathlib import Path as P
import os,sys,json,numpy as np,hashlib
root=P.cwd()
seen=set()
def guard(event,a):
 if event in ('os.system','subprocess.Popen','socket.connect'):raise RuntimeError(event)
 if event!='open' or not isinstance(a[0],(str,bytes)):return
 p=P(os.fsdecode(a[0])).absolute()
 if p.is_relative_to(root):seen.add(p.relative_to(root).as_posix())
 elif p.drive.upper() in ['D:','E:','F:','Y:'] or p.drive.startswith(chr(92)):raise RuntimeError(str(p))
sys.addaudithook(guard)
cat=json.loads(P('catalog.json').read_bytes())
accepted=json.loads(P('accepted.json').read_bytes())['files']
plan=json.loads(P('plan.json').read_bytes())
data={}
for key,row in plan.items():
 if row['status'] not in ('GameR1','Approved'):continue
 src=P(key+'.npz')
 assert hashlib.sha256(src.read_bytes()).hexdigest()==row['source_sha']
 group=cat[row['group']]
 if row['status']=='Approved':
  r=accepted[row['package'][6:]+'.uasset']
  assert r['sha256']==row['hash'] and r['label']==key[2:]
 else:
  r=next(c for c in group['clips'] if c['key']==row['clip'])
  assert r['sha256']==row['source_sha'] and r['path']==row['package']
 with np.load(src,allow_pickle=False) as t:
  if 'bone_names' in t:assert t['bone_names'].tolist()==group['bones']
  a=np.concatenate([t[k] for k in ('pos','rot','scl')],axis=2).astype('<f4')
  assert a.shape==(r['keys'],108,10) and t['fps'][0]==60 and np.isfinite(a).all()
  p=P(key+'.raw')
  p.write_bytes(a.tobytes())
  assert np.array_equal(np.frombuffer(p.read_bytes(),dtype='<f4').reshape(a.shape),a)
  data[key]=dict(sha=hashlib.sha256(p.read_bytes()).hexdigest(),frames=len(a),bones=108,channels=10,rate=60,asset=row['package'])
print(len(data),sum(v['frames'] for v in data.values()))
P('baked.json').write_text(json.dumps(data,indent=1))
P('local_files.json').write_text(json.dumps(sorted(seen)))
