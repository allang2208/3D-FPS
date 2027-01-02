"""Read the independent generated outputs and compare them with the published edition."""
from pathlib import Path
import array
from collections import Counter
import hashlib
import sys
import types
import re
import numpy as np
from PIL import Image
from rebuild import HERE, BLENDER, GAME, SRC, TEX, PR, MASTER, ID, IMAGES, ROOT
from rebuild import build_index, sha, load, write, require

addon=types.ModuleType("io_scene_fbx")
addon.__path__=[str(BLENDER.parent/"5.1/scripts/addons_core/io_scene_fbx")]
sys.modules["io_scene_fbx"]=addon
from io_scene_fbx.parse_fbx import parse


def read_fbx(p):
    doc, version=parse(str(p))
    sections={node.id:node for node in doc.elems}
    objects=sections[b"Objects"].elems
    names={x.props[0]:(x.id,*x.props[1:]) for x in objects}
    names[0]=(b"root",)
    connections=[(x.props[0],names[x.props[1]],names[x.props[2]],*x.props[3:])
                 for x in sections[b"Connections"].elems]
    constants=[]
    arrays={}
    def inspect(node,key):
        for i,v in enumerate(node.props):
            addr=key+":"+str(i)
            if isinstance(v,array.array):
                arrays[addr]=np.asarray(v)
            else:
                constants.append((addr,v))
        counts=Counter()
        for sub in node.elems:
            inspect(sub,key+"/"+sub.id.decode()+"#"+str(counts[sub.id]))
            counts[sub.id]+=1
    inspect(sections[b"GlobalSettings"],"globals")
    for i,obj in enumerate(objects):
        if obj.id not in (b"Model",b"Material",b"Geometry",b"NodeAttribute"):
            raise RuntimeError("Unexpected dependency "+str(obj.id))
        for j,child in enumerate(obj.elems):
            inspect(child,str(i)+"/"+child.id.decode()+"#"+str(j))
    return (version,list(names.values()),connections,constants),arrays


def package(input_file):
    package=GAME/("Meshes" if input_file.suffix==".fbx" else "Textures")/(input_file.stem+".uasset")
    found=set(re.findall(rb'"FileMD5"\s*:\s*"([0-9a-fA-F]+)"',package.read_bytes()))
    target=hashlib.md5(input_file.read_bytes()).hexdigest()
    require({v.decode().lower() for v in found}=={target},package)
    return dict(importMD5=target,package=package.resolve().as_posix(),packageSHA256=sha(package))


def verify(job):
    require(job.resolve()==job and job.parent==ROOT/"Work/BookCook-01a2cd38",job)
    report=load(job/"run.json")
    traces=[step["trace"] for step in report["steps"]]
    require(report["id"]==ID and all(not t["blocked"] for t in traces),report["id"])
    require({f"Inputs/{k}.jpg" for k in IMAGES}.issubset(traces[0]["reads"]),"Missing raw illustrations")
    order=load(SRC/"mesh-audit.json")
    imported=load(SRC/"ue-import-receipt.json")
    expected={m["name"]:m for m in order["meshes"]}
    require(expected.keys()==traces[1]["objects"].keys(),"Mesh set")
    require(len(expected)==3 and not traces[1]["packed"],"Mesh count or external paths")
    if report["stage"]=="trial":
        audit=load(job/"mesh-audit.json")
        require(audit["meshes"]==order["meshes"] and
                audit["bookmark_anchors_z_cm"]==order["bookmark_anchors_z_cm"],"Bookmark anchors")
    report["bookmarkAnchorsCm"]=order["bookmark_anchors_z_cm"]
    meshes={}
    require({p.stem for p in (job/"Export").glob("*.fbx")}==set(expected),"FBX list")
    for name,spec in expected.items():
        require(traces[1]["objects"][name]["mesh"]==spec,name)
        slots=imported["meshes"][name]["slots"]
        require([s.split("->")[0] for s in slots]==spec["materials"],name)
        for slot in slots:
            mat=GAME/"Materials"/(slot.split("->")[1]+".uasset")
            require(mat.is_file(),mat)
        ref=SRC/"Export"/(name+".fbx")
        output=job/"Export"/ref.name
        meta,a=read_fbx(ref)
        other,b=read_fbx(output)
        require(meta==other and a.keys()==b.keys(),name+" object hierarchy, units or transforms")
        values={}
        for k,v in a.items():
            require(v.dtype==b[k].dtype and np.array_equal(v,b[k]),(name,k))
            values[k]=dict(count=len(v),dtype=str(v.dtype),sha256=hashlib.sha256(v.tobytes()).hexdigest())
        meshes[name]=dict(definition=spec,materialSlots=slots,source=sha(ref),generated=sha(output),
                          equalCount=len(a),arrays=values,structureEqual=True,**package(ref))
    illustrations={}
    base=load(PR/"CookingManual20261208/textures-manifest.json")
    addendum=load(SRC/"ue-etchings-import-receipt.json")
    increment={p.split(".")[-1] for p in addendum["saved"]}
    require(addendum["complete"] and increment=={"T_CookIllust_flour","T_CookIllust_dish_crystal_dumplings"},increment)
    require(set(base["textures"])|increment=={p.stem for p in TEX.glob("*.png")} and
            len(base["textures"])==31 and len(list((job/"Textures").glob("*.png")))==33,"Texture list")
    for p in sorted(TEX.glob("*.png")):
        generated=job/"Textures"/p.name
        source=sha(p)
        require(source==sha(generated),p)
        with Image.open(generated) as im:
            illustrations[p.stem]=dict(mode=im.mode,size=list(im.size),sha256=source,
                  baseSHA256=sha(job/"Foundation"/p.name),inkLayer=p.stem in increment,**package(p))
    require(report["accepted"]==build_index(),"Production inputs changed during run")
    for f,h in report["tools"].items():
        require(sha(HERE/f)==h,f)
    report.update(meshes=meshes,textures=illustrations,masterSHA256=sha(job/MASTER),
                  numericArrays=sum(d["equalCount"] for d in meshes.values()),pngExact=len(illustrations),
                  iconRendered=False,ueRun=False,passed=True)
    write(job/"evidence.json",report)
    print("Completed",job,report["numericArrays"],report["pngExact"],flush=True)
