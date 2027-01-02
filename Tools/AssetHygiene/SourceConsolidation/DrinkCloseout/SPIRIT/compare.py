"""Read-only FBX evaluation. Normalise document object IDs, and resolve texture paths by file name."""
import array,types,sys
from pathlib import Path
from collections import Counter
import hashlib,json
from pipeline import BLENDER, ROOT, RECIPE, LIB, WORK, check, sha, load, save, stage_inputs
from PIL import Image

package=types.ModuleType("io_scene_fbx")
package.__path__=[str(BLENDER.parent/"5.1/scripts/addons_core/io_scene_fbx")]
sys.modules["io_scene_fbx"]=package
from io_scene_fbx.parse_fbx import parse


def digest(x):
    return hashlib.sha256(repr(x).encode()).hexdigest()


def decode(path):
    tree,version=parse(str(path))
    sections={q.id:q for q in tree.elems}
    entities=sections[b"Objects"].elems
    indexes={o.props[0]:i for i,o in enumerate(entities)}
    indexes[0]=-1
    edges=[(e.props[0],indexes[e.props[1]],indexes[e.props[2]],*e.props[3:]) for e in sections[b"Connections"].elems]
    arrays={}
    def visit(node,route,entity=False):
        values=[]
        for part in node.props[int(entity):]:
            if isinstance(part,array.array):
                check(route not in arrays,route)
                arrays[route]=[part.typecode,len(part),hashlib.sha256(part.tobytes()).hexdigest()]
            elif isinstance(part,bytes) and part.lower().endswith(b".png"):
                values.append(part.replace(b"\\",b"/").split(b"/")[-1])
            else:values.append(part)
        kids=[]
        for i,c in enumerate(node.elems):
            kids.append(visit(c,route+"/"+c.id.decode()+str(i)))
        return (node.id,bytes(node.props_type),values,kids)
    global_settings=visit(sections[b"GlobalSettings"],"settings")
    meta=[visit(o,o.id.decode()+str(i),True) for i,o in enumerate(entities)]
    names={t:[o.props[1].split(b'\0')[0].decode() for o in entities if o.id==t.encode()]
           for t in ("Model","Material","Geometry","Video")}
    return dict(arrays=arrays,names=names,structure=digest((meta,edges)),unitsAndAxes=digest(global_settings),version=version)


def simple(q):
    if isinstance(q,str)and q.lower().endswith((".fbx",".png")):return Path(q).name
    if isinstance(q,dict):return {k:simple(v) for k,v in q.items()}
    return q


def compare(job):
    mode,tag=job.name,job.parent.name
    check(job.resolve()==job and job.parents[2]==WORK,job)
    base=ROOT/"SourceAssets"/RECIPE[tag][0]
    produced=job/"Produce"
    record=load(job/"production.json")
    entry=LIB/tag/"entry.json"
    check(load(entry)==stage_inputs(tag,base),entry)
    check(record["fingerprints"]==load(entry)["fingerprints"],"Input identity")
    ref=load(job/"Compare/profiles.json")
    current=load(produced/"profiles.json")
    check(current and current==ref,"Authoring scenes (geometry, parenting, transforms, UVs or shader slots) differ")
    for pattern in ("Textures/*.png","Export/*.fbx"):
        check(sorted(x.name for x in base.glob(pattern))==sorted(x.name for x in produced.glob(pattern)),pattern)
    png,fbx={},{}
    for p in sorted((base/"Textures").glob("*.png")):
        other=produced/"Textures"/p.name
        with Image.open(other)as im:
            png[p.name]=dict(reference=sha(p),generated=sha(other),pixels=list(im.size),mode=im.mode)
        check(sha(p)==sha(other),p)
    # A few original import extractors left .fbm copies; link each to its real texture source.
    aliases={}
    for p in sorted((base/"Export").glob("*.fbm/*.png")):
        original=base/"Textures"/p.name
        check(sha(p)==sha(original),p)
        aliases[p.relative_to(base).as_posix()]=dict(texture=original.relative_to(base).as_posix(),sha256=sha(p))
    for p in sorted((base/"Export").glob("*.fbx")):
        other=produced/"Export"/p.name
        a,b=decode(p),decode(other)
        check(a["arrays"]==b["arrays"],(p.name,"array difference"))
        check(a==b,(p.name,[(k,a[k],b[k])for k in a if a[k]!=b[k]]))
        fbx[p.name]=dict(reference=sha(p),generated=sha(other),exactArrays=len(a["arrays"]),**a)
    check((len(png),len(fbx))==((15,6) if tag=="SPIRIT" else (6,1)),tag)
    manifest=load(base/"manifest.json")
    check(simple(manifest)==simple(load(produced/"manifest.json")),"manifest")
    check(all(not f['blocked'] for f in record["access"]),"read isolation")
    check(stage_inputs(tag,base)==load(entry),"source drift")
    helpers={p.relative_to(ROOT).as_posix():sha(p) for p in [
        LIB/"SPIRIT"/"pipeline.py",LIB/"SPIRIT"/"worker.py",LIB/"SPIRIT"/"compare.py",
        LIB/tag/"rebuild.py",entry]}
    record.update(passed=True,entry=entry.as_posix(),tools=helpers,
                  manifest=manifest,scenes=ref,textures=png,imports=fbx,extractorCopies=aliases,
                  exactArrays=sum(x['exactArrays']for x in fbx.values()),iconRendered=False,ueRun=False,
                  limits="FBX creation information, internal IDs and absolute paths are machine dependent. Check numeric arrays, object/material graph, transforms, units and textures.")
    save(job/"evidence.json",record)
    print(tag,mode,len(fbx),record["exactArrays"],len(png),"accepted",flush=True)
