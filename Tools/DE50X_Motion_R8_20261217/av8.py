"""Read the multiplexed review files, compare sound sample times to assembled tracks, emit a review sheet."""
from show8 import *
import av
from PIL import Image
from scipy.signal import correlate
report={}
def probe(f):
    with av.open(str(f)) as mov:
        v=mov.streams.video[0];s=mov.streams.audio[0]
        y=np.concatenate([frame.to_ndarray().T for frame in mov.decode(s)])
        row=dict(video_frames=v.frames,fps=float(v.average_rate),rate=s.rate,audio_seconds=round(len(y)/s.rate,4),peak=float(abs(y).max()))
    wav=tmp/(f.stem+'.wav')
    if wav.exists() and abs(y).max()>.001:
        x,r=sf.read(wav,dtype='float32',always_2d=True)
        c=correlate(y[:,0],x[:,0],method='fft')
        row['lag_samples']=int(c.argmax()-len(x)+1)
    report[f.name]=row
    print(f.name,row['video_frames'],round(row['peak'],3),row.get('lag_samples'),flush=True)
for f in sorted(out.glob('*.mp4')):probe(f)
(root/'Media.json').write_text(json.dumps(report,indent=2))
im=Image.new('RGB',(1280,4*234))
for j,(key,frames) in enumerate([('ReloadDiff_1x',[0,29,58,88]),('fire_Wide_1x',[24,27,30,38])]):
    with av.open(str(out/(key+'.mp4'))) as video:
        for k,f in enumerate(video.decode(video=0)):
            if k in frames:im.paste(f.reformat(640,234,'rgb24').to_image(),(j*640,frames.index(k)*234))
im.save(work/'motion.jpg',quality=94)
