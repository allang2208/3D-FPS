"""Build editable geometry and channel layers from the signed donor recipes. No UE involved."""
import os,sys,json,hashlib,shutil,subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
R=HERE.parents[4]
A=Path('F:/FPSGAMEData')
E=R/'SourceAssets/ProductionMasters_20261228/FaunaEditions/Donors'
def need(v,x):
 if not v:raise ValueError(str(x))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def source(n):
 folder,tail=n.split('/',1)
 need(folder in ('Project','FData')and '..'not in Path(tail).parts and not Path(tail).drive,n)
 p=(R if folder=='Project'else A)/tail
 need(p.resolve()==p and p.is_file(),p);return p
def stage(index,output):
 reg=json.loads(index.read_bytes())
 need(reg['id']==index.stem and index.resolve()==index and output.resolve()==output and output.is_relative_to(R/'Work') and not output.exists(),output)
 root=output/reg['id'];root.mkdir(parents=True)
 def put(src,dst,digest):
  need(sha(src)==digest and not dst.exists() and dst.is_relative_to(root) and dst.resolve()==dst,dst)
  dst.parent.mkdir(exist_ok=True,parents=True)
  with src.open('rb')as a,dst.open('xb')as b:shutil.copyfileobj(a,b,1048576)
  need(sha(dst)==digest and dst.stat().st_nlink==1,dst)
 for n,h in reg['tools'].items():put(source(n),root/Path(n).name,h)
 for digest,row in reg['objects'].items():
  n=row['owner']
  put(source(n),root/'Inputs'/n,digest)
 put(index,root/'index.json',sha(index))
 env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','TEMP':str(root),'TMP':str(root)}
 def run(label,cmd):
  with (root/(label+'.log')).open('xb') as stream:
   proc=subprocess.run(cmd,cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
  need(proc.returncode==0,(root/(label+'.log')).read_text('utf8',errors='replace')[-1400:])
 run('surfaces',[sys.executable,'-B','-I','-X','utf8',str(root/'assemble.py')])
 if any(z['owner'].endswith('.blend') for z in reg['objects'].values()):
  profile=root/'Private';profile.mkdir()
  env.update({k:str(profile) for k in ('APPDATA','TEMP','TMP','HOME','USERPROFILE','BLENDER_USER_RESOURCES','BLENDER_USER_EXTENSIONS')})
  run('geometry',[os.getenv('BLENDER_EXE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','40','-P',str(root/'geometry.py')])
  if reg['id']=='MO-DONOR-STYLE-R01':run('fbx',[sys.executable,'-B','-I','-X','utf8',str(root/'fbx_compare.py')])
 for digest,row in reg['objects'].items():
  need(sha(source(row['owner']))==digest,row['owner'])
 result={n.stem:json.loads(n.read_bytes())for n in [root/'layers.json',root/'geometry.json',root/'fbx.json']if n.exists()}
 (root/'result.json').write_text(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=1),encoding='utf8',newline='\n')
 print('Built',reg['id'],sha(root/'result.json'),flush=True)
 return root
if __name__=='__main__':
 need(len(sys.argv)==3,'checkout.py NEW_ABSOLUTE_WORK_FOLDER MO-DONOR-...-R01')
 stage(E/(sys.argv[2]+'.json'),Path(sys.argv[1]))
