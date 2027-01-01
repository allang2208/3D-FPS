"""Create a local input-only build profile from two verified snapshots. No old scene is copied."""
from inputs13 import *
import gzip
CLEAN='SourceRetirement13'
def profile(g):return base(g)/LIB/CLEAN/(g+'.json')
def section(g):return WORK/g/'Plan'
def records(g):
    result={}
    for prefix in ('','inputs-'):
        m=REC/g/(prefix+'manifest.json');v=load(REC/g/(prefix+'verified.json'))
        require(v['batch']==BATCH and sha(m)==v['manifestSHA256'],g)
        result.update({r['path']:r for r in load(m).values()if not r['stream']})
    return result
def targets(g):
    old={str(base(g)/n):r['当前SHA256'] for n,r in scope(g).items()}
    if g in ('M4','Eagle'):
        doc=load(idx(g));removed=set(scope(g))
        for n in removed:
            row=doc['sources'][n];recipe=row['recipe']
            require(recipe==LIB+'/Recipes/'+n+'.rebuild' and not any(v['recipe']==recipe for name,v in doc['sources'].items()if name!=n),recipe)
            old[str(base(g)/recipe)]=row['recipe_sha256']
    return old
def index_update(g):
    old=load(idx(g));drop=set(scope(g))
    require(not drop.intersection(old.get('primary',[])),g)
    for k in ('held','sources'):
        old[k]={a:b for a,b in old.get(k,{}).items() if a not in drop}
    old['companions']=[p for p in old.get('companions',[])if p not in drop]
    old['groups']={k:[s for s in names if s not in drop]for k,names in old['groups'].items()}
    old['groups']={k:n for k,n in old['groups'].items()if n}
    require(not any(n in json.dumps(old) for n in drop),'still referenced')
    old['retirement_review']=dict(batch=BATCH,profile=profile(g).relative_to(base(g)).as_posix(),historical_index=str(NAS/g/'Inputs.zip'))
    return old
def ref(p):
    for tag,r in [('D',D),('F',F),('P',ROOT)]:
        if p.is_relative_to(r):return tag+'/'+p.relative_to(r).as_posix()
    raise ValueError(p)
def origin(s):
    name,rel=s.split('/',1)
    root={'D':D,'F':F,'P':ROOT}[name]
    p=root/rel
    require('..' not in Path(rel).parts and p.is_relative_to(root)and plain(p),s)
    return p
def plan(g):
    catalog=records(g);forbidden=targets(g)
    for p,h in forbidden.items():require(catalog[p]['sha256']==h and sha(Path(p))==h,p)
    m=dict(group=g,batch=BATCH,sources={},jobs={},recovery=str(NAS/g))
    def feed(rel,p):
        require(not Path(rel).is_absolute()and '..'not in Path(rel).parts and str(p)not in forbidden,rel)
        expected=catalog[str(p)]['sha256']
        row=dict(origin=ref(p),hash=expected)
        require(rel not in m['sources']or m['sources'][rel]==row,rel)
        m['sources'][rel]=row
        return rel
    if g=='Icons':
        for key,x in icon_jobs().items():
            src=x.pop('master')
            m['jobs'][key]=dict(input=feed('Masters/'+src,D/src),**x)
    if g=='M4':
        a=load(TRACKS/'Accepted_Final/accepted_manifest.json')
        require(a['status']=='USER_APPROVED_FORMAL_VERSION',g)
        for name,v in a['files'].items():
            key=v['label']
            if not key.startswith('M4A1_'):continue
            npz=TRACKS/'FinalSource/authored_126_npz'/(key+'.npz')
            require(sha(UE/name)==v['sha256']==catalog[str(UE/name)]['sha256'],key)
            m['jobs'][key]=dict(input=feed('Tracks/'+npz.name,npz),keys=v['keys'],fps=v['fps'],ue_path=v['ue_path'],accepted=v['sha256'])
        require(len(m['jobs'])==6 and sum('drum'in k for k in m['jobs'])==2,g)
    if g=='LMG':
        p=folder(g);data=load(p/'inputs.json')
        current=load(p/'delivery.json');removed=load(p/'retired_restore.json')
        require(current['revision']=='ArmHinge55b' and len(removed)==20 and not(set(current['saved'])&set(removed)),g)
        feed('RigAuthor/author.py',p/'author.py')
        for gun,num in [('201',80),('PKM',60)]:
            feed('RigAuthor/Inputs/'+gun+'_bind.json',p/'Inputs'/(gun+'_bind.json'))
            require(len(data[gun]['clips'])==num,gun)
            for k,row in data[gun]['clips'].items():
                f=Path(row['file']);baseline=p/'Tracks'/f.name
                require(k in current['saved'] and k not in removed and f.is_relative_to(p/'Inputs'),k)
                with gzip.open(baseline,'rb') as z:raw=z.read()
                require(json.loads(raw)['asset']==k and sha(baseline)==catalog[str(baseline)]['sha256'],k)
                m['jobs'][k]=dict(input=feed('RigAuthor/Inputs/'+gun+'/'+f.name,f),gun=gun,source=row['sha256'],keys=row['keys'],baseline=digest(raw))
        require(set(m['jobs'])==set(current['saved']),g)
    if g in ('Hammer','Eagle','Staff'):
        doc=index_update(g)
        group={'Hammer':['Warhammer_QuickReferenceV8_Editable.blend'],
            'Staff':['Staff_NaturalBark_V21.blend','Staff_PrimarySmash_V28.blend','Staff_Upgrade_20261204.blend','Staff_Crowns_V8_Meshy.blend'],
            'Eagle':['DE50X_V9_Study_R4.blend','DE50X_V9_Standard_R13.blend','DE50X_V2_2.blend','DE50X_V9_Standard_R12.blend']}[g]
        for end in group:
            n,=[n for n in doc['sources'] if n.endswith('/'+end)]
            row=doc['sources'][n];r=base(g)
            feed('Assets/'+n,r/n)
            require(sha(r/n)==row['sha256'] and sha(r/row['recipe'])==row['recipe_sha256'],n)
            recipe=json.loads(zlib.decompress((r/row['recipe']).read_bytes()))
            for _,pic,_,_ in recipe['images']:feed('Assets/'+pic,r/pic)
            for dep in row['dependencies']:
                shared=doc['shared'][dep]
                feed('Assets/'+dep,r/shared['source'])
            m['jobs'][end]=dict(input='Assets/'+n,dependencies=row['dependencies'])
        if g=='Hammer':
            for n in ('motion.json','native-author-inputs.json','reference-camera.json','strike-marker.json'):feed('Data/'+n,folder(g)/n)
        if g=='Eagle':
            feed('Data/Timeline.json',folder(g)/'Index_R13/Timeline.json')
        if g=='Staff':
            for n in ('ApprenticeStaff20261204/Export/manifest.json','ApprenticeStaffHeadRedesign20261206/manifest.json'):feed('Data/'+n,W/n)
    require(not profile(g).exists(),g)
    if g in ('M4','Staff','Eagle','Hammer'):dump(section(g)/'index.json',index_update(g))
    dump(section(g)/'edition.json',m)
    dump(REC/g/'roster.json',dict(files=forbidden,prior={str(idx(g)):catalog[str(idx(g))]['sha256']} if g in ('M4','Staff','Eagle','Hammer')else {}))
    print(g,'selected',len(scope(g)),'inputs',len(m['sources']),'jobs',len(m['jobs']),flush=True)
if __name__=='__main__':
    for g in sys.argv[1:]:plan(g)
