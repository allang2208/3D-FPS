"""Reconcile individual manual receipts and separate local retirement from pending NAS copies."""
from proof17 import *
def done(g):
    r=record(g);e=load(r/'eligible.json')
    require(not any(vault(g,d).exists()for d in ('D','F'))and not(WORK/g).exists(),g)
    for kind,amt in e['allocations'].items():
        x=load(r/(kind+'-released.json'))
        require(x['Proof'].lower()==sha(r/(kind+'.json'))and x['Path']==e[kind]and x['Allocated']==amt and x['Files']==len(load(r/(kind+'.json'))),kind)
    for n,h in {**e['published'],**load(r/'protected.json')}.items():require(plain(Path(n))and sha(Path(n))==h,n)
    require(e['pre']==e['post']==signature(g,True)==signature(g,False)and not any(actual(n).exists()for n in legacy(g)),g)
    archives=[]
    for prefix in ('','inputs-','master-'):
        receipt(g,prefix);archives.append(load(r/(prefix+'verified.json')))
    evidence=saved(g)/'Evidence';evidence.mkdir()
    for p in sorted(r.glob('*.json*')):
        if p.name.endswith(('verified.json','manifest.json')):continue
        savecopy(p,evidence/p.name,sha(p))
    for log in WORK.glob(g.lower()+'_*.log'):
        if log.is_file():savecopy(log,evidence/log.name,sha(log))
    guide=f"""# {g} 整枪源恢复

本批次 {BATCH}。转存 NAS 时请保留 Originals.zip、Inputs.zip、Master.zip、全部清单、回执和 Evidence 目录。
逐包检查 verified.json 的归档散列，再按对应 manifest.json 回读核对成员。附加数据流按原始清单的 path 与 stream 字段匹配，不能用作主生产输入。

历史恢复只在隔离目录进行。Originals 和 Inputs 保存切换前原件及复用输入。Evidence/change-set.json 的 old 是退役清单，patch 是变更项。move.json 标明原地替换的旧件和隔离位置，实际清退以 DiskD 和 DiskF 的回执为准。不要覆盖其他武器、共享工具、游戏资产或已继续更新的台账。

当前制作由 Master 内的 {rel(edition(g))} 定义。FData 对应 F 盘 FPSGAMEData，其余制作输入按正式工程根定位。恢复 Master 后从工程根使用 Python 3.11、Pillow、NumPy 及 Blender 5.1，运行 python -B Tools/AssetHygiene/SourceConsolidation/Round17/export_current.py {g} Restore_{g}_01，名称须空闲。
输出在 Work 指定子目录。独立重建不读取归档、旧件、历史 Work 或 UE 资产。资产引用、材质槽和原位包路径保留在索引，离线重建不重写 UE 包，不作为运行时验收。重导前核对项目版本和队列规则。
"""
    q=saved(g)/'恢复说明.md'
    with q.open('xb')as f:f.write(guide.encode())
    require(q.read_bytes()==guide.encode(),q)
    meta=load(edition(g));x=meta['release']
    entry=dict(group=g,batch=BATCH,archived=str(saved(g)),source=str(edition(g)),count=sum(x['files']for x in archives),streams=sum(x['streams']for x in archives),
        archives=archives,final=now(),details=e,new_inputs=str(fresh(g)),ue_saved=False,NAS='待用户转存',archiveF=sum(alloc(p)for p in files(saved(g))),
        models=len(x['rigs']),clips=len(x['animations']),waves=len(x['waves']),icons=len(x['icons']),assets=len(x['bindings']),authoring=list(meta['authoring']['masters']))
    dump(r/'completed.json',entry)
    print(now(),g,entry['count'],e['files'],e['prior'],entry['archiveF'],entry['models'],entry['clips'],entry['waves'])
def finish():
    records={};netD=netF=0
    for g in GUN:
        r=record(g);row=load(r/'completed.json');e=row['details']
        require(row['group']==g and not any(vault(g,d).exists()for d in ('D','F'))and not(WORK/g).exists()and not any(actual(n).exists()for n in legacy(g)),g)
        for n,h in e['published'].items():require(sha(Path(n))==h,n)
        require(e['pre']==e['post'],g);records[g]=row
        netD+=e['allocations'].get('DiskD',0)-e['newD']
        netF+=e['allocations'].get('DiskF',0)-e['newF']
    require(load(REC/'ledger-final.json')['after']==sha(LEDGER),'ledger')
    netD-=sum(alloc(p)for p in files(HERE))+alloc(T/'Round17.md')+sum(alloc(p)for p in files(WORK))
    pending=sum(alloc(p)for g in records for p in files(saved(g)))
    receipts=sum(alloc(p)for p in files(REC))
    data=dict(batch=BATCH,items=records,archiveF=pending,netD=netD,netF_before_receipts_and_archives=netF,ledger=sha(LEDGER),date=now(),
        basis='NTFS allocations. Excludes shared tracker and production index edits, unrelated changes and temporary staging.')
    size=0
    for _ in range(6):
        data.update(evidenceF=receipts+size,netF=netF-pending-receipts-size,netDF=netD+netF-pending-receipts-size)
        b=jsontext(data).encode()
        if ((len(b)+4095)//4096)*4096==size:break
        size=((len(b)+4095)//4096)*4096
    with (REC/'completed.json').open('xb')as a:a.write(b)
    require(alloc(REC/'completed.json')==size,size)
    print(now(),netD,netF,pending,data['netDF'],sum(v['details']['prior']for v in records.values()))
if __name__=='__main__':
    if sys.argv[1]=='finish':finish()
    else:done(sys.argv[1])
