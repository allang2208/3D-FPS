"""The current HRX-8M mount and the separately referenced AKM grip datum are different products."""
from build17 import *
HRX=W/'ResonanceGrip_20261220/Model_R2'
GRIP=D/'AKMResonanceGrip20260913'
POLISH=GRIP/'DetailPolish'
def specs(g):
    sources={'HRX':HRX/'HRX8M_Fitted.blend'}
    refs={'HRX':HRX/'FBX_Fitted'/g/('SM_HRX8M_'+g+'_LOD0.fbx')}
    if g=='AKM':
        sources['ReferenceGrip']=POLISH/'AKM_ResonanceGrip_Polished_Editable.blend'
        refs['ReferenceGrip']=POLISH/'SM_AKM_angled.fbx'
    spec=dict(gun=g,masters={},files={},refs={})
    for name,p in sources.items():
        rp=rel(p);sc=parse(Scene(p));require(not sc['libraries'],p)
        v=spec['masters'][name]=dict(source=rp,sha=sha(p),links={})
        spec['files'][rp]=dict(source=rp,sha=v['sha'])
        for _,_,s in sc['external']:
            target=(p.parent/s[2:]).resolve(strict=True)if s.startswith('//')else Path(s)
            require(plain(target),target)
            key=rel(target);v['links'][s]=key;spec['files'][key]=dict(source=key,sha=sha(target))
        spec['refs'][rel(refs[name])]=sha(refs[name])
    return spec
def verify_fits(g,label):
    r=record(g);b=WORK/g/label
    live=label=='FitsLive';spec=load(edition(g))['fittings']if live else specs(g)
    if not b.exists():assemble(g,b,live,spec)
    doc=load(b/'source.json');require(doc==dict(**spec,inputs=doc['inputs']),g)
    require(not load(b/'reads.json')['denied']and sha(b/'author17.py')==sha(HERE/'author17.py'),g)
    for n,h in doc['inputs'].items():require(sha(b/n)==h,n)
    z={'masters':load(b/'report.json'),'comparisons':{}}
    for n,h in spec['refs'].items():
        ref=actual(n);require(sha(ref)==h,n)
        diff=mesh_compare(ref,b/'Output'/ref.name);print(n,str(diff)[:300])
        require(not diff,diff);z['comparisons'][n]=diff
    if live:require(load(r/'FitsDraft.json')==z,g)
    dump(r/(label+'.json'),z);dump(r/(label+'-files.json'),sign(b))
def update_docs():
    g='AKM'
    for d in (GRIP,POLISH):
        p=d/'README.md';q=plan(g)/rel(p)
        require(sha(p)==baseline(g)[rel(p)]['sha256'],p)
        q.parent.mkdir(exist_ok=True,parents=True)
        with q.open('x',encoding='utf8')as f:
            f.write("""# AKM 共振握把制作入口

当前游戏的 HRX-8M 使用 `ResonanceGrip_20261220/Model_R2/HRX8M_Fitted.blend` 的 AKM 装配分支。这里的 GripErgonomic 网格保留给跨枪型参照和原包重导，不能覆盖 HRX-8M。

共用参照只编辑 `AKMResonanceGrip20260913/DetailPolish/AKM_ResonanceGrip_Polished_Editable.blend`。保留四张 AKM 安装座原图。金属材质沿用 M_AKM_Soviet_MountSteel，嵌片使用 Grip_Default_001。来源许可沿用原 AKM、M4 及配件资产记录，二进制原件留在本机。

从工程根执行 `python -B Tools/AssetHygiene/SourceConsolidation/Round17/export_current.py AKM AKM_Fit_Edit`。工作名须未使用。Fittings/Output 下两份 FBX 对应独立用途。DetailPolish/SM_AKM_angled.fbx 继续供原网格重导。根目录 import_asset.py 是 DetailPolish/import_asset.py 的共用导入实现，禁止直接运行。发布遵守统一 UE 队列。历史版本与许可原文按 RifleCloseout-20261231-2105 批次查找。
""")
if __name__=='__main__':
    if sys.argv[1]=='docs':update_docs()
    else:verify_fits(*sys.argv[1:3])
