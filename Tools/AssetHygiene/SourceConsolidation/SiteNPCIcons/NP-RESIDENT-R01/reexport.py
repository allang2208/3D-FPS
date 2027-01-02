"""NPC source re-exporter. Pass a role.json and a nonexisting staging directory. Never addresses the live UE project for writes."""
import json,shutil,sys,os,subprocess,hashlib,datetime,gzip
from pathlib import Path
from PIL import Image
def sha(p):
 with p.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def rebuild(role_path,output):
 home=Path(__file__).resolve().parents[5]
 old=json.loads(role_path.read_bytes());role=old['id'].split('-')[1]
 output=output.resolve();output.mkdir(exist_ok=False,parents=True)
 for name,info in old['inputs'].items():
  f=home/info['source'];t=output/name
  assert f.resolve()==f and t.resolve().is_relative_to(output)
  t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,t)
  assert sha(f)==sha(t)==info['sha256']
 if role=='BAKER':
  mapping={}
  for name in old['inputs']:
   if not name.endswith('_ORM.png'):continue
   p=output/name
   with Image.open(p) as raw:
    rough=output/(p.stem[:-4]+'_R.png');raw.getchannel('G').save(rough)
    metal=raw.getchannel('B');lo,hi=metal.getextrema()
    m={'rough':str(rough),'metal':lo/255}
    if lo!=hi:
     mp=output/(p.stem[:-4]+'_M.png');metal.save(mp);m['metal']=str(mp)
    mapping[p.name]=m
  (output/'channels.json').write_text(json.dumps(mapping))
 blender=Path(os.environ.get('BLENDER_EXE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
 cmd=[str(blender),'--background','--factory-startup','--disable-autoexec','--threads','4','--python-exit-code','13','--python',str(output/'export_parts.py'),'--',str(output),role]
 env={**os.environ,'TEMP':str(output),'TMP':str(output),'BLENDER_USER_CONFIG':str(output/'config'),'BLENDER_USER_SCRIPTS':str(output/'scripts'),'BLENDER_USER_DATAFILES':str(output/'data'),'OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
 with (output/'build.log').open('wb')as log:
  ret=subprocess.run(cmd,cwd=output,env=env,stdout=log,stderr=subprocess.STDOUT)
 if ret.returncode!=0:
  print((output/'build.log').read_text(errors='replace')[-1300:]);ret.check_returncode()
 record=json.loads((output/'export.json').read_bytes())
 summary={'id':old['id'],'date':datetime.datetime.now().isoformat(timespec='seconds'),'recipe':role_path.relative_to(home).as_posix(),'recipeSHA256':sha(role_path),'tools':[sha(blender),sha(Path(__file__))],'stagedInputs':old['inputs'],'command':cmd,'output':record}
 if role=='CHEF':
  with (home/old['reference']).open('rb')as raw:
   with gzip.GzipFile(fileobj=raw) as stream:summary['officialPayload']=hashlib.file_digest(stream,'sha256').hexdigest()
 (output/'proof.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
 print(role,'ok',str(record.keys()),flush=True)
if __name__=='__main__':rebuild(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
