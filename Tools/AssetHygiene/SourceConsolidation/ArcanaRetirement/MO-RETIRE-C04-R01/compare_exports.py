"""Compare full FBX property trees and all connections with a one-to-one transient ID mapping."""
import sys,types,hashlib,json
from pathlib import Path
def require(q,n):
    if not q:raise ValueError(n)
def nodes(root,base=''):
    for x in root.elems:
        path=base+'/'+x.id.decode('utf8')
        yield path,bytes(x.props_type),len(x.elems),x.props
        yield from nodes(x,path)
def identical(first,second,blender):
    pkg=types.ModuleType('io_scene_fbx')
    pkg.__path__=[str(blender.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=pkg
    from io_scene_fbx.parse_fbx import parse
    a,v=parse(str(first));b,w=parse(str(second))
    x=list(nodes(a));y=list(nodes(b))
    require(v==w and len(x)==len(y),first)
    mapping={0:0};metrics=dict(nodes=len(x),relations=0,timestamp=0,workfile=0)
    for (tag,t,n,vals),(tag2,t2,n2,other)in zip(x,y):
        require((tag,t,n,len(vals))==(tag2,t2,n2,len(other)),tag)
        if (tag.startswith('/Objects/')and tag.count('/')==2)or tag=='/Documents/Document':
            require(isinstance(vals[0],int) and vals[0]not in mapping and vals[1:]==other[1:],tag)
            mapping[vals[0]]=other[0];continue
        if tag=='/Connections/C':
            require([vals[0],mapping[vals[1]],mapping[vals[2]],*vals[3:]]==other,tag)
            metrics['relations']+=1;continue
        if vals==other:continue
        if tag.startswith('/FBXHeaderExtension/CreationTimeStamp/'):
            require(len(vals)==1 and all(isinstance(s,int)for s in (vals[0],other[0])),tag)
            metrics['timestamp']+=1;continue
        if tag=='/FBXHeaderExtension/SceneInfo/Properties70/P'and vals[0]==b'Original|ApplicationNativeFile':
            require(vals[:-1]==other[:-1] and Path(vals[-1].decode()).name==Path(other[-1].decode()).name,tag)
            metrics['workfile']+=1;continue
        raise ValueError((tag,str(vals)[:80],str(other)[:80]))
    require(len(mapping)==len(set(mapping.values()))and metrics['relations']>0,'non-unique FBX id')
    return dict(**metrics,remapped=len(mapping)-1,version=v)
