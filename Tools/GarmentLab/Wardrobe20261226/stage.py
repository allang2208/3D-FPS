"""Stage only the exact bindings being revised. Reuse the previous camera inputs for all other roles."""
from inventory import *
import copy
def arms(doc,saved):
    roster_by_id={g['id']:g for g in roster()}
    geo=read(source/'SleeveR1/Retopo.json')
    records=[s for s in saved.values() if 'rig'in s]
    if len(records)!=len(geo):raise RuntimeError(('incomplete import',len(records),len(geo)))
    for row in records:
        item=roster_by_id[row['group']]['pieces'][1]
        rig=row['rig'].removesuffix('_Kaitlin')
        n=0
        for sex in ('Jason','Kaitlin'):
            routes=rigged(doc,sex)['items'][item]['rig_meshes']
            if routes.get(rig)==row['source']:
                routes[rig]=row['path']
                n+=1
        if not n:raise RuntimeError('Unknown source '+row['source'])
def replace_value(d,mapping):
    if isinstance(d,dict):
        return {mapping.get(k,k):replace_value(v,mapping)for k,v in d.items()}
    if isinstance(d,list):return [replace_value(v,mapping) for v in d]
    if isinstance(d,str):return mapping.get(d,d)
    return d
def swap_world(doc,pb,saved):
    mapping={v['source']:v['path']for v in saved.values() if v.get('change')=='world'}
    roles=roster()
    pieces={k for g in roles for k in g['pieces']}
    for sex in ('Jason','Kaitlin'):
        m=rigged(doc,sex)['items']
        b=rigged(pb,sex)
        for k in pieces:
            if k in m:m[k]=replace_value(m[k],mapping)
            if k in b['head_equipment']:b['head_equipment'][k]=replace_value(b['head_equipment'][k],mapping)
        for k,v in m.items():
            for field in ('pants_mesh_fit_meshes','underlayer_meshes'):
                pairs=v.get(field,{})
                for old,new in mapping.items():
                    if old in pairs and new not in pairs:pairs[new]=copy.deepcopy(pairs[old])
def stage(ver,src,parts):
    root=batch/ver
    d=read(batch/src/'modular_outfits.json')
    pb=read(batch/src/'player_body.json')
    for part in parts:
        saved=read(batch/part/'saved.json')
        for ref,v in saved.items():
            if sha(disk(ref))!=v['sha256']:raise RuntimeError('Changed '+ref)
        if part.startswith('Sleeve'):arms(d,saved)
        else:swap_world(d,pb,saved)
    for name,data in [('modular_outfits',d),('player_body',pb)]:
        f=root/(name+'.json')
        if f.exists() and read(f)!=data:raise RuntimeError('Conflicting version '+str(f))
        if not f.exists():save(f,data)
    generate(ver)
if __name__=='__main__':stage(sys.argv[1],sys.argv[2],sys.argv[3:])
