from pathlib import Path
import shutil,os,hashlib,json
tool=Path(__file__).resolve().parent;proj=tool.parents[1];job=proj/'Work'/tool.name
art=Path(os.environ.get('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
new=art/'Game_R1'
def movein(src,dest):
    if dest.is_file() and hashlib.sha256(dest.read_bytes()).digest()==hashlib.sha256(src.read_bytes()).digest():return
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(src,dest)
def archive():
    if new.exists() and not (new/'DESource.json').exists():raise FileExistsError(new)
    new.mkdir(exist_ok=True)
    (new/'DESource.json').write_text(json.dumps(dict(recipe=tool.name,origin='R12',UE='/Game/Weapons/DesertEagle/R12',status='production')))
    for f in (job/'Export').rglob('*'):
        if f.is_file():movein(f,new/f.relative_to(job))
    for folder in [art/'V2_2'/'Maps',job.parent/'DE50XHero_R52_20261217/Rig/Maps']:
        for f in folder.glob('*.png'):
            if f.stem.endswith(('BaseColor','NormalDX','ORM')) or f.stem=='T_AW52_NormalGL':movein(f,new/'Export/Maps'/f.name)
    for f in tool.iterdir():
        if f.is_file() and f.suffix in ('.py','.ps1','.md'):movein(f,new/'Recipe'/f.name)
    for f in ['ue_import.json','catalog.json','build_receipt.json']:
        if (job/f).exists():movein(job/f,new/f)
    print('archived',new)
if __name__=='__main__':archive()
