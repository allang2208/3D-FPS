from rebuild05 import *
import types
pkg=types.ModuleType('local_fbx')
pkg.__path__=[str(blender.parent/'5.1/scripts/addons_core/io_scene_fbx')]
sys.modules['local_fbx']=pkg
from local_fbx.parse_fbx import parse
def metric(p):
 objects=next(o for o in parse(str(p))[0].elems if o.id==b'Objects')
 data=[]
 for o in objects.elems:
  if o.id not in (b'Geometry',b'Deformer',b'Material',b'Model'):continue
  name=o.props[1].split(b'\0')[0].decode('utf8')
  m=[]
  def record(x):
   if x.id in (b'Vertices',b'PolygonVertexIndex',b'Indexes',b'Weights',b'UV',b'UVIndex',b'Materials',b'Normals',b'Colors',b'Transform',b'TransformLink'):
    arr=x.props[0]
    m.append((x.id.decode(),len(arr),hashlib.sha256(bytes(arr)).hexdigest()))
   for child in x.elems:record(child)
  record(o)
  data.append((o.id.decode(),name,m))
 return sorted(data)
def main(label):
 d=work/label/'output'
 data={}
 for k,folder in [('Factory',g),('Argent',arg/'Game_20261217/Exports'),('Obsidian',obs/'V5_1/Exports'),('Thermal',b/h.name)]:
  for f in (d/k).rglob('*'):
   if not f.is_file() or f.name=='offline_muzzle.json':continue
   ref=folder/f.relative_to(d/k)
   info=dict(reference=str(ref),ref_sha=digest(ref),rebuilt_sha=digest(f))
   info['exact']=info['ref_sha']==info['rebuilt_sha']
   if f.suffix=='.fbx':
    left=metric(ref);right=metric(f)
    info.update(equal=left==right,counts=[len(left),len(right)],changed=[x[:2] for x in right if x not in left],ref_details=left,rebuilt_details=right)
   print(f.name,info['exact'],info.get('equal'),len(info.get('changed',[])))
   data[str(f.relative_to(d))]=info
 save(label+'/compare.json',data)
if __name__=='__main__':main(sys.argv[1])
