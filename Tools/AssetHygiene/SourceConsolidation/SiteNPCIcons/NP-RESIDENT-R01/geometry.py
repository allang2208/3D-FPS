"""Build indexed, skinned mesh buffers from the accepted face and clothing authoring payloads.
Call with a .json manifest and a fresh directory. No project-level imports or fallback lookups."""
import sys,hashlib,json,gzip,os,shutil
from pathlib import Path
import numpy as np
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def build(src,out):
 d=json.loads(gzip.decompress(src.read_bytes()) if src.suffix=='.gz' else src.read_bytes())
 if src.name=='trim.json':
  keep=[i for i,m in enumerate(d['triangle_materials']) if m==0]
  for key in ('triangles','normals','uv','triangle_materials'):d[key]=[d[key][i]for i in keep]
  d['material_slots']=d['material_slots'][:1]
  (out/'plain_collar.json').write_text(json.dumps(d,separators=(',',':')),encoding='utf8')
 # Keep split UV and normal islands and all influences. Export positions in UE centimetres.
 p=np.asarray(d['positions'],np.float32)
 tri=np.asarray(d['triangles'],np.int32)
 norm=np.asarray(d['normals'],np.float32).reshape(-1,3)
 uv=np.asarray(d['uv'],np.float32).reshape(-1,2)
 material=np.asarray(d['triangle_materials'],np.int32)
 weights=d['weights']; span=max(len(v) for v in weights)
 joints=np.zeros((len(weights),span),np.int32);influence=np.zeros_like(joints,dtype=np.float32)
 for i,entries in enumerate(weights):
  for j,(idx,w) in enumerate(entries):
   joints[i,j]=int(idx);influence[i,j]=float(w)
 assert tri.max()<len(p) and tri.min()>=0 and len(influence)==len(p)
 assert np.isfinite(p).all() and np.isfinite(uv).all() and np.isfinite(norm).all() and len(norm)==len(uv)==tri.size
 # Corner index deduplication includes the original vertex index. Different weight sets stay separate.
 index=tri.ravel()
 key=np.rec.fromarrays([index, *norm.T, *uv.T],names='source,nx,ny,nz,u,v')
 _,first,inv=np.unique(key,return_index=True,return_inverse=True)
 selected=index[first];arrays={'p':p[selected],'n':norm[first],'uv':uv[first],'i':inv.reshape(-1,3).astype(np.int32),'joints':joints[selected],'weight':influence[selected],'slots':material}
 assert np.array_equal(arrays['p'][arrays['i']],p[tri])
 assert np.array_equal(arrays['uv'][arrays['i']].reshape(-1,2),uv)
 assert np.array_equal(arrays['n'][arrays['i']].reshape(-1,3),norm)
 path=out/(src.name+'.npz');np.savez_compressed(path,**arrays)
 return dict(source=src.name,part=path.name,outputSha256=sha(path),inputVertices=len(p),indexedVertices=len(selected),triangles=len(tri),boneCount=len(d['bones']),slots=d.get('material_slots',d.get('materials',[])),influences=span)
def run(manifest,out):
 home=Path(__file__).resolve().parents[5];m=json.loads(manifest.read_bytes())
 out.mkdir(parents=True,exist_ok=False)
 for v in m['inputs']:
  assert (home/v['path']).resolve()==home/v['path']
  dst=out/Path(v['path']).name;assert not dst.exists()
  shutil.copyfile(home/v['path'],dst);assert sha(dst)==v['sha256']
 results=[build(out/Path(i['path']).name,out) for i in m['inputs']]
 if 'collar' in m:assert sha(out/'plain_collar.json')==m['collar']
 (out/'parts.json').write_text(json.dumps(dict(id=m['id'],sourceSHA256=sha(manifest),builder=sha(Path(__file__)),results=results),ensure_ascii=False,indent=2),encoding='utf8')
 print(m['id'],[(r['source'],r['indexedVertices'],r['triangles'])for r in results],flush=True)
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
