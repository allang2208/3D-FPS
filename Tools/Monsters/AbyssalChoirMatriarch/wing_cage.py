"""Author continuous V19 corpse volume from the remapped UE LOD0 surface."""
import sys,os,json,itertools
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'MonsterSoftCorpse'))
import author_cages
root=Path(os.environ['CHOIR_SOURCE'])
folder=root/'Corpse'
author_cages.ROOT=root
author_cages.author(dict(key='Corpse',source='/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Meshes/SK_Choir_V2'))
cage=json.loads((folder/'cage.json').read_text())
skin=json.loads((folder/'surface.bin.skin.json').read_text(encoding='utf-8-sig'))
# Select by anatomical bone weights, not proximity to the ground. A raised
# wing and a planted wing must both lose their ability to prop up the chest.
branches=('shoulder_','elbow_','forewing_','wrist_','wingclaw','hip_','knee_','hock_','foot_','toe')
cage['unsupported_source_bones']=[k for k in skin['bones'] if k.lower().startswith(branches)]
cage['unsupported_min_weight']=.44
cage['collapse_in_place']=True
# Short internal crown edges only. Never suspend a wing from the spine.
nodes=np.asarray(cage['nodes'])
x,y,z=nodes.T
crown=(z>3.24)&(abs(x)<1.37)&(y<.58)&(y>-1.49)
edges=set()
for tet in cage['tetrahedra']:
    for a,b in itertools.combinations(tet,2):
        if crown[a] and crown[b] and np.linalg.norm(nodes[a]-nodes[b])<1.45*cage['spacing_m']:
            edges.add((min(a,b),max(a,b)))
cage['reinforced_edges']=sorted(edges)
(folder/'cage.json').write_text(json.dumps(cage,separators=(',',':')),encoding='utf8')
print('CHOIR_SUPPORT',len(cage['unsupported_source_bones']),len(edges),flush=True)
