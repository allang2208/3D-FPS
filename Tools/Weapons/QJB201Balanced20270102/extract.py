"""Preserve the saved UE corner data, including the interface falloff in UV4."""
from pathlib import Path
import sys, numpy as np, json, hashlib,struct
P=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(P/'Tools/AssetHygiene/SourceConsolidation/FieldWorks'))
import recover_mesh as rm
def load_grip(f):
 data=f.read_bytes()
 for desc in rm.blocks(data):
  raw=b''.join(rm.decode(data,desc))
  if b'Vertices\x00'in raw[:40]and b'VertexInstanceIndex\x00'in raw:break
 pos=rm.series(raw,'Position ',3)[0]
 w=rm.series(raw,'VertexIndex',1,'<i4')[0].ravel()
 tr=rm.series(raw,'VertexInstanceIndex',1,'<i4',3)[0]
 mat=rm.series(raw,'PolygonGroupIndex',1,'<i4')[0].ravel()
 normal=rm.series(raw,'Normal',3)[0]
 tan=rm.series(raw,'Tangent',3)[0]
 sign=rm.series(raw,'BinormalSign',1)[0]
 color=rm.series(raw,'Color',4)[0]
 uv=rm.series(raw,'TextureCoordinate',2)
 names=rm.slotnames(raw)
 return pos,w,tr,mat,normal,tan,sign,color,uv,names

def bake(f,output):
 assert hashlib.sha256(f.read_bytes()).hexdigest()=='0f39091855f7f3abedf017d63dbd1baa6c8e4f45579c2c90554752632cef14d1'
 p,w,t,m,no,ta,sign,col,uv,slots=load_grip(f)
 assert len(t)==427285 and np.all(m==1) and np.all(col==1) and not np.any(ta) and len(uv)==5
 assert slots==['LMG20122_Interface','LMG20122_balanced_reargrip_1']
 # UE source tangents are deliberately empty. Original build uses MikkTSpace.
 wedges=t.ravel()
 a=np.ascontiguousarray(np.column_stack([p[w[wedges]],no[wedges],*(v[wedges]for v in uv)]),dtype='<f4')
 a[a==0]=0
 records=a.view('V64').reshape(-1)
 _,first,indices=np.unique(records,return_index=True,return_inverse=True)
 with output.open('xb')as fd:np.savez_compressed(fd,attributes=a[first],faces=indices.astype('<i4').reshape(-1,3),slots=slots)
 print(len(p),len(first),len(t),slots)
if __name__=='__main__':bake(Path(sys.argv[1]),Path(sys.argv[2]))
