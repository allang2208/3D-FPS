"""Inventory the current Jason/Kaitlin appearance routes and the retained V10 carriers."""
from manifest import *
from collections import Counter,defaultdict
def snapshot():
    cfg=load(P/'Content/ColdSteelData/modular_outfits.json')
    inv=load(D/'Closeout7/inventory.json')['meshes']
    previous={r['path']:k for k,r in inv.items()}
    routes=defaultdict(list)
    for who,src in [('jason',cfg),('kaitlin',cfg['body_variants']['kaitlin'])]:
        for leader,prof in src['profiles'].items():
            rig=prof.get('rig_profile')
            if rig in ('Jason','Kaitlin','Body') or not rig:continue
            def add(q,usage):
                if q:
                    ref=(who,rig,usage)
                    if ref not in routes[q.split('.')[0]]:routes[q.split('.')[0]].append(ref)
            add(leader,'source')
            for n in ('base','native_bare_skin','bare_arms_candidate'):add(prof.get(n),n)
            for code,item in src['items'].items():
                if item.get('part')!='gloves':continue
                if item.get('first_person_mode')=='source_arms':
                    add(prof.get('original_gloved_arms'),code);continue
                add(item.get('skin_meshes',{}).get(rig),code+'-skin')
                if not item.get('glove_in_base')or prof.get('separate_gloves'):
                    add(item.get('rig_meshes',{}).get(rig)if 'rig_meshes'in item else prof.get('gloves'),code)
    for q in load(S.parents[1]/'source_index.json')['targets']:routes[q.split('.')[0]]
    for q in previous:routes[q]
    out={}
    for q,uses in routes.items():
        assert q.startswith('/Game/')
        p=P/'Content'/(q[6:]+'.uasset')
        k=previous.get(q,hashlib.sha256(q.encode()).hexdigest()[:12])
        out[k]=dict(path=q,route=uses,role=inv[k]['role'] if k in inv else 'added',exists=p.is_file())
    assert len(routes)==len(out)
    return out
if __name__=='__main__':
    data=snapshot()
    print(Counter((v['role'],v['exists'])for v in data.values()))
    for k,r in data.items():
        if r['role']=='added'or not r['exists']:print(r['exists'],r['path'],r['route'][:1])
    save(S/'roster.json',data)
    for mode in ['added','all']:
        rows=[k+' '+r['path']for k,r in data.items() if r['exists']and(mode=='all'or r['role']=='added')]
        (S/(mode+'.txt')).write_text('\n'.join(rows)+'\n','utf-8')
