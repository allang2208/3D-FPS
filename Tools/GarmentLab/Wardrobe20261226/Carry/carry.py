"""Accessory inputs and owned revisions under the wardrobe feature."""
import sys,os,json,hashlib,copy,collections
from pathlib import Path
tools=Path(__file__).resolve().parent
sys.path.insert(0,str(tools.parent))
from inventory import *
ac=batch/'Carry'
art=review/'Carry'
cache=work/'Carry'
author=source/'Carry'
freeze=batch/'Release'
refset=read(freeze/'inventory.json')
target=read(review/'Release/report.json')['untouched_accessories']
ids={key(s)for s in target}
assert len(ids)==len(target)==151
rigs=['Jason','Kaitlin']
sets=refset['sets']
belts=refset['belts']+['ue_leather_quiver_belt']
bags=refset['bags']
def read3(ver):
    return [read(ac/ver/(k+'.json'))for k in ['player_body','modular_outfits','items']]
def route(m,sex,item,shirt,pants=''):
    o=rigged(m,sex)['items'][item]
    return o.get('shirt_fit_meshes',{}).get(shirt) or o.get('pants_fit_meshes',{}).get(pants) or o
def beltref(m,sex,item,shirt,pants='',owner=False):
    picked=route(m,sex,item,shirt,pants)
    return (picked.get('owner_body_meshes',{}).get(sex)if owner else '')or picked['rig_meshes'][sex]
def packref(pb,sex,item,shirt):
    d=rigged(pb,sex)['outfits'][item]
    m=d['world_mesh_by_shirt'][shirt]if shirt else d['world_mesh']
    r=d.get('rigid_pack',{})
    return [m,r.get('mesh_by_shirt',{}).get(shirt) or r.get('mesh')]
def contact_map(ver):
    native=read(art/ver/'native_contacts.json')
    return {(r['rig'].capitalize(),r['item'],r['shirt']):r for r in native['cases']}
def references(pb,mo,catalog):
    output={}
    def add(ref,parts):
        if not ref or not ref.startswith('/Game/'):return
        k=key(ref)
        output.setdefault(k,dict(ref=ref.split('.')[0],paths=[]))['paths'].append(parts)
    def walk(node,parts):
        if isinstance(node,dict):
            for n,v in node.items():walk(v,parts+[n])
        elif isinstance(node,str)and node.startswith('/Game/')and node.rsplit('/',1)[-1].startswith(('SM_','SK_','SKM_')):add(node,parts)
    for sex in rigs:
        pre=[] if sex=='Jason' else ['body_variants','kaitlin']
        for a in belts:walk(rigged(mo,sex)['items'][a],['modular_outfits']+pre+['items',a])
        for a in bags:walk(rigged(pb,sex)['outfits'][a],['player_body']+pre+['outfits',a])
    for a in belts+bags:walk(catalog[a],['items',a])
    return output
def inventory(ver):
    root=ac/ver
    pb,m,items=read3(ver)
    refs=references(pb,m,items)
    for k,a in refs.items():
        f=disk(a['ref'])
        if not f.is_file():raise ValueError(f)
        a.update(sha256=sha(f),size=f.stat().st_size)
    rows=[]
    for sex in rigs:
        q=rigged(m,sex);body=rigged(pb,sex)
        for g in sets:
            s=g['pieces'][1];p=g['pieces'][2]
            wear=outfit(q,body,sex,g)
            under=q['items'][s].get('underlayer_meshes',{})
            for part in ('pants','boots'):wear[part]=under.get(wear[part],wear[part])
            for item in belts+bags:
                if item in belts:
                    selected=[beltref(m,sex,item,s,p),beltref(m,sex,item,s,p,True)]
                else:selected=packref(pb,sex,item,s)
                for ref in selected:
                    if ref:assert key(ref)in refs
                rows.append(dict(rig=sex,group=g['id'],shirt=s,item=item,wear=wear,selected=selected))
    if len(rows)!=286 or len(set((r['rig'],r['group'],r['item']) for r in rows))!=286:raise ValueError('pair coverage')
    save(root/'inventory.json',dict(assets=refs,rows=rows,belts=belts,bags=bags))
    print(ver,len(refs),'mesh packages',sum(len(v['paths'])for v in refs.values()),'mesh paths',len(rows),'wear cases')
    return refs
def snapshot_inputs():
    for k in ['modular_outfits','player_body','items']:
        d=ac/'Before'/(k+'.json');d.parent.mkdir(exist_ok=True,parents=True)
        if not d.exists():d.write_bytes((DATA/d.name).read_bytes())
    doc=read3('Before')
    assert roster()==sets and set(bags)=={k for k,v in doc[2].items()if v.get('equipSlot')=='backpack'}
    assert set(belts)=={k for k,v in doc[2].items()if v.get('equipSlot')=='belt'}
    refs=inventory('Before')
    assert all(k in refs and refs[k]['sha256']==refset['assets'][k]['sha256']for k in ids)
    for k in ids:
        assert (work/'Mesh'/(k+'.bin')).exists()and read(work/'Mesh'/(k+'.json'))['sha256']==refs[k]['sha256']
    archive=read(review/'Release/metrics.json')
    total=sum(refs[k]['size']for k in ids)
    save(ac/'Before/ledger.json',[dict(index=i+1,key=key(s),**refs[key(s)],levels=archive[key(s)]['lods'])for i,s in enumerate(target)])
    print('original 151 digests matched',total,'bytes; extra mesh reads',len(set(refs)-set(refset['assets'])))
if __name__=='__main__':snapshot_inputs()
