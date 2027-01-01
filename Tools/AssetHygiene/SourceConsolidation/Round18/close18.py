"""Record a signed item only after the manual confirmation receipts exist."""
from proof18 import *
def close(g):
    r=record(g);ev=saved(g)/'Evidence';e=load(r/'eligible.json');memo=load(r/'move.json')
    require(e['pre']==e['post']==sha(r/'Trial.json')==sha(r/'Live.json'),g)
    for key,amount in e['allocations'].items():
        x=load(r/(key+'-released.json'));m=r/(key+'.json')
        require(not Path(x['Path']).exists()and x['Path']==e[key]and x['Proof'].lower()==sha(m)and x['Files']==len(load(m))and x['Allocated']==amount,key)
    require(not any(actual(n).exists()for n in memo['retired']),g)
    for n,h in e['published'].items():require(sha(actual(n))==h,n)
    for n,h in load(r/'pinned.json').items():require(plain(actual(n))and sha(actual(n))==h,n)
    archives=[]
    for prefix in ('','inputs-','master-'):
        receipt(g,prefix);archives.append(load(r/(prefix+'verified.json')))
    require(not ev.exists(),ev);ev.mkdir()
    for p in sorted(files(r)):
        n=p.relative_to(r)
        if p.name.endswith(('verified.json','manifest.json'))and p.parent==r:continue
        savecopy(p,ev/n,sha(p))
    for p in [HERE/'switch18.py',HERE/'proof18.py',HERE/'close18.py',HERE/'Confirm-IsolatedFolder.ps1']:savecopy(p,ev/'Process'/p.name,sha(p))
    guide=f"""# {GUN[g]} · 正式源与历史原件

本批为 {BATCH}。将完整目录转存 NAS，保留三个 ZIP、成对的 manifest 和 verified 清单以及 Evidence。所有归档创建后已关闭并回读。恢复前按对应 verified 核对全包 SHA-256，展开时以 manifest 的相对路径、成员散列和数据流登记为准。__streams__ 中的成员根据 path 和 stream 指向原始文件附加流，不能当作生产输入。

在隔离目录重建镜像。FData 对应 F 盘 FPSGAMEData，其余相对路径对应 D 盘 FPSGAME 工程根。Originals 与 Inputs 是切换前原件和依赖，Master 是当前正式入口及其制作工具和声明输入。要恢复切换后的版本，按 Evidence/change-set.json 排除 retired，patch 使用 Master，以 {rel(edition(g))} 为准。不要覆盖他人的工作、游戏包或新台账。

从工程根运行 python -B Tools/AssetHygiene/SourceConsolidation/Round18/export_current.py {g} Recover_{g}_01。工作目录名须未用。保留原生游戏包，基础网格和动画采样的离线重建不替代材质、碰撞、LOD、通知、多人或画面验收。详见 Round18.md。作者阶段的分项记录见 Evidence/Authors，实际退役以 move、eligible 和各盘 released 回执为准。
"""
    q=saved(g)/'恢复说明.md'
    with q.open('xb')as f:f.write(guide.encode())
    require(q.read_text(encoding='utf8')==guide,q)
    row=dict(group=g,gun=GUN[g],batch=BATCH,archived=str(saved(g)),source=str(edition(g)),count=sum(x['files']for x in archives),
        streams=sum(x['streams']for x in archives),archives=archives,final=now(),details=e,new_inputs=str(fresh(g)),ue_saved=False,NAS='待用户转存',
        archiveF=sum(alloc(p)for p in files(saved(g))))
    dump(r/'completed.json',row);savecopy(r/'completed.json',ev/'completed.json',sha(r/'completed.json'))
    print(row['final'],g,'retired',e['files'],e['prior'],'archive',row['archiveF'])
def publish(g,private):
    r=record(g);ev=saved(g)/'Evidence';item=load(r/'completed.json')
    require(item['group']==g and not(r/'ledger.json').exists(),g)
    meta=load(private/('candidate-'+g+'.json'));candidate=private/'outputs'/('ledger-'+g+'.xlsx')
    require(meta['group']==g and meta['after']==sha(candidate),g)
    def ready():
        guard(LEDGER);require(meta['before']==sha(LEDGER)and not LEDGER.with_name('~$'+LEDGER.name).exists(),'tracker busy or changed')
    ready()
    if receipt(g,'inputs-')['Evidence/ledger-at-entry.xlsx']['sha256']!=meta['before']:
        prev=ev/'ledger-before.xlsx'
        if not prev.exists():savecopy(LEDGER,prev,meta['before'])
        require(sha(prev)==meta['before'],prev)
        with zipfile.ZipFile(prev)as z:require(z.testzip()is None,prev)
    with zipfile.ZipFile(candidate)as z:require(z.testzip()is None,candidate)
    tmp=LEDGER.with_name(LEDGER.stem+'_'+g+'.tmp')
    savecopy(candidate,tmp,meta['after']);ready()
    replace=k.ReplaceFileW;replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];replace.restype=ct.c_int
    if not replace(str(LEDGER),str(tmp),None,0,None,None):raise ct.WinError(ct.get_last_error())
    require(sha(LEDGER)==meta['after'],LEDGER)
    meta.update(published=now(),source=str(LEDGER),receipt=str(r/'completed.json'))
    dump(r/'ledger.json',meta);savecopy(r/'ledger.json',ev/'ledger.json',sha(r/'ledger.json'))
    if all((record(gg)/'ledger.json').exists()for gg in GUN):
        dump(REC/'ledger-final.json',meta);savecopy(LEDGER,ev/LEDGER.name,meta['after'])
    print(g,meta['row'],meta['after'])
if __name__=='__main__':
    if len(sys.argv)==2:close(sys.argv[1])
    else:publish(sys.argv[1],Path(sys.argv[2]))
