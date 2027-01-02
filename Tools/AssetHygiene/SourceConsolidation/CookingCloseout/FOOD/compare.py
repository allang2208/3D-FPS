"""Read the approved FBX references only once the isolated producer has exited."""
import array
from collections import Counter
import hashlib
from pathlib import Path
import sys
import types
from rebuild import BLENDER, SRC, EXTRA, VAR, sha, require


def parsed(p):
    if 'io_scene_fbx' not in sys.modules:
        pkg=types.ModuleType('io_scene_fbx')
        pkg.__path__=[str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
        sys.modules['io_scene_fbx']=pkg
    from io_scene_fbx.parse_fbx import parse
    doc,revision=parse(str(p))
    objects=next(n for n in doc.elems if n.id==b'Objects')
    identity={obj.props[0]:(i,obj.id,*obj.props[1:])for i,obj in enumerate(objects.elems)}
    identity[0]=(b'root',)
    edges=next(n for n in doc.elems if n.id==b'Connections')
    connections=[(n.props[0],identity[n.props[1]],identity[n.props[2]],*n.props[3:])for n in edges.elems]
    const=[]
    fields={}
    def extract(node,addr):
        for i,item in enumerate(node.props):
            key=addr+':'+str(i)
            if isinstance(item,array.array):
                fields[key]=(item.typecode,len(item),hashlib.sha256(item.tobytes()).hexdigest())
            else:
                const.append((key,item))
        counts=Counter()
        for child in node.elems:
            extract(child,addr+'/'+child.id.decode()+'#'+str(counts[child.id]))
            counts[child.id]+=1
    extract(next(e for e in doc.elems if e.id==b'GlobalSettings'),'GlobalSettings')
    for i,o in enumerate(objects.elems):
        for j,n in enumerate(o.elems):
            extract(n,o.id.decode()+'#'+str(i)+'/'+n.id.decode()+'#'+str(j))
    return (revision,list(identity.values()),connections,const),fields


def compare(group,job,entry,execution):
    targets={'SM_'+mesh+'_LOD'+str(lod)+'.fbx' for mesh in entry['targets']for lod in (0,1,2)}
    dest=job/'isolated'/'output'
    trace=execution['trace']
    require(targets==set(trace['files'])=={f.name for f in dest.glob('*.fbx')},'unexpected file set')
    accepted_inputs=set(trace['images'])|{p for p in trace['paths']if p.endswith(('.py','.npy'))}
    # Blender may re-open the running worker for a diagnostic line number.
    require(sha(job/'isolated/worker.py')==entry['worker'],'worker digest')
    accepted_inputs.discard('worker.py')
    require(accepted_inputs==set(entry['files']),str(accepted_inputs.symmetric_difference(entry['files'])))
    require(not any((job/'isolated').rglob('*.pyc')),'local bytecode found')
    results={}
    masks=0
    for name in sorted(targets):
        generated=dest/name
        source=EXTRA/VAR[group][1] if name.startswith(('SM_Ingredient_Flour_','SM_CookingPiece_Dumpling_','SM_Dish_CrystalDumplings_')) else SRC
        reference=source/'Export'/name
        require(sha(generated)==trace['files'][name]['sha256'],name)
        require(reference.is_file() and reference.resolve()==reference,reference)
        before=sha(reference)
        struct_ref,values_ref=parsed(reference)
        struct_new,values_new=parsed(generated)
        if struct_ref!=struct_new:
            for k,(x,y) in enumerate(zip(struct_ref,struct_new)):
                if x!=y:
                    print(name,'difference',k,str(next(((u,v) for u,v in zip(x,y)if u!=v),None))[:512])
            raise RuntimeError('structure mismatch '+name)
        diff=[k for k in set(values_new)|set(values_ref)if values_ref.get(k)!=values_new.get(k)]
        require(values_ref and not diff,(name,diff))
        require(sha(reference)==before,reference)
        results[name]=dict(reference=reference.as_posix(),sourceSHA256=before,exportSHA256=sha(generated),arrays=values_ref,
                           structuralMatch=True,materialSlots=trace['files'][name]['slotNames'])
        masks+=len(values_ref)
    return dict(totalArrays=masks,exactArrays=masks,fbx=results,files=len(targets),
                comparison='FBX version, globals, object tree, material slots, connections, geometry, all numeric arrays, UVs, normals and material properties. Ignore date, document metadata and transient object IDs.',
                sources='Procedural scripts, approved local texture inputs and dish displacement fields. No reference FBX in the production process.')
