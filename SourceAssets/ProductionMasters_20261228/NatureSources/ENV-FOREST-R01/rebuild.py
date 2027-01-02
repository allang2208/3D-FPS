"""Recover the actual forest sources and bindings, without mounting a sample project.

The GLB is a geometry exchange view. MeshDescription sidecars preserve native
attributes including weights. The UE package remains authoritative for rig,
wind, collision, foliage culling, texture compression and graph behavior.
"""
import argparse, hashlib, json, sys, os
from pathlib import Path
here=Path(__file__).resolve().parent
project=here.parents[3]
helpers=project/'Tools/AssetHygiene/SourceConsolidation'
def check(value, reason):
    if not value:
        raise ValueError(str(reason))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(index, content, out=None):
    content=content.absolute()
    check(content.resolve()==content, content)
    for key, digest in index['helpers'].items():
        p=helpers/key
        check(p.resolve()==p and sha(p.read_bytes())==digest,p)
    sys.path.insert(0,str(helpers/'SettlementMaps'))
    from rebuild_scene import inspect_current, exchange, serialize, blocks, decode, rebuild
    if out:
        out=out.absolute()
        check(out.resolve()==out and not out.exists() and out.is_relative_to(project/'Work') and '..' not in out.parts,out)
        out.mkdir(parents=True)
    manifest={}
    def write(key, data):
        check(key not in manifest,key)
        manifest[key]={'bytes':len(data),'sha256':sha(data)}
        if out:
            p=out/key
            check(p.resolve()==p and p.is_relative_to(out),p)
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:
                f.write(data)
            check(sha(p.read_bytes())==manifest[key]['sha256'], p)
    endpoints={}
    for group, records in index['cullingEndpoints'].items():
        endpoints[group]={}
        for package,digest in records.items():
            check(package.startswith('/Game/'),package)
            p=content/(package[6:]+'.uasset')
            check(p.resolve()==p and p.is_relative_to(content) and sha(p.read_bytes())==digest,p)
            endpoints[group][package]=digest
    write('culling-endpoints.json',serialize(endpoints))
    bindings={}
    for key, expected in index['packages'].items():
        p=content/key
        check(p.resolve()==p and p.is_relative_to(content) and '..' not in p.parts,p)
        raw=p.read_bytes()
        check(sha(raw)==expected['sha256'],p)
        row=exchange(raw,key,write)
        if p.stem.startswith('SK_'):
            meshes=[]
            for block in blocks(raw):
                parts=decode(raw,block)
                head=next(parts)
                if not head.startswith(b'\x08\x00\x00\x00\x09\x00\x00\x00Vertices\x00'):
                    continue
                stream=head+b''.join(parts)
                tag=key+'.LOD'+str(len(meshes))
                write(tag+'.MeshDescription.bin',stream)
                # The skinned stream has eight attribute sets. The static GLB
                # view reads only the seven shared sets by name and offset.
                glb, details=rebuild(b'\x07'+stream[1:],p.stem+'_LOD'+str(len(meshes)))
                details['nativeDigest']=sha(stream)
                details['pose']='bind geometry, skin attributes retained in native stream'
                write(tag+'.glb',glb)
                meshes.append(details)
            check(meshes,p)
            row.update(kind='skin',meshes=meshes)
        elif p.stem.startswith('T_'):
            for no, block in enumerate(blocks(raw)):
                write(key+'.source'+str(no)+'.bin',b''.join(decode(raw,block)))
        bindings[key]=row
    write('bindings.json',serialize(bindings))
    write('capture.json',serialize({k:row for k,row in bindings.items() if 'Hazel' in k}))
    if 'reference' in index:
        check(index['reference']==sha(serialize(manifest)),'Output drift')
    result={'products':manifest,'sha256':sha(serialize(manifest)),
            'geometry':{k:v['meshes']for k,v in bindings.items()if 'meshes'in v},
            'dependencies':{k:v['dependencies']for k,v in bindings.items()}}
    if out:
        (out/'output.json').write_bytes(serialize(result))
    return result

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',type=Path,help='New directory in Work. Default builds in memory.')
    args=cli.parse_args()
    index=json.loads((here/'index.json').read_bytes())
    result=build(index,Path(os.environ.get('FPSGAME_DATA_ROOT',index['dataRoot']))/'Content',args.output)
    print(len(result['geometry']),'meshes',len(result['products']),'products',result['sha256'])
