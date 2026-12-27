"""Private sources with the same /Game package names. Never edit linked content."""
from carry import *
from collections import Counter
import shutil
root=ac/'Close27';review_dir=art/'Close27'
host=root/'HostR2'
def packfile(ref):return host/'Content'/(ref.split('.')[0][6:]+'.uasset')
def prepare():
    report=read(review_dir/'loaded.json')
    assert len(report['meshes'])==1653 and not report['errors']
    jobs={}
    for k,r in report['meshes'].items():
        ref=r['ref'];name=ref.split('/')[-1]
        if r['kind']=='SK'and name.startswith('SK_Web_')and '/BackpackFit20261024/' in ref and len(r['lods'])<3:
            assert not r['cloth'] and not r['physics']
            jobs[k]=dict(kind='web',ref=ref,source=r['sha256'])
        if r['kind']=='SM'and name in ('SM_Boots','SM_Cargo')and '/Pickups/'in ref and len(r['lods'])<3:
            jobs[k]=dict(kind='pickup',ref=ref,source=r['sha256'])
        if r['nanite']:
            for m in r['slots']:
                mat=report['materials'][m]
                if mat['nanite']:continue
                p=mat['base'].split('.')[0]
                assert p.startswith('/Game/Characters/PortableBackpackAlice20261019/M_Alice_') and 'OPAQUE'in mat['blend']
                jobs[key(p)]=dict(kind='usage',ref=p,source=sha(disk(p)))
    assert Counter(x['kind']for x in jobs.values())==dict(web=120,pickup=2,usage=5)
    for k,j in jobs.items():
        p=j['ref'];f=disk(p);dst=packfile(p)
        if sha(f)!=j['source']:raise RuntimeError(p)
        backup=root/'Before'/k/(j['source']+'.uasset')
        backup.parent.mkdir(parents=True,exist_ok=True)
        dst.parent.mkdir(parents=True,exist_ok=True)
        assert dst.resolve().is_relative_to(host.resolve())and dst.resolve()!=f.resolve()
        for target in (dst,backup):
            if not target.exists():shutil.copyfile(f,target)
        assert sha(backup)==j['source']
        j.update(backup=str(backup),local=str(dst))
    # Only dependency directories may be junctions. Explicitly copy materials and texture siblings of the target masters.
    leaf='Characters/PortableBackpackAlice20261019'
    for entry in (P/'Content'/leaf).glob('*.uasset'):
        if entry.stem.startswith(('SK_','SM_')):continue
        dest=host/'Content'/leaf/entry.name
        if not dest.exists():shutil.copyfile(entry,dest)
    save(root/'jobs.json',jobs)
    print('CARRY_CLOSE_PLAN',len(jobs))
if __name__=='__main__':prepare()
