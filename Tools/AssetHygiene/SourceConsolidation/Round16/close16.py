"""Reconcile one completed item with read-back evidence and separately account for the F archives."""
from proof16 import *
def done(g):
    r=record(g);e=load(r/'eligible.json')
    require(not vault(g).exists()and not(WORK/g).exists()and not root(g).exists(),g)
    for name,key in [('retired','quarantine'),('scratch-released','scratch')]:
        x=load(r/(name+'.json'))
        require(x['Proof'].lower()==sha(r/(key+'.json')) and x['Path']==e[key]and x['Allocated']==e['prior'if name=='retired'else 'temporary'],name)
    for n,h in {**e['published'],**load(r/'protected.json')}.items():require(sha(Path(n))==h,n)
    require(e['pre']==e['post'],g)
    archives=[]
    for prefix in ('','inputs-','master-'):
        receipt(g,prefix);archives.append(load(r/(prefix+'verified.json')))
    current=load(r/'active-sources.json')
    evidence=saved(g)/'Evidence';evidence.mkdir()
    for n in ('change-set.json','move.json','Trial.json','Released.json','Trial-reads.json','Released-reads.json','DraftLayer.json','LiveLayer.json','active-sources.json','eligible.json','quarantine.json','retired.json','scratch-released.json'):
        savecopy(r/n,evidence/n,sha(r/n))
    if g=='C-07':
        for name in ('DraftLayer-profiles.json','LiveLayer-profiles.json','verify_draft.log','verify_live.log'):
            savecopy(WORK/name,evidence/name,sha(WORK/name))
    guide=f"""# {g} 生产源恢复

本批次 {BATCH} 已在 F 盘回读。请按整目录转存 NAS，保留 Originals.zip、Inputs.zip、Master.zip、全部清单和 Evidence 目录。
恢复前先检查各 verified.json 的归档散列，再按对应 manifest.json 重开核对每个成员。__streams__ 条目为附加数据流，根据清单中的 path 和 stream 对应恢复，不能当成生产输入。

历史版本按原件清单还原到隔离目录。新版按 Master 内工程相对路径还原，FData 表示 F 盘 FPSGAMEData。按分项使用 {rel(profile(g))} 和 {rel(revised(g)/'release.json')}。先保护其他更新，不要覆盖活动的游戏包、台账和共用工具。切换前的路径见 change-set.json 和 move.json。

从项目根使用 Python 3.11、NumPy 和 Blender 5.1.2，运行 python -B Tools/AssetHygiene/SourceConsolidation/Round16/export_current.py {g} 新的英文工作目录名。使用批准的正式输入，禁止将本目录挂成生产源。重建输出保存在指定的 Work 子目录，不自动发布或导入。
"""
    q=saved(g)/'恢复说明.md'
    with q.open('xb')as f:f.write(guide.encode())
    require(q.read_bytes()==guide.encode(),q)
    entry=dict(group=g,batch=BATCH,archived=str(saved(g)),originalFolder=str(root(g)),source=str(profile(g)),count=sum(x['files']for x in archives),
       streams=sum(x['streams']for x in archives),archives=archives,final=now(),details=e,new_inputs=str(revised(g)),ue_saved=False,NAS='待用户转存',
       archiveF=sum(alloc(p)for p in files(saved(g))))
    dump(r/'completed.json',entry)
    print(now(),g,entry['count'],e['prior'],entry['archiveF'])
def finish():
    entries={};netD=netF=0
    for g in GUN:
        r=record(g);entry=load(r/'completed.json');e=entry['details']
        require(entry['group']==g and not vault(g).exists()and not(WORK/g).exists()and not root(g).exists(),g)
        entries[g]=entry
        netD+=e['replaced']+(e['prior']if g=='C-07'else 0)-e['newD']
        netF+=(e['prior']if g=='C-06'else 0)-e['newF']
    require(load(REC/'ledger-final.json')['after']==sha(LEDGER),'ledger')
    netD-=sum(alloc(p)for p in files(HERE))+alloc(T/'Round16.md')
    pending=sum(alloc(p)for g in entries for p in files(saved(g)))
    records=sum(alloc(p)for p in files(REC))
    data=dict(batch=BATCH,items=entries,archiveF=pending,netD=netD,netF_before_receipts_and_archives=netF,ledger=sha(LEDGER),date=now(),
        basis='NTFS allocations. No temporary copies or unrelated changes included. Shared ledger and index edits excluded.')
    size=0
    for _ in range(6):
        data.update(evidenceF=records+size,netF=netF-pending-records-size,netDF=netD+netF-pending-records-size)
        b=jsontext(data).encode()
        if ((len(b)+4095)//4096)*4096==size:break
        size=((len(b)+4095)//4096)*4096
    with (REC/'completed.json').open('xb')as a:a.write(b)
    require(alloc(REC/'completed.json')==size,size)
    print(now(),netD,netF,pending,data['netDF'],sum(v['details']['prior']for v in entries.values()))
if __name__=='__main__':
    if sys.argv[1]=='finish':finish()
    else:done(sys.argv[1])
