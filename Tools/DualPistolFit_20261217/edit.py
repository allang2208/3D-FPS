"""First-person review edit. No frame synthesis. The slow cut shows each original 60 Hz sample at 30 fps."""
from rig import *
from PIL import ImageFont,Image,ImageDraw
import cv2,subprocess,imageio_ffmpeg as ff,soundfile as sf
F=ff.get_ffmpeg_exe()
W,H=1600,900
header=96
timeline=json.loads((studio/'Timeline.json').read_text(encoding='utf8'))
start=np.cumsum([0]+[s['end'] for s in timeline[:-1]])
timecode=lambda i:f'{int(i//3600):02d}:{int(i//60)%60:02d}.{int(i%60/60*100):02d}'
def font(file,size):return ImageFont.truetype('C:/Windows/Fonts/'+file,size)
heavy=font('msyhbd.ttc',27);label=font('msyh.ttc',20);code=font('consolab.ttf',20)
tall=font('bahnschrift.ttf',26);mini=font('bahnschrift.ttf',18);mid=font('msyhbd.ttc',23)
sides=['#6bd8cc','#f2b36f'];white='#f3f6f7';muted='#9caebb';ink='#0d151f'
def state(c,i,s):
    tag='待机';side='rl'[s];track=c['tracks'][s]
    dry=bool(any(f==0 and a=='draw_empty' for f,h,a,*_ in c['events']))
    for f,h,a,*duration in c['events']:
        if i<f:continue
        x=i-f
        if h not in [side,'b']:
            if a=='strike' and x<=40:tag='收臂让位'
            if a=='inspect' and x<139:tag='外移让位'
            continue
        if a in ('equip','draw_empty'):dry=a=='draw_empty';tag=('空仓拔枪' if dry else '拔枪') if x<39 else '待机'
        if a=='holster':tag='收枪'
        if a in ('fire','last'):
            dry=a=='last'
            tag=('末发' if dry else '开火') if x<11 else '待机'
        if a in ('reload','reload_empty'):
            _,_,out,seat,ready,end=next(q for q in track['tags'] if q[1]==f)
            dry=dry and i<ready
            tag=('空仓换弹' if a=='reload_empty' else '换弹') if i<out else '甩匣' if i<out+21 else '换匣' if i<seat else '入匣' if i<seat+11 else '复进' if i<ready+9 and a=='reload_empty' else '回握' if i<end else '待机'
        if a=='inspect':tag='检视' if x<=138 else '待机'
        if a=='strike':tag='近战' if x<22 else '回握' if x<48 else '待机'
        if a in ('walk','sprint'):tag=('冲刺' if a=='sprint' else '行走') if x<duration[0] else '待机'
    if tag=='待机' and dry:tag='后锁'
    return tag
@lru_cache(None)
def label_base(j,part,l,r,slow):
    a=Image.new('RGB',(W,header),ink);d=ImageDraw.Draw(a)
    c=timeline[j];_,zh,en=c['labels'][part]
    for s,name in enumerate([r,l]):
        tone=sides[s];x=1312 if s==0 else 36
        d.rounded_rectangle((x,25,x+42,67),5,fill=tone)
        d.text((x+21,47),'RL'[s],fill=ink,font=tall,anchor='mm')
        d.text((x+61,16),'NIGHTJAR  N9' if c['guns'][s]=='N' else 'DE-50X',font=tall,fill=white)
        d.text((x+61,50),name,font=label,fill=tone)
    d.line([303,22,303,73],fill='#374454');d.line([1280,22,1280,73],fill='#374454')
    d.text((345,14),zh,fill=white,font=heavy);d.text((346,54),f'0{j+1}   /   '+en,font=mini,fill=muted)
    d.text((1186,26),'0.5x' if slow else '1.0x',fill='#a9c6df',font=tall,anchor='mm')
    d.line([766,52,1076,52],fill='#2d4051',width=4)
    return np.array(a)
def footer(j,i,slow):
    c=timeline[j];part=max(q for q,row in enumerate(c['labels'])if row[0]<=i)
    a=label_base(j,part,state(c,i,1),state(c,i,0),slow).copy()
    cv2.rectangle(a,(766,51),(766+int(310*(i+1)/c['end']),54),(122,196,197),-1)
    cv2.putText(a,timecode(i+start[j]),(1137,68),cv2.FONT_HERSHEY_SIMPLEX,.64,(218,225,232),1,cv2.LINE_AA)
    return a
def movie(slow):
    mode=30 if slow else 60
    name='Dual_R1_Slow' if slow else 'Dual_R1_FirstPerson'
    cuts=[(0,266,425),(0,435,758),(1,69,478),(2,333,485),(3,62,353)] if slow else [(j,0,c['end']) for j,c in enumerate(timeline)]
    wave,g=sf.read(job/'stereo.wav',dtype='float32',always_2d=True)
    pieces=[];marks=[];cursor=0
    for j,lo,hi in cuts:
        s=start[j]+lo;x=wave[s*800:(s+hi-lo)*800].copy()
        x[:600]*=np.linspace(0,1,600)[:,None];x[-1400:]*=np.linspace(1,0,1400)[:,None];pieces.append(x)
        marks.append([cursor/mode,j,lo,hi])
        cursor+=hi-lo
    wav=job/(name+'.wav');sf.write(wav,np.vstack(pieces),g,subtype='PCM_24')
    # Source rate halving preserves frame exact transients in the review cut.
    cmd=[F,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{W}x{H+header}','-r',str(mode),'-i','-','-i',str(wav)]
    if slow:cmd+=['-af','asetrate=24000,aresample=48000']
    cmd+=['-c:v','libx264','-threads','5','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','224k','-movflags','+faststart',str(review/(name+'.mp4'))]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    result=np.empty((H+header,W,3),'u1')
    for j,lo,hi in cuts:
        c=timeline[j];vid=cv2.VideoCapture(str(job/(c['name']+'.mp4')))
        vid.set(cv2.CAP_PROP_POS_FRAMES,lo)
        for i in range(lo,hi):
            ok,img=vid.read()
            if not ok:raise RuntimeError((c['name'],i))
            cv2.cvtColor(img,cv2.COLOR_BGR2RGB,dst=result[:H])
            result[H:]=footer(j,i,slow)
            proc.stdin.write(result.tobytes())
            if not slow and (j,i) in [(0,786),(0,473),(1,61),(2,357),(3,117)]:
                Image.fromarray(result).save(review/f'Still_{j}_{i}.jpg',quality=96)
        vid.release();print(name,c['name'],hi-lo,flush=True)
    proc.stdin.close()
    if proc.wait():raise RuntimeError('ffmpeg failed')
    (review/(name+'.json')).write_text(json.dumps(marks))
if __name__=='__main__':
    movie(False);movie(True)
