"""Explicit authoring-family retirement scopes. Reports only. No Content package or other gun scope may enter."""
from sources17 import *
LANCE=W/'AKMIronSturgeon'
AEGIS=W/'AKMBlackFalcon'
LANCE_IDX=F/LIB/'Editions/AKMFireLanceCollection_20261231.json'
ARM_REF=D/'AKMGripReturn20260911/Baked/prism/A_AKM_prism_drum_reload.blend'
def prior_names(g):
    with (OLDREVIEW/'snapshot-files.csv').open(encoding='utf-8-sig')as f:
        rows=[r for r in csv.DictReader(f)if r['工作项'].startswith(ROOTS[g])]
    require(len(rows)==(121 if g=='AKM'else 12),g)
    return rows
def candidates(g,m):
    take={}
    def file(p,why):
        require(not p.is_relative_to(UE) and (p.is_relative_to(D) or p.is_relative_to(P)),p)
        require(rel(p)in m and Path(m[rel(p)]['path'])==p and not m[rel(p)]['stream'],p)
        require(p.is_file() and not p.name.endswith(('.lock','.pyc')),p)
        if p not in take:take[p]=why
    def folder(p,why):
        for f in walk(p):file(f,why)
    for row in prior_names(g):
        p=Path(row['路径'])
        require(m[rel(p)]['sha256']==row['SHA256'],p)
        file(p,'历史回退与对照')
    if g=='AKM':
        # Earlier Iron Sturgeon shells. Keep source textures named by UE, R18 stock,
        # R23 separate stock kit and R24 approved art direction.
        for n in ('R6_Model01','R7_Model02','R8_HexRelief_Final','R9_MuzzleArmor','R10_UniformBody','R11_RaisedSightTrim','R13_SeamFinish','R14_LongExterior','R15_InlineMounts','R16_LayeredReturn','R17_ReferenceFinishInline'):
            for p in walk(LANCE/n):
                if 'Textures'not in p.parts:file(p,'火长矛历史外壳')
        # Both later optics import from PSO1 Ocular R3. The R20 seat stays as editable reference.
        for p in (LANCE/'R19_RailFit').iterdir():
            if p.name in ('NativeSightCheck','OpticChecks'):continue
            folder(p,'旧机瞄及镜座试制') if p.is_dir()else file(p,'旧机瞄及镜座试制')
        # The active direct-fit builder and Aegis still need the R6 datum. R1/R2 FBXs
        # and surface maps are named by the game's legacy import records.
        for n in ('R1','R2','R3','R4','R5'):
            for p in walk(AEGIS/n):
                if any(s in p.parts for s in ('Surface','Reference','Sights')):continue
                if n in ('R1','R2')and p.suffix=='.fbx':continue
                if n=='R2'and p.name in ('T_BF_Coat_R2_NormalGL.png','T_BF_Coat_R2_ORM.png'):continue
                file(p,'魔晶护盾旧外壳与评审')
        # Retire entire superseded author recipes together, but preserve the R23
        # stock generator's helpers and the SD-01 material generator in R6.
        for i in (6,7,8,9,10,11,13,14,15,16,17,18,19,20):
            for p in walk(D/'AKM'/('IronSturgeonR'+str(i))):
                # The export and swatch helpers now belong to R23.
                require(not p.is_relative_to(D/'AKM/IronSturgeonR23_SeamPolish'),p)
                file(p,'旧外壳逐版生成与对照脚本')
        for i in range(1,6):folder(D/'AKM'/('BlackFalconR'+str(i)),'黑隼逐版生成与对照脚本')
        for k0 in ('Geometry','Review'):folder(D/'AKM/BlackFalconR6'/k0,'黑隼迭代脚本')
        file(D/'AKMDrumFreeDrop20260920/Scripts/compose_palm_grip_review.py','随改前审片归档的拼图工具')
        idx=load(LANCE_IDX)
        for p in list(take):
            if not p.is_relative_to(LANCE)or p.suffix!='.blend':continue
            name=p.relative_to(F).as_posix()
            require(name not in idx['primary'],name)
            if name in idx['sources']:file(F/idx['sources'][name]['recipe'],'退役专属配方')
        for p in [*primary(g).values(),ARM_REF,ARM_REF.with_suffix('.fbx'),W/'AKMBlackFalcon/R6/Body/SM_AKM_BlackFalcon_Exterior.fbx',D/'AKM/BlackFalconR6/UEImport/import_r6_and_shield_ue.py',LANCE/'R18_SeamContinuity/FactoryStock/SM_AKM_RedRidge_FactoryWoodStock.fbx']:
            require(p not in take and rel(p)in m,p)
        from fittings17 import GRIP,POLISH
        for n in ('AKM_ResonanceGrip_Editable.blend','AKM_ResonanceGrip_Export.blend','authoring.json','before-manifest.json','import_receipt.json','refine.py','SM_AKM_angled.fbx'):
            file(GRIP/n,'早期共振握把及旧导出')
        for n in ('refine.py','AKM_ResonanceGrip_Polished_Export.blend'):
            file(POLISH/n,'已用分件母版接替的合并中间件与失效脚本')
    elif g=='A762':
        part=D/'A762Meshy20260920'
        view=load(P/'A762V2_20261209/stage2_import_receipt.json')
        ready=load(record(g)/'PartsTrial.json')
        for k1 in ('Front','Rear'):
            key='SM_A762_'+k1+'Sight_V2.bin'
            require(ready[key]['sha256']==sha(P/'A762V2_20261209/Exports'/key)and ready[key]['triangles']==view[k1.lower()+'_sight']['tris'],key)
        file(P/'A762V2_20261209/Source/A762_V2_Sights_Calibrated.blend','早于正式 V2 整枪定稿的机瞄校准试版')
        reviews=load(record(g)/'DualTrial-scenes.json')
        require(len(reviews)==4 and all(s==load(record(g)/'DualTrial.json')for s in reviews.values()),'shared curves changed')
        for j in (1,2,3):
            p=part/('Refinement%02d'%j)
            for f in walk(p):
                # The original FBX files, finish textures and user references are shared.
                if f.parent==p and f.suffix in ('.py','.blend','.json','.npy','.txt','.md'):file(f,'已被第四阶段取代的机匣制作与评审')
        for fname in ('prepare_import.py','read_stock_source.py','rebuild_stock.py'):
            file(part/'Refinement04'/fname,'第四阶段依赖旧阶段的历史生成器')
        for fname in ('A762_AssemblyBefore.blend','A762_AssemblyAfter.blend'):
            file(D/'A762ReceiverGrip20261001'/fname,'R08机匣改前改后对照输出')
        for p in [part/'Refinement03/Textures/T_A762_RebuiltFinish.png',part/'Refinement04/A762_StockJoint_Editable.blend',D/'A762ReceiverGrip20261001/Input/frames.json',*primary(g).values()]:
            require(p not in take and rel(p)in m,p)
    return take
