"""Exact inputs for the retained source packages. Ambiguous exports are not promoted as original imports."""
from package_info import *
from streaming import save
from pathlib import Path
ALLOWED={'BowOptics','CrystalDaggerAstralEclipse_20261208','CrystalDaggerUniversalRelief_20261209',
 'HatchetSharedHeadsV2_20261207','KukriPolishAndCanineV2_20261207','KukriSharedBladesV2_20261207',
 'KukriUpgradeBundle_20261207','MeleeCommonPolishV2_20261207','RuneSword20260913'}
NAME='ImportSources'
STAGE=WORK/NAME
LIVE=fresh('CORE')/NAME
EVID=rec('CORE')/NAME
def allowed(p):
    if not p.is_absolute()or '..'in p.parts or p.suffix.lower()not in ('.fbx','.wav'):return False
    return any(p.is_relative_to(t)for t in [F,D,ROOT/'Tools',*[P/s for s in ALLOWED]])
def options(v,d):
    for key in d.get('source_files',[]):yield actual(key['author'])
    p=Path(v)
    if p.drive in ('D:','F:')and allowed(p):yield p
    if 'SourceAssets/'in v:
        sub=v.split('SourceAssets/',1)[1]
        for root in (D,F,W):yield root/sub
def existing():
    old={}
    for g in CYCLE:
        for kind in ('Originals','Inputs'):
            for n,rec in readback(g,kind).items():
                if rec['stream']or not n.lower().endswith(('.fbx','.wav')):continue
                old.setdefault((n,rec['sha256']),dict(group=g,archive=kind))
    return old
def lookup():
    old=existing();meta=load(rec('CORE')/'ControlRig/registry.json')
    choices={};matches={};extra={};left={}
    for g,m in meta.items():
        for n,d in m.items():
            imports=json.loads(d['tags'].get('AssetImportData') or '[]')
            if not imports:continue
            require(len(imports)==1,n)
            a=imports[0];h=a.get('FileMD5','').lower();v=a['RelativeFilename'];found=None;different=[]
            for q in dict.fromkeys(options(v,d)):
                if not allowed(q)or not q.is_file():continue
                p=q.resolve()
                if not allowed(p)or not plain(p):continue
                ps=rel(p);s=sha(p)
                if not h or digest_import(p)!=h:
                    different.append(dict(path=ps,sha=s));continue
                found=(ps,s);break
            if not found:
                left[n]=dict(group=g,kind=d['kind'],path=v,expected=h,differing=different)
                continue
            ps,s=found
            matches[ps]=s
            if found not in old:extra[ps]=s
            choices[n]=dict(group=g,kind=d['kind'],source=ps,sha256=s,imported=h,location=old.get(found,dict(group='CORE/ImportSources',archive='Inputs')))
    result=dict(direct=choices,independent=left,originals=matches,backup_delta=extra)
    dump(STAGE/'paths.json',result);summary(result)
def summary(r):
    print('imports',len(r['direct']),'unique',len(r['originals']),'delta',len(r['backup_delta']),'unverified history',len(r['independent']))
    print(collections.Counter(y['kind']for y in r['independent'].values()))
def release():
    d=load(STAGE/'paths.json');summary(d)
    class Storage:
        def __truediv__(self,g):return saved('CORE')/NAME
    r8.NAS=Storage();r8.REC=rec('CORE');r8.BATCH=BATCH;EVID.mkdir(parents=True,exist_ok=True)
    pool={n:actual(n)for n in d['backup_delta']}
    for n,h in d['originals'].items():
        p=actual(n);require(plain(p) and sha(p)==h,n)
    pool[rel(LIVE/'paths.json')]=STAGE/'paths.json';pool[rel(HERE/'import_sources.py')]=HERE/'import_sources.py'
    save(NAME,'Inputs',pool)
    before=load(EVID/'inputs-manifest.json')
    for n,h in d['backup_delta'].items():require(before[n]['sha256']==h,n)
    savecopy(STAGE/'paths.json',LIVE/'paths.json',before[rel(LIVE/'paths.json')]['sha256'])
    post=load(LIVE/'paths.json')
    require(post==d,LIVE);old=existing()
    for x in post['direct'].values():
        p=actual(x['source']);v=(x['source'],x['sha256'])
        require(plain(p)and sha(p)==x['sha256'] and digest_import(p)==x['imported'] and (v in old or before[x['source']]['sha256']==x['sha256']),p)
    dump(EVID/'verified.json',dict(index=sha(LIVE/'paths.json'),archive=sha(EVID/'inputs-verified.json'),delta=len(d['backup_delta']),inputs=len(d['originals']),items=len(d['direct']),other=len(d['independent'])))
if __name__=='__main__':
    if sys.argv[1]=='build':lookup()
    elif sys.argv[1]=='release':release()
