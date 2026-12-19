"""Publish only the staged new packages listed by the author's save receipts.
Existing UE packages are never replaced. Install catalog entries after the packages."""
from pathlib import Path
import sys,os,hashlib,shutil,json,subprocess
tool=Path(__file__).resolve().parent;proj=tool.parents[1];job=proj/'Work'/tool.name
host=Path('F:/FPSGAMEData/ArtProduction')/tool.name/'Stage'/'Content'
live=proj/'Content'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def install(src,dst,sha):
    if dst.exists():
        if digest(dst)!=sha:raise FileExistsError(dst)
        return
    dst.parent.mkdir(parents=True,exist_ok=True)
    tmp=dst.with_name(dst.name+'.nightjar-'+str(os.getpid())+'.tmp')
    with src.open('rb') as i,tmp.open('xb') as o:shutil.copyfileobj(i,o,1024*1024)
    # Windows rename is exclusive when the destination already exists.
    tmp.rename(dst)
def publish():
    state=json.loads((job/'ue_import.json').read_text(encoding='utf8'))
    if not state.get('complete'):raise RuntimeError('Incomplete stage')
    files=[]
    for pkg in state['saved']:
        if not (pkg.startswith(('/Game/Weapons/NightjarN9/R5/','/Game/Weapons/DesertEagle/R13/')) or pkg=='/Game/ColdSteelData/Icons/ue_nightjar_n9'):raise ValueError(pkg)
        relative=Path(pkg.removeprefix('/Game/'))
        for ext in ['.uasset','.ubulk','.uexp','.uptnl']:
            rel=relative.with_suffix(ext)
            src=host/rel;dst=live/rel
            if ext!='.uasset' and not src.exists():continue
            sha=digest(src)
            if dst.exists() and digest(dst)!=sha:raise FileExistsError(dst)
            files.append(dict(package=pkg,path=rel.as_posix(),sha256=sha,bytes=src.stat().st_size))
    for row in files:
        install(host/row['path'],live/row['path'],row['sha256'])
    (job/'published.json').write_text(json.dumps(dict(source=str(host),content=str(live.resolve()),packages=len(state['saved']),files=files),indent=2))
    print('Published',len(state['saved']),len(files),'files',flush=True)
    if not (job/'catalog.json').exists():subprocess.run([sys.executable,'-B','-X','utf8',str(tool/'catalog.py')],check=True)
def archive():
    art=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
    n9=art/'NightjarN9_20261217/Game_R1';de=art/'DesertEagleArt20261216/Game_R13'
    for folder,version in [(n9,'NIGHTJAR N9 R5 / Game R1'),(de,'DE-50X R13 / inspect')]:
        files=[]
        def add(src,rel):
            sha=digest(src)
            dest=folder/rel
            if dest.exists() and digest(dest)!=sha:
                rel=str(Path('Revision_2')/rel)
            install(src,folder/rel,sha)
            files.append(dict(path=str(rel),sha256=sha,bytes=src.stat().st_size))
        for f in sorted((job/'Export').rglob('*')):
            if f.is_file() and ((folder==de)==('DE13' in f.relative_to(job).parts)):add(f,f.relative_to(job))
        for f in sorted(tool.iterdir()):
            if f.is_file() and f.suffix in ('.py','.ps1','.md'):add(f,'Recipe/'+f.name)
        for name in ['ue_import.json','catalog.json','published.json','build_receipt.json','Native/link.json','dual.json','first_build.json','shared_build.json','editor-shared.log','editor-build-20261217-224933.log']:
            f=job/name
            if f.exists():add(f,name)
        for f in sorted((job/'BeforeCatalog').rglob('*')):
            if f.is_file():add(f,f.relative_to(job))
        manifest=json.dumps(dict(version=version,files=files),indent=2)
        (folder/'Files.json').write_text(manifest,encoding='utf8')
        print('Archived',folder,len(files))
if __name__=='__main__':
    if '--publish' in sys.argv:publish()
    if '--archive' in sys.argv:archive()
