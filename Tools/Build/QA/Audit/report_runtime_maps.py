"""Read-only inventory for a map review. Reuses a fresh UE registry export and earlier QA evidence."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

from runtime_maps import ROOT, catalog, inventory, read, receipt, validate, source_files, clean, UNITS

def expand(graph, seeds):
    visited=set()
    pending=list(seeds)
    while pending:
        key=pending.pop()
        if key in visited: continue
        visited.add(key)
        if key in graph:pending.extend(graph[key][1])
    return visited


def table(path, columns, rows):
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)


def analyze(folder, output, histories):
    output.mkdir(exist_ok=False,parents=True)
    policy=catalog(ROOT)
    files=inventory(ROOT)
    pre=validate(ROOT,policy,files)
    errors=pre['issues'][:]
    roles={v:k for k,v in policy['worlds'].items()}
    snapshot=json.loads(read(folder/'registry.json'))
    graph=snapshot['packages']
    by_key={n.lower():n for n in graph}
    by_name=defaultdict(set)
    owners=defaultdict(set)
    for n in files:by_name[n.rsplit('/',1)[-1].lower()].add(n)
    for owner,(kind,deps) in graph.items():
        for target in deps:
            if target in files and target!=owner: owners[target].add(owner)
    pins={s[1:] for s in read(folder/'dryplan/plan.txt').splitlines() if s.startswith('+')}
    omissions={s.split('\t')[-1] for s in read(folder/'dryplan/plan.txt').splitlines() if s.startswith('-')}
    if set(roles)-pins or omissions & set(roles):errors.append('Wrong dry-plan map protection')
    versions={}
    history_reports={}
    for directory in histories:
        ref=directory/'Evidence/ReferencedSet.txt'
        manifest=directory/'Windows/Manifest_UFSFiles_Win64.txt'
        report=receipt(policy,ref,manifest)
        history_reports[directory.name]=report
        versions[directory.name]={x.lower() for x in read(ref).splitlines()}
    previous=set().union(*versions.values())
    active=expand(graph,set(roles)|pins|{by_key[k] for k in previous if k in by_key})
    for name in roles:
        if graph.get(name,[''])[0]!='World':errors.append('Expected World: '+name)
    for name in files:
        if name in active and name not in roles:errors.append('Unreviewed reachable world: '+name)
    for owner,targets in policy['serialized'].items():
        for target in targets:
            if policy['worlds'][target] not in graph[policy['worlds'][owner]][1]:
                errors.append('Unresolved world binding '+target)

    # Short names are evidence for human review, never an instruction to cook
    # both maps with the same basename. Include non-prefixed Blueprint classes.
    literal=defaultdict(set)
    tokens=re.compile(r'\b(?:'+'|'.join(re.escape(name) for name in sorted(by_name,key=len,reverse=True))+r')\b',re.I)
    for src in source_files(ROOT):
        text=read(src)
        if src.suffix.lower() in UNITS:text=clean(text)
        for found in tokens.finditer(text):
            for key in by_name[found[0].lower()]:
                literal[key].add(src.relative_to(ROOT).as_posix())
    typed=defaultdict(set)
    pattern=re.compile(rb'(?<![a-z0-9_])(?:'+b'|'.join(re.escape(n.encode()) for n in sorted(by_name) if n.startswith('l_') or n=='daynight_lighting')+rb')(?![a-z0-9_])')
    inspected=0
    for owner,(kind,_) in graph.items():
        if not owner.startswith('/Game/') or not (kind.endswith('Blueprint') or kind.endswith('DataAsset') or kind=='DataTable'):continue
        file=ROOT/'Content'/(owner[6:]+'.uasset')
        if not file.is_file():continue
        inspected+=1
        raw=file.read_bytes().lower()
        for value in set(pattern.findall(raw)+pattern.findall(raw.replace(b'\0',b''))):
            for key in by_name[value.decode()]:typed[key].add(owner)

    report_rows=[]
    for name,file in sorted(files.items()):
        kind='required' if name in roles else 'plugin sample' if not name.startswith('/Game/') else 'not reachable'
        if name not in roles and (literal[name] or typed[name]):kind='review only'
        report_rows.append([name,roles.get(name,''),kind,graph.get(name,['unmounted'])[0],
            file.stat().st_size,len(owners[name]),' | '.join(sorted(owners[name]&active)),
            ' | '.join(sorted(literal[name])),' | '.join(sorted(typed[name]&active)),
            *[int(name.lower() in seen) for seen in versions.values()],int(name in pins)])
    table(output/'worlds.csv',['package','role','disposition','class','source_bytes','incoming','active_owners',
          'source_name_hits','active_blueprint_data_names',*versions.keys(),'planned'],report_rows)
    table(output/'travel.csv',['source','line','call','routing'],
          [(s,n,call,','.join(policy['routeConsumers'].get(s,()))) for s,n,call in pre['calls']])
    edges=[]
    removed=[]
    for name in sorted(roles):
        for key in graph.get(name,('',[]))[1]:
            if not key.startswith('/Game/'):continue
            if key in omissions:removed.append((name,key))
            edges.append((name,key,graph.get(key,['missing'])[0],int(key.lower() in previous),int(key in omissions)))
    table(output/'dependencies.csv',['owner','direct_link','class','previous_cook','proposed_exclusion'],edges)
    if removed:errors.append('Direct dependencies at risk: '+str(removed[:10]))
    buildings=policy['worlds']['buildings']
    building_edges=graph[buildings][1]
    missing=[k for k in building_edges if k.lower() not in previous]
    if any(k not in graph for k in building_edges):errors.append('Unresolved direct building dependency')
    extras={name:sorted(typed[name]&active) for name in typed if name not in roles and typed[name]&active}
    stats=dict(registryBatch=snapshot.get('batch'),registryPackages=len(graph),sourceMaps=len(files),
        mounts=Counter(n.split('/')[1] for n in files),worldsInUse=len(roles),scannedBlueprintData=inspected,
        reviewShortNames=extras,reachableUnlistedMaps=sorted(set(files)&active-roles.keys()),
        sourceCalls=len(pre['calls']),protected=len(pins),proposedOmissions=len(omissions),
        buildingDirect=len(building_edges),buildingPreviouslyAbsent=len(missing),
        buildingMissingClasses=Counter(graph.get(k,['missing'])[0] for k in missing),priorReplays=history_reports,
        registryWorldsByMount=Counter(k.split('/')[1] for k,v in graph.items() if v[0]=='World'),errors=errors)
    (output/'summary.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({k:v for k,v in stats.items() if k not in ('priorReplays','reviewShortNames')},ensure_ascii=False))
    if errors:raise ValueError(str(errors[:5]))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--prior',type=Path,action='append',default=[])
    args=parser.parse_args()
    analyze(args.input,args.out,args.prior)
