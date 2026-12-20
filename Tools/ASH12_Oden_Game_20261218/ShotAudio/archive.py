"""Record the saved packages and only the source hunks owned by the Shots R1 batch."""
from pathlib import Path
import hashlib,json,os,sys,shutil
tool=Path(__file__).resolve().parent
root=tool.parents[2]
w=root/'Work/ASH12_Oden_Game_20261218/ShotAudio'
dest=Path(os.environ.get('FPS_DATA_ROOT','F:/FPSGAMEData'))/'ArtProduction/ASH12_Oden_20261218/Shots_R1'
build=root/'Saved/BuildEditor'/Path(sys.argv[1]).name
def put(src,rel):
    target=dest/rel
    target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():shutil.copy2(src,target)
    elif src.read_bytes()!=target.read_bytes():raise RuntimeError('Existing batch differs '+str(target))
for entry in ['master.json','saved.json','integration.patch','import_shots.log']:
    put(w/entry,entry)
put(build,build.name)
for src in tool.iterdir():
    if src.is_file():put(src,Path('Recipe')/src.name)
files={}
for f in (w/'After').rglob('*'):
    if not f.is_file():continue
    rel=f.relative_to(w/'After')
    before=w/'Before'/rel
    files[rel.as_posix()]={'before':hashlib.sha256(before.read_bytes()).hexdigest() if before.exists() else None,
                           'after':hashlib.sha256(f.read_bytes()).hexdigest()}
    if not before.exists():put(f,rel)
manifest=dict(batch='Shots_R1',previous='Game_R1 + Support_R2',build=build.name,
    packages=json.loads((w/'saved.json').read_text('utf8')),changed=files,gameplay_tested=False,backup='NAS pending')
(w/'batch.json').write_text(json.dumps(manifest,indent=2),'utf8')
put(w/'batch.json','batch.json')
print(dest,len(manifest['packages']))
