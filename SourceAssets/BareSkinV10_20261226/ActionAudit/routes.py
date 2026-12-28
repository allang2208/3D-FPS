"""Resolve native primary, sibling weapon and follower paths independently of clip naming."""
from scan import *
import re
config=load(P/'Content/ColdSteelData/modular_outfits.json')
# Families whose barrels share the same native pose stream on equip.
siblings=[['56a5bcfd1c23','37d23873ea8c','61ead3070c9d'],['3384fcb82a9e','21f70fa6e3ff','5a03937c05b6'],
          ['4ebf03215f85','8c17f38f1f81','cd8346fdfcf1'],['f0dd0b4a286f','4807ac34b527','304154337e2d'],
          ['e0cb48da41c7','f1d67634beea','975c8f551161'],['c7c7bd93ebfa','cd46386e5591','fe3fb4d7e8c0'],
          ['bd9cd6c23b32','5babd68fb3e1'],['69b456860b97','649a195e95d3'],
          ['4e7638337c51','bd3ff3a8ccd5'],['8cabb5151bac','6d09000e4e38']]
alias={key:other for other in siblings for key in other}
def links(main):
    pk=mesh_paths[main];obj=pk+'.'+pk.split('/')[-1]
    for source in (config,config['body_variants']['kaitlin']):
        pr=source['profiles'].get(obj)
        if not pr:continue
        for prop in ['base','native_bare_skin','bare_arms_candidate']:
            k=key(pr.get(prop,''))
            if k in mesh_paths:yield k
        for item in source['items'].values():
            k=key(item.get('skin_meshes',{}).get(pr['rig_profile'],''))
            if k in mesh_paths:yield k
def matrix():
    routes=collections.defaultdict(set)
    for k,path in plan():
        for j in alias.get(k,[k]):
            routes[j,j].add(path)
        for j in set(links(k))-{k}:
            routes[j,k].add(path)
    missing=set(mesh_paths)-{k[0] for k in routes}
    for k in sorted(missing):
        sk=settings[k]['bones']
        for j,p in plan():
            if settings[j]['bones']==sk and set(layout[k]['sides'])<=set(layout[j]['sides']):
                routes[k,j].add(p)
    return {k+'_'+j:sorted(rows)for (k,j),rows in routes.items()}
if __name__=='__main__':
    links_all=matrix()
    save(D/'routes.json',links_all)
    print('routes',len(links_all),sum(len(v)for v in links_all.values()))
    print('absent',[(k,mesh_paths[k]) for k in set(mesh_paths)-{p[:12] for p in links_all}])
    src=set();strings=set()
    for folder in (P/'Source/FPSGAME',P/'Config',P/'Content/ColdSteelData'):
        for f in folder.rglob('*'):
            if f.suffix.lower() not in ('.h','.cpp','.inl','.ini','.json') or 'Audit'in f.name or 'Review'in f.name or 'Development' in f.parts:continue
            s=f.read_text('utf-8-sig',errors='ignore')
            src.update(re.findall(r'/Game/[a-zA-Z0-9_/-]+',s))
            strings.update(re.findall(r'\bA_[a-zA-Z0-9_]+',s))
    linked={p for p in seqs if p in src}
    owners=collections.defaultdict(list)
    for f in (P/'Content/Weapons').rglob('DA*.uasset'):
        b=f.read_bytes()[:1024*1024]
        for raw in set(re.findall(rb'/Game/[a-zA-Z0-9_/-]+',b)):
            pk=raw.decode()
            if pk in seqs:owners[pk].append(str(f.relative_to(P/'Content')))
    for n in seqs:
        if not owners[n] and n not in linked:owners[n]=[]
    save(D/'references.json',dict(explicit=sorted(linked),profile_assets=owners))
    print('Direct',len(linked),'data asset',sum(bool(x)for x in owners.values()),'referenced V9', sorted((set(registry['skins'])-set(mesh_paths.values()))&src))
    print('other bodies',sorted((set(registry['models'])-set(registry['skins']))&src)[:10])
