from pathlib import Path
import os,numpy as np
r=Path(os.environ['SW_DIR'])/'Study'
s=dict(np.load(Path(os.environ['SW_V10'])/'Study/surface.npz'))
n=np.load(r/'rig.npz')['names'].tolist()
for side in ('Left','Right'):
 d=np.load(r/(side+'_joint.npz'));a=d['seam'];B=d['bell']
 for prefix,suffix,w,g in [('16','Underarm',a[:940],[side+'Fold0_0',side+'Fold0_1','mixamorig:Spine','mixamorig:Spine1']),('18','Inset',a[940:],[side+'Fold0_0',side+'Fold0_1','mixamorig:Spine','mixamorig:Spine1']),('04','Bell',B,[side+'Fold0_0',side+'Fold0_1',side+'Fold1_0',side+'Fold1_1'])]:
  ii=np.where(s['labels']==s['parts'].tolist().index('SW_'+prefix+'_'+side+suffix))[0]
  for k in [0,len(ii)//2]:
   active=ii[k:k+len(w)]
   s['indices'][active]=np.array([n.index(j) for j in g],dtype=int)
   s['weights'][active]=w/w.sum(axis=1,keepdims=True)
np.savez(r/'surface.npz',**s)
