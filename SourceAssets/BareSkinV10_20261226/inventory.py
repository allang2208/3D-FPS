from paths10 import *
import re
refs=load(W/'refs.json')
o=load(P/'Content/ColdSteelData/modular_outfits.json')
profiles=o['profiles'];kait=o['body_variants']['kaitlin']['profiles']
mesh=[n for n,v in refs.items() if v[0]=='SkeletalMesh']
refs_text=set()
for src in [P/'Source/FPSGAME',P/'Content/ColdSteelData',P/'Config']:
    for p in src.rglob('*'):
        if p.suffix.lower() not in ('.cpp','.h','.inl','.json','.ini') or p.name=='modular_outfits.json':continue
        refs_text.update(re.findall(r"/Game/[a-zA-Z0-9_/-]+",p.read_text('utf-8-sig',errors='ignore')))
active={n for n in mesh if n in refs_text}
for n in mesh:
    if n in active:continue
    if 'DualAkimboMW19_' in n or 'PistolFamily/R3/' in n or '/X13_R2_' in n:active.add(n)
# Include dedicated first-person followers that are assembled by profile or equipment key.
for n in mesh:
    if '/ModularOutfit20260924/' in n or n.endswith('_BareArmsV7') and '/DarkBow' not in n:active.add(n)
    if n in str(o['items']) or n in str(o['body_variants']['kaitlin']['items']):active.add(n)
for branch in [profiles,kait]:
    for n,v in branch.items():
        if n.split('.')[0] in active:
            for field in ['base','bare_arms_candidate','native_bare_skin']:
                pk=v.get(field,'').split('.')[0]
                if pk in mesh:active.add(pk)
print('refs',len(mesh),'covered',len(active),'check dynamic',len(set(mesh)-active))
for n in sorted(set(mesh)-active):print(n)
save(W/'selection.json',dict(active=sorted(active),unused=sorted(set(mesh)-active)))
