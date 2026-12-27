from pathlib import Path
import shutil,json,hashlib,_winapi
r=Path(__file__).resolve().parent
project=r.parents[1]
base=(project/'Content').resolve().parent/'ArtProduction'/'Apartment'/r.name
host=base/'Host'
scene='Content/GameMaps/L_CyberpunkApartment.umap'
dirs=['ApartmentR'+str(j) for j in range(22,30)]
def sha(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def write(f,d): f.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf8')
def read(f):return json.loads(f.read_text(encoding='utf8'))
def guard(u):
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=host.resolve():
        raise RuntimeError('Only work in the isolated Apartment host')
old=r.parent/'ApartmentR29_20261227'
reviews=base.parents[2]/'ArtReviews/Apartment'/r.name
prior=reviews.parent/old.name/'pass08'
if __name__=='__main__':
    (project/'Work'/r.name).mkdir(parents=True,exist_ok=True)
    reviews.mkdir(parents=True,exist_ok=True)
    base.mkdir(exist_ok=True,parents=True)
    host.mkdir(exist_ok=True)
    if (base/'baseline.json').exists():raise RuntimeError('Host already initialized')
    if not (project/'Content/Props/ApartmentR29').is_dir():raise RuntimeError('Requires installed R28')
    seed=sha(project/scene)
    if seed!='967111b718ab96d52b5189a9e5d1363f1ef76aa38e4eb1c60418c535dc191a2c':raise RuntimeError('Concurrent map change')
    shutil.copy2(project/'FPSGAME.uproject',host/'FPSGAME.uproject')
    shutil.copytree(project/'Config',host/'Config',dirs_exist_ok=True)
    def link(f,t):
        if f.is_dir() and not t.exists():_winapi.CreateJunction(str(f.resolve()),str(t))
    for p in ['Plugins','Shaders','Binaries']:link(project/p,host/p)
    deps=read(base.parent/old.name/'pass08/dependencies.json')['origins']
    for folder,skip in [('Content',{'Props','GameMaps','__ExternalActors__','__ExternalObjects__'}),('Content/Props',set(dirs))]:
        (host/folder).mkdir(exist_ok=True)
        for f in (project/folder).iterdir():
            if f.name in skip:continue
            t=host/folder/f.name
            if f.is_dir():link(f,t)
            elif f.is_file() and ('/Game/'+folder[7:]+'/' if folder!='Content' else '/Game/')+f.stem in deps:shutil.copy2(f,t)
    (host/scene).parent.mkdir(exist_ok=True)
    shutil.copy2(project/scene,host/scene)

    files={}
    for folder in dirs:
        rel=Path('Content/Props')/folder
        shutil.copytree(project/rel,host/rel)
        for f in (host/rel).rglob('*'):
            if f.is_file():files[f.relative_to(host).as_posix()]=sha(f)
    write(base/'baseline.json',{'sha256':seed,'map':scene,'files':files})
    print(base,seed)
