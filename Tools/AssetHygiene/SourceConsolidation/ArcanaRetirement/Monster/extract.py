"""Turn one existing package addressed by a previous assembly export into working layers.
This does not touch the project package. Provide a new local path under Work."""
import sys,json,os,struct,hashlib,mmap
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from capture import ROOT,PLAN,dump,rel,digest,site,CONTENT,actual
from formats import need,package_names,channels,rebuild_rig
from native import unpack_chunks,positions
import numpy as np

def main(location,logical,target):
    branch=Path(location);out=Path(target)
    need(branch.resolve()==branch and branch.is_relative_to(ROOT/'Work')and branch.name in PLAN,branch)
    need(out.resolve()==out and out.is_relative_to(ROOT/'Work')and not out.exists(),out)
    data=json.loads((branch/'result.json').read_bytes());pins=json.loads((branch/'inputs.json').read_bytes())
    need(data['id']==branch.name and logical in data['assets']and logical.startswith('/Game/'),logical)
    asset=data['assets'][logical];p=(CONTENT/(logical.removeprefix('/Game/')+'.uasset'))
    need(p.resolve()==p and p.is_relative_to(CONTENT)and p.is_file()and site(p)==logical and p.as_posix()in pins,p)
    need(any(p.is_relative_to(actual(n))for n in PLAN[branch.name]['source_roots']),logical)
    need(digest(p)==pins[p.as_posix()],'changed input, regenerate the branch')
    out.mkdir(parents=True)
    produced=[]
    with p.open('rb')as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)as b:
        if logical in data['clips']:
            model=data['clips'][logical]
            w=model['source_control']
            need(w,'no supported animation stream')
            table,_=package_names(b)
            x=channels(b,table,True)
            need(x['stream']==w['stream'] and len(x['tracks'])==w['controls'],logical)
            for key,track in x['tracks'].items():
                need(sum(len(z['values'])for z in track.values())==w['control_keys'][key],key)
            x.update(skeleton=model['skeleton'],frames=model['frames'],bindings=w.get('track_bindings',{}))
            dump(out/'Motion.json',x);produced.append('Motion.json')
        if 'pose'in asset:
            v=asset['pose'];a=data['skeletons'][v['id']]
            seq=b[v['offset']:v['offset']+v['bytes']]
            need(hashlib.sha256(seq).hexdigest()==a['stream']==v['id'],logical)
            dump(out/'Bind.json',a);produced.append('Bind.json')
        if logical in data['mesh_layouts']:
            mesh=data['mesh_layouts'][logical]
            for j,layer in enumerate(mesh['source_lods']):
                path=out/('Source_%02d.meshdescription'%j)
                header=layer['offset']
                with path.open('xb')as f:
                    for packet in unpack_chunks(b,header):f.write(packet)
                need(path.stat().st_size==struct.unpack_from('>Q',b,header+16)[0],logical)
                produced.append(path.name)
                if layer.get('vertices'):
                    v=positions(b,header)
                    need(hashlib.sha256(v).hexdigest()==layer['position_sha256']and len(v)==layer['vertices'],logical)
                    pos=path.with_suffix('.positions.npy')
                    with pos.open('xb')as f:np.save(f,v,allow_pickle=False)
                    recovered=np.load(pos,mmap_mode='r',allow_pickle=False)
                    need(hashlib.sha256(recovered).hexdigest()==layer['position_sha256'],logical)
                    produced.append(pos.name)
            dump(out/'Mesh.json',mesh);produced.append('Mesh.json')
    need(digest(p)==pins[p.as_posix()],p)
    dump(out/'Extract.json',dict(package=logical,descriptor=asset,source=rel(p),sha256=pins[p.as_posix()],exports={n:digest(out/n)for n in produced}))
    print(logical,len(produced),out)
if __name__=='__main__':main(*sys.argv[1:])
