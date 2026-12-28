"""Isolated R10. Leave both the R9 sources and published meshes intact."""
import sys,json,os,shutil,hashlib,_winapi
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OLDER=HERE.parent/'BlackoutR9'
sys.path.insert(0,str(OLDER))
import batch
from batch import read,write,sha
OLD=batch.BATCH
BATCH=batch.DATA/'DungeonFacility/BlackoutR10'
SRC=batch.DATA/'SourceAssets/DungeonFacility/BlackoutR10'
HOST=BATCH/'Host'
MAP=batch.MAP
GAME=batch.GAME+'/R10'
FLOW=batch.FLOW
def redirect():
    batch.BATCH=BATCH;batch.SRC=SRC;batch.HOST=HOST;batch.GAME=GAME
    batch.HERE=HERE
def stage():
    if (BATCH/'baseline.json').exists():return
    HOST.mkdir(exist_ok=True,parents=True)
    SRC.mkdir(exist_ok=True,parents=True)
    shutil.copy2(ROOT/'FPSGAME.uproject',HOST/'FPSGAME.uproject')
    shutil.copytree(ROOT/'Config',HOST/'Config',dirs_exist_ok=True)
    shutil.copytree(ROOT/'Saved/FacilityR10/Runtime/Binaries',HOST/'Binaries',dirs_exist_ok=True)
    for f in ['Plugins','Shaders']:
        if not (HOST/f).exists():_winapi.CreateJunction(str(ROOT/f),str(HOST/f))
    for name,skip in [('Content',{'Dungeons','__ExternalActors__','__ExternalObjects__','GameMaps'}),('Content/Dungeons',{'FacilityBlackoutR9'}),('Content/Dungeons/FacilityBlackoutR9',{'R10'})]:
        (HOST/name).mkdir(parents=True,exist_ok=True)
        for p in (ROOT/name).iterdir():
            q=HOST/name/p.name
            if q.exists() or p.name in skip:continue
            if p.is_dir():_winapi.CreateJunction(str(p),str(q))
            else:shutil.copy2(p,q)
    files=[ROOT/'Content'/(MAP+'.umap'),FLOW/'Config/catalog.json',FLOW/'extend_catalog.py']
    for d in ['__ExternalActors__','__ExternalObjects__']:
        files.extend(p for p in (ROOT/'Content'/d/MAP).rglob('*') if p.is_file())
    baseline={}
    for p in files:
        rel=p.relative_to(ROOT)
        dest=HOST/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(p,dest);baseline[rel.as_posix()]=sha(dest)
    write(BATCH/'baseline.json',baseline)
    shutil.copy2(ROOT/'Saved/FacilityR10/LayoutA/snapshot.json',BATCH/'live.json')
    shutil.copy2(OLD/'kit.json',BATCH/'kit-before.json')
if __name__=='__main__':stage()
