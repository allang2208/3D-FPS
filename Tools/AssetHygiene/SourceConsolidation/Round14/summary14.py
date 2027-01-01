"""Report measured NTFS data allocations, excluding temporary checkouts."""
from release14 import *
def finish():
    require(not VAULT.exists()and not HOME.exists(),'private directories still present')
    report=load(OUT/'eligible.json')
    removed=load(OUT/'retired.json');scratch=load(OUT/'scratch-released.json')
    require(sha(OUT/'scratch.json').upper()==scratch['Proof'] and sha(OUT/'quarantine.json').upper()==removed['Proof'],'evidence')
    require(report['pre']==report['post']and report['prior']==removed['Allocated']and report['scratch']==scratch['Allocated'],'bytes')
    notes=OUT/'Documentation';remote=NAS/GROUP/'Documentation'
    corr=load(notes/'correction.json');supp=load(notes/'master-verified.json')
    require(supp==load(remote/'master-verified.json')and sha(remote/'master-manifest.json')==sha(notes/'master-manifest.json')==supp['manifestSHA256']and sha(Path(supp['archive']))==supp['sha256'],'documentation proof')
    require(sha(notes/'correction.json')==load(notes/'master-manifest.json')['correction.json']['sha256'],'supplement')
    require(corr['before']==report['published'][str(SRC/'README.md')]and corr['updated']==sha(notes/'README.md')==sha(SRC/'README.md'),'README')
    for k,h in report['published'].items():require(sha(Path(k))==(corr['updated']if k==corr['source']else h),k)
    rows=load(OUT/'quarantine.json')
    require({D/n for n in scoped()}=={Path(v['original'])for v in rows.values()if v['kind']=='approved'},'retired')
    require(all(not Path(v['original']).exists()for v in rows.values()if v['kind']!='index'),'old path reused')
    for group in load(OUT/'protected.json').values():
        for p,h in group.items():require(sha(Path(p))==h,p)
    archives=[];metadata=0
    for prefix in ('','inputs-','master-'):
        receipt(prefix);archives.append(load(OUT/(prefix+'verified.json')))
        metadata+=sum((NAS/GROUP/(prefix+n)).stat().st_size for n in ('manifest.json','verified.json'))
    archives.append(supp);metadata+=sum((remote/n).stat().st_size for n in ('master-manifest.json','master-verified.json'))
    nums=collections.Counter()
    for n,v in rows.items():nums[v['kind']]+=v['allocated']
    total=dict(originals=report['prior'],current=report['cost'],oldByKind=nums,tool_and_guide=sum(alloc(p)for p in files(HERE))+alloc(HERE.parent/'Round14.md'),
               records=sum(alloc(p)for p in files(REC)),temporaryExcluded=scratch['Allocated'],nas=sum(a['stored']for a in archives)+metadata,archiveMembers=sum(a['files']for a in archives))
    total['netD']=report['delta']-total['tool_and_guide']
    doc=dict(batch=BATCH,completed=now(),group=GROUP,proof=report,archives=archives,removed=removed,scratchReleased=scratch,
             nas=str(NAS),receipts=str(REC),totals=total,ue_run=False,
             basis='NTFS file allocations, less current files, tools, guide and receipts. Temporary builds excluded. Shared index documentation edits are not separately metered.')
    doc['documentationCorrection']=corr
    size=0
    for _ in range(5):
        total['summary']=size;total['netF']=-total['records']-size;total['netDF']=total['netD']+total['netF']
        raw=json.dumps(doc,ensure_ascii=False,indent=1).encode()
        size=((len(raw)+4095)//4096)*4096
        if size==total['summary']:break
    out=REC/'completed.json'
    with out.open('xb')as f:f.write(raw)
    require(load(out)==doc and alloc(out)==size,out)
    print(total);print('net GiB',total['netDF']/2**30,'NAS GiB',total['nas']/2**30)
if __name__=='__main__':finish()
