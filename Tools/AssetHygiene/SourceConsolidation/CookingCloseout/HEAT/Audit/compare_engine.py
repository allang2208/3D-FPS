"""Cross-check an authorized read-only commandlet receipt against each saved UE 5.8 LOD."""
import json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import struct
from reconcile import NAMES,PKG,ROOT,blocks,mesh_layers,need,load,sha,np,EXPORT,collision,bind_layers

def sections(b,count):
    # UE 5.8 non-cooked asset, tagged FMeshSectionInfoMap. Keys pack LOD and section.
    names=bind_layers.names(b)
    def tag(key):
        return struct.pack('<ii',names.index(key),0)
    sig=tag('SectionInfoMap')+tag('StructProperty')
    need(b.count(sig)==1,'Unsupported section header')
    p=b.index(sig)
    need(b[p+20:p+28]==tag('MeshSectionInfoMap') and b[p+57:p+65]==tag('MapProperty'),'Section schema changed')
    size=bind_layers.num(b,p+44)
    need(size==89+166*count*3 and bind_layers.num(b,p+126)==count*3,'Unexpected map size')
    result=[{} for i in range(3)]
    for z in range(count*3):
        q=p+134+z*166
        need(b[q:q+16]==tag('MaterialIndex')+tag('IntProperty') and bind_layers.num(b,q+20)==4,'Invalid section')
        lod,section=divmod(bind_layers.num(b,q-4),65536)
        need(0<=lod<3 and section not in result[lod],section)
        result[lod][section]=bind_layers.num(b,q+25)
    return [[row[j] for j in range(count)] for row in result]

def crosscheck(folder):
    details=load(folder/'capture.json')
    pins=load(Path(__file__).with_name('pairs.json'))['pairs']
    need(set(details['meshes'])==set(NAMES)and not details['save'],details['ticket'])
    result={}
    for n in NAMES:
        d=load(folder/(n+'.json'))
        p=PKG/(n+'.uasset')
        need(d['sha256']==sha(p)==pins[n]['package']==details['meshes'][n]['hash'],n)
        b=p.read_bytes()
        saved=list(blocks.blocks(b))
        need(len(d['lods'])==len(saved)==3,n)
        details_per_lod=[]
        table=sections(b,len(d['materials']))
        for i,h in enumerate(saved):
            serial=b''.join(blocks.decode(b,h))
            need(hashlib.sha256(serial).hexdigest()==pins[n]['sourceGeometry'][i],n)
            el,layout=mesh_layers.parse(serial)
            z=d['lods'][i];tri=el['Triangles__VertexInstanceIndex']
            x={'positions':el['Vertices__Position'],'faces':el['VertexInstances__VertexIndex'][tri],
               'uv':el['VertexInstances__TextureCoordinate'][tri],'normals':el['VertexInstances__Normal'][tri],
               'materials':el['Triangles__PolygonGroupIndex']}
            need(z['numUV']==1 and all(np.array_equal(q,z[k])for k,q in x.items()),(n,i))
            slots=layout['names']['PolygonGroups__ImportedMaterialSlotName']
            need(sorted(table[i])==list(range(len(slots))),(n,i,table[i]))
            need([d['materials'][j]['name'] for j in table[i]]==slots,(n,i,slots))
            need(sha(EXPORT/(n+'_LOD%d.fbx'%i))==pins[n]['lods'][i],(n,i))
            details_per_lod.append(dict(index=i,vertices=len(x['positions']),triangles=len(tri),compared=list(x),exact=True,
                                        sectionToGlobalSlot=table[i],resolvedSlots=slots))
        box=collision(b,load(EXPORT/'cooking_props_manifest.json')['assets'][n]['colliders'])
        need(len(d['boxes'])==1 and d['boxes'][0]==dict(center=list(box['center']),size=box['size'],rpy=list(box['rotation'])),n)
        bindings={}
        for mat in d['materials']:
            a=mat['asset']
            need(a and a.startswith('/Game/'),a)
            bindings[a]=sha(ROOT/'Content'/(a.split('.')[0][6:]+'.uasset'))
        result[n]=dict(package=d['package'],packageHash=d['sha256'],captureHash=sha(folder/(n+'.json')),
            materials=d['materials'],bindingHashes=bindings,box=box,lods=details_per_lod)
    return dict(id='CK-HEAT-R01',engine=details['engine'],ticket=details['ticket'],scope='Saved UE source models at LOD 0, 1 and 2. No package writes, no runtime tests.',reference=sha(Path(__file__).with_name('pairs.json')),assets=result,passed=True)
if __name__=='__main__':
    d=Path(sys.argv[1]).resolve()
    need(d.parent==ROOT/'Work/CookClose-01a2cd38' and d.name.startswith('source-'),d)
    report=crosscheck(d)
    with (d/'verified.json').open('x',encoding='utf8')as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(report['ticket'],report['engine'],len(report['assets']),'assets verified')
