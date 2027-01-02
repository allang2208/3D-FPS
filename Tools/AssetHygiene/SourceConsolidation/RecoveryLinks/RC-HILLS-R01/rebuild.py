"""Compile the inspection route and real actor bindings from current uncooked exports."""
import json,hashlib,struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'ArcanaRetirement/Monster'))
from formats import package_names,u32,string,fname
from forest_entry import active,HEADER
def digest(raw):return hashlib.sha256(raw).hexdigest()
def build(project,receipt):
    package=active(project)
    archive=json.loads(receipt.read_bytes())
    retired=archive['files'][0]['package']
    if archive['status']!='archived' or retired==package:raise ValueError('Invalid retired route')
    cpp=(project/'Source/FPSGAME/Monsters/WildlifeSubsystem.cpp').read_text('utf-8-sig')
    if not all(term in cpp for term in (retired,'ForestVillageMap::Is(World) || IsWildlifeMap(World)','TEXT("grizzly_bear") ? SupportsGrizzlies(World) : IsWildlifeMap(World)')):
        raise ValueError('Reconcile wildlife policy before using inventory')
    raw=(project/'Content'/(package[6:]+'.umap')).read_bytes()
    names,q=package_names(raw)
    _,c=string(raw,q+16)
    ec,eo,ic,io=struct.unpack_from('<4i',raw,c+8)
    if eo-io!=40*ic or u32(raw,c+28)-eo!=112*ec:raise ValueError('Unsupported export table')
    imports={-j-1:fname(raw,io+j*40+20,names) for j in range(ic)}
    exports={j+1:(u32(raw,eo+j*112),fname(raw,eo+j*112+16,names),u32(raw,eo+j*112+12)) for j in range(ec)}
    selected={}
    for i,(kind,name,outer) in exports.items():
        cls=imports.get(kind) or exports.get(kind,(0,'None'))[1]
        if cls in ('World','Level','TemperateHillsWorld','WorldSettings') or any(k in cls for k in ('WeatherManager','DayNightManager','PCGVolume')):
            selected[str(i)]=dict(name=name,kind=cls,outer=outer)
    if not any(v['kind']=='World' and v['name']==Path(package).name for v in selected.values()):raise ValueError('Map identity')
    return dict(package=package,retired=retired,routeFrom=HEADER,species=['grizzly_bear'],savedSha=digest(raw),imports=ic,exports=ec,bindings=selected,
                dependencies=sorted(set(s for s in imports.values() if s.startswith('/Game/'))),wildlifeSource=digest(cpp.encode()),archive=archive['batch'])
if __name__=='__main__':print(json.dumps(build(*map(Path,sys.argv[1:3])),ensure_ascii=False,indent=2))
