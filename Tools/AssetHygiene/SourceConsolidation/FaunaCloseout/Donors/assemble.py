"""Read one canonical input per content ID. Emit editable layers and the original consumer filenames separately."""
import sys,os,hashlib,json,math,wave,re,struct
from pathlib import Path
import numpy as np
from PIL import Image,PngImagePlugin,TgaImagePlugin,JpegImagePlugin
root=Path.cwd().resolve();sys.path.insert(0,str(root))
from compare import arrays
def need(ok,k):
 if not ok:raise ValueError(str(k))
def sha(p):
 with p.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def sig(x):return hashlib.sha256(x).hexdigest()
def data(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
reads=set()
def guard(event,args):
 if event in ('socket.connect','os.system','subprocess.Popen'):raise PermissionError(event)
 if event!='open' or not isinstance(args[0],(str,bytes)):return
 p=Path(os.fsdecode(args[0])).resolve()
 if p.is_relative_to(root):reads.add(p.relative_to(root).as_posix());return
 if not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
def bands(p,kind):
 if kind=='image':
  with Image.open(p)as im:
   img=np.asarray(im)
   return dict(mode=im.mode,bands=im.getbands(),size=im.size),{'pixels':img}
 if kind=='fbx':
  nodes,bulk=arrays(p)
  keys=sorted(bulk)
  return dict(nodes=nodes,array_names=keys),{'array'+str(i):bulk[n]for i,n in enumerate(keys)}
 if kind=='wave':
  with wave.open(str(p),'rb')as h:
   ch=h.getnchannels();rate=h.getframerate();width=h.getsampwidth();n=h.getnframes()
   raw=h.readframes(n)
  need(len(raw)==ch*width*n,p)
  return dict(rate=rate,channels=ch,bytes=width,frames=n),{'pcm':np.frombuffer(raw,dtype='u1').reshape(n,ch,width)}
 if kind in ('npy','npz'):
  v=np.load(p,allow_pickle=False)
  if kind=='npy':return {},{'samples':v}
  with v as a:return {},{n:a[n] for n in a.files}
 if kind=='glb':
  raw=p.read_bytes();magic,version,total=struct.unpack_from('<4sII',raw)
  need(magic==b'glTF'and total==len(raw),p)
  off=12;chunks={};info={}
  while off<total:
   size,tag=struct.unpack_from('<I4s',raw,off);off+=8
   block=raw[off:off+size];off+=size
   if tag==b'JSON':info=json.loads(block)
   else:chunks['bin'+str(len(chunks))]=np.frombuffer(block,'u1')
  need(info and off==total,p)
  return dict(gltf=info),chunks
 if kind=='json':
  return dict(source=json.loads(p.read_bytes())),{}
 raise ValueError(kind)
def cook(d):
 src=root/'Inputs'/d['owner'];h=sha(src)
 target=root/'Layers'/h;target.mkdir(parents=True)
 layout,channels=bands(src,d['kind'])
 desc=dict(**layout,consumer_names=d['targets'])
 (target/'layout.json').write_bytes(data(desc))
 with (target/'channels.npz').open('xb')as handle:np.savez(handle,**channels)
 with np.load(target/'channels.npz',allow_pickle=False)as stream:
  need(set(stream.files)==set(channels),src)
  info={}
  for name,array in channels.items():
   cur=stream[name]
   need(cur.dtype==array.dtype and cur.shape==array.shape and cur.tobytes()==array.tobytes(),name)
   info[name]=dict(shape=array.shape,dtype=array.dtype.str,hash=sig(array.tobytes()))
 need(json.loads((target/'layout.json').read_bytes())==json.loads(data(desc)),d['owner'])
 return dict(layout=sha(target/'layout.json'),channels=sig(data(info)),count=len(info),bytes=sum(q.nbytes for q in channels.values()))
def read():
 cfg=json.loads((root/'index.json').read_bytes());products={}
 for digest,row in sorted(cfg['objects'].items()):
  src=root/'Inputs'/row['owner']
  need(src.resolve()==src and sha(src)==digest,row['owner'])
  if row['kind']!='blend':products[digest]=cook(row)
  # Reconstitute independent writable work files, never a writable link to the canonical input.
  for alias in row['targets']:
   out=root/'Working'/alias
   need('..'not in Path(alias).parts and out.is_relative_to(root/'Working') and out.resolve()==out,out)
   out.parent.mkdir(exist_ok=True,parents=True)
   with src.open('rb')as a,out.open('xb')as b:
    while packet:=a.read(4<<20):b.write(packet)
   need(out.stat().st_nlink==1 and sha(out)==digest,out)
 result=dict(products=products,reads=sorted(reads),consumer_count=sum(len(z['targets'])for z in cfg['objects'].values()))
 (root/'layers.json').write_bytes(data(result))
sys.addaudithook(guard)
read()
