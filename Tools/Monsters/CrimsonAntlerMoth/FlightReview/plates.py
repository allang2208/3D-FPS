from stage import *
def take(label,mode,moves,offset=0,count=None,x0=160):
    d=work/label
    d.mkdir(exist_ok=True)
    poses,labels=edit(moves,mode)
    labels=labels[offset:offset+count if count else None]
    (d/'frames.json').write_text(json.dumps(labels))
    start=time.monotonic()
    loc=0
    for i,row in enumerate(poses[offset:offset+len(labels)]):
        dst=d/f'{i:04}.jpg'
        # Re-evaluate every pose on reimport, even when the filenames did not change.
        img=render(row)
        cv2.imwrite(str(dst),img[:,x0:W-x0],[cv2.IMWRITE_JPEG_QUALITY,96])
        loc+=1
        if i%60==59:print(label,i+1,round(time.monotonic()-start,1),flush=True)
    print(label,'complete',len(labels),loc,flush=True)

camera(-18,26,443,30,(-13,-6,16))
take('fall','fall',ue)
take('death','death',ue)
take('finish','finish',ue)
take('prev-fall','fall',old)
take('prev-death','death',old)
if r5:camera(145,23,312,30,(-17,-14,-39))
else:camera(145,28,246,30,(-17,-14,-34))
take('hold','fall',ue,94,124,0)
if r5:
    camera(-54,14,441,32,(-9,-6,4))
    take('lift','fall',ue,192,118,0)
