"""Map the authored hand contact patch to the Eclipse illustration frame for the cosmetic animation."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'EclipseX_R3'))
from source import src,np,F,Vector
W=D.parents[2]/'Work/ASH12EclipseX_Motion_20261215'
o,rig,c=src()
group=o.vertex_groups['WPN_ChargingHandle'].index
idx=[v.index for v in o.data.vertices if any(g.group==group and g.weight>.5 for g in v.groups)]
inv=(rig.matrix_world @ rig.data.bones['WPN_root'].matrix_local).inverted()
tab=np.array([inv@o.matrix_world@o.data.vertices[i].co for i in idx])
upper=tab[:,2]>tab[:,2].max()-.010
patch=upper & (tab[:,0]<tab[upper,0].min()+.004)
contact=c[np.array(idx)[patch]].mean(0)
sweep=np.array(F.inverted().to_3x3()@(inv.inverted().to_3x3()@Vector((0,.058,0))))*1000
out=dict(art_contact=contact.tolist(),sweep=sweep.tolist(),tab_min=c[idx].min(0).tolist(),tab_max=c[idx].max(0).tolist())
for a in ['A_Armor','B_Corona','C_Trim','D_Frame']:
 f=np.load(W.parent/'ASH12EclipseX_20261215_R3'/(a+'.npz'))
 for i,n in enumerate(f['names']):
  p=f[str(i)+'xyz']
  active=(p[:,0]>contact[0]-85)&(p[:,0]<contact[0]+18)&(np.abs(p[:,2]-contact[2])<15)&(p[:,1]<0)
  if np.any(active):out[str(n)]=[p[active].min(0).round(2).tolist(),p[active].max(0).round(2).tolist()]
(W/'pose.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out))
