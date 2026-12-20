"""Reserve clearance for the actual existing core take in root space. No changes to the take."""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import *
from mathutils import Vector
path=art/'M16AstralOrrery_20261215/Source/M16_AstralOrrery_CoreSwap_Author.blend'
bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE' and o.pose.bones.get('WPN_root') and o.pose.bones.get('hand_l'))
old,f=body(2);p=np.load(tmp/'astral.npz')['v']
frame=tree(p,f[np.any(np.abs(p[:,2]-old[:,2])[f]>.0001,axis=1)])
rad=json.loads((src/'mount_limits.json').read_text())['radius']
samples=[]
for i in range(24*4,85*4+1):
    bpy.context.scene.frame_set(i//4,subframe=(i%4)/4.)
    pose=rig.pose.bones
    hand=pose['WPN_root'].matrix.inverted()@pose['hand_l'].matrix
    v=np.array(hand@Vector((.074,.056,-.003)))*[1000.,-1000.,1000.]
    at,n,j,dist=frame.find_nearest(v.tolist())
    samples.append([i/4.,*v,dist-rad,*at])
save(src/'swap_path.json',samples)
print('SWEEP',samples[0],samples[-1],min(samples,key=lambda r:r[4]))
