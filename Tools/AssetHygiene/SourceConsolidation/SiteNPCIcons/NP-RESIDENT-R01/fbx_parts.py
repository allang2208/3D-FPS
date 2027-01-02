"""Read topology, UV, skinning and baked curves from binary FBX 7400 files.
Keep numeric payloads separate from exporter timestamps, paths, object IDs and media containers.
"""
import collections,hashlib,json,struct,zlib,sys
from pathlib import Path
import numpy as np
fields={'Vertices','PolygonVertexIndex','UV','UVIndex','Normals','NormalsIndex','KeyTime','KeyValueFloat','Weights','Indexes','Materials','Transform','TransformLink'}
def parts(p):
 result=collections.defaultdict(list)
 with p.open('rb') as f:
  assert f.read(23)==b'Kaydara FBX Binary  \x00\x1a\x00'
  assert struct.unpack('<I',f.read(4))[0]==7400
  def node():
   end,count,n,l=struct.unpack('<IIIB',f.read(13))
   if not end:return False
   name=f.read(l).decode('ascii');pos=f.tell()
   if count==1 and name in fields:
    kind=f.read(1)
    if kind in [b'i',b'l',b'f',b'd']:
     sz,compressed,size=struct.unpack('<III',f.read(12))
     data=f.read(size)
     if compressed:data=zlib.decompress(data)
     arr=np.frombuffer(data,dtype={b'i':'<i4',b'l':'<i8',b'f':'<f4',b'd':'<f8'}[kind]);assert sz==len(arr)
     if kind in [b'f',b'd']:
      values=arr.astype('float64').round(5)
      values[values==0.0]=0.0
      data=values.tobytes()
     result[name].append((sz,hashlib.sha256(data).hexdigest()))
   f.seek(pos+n)
   while f.tell()<end and node():pass
   assert f.tell()==end,name
   return True
  while node():pass
 return {k:dict(blocks=len(v),components=sum(t[0]for t in v),digest=hashlib.sha256(json.dumps(sorted(v)).encode()).hexdigest())for k,v in result.items()}
if __name__=='__main__':
 for p in sys.argv[1:]:print(p,parts(Path(p)))
