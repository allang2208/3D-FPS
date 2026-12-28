from parse import *
from collections import defaultdict
def plan():
    routes=load(V/'routes.json'); originals=load(V/'live.json')
    source=load(D/'routes.json')
    layout=load(D.parent/'layout.json')
    default=defaultdict(list)
    for keypair,clips in source.items():
        member,leader=keypair.split('_')
        default[member].append((leader,clips))
    cases={}
    for line in (D/'cases_all.txt').read_text().splitlines():
        name,path,clip,tm,side,offset=line.split()
        cases[key(path)]=[clip,tm,side,offset]
    historical=set(load(S.parent/'source_index.json')['excluded_historical'])
    used=set()
    for k,r in routes.items():
        if r['path']in historical:continue
        if k in originals:used.add(k)
        elif any(source_name not in historical for who,source_name,rig,reason in r['routes']):used.add(k)
    plan={}
    for k in sorted(used):
        r=routes[k];p=r['path'];g=k
        if k in ['0c8ede16d352','c249e07f2577']:g=p.split('_')[-1]
        if k not in originals:
            candidates=[key(q)for who,q,rig,reason in r['routes']if key(q)in originals and key(q)in default]
            assert candidates,k
            g=max(candidates,key=lambda a:(a in cases,len(default[a][0][1])))
        options=default[g]
        if k in originals and g==k and any(g==b for b,clips in options):leader=g
        else:leader=max(options,key=lambda pair:(pair[0]in cases,len(pair[1])))[0]
        x=next(y for b,y in options if b==leader)
        clip=max(x,key=lambda s:('idle'in s.lower()and 'empty'not in s.lower(),'reload'in s.lower(),'ads'in s.lower(),'sprint'in s.lower(),-len(s)))
        sides=layout[g]['sides']
        v=[clip,'-0.4','l'if 'l'in sides else 'r','4']
        if leader in cases:
            v=cases[leader].copy()
            if v[2]not in sides:v[2]=sides[0]
        plan[k]=[k,p,*v,originals[leader]['path']]
    print('rows',len(plan),'variants',len(used-set(originals)),'unused',len(set(routes)-used))
    delta={k:r for k,r in routes.items()if k not in used and r['path']not in historical}
    print('no active source',len(delta))
    for k,r in delta.items():
        # Kept as a fallback configuration, inspect on its native hand rig in reference pose.
        p=r['path'];leader=r['routes'][0][1]
        plan[k]=[k,p,'-','0','l','4',leader]
    def export(name,items):
        (V/(name+'.txt')).write_text(''.join(' '.join(plan[k])+'\n'for k in items))
    export('viewsAll',plan)
    export('viewsBare',[k for k in plan if k in originals])
    export('viewsGear',[k for k in plan if k not in originals])
    small=['de90d9096119','4da0ec690366','01e184ddd1b7','0c8ede16d352','11ecc66e434e','0815499fa9d8','1c1b1bdd7528','c49011b012bb','f31c309b445e']
    export('viewsPilot',small)
    save(V/'camera.json',plan)
if __name__=='__main__':plan()
