"""Gather the sewn surface, including both sides of the shoulder insert. Frame numbers are per clip."""
import os,numpy as np,json
from pathlib import Path
r=Path(os.environ['SW_DIR'])/'Study'
a=dict(np.load(r/'source.npz'));a.update(dict(np.load(r/'reactions.npz')))
s=np.load(Path(os.environ['SW_V10'])/'Study/surface.npz')
n=np.load(r/'rig.npz')['names'].tolist()
faces=np.load(r/'faces.npz')
for side in ['Left','Right']:
 names=[side+'Fold0_0',side+'Fold0_1','mixamorig:Spine','mixamorig:Spine1']
 frames=[];P=[];select=[]
 ids=[n.index(k) for k in names]
 for clip,seq in a.items():
  step=9 if clip=='SW_Cast01' else 20 if 'Knock' in clip or 'GetUp' in clip or clip=='SW_Death' else 75
  keys=list(range(0,len(seq),step))
  if clip=='SW_Cast01':keys=sorted(set(keys+[44,56,64,70,75,78,80,82,84,86,89,95,100,112,128,146,177]))
  for i in sorted(set(keys+[len(seq)-1])):
   P.append(seq[i,ids,:3]);frames.append(clip+'_'+str(i))
   if clip=='SW_Cast01' and (i%18==0 or i in (44,56,64,70,78,84,89,95,100,112,128,146)):select.append(len(P)-1)
   elif clip in ('SW_Knockdown','SW_KnockdownProne') and i in (20,40,len(seq)-1):select.append(len(P)-1)
   elif clip in ('SW_ProneGetUp','SW_GetUp','SW_Death') and i in (20,40,80):select.append(len(P)-1)
   elif clip in ('SW_Hover','SW_Stagger','SW_Dizzy') and i==0:select.append(len(P)-1)
 d={}
 for k,part in enumerate(['SW_16_'+side+'Underarm','SW_18_'+side+'Inset']):
  mask=s['labels']==s['parts'].tolist().index(part)
  X=s['xyz'][mask].astype(float);W=np.column_stack([((s['indices'][mask]==j)*s['weights'][mask]).sum(axis=1) for j in ids]).astype(float)
  F=faces[part];H=F[F.max(axis=1)<len(X)//2]
  E=np.unique(np.sort(np.vstack([H[:,[0,1]],H[:,[1,2]],H[:,[2,0]]]),axis=1),axis=0)
  d.update({tag+str(k):v for tag,v in [('X',X),('W',W),('E',E),('F',H)]})
 np.savez(r/(side+'.npz'),P=P,ns=names,poses=frames,sel=select,**d)
