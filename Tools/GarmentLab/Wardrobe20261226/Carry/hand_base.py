"""Wardrobe final retention pass. Names and digests come from the active 2026-12-27 publication."""
from carry import *
import shutil
old=ac/'Close27'
root=ac/'Hand27'
pictures=art/'Hand27'
hand=cache/'Hand27'
src=author/'Hand27'
def name_id(keyname):
    sex=next(x for x in rigs if '_'+x+'_' in keyname)
    group=next(g for g in sets if keyname.endswith('_'+g['id']))
    item={'Pathfinder':bags[4],'Special':bags[6],'Simple':bags[3]}[keyname.split('_')[2]]
    return sex,group,item
def snapshot27():
    from metrics import unpack
    import numpy as np
    last=read(old/'decision.json');final=read(art/'Close27/final.json')['meshes']
    active=table('player_body');items=table('items');mo=table('modular_outfits')
    assert roster()==sets
    native=contact_map('Close27')
    jobs={}
    for k,q in sorted(last.items(),key=lambda pair:pair[1]['path'].split('/')[-1]):
        if q['publish']:continue
        path=q['path'];label=path.split('/')[-1]
        sex,g,item=name_id(label)
        s=g['pieces'][1]
        ref,cargo=packref(active,sex,item,s)
        assert native[sex,item,s]['harness']==ref and ref.split('.')[0]==path
        jobs[k]=dict(kind='web',name=label,sex=sex,group=g['id'],shirt=s,item=item,cargo=cargo,code=g['id']+'_'+sex+'_'+item)
    assert len(jobs)==14
    all_items=[p for g in sets for p in g['pieces']]+belts+bags+refset['tack']
    shared={k for k,v in final.items() if any(r.get('world_mesh','').split('.')[0]==v['ref']for r in items.values())}
    displays={}
    for it in all_items:
        dto=items[it];pack=active['outfits'].get(it,{})
        ref=dto.get('ue_equipment_icon_mesh')or pack.get('inventory_static_mesh') or pack.get('world_static_mesh')
        if not ref:continue
        k=key(ref);rec=final[k]
        role='shared_pickup'if k in shared else 'nanite'if rec['nanite']else 'display'
        displays[k]=dict(kind=role,item=it,ref=ref,name=dto['name'],lods=[a['tris']for a in rec['lods']])
        if role!='display':continue
        v=unpack(k,True)[1]['v'].astype(float)
        center=(v.min(0)+v.max(0))*.5
        angle=[float(dto.get('ue_icon_'+a,b))for a,b in [('pitch',0),('yaw',-90),('roll',0)]]
        jobs[k]=dict(kind='display',name=ref.split('/')[-1].split('.')[0],item=it,code=it,center=center.tolist(),extent=(np.ptp(v,axis=0)*.5).tolist(),angle=angle)
    for k,r in jobs.items():
        record=final[k];p=record['ref'];f=disk(p)
        assert record['sha256']==sha(f),p
        assert read(work/'Mesh'/(k+'.json'))['sha256']==record['sha256']
        assert (work/'Mesh'/(k+'.bin')).exists()
        backup=root/'Before'/k/(record['sha256']+'.uasset')
        backup.parent.mkdir(exist_ok=True,parents=True)
        if not backup.exists():shutil.copyfile(f,backup)
        assert sha(backup)==record['sha256']
        r.update(ref=p,source=record['sha256'],backup=str(backup),bytes=f.stat().st_size,title=items[r['item']]['name'],original=record)
    assert len(jobs)==32
    for path in [pictures,hand,src]:path.mkdir(parents=True,exist_ok=True)
    for label in ('Hand27Before','Hand27After'):
        snap=ac/label
        for n in ('player_body','modular_outfits','items'):
            s=table(n)
            if (snap/(n+'.json')).exists():assert s==read(snap/(n+'.json'))
            else:save(snap/(n+'.json'),s)
        save(snap/'inventory.json',read(ac/'Contact27/inventory.json'))
        save(art/label/'native_contacts.json',read(art/'Close27/native_contacts.json'))
    save(root/'jobs.json',jobs)
    save(root/'display_classification.json',displays)
    save(hand/'jobs.json',jobs)
    print('HAND27_PLAN',len(jobs),collections.Counter(r['kind']for r in displays.values()))
if __name__=='__main__':snapshot27()
