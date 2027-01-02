"""Join stable per-role results; a subgraph can be exported as an independent assembly manifest.
No content files or engine are accessed here. Run with an explicit directory of freshly generated results."""
from pathlib import Path
from collections import Counter,defaultdict,deque
import hashlib,json,sys,argparse
ROLES=('CORE','LIB','RIG','SPELL','PLAYER','ARMS','ENEMY','NPC','WORLD','DUNGEON')
def title(g):return 'FX-'+g+'-R01'
def write(path,data):
    with path.open('x',encoding='utf8',newline='\n')as f:
        json.dump(data,f,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def read(path):return json.loads(path.read_bytes())
def need(ok,x):
    if not ok:raise ValueError(x)
def join(folder):
    reports={};owners={};packages={}
    for g in ROLES:
        path=folder/title(g)/'result.json'
        info=read(path)
        need(info['id']==title(g),g);reports[g]=info
        for key,item in info.get('packages',{}).items():
            need(key not in packages,key)
            packages[key]=item;owners[key]=title(g)
    uses=defaultdict(dict);hints=defaultdict(list);counts=Counter()
    # The CORE routing subset is reference information only. Do not double-count its call sites.
    for g in ROLES[3:]:
        routing=reports[g]['routing']
        for key,row in routing['index'].items():
            if key not in packages:continue
            for file,idx in row:
                site=routing['files'][file]['sites'][idx]
                need(site['package']==key and site['provider']==owners[key].split('-')[1],key)
                if site['source']=='template-candidate':
                    hints[key].append([g,file,site['line']])
                    continue
                uses[key].setdefault(g,[]).append([file,idx])
                counts[g]+=1
    parents=defaultdict(list);other=defaultdict(list)
    for key,item in packages.items():
        for dep in item['dependencies']:
            if dep in packages:parents[dep].append(key)
            else:other[dep].append(key)
    def walk(start):
        queue=deque(start);seen=set()
        while queue:
            asset=queue.popleft()
            if asset not in packages or asset in seen:continue
            seen.add(asset)
            queue.extend(k for k in packages[asset]['dependencies']if k not in seen)
        return seen
    propagated=defaultdict(set)
    members={}
    for g in ROLES[3:]:
        direct=sorted(k for k,d in uses.items()if g in d)
        closure=walk(direct)
        members[g]=dict(direct=direct,dependencies_only=sorted(closure-set(direct)))
        for a in closure:propagated[a].add(g)
    shared={k:sorted(v)for k,v in uses.items()if len(v)>1}
    closure_shared={k:sorted(v)for k,v in propagated.items()if len(v)>1 and k not in shared}
    closures={}
    spells=reports['SPELL']['routing']['preparation']['Gather']
    for skill,data in reports['CORE']['authoring']['skills'].items():
        if data['branch']not in ('fire','ice','storm','holy'):continue
        evidence=spells[skill];found=[asset for asset in evidence['resources']if asset in packages]
        need(found,skill)
        closure=walk(found)
        closures[skill]=dict(name=data['name'],branch=data['branch'],specializations=data['specializations'],
           ordered=found,indirect=sorted(closure-set(found)),shared_consumers=sorted(set(found)&set(shared)),
           outside=[x for x in evidence['resources']if x not in packages],first_line=evidence['first_line'])
    need(len(closures)==17 and sum(len(d['specializations'])for d in closures.values())==121,'spell mapping changed')
    need(len(packages)==1141 and len(uses)>0,'coverage')
    manifest=dict(format=1,member_guide='uses stores [source, site index] within each owner routing.files. Excludes template candidates. Preparation includes only Gather, not gameplay evaluation.',
        stats=dict(packages=len(packages),classes=dict(Counter(x['type']for x in packages.values())),direct_packages=len(uses),
            shared_direct=len(shared),indirect_also_shared=len(closure_shared),outside_imports=len(other),groups=dict(counts),
            no_bound_calls=sum(k not in propagated for k in owners)),
        owners=owners,uses=dict(uses),template_candidates=dict(hints),parents=dict(parents),outside_imports=dict(other),
        shared_direct=shared,other_shared_reachable=closure_shared,consumer_sets=members,spell_bundles=closures,
        preserve_without_resolved_call=sorted(set(owners)-set(propagated)))
    return manifest,packages,reports
def assembly(root,selector):
    matrix,packages,reports=join(root)
    if not selector:return matrix
    if selector in matrix['spell_bundles']:
        s=matrix['spell_bundles'][selector];keys=s['ordered']+s['indirect']
    elif selector in matrix['consumer_sets']:
        s=matrix['consumer_sets'][selector];keys=s['direct']+s['dependencies_only']
    else:
        need(selector in packages,selector)
        keys=[];q=deque([selector]);seen=set()
        while q:
            k=q.popleft()
            if k in seen or k not in packages:continue
            seen.add(k);keys.append(k);q.extend(packages[k]['dependencies'])
    rows={}
    for k in keys:
        hits={}
        for g,uses in matrix['uses'].get(k,{}).items():
            hits[g]=[dict(source=f,**reports[g]['routing']['files'][f]['sites'][j])for f,j in uses]
        rows[k]=dict(owner=matrix['owners'][k],package=packages[k],sources=reports['CORE']['authoring']['source_by_package'].get(k,[]),
                     reverse=matrix['parents'].get(k,[]),consumers=hits)
    return dict(selector=selector,order=keys,assets=rows)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path);parser.add_argument('dest',type=Path)
    parser.add_argument('--select',help='skill key, consumer group, or canonical /Game package')
    arg=parser.parse_args()
    root=Path(__file__).resolve().parents[5]
    target=arg.dest.absolute()
    need(target.resolve()==target and target.is_relative_to(root/'Work') and not target.exists(),target)
    write(target,assembly(arg.folder.resolve(strict=True),arg.select))
