"""Compare serialized property records with each host-specific interface. This is not a gameplay acceptance run."""
from inventory import *
from math import dist
from itertools import product
from foregrips import supported_rules
def validate():
    d=load(TEMP/'matrix.json')
    src=load(TEMP/'serialized.json')
    check(not src['errors'],'malformed serialized property record')
    mesh=src['properties'];case={}
    def props(x):
        return mesh[x.split('.')[0]]
    def base(q):
        return load(DATA/(q+'-modules.json'))
    variants={code:base(n)for code,n in {'SHD':'wooden-buckler','KUK':'kukri','DAG':'crystal-dagger','AXE':'tactical-hatchet'}.items()}
    for cid,v in d['options'].items():
        host,sl,id=cid.split('/')
        entry={}
        aset={p:mesh[p]for p in v['resources']if p in mesh}
        entry['meshes']=list(aset)
        entry['relatedOrderedCases']=v['orderedCases']
        if cid in src['tactical']:entry['emitter']=src['tactical'][cid]
        if sl=='reload_device':
            check(len(aset)==2 and all('SeatInCylinder'in r['sockets']for r in aset.values()),cid)
            entry['seats']={p:x['sockets']['SeatInCylinder']for p,x in aset.items()}
        if sl=='muzzle':
            if id.startswith('dw715_'):
                entry['localTipCm']={'dw715_muzzle_brake':3.4,'dw715_compact_compensator':1.95,'dw715_target_muzzle_weight':1.17}[id]
                entry['tipSource']='DanWesson715FittedParts.h / MuzzleTip'
            else:
                p,=aset.values()
                vect=p['sockets']
                entry['axisCm']=dist(vect['AimGuide'],vect['Muzzle'])
                check(entry['axisCm']>0,cid)
        if sl=='optic' and id!='thermal_scope':
            args=[]
            for p,x in aset.items():
                a=x['sockets']
                if {'SightFront','SightRear','SightUp'}<=set(a):
                    length=dist(a['SightFront'],a['SightRear'])
                    up=dist(a['SightRear'],a['SightUp'])
                    check(min(length,up)>0,p)
                    args.append([p,length,up])
                elif id=='dw715_handgun_scope_2x'and {'MountForward','MountUp','AimCenter'}<=set(a):args.append([p,'native mount'])
            check(args,cid)
            entry['sightBasis']=args
        if host in variants:
            obj=variants[host];m=v['installation'];root=obj['slots'][obj['root_slot']]
            if m.get('surface_materials'):
                entry['targets']={}
                for key,val in root.items():
                    target=val['mesh'].split('.')[0]
                    available=props(target)['slots'] if target in mesh else val['material_slot_names']
                    bound=sorted(set(m['surface_materials'])&set(available))
                    check(bound,(cid,target,available))
                    entry['targets'][key]=dict(mesh=target,matchedSlots=bound)
            elif m.get('hidden'):
                check(id=='no_lanyard'and sl=='lanyard',cid);entry['hidden']=True
            else:
                choices=m.get('mesh_by_blade',{'default':m.get('mesh')})
                if 'mesh_by_blade'in m:check(set(root)==set(choices),cid)
                for p in choices.values():
                    expected=set(m.get('material_slot_names',[]))|set(m.get('materials',{}))
                    check(expected<=set(props(p)['slots']),(cid,expected-set(props(p)['slots'])))
                entry['variants']=len(choices)
        case[cid]=entry
    check(len(src['tactical'])==18,'device seat count')
    for name,rows in variants.items():
        for p in walk(rows):
            if 'SM_' in p and not path(p).is_file():raise ValueError((name,p))
    src.update(cases=case,foregrip=supported_rules(d))
    print('records',len(case),'mounts',len(src['tactical']),'slots',sum(len(r['slots'])for r in mesh.values()))
    save(OUT/'PackageSeats.json',src)
if __name__=='__main__':validate()
