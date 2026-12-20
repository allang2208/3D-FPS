"""Compare weight transfer in the same material coordinates. Preserve the actual timing of each version."""
import numpy as np,os,json
from pathlib import Path
r=Path(os.environ['SW_DIR'])/'Study'
src=Path(os.environ['SW_V10'])/'Study'
rig=np.load(r/'rig.npz')
def report(path,filename):
 out={}
 for clip,samples in json.loads((path/filename).read_text()).items():
  stat={}
  for k,z in zip((6,7,8,9,19,20,21,22,23,24),('L.bell','L.facing','R.bell','R.facing','L.return','R.return','L.gusset','R.gusset','L.insert','R.insert')):
   row=max(samples,key=lambda i:samples[i]['strain'][str(k)][2])
   stat[z]={'p99_max':samples[row]['strain'][str(k)][2],'frame':int(row),'max':max(x['strain'][str(k)][3] for x in samples.values())}
  out[clip]=dict(frames=len(samples),contact=[f for f,x in samples.items() if x['cross']],edges=stat)
 return out
def hands():
 values=np.array(list(json.loads((r/'wrist_after.json').read_text()).values()))
 return dict(frames=len(values),max_abs_twist=np.abs(values[:,:,0]).max(0).tolist(),wrist_gap_mm=values[:,:,1].max(0).tolist(),new_self_contact_frames=np.count_nonzero(values[:,:,4],axis=0).tolist())
D=np.load(r/'reactions.npz')['SW_Cast01'];B=rig['rest']
base=np.load(r/'source.npz')['SW_Idle']@B
world=D@B
metrics=dict(old=report(src,'complete.json'),new=report(r,'final.json'),hands=hands(),
  idle_entry_phase=96,idle_exit_phase=0,rate=60,
  peak_joint_difference_mm=[float(np.abs(world[:4,:,:3,3]-base[96:100,:,:3,3]).max()*1000),float(np.abs(world[-5:,:,:3,3]-base[-5:,:,:3,3]).max()*1000)])
for ver in ['old','new']:
 ref=metrics[ver]
 print(ver,sum(t['frames'] for t in ref.values()),sum(len(t['contact']) for t in ref.values()))
 print('cast',{k:v['p99_max'] for k,v in ref['SW_Cast01']['edges'].items()})
print(metrics['hands'])
(r/'Measurements.json').write_text(json.dumps(metrics,indent=2))
