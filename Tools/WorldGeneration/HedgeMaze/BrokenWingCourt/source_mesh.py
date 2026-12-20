import sys,json,struct,pathlib,numpy as np,cv2
p=next(pathlib.Path(sys.argv[1]).glob('*.glb'));f=p.open('rb');f.seek(12);n=struct.unpack('<I',f.read(4))[0];f.read(4);j=json.loads(f.read(n));f.read(8);ds=f.read()
def raw(i):
 b=j['bufferViews'][i];o=b.get('byteOffset',0);return ds[o:o+b['byteLength']]
v=np.frombuffer(raw(0),'f').reshape(-1,3);norm=np.frombuffer(raw(1),'f').reshape(-1,3);uv=np.frombuffer(raw(2),'f').reshape(-1,2);tri=np.frombuffer(raw(3),np.uint32).reshape(-1,3)
def img(i):return cv2.imdecode(np.frombuffer(raw(i),np.uint8),1)[:,:,::-1].copy()
