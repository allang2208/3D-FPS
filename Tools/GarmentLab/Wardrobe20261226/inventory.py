"""Capture actual package references once per revision. Never mutate input packages."""
from base import *
import re,collections
def rigged(a,sex):return a if sex=='Jason' else a['body_variants']['kaitlin']
def key(ref):return hashlib.sha256(ref.split('.')[0].encode()).hexdigest()[:20]
def expand(node,path=''):
    if isinstance(node,dict):
        for k,x in node.items():yield from expand(x,path+'/'+k)
    elif isinstance(node,list):
        for i,x in enumerate(node):yield from expand(x,path+'/'+str(i))
    elif isinstance(node,str) and node.startswith('/Game/') and node.split('.')[0].split('/')[-1].lower().startswith(('sm_','sk_','skm_','skeletal','staticmesh')):
        yield path,node
def outfit(m,b,sex,g):
    it=m['items']
    hat,s,p,h,f=g['pieces']
    a=b['head_equipment'][hat]
    pants=it[p].get('shoe_fit_meshes',{}).get(f,{}).get(sex) or it[p]['rig_meshes'][sex]
    dto=it[s]
    fitted=dto.get('pants_mesh_fit_meshes',{}).get(pants) or dto.get('pants_fit_meshes',{}).get(p) or dto
    shirt=fitted['rig_meshes'][sex]
    return dict(head=a.get('static_mesh') or a.get('skeletal_mesh'),shirt=shirt,owner=fitted.get('owner_body_meshes',{}).get(sex,shirt),pants=pants,gloves=it[h]['rig_meshes'][sex],boots=it[f]['rig_meshes'][sex])
def generate(version):
    root=batch/version
    root.mkdir(exist_ok=True,parents=True)
    for k in ['modular_outfits','player_body','items','tailoring-recipes']+[x.lower()+'-designs' for x in families]:
        a=DATA/(k+'.json')
        if not (root/a.name).is_file():(root/a.name).write_bytes(a.read_bytes())
    cfg=lambda k:read(root/(k+'.json'))
    items=cfg('items')
    sets=[dict(g,family=f) for f in families for g in cfg(f.lower()+'-designs')['sets']]
    belts=[d for f in families if (d:=cfg(f.lower()+'-designs').get('belt'))]
    pieces=[p for g in sets for p in g['pieces']]
    bags=list(cfg('player_body')['outfits'])
    tack=[k for k,v in items.items() if v.get('armorSet')=='east_gate_cavalry']
    refs=collections.defaultdict(list)
    def add(route,ref):
        if not ref:raise ValueError(route)
        refs[ref.split('.')[0]].append(route)
    out={}
    for sex in ('Jason','Kaitlin'):
        mo=rigged(cfg('modular_outfits'),sex)
        b=rigged(cfg('player_body'),sex)
        out[sex]={}
        add(sex+'/body',b['body_mesh'])
        add(sex+'/face',b['heads'][b['default_head']]['mesh'])
        for g in sorted(sets,key=lambda g:g['id']!='st6_tactical'):
            wear=outfit(mo,b,sex,g)
            for q,r in wear.items():add(sex+'/'+g['id']+'/'+q,r)
            out[sex][g['id']]=wear
        rigs=sorted({v['rig_profile'] for v in mo['profiles'].values()}-{sex})
        for g in sets:
            for n in (1,3):
                block=mo['items'][g['pieces'][n]]['rig_meshes']
                for r in rigs:add(sex+'/'+g['id']+'/FP/'+r+'/'+('shirt' if n==1 else 'gloves'),block.get(r))
        for k in pieces+belts+bags:
            node=mo['items'].get(k) or b['head_equipment'].get(k) or b['outfits'][k]
            for q,r in expand(node):add(sex+'/'+k+q,r)
        for driver,profile in mo['profiles'].items():
            for k in ['base','native_bare_skin']:
                if profile.get(k):add(sex+'/skin/'+profile['rig_profile']+'/'+k,profile[k])
    for k in pieces+belts+bags+tack:
        for q,r in expand(items[k]):add('item/'+k+q,r)
    riding=(P/'Source/FPSGAME/Movement/StableRidingHorse.cpp').read_text(encoding='utf-8-sig')
    for r in re.findall(r'"(/Game/[^"]+?/SK_(?:StableWarhorse|Tack_[^"]+))"',riding):add('horse/'+r.split('/')[-1].split('.')[0],r)
    result=dict(sets=sets,belts=belts,bags=bags,tack=tack,rigs=rigs,wear=out,assets={})
    for ref,a in refs.items():
        file=disk(ref)
        result['assets'][key(ref)]=dict(ref=ref,routes=a,sha256=sha(file) if file.is_file() else None)
    missing=[r['ref'] for r in result['assets'].values() if not r['sha256']]
    print(len(sets),len(pieces),len(belts),len(bags),len(tack),len(rigs),len(refs),'packages',sum(map(len,refs.values())),'bindings. Missing',len(missing),missing[:8])
    path=root/'inventory.json'
    if path.exists() and result!=read(path):raise RuntimeError('Captured inputs changed. Start a new named revision.')
    save(path,result)
if __name__=='__main__':generate(sys.argv[1])
