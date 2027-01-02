"""Make a new, isolated offline delivery. No UE, remote service or catalog write."""
from pathlib import Path
import argparse, array, hashlib, json, os, subprocess, sys, types, struct
from collections import Counter
import numpy as np
from PIL import Image, ImageChops, ImageStat

BLENDER=Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
KEYS=['enhancement_stone','magic_dust']
SOURCE=Path("SourceAssets/EnhancementMaterials5080_20260911")
TOOL=Path("Tools/AssetPipeline")


def read(f):
    return json.loads(f.read_bytes())


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def save(path,record):
    with path.open('x',encoding='utf8') as f:
        json.dump(record,f,ensure_ascii=False,indent=2)


def require(value, message):
    if not value:
        raise RuntimeError(message)


def produce(root):
    project=root/'Project'
    stage=project/'Work/Recovered'
    stage.mkdir(parents=True,exist_ok=False)
    inputs={}
    for key in KEYS:
        for suffix in ('_lod0_candidate.glb','_three_views.png'):
            src=project/SOURCE/(key+suffix)
            target=stage/src.name
            with target.open('xb') as f:
                f.write(src.read_bytes())
            require(sha(src)==sha(target),src)
            inputs[src.name]=sha(src)
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('BLENDER','PYTHON','FPS_'))}
    (root/'Temp').mkdir()
    env.update(BLENDER_USER_RESOURCES=str(root/'User'),TEMP=str(root/'Temp'),TMP=str(root/'Temp'))
    commands=[]
    for script in ('build_delivery.py','export_ue.py'):
        cmd=[str(BLENDER),'--background','--factory-startup','--disable-autoexec','--threads','4',
             '--python-exit-code','1','--python',str(project/SOURCE/script),'--',str(stage)]
        log=root/(script+'.log')
        with log.open('xb')as stream:
            subprocess.run(cmd,cwd=stage,stdout=stream,stderr=subprocess.STDOUT,env=env,check=True)
        commands.append(dict(command=cmd,logHash=sha(log)))
    save(root/'generated.json',dict(inputs=inputs,commands=commands))
    return stage


