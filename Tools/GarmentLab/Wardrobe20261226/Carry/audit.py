"""Measure final UE readbacks, plus one row per original. Never accept a recipe alone."""
from binding import aliases
from surface import *
from metrics import metrics
from spans import mesh
def ground(ver):
    root=art/ver
    report=cache/ver/'metric-cache.json'
    figures=read(report)if report.exists()else {}
    master=read(ac/ver/'inventory.json')['assets']
    figures={k:v for k,v in figures.items()if k in master}
    archive=read(review/'Release/metrics.json')if ver=='Before'else {}
    for i,(k,a) in enumerate(master.items()):
        if k in figures and figures[k].get('sha256')==a['sha256']:continue
        if not (work/'Mesh'/(k+'.json')).exists():continue
        q=archive.get(k) or metrics(k)
        if q['sha256']!=a['sha256']:raise RuntimeError(a['ref'])
        figures[k]=q
        if i%50==0:
            print(ver,i,len(master),flush=True)
            save(report,figures)
    save(report,figures)
    if set(master)!=set(figures):raise ValueError((len(figures),len(master)))
    save(root/'metrics.json',figures)
    print(ver,len(figures),'assets',sum(len(x['lods'])for x in figures.values()),'levels')
    return figures
def fitted(r,level,a):
    mask=red(r['source'],level)
    if r.get('split'):
        v,t,m,w=mesh(a,mask,level)
        return v,m
    return a['v'],mask
def matching(r):
    # Check each actual co-ordinate and motion colour after rebuilding. UV/normal splits can reorder points.
    before=r['source'];after=r['dest']
    original=unpack(key(before))[1]
    revised=unpack(key(after))[1]
    displ=np.memmap(r['file'],'f','r').reshape(-1,3) if r['file']else None
    matched=[];cursor=0
    for i,a in enumerate(original):
        v,mask=fitted(r,i,a)
        if displ is not None:
            v=v.astype(float)+displ[cursor:cursor+len(v)]
            cursor+=len(v)
        dest=revised[i]['v']
        color=red(after,i)
        # Preserve motion even at overlapping fasteners with different masks.
        co=np.c_[v,mask*4.]
        newco=np.c_[dest,color*4.]
        distance,j=cKDTree(co).query(newco,workers=2)
        bad=distance>.0015
        matched.append(dict(vertices=len(dest),original_vertices=len(a['v']),source_points=len(v),max_delta=float(distance.max()),unmatched=int(bad.sum()),
            mask_span=[float(color.min()),float(color.max())],source_mask=[float(mask.min()),float(mask.max())]))
    if displ is not None and cursor!=len(displ):raise RuntimeError(r['id'])
    return matched
def count_errors(q):
    return [(i,v)for i,row in enumerate(q['lods'])for v in ['degenerate','invalid_normals','invalid_bones','unbound','null_slots','empty','nonfinite']if (not row['finite'] if v=='nonfinite' else not row['triangles'] if v=='empty'else row[v])]
def inspect(ver,actual):
    baseline=read(art/'Before/metrics.json')
    outputs=aliases();materials=read(ac/'R1/surfaces.json') if (ac/'R1/surfaces.json').exists()else {}
    measured=cache/'transfers.json'
    comparisons=read(measured)if measured.exists()else {}
    problems=[];proof={};old_map=collections.defaultdict(list)
    for i,r in enumerate(outputs):
        k=key(r['dest'])
        if k not in actual:continue
        a=baseline[r['source_key']];q=actual[k]
        issue=count_errors(q)
        if q['type']!=a['type']or q['skeleton']!=a['skeleton']:issue.append('skeleton/type')
        if len(q['lods'])<len(a['lods']):issue.append('lost LOD')
        expected=copy.deepcopy(a['materials'])
        if r['kind'].endswith('Harness'):
            surf=materials[expected[2]['asset']]['ref']
            expected[2].update(asset=surf,parent=surf)
        if q['materials']!=expected:issue.append('material routes')
        if r['skin']and len(q['lods'])>=len(a['lods']):
            if k not in comparisons or comparisons[k]['sha']!=q['sha256']:
                comparisons[k]=dict(sha=q['sha256'],lods=matching(r))
                if i%8==0:save(measured,comparisons)
            motion=comparisons[k]['lods']
            if sum(t['unmatched']for t in motion):issue.append('vertex or CPD drift')
        else:motion=[]
        if q['lods'][0]['triangles']<a['lods'][0]['triangles']*.975:issue.append('unexpected reduction')
        if issue:
            problems.append([r['id'],issue]);print('CARRY_INSPECT',r['id'],issue,flush=True)
        proof[k]=dict(source=r['source'],target=r['dest'],source_hash=a['sha256'],sha256=q['sha256'],role=r['kind'],rig=r.get('sex'),items=r['item'],groups=r.get('sets',[]),prior=a['lods'],result=q['lods'],motion=motion,issues=issue)
        old_map[r['source_key']].append(k)
        if i%25==0:print('motion',i,flush=True)
    save(measured,comparisons)
    if ver in ('After','Far','Finish','Seat','Holster'):
        if len(proof)!=len(outputs):problems.append(['missing packages',len(outputs)-len(proof)])
        for k,q in actual.items():
            if k not in proof and count_errors(q):problems.append([q['ref'],count_errors(q)])
    rows=[]
    for r in read(ac/'Before/ledger.json'):
        linked=old_map.get(r['key'],[])
        if linked:rows.append(dict(index=r['index'],key=r['key'],ref=r['ref'],input_hash=r['sha256'],lods=r['levels'],outputs=linked))
    save(art/ver/'audit.json',dict(original_entries=len(rows),jobs=len(proof),errors=problems,ledger=rows,details=proof))
    print('CARRY_INSPECT',len(rows),'original',len(proof),'results',len(problems),'flagged',flush=True)
    return problems
if __name__=='__main__':
    ver=sys.argv[1]
    actual=ground(ver)
    if ver!='Before':inspect(ver,actual)
