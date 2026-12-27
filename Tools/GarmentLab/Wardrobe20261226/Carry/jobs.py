from carry import *
ledger=read(ac/'Before/ledger.json')
before=read(ac/'Before/inventory.json')
beltdir='/Game/Characters/ModularOutfit20260924/BeltAtelier20261216/Carry20261226'
bagdir='/Game/Characters/BackpackFit20261024/Carry20261226'
def order(recipe,ver):
    r=dict(recipe)
    m=read(work/'Mesh'/(r['source_key']+'.json'))
    skin=m['type']=='SkeletalMesh'
    root=beltdir if r['item'] in belts else bagdir
    name=('SK_' if skin else 'SM_')+r['id']
    path='/'.join([root,ver,r['kind'],name])
    r.update(skin=skin,dest=path+'.'+name)
    return r
def others():
    active={key(ref)for row in before['rows']for ref in row['selected']if ref}
    extra=next((k,a)for k,a in before['assets'].items()if a['ref'].endswith('/SM_LeatherQuiverBelt'))
    k,a=extra
    yield dict(kind='Companions',item=belts[3],id='Carry_SM_LeatherQuiverBelt',source=a['ref'],source_key=k,sha256=a['sha256'],file='',patch='')
    for r in ledger:
        k=r['key']
        if k in active and not r['ref'].endswith('SM_SimpleSlingPouch'):continue
        item=next(x for x in belts+bags if any(x in p for p in r['paths']))
        yield dict(kind='Companions',item=item,id='Carry_'+r['ref'].split('/')[-1],source=r['ref'],source_key=k,sha256=r['sha256'],file='',patch='',levels=r['levels'])
def build(ver):
    extras=list(others())
    files=sorted((author/'Recipes').glob('*.json'))
    plans=[read(f) for f in files]+extras
    if ver=='R1'and (ac/ver/'aux.json').exists():
        fits=read(ac/ver/'aux.json')
        remove={r['source_key']for r in fits}
        plans=[r for r in plans if r['source_key']not in remove]+fits
    if ver=='Pilot':
        plans=[r for r in plans if r['id']in ['Melee_Jason_steel_chainmail','Carry_SK_Kaitlin_portable_backpack_bare','Carry_SM_MeleeCombatBelt','Carry_SM_PathfinderBackpack']]
        assert len(plans)==4
    rows=[order(r,ver) for r in plans]
    assert len(rows)==len({r['dest']for r in rows})
    save(ac/ver/'jobs.json',rows)
    print(ver,collections.Counter(q['kind']for q in rows),len(ids-{r['source_key'] for r in rows}),'outstanding original rows')
if __name__=='__main__':build(sys.argv[1])
