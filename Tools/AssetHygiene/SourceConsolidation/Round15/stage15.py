"""Prepare the reviewed file set entirely in private Work. No edits to source folders."""
from r15 import *
def snapshot(g,stem=''):
    rec=record(g);folder=saved(g);p=stem+'verified.json';n=stem+'manifest.json'
    doc=load(rec/p)
    require(load(folder/p)==doc and doc['batch']==BATCH and doc['streams']==0 and Path(doc['archive']).parent==folder and Path(doc['archive']).stat().st_size==doc['stored'],p)
    require(doc['manifestSHA256']==sha(rec/n)==sha(folder/n),n)
    return load(rec/n)
def jsontext(x):return json.dumps(x,ensure_ascii=False,indent=1)+'\n'
def candidates(g):
    x=load(index(g)) if not (record(g)/'move.json').exists()else None
    require(x is not None,'already switched')
    old=set(targets(g))
    recipes={D/x['sources'][p.relative_to(D).as_posix()]['recipe']for p in old}
    for p in ED.glob('*.json'):
        refs=load(p)
        for key,r in refs.get('sources',{}).items():
            if p==index(g)and D/key in old:continue
            require(D/key not in old and D/r.get('recipe','')not in recipes and not any(D/a in old for a in r.get('dependencies',[])),(p,key))
    exports={f.with_suffix('.fbx')if g=='B-03'else f.parent/'Animations'/('A_M4_QuickCombat_'+f.parent.name+'.fbx')for f in old}
    retired=old|exports|recipes
    if g=='B-07':
        require({p.relative_to(K).as_posix() for p in files(K)if p not in retired}==set('.gitignore README.md arm_support.py author_replica.py authoring.json authoring_input.json fit_reference_motion.py import.json import_replica.py motion_frames.json reference_motion.json'.split()),K)
        retired.update(files(K))
    else:retired.add(A/'Baked/angled/animation_build.json')
    require(len(retired)==(22 if g=='B-03'else 29),g)
    return retired
