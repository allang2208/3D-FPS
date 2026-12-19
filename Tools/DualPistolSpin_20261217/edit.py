"""First-person review edit. No frame synthesis. The slow cut shows each original 120 Hz exposure sample at 30 fps."""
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
        if a=='strike':tag='近战横挥' if x<20 else '松握' if x<25 else '空仓转枪' if dry and x<40 else '转枪' if x<40 else '接柄回握' if x<48 else '待机'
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
    d.text((1186,26),'0.25x' if slow else '1.0x',fill='#a9c6df',font=tall,anchor='mm')
    d.line([766,52,1076,52],fill='#2d4051',width=4)
    return np.array(a)
def footer(j,i,slow):
    c=timeline[j];part=max(q for q,row in enumerate(c['labels'])if row[0]<=i)
    a=label_base(j,part,state(c,i,1),state(c,i,0),slow).copy()
    cv2.rectangle(a,(766,51),(766+int(310*(i+1)/c['end']),54),(122,196,197),-1)
    cv2.putText(a,timecode(i+start[j]),(1137,68),cv2.FONT_HERSHEY_SIMPLEX,.64,(218,225,232),1,cv2.LINE_AA)
    return a
def movie(mode):
    slow=mode=='Quarter'
    rate=30 if slow else 60
    output=review/('Dual_R2_'+mode+'.mp4')
    wave,g=sf.read(job/'stereo.wav',dtype='float32',always_2d=True)
    pieces=[];cuts=[]
    for j,c in enumerate(timeline if mode=='FirstPerson' else timeline[:2]):
        if slow:
            for f,side,k,*_ in c['events']:
                if k!='strike':continue
                cuts.append((j,f-4,f+52));a=wave[(start[j]+f-4)*800:(start[j]+f+52)*800].copy()
                a[:480]*=np.linspace(0,1,480)[:,None];a[-800:]*=np.linspace(1,0,800)[:,None];pieces.append(a)
        else:
            cuts.append((j,0,c['end']));pieces.append(wave[start[j]*800:(start[j]+c['end'])*800])
    wav=job/(mode+'.wav');sf.write(wav,np.vstack(pieces),g,subtype='PCM_24')
    cmd=[F,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{W}x{H+header}','-r',str(rate),'-i','-','-i',str(wav)]
    if slow:cmd+=['-af','asetrate=12000,aresample=48000']
    cmd+=['-c:v','libx264','-threads','5','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','208k','-movflags','+faststart',str(output)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    result=np.empty((H+header,W,3),'u1')
    last=-1
    for j,lo,hi in cuts:
        c=timeline[j]
        if j!=last:
            if last>=0:vid.release()
            vid=cv2.VideoCapture(str(job/(c['name']+('_turn' if slow else '')+'.mp4')))
            last=j
        for q in range((hi-lo)*(2 if slow else 1)):
            i=lo+(q*.5 if slow else q)
            ok,img=vid.read()
            if not ok:raise RuntimeError((j,i))
            cv2.cvtColor(img,cv2.COLOR_BGR2RGB,dst=result[:H])
            result[H:]=footer(j,i,slow)
            if slow:
                from spin import phase
                isright=next(h for f,h,a,*_ in c['events'] if f==lo+4 and a=='strike')=='r'
                theta=phase(c['guns'][0 if isright else 1],q*.5-4)*360.
                cv2.putText(result,f'{theta:03.0f} deg    F{(q-8)/2:04.1f}',(772,H+36),cv2.FONT_HERSHEY_SIMPLEX,.63,(179,207,224),1,cv2.LINE_AA)
                cv2.rectangle(result,(764,H+49),(1078,H+56),(38,54,67),-1)
                cv2.rectangle(result,(764,H+49),(764+int(314*theta/360),H+56),(106,202,196) if isright else (236,171,107),-1)
                if q==74 and j==0:Image.fromarray(result).save(review/('Turn_%03d.jpg'%int(i)),quality=96)
            proc.stdin.write(result.tobytes())
        print(mode,c['name'],lo,hi,flush=True)
    vid.release();proc.stdin.close()
    if proc.wait():raise RuntimeError('ffmpeg failed')
if __name__=='__main__':
    for mode in ['Quarter','Spin','FirstPerson']:movie(mode)
