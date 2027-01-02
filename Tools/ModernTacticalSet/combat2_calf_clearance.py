"""Historical R2 calf clearance. Measurements use JSON geometry only; the former renderer travels with B-08."""
import json,sys
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
P=Path(__file__).resolve().parents[2];S=P/'SourceAssets/ModernTacticalSet20261113';R=S/'CombatShirtR2';D=S/'Integration/Delivery'
args=sys.argv[sys.argv.index('--')+1:];rig=args[0] if args else 'Jason';phase=args[1] if len(args)>1 else 'before'
if rig not in ('Jason','Kaitlin') or phase not in ('before','after'):
    raise ValueError('Expected Jason or Kaitlin and before or after')
(R/'Review').mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
boot=read(D/f'boots_{rig}_Wear.json');pant=read((R/'Authored'/f'pants_tactical_{rig}.json') if phase!='before' else D/f'pants_boot_{rig}_Wear.json')
bp=np.array(boot['positions']);bf=np.array(boot['triangles']);skin=np.unique(bf[[s.startswith('NATIVE:') for s in [boot['material_slots'][i] for i in boot['triangle_materials']]]])
diagnosis=[]
for k in (['pants','pants_boot'] if phase=='before' else ['pants_tactical']):
    d=read(D/f'{k}_{rig}_Wear.json') if phase=='before' else pant
    f=np.asarray(d['triangles']);m=np.array(d['triangle_materials']);slots=d['material_slots'];tree=BVHTree.FromPolygons(d['positions'],f[[not slots[i].startswith('NATIVE:') for i in m]].tolist(),all_triangles=True)
    bones={b['name']:np.array(b['position']) for b in boot['bones']};gap=[]
    for q in bp[skin]:
        side='l' if q[0]>0 else 'r';a=bones['foot_'+side];b=bones['calf_'+side];center=a+(b-a)*((q[2]-a[2])/(b[2]-a[2]));direction=q-center;direction[2]=0;radius=np.linalg.norm(direction);direction/=radius
        # Cast from this leg centre. Starting outside both legs can hit the
        # opposite trouser leg first and overstate the local skin clearance.
        hit=tree.ray_cast(Vector(center),Vector(direction),18)[0]
        if hit is not None:gap.append(float(np.dot(np.array(hit)-q,direction)))
    diagnosis.append(dict(kind=k,samples=len(gap),skin_outside_count=int(sum(v<-.05 for v in gap)),radial_clearance_quantiles_cm=np.quantile(gap,[0,.1,.5,.9,1]).tolist()))
(R/'Review'/f'lower-{rig}-{phase}.json').write_text(json.dumps(diagnosis,indent=2),encoding='utf-8');print('CALF_PAIR',diagnosis,flush=True)