def fbx(path):
    # Use Blender's binary reader. Do not resolve image paths or load embedded scripts.
    if 'io_scene_fbx' not in sys.modules:
        addon = types.ModuleType('io_scene_fbx')
        addon.__path__ = [str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
        sys.modules['io_scene_fbx'] = addon
    from io_scene_fbx.parse_fbx import parse
    doc,version=parse(str(path))
    nodes={n.id:n for n in doc.elems}
    names={0:'Root'}
    arrays,attributes={},[]
    def walk(node,key):
        for j,value in enumerate(node.props):
            if isinstance(value,array.array):
                arrays[f'{key}:{j}']=np.asarray(value)
            else:
                attributes.append((key,j,node.props_type[j],value))
        for n,child in enumerate(node.elems):
            walk(child,key+'/'+child.id.decode()+'@'+str(n))
    walk(nodes[b'GlobalSettings'],'global')
    for j,ob in enumerate(nodes[b'Objects'].elems):
        names[ob.props[0]]=(ob.id,*ob.props[1:])
        if ob.id in (b'Model',b'Geometry',b'Material',b'NodeAttribute'):
            for n,child in enumerate(ob.elems):
                walk(child,str(j)+'/'+child.id.decode()+'@'+str(n))
    links=[(x.props[0],names[x.props[1]],names[x.props[2]],*x.props[3:]) for x in nodes[b'Connections'].elems]
    return (version,list(names.values()),links,attributes),arrays


def compare(work,project):
    import runpy
    outputs=work/'Project/Work/Recovered'
    official=project/SOURCE
    require(read(outputs/'Delivery/asset_audit.json')==read(official/'Delivery/asset_audit.json'),'Wrong approved meshes')
    config=read(work/'Project/Tools/AssetHygiene/SourceConsolidation/StoneDust/edition.json')
    manifest=read(outputs/'UE/manifest.json')
    require(manifest==read(official/'UE/manifest.json'),'Material channels drifted')
    result={}
    for index,key in enumerate(KEYS):
        name=key+'.glb'
        current=official/'Delivery'/name
        produced=outputs/'Delivery'/name
        require(sha(produced)==sha(current),name)
        fbxname=key+'.fbx'
        source=official/'UE'/fbxname
        rebuilt=outputs/'UE'/fbxname
        meta,arrays=fbx(source)
        newmeta,newarrays=fbx(rebuilt)
        require(meta==newmeta and arrays.keys()==newarrays.keys() and arrays,'FBX transforms or material layout')
        evidence={}
        for attr,raw in arrays.items():
            new=newarrays[attr]
            require(raw.dtype==new.dtype and np.array_equal(raw,new),attr)
            evidence[attr]=dict(count=int(raw.size),digest=hashlib.sha256(raw.tobytes()).hexdigest())
        materials=manifest[key]['materials']
        policy=config['assets'][key]
        require(list(materials)==list(policy['slots']),key)
        tool=['apply_amethyst_stone.py','apply_blue_magic_dust.py'][index]
        overlays=runpy.run_path(str(work/'Project'/TOOL/tool))['recipe']()
        require(overlays==policy['variants'],tool)
        textures={}
        bindings={}
        for slot,record in materials.items():
            ref=policy['slots'][slot]
            expected=overlays[slot]['name'] if slot in overlays else ref['source']
            require(ref['material']==expected and ref['maps']==record['maps'],slot)
            bindings[ref['slot']]=expected
            for data in record['maps'].values():
                name=data['file']
                orig=official/'UE'/name
                new=outputs/'UE'/name
                require(sha(new)==sha(orig)==config['files'][name],name)
                textures[name]=dict(sha256=sha(new),channel=data['channel'],factor=data.get('factor',1))
        require(len(textures)==[4,8][index],key)
        result[key]=dict(delivery=sha(produced),approvedFBX=sha(source),producedFBX=sha(rebuilt),
                         fbxArrays=evidence,bindings=bindings,overlays=overlays,textures=textures)
    receipt={'commands':read(work/'generated.json'),'branches':result,'inputs':read(work/'inputs.json'),
             'ueLaunched':False,'published':False}
    save(work/'verified.json',receipt)
    return receipt


def checkout(root,project,recipes):
    require(root.absolute()==root.resolve() and root.is_relative_to(project/'Work') and not root.exists(),
            'Use a new directory under project Work')
    root.mkdir(parents=True,exist_ok=False)
    inputs={}
    for rec in recipes:
        for item in rec['inputs']:
            rel=Path(item['path'])
            require(not rel.is_absolute() and '..' not in rel.parts,rel)
            src=project/rel
            require(src.resolve()==src and sha(src)==item['sha256'],src)
            dst=root/'Project'/rel
            dst.parent.mkdir(exist_ok=True,parents=True)
            with dst.open('xb') as f:
                f.write(src.read_bytes())
            require(sha(dst)==item['sha256'],rel)
            inputs[rel.as_posix()]=sha(dst)
    save(root/'inputs.json',inputs)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target',type=Path)
    args=parser.parse_args()
    project=Path(__file__).resolve().parents[4]
    editions=project/'SourceAssets/ProductionMasters_20261228/StoneDustEditions'
    records=read(editions/'manifest.json')
    recipes=[]
    for task in ['MAT-AMETHYST-R01','MAT-DUST-R01','MAT-IMPORT-R01']:
        p=editions/(task+'.json')
        require(sha(p)==records[task] and read(p)['id']==task,task)
        recipes.append(read(p))
    work=args.target.absolute()
    checkout(work,project,recipes)
    produce(work)
    compare(work,project)
    print('Recovered approved geometry, surface maps and variant recipes:',work/'verified.json')


if __name__=='__main__':
    main()