def scan(g,take,m):
    refs=[];danger=[]
    for n,r in m.items():
        p=Path(r['path'])
        if not p.is_relative_to(UE)or p.suffix!='.uasset':continue
        raw=p.read_bytes().replace(b'\0',b'')
        for orig in set(re.findall(rb'RelativeFilename"\s*:\s*"([^"]{1,450})"',raw)):
            text=orig.decode('utf8',errors='replace').replace('\\','/')
            if text.startswith('..'):
                q=(ROOT/'Content'/p.relative_to(UE)).parent/text
                q=Path(os.path.abspath(q))
            else:q=Path(text)
            if q in take:danger.append((p,q))
            if not any(k in n for k in ('/AKM','/A762','/RifleSuppressedAudio')):continue
            refs.append([n,text,('import' if q.is_file()else 'prior installation')])
    require(not danger,('UE source',danger[:12]))
    require(not set(take)&donor_files(),'donor collision')
    for p in take:
        guard(p)
        require(sha(p)==m[rel(p)]['sha256'],p)
    return refs
def review(g,save=False):
    m=baseline(g);take=candidates(g,m)
    print('planning',len(take),collections.Counter(p.suffix for p in take),flush=True)
    refs=scan(g,take,m)
    doc={rel(p):dict(group=v,sha=m[rel(p)]['sha256'],allocated=m[rel(p)]['allocated']) for p,v in sorted(take.items())}
    print('types',collections.Counter(take.values()),len(refs))
    for v in sorted(set(take.values())):print(v,round(sum(alloc(p)for p in take if take[p]==v)/1048576,2))
    if save:
        if (record(g)/'legacy.json').exists():
            require(sorted(load(record(g)/'import-data.json'))==sorted(refs),g)
            require(load(record(g)/'legacy.json').items()<=doc.items(),g)
            dump(record(g)/'reviewed.json',doc)
        else:
            dump(record(g)/'legacy.json',doc);dump(record(g)/'import-data.json',refs)
if __name__=='__main__':review(sys.argv[1],'record'in sys.argv)
