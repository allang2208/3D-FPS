"""Add missing profile aliases without rewriting the existing catalog."""
from snapshot import *
from copy import deepcopy
cfg=live/'ColdSteelData/modular_outfits.json'
raw=cfg.read_bytes()
catalog=json.loads(raw)
profiles=catalog['body_variants']['kaitlin']['profiles']
audit=json.loads((job/'readback.json').read_text())
templates={v['rig_profile']:v for k,v in profiles.items() if k.startswith('/Game/Weapons/PitViper2011/Integrated20261002/')}
added={}
for path,v in catalog['profiles'].items():
    if not path.startswith(('/Game/Weapons/PistolFamily/R3/','/Game/Weapons/DesertEagle/R13/')):continue
    mesh=audit['meshes'][path.split('.')[0][6:]+'.uasset']
    ids=[i for i,s in enumerate(mesh['slots']) if 'manny' in s.lower()]
    if ids!=v['hide_source_materials'] or len(ids)!=3:raise ValueError(path)
    rig=v['rig_profile']
    rule=deepcopy(templates[rig])
    rule['hide_source_materials']=ids
    if path in profiles:
        if rule!=profiles[path]:raise ValueError('Changed existing mapping '+path)
        continue
    for key in ('base','native_bare_skin','shirt','gloves','original_gloved_arms'):
        if rule.get(key) and not (live/(rule[key].split('.')[0][6:]+'.uasset')).exists():raise FileNotFoundError(rule[key])
    added[path]=rule
if added:
    if cfg.resolve().parent!=(live/'ColdSteelData').resolve():raise RuntimeError('unexpected location')
    before=job/'Before/modular_outfits.json'
    if before.read_bytes()!=raw:raise RuntimeError('Concurrent catalog edit')
    eol=b'\r\n' if b'\r\n' in raw else b'\n'
    marker=eol+b'      }'+eol+b'    }'+eol+b'  }'+eol+b'}'
    idx=raw.rindex(marker)
    patch=eol.join(b'      '+l.encode() for l in json.dumps(added,indent=2,ensure_ascii=False).splitlines()[1:-1])
    after=raw[:idx]+b','+eol+patch+raw[idx:]
    profiles.update(added)
    if json.loads(after)!=catalog:raise ValueError('Catalog changed outside the requested aliases')
    pending=cfg.with_name('modular_outfits.pistolnet.tmp')
    with pending.open('xb') as f:f.write(after)
    if cfg.read_bytes()!=raw:raise RuntimeError('Concurrent update')
    os.replace(pending,cfg)
    (job/'outfits.json').write_text(json.dumps(added,indent=2))
print('New Kaitlin bindings',len(added))
