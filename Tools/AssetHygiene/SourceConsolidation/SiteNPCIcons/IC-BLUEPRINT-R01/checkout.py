"""Regenerate the registered folios and book portrait entirely offline without changing UE packages."""
import sys,json,hashlib,subprocess,os,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
R=HERE.parents[4]
M=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons'/HERE.name
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(x,y):
    if not x:raise ValueError(str(y))
def checkout(dest,registry,run='all'):
    need(dest.is_relative_to(R/'Work') and dest.resolve()==dest and not dest.exists(),dest)
    cfg=json.loads(registry.read_bytes())
    dest.mkdir(parents=True)
    for name,row in cfg['dependencies'].items():
        prefix,local=row['path'].split('/',1)
        base={'Project':R,'FData':Path('F:/FPSGAMEData')}[prefix]
        p=base/local;t=dest/name
        need(p.is_relative_to(base) and t.is_relative_to(dest) and t.resolve()==t and p.resolve()==p and sha(p)==row['sha256'],row)
        t.parent.mkdir(exist_ok=True,parents=True)
        with p.open('rb')as a,t.open('xb')as b:shutil.copyfileobj(a,b,1<<20)
        need(sha(t)==row['sha256'],row)
    spec=cfg['print']
    if run=='grids':spec['groups']={k:v for k,v in spec['groups'].items()if k.endswith('Icons')}
    (dest/'plan.json').write_text(json.dumps(spec,ensure_ascii=False),encoding='utf8')
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','TEMP':str(dest),'TMP':str(dest)}
    def invoke(job,cmd):
        p=dest/(job+'.log')
        with p.open('xb')as f:
            c=subprocess.run(cmd,cwd=dest,env=env,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,stdout=f,stderr=subprocess.STDOUT)
        need(c.returncode==0,p.read_text(encoding='utf-8',errors='replace')[-1050:])
    invoke('pages',[sys.executable,'-B','-X','utf8',str(dest/'print_pages.py')])
    print('Printed',len(spec['groups']),flush=True)
    env.update({k:str(dest) for k in ('APPDATA','LOCALAPPDATA','HOME','USERPROFILE','BLENDER_USER_RESOURCES','BLENDER_USER_EXTENSIONS')})
    invoke('book',[os.environ.get('FPSGAME_BLENDER','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','3','--python-exit-code','80','-P',str(dest/'icon.py'),'--',str(dest/'Book')])
    print('Produced',sha(dest/'Book/Icons/equipment_blueprint_book.png'),flush=True)
if __name__=='__main__':checkout(Path(sys.argv[1]).absolute(),M/'pages.json')
