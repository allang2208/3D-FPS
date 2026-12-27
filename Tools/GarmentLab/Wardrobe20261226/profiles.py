"""Keep source section masks and the canonical Kaitlin view skin for each arm family."""
from base import *
from copy import deepcopy
path=DATA/'modular_outfits.json'
raw=path.read_bytes()
data=json.loads(raw)
old=read(batch/'Before'/path.name)
male=old['profiles']
female=old['body_variants']['kaitlin']['profiles']
new=data['body_variants']['kaitlin']['profiles']
report={}
for driver,p in male.items():
    rig=p['rig_profile']
    if driver in female or rig=='Jason':continue
    if data['profiles'].get(driver)!=p:raise RuntimeError('Driver definition changed '+driver)
    if not disk(driver).exists():raise ValueError(driver)
    if rig not in ('M4','M1911','M1911_l','M1911_r','Body'):raise ValueError(rig)
    entry=deepcopy(p)
    if rig!='Body':
        skins={v['native_bare_skin'] for x,v in female.items() if v['rig_profile']==rig and male[x]['native_bare_skin']==p['native_bare_skin']}
        if len(skins)!=1:raise RuntimeError(str(skins))
        skin=skins.pop()
        entry.update(native_bare_skin=skin,base=skin,bare_arms_candidate=skin,native_bare_arms=False)
    # Body is the legacy Manny driver. Its own neutral binding is needed, not a female world/body swap.
    for v in (entry['native_bare_skin'],entry['base']):
        if not disk(v).is_file():raise RuntimeError(v)
    if driver in new and new[driver]!=entry:raise RuntimeError('Concurrent profile change '+driver)
    new[driver]=entry
    report[driver]=entry
if len(report)!=19:raise RuntimeError('Unexpected route count')
snapshot(path,'ProfileFix')
commit_json(path,raw,data)
saved=table('modular_outfits')['body_variants']['kaitlin']['profiles']
assert all(saved[k]==v for k,v in report.items()) and all(v['rig_profile']=='Jason' or x in saved for x,v in male.items())
save(batch/'ArmsRoutes.json',dict(added=report,rigs=sorted({v['rig_profile'] for v in saved.values()}-{'Kaitlin'}),sha256=sha(path)))
print('Added or retained:',len(report),'fitted drivers:',len(saved)-1)
