"""Render the actual action board poses into MP4s with frame-accurate clip and event labels."""
from screen import *
import imageio_ffmpeg as ff, subprocess,soundfile as sf
from scipy.signal import resample_poly
import functools
TL=json.loads((FINAL/'Timeline.json').read_text(encoding='utf8'))
WAV=FINAL/'Motion.wav'
clips=[3,5,10,12]
mono=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',20)
reg=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',21)
bold=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',26)
def txt(line,xy,value,font,color,anchor='lm'):
    line.text(xy,value,font=font,fill=color,anchor=anchor)
def info(i,w,slow):
    q=TL[i];panel=Image.new('RGB',(w,80),'#10181e');d=ImageDraw.Draw(panel)
    txt(d,(28,40),f'{i+1:02d} / {len(TL):02d}',mono,'#e8bd7a')
    txt(d,(146,39),q['title'],bold,'#fcf6e9')
    txt(d,(388,42),q['id'].upper(),mono,'#9bb7bd')
    txt(d,(w-399,41),'0.5x   /   双机位' if slow else '1.0x   /   第一人称',reg,'#d6e3e1')
    a=np.asarray(panel).copy()
    return a
def strip(b,i,t,f):
    line=b.copy();l=len(line[0]);x=round(l*(t+1)/TL[i]['length'])
    line[:3]=[44,61,67];line[:3,:x]=[209,173,113]
    cv2.putText(line,f'F {f:04d}   {f/60:05.2f}s',(l-218,48),cv2.FONT_HERSHEY_SIMPLEX,.66,(222,232,231),1,cv2.LINE_AA)
    return line
def run(slow=False):
    if slow:
        w,h=864,486;fullw=2*w+4
        duration=sum(TL[i]['length'] for i in clips)
        wav=WORK/'HalfSpeed.wav'
        song,sr=sf.read(WAV,dtype='float32',always_2d=True)
        cuts=[]
        for i in clips:
            q=TL[i];pcm=song[(q['start']-1)*800:q['end']*800].copy()
            pcm[-500:]*=np.linspace(1,0,500)[:,None];cuts.append(pcm)
        sf.write(wav,resample_poly(np.concatenate(cuts),2,1,axis=0),sr,subtype='PCM_24')
        name='AP_Loading_05x';fps=30
    else:
        w,h=1280,720;fullw=w;fps=60;duration=TL[-1]['end'];wav=WAV;name='AP_All_60'
    T0=time.time()
    sc=Scene(w,h,4)
    mp=MOV/(name+'.mp4')
    cmd=[ff.get_ffmpeg_exe(),'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{fullw}x{h+80}','-r',str(fps),'-i','pipe:0','-i',str(wav),
        '-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','veryfast','-threads','6','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest',str(mp)]
    pipe=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    count=0
    try:
        for i in (clips if slow else range(len(TL))):
            item=TL[i];start=item['start'];end=item['end'];bar=info(i,fullw,slow)
            for f in range(start,end+1):
                primary=sc.draw(f)
                frame=primary
                if slow:
                    root=sc.M[f,54]@np.array([.10830,0,.06102,1])
                    t=f-start
                    a=np.clip((t-29)/21.,0.,1.)*np.clip((item['length']-t-13)/24.,0.,1.)
                    a=a*a*(3.-2.*a)
                    track=root[:3]+np.array([.0,.005,.041+.021*a])
                    other=basis(track,track+np.array([.252,-.196,.177]))
                    close=sc.draw(f,other,56.)
                    frame=np.concatenate([primary,np.full((h,4,3),17,'u1'),close],axis=1)
                    for n,evt in item['events']:
                        x=round((n+1)/item['length']*(fullw-1))
                        cv2.line(bar,(x,0),(x,12),(248,206,145),2)
                        if n<=t<n+12:
                            en={'seat_1':'SEAT  A','seat_2':'SEAT  B','eject_1':'EJECT','eject_2':'EJECT'}[evt]
                            if len([e for p,e in item['events'] if p==n and 'seat' in e])==2:en='SEAT  A + B'
                            cv2.putText(frame,en,(w+28,39),cv2.FONT_HERSHEY_DUPLEX,.73,(254,216,145),1,cv2.LINE_AA)
                panel=strip(bar,i,f-start,f)
                pipe.stdin.write(frame.tobytes());pipe.stdin.write(panel.tobytes());count+=1
                if f in ([646,1228] if slow else [101,600,646,1228,1580,2168]):
                    Image.fromarray(np.vstack([frame,panel])).save(MOV/(name+'_'+str(f)+'.jpg'),quality=95)
            print(name,count,'/',duration,round(time.time()-T0,1),flush=True)
    finally:
        pipe.stdin.close();exitcode=pipe.wait()
    if exitcode:raise RuntimeError(exitcode)
    print('saved',mp,mp.stat().st_size)
if __name__=='__main__':
    run('slow' in sys.argv)
