import cv2,sys,json
from pathlib import Path
import numpy as np
from studio import Studio
from take_io import load_bear, TAKES
source,r3,stage=map(Path,sys.argv[1:4])
sys.path.insert(0,str(stage/'preview_lib'))
b=load_bear(source)
label=sys.argv[4] if len(sys.argv)>4 else 'fit'
meta=json.loads((stage/label/'clips.json').read_text())
a=np.load(stage/label/'Reactions.npz')
view=Studio(b,r3/'Exports/GrizzlyBear_R3.glb',(540,336),3.72,(0,.684,0))
for name in TAKES:
    d=stage/label/'frames'/name
    d.mkdir(parents=True,exist_ok=True)
    rows=[]
    for role,spec in meta.items():
        if spec['take']!=name: continue
        local=a[role]
        world=b.global_pose(local)
        for i in range(0,len(local)-1,2):
            frame=view.draw(world[i])
            idx=int(round((spec['source_s'][0]+i/60)*30))
            cv2.imwrite(str(d/f'{idx:03d}.jpg'),frame,[cv2.IMWRITE_JPEG_QUALITY,96])
            if i%18==0: rows.append(cv2.resize(frame,(290,180),interpolation=cv2.INTER_AREA))
    while len(rows)%4:rows.append(np.zeros_like(rows[0]))
    cv2.imwrite(str(stage/label/(name+'.jpg')),np.vstack([np.hstack(rows[i:i+4]) for i in range(0,len(rows),4)]))