def prepare(g):
    orig=snapshot(g);retired=candidates(g);st=plan(g)
    require(not st.exists(),st)
    def edit(p,data):
        name=rel(p);q=st/name
        if p.exists():require(sha(p)==orig[name]['sha256'],p)
        else:require(name not in orig,p)
        q.parent.mkdir(exist_ok=True,parents=True)
        with q.open('xb')as f:f.write(data.encode('utf8')if isinstance(data,str)else data)
    def txt(p):return p.read_text(encoding='utf-8-sig')
    def rep(s,a,b):
        require(s.count(a)==1,('token',a,s.count(a)))
        return s.replace(a,b)
    idx=load(index(g))
    drop={p.relative_to(D).as_posix()for p in retired if p.suffix=='.blend'}
    for n in drop:idx['sources'].pop(n)
    idx['groups']={n:[p for p in v if p not in drop]for n,v in idx['groups'].items() if set(v)-drop}
    if g=='B-07':idx['roots'].remove(K.name)
    require(not set(idx['primary'])&drop,'primary')
    idx['source_migration']=dict(id=g,batch=BATCH,entry=profile(g).relative_to(D).as_posix(),previous=idx.get('revision'))
    require(not any(n in jsontext(idx)for n in drop),g)
    edit(index(g),jsontext(idx))
    registered={}
    def add(p,asfile=None,check=None):
        name=rel(p)
        hash0=sha(st/name)if (st/name).is_file()else orig[name]['sha256']
        require(p not in retired and (not check or check==hash0),p)
        key=rel(asfile or p)
        registered[key]=dict(source=name,sha=hash0)
    jobs={}
    for p in sorted(active(g).rglob('*.blend')):
        name=p.relative_to(D).as_posix()
        s=idx['sources'][name];add(p,check=s['sha256'])
        recipe=D/s['recipe'];require(sha(recipe)==s['recipe_sha256'],recipe)
        for _,im,_,_ in json.loads(zlib.decompress(recipe.read_bytes()))['images']:add(D/im)
        for ref in s['dependencies']:
            v=idx['shared'][ref];add(D/v['source'],D/ref,v['sha256'])
        if g=='B-03':
            seed=p.stem;final=seed+'_Polished';ref=p.with_suffix('.fbx')
        else:
            seed='M4_QuickCombatRefineK_'+p.parent.name;final='M4_QuickCombatRefineN_'+p.parent.name
            ref=p.parent/'Animations'/('A_M4_QuickCombat_'+p.parent.name+'.fbx')
        jobs[p.stem]=dict(scene=rel(p),seed=seed,final=final,reference=rel(ref),category=p.parent.name)
    require(len(jobs)==(8 if g=='B-03'else 6),g)
    if g=='B-03':
        # Apply the existing polish recipe directly to an embedded, editable return layer.
        p=A/'preserve_polish.py'
        s=txt(POLISH/'build.py')
        s=rep(s,"O=Path(__file__).parent;B=O.parent/'AKMAttachments20260911';report={}","B=Path(__file__).resolve().parent/'Final'\nO=output/'Final';O.mkdir(parents=True,exist_ok=True);report={}")
        s=rep(s,"for variant in ['base','prism','angled']:","for variant in variants:")
        s=rep(s,"src=B/'AKM_Attachments_Editable.blend' if variant=='base' else B/variant/f'A_AKM_{variant}_{clip}.blend'","src=B/variant/f'A_AKM_{variant}_{clip}.blend'")
        s=rep(s,"bpy.ops.wm.open_mainfile(filepath=str(src));r=bpy.data.objects['SK_M4_Infima'];s=bpy.context.scene","r,s=load_seed(src)")
        s=rep(s,"old=bpy.data.actions['AKM_Native_'+clip.replace('drum_','')] if variant=='base' else bpy.data.actions[f'A_AKM_{variant}_{clip}']","old=r.animation_data.action")
        s=rep(s,"str(B/'preview_visibility.py')","str(B.parents[1]/'AKMAttachments20260911/preview_visibility.py')")
        s=rep(s,"  bpy.ops.wm.save_as_mainfile","  confirm(src,a)\n  bpy.ops.wm.save_as_mainfile")
        s=rep(s,"(O/'build.json')","(O/('build_'+variants[0]+'.json'))")
        edit(p,'"""Run via Round15/export_current.py B-03 in a new checkout. Preserve the approved Final files."""\n'+s)
        # Legacy timing writer may still be needed as an author tool. Redirect its products outside production.
        p=A/'build_return.py';s=txt(p)
        s=rep(s,"variant=sys.argv[sys.argv.index('--')+1]","variant=sys.argv[sys.argv.index('--')+1]\nif variant not in ('angled','prism'):raise ValueError(variant)\nimport tempfile\nout=Path(tempfile.mkdtemp(prefix='AKMReturnTiming_',dir=O.parents[1]/'Work'))\nprint('Independent timing study',out)")
        s=rep(s,'str(O / "Baked")','str(out)')
        edit(p,s)
        edit(A/'README.md',rep(txt(A/'README.md'),next(x for x in txt(A/'README.md').splitlines()if x.startswith(chr(96)+'Baked/')),
            '当前按 Final/production.json 取八份可编辑工程，使用 Tools/AssetHygiene/SourceConsolidation/Round15/export_current.py B-03 重算。直接回握起始轨道已内置，输出只写独立 Work。build_return.py 只用于独立时序研究。Baked/prism 的普通弹鼓母版及配套仍是 P-03，按第九轮登记保留。保留 ArmSupportFinalV2 的手指轨道和后续修正。恢复批次见 Round15.md。'))
        for q in [A/'preserve_polish.py',ATT/'preview_visibility.py',ARM/'build.py',ARM/'probe.json']:add(q)
    else:
        selected={p:v['skin_stations'] for p,v in load(K/'authoring.json')['profiles'].items()}
        require(set(selected)==set(PROFILES),g)
        edit(N/'Inputs/skin_stations.json',jsontext(selected))
        p=N/'author_natural.py';s=txt(p)
        s=rep(s,'Bake a grip-centred right-hand turn and the connected arm from K.','Rebuild from the embedded editable arm action via Round15/export_current.py B-07.')
        s=rep(s,"SOURCE = P.parent / 'M4QuickMeleeRefine20260919K'","SOURCE = P")
        s=rep(s,"sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['Base','Drum','Angled','Vertical','Canted','Prism']","selected_profiles")
        s=rep(s,"source_receipt = json.loads((SOURCE / 'authoring.json').read_text())","stations = json.loads((P/'Inputs/skin_stations.json').read_text(encoding='utf8'))")
        s=rep(s,"source_receipt['profiles'][profile]['skin_stations']","stations[profile]")
        s=rep(s,"    bpy.ops.wm.open_mainfile(filepath=str(source))","    load_seed(source)")
        s=rep(s,'    destination = P / profile','    confirm(source,action)\n    destination = output / profile')
        s=rep(s,"(P / 'authoring.json')","(output / 'authoring.json')")
        edit(p,s)
        p=N/'inspect_contact.py'
        s=rep(txt(p),"P.parent/'M4QuickMeleeRefine20260919K/Base/","P/'Base/")
        s=rep(s,"; bpy.context.scene.frame_set(0)","\nsource=bpy.data.actions['M4_QuickCombatRefineK_Base']\nrig.animation_data.action=source;rig.animation_data.action_slot=source.slots[0]\nbpy.context.scene.frame_set(0)")
        s=rep(s,"(P/'grip_geometry.json')","(globals().get('output',P)/'grip_geometry.json')")
        edit(p,s)
        edit(COMMON/'rifle_arm_support.py',(K/'arm_support.py').read_bytes())
        for q in READERS:
            source=q.read_bytes()
            require(source.count(K.name.encode())==source.count(b'from arm_support import ')==1,q)
            edit(q,source.replace(K.name.encode(),COMMON.name.encode()).replace(b'from arm_support import ',b'from rifle_arm_support import '))
            add(q)
        edit(COMMON/'README.md','# 长枪近战共用手臂解算\n\nrifle_arm_support.py 从原 K 版单独登记，内容保持原件。七个直接读取脚本见 M4QuickMeleeRefine20260919N/production.json。独立模块名防止与其他武器的同名解算文件冲突。恢复批次见 Round15.md。\n')
        edit(N/'README.md','# 现行入口\n\n使用 Tools/AssetHygiene/SourceConsolidation/Round15/export_current.py B-07。六种握法各自读取 N 母版内的初始动作层，配合 Inputs/skin_stations.json，重算右腕和手臂。共用解算函数在 RifleQuickMeleeShared。运行时 recover 修正不变。下方为历史记录。\n\n'+txt(N/'README.md'))
        for q in [N/'author_natural.py',N/'natural_wrist.py',N/'inspect_contact.py',N/'Inputs/skin_stations.json',COMMON/'rifle_arm_support.py']:add(q)
    edit(profile(g),jsontext(dict(id=g,version=BATCH,files=registered,jobs=jobs,readers=[rel(q) for q in READERS]if g=='B-07'else [])))
    dump(record(g)/'plan.json',dict(historical={rel(p):orig[rel(p)]['sha256']for p in sorted(retired)},patch={p.relative_to(st).as_posix():sha(p)for p in files(st)}))
    print(g,len(retired),len(registered),len(jobs))
if __name__=='__main__':prepare(sys.argv[1])
