"""A762 support and charge relations, shared textures and references. No UE reimport."""
from dual762 import *
INDEX=ED/'A762EmptyReloadCollection_20261231.json'
REF=PART/'Refinement04/README.md'
def stage():
    g='A762';m=baseline(g);r=record(g);old=load(r/'legacy.json')
    for p in (INDEX,REF):require(sha(p)==m[rel(p)]['sha256'],p)
    obj=load(INDEX)
    obj['held']={k:v for k,v in obj['held'].items()if rel(D/k)not in old}
    obj['companions']=[k for k in obj['companions']if rel(D/k)not in old]
    require(len(obj['held'])==len(obj['companions'])==90 and len(obj['primary'])==10 and len(obj['sources'])==14,g)
    obj['active_edition']=BATCH
    obj['reference']=str((PART/'Refinement04/A762_StockJoint_Editable.blend').relative_to(D).as_posix())
    target=plan(g)/rel(INDEX);target.parent.mkdir(parents=True,exist_ok=True);dump(target,obj)
    dest=plan(g)/rel(REF);dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('x',encoding='utf8')as f:
        f.write("""# A762 枪托接头与安装基准

此处只维护第四阶段的独立装配基准 A762_StockJoint_Editable.blend。保留给 Accessories05/read_authoring.py、扩容弹匣和历史接触校准使用。AKM 与 A762 各 11 条原始动作保存在同一套文件中，两枪当前第一人称动作按各自 MW19 入口制作。

现役的三个枪身、V2 弹匣和动作以工程内 SourceAssets/ProductionMasters_20261228/RifleEditions/A762.json 为入口。使用 Tools/AssetHygiene/SourceConsolidation/Round17/export_current.py A762 A762_Edit_01 生成空目录中的工作副本，RigReference 提供第四阶段的可编辑基准与本地化骨架。

前三代专属生成器、对照片和中间数据在 RifleCloseout-20261231-2105 内恢复。旧 FBX 保留重导关联。Refinement03 的贴图和材质仍由 SVD、PSO-1、LMG201 等共用。历史导入器不能用来覆盖现在的游戏包。
""")
def accessories():
    g='A762';d=load(record(g)/'connections.json');legacy=load(R11/'accessories.json');result={}
    paths={n:v for n,v in d['assets'].items()if n.startswith(('device/','rear/'))}
    require(len(paths)==18 and len(set(paths.values()))>=10,paths)
    active={package(v)for v in d['assets'].values()}
    for key,v in legacy.items():
        p=Path(v['old']);q=Path(v['package'])
        require(q not in active and sha(q)==v['asset_sha'] and sha(p)==v['old_sha'] and sha(Path(v['source']))==v['source_sha'],key)
        unresolved=[s for _,_,s in parse(Scene(p))['external']if not ((p.parent/s[2:])if s.startswith('//')else Path(s)).is_file()]
        require(sorted(unresolved)==sorted(item['broken']for item in v['missing'].values()),(key,unresolved))
        result[key]=dict(package=public(q),source=rel(p),unchanged=sha(p),missing=unresolved)
    require(sum(len(v['missing'])for v in result.values())==4,'EX-01')
    for q in active:
        if q not in {package(v)for v in paths.values()}:continue
        data=q.read_bytes().replace(b'\0',b'')
        for v in result.values():require(v['package'].encode()not in data and Path(v['source']).name.encode()not in data,q)
    protected=load(INDEX)
    p02={n:sha(D/n)for n in protected['sources']if 'working'in n.lower()or 'draft'in n.lower()}
    require(len(p02)==4 and all(h==protected['sources'][n]['sha256']for n,h in p02.items()),p02)
    return dict(exception=result,bindings=paths,retained_reload=p02)
if __name__=='__main__':
    if sys.argv[1]=='stage':stage()
    else:print(accessories()['retained_reload'].keys())
