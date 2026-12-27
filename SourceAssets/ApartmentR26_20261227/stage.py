from pathlib import Path
import shutil,json,hashlib,_winapi
r=Path(__file__).resolve().parent
project=r.parents[1]
base=(project/'Content').resolve().parent/'ArtProduction'/'Apartment'/r.name
host=base/'Host'
scene='Content/GameMaps/L_CyberpunkApartment.umap'
out='/Game/Props/ApartmentR26'
def sha(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def write(f,d): f.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf8')
def read(f):return json.loads(f.read_text(encoding='utf8'))
def guard(u):
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=host.resolve():
        raise RuntimeError('Only work in the isolated Apartment host')
old=r.parent/'ApartmentR25_20261226'
reviews=base.parents[2]/'ArtReviews/Apartment'/r.name
prior=reviews.parent/old.name/'pass06'
if __name__=='__main__':
    (project/'Work'/r.name).mkdir(parents=True,exist_ok=True)
    reviews.mkdir(parents=True,exist_ok=True)
    base.mkdir(exist_ok=True,parents=True)
    host.mkdir(exist_ok=True)
    if (base/'baseline.json').exists():raise RuntimeError('Host already initialized')
    if not (project/'Content/Props/ApartmentR25').is_dir():raise RuntimeError('Requires installed R25')
    seed=sha(project/scene)
    if seed!='4ae7a163c4e3e40f2d83c926c27f6faf2c4bd1a70880e0103bc04bee0a44cf95':raise RuntimeError('Concurrent map change')
    shutil.copy2(project/'FPSGAME.uproject',host/'FPSGAME.uproject')
    shutil.copytree(project/'Config',host/'Config',dirs_exist_ok=True)
    def link(f,t):
        if f.is_dir() and not t.exists():_winapi.CreateJunction(str(f.resolve()),str(t))
    for p in ['Plugins','Shaders','Binaries']:link(project/p,host/p)
    for folder,skip in [('Content',{'Props','GameMaps','__ExternalActors__','__ExternalObjects__'}),('Content/Props',{'ApartmentR26'})]:
        (host/folder).mkdir(exist_ok=True)
        for f in (project/folder).iterdir():
            if f.name in skip:continue
            t=host/folder/f.name
            if f.is_dir():link(f,t)
            elif f.is_file():shutil.copy2(f,t)
    (host/scene).parent.mkdir(exist_ok=True)
    shutil.copy2(project/scene,host/scene)
    shutil.copy2(project/scene,base/'R25.umap')
    write(base/'baseline.json',{'sha256':seed,'map':scene})
    print(base,seed)
