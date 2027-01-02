"""Reassemble the sculpted NPC head and texture outputs from an explicit clean input set.
Run from this installed copy with a project-relative, empty output directory and the deployed role.json.
"""
import hashlib,json,gzip,os,subprocess,sys,shutil,datetime
from pathlib import Path
def sha(f):
 with f.open("rb") as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def digest(p):
 if p.suffix==".gz":
  with gzip.open(p,'rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
 return sha(p)
def runone(root,recipe,out):
 master=json.loads(recipe.read_bytes())
 out.mkdir(parents=True,exist_ok=False)
 trace={}
 for name,fingerprint in master["inputs"].items():
  src=root/name;dst=out/name
  assert src.resolve()==src and dst.resolve().is_relative_to(out) and sha(src)==fingerprint
  dst.parent.mkdir(parents=True,exist_ok=True)
  if src.name in ['head.fbx','head.obj']:raise RuntimeError(name)
  if name.endswith('refine_head.py'):
   # Avoid personal review imagery, leaving the shipped production geometry and textures unchanged.
   s=src.read_text(encoding='utf8')
   assert s.count("    projection(OUT,'eye_landmarks_after')")==1
   dst.write_text(s.replace("    projection(OUT,'eye_landmarks_after')","    # no projection during production re-export"),encoding='utf8')
   trace[name]=dict(input=sha(src),staged=sha(dst),change='omit review-only projection')
  else:
   shutil.copyfile(src,dst)
   assert sha(dst)==fingerprint
 for name in master['outputPaths']:(out/name).parent.mkdir(parents=True,exist_ok=True)
 if master['id']=='NP-SMITH-R01':(out/'SourceAssets/VillageBlacksmithNPC20261118/HeadHair/Textures').mkdir(parents=True,exist_ok=True)
 env={**os.environ,'TEMP':str(out),'TMP':str(out),'TMPDIR':str(out),'NUMBA_CACHE_DIR':str(out/'jit'),'PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
 harness=out/'head_runner.py'
 harness.write_text('''import os,sys,runpy,json
from pathlib import Path
root=Path.cwd().resolve()
tool=Path(sys.base_prefix).resolve()
alls=set()
def audit(name,args):
 if name!="open" or not isinstance(args[0],(str,bytes)):return
 p=Path(os.fsdecode(args[0])).absolute()
 if p.is_relative_to(root):
  alls.add(p.relative_to(root).as_posix())
  return
 if p.is_relative_to(tool) or p.name.lower() in {"nul","null"}:return
 if p.drive.upper() in {"D:","E:","F:","Y:"} or "192.168." in str(p):raise PermissionError(str(p))
sys.addaudithook(audit)
target=(root/sys.argv[1]).resolve()
sys.path.insert(0,str(target.parent))
runpy.run_path(str(target),run_name="__main__")
(root/sys.argv[2]).write_text(json.dumps(sorted(alls)),encoding="utf8")
''',encoding='utf8')
 activities=[]
 for i,tool in enumerate(master["steps"]):
  t='reads_'+str(i)+'.json'
  subprocess.run([sys.executable,'-I','-B','-X','utf8',harness,tool,t],check=True,cwd=out,env=env)
  reads=json.loads((out/t).read_bytes())
  assert not any(n.endswith(('head.obj','head.fbx')) for n in reads)
  activities.append(dict(step=tool,localOpens=reads))
 results={}
 for n in master['outputPaths']:
  generated,formal=out/n,root/n
  expected,actual=digest(formal),digest(generated)
  r=dict(reference=expected,reassembled=actual,encoding='decompressed JSON SHA-256' if generated.suffix=='.gz' else 'file SHA-256')
  if generated.suffix=='.gz':
   d=json.loads(gzip.decompress(generated.read_bytes()))
   r.update(vertices=len(d['p']),triangles=len(d['tri']),payload=list(d))
  results[n]=r
  print(n,r,flush=True)
 d=dict(id=master['id'],date=datetime.datetime.now().isoformat(timespec='seconds'),recipe=recipe.relative_to(root).as_posix(),recipeSHA256=sha(recipe),emptyRoot=out.as_posix(),headInputs=master['inputs'],actions=activities,recipeChanges=trace,comparison=results,passed=all(v['reference']==v['reassembled'] for v in results.values()))
 (out/'proof.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
 if not d['passed']:raise RuntimeError("Re-export mismatch. Keep both versions.")
if __name__=='__main__':
 root=Path(__file__).resolve().parents[5]
 runone(root,(root/sys.argv[1]).resolve(),(root/sys.argv[2]).resolve())
