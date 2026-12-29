"""Read the original inspection package, the selected rig and lookat01 on one 60 Hz clock."""
from pathlib import Path
import os,sys,json
directory=Path(__file__).resolve().parent
sys.path.insert(0,str(directory.parent/'ReloadClean_R9_20261229'))
from source_rig import *
from surface import body,rims,distance,render,report,skin,match,clearance,ranges
from scipy.spatial.transform import Slerp
from PIL import Image, ImageDraw, ImageFont
work=base/'Work/PKM_InspectReturn_R1_20261229'
clock=np.arange(343)/60.
forearm=chain('l')
palm=idx('middle_01_l')
def read(name):
 return np.fromfile(work/(name+'.bin'),'<f4').reshape(-1,len(names),10).astype(float)
def pose(v):
 m=trs(v[...,:3],v[...,3:7]);m[...,:3,:3]*=v[...,None,7:]
 return forward(m,parents)
def rotations(g,j):
 a=g[...,j,:3,:3];return a/np.linalg.norm(a,axis=-2,keepdims=True)
def local(g,j):
 return carry(T(rotations(g,root)),g[...,j,:3,3]-g[...,root,:3,3])
def hand_turn(g):return T(rotations(g,root))@rotations(g,h)
def dotangle(r1,r2):return R.from_matrix(r1@T(r2)).magnitude()*180./np.pi
def projected(g,matched=False):
 # Existing runtime stock clearance, followed by the camera rim pass.
 return match.frame(report.handoff(g),matched,clock)
def summary(g):
 S,E,H,M=[g[:,j,:3,3] for j in (u,e,h,palm)]
 return dict(elbow=angle(E-S,H-E),wrist=angle(H-E,M-H),reach=magnitude(S-H),upper=magnitude(E-S),lower=magnitude(H-E),
  joint=magnitude(.5*(S+E)-g[:,b,:3,3]),offset=magnitude(local(g,h)-local(g,h)[-1]),delta=dotangle(hand_turn(g),hand_turn(g)[-1]))
def describe(g):
 for version,x in [('clip',g),('post',projected(g))]:
  m=summary(x);print(version)
  for key,y in m.items():print(key, np.round(y[240:].min(),3),np.round(y[240:].max(),3),int(240+np.argmax(y[240:])),np.round(y[-1],3))
  print('turns',[(names[j],float(dotangle(rotations(x,j)[241:],rotations(x,j)[240:-1]).max().round(1)))for j in chain('l')])
 for t in (0,232,244,248,252,255,258,262,266,270,275,281,284,288,291,297,302,310,320,336,342):
  y=projected(g) if False else report.handoff(g)
  print(t,'H',local(g[t],h).round(1),'E',g[t,e,:3,3].round(1),'correction',round(float(magnitude(y[t,e,:3,3]-g[t,e,:3,3])),2),'wrist',round(float(summary(y)['wrist'][t])))
def draw(g,t,mode='Jason',cam=(1152,576,472.,576.,288.)):
 return Image.fromarray(render(g[t],0,cam,mode))
def board(g,times,name):
 grid=Image.new('RGB',(3*512,256*((len(times)+2)//3)))
 for i,t in enumerate(times):
  im=draw(g,t).resize((512,256),Image.Resampling.LANCZOS)
  ImageDraw.Draw(im).text((10,10),f'{t}   {t/60.:.3f}',fill='white')
  grid.paste(im,(i%3*512,i//3*256))
 grid.save(work/name)
if __name__=='__main__':
 x=pose(read('inspect'))
 describe(x)
 board(projected(x),[240,250,258,264,270,277,282,286,290,294,302,313,322,335,342],'old.png')
