"""Publish the finished Cycles stills without touching the R1 original or any game file."""
import os,shutil,json,hashlib,struct
from pathlib import Path
tool=Path(__file__).resolve().parent
work=tool.parents[1]/'Work'/tool.name/'Exterior_R1'/'final'
out=Path(os.environ.get('FPS_WEAPON_REVIEW_ROOT','F:/FPSGAMEData/ArtReviews/Weapons'))/tool.name/'Exterior_R1'
out.mkdir(parents=True,exist_ok=True)
rows=[]
def publish(source):
    dest=out/source.name
    if dest.exists():
        if dest.read_bytes()!=source.read_bytes():raise FileExistsError(dest)
        return
    with source.open('rb') as a,dest.open('xb') as b:
        shutil.copyfileobj(a,b,1024*1024)
for mark in ('Hero','Reverse','Profile','Grip','Rear'):
    f=work/('D9_'+mark+'.png')
    raw=f.read_bytes()
    w,h=struct.unpack_from('>II',raw,16)
    rows.append(dict(path=f.name,size=[w,h],sha256=hashlib.sha256(raw).hexdigest()))
    publish(f)
receipt=work/'Plates.json'
receipt.write_text(json.dumps(dict(model='Model_R1_1/D9_1911_Master_R1_1.blend',renderer='Blender 5.1 Cycles CPU',shots=rows),indent=2))
publish(receipt)
print('Published',out,[(x['path'],x['size']) for x in rows])
