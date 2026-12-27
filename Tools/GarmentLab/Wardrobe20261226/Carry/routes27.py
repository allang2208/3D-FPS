"""Layer only reloaded, item-scoped changes over the actual first-day publication."""
from start27 import *
from binding import fields,parent,config_transaction
import datetime
tables=('player_body','modular_outfits','items')
def assemble(version,batches):
    body,mo,items=read3('Contact27/Before')
    layers={}
    for batch in batches:
        for tag,r in read(stage/batch/'saved.json').items():
            layers[tag]=r
    for name,r in layers.items():
        sex=r['sex'];it=r['item'];ref=r['source'];dest=r['dest']
        if r['kind']=='Robe':
            part='owner_body_meshes' if name.endswith('owner')else 'rig_meshes'
            holder=rigged(mo,sex)['items'][it][part]
            if holder[sex]!=ref:raise RuntimeError(name)
            holder[sex]=dest
        if r['kind']=='Harness':
            outfit_item=rigged(body,sex)['outfits'][it]
            q=outfit_item['world_mesh_by_shirt']
            for s in r['shirts']:
                if q[s]!=ref:raise RuntimeError((name,s,q[s]))
                q[s]=dest
                if r.get('support'):outfit_item['backpack_motion']['support_by_shirt'][s]=r['support']
        if r['kind']=='Cargo':
            q=rigged(body,sex)['outfits'][it]['rigid_pack']['mesh_by_shirt']
            for s in r['shirts']:
                if q[s]!=ref:raise RuntimeError(name)
                q[s]=dest
        if r['kind']=='Belt':
            for s in r['shirts']:
                selected=route(mo,sex,it,s)
                for part in ('rig_meshes','owner_body_meshes'):
                    if selected[part][sex]not in (ref,dest):raise RuntimeError(name)
                    selected[part][sex]=dest
    dest=ac/version
    proposals={};receipts={}
    for k,cfg in zip(tables,(body,mo,items)):
        original=read(stage/'Before'/(k+'.json'))
        edits=[]
        for p,x,y in fields(original,cfg):
            if k=='items':raise RuntimeError(p)
            bound=k=='player_body'and 'support_by_shirt'in p and p[-1]in ('bounds_min','bounds_max')
            if bound:
                if not (isinstance(y,list)and len(y)==3 and all(abs(t)<250 for t in y)):raise RuntimeError(p)
            elif not isinstance(y,str)or 'Contact27'not in y:raise RuntimeError(p)
            if k=='player_body'and not bound and not any(n in p for n in ['world_mesh_by_shirt','mesh_by_shirt']):raise RuntimeError(p)
            if k=='modular_outfits'and p[-2]not in ('rig_meshes','owner_body_meshes'):raise RuntimeError(p)
            edits.append(dict(field=list(p),old=x,new=y))
        proposals[k]=edits
        save(dest/(k+'.json'),cfg)
    # Geometry and area checks are independent from this preview contact selection.
    preview=read(art/'After/native_contacts.json')
    for q in preview['cases']:
        sex=q['rig'].capitalize()
        ref,cargo=packref(body,sex,q['item'],q['shirt'])
        q['rigid_mesh']=cargo or ''
        q['harness']=ref
    preview['scope']='Frozen settled field, candidate geometry only. Replace with fresh commandlet output after integration.'
    save(art/version/'native_contacts.json',preview)
    save(dest/'proposed.json',proposals)
    save(dest/'applied.json',layers)
    baseline=read(ac/'After/inventory.json')
    docs=references(body,mo,items)
    for k,a in docs.items():
        sig=baseline['assets'].get(k)or {}
        a.update(sha256=sig.get('sha256')or sha(disk(a['ref'])),size=disk(a['ref']).stat().st_size)
    cases=copy.deepcopy(baseline['rows'])
    for r in cases:
        sex=r['rig'];g=next(g for g in sets if g['id']==r['group']);it=r['item'];s=r['shirt']
        if it in bags:r['selected']=packref(body,sex,it,s)
        else:r['selected']=[beltref(mo,sex,it,s,g['pieces'][2],owner)for owner in [False,True]]
        w=outfit(rigged(mo,sex),rigged(body,sex),sex,g)
        for item in ('shirt','owner'):r['wear'][item]=w[item]
    save(dest/'inventory.json',dict(rows=cases,assets=docs,belts=belts,bags=bags))
    print(version,len(layers),'candidates',[(n,len(v))for n,v in proposals.items()])
if __name__=='__main__':assemble(sys.argv[1],sys.argv[2:])
