"""Generate all views in one uniform projection from an in-memory GMA assembly."""
from source import WORK, assembly
from projection import project, CAMERAS
from PIL import Image
import json, argparse

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--scale",type=int,default=9600)
    args=parser.parse_args()
    parts,receipt=assembly()
    receipt['scale']=args.scale
    receipt['views']={}
    out=WORK/"Views"
    out.mkdir(parents=True,exist_ok=True)
    for key,cam in CAMERAS.items():
        rgba,lines=project(parts,key,args.scale)
        im=Image.fromarray(rgba)
        im.save(out/(key+".png"),compress_level=4)
        (out/(key+".json")).write_text(json.dumps(lines,separators=(',',':')),encoding="ascii")
        receipt['views'][key]=dict(canvas=im.size,axes=cam.tolist(),segments=len(lines))
        print(key,im.size,len(lines),flush=True)
    (WORK/"assembly.json").write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding="utf8")
