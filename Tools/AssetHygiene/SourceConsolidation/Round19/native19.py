"""One shared V10 material archive for the six owners plus the unmodified UE LOD inventory."""
from bindings19 import *
import archive19
def verify():
    unique={};results={}
    for g in GUN:
        src=WORK/'Harvest/Native'/(g+'.json')
        d=load(src);m=base(g)
        names=set(allpaths(g,OW)['rig'])
        require({row['package'].removeprefix('/Game/Weapons/')for row in d.values()}==names,g)
        for key0,row in d.items():
            p=package(row['package'])
            require(row['sha']==m[rel(p)]['sha256']==sha(p),p)
            require(any(t and 'BareSkinV10/'in t for t in row['materials']),p)
            require(len(row['levels'])==(3 if g=='HG06'else 4)and all(z['vertices']>0 for z in row['levels']),p)
            for v in row['materials']:
                if not v or not v.startswith('/Game/'):continue
                q=package(v);require(q.is_file()and plain(q),q)
                if rel(q)not in m:unique[rel(q)]=q
        results[g]=dict(hosts=len(d),levels=sum(len(r['levels'])for r in d.values()),v10=len(d),hash=sha(src))
    for q in files(UE/'Characters/ModularOutfit20260924/BareSkinV10'):unique[rel(q)]=q
    for v in ['HG_native.log','HG_parts.log']:unique['Evidence/'+v]=WORK/v
    for v in ['read_native.py','native19.py']:unique[rel(HERE/v)]=HERE/v
    for g in GUN:unique['Evidence/'+g+'.json']=WORK/'Harvest/Native'/(g+'.json')
    return unique,results
def run():
    files0,out=verify()
    archive19.saved=lambda g:ARCH/BATCH/'Shared'
    print(out.keys(),len(files0))
    r=record('Shared')
    if 'backup'in sys.argv:
        r.mkdir(parents=True)
        dump(r/'roles.json',out);files0['Evidence/roles.json']=r/'roles.json'
        archive19.archive('Shared','Inputs',files0)
    before=archive19.receipt('Shared','inputs-')
    for n,p in files0.items():require(sha(p)==before[n]['sha256'],n)
    require(load(r/'roles.json')==out,r)
    for g in GUN:
        src=WORK/'Harvest/Native'/(g+'.json');dest=record(g)/'native.json'
        if not dest.exists():savecopy(src,dest,sha(src))
        require(sha(src)==sha(dest),g)
        q=take(g)/'models.json'
        if q.is_file():
            current=load(q)
            for n,row in load(dest).items():
                ref=current[n]
                require(row['sha']==ref['package_sha']and row['skeleton']==ref['skeleton']and row['materials']==ref['materials']and sorted(row['morphs'])==sorted(ref['morphs'])and len(row['levels'])==ref['lods'],row['package'])
            print(g,out[g]['hosts'],out[g]['levels'],flush=True)
if __name__=='__main__':run()
