"""Record one completed retirement and the matching ledger revision."""
from proof15 import *
def done(g):
    r=record(g);e=load(r/'eligible.json')
    require(not(TRASH/g).exists()and not(WORK/g).exists(),g)
    for name,key in [('retired','quarantine'),('scratch-released','scratch')]:
        d=load(r/(name+'.json'))
        require(d['Proof'].lower()==sha(r/(key+'.json')) and d['Path']==e[key]and d['Allocated']==e['prior'if name=='retired'else 'temporary'],name)
    for n,h in e['published'].items():require(sha(Path(n))==h,n)
    for n,h in load(r/'protected.json').items():require(sha(Path(n))==h,n)
    require(all(not(ROOT/n).exists()for n in load(r/'plan.json')['historical']),g)
    require(e['pre']==e['post']==sha(r/'Trial.json')==sha(r/'Released.json'),g)
    donor_files()
    for prefix in ('','master-'):snapshot(g,prefix)
    archives=[load(r/n) for n in ('verified.json','master-verified.json')]
    label='AKM 回握'if g=='B-03'else 'M4A1 快速近战'
    guide=f"""# {g} {label} 恢复说明

原件 Originals.zip 和新母版 Master.zip 分别对应 manifest.json 和 master-manifest.json。整包与解包成员的长度和 SHA-256 分别见 verified.json、master-verified.json 和对应清单。先在全新目录解包。SourceAssets、Tools 等路径相对 FPSGAME 工程根，ExternalF 相对 F 盘 FPSGAMEData。不要覆盖在用工程，不要将包内的旧台账覆盖到工作盘。

新制作从 {rel(profile(g))} 取用，按清单的 source 映射从登记的共享输入重建。运行 python -B Tools/AssetHygiene/SourceConsolidation/Round15/export_current.py {g} 新的英文工作目录名。用项目的 Blender 5.1.2 和 Python 3.11。不要从本备份区直接生产。

人工清退前后证据及被替换的路径见本目录随附的记录。该批次用于恢复 {g} 专项，不能替代整枪。NAS 由用户另行转存。
"""
    dest=saved(g)/'Evidence';dest.mkdir()
    for n in ('plan.json','move.json','Trial.json','Released.json','Trial-reads.json','Released-reads.json','eligible.json','quarantine.json','retired.json','scratch-released.json'):
        savecopy(r/n,dest/n,sha(r/n))
    info=saved(g)/'恢复说明.md'
    with info.open('xb')as f:f.write(guide.encode())
    require(info.read_bytes()==guide.encode(),info)
    entry=dict(group=g,batch=BATCH,archived=str(saved(g)),source=str(profile(g)),count=sum(d['files']for d in archives),
        archives=archives,final=now(),details=e,freedD=e['prior']-e['new'],archiveF=sum(alloc(q)for q in files(saved(g))),
        temp_excluded=e['temporary'],consumers=61,donors=46,UE_run=False,NAS='待用户转存')
    dump(r/'completed.json',entry)
    print(now(),g,entry['freedD'],entry['archiveF'],entry['count'])
def final():
    entries={}
    for g in GUN:
        r=record(g);e=load(r/'completed.json')
        require(e['group']==g and not(TRASH/g).exists() and not(WORK/g).exists(),g)
        entries[g]=e
    require(sha(LEDGER)==load(REC/'ledger-final.json')['after'],LEDGER)
    net=sum(x['freedD']for x in entries.values())-sum(alloc(p)for p in files(HERE))-alloc(T/'Round15.md')
    f=sum(alloc(p)for g in entries for p in files(saved(g)))+sum(alloc(p)for p in files(REC))
    z=dict(batch=BATCH,groups=entries,netD=net,usedF=f,ledger=sha(LEDGER),totalsInclude='NTFS file allocations. Separate pending F archives. Excludes scratch and shared documentation/ledger edits.',clock=now())
    size=0
    for _ in range(6):
        z.update(usedF=f+size,netDF=net-f-size)
        b=json.dumps(z,indent=1,ensure_ascii=False).encode()
        if ((len(b)+4095)//4096)*4096==size:break
        size=((len(b)+4095)//4096)*4096
    with (REC/'completed.json').open('xb')as a:a.write(b)
    print(now(),net,f+size,(net-f-size)/2**30);require(alloc(REC/'completed.json')==size,size)
if __name__=='__main__':
    if sys.argv[1]=='finish':final()
    else:done(sys.argv[1])
