"""Decode the delivered videos and verify shot durations, frame counts and looping GIFs."""
from pathlib import Path
import os,sys
from shots import moves
from PIL import Image
import numpy as np,cv2,json
out=Path(os.environ['MOTH_REVIEW_OUT'])
work=Path(os.environ['MOTH_REVIEW_WORK'])
secs=0
clips={}
rows=[]
for key,clip,act,num,event in moves:
    ims=[]
    for wide in (0,1):
        stem=key+('-wide' if wide else '')
        cap=cv2.VideoCapture(str(out/(stem+'.mp4')))
        count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps=cap.get(cv2.CAP_PROP_FPS)
        assert count==(92 if key=='gust' and not wide else num)+33 and fps==(30 if wide and act<=10 else 60)
        duration=count/fps; secs+=duration
        ret=[]
        while True:
            ok,a=cap.read()
            if not ok:break
            n=len(ret)
            assert a.shape==(768,1280,3)
            if n in [event+16, (event+24 if key not in ('song','gust') else (123 if wide and key=='gust' else event+29))]:ims.append(cv2.resize(a,(400,240),interpolation=cv2.INTER_AREA))
            ret.append(round(float(a.mean()),1))
        assert len(ret)==count and min(ret)>8.
        clips[stem]={'frames':count,'fps':fps,'duration':duration}
        cap.release()
        if not wide or key=='gust':
            gif=Image.open(out/(stem+'.gif'))
            assert gif.info['loop']==0
            ms=0
            for i in range(gif.n_frames):
                gif.seek(i)
                ms+=gif.info['duration']
                gif.load()
            assert abs(ms/1000-duration)<.08
            clips[stem]['gif_frames']=gif.n_frames
            gif.close()
        print(stem,count,fps,round(duration,2),flush=True)
    rows.append(np.hstack(ims))
cv2.imwrite(str(work/'decoded.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,95])
for key in ('gust','song'):
    with Image.open(out/(key+'-pair.gif')) as pair:
        total=0
        assert pair.info['loop']==0
        for index in range(pair.n_frames):
            pair.seek(index)
            total+=pair.info['duration']
            pair.load()
        assert abs(total/1000-clips[key]['duration']-clips[key+'-wide']['duration'])<.08
v=cv2.VideoCapture(str(out/'CrimsonAntlerMoth-R6.mp4'))
rate=v.get(cv2.CAP_PROP_FPS)
n=0
while v.grab():n+=1
print(n,rate,n/rate,secs)
assert abs(n/rate-secs)<.1 and abs(rate-60)<.02
(work/'video.json').write_text(json.dumps(dict(clips=clips,combined_duration=secs,combined_fps=rate,combined_frames=n),indent=1))
