import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from sources import *
R=1215.;V=1.22;A=.142;C=np.array([(944-999.9)/1.085+R*math.cos(A),(226-412.1)/V+R*math.sin(A)])
def dist(v):
 return (np.arctan2(C[1]-v[:,2]*1000.,C[0]-v[:,0]*1000.)-A)*V*R
def turn(v,shift):
 angle=np.asarray(shift)/(V*R)
 x,z=v[:,0]*1000-C[0],v[:,2]*1000-C[1]
 r=v.copy()
 r[:,0]=(C[0]+x*np.cos(angle)-z*np.sin(angle))*.001
 r[:,2]=(C[1]+x*np.sin(angle)+z*np.cos(angle))*.001
 return r
if __name__=='__main__':
 bpy.ops.wm.open_mainfile(filepath=str(rl),load_ui=False)
 m=bpy.context.scene.objects['09  Cell'].data; p=coords(m);u=dist(p)
 for j,ix in enumerate(chunks(m)):
  if j<32 or j%4==1:
   print(j,len(ix),round(u[ix].min(),2),round(u[ix].max(),2),np.round((p[ix].mean(0)*1000),1))
