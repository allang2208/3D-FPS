"""Exercise displayed section permutations offline. Meshes are from the authored assembly packets."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
from hands import *
full={}
for i,n in enumerate(names):
    gmap={g:tree(*geo(i,g)) for g in grips}
    item={mode+'_'+tag:tree(*fetch(n+'_'+mode+'_'+tag)) for mode in modes(i) for tag in ('RL','BL','FL')}
    if not i:item.update({'top_'+tag:tree(*fetch('factory_top_'+tag)) for tag in ('RL','BL','FL')})
    result={};report={};all_count=0
    for g in ['']+grips:
        gk=gripkey(g) if g else ''
        if i==0:
            H=tree(*host(0,grip=g));report[g]={key:len(obj.overlap(H)) for key,obj in item.items()}
            continue
        for u in ['','laser','flashlight']:
            for v in (['','laser','flashlight'] if i==1 else ['']):
                if not g and not u and not v:continue
                a,b=fetch(f'assembly_{i}_{u}_{v}_{gk}')
                H=tree(a,b)
                key=f'{u}_{v}_{g}'
                if g:result[key]=len(H.overlap(gmap[g]))
                tests=[]
                if u:tests.extend('main_'+tag for tag in (['RL','BL'] if u=='laser' else ['FL']))
                if i==1 and v:tests.extend('other_'+tag for tag in (['RL','BL'] if v=='laser' else ['FL']))
                if i==2:tests.extend('under_'+tag for tag in ['RL','BL','FL'])
                report[key]={k:len(item[k].overlap(H)) for k in tests}
        if i==2 and not g:
            H=tree(*fetch('2_laser_skin'));report['under_only']={'under_'+tag:len(item['under_'+tag].overlap(H)) for tag in ('RL','BL','FL')}
    total=sum(len(rec) for rec in report.values());bad={k:z for k,v in report.items() for z in v.values() if z}
    print(n,'device checks',total,'crossings',len(bad),list(bad.items())[:5],'grips',sorted(set((x.split('_')[-2],c) for x,c in result.items() if c))[:6],flush=True)
    full[n]=dict(host_checks=report,grip_checks=result)
(out/'states.json').write_text(json.dumps(full,indent=2))
