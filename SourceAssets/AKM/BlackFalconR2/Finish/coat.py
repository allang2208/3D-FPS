"""Make a lower-slope powder coat and link the revised surfaces without editing R1."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[3]
CONTENT=(PROJ/"Content").resolve()
ART=CONTENT.parent/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
DIR=ART/"R2/Finish"
BODY=ART/"R2/Body"
HOST=CONTENT.parent/"ArtProduction/AKMBlackFalcon/R2_CoatHost"
REL=Path("Weapons/AKMBlackFalcon/R2")
MESH=REL/"SM_AKM_BlackFalcon_Exterior.uasset"

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def write(p,d):
    temp=p.with_suffix(".partial.json")
    temp.write_text(json.dumps(d,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    temp.replace(p)


def maps():
    from PIL import Image
    import numpy as np
    DIR.mkdir(parents=True,exist_ok=True)
    base=ART/"R1/Surface"
    prefix="T_BF_Coat_"
    src=np.asarray(Image.open(base/(prefix+"NormalGL.png")).convert("RGB")).astype(float)/127.5-1.
    # Filter subtexel frequencies before lowering slopes. Large powder grain is retained.
    from scipy.ndimage import gaussian_filter
    slope=src[:,:,:2]/np.maximum(.01,src[:,:,2:])
    filtered=gaussian_filter(slope,(.55,.55,0),mode="wrap")*.43
    normal=np.dstack((filtered,np.ones(slope.shape[:2])))
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    Image.fromarray(np.uint8(np.rint((normal*.5+.5)*255))).save(DIR/(prefix+"R2_NormalGL.png"))
    orm=np.array(Image.open(base/(prefix+"ORM.png")).convert("RGB"))
    rough=orm[:,:,1].astype(float)/255.
    new=np.clip(.57+.72*(rough-rough.mean()),0.,1.)
    orm[:,:,1]=np.uint8(np.rint(new*255.))
    Image.fromarray(orm).save(DIR/(prefix+"R2_ORM.png"))
    write(DIR/"maps.json",dict(old_slope_rms=float(np.sqrt(np.mean(slope**2))),new_slope_rms=float(np.sqrt(np.mean(filtered**2))),
          old_rough_mean=float(rough.mean()),new_rough_mean=float(orm[:,:,1].mean()/255.),
          old_rough_std=float(rough.std()),new_rough_std=float(orm[:,:,1].std()/255.),
          metallic_mean=float(orm[:,:,2].mean()/255),base_color_sha256=sha(base/(prefix+"BaseColor.png"))))


def glb():
    source=BODY/"SM_AKM_BlackFalcon_Exterior.glb"
    raw=source.read_bytes();size=struct.unpack_from("<I",raw,12)[0]
    scene=json.loads(raw[20:20+size])
    payload=bytearray(raw[28+size:])
    for name in ("NormalGL","ORM"):
        stem="T_BF_Coat_"+name
        image,=[im for im in scene["images"] if im["name"]==stem]
        tex=(DIR/("T_BF_Coat_R2_"+name+".png")).read_bytes()
        # Repack original buffer views below so old bitmaps are not kept.
        image["name"]="T_BF_Coat_R2_"+name
        view=scene["bufferViews"][image["bufferView"]]
        payload.extend(b"\0"*(-len(payload)%4))
        view["byteOffset"]=len(payload);view["byteLength"]=len(tex)
        payload.extend(tex)
    compact=bytearray()
    for view in scene["bufferViews"]:
        offset=view.get("byteOffset",0);count=view["byteLength"]
        compact.extend(b"\0"*(-len(compact)%4))
        view["byteOffset"]=len(compact);compact.extend(payload[offset:offset+count])
    scene["buffers"][0]["byteLength"]=len(compact)
    compact.extend(b"\0"*(-len(compact)%4))
    desc=json.dumps(scene,ensure_ascii=False,separators=(",",":")).encode("utf8")
    desc+=b" "*(-len(desc)%4)
    (DIR/"SM_AKM_BlackFalcon_Exterior.glb").write_bytes(struct.pack("<4sIII4s",b"glTF",2,28+len(desc)+len(compact),len(desc),b"JSON")+desc+struct.pack("<I4s",len(compact),b"BIN\0")+compact)


def blend():
    import bpy
    mat=bpy.data.materials["BF_Coat"]
    nodes=[n for n in mat.node_tree.nodes if n.type=="TEX_IMAGE"]
    for role in ("NormalGL","ORM"):
        node,=[n for n in nodes if n.image and n.image.name.startswith("T_BF_Coat_"+role)]
        im=bpy.data.images.load(str(DIR/("T_BF_Coat_R2_"+role+".png")),check_existing=True)
        im.colorspace_settings.name="Non-Color";im.pack()
        node.image=im
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(DIR/"AKM_BlackFalcon_R2_Master.blend"))


def host():
    HOST.mkdir(parents=True,exist_ok=True)
    dst=HOST/"Content"/MESH;dst.parent.mkdir(parents=True,exist_ok=True)
    before=DIR/"Before";before.mkdir(exist_ok=True)
    for source in (CONTENT/MESH,BODY/"published.json",BODY/"R2_UE_readback.json"):
        if not (before/source.name).exists():shutil.copy2(source,before/source.name)
    shutil.copy2(before/MESH.name,dst)
    r1=REL.parent/"R1"
    if not (HOST/"Content"/r1).exists():
        subprocess.run(["cmd","/d","/c","mklink","/J",str(HOST/"Content"/r1),str(CONTENT/r1)],check=True)
    project=HOST/"CoatFinish.uproject"
    write(project,{"FileVersion":3,"Plugins":[{"Name":"PythonScriptPlugin","Enabled":True},{"Name":"EditorScriptingUtilities","Enabled":True}]})
    for phase in ("bind","read"):
        cmd=[r"E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe",str(project),"/Engine/Maps/Entry","-run=pythonscript",f"-script={HERE/'ue_coat.py'}",
             "-nullrhi","-NoAudio","-nosplash","-unattended","-nop4","-Multiprocess","-NoAssetRegistryCacheWrite","-NoZenAutoLaunch",f"-abslog={DIR/(phase+'.log')}"]
        with (DIR/(phase+"-console.log")).open("wb") as f:
            subprocess.run(cmd,env={**os.environ,"BF_COAT_OUTPUT":str(DIR),"BF_COAT_PHASE":phase},stdout=f,stderr=subprocess.STDOUT,check=True)


def publish():
    previous=read(DIR/"Before/published.json")
    target=CONTENT/MESH;stage=HOST/"Content"
    report=read(DIR/"surface_readback.json")
    baseline=read(DIR/"Before/R2_UE_readback.json")
    assert report['triangles']==baseline['triangles']
    assert all(n==o for n,o in zip(report["slots"],baseline["slots"],strict=True) if n["name"]!="BF_Coat")
    old=previous["sha256"];new=sha(stage/MESH)
    if sha(target) not in (old,new):raise RuntimeError("Published exterior changed while producing its coating")
    dest=CONTENT/REL/"Finish";dest.mkdir(parents=True,exist_ok=True)
    for source in (stage/REL/"Finish").glob("*.uasset"):
        dst=dest/source.name
        if dst.exists() and sha(dst)!=sha(source):raise RuntimeError("Existing finish differs: "+str(dst))
        if not dst.exists():
            temp=dst.with_suffix(".write");shutil.copy2(source,temp);temp.replace(dst)
    if sha(target)!=new:
        temp=target.with_suffix(".finish-stage");shutil.copy2(stage/MESH,temp);temp.replace(target)
    assert sha(target)==new
    maps_data=read(DIR/"maps.json")
    merged={**baseline,"slots":report["slots"],"sha256":new,"coat_readback":report["texture_parameters"]}
    write(BODY/"R2_UE_readback.json",merged)
    source_info={**previous,"sha256":new,"master":str(DIR/"AKM_BlackFalcon_R2_Master.blend"),"pbr_glb":str(DIR/"SM_AKM_BlackFalcon_Exterior.glb"),
                 "surface_revision":"R2 grazing finish","surface_receipt":str(DIR/"published.json")}
    source_info["materials"]["BF_Coat"]["mean_roughness"]=round(maps_data["new_rough_mean"],3)
    write(BODY/"published.json",source_info)
    write(DIR/"published.json",{"source_mesh":previous["asset"],"mesh_sha256":new,"before_mesh_sha256":old,
        "backup":str(DIR/"Before"/MESH.name),"readback":report,"texture_statistics":maps_data,
        "surface_packages":{i.name:sha(i) for i in dest.glob("*.uasset")},"master":source_info["master"],"pbr_glb":source_info["pbr_glb"],
        "body_readback":str(BODY/"R2_UE_readback.json"),"body_receipt":str(BODY/"published.json")})

if __name__=="__main__":
    if "--blend" in sys.argv:blend()
    else:
        for action in sys.argv[1:]:{"maps":maps,"glb":glb,"host":host,"publish":publish}[action]()
