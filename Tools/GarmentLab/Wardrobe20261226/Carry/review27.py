"""Profiles shot just before config publication must use exactly the same bindings and gravity fields."""
from start27 import *
def verify():
    actual=read(deliver/'native_contacts.json')
    if not actual['passed']or 'Frozen settled'in str(actual.get('scope','')):raise RuntimeError('native output pending')
    profiles=read(deliver/'Profiles/cases.json')
    prev=read(stage/'profile_provisional.json')
    old={(r['rig'].capitalize(),r['item'],r['shirt']):r for r in prev['cases']}
    new=contact_map('Contact27')
    keys=['harness','rigid_mesh','rigid_location','rigid_rotation_quat','current_and_previous_wpo']
    diffs={k:[s for s in keys if r.get(s)!=new[k].get(s)]for k,r in old.items()}
    selected={}
    for code,r in profiles.items():
        if r['item']in bags:
            shirt=next(g for g in sets if g['id']==r['group'])['pieces'][1]
            selected[code]=diffs[r['rig'],r['item'],shirt]
    data=dict(count=len(new),new_transforms={'/'.join(k):v for k,v in diffs.items()if v},profiles=selected)
    save(deliver/'confirmed.json',data)
    print('CARRY_NATIVE_COMPARISON',len(new),len(data['new_transforms']),selected)
    return not any(selected.values())
if __name__=='__main__':sys.exit(0 if verify()else 2)
