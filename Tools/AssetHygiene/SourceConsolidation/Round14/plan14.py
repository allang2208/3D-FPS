"""Prepare a reviewable patch only. All writes are under this batch's private Work."""
from inputs14 import *
PLAN=HOME/'Plan'
CURRENT=V4/'production.json'
def rel(p):return p.relative_to(ROOT).as_posix()
def prior():
    index={}
    for prefix in ('','inputs-'):
        doc=OUT/(prefix+'manifest.json')
        check=load(OUT/(prefix+'verified.json'))
        require(check['manifestSHA256']==sha(doc)and check['batch']==BATCH,prefix)
        for r in load(doc).values():
            if r['stream']:continue
            p=Path(r['path'])
            if p in index:require(index[p]==r,p)
            index[p]=r
    return index
def plan():
    saved=prior()
    require(not PLAN.exists(),PLAN)
    def edit(p,data):
        q=PLAN/rel(p)
        require((p in saved and sha(p)==saved[p]['sha256'])or(p not in saved and not p.exists()),p)
        q.parent.mkdir(parents=True,exist_ok=True)
        with q.open('xb')as f:f.write(data.encode('utf8')if isinstance(data,str)else data)
    def replace(p,*pairs):
        s=p.read_text(encoding='utf8')
        for a,b in pairs:
            require(a in s,(p,a));s=s.replace(a,b)
        edit(p,s)
    def serialize(obj):return json.dumps(obj,ensure_ascii=False,indent=1)+'\n'
    oldfiles=set(scoped())
    doc=load(INDEX)
    retire={D/p for p in oldfiles}|{(D/p).with_suffix('.fbx')for p in oldfiles}
    recipes={doc['sources'][p]['recipe']for p in oldfiles}
    for file in INDEX.parent.glob('*.json'):
        y=load(file)
        for key,rec in y.get('sources',{}).items():
            if file==INDEX and key in oldfiles:continue
            require(key not in oldfiles and rec.get('recipe')not in recipes and not set(rec.get('dependencies',[]))&oldfiles,(file,key))
    keep={'fit_input.json','import_animations.py','read_sources.py','README.md'}
    for p in files(SRC):
        if p.is_relative_to(V4)or p.relative_to(SRC).as_posix()in keep:continue
        require(p in retire or p.suffix in ('.jpg','.txt','.json','.py','.md'),p)
        retire.add(p)
    retire.update(D/p for p in recipes)
    require(len(oldfiles)==len(recipes)==90 and all(p in saved and not saved[p]['stream']for p in retire),'original set')
    dump(HOME/'historical.json',{rel(p):saved[p]for p in sorted(retire)})
    doc['sources']={k:v for k,v in doc['sources'].items()if k not in oldfiles}
    doc['groups']={'IndexClearanceV4':doc['groups']['IndexClearanceV4']}
    require(len(doc['sources'])==30 and set(doc['sources'])==set(doc['groups']['IndexClearanceV4']),'groups')
    doc.update(revision=BATCH,group_notes='V4, 30 editable sources. Use production.json to regenerate the index correction, thumb pass and A762 support/charge. Prior external scenes retired.')
    edit(INDEX,serialize(doc))
    for f in ('extra_magazines.json','selected_grasp.json'):
        edit(V4/'Inputs'/f,(SRC/'FingerContactV3'/f).read_bytes())
    solver=(SRC/'build_animations.py').read_text(encoding='utf8')
    edit(V4/'Inputs/native_arm_solver.py',solver[solver.index('def smooth('):solver.index('for job in sources:')])
    replace(SUPPORT/'author_support.py',("RifleMagazineGrip20260922/build_animations.py","RifleMagazineGrip20260922/IndexClearanceV4/Inputs/native_arm_solver.py"),
            ("solver=solver[solver.index('def smooth('):solver.index('for job in sources:')]\n",""))
    replace(POTION/'author_left_hand.py',("Path('D:/FPS3D/FPSGAME')","Path(__file__).resolve().parents[2]"),('/FingerContactV3/','/IndexClearanceV4/'))
    replace(POTION/'README.md',('/FingerContactV3/','/IndexClearanceV4/'))
    for f in ('author_index.py','render_index.py'):replace(V4/f,("BASE/'FingerContactV3","O/'Inputs"))
    edit(V4/'build_index_animations.py',(HERE/'build_index_animations.py').read_bytes())
    edit(SRC/'README.md',"""# AKM 与 A762 握弹匣动作

正式制作入口为 IndexClearanceV4/production.json。30 份可编辑母版各自内置食指修正前的动作层。独立导出用 Tools/AssetHygiene/SourceConsolidation/Round14/export_current.py，必须写到新的 Work 子目录。保留 28 条 120 Hz 与两条 240 Hz 采样。

Inputs 保存食指拟合所需的起始手型、扩容弹匣表面及 A762 左臂解算函数。根目录的 fit_input.json 还供 SVD、A762 使用。read_sources.py 与 import_animations.py 是共用模板。V4 后接 AKMA762GripTwist20260925 的拇指修正，A762 空仓另有左手支撑及右手拉机柄两步。药水只取 AKM 标准弹匣基础换弹第 0 帧。现用 MW19 动作库不在此处重导入。

旧版路径只保留在历史回执。回退批次为 FPSGAME_Retirement-20261231_1733/RifleGrip，按 Round14.md 还原。不要在正式目录解压旧版。
""")
    mapping={}
    def add(p,to=None,expected=None):
        name=(rel(p)if p.is_relative_to(ROOT)else 'Content/'+p.relative_to(UE).as_posix()) if to is None else to
        origin=rel(p)if p.is_relative_to(ROOT)else 'Content/'+p.relative_to(UE).as_posix()
        physical=PLAN/origin
        h=sha(physical)if physical.exists()else saved[p]['sha256']
        require(p not in retire and (expected is None or h==expected),(p,expected,h))
        r=dict(source=origin,hash=h)
        require(mapping.setdefault(name,r)==r,name)
    def scene(p,index):
        n=p.relative_to(D).as_posix()
        r=index['sources'][n]
        add(p,expected=r['sha256'])
        recipe=D/r['recipe']
        require(sha(recipe)==r['recipe_sha256'],recipe)
        for _,im,_,_ in json.loads(zlib.decompress(recipe.read_bytes()))['images']:add(D/im)
        for dep in r['dependencies']:
            linked=index['shared'][dep];add(D/linked['source'],'SourceAssets/'+dep,linked['sha256'])
    jobs={}
    for key,r in sorted(load(V4/'authoring.json').items()):
        p=Path(r['blend'])
        scene(p,doc)
        jobs[key]=dict(scene=rel(p),frames=r['frames'],fps=r['fps'],rate=r['rate'],asset=r['asset'])
    second=load(INDEX.parent/'A762EmptyReloadCollection_20261231.json')
    for p in (SUPPORT/'Support_Working.blend',CHARGE/'Working.blend'):scene(p,second)
    for folder,items in [
        (V4,'author_index.py author_transitions.py build_index_animations.py selected_grasp.json transitions.json transition_input_poses.json render_index.py Inputs/selected_grasp.json Inputs/extra_magazines.json Inputs/native_arm_solver.py'),
        (SRC,'fit_input.json'),(TWIST,'author_thumb4.py thumb_target4.json thumb_fit.json'),
        (SUPPORT,'author_support.py sources.json support_input.json fitted_support.json source_motion.json'),
        (CHARGE,'author_charge.py sources.json reference_poses.json fitted_contact.json'),
        (POTION,'author_left_hand.py hp_potion_DrinkParts.blend mp_potion_DrinkParts.blend'),
        (SVD,'fit_grasp.py geometry_input.json grasp_fit.json'),(REPAIR,'fit_hand.py grasp_fit.json'),
        (D,'ModularOutfit20260925/BarePalmV7/Editable/AKM_BareArmsV7.blend SVDNaturalGrasp20260923/inputs.json SVDContactWrap20260923/grasp_fit.json MannyGraspDonor20260912/Opening/0.8/aligned_fit.json'),
        (UE,'ColdSteelData/potion_use_motion.json')]:
        for f in items.split():add(folder/f)
    edit(CURRENT,serialize(dict(revision=BATCH,jobs=jobs,files=mapping,workers=2)))
    print(len(retire),collections.Counter(p.suffix for p in retire),len(mapping),len(jobs),flush=True)
if __name__=='__main__':plan()
