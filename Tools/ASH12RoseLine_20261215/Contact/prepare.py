"""Track the deformed game hand in the animated prop's local frame."""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
tool=Path(__file__).resolve().parent
sys.path.insert(0,str(tool.parent/'Return'))
from solve import *
from sdf import planes,gaussian_filter,distance_transform_edt
V=tool.parents[2]/'Work/ASH12RoseLine_Contact_20261216'
H=Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/Hex_20261216/Preview/Work/ASH12RoseLine_Contact_20261216')
cur=np.stack([pose(a) for a in json.loads((base/'Gallery/new.json').read_text())['frames'].values()])
local=np.linalg.inv(cur[:,26])[:,None]@cur
def readmag():
 ls=(H/'Samples/bones.txt').read_text(encoding='utf-8-sig').splitlines()
 blob=(H/'Samples/rest.dat').read_bytes();i=0;v=[];f=[];count=0
 while i<len(blob):
  slot,N,M,K=struct.unpack_from('<iiii',blob,i);i+=16
  c=np.frombuffer(blob,dtype=np.dtype([('bone','<i4'),('w','<i4'),('p','<f4',3)]),offset=i,count=N*K).reshape(N,K);i+=20*N*K
  tri0=np.frombuffer(blob,'<i4',M,offset=i).reshape(-1,3);i+=4*M
  ok=c[:,0]['bone']==ls.index('WPN_SOCKET_Magazine')
  if not ok.any():continue
  pos=c[ok,0]['p']*100.
  print('section',slot,ok.sum(),pos.min(0),pos.max(0),'weights',np.unique(c[ok,0]['w']))
  v.append(pos);f.append((np.cumsum(ok)-1)[tri0[ok[tri0].all(1)]]+count);count+=ok.sum()
 return np.concatenate(v),np.concatenate(f)
if __name__=='__main__':
 v,f=readmag()
 np.savez(V/'mag.npz',v=v,f=f)
 for t0 in [18,70]:
  Q=local[t0*2];print('hand',t0)
  print(np.round(Q[[3,*range(10,25)],:3,3],2))
 print('mag axes',cur[0,26])
