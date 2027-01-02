"""Read reference exports only after both production workers have finished."""
from pathlib import Path
import array
import hashlib
import json
import re
import sys
import types
from collections import Counter
from PIL import Image
import numpy as np


def check(test,message):
    if not test:
        raise RuntimeError(message)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def decode(p,blender):
    ns=types.ModuleType("io_scene_fbx")
    ns.__path__=[str(blender.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=ns
    from io_scene_fbx.parse_fbx import parse
    root,version=parse(str(p))
    groups={n.id:n for n in root.elems}
    names={obj.props[0]:(obj.id,*obj.props[1:]) for obj in groups[b'Objects'].elems}
    names[0]=(b'Root',)
    graph=[(n.props[0],names[n.props[1]],names[n.props[2]],*n.props[3:])for n in groups[b'Connections'].elems]
    arrays={}
    attrs=[]
    def walk(node,path):
        for i,prop in enumerate(node.props):
            if isinstance(prop,array.array):
                arrays[path+':'+str(i)]=np.asarray(prop)
            else:
                attrs.append((path,i,prop))
        ids=Counter()
        for sub in node.elems:
            ids[sub.id]+=1
            walk(sub,path+'/'+sub.id.decode()+'#'+str(ids[sub.id]))
    for i,obj in enumerate(groups[b'Objects'].elems):
        if obj.id in (b'Geometry',b'Model',b'NodeAttribute',b'Material'):
            for j,field in enumerate(obj.elems):
                walk(field,f'{i}/{j}/'+field.id.decode())
    walk(groups[b'GlobalSettings'],'properties')
    return (version,list(names.values()),graph,attrs),arrays


def source_tag(name,source,base):
    d=(base/(name+'.uasset')).read_bytes()
    match=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([^"]+)"',d))
    check(len(match)==1,(name,match))
    path,md5=next(iter(match))
    check(Path(path.decode()).name==source.name and md5.decode().lower()==hashlib.md5(source.read_bytes()).hexdigest(),source)
    return dict(packageHash=hashlib.sha256(d).hexdigest(),imported=path.decode(),importMD5=md5.decode())


def evaluate(box,src,prod,blender):
    content=src.parents[3]/'Content/Building/AlchemyManual20261221'
    meshes=json.loads((box/'model.json').read_bytes())['meshes']
    check(meshes==json.loads((src/'mesh-audit.json').read_bytes()),'Scene details differ')
    result={}
    for name,profile in meshes.items():
        a,b=[p/'Export'/(name+'.fbx')for p in (src,box)]
        meta,values=decode(a,blender)
        newmeta,out=decode(b,blender)
        check(meta==newmeta and values.keys()==out.keys(),('FBX structure',name))
        diff=[k for k in values if not np.array_equal(values[k],out[k])]
        check(not diff,(name,diff))
        result[name]=dict(profile=profile,reference=sha(a),rebuilt=sha(b),structureEqual=True,arrays=len(values),
            arraysExact=len(values),**source_tag(name,a,content/'Meshes'))
    textures={}
    originals={p.name:p for p in (prod/'Textures').glob('*.png')}
    generated={p.name:p for p in (box/'Textures').glob('*.png')}
    check(len(originals)==53 and originals.keys()==generated.keys(),originals.keys()^generated.keys())
    for filename,a in originals.items():
        b=generated[filename]
        with Image.open(a) as ref, Image.open(b) as current:
            check(ref.size==current.size and ref.mode==current.mode, filename)
            delta=np.abs(np.asarray(ref,dtype=np.int16)-np.asarray(current,dtype=np.int16))
            peak=int(delta.max())
            textures[filename]=dict(reference=sha(a),generated=sha(b),byteEqual=sha(a)==sha(b),size=ref.size,
                mode=ref.mode,maxChannelDelta=peak,changedChannels=int(np.count_nonzero(delta)),
                meanChannelDelta=float(delta.mean()),**source_tag(a.stem,a,content/'Textures'))
    check(len(result)==3,'Mesh count')
    for name,x in textures.items():
        # Edge can round a handful of channel values differently on the multiplied paper border.
        if name=='T_AlchemyManual_Paper.png':
            check(x['maxChannelDelta']<=1 and x['changedChannels']<=16,(name,x))
        else:
            check(x['byteEqual'], (name,x))
    return dict(meshes=result,textures=textures,arrayCount=sum(x['arrays']for x in result.values()),
                pngExact=sum(x['byteEqual']for x in textures.values()),
                pixelExact=sum(x['maxChannelDelta']==0 for x in textures.values()))
