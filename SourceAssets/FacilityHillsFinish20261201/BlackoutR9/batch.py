"""Facility production. Only the isolated host owns writable map packages."""
from pathlib import Path
import hashlib, json, os, shutil, _winapi
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
REV='BlackoutR9'
DATA=(ROOT/'Content').resolve().parent/'ArtProduction'
BATCH=DATA/'DungeonFacility'/REV
SRC=DATA/'SourceAssets/DungeonFacility'/REV
HOST=BATCH/'Host'
FLOW=ROOT/'SourceAssets/DungeonFacilityFlow20261007'
GAME='/Game/Dungeons/FacilityBlackoutR9'
MAP='GameMaps/L_Dungeon_Randomized'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
def here(u):
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() not in (HOST.resolve(),(BATCH/"AuthorHost").resolve()):
        raise RuntimeError('Isolated facility host required')
def stage():
    import sys
    HOST.mkdir(parents=True,exist_ok=True)
    SRC.mkdir(parents=True,exist_ok=True)
    if (BATCH/'baseline.json').exists():raise RuntimeError('Staging already exists')
    before={}
    def copy(p):
        rel=p.relative_to(ROOT)
        q=HOST/rel
        q.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(p,q)
        before[rel.as_posix()]=sha(q)
    copy(ROOT/'FPSGAME.uproject')
    shutil.copytree(ROOT/'Config',HOST/'Config',dirs_exist_ok=True)
    for x in ['Binaries','Shaders','Plugins']:
        if not (HOST/x).exists():_winapi.CreateJunction(str(ROOT/x),str(HOST/x))
    for folder,skip in [('Content',{'GameMaps','__ExternalActors__','__ExternalObjects__','Dungeons'}),('Content/Dungeons',{'FacilityBlackoutR9'})]:
        (HOST/folder).mkdir(exist_ok=True)
        for p in (ROOT/folder).iterdir():
            q=HOST/folder/p.name
            if p.name in skip or q.exists():continue
            if p.is_dir():_winapi.CreateJunction(str(p),str(q))
            else:copy(p)
    copy(ROOT/'Content'/(MAP+'.umap'))
    for d in ['__ExternalActors__','__ExternalObjects__']:
        for p in (ROOT/'Content'/d/MAP).rglob('*'):
            if p.is_file():copy(p)
    write(BATCH/'baseline.json',before)
if __name__=='__main__':stage()
