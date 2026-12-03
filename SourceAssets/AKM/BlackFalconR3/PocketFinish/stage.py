"""Stage, independently read back, and replace only the finished Black Falcon exterior."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import uuid

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
CONTENT=(PROJECT/"Content").resolve()
ART=CONTENT.parent/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
OUT=ART/"R3/PocketFinish"
RELEASE=CONTENT.parent/"ArtProduction/AKMBlackFalcon/R3_Release"
WORK=RELEASE/"PocketFinish"
HOST=WORK/"Host"
REL=Path("Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior.uasset")
BLENDER=Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
LIB=HERE.parent/"UEImport"
READBACKS=("imported.json","render-lod.json","mesh-check.json","R3.xyz","R3.tri","R3.mat")


def read(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def replace(src,dst):
    tmp=dst.with_name(dst.name+"."+uuid.uuid4().hex+".tmp")
    try:
        shutil.copy2(src,tmp);os.replace(tmp,dst)
    finally:
        if tmp.exists():tmp.unlink()


def write(dst,obj):
    temp=dst.with_name(dst.name+"."+uuid.uuid4().hex+".tmp")
    temp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    os.replace(temp,dst)


def stage(phase):
    rel=runpy.run_path(str(LIB/"release.py"))
    entry=rel["run"];entry.__globals__.update(BODY=OUT,BATCH=WORK,HOST=HOST,HERE=HERE)
    entry(phase)


def check():
    entry=runpy.run_path(str(LIB/"check_mesh.py"))["check"]
    entry.__globals__["BATCH"]=WORK;entry()
    # The finished top has a third (four-opening) decorative row. Use the
    # measured photo positions to identify the two requested rows, instead of
    # counting rows from the top and accidentally labelling the dorsal row.
    import numpy as np
    report=read(WORK/"mesh-check.json")
    art=read(OUT/"mesh.json")
    ref=read(ART/"R3/Body/reference-landmarks.json")
    m=art["photo_mapping"]
    vertices=np.fromfile(WORK/"R3.xyz","<f4").reshape(-1,3)
    y0,y1=art["fore_art_frame"][0],vertices[:,1].max()
    region=vertices[(vertices[:,1]>y0+.15*(y1-y0)) & (vertices[:,1]<y1-.08*(y1-y0))]
    z0,z1=region[:,2].min()-.15,region[:,2].max()+.15
    result={}
    for side,sideview in report["side_raster"].items():
        available=sideview["polymer_insets"]
        result[side]={}
        for name,photo_key in (("main","main_windows"),("lower","lower_slits")):
            matched=[]
            for left,top,right,bottom in ref[photo_key]:
                y=art["fore_art_frame"][0]+((left+right)/2-m["horizontal_origin"])*m["horizontal_scale"]
                z=m["vertical_offset"]+(m["vertical_origin"]-(top+bottom)/2)*m["vertical_scale"]
                cx,cz=(y-y0)/(y1-y0),(z-z0)/(z1-z0)
                matches=[c for c in available if c["aspect"]>2 and abs(c["longitudinal_fraction"]-cx)<.025 and abs(c["height_fraction"]-cz)<.035]
                if len(matches)!=1 or matches[0] in matched:raise ValueError((name,side,cx,cz,matches))
                matched.append(matches[0])
            pitch=float(np.median(np.diff(sorted(v["longitudinal_fraction"] for v in matched))))
            result[side][name]={"visible_segments":len(matched),"median_floor_width_to_pitch":round(float(np.median([v["longitudinal_size_fraction"] for v in matched]))/pitch,3),
                                "median_floor_w_over_h":round(float(np.median([v["aspect"] for v in matched])),2)}
    report["visible_rows"]["R3"]=result
    report["row_identification"]="Each reported main/lower floor uniquely matched to its de-rolled photograph landmark in both normalized image axes."
    write(WORK/"mesh-check.json",report)


def prepare():
    before=WORK/"Before";before.mkdir(parents=True,exist_ok=True)
    if not (before/"published.json").exists():
        baseline=read(RELEASE/"published.json")
        if baseline["sha256"]!=sha(CONTENT/REL):raise RuntimeError("The live exterior differs from its release receipt")
        for name in READBACKS+("published.json",):shutil.copy2(RELEASE/name,before/name)
        shutil.copy2(CONTENT/REL,before/REL.name)


def publish():
    old=read(WORK/"Before/published.json");old_check=read(WORK/"Before/mesh-check.json")
    report=read(WORK/"mesh-check.json");lod=read(WORK/"render-lod.json")
    dest=CONTENT/REL;mesh=HOST/"Content"/REL;new_hash=sha(mesh)
    if sha(dest) not in (old["sha256"],new_hash):raise RuntimeError("A parallel publication changed the live mesh")
    if sha(WORK/"Before"/REL.name)!=old["sha256"]:raise RuntimeError("Invalid restore copy")
    if not report["passed"] or report["source_package_sha256"]!=new_hash:raise RuntimeError("Staged geometry check failed")
    if any(v for k,v in report["sightline"].items() if "intersecting" in k):raise RuntimeError("Sightline interrupted")
    for side in ("1","-1"):
        for row in ("main","lower"):
            if report["visible_rows"]["R3"][side][row]["visible_segments"]!=old_check["visible_rows"]["R3"][side][row]["visible_segments"]:
                raise RuntimeError("Opening count differs")
    updated={**old,"sha256":new_hash,"triangles":lod["triangles"],"materials":lod["slots"],
             "master":str(OUT/"AKM_BlackFalcon_R3_PocketFinish_Master.blend"),
             "geometry_source":str(OUT/"SM_AKM_BlackFalcon_Exterior.fbx"),
             "pbr_glb":str(OUT/"SM_AKM_BlackFalcon_Exterior.glb"),
             "restore":str(mesh),"finish_recipe":str(HERE/"build.py"),"finish_authoring":str(OUT/"mesh.json"),
             "previous_finish_receipt":str(WORK/"Before/published.json"),"previous_finish_package":str(WORK/"Before"/REL.name),
             "checked_openings":str(WORK/"mesh-check.json")}
    # Each resource is replaced atomically. Restore the full prior receipt set
    # if any of the otherwise independent filesystem writes fails.
    try:
        if sha(dest)!=new_hash:replace(mesh,dest)
        for name in READBACKS:replace(WORK/name,RELEASE/name)
        write(RELEASE/"published.json",updated);write(ART/"R3/Body/published.json",updated)
        write(OUT/"published.json",updated)
    except BaseException:
        replace(WORK/"Before"/REL.name,dest)
        for name in READBACKS+("published.json",):replace(WORK/"Before"/name,RELEASE/name)
        write(ART/"R3/Body/published.json",old)
        raise
    print("POCKET_FINISH_PUBLISHED",new_hash,updated["triangles"],flush=True)


if __name__=="__main__":
    if "--" in sys.argv and "check" in sys.argv:check()
    elif sys.argv[-1]=="publish":publish()
    else:
        prepare()
        for phase in ("import","read"):stage(phase)
        subprocess.run([BLENDER,"-b","--factory-startup","-t","2","--python-exit-code","1","--python",__file__,"--","check"],check=True)
