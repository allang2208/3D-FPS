"""Project the grip-authoring samples into WPN_root. Bone points are not a skin envelope."""
import sys,json
import numpy as np
from pathlib import Path
from scipy.spatial.transform import Rotation
src,w,batch,base=map(Path,sys.argv[1:5])
data=base/'SourceAssets/Weapons/AKM_MW19_20261218/Game_R1/Receipts/ue_akm_a762_probe.json'
q=json.loads(data.read_text('utf-8-sig'))
samples={}
for key in ('angled','vertical','tactical_vertical','prism','canted'):
    family='vertical' if key=='tactical_vertical' else key
    bones=q['anims']['A762_'+family]['bones'];r=bones['WPN_root']
    samples[key]={n:((np.array(b['g_pos'])-r['g_pos'])@Rotation.from_quat(r['g_rot']).as_matrix()*[10.,-10.,10.]).tolist() for n,b in bones.items() if n.endswith('_l') and n.split('_')[0] in ('hand','thumb','index','middle','ring','pinky')}
(w/'hand_joints.json').write_text(json.dumps(samples,indent=2))
