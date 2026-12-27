"""Current equipment dependencies, including all first-person drivers and chair/horse outfits."""
from carry import *
import inventory
folder=work/'Close27'
def build():
    folder.mkdir(parents=True,exist_ok=True)
    inventory.batch=folder
    run=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    inventory.generate(run)
    idx=read(folder/run/'inventory.json')
    assert idx['sets']==sets and set(idx['rigs'])==set(refset['rigs'])
    pb,m,catalog=[read(folder/run/(k+'.json'))for k in ['player_body','modular_outfits','items']]
    active=idx['assets']
    linked={}
    for path,v in expand(m):
        if '/PriestessGuardSet20261222/'in v and key(v)not in active:
            linked.setdefault(key(v),dict(ref=v.split('.')[0],sha256=sha(disk(v)),routes=[]))['routes'].append(path)
    save(folder/'linked.json',linked)
    actual=references(pb,m,catalog)
    carry=read(ac/'Contact27/inventory.json')['assets']
    for k,r in actual.items():
        if k not in active:active[k]=dict(ref=r['ref'],routes=[],sha256=sha(disk(r['ref'])))
        active[k]['uses']=r['paths']
    updates=read(ac/'Contact27/saved_assets.json')
    released={k:q['sha256'] for k,q in refset['assets'].items()}
    released.update({k:q['sha256'] for k,q in carry.items()})
    released.update({key(r['dest']):r['saved'] for r in updates.values()})
    old=read(ac/'After/inventory.json')['assets']
    expected=(set(refset['assets'])-set(read(ac/'Before/inventory.json')['assets'])-set(q['source_key']for q in updates.values()))|set(carry)|set(key(q['dest'])for q in updates.values())
    changed=[]
    for k,r in active.items():
        f=disk(r['ref'])
        assert f.is_file() and r['sha256']
        r['size']=f.stat().st_size
        r['type']=read(work/'Mesh'/(k+'.json'))['type']if (work/'Mesh'/(k+'.json')).exists()else 'unknown'
        if r['sha256']!=released.get(k):changed.append(r['ref'])
    print('total',len(active),'types',collections.Counter(q['type']for q in active.values()),'carry',len(actual),'diff',len(set(actual)^set(carry)),'different',len(changed),changed[:3],'removed',len(expected-set(active)))
    save(folder/'manifest.json',dict(run=run,sets=sets,rigs=idx['rigs'],wear=idx['wear'],assets=active,changed=changed,removed=[refset['assets'].get(k,{}).get('ref',k)for k in expected-set(active)]))
if __name__=='__main__':build()
