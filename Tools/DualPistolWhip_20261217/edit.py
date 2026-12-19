from rig import *
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import cv2,subprocess as sp,imageio_ffmpeg as ff
F=ff.get_ffmpeg_exe()
W=1152;H=648;top=76;footer=104;full=H+top+footer
fontdir=Path('C:/Windows/Fonts')
def font(filename,pt):return ImageFont.truetype(str(fontdir/filename),pt)
h1=font('msyhbd.ttc',32);h2=font('msyhbd.ttc',26);regular=font('msyh.ttc',21);tag=font('bahnschrift.ttf',26);code=font('consolab.ttf',26)
fg='#e9f1f4';muted='#93a9bc';copper='#f1bd83';mint='#75e1cf';stroke='#2c3d4f';ink='#0d1722'
outline=[(0.,'蓄力'),(.10,'横击'),(.18,'随挥'),(.32,'上甩'),(.435,'转枪'),(.675,'接柄'),(.735,'回稳')]
allshots=json.loads((studio/'Timeline.json').read_text(encoding='utf8'))
def weapon_name(k):return '夜鹰 N9' if k=='N' else '沙鹰 DE-50X'
@lru_cache(None)
def header(j):
    pic=Image.new('RGB',(W*2,top),ink);d=ImageDraw.Draw(pic)
    c=allshots[j]
    for i,(key,title,right,color) in enumerate([('V5','原项目','M1911   /   M1911',copper),('R3','双持精修','左  '+weapon_name(c['guns'][1])+'     /     右  '+weapon_name(c['guns'][0]),mint)]):
        x=i*W
        d.rounded_rectangle((x+30,18,x+36,58),3,color)
        d.text((x+58,38),key,font=h1,anchor='lm',fill=color)
        d.text((x+136,38),title,font=h1,anchor='lm',fill=fg)
        d.text((x+W-36,38),right,font=h2,anchor='rm',fill=muted)
    d.line((W,7,W,top-8),stroke,width=2)
    return np.array(pic)
@lru_cache(None)
def bar(j,s,slow,active):
    pic=Image.new('RGB',(2*W,footer),ink);d=ImageDraw.Draw(pic)
    c=allshots[j]
    d.text((30,51),f'0{j+1} / 04',font=code,fill=muted,anchor='lm')
    d.line((176,20,176,84),stroke,width=2)
    d.text((204,50),'空仓后锁' if c['empty'] else '正常状态',font=h2,fill=copper if c['empty'] else fg,anchor='lm')
    d.text((384,51),('右手' if s=='r' else '左手')+'  ·  '+weapon_name(c['guns']['rl'.index(s)]),font=h2,fill=mint,anchor='lm')
    d.text((2251,51),'0.25×' if slow else '1.0×',font=h1,fill=fg,anchor='rm')
    for i,(start,name) in enumerate(outline):
        a=738+int(start*1450);b=738+int((outline[i+1][0] if i+1<len(outline) else .8)*1450)
        tone=fg if i==active else muted
        d.text(((a+b)//2,62),name,anchor='mm',font=h2 if i==active else regular,fill=tone)
        d.rectangle((a,24,b-4,29),fill=stroke)
    return np.array(pic)
def status(j,f,slow):
    c=allshots[j]
    event=c['events'][int(f>=147)]
    dt=(f-event[0])/120
    active=max([k for k,(t,n) in enumerate(outline) if dt>=t],default=-1) if dt<.8 else -1
    img=bar(j,event[1],slow,active).copy()
    if active>=0:
        x=738+round(dt*1450)
        cv2.rectangle(img,(738,24),(x,29),(86,191,179),-1)
        cv2.rectangle(img,(x-2,18),(x+2,35),(195,251,236),-1)
    cv2.putText(img,('%05.3f s'%dt if active>=0 else 'READY'),(1958,62),cv2.FONT_HERSHEY_SIMPLEX,.81,(190,209,220),2,cv2.LINE_AA)
    return img
def writer(name,rate,size,slow=False):
    args=[F,'-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',size,'-r',str(rate),'-i','-','-i',str(job/'Mix.wav')]
    if slow:args+=['-af','asetrate=12000,aresample=48000']
    args+=['-c:v','libx264','-threads','4','-pix_fmt','yuv420p','-preset','veryfast','-crf','15','-c:a','aac','-b:a','224k','-movflags','+faststart',str(review/name)]
    return sp.Popen(args,stdin=sp.PIPE)
def release(p):
    p.stdin.close()
    if p.wait():raise RuntimeError('Encoder failed')
def compose():
    a=writer('V5_R3_1x.mp4',60,f'{W*2}x{full}')
    b=writer('V5_R3_Quarter.mp4',30,f'{W*2}x{full}',True)
    d=writer('R3_Clean_1x.mp4',60,'1600x900')
    dst=np.zeros((full,W*2,3),dtype='u1')
    for j,c in enumerate(allshots):
        pair=[cv2.VideoCapture(str(job/(tag+str(j)+'.mp4'))) for tag in ('Original','Whip')]
        for stream in pair:stream.set(cv2.CAP_PROP_BUFFERSIZE,3)
        dst[:top]=header(j)
        prev=None
        for i in range(c['end']):
            for side,stream in enumerate(pair):
                success,pic=stream.read()
                if not success:raise RuntimeError((j,i,side))
                pic=cv2.cvtColor(pic,cv2.COLOR_BGR2RGB)
                dst[top:top+H,side*W:(side+1)*W]=cv2.resize(pic,(W,H),interpolation=cv2.INTER_AREA)
            dst[top:top+H,W-1:W+1]=[48,66,80]
            dst[-footer:]=status(j,i,True)
            b.stdin.write(dst.tobytes())
            if (j,i) in [(0,103),(0,229),(0,58),(3,103),(2,242),(1,224)]:
                Image.fromarray(dst).save(review/f'Compare_{j}_{i}.jpg',quality=96)
            if i%2==0:
                dst[-footer:]=status(j,i,False)
                # Leave the phase/clock strip sharp. Same short two-sample shutter on both sides.
                if prev is not None:
                    dst[top:top+H]=cv2.addWeighted(dst[top:top+H],.83,prev,.17,0.)
                    pic=cv2.addWeighted(pic,.83,prior,.17,0.)
                a.stdin.write(dst.tobytes());d.stdin.write(pic.tobytes())
            else:
                prev=dst[top:top+H].copy();prior=pic
        for stream in pair:stream.release()
        print('Encoded',j,c['name'],flush=True)
    for p in [a,b,d]:release(p)
if __name__=='__main__':compose()
