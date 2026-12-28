from paths import *
from screen import *
import subprocess,imageio_ffmpeg as ff
from PIL import ImageDraw,ImageFont
from scipy.signal import resample_poly
import soundfile as sf
from functools import lru_cache
@lru_cache(None)
def font(sz,bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc',sz)
def text(d,x,y,msg,size=26,color='#f2e8d8',anchor='lm',bold=False):
    d.text((x,y),msg,font=font(size,bold),fill=color,anchor=anchor)
def panel(w,h,back='#10181e'):return Image.new('RGB',(w,h),back)
def film():
    sc=Scene(864,486,4)
    prev=np.load(OLD/'poses.npz')['m']
    updated=sc.M
    first,last=2308,2548
    timeline=json.loads((FINAL/'Timeline.json').read_text(encoding='utf8'))
    cols=1732;rows=614
    wave,sr=sf.read(FINAL/'Motion.wav',dtype='float32',always_2d=True)
    src=wave[(first-1)*800:last*800].copy()
    src[:480]*=np.linspace(0,1,480)[:,None];src[-480:]*=np.linspace(1,0,480)[:,None]
    audio=WORK/'sprint.wav';sf.write(audio,np.concatenate([src,resample_poly(src,2,1,axis=0)]),sr,subtype='PCM_24')
    cmd=[ff.get_ffmpeg_exe(),'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{cols}x{rows}','-r','60','-i','pipe:0','-i',str(audio),
        '-c:v','libx264','-preset','veryfast','-threads','5','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest',str(MOV/'AP_Sprint_AB.mp4')]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    banner=panel(cols,62);d=ImageDraw.Draw(banner)
    text(d,26,30,'R1    /    原动作',24,'#b7c4c8',bold=True)
    text(d,895,30,'R2    /    方案 B · 左手离握摆臂',24,'#efc78c',bold=True)
    text(d,cols-24,30,'秋林飞雉   /   战术冲刺',19,'#a3b8bf','rm')
    try:
        for step in (1,2):
            for f in range(first,last+1):
                sc.M=prev;old=sc.draw(f)
                sc.M=updated;new=sc.draw(f)
                bar=panel(cols,66);d=ImageDraw.Draw(bar)
                name=next(q['title'] for q in timeline if q['start']<=f<=q['end'])
                text(d,25,34,'原速  1.0×' if step==1 else '慢放  0.5×',22,'#efc78c')
                text(d,cols//2,34,name,23,'#e2ebeb','mm',True)
                text(d,cols-30,34,'F  '+str(f),22,'#b9cecc','rm')
                d.rectangle((0,0,int(cols*(f-first)/(last-first)),2),fill='#d0a86f')
                pair=np.concatenate([old,np.full((486,4,3),15,'u1'),new],axis=1)
                frame=np.concatenate([np.array(banner),pair,np.array(bar)],axis=0)
                if f==2392 and step==1:Image.fromarray(frame).save(MOV/'AP_Sprint_AB.png')
                for j in range(step):proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait():raise RuntimeError('encode')
if __name__=='__main__':film()
