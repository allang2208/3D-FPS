"""Offline recreation from each registered editable studio, with no access to UE, archives or old scenes."""
from pathlib import Path
import sys,os,json,hashlib,subprocess,shutil
HERE=Path(__file__).resolve().parent
R=HERE.parents[4]
M=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons'/HERE.name
def need(v,k):
    if not v:raise ValueError(k)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_bytes())
def save(p,data):
    with p.open('x',encoding='utf-8')as f:json.dump(data,f,ensure_ascii=False,indent=1)
def stage(src,out,h):
    need(src.resolve()==src and sha(src)==h and not out.exists() and out.resolve()==out,src)
    out.parent.mkdir(exist_ok=True,parents=True)
    with src.open('rb')as a,out.open('xb')as b:shutil.copyfileobj(a,b,1<<20)
    need(sha(out)==h,out)
def build(inputs,folder,mode='build'):
    need(folder.is_relative_to(R/'Work') and folder.resolve()==folder and not folder.exists(),folder)
    folder.mkdir(parents=True)
    st=HERE/'studio.py'
    stage(st,folder/'studio.py',sha(st))
    spec={}
    for key,v in inputs.items():
        name='Inputs/'+key+'.blend'
        stage(Path(v['path']),folder/name,v['sha256'])
        spec[key]={'file':name,'state':v['state'],'sha256':v['sha256']}
    save(folder/'request.json',spec)
    profile=folder/'Private';profile.mkdir()
    env={**os.environ,**{k:str(profile)for k in ('APPDATA','LOCALAPPDATA','HOME','USERPROFILE','TEMP','TMP','BLENDER_USER_RESOURCES','BLENDER_USER_EXTENSIONS')},'PYTHONDONTWRITEBYTECODE':'1'}
    cmd=[os.environ.get('FPSGAME_BLENDER','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','5','--python-exit-code','43','-P',str(folder/'studio.py'),'--',mode,str(folder)]
    with (folder/'production.log').open('xb')as f:
        p=subprocess.run(cmd,cwd=folder,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    need(p.returncode==0,(folder/'production.log').read_text(encoding='utf-8',errors='replace')[-900:])
    print(mode,len(spec),folder,flush=True)
def checkout(target):
    reg=load(M/'studios.json')
    need(sha(HERE/'studio.py')==reg['builder'],HERE)
    build({k:{**v,'path':R/v['source']} for k,v in reg['studios'].items()},target)
if __name__=='__main__':checkout(Path(sys.argv[1]).absolute())
