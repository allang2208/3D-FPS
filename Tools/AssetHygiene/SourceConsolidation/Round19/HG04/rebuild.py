"""Re-author HG04 from the retained 11 FBX files. Never writes to the input tree."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("destination",type=Path)
    parser.add_argument("--weapons",type=Path,required=True)
    parser.add_argument("--tools",type=Path,default=Path(__file__).resolve().parents[4]/"Weapons")
    parser.add_argument("--blender",type=Path,required=True)
    args=parser.parse_args()
    base=args.destination.resolve()
    base.mkdir(parents=True,exist_ok=False)
    pkg="DesertEagleRearOptic_20261230"
    art=base/"ArtProduction/SourceAssets/Weapons"
    rec={}
    def stage(src,key,target=None):
        data=src.read_bytes()
        rec[key]=digest(data)
        if target:
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as fh: fh.write(data)
        return data
    scripts=[]
    for n in [1,2]:
        src,=(args.tools/pkg).glob("step%d_*.py"%n)
        raw=stage(src,"Tools/"+src.name)
        script=base/src.name
        scripts.append(script)
        script.write_bytes(raw.replace(b'os.getenv("FPS_ART_DATA", "F:/FPSGAMEData")',b'os.environ["FPS_ART_DATA"]'))
        for rel in re.findall(r'ART_ROOT / "([^"]+\.fbx)"',raw.decode("utf8")):
            stage(args.weapons/rel,rel,art/rel)
    if len(rec)!=13: raise ValueError("Expected 11 author inputs and 2 scripts")
    refs={}
    for name in ["Optics/optics_manifest.json","Bodies/bodies_morph_receipt.json"]:
        refs[name]=json.loads(stage(args.weapons/pkg/name,pkg+"/"+name))
    images={x.name:digest(stage(x,pkg+"/Optics/Textures/"+x.name)) for x in (args.weapons/pkg/"Optics/Textures").glob("*.png")}
    (base/"inputs.json").write_text(json.dumps(rec,indent=2))
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(("BLENDER","PYTHON","FPS_"))}
    env.update(FPS_ART_DATA=str(base),TEMP=str(base),TMP=str(base),BLENDER_USER_RESOURCES=str(base/"resources"),PYTHONDONTWRITEBYTECODE="1")
    for script in scripts:
        with (base/(script.stem+".log")).open("wb") as log:
            subprocess.run([str(args.blender.resolve()),"-b","--factory-startup","--disable-autoexec","-t","2","--python-exit-code","48","--python",str(script)],env=env,cwd=base,stdout=log,stderr=subprocess.STDOUT,check=True)
    def metrics(x):
        if isinstance(x,dict):return {k:metrics(v) for k,v in x.items() if k!="bytes"}
        if isinstance(x,list):return list(map(metrics,x))
        if isinstance(x,str) and ("/" in x or "\\" in x):return Path(x).name
        return x
    result={}
    for name,ref in refs.items():
        rebuilt=json.loads((art/pkg/name).read_text())
        result[name]=metrics(rebuilt)==metrics(ref)
    result["png"]=len(images)==7 and images=={x.name:digest(x.read_bytes()) for x in (art/pkg/"Optics/Textures").glob("*.png")}
    result["9_bodies"]=len(list((art/pkg/"Bodies/FBX").glob("*.fbx")))==9
    result["9_optic_LODs"]=len(list((art/pkg/"Optics/FBX").glob("*.fbx")))==9
    (base/"compare.json").write_text(json.dumps(result,indent=2))
    print(result)
    if not all(result.values()):raise SystemExit(3)

if __name__=="__main__":main()
