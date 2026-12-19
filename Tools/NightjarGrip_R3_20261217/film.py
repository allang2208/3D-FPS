from library import *
from stage import Stage
import cv2,subprocess,imageio_ffmpeg as ff,soundfile as sf
from PIL import Image,ImageFont,ImageDraw
W,H=1152,648;footer=72
rate=30;sr=48000
FF=ff.get_ffmpeg_exe()
zh=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',24)
sm=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',16)
mono=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',16)
caps=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',21)
sections=['标准套装','拔枪与收枪','移动与腾空','近战命中与挥空','换弹变体','检视变体','瞄准分支']
rows={r['name']:r for r in json.load(open(out/'Library.json',encoding='utf8'))['library']}
def label(n,k,i,total):
    im=Image.new('RGB',(W,footer),(13,20,28));d=ImageDraw.Draw(im)
    d.rectangle((24,16,27,55),fill='#DBB279')
    d.text((45,12),'NIGHTJAR   /   R3',font=caps,fill='#f4f1e9')
    d.text((45,37),('%02d   '%n)+sections[n-1],font=sm,fill='#a8b6c3')
    d.line((220,14,220,57),fill='#3b444c')
    d.text((246,5),title(k),font=zh,fill='#f2f5f9')
    d.text((247,39),k.upper(),font=mono,fill='#a2c0d6')
    d.text((W-110,20),f'{i:02d} / {total:02d}',font=caps,fill='#dbb279')
    return np.asarray(im)
def flash(image,m,phase,fov):
    if phase>.058:return
    pt=inv(m[12])@m[0]@np.array([0,15.61*model_scale,2.898*model_scale,1])
    F=H*2/(3*np.tan(np.radians(fov*.5)))
    if pt[2]>-1:return
    x=int(W*.5-F*pt[0]/pt[2]);y=int(H*.5+F*pt[1]/pt[2])
    r=116;x0=max(0,x-r);x1=min(W,x+r);y0=max(0,y-r);y1=min(H,y+r)
    if x1<=x0 or y1<=y0:return
    a,b=np.meshgrid(np.arange(x0,x1)-x,np.arange(y0,y1)-y);ang=np.arctan2(b,a)
    rad=np.sqrt(a*a+b*b);u=rad/(23+7*np.sin(7*ang)+4*np.sin(13*ang))
    alpha=(np.exp(-u*u*1.22)+.21*np.exp(-rad*rad/4500))*(.7 if phase<.01 else .37)
    shade=image[y0:y1,x0:x1].astype('f')
    image[y0:y1,x0:x1]=np.minimum(255,shade+alpha[:,:,None]*[255,171,75]).astype('u1')
def render(st,n,key,items):
    stamps=[];cursor=0;pieces=[];video=work/(key+'_raw.mp4')
    pipe=subprocess.Popen([FF,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s:v',f'{W}x{H+footer}','-r',str(rate),'-i','-','-c:v','libx264','-threads','4','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',str(video)],stdin=subprocess.PIPE)
    buf=np.zeros((H+footer,W,3),'uint8')
    try:
        for i,k in enumerate(items,1):
            r=rows[k];x=np.load(clips/(k+'.npz'))
            poses=x['bones'];actors=x['actors'];empty=x['empty']
            fov=77 if n not in (3,4,6) else 84
            if k.startswith('inspect'):fov=86
            count=max(2,round(r['duration']*rate));ids=np.minimum(len(poses)-1,np.round(np.arange(count)*(len(poses)-1)/(r['duration']*rate)).astype(int))
            tag=label(n,k,i,len(items));start=cursor
            stamps.append(dict(key=k,title=r['title'],startFrame=start,frames=count,fps=rate,fov4x3=fov))
            pieces.append((start,sf.read(str(out/'Audio'/(k+'.wav')),dtype='float32',always_2d=True)[0]))
            for j0 in range(0,count,64):
                samp=ids[j0:j0+64];p=deform(poses[samp].astype('d'))
                for local,t in enumerate(samp):
                    j=local+j0
                    buf[:H]=st.frame(p[local],actors[t],empty[t],fov,k)
                    if k.startswith('fire'):flash(buf[:H],actors[t],j/rate,fov)
                    buf[H:]=tag
                    cv2.rectangle(buf,(675,H+44),(1005,H+46),(52,68,83),-1)
                    cv2.rectangle(buf,(675,H+44),(675+int(330*(j+1)/count),H+46),(91,192,177),-1)
                    cv2.putText(buf,f'1x     {j/rate:05.2f} s   /   {r["duration"]:05.2f} s',(676,H+31),cv2.FONT_HERSHEY_SIMPLEX,.54,(202,214,222),1,cv2.LINE_AA)
                    pipe.stdin.write(buf.tobytes());cursor+=1
            print('Frame',cursor,n,k,flush=True)
    finally:
        pipe.stdin.close();err=pipe.wait()
    if err:raise RuntimeError('encoding failed')
    mix=np.zeros((round(sr*cursor/rate),2),'f')
    for frame,pcm in pieces:
        pos=round(frame*sr/rate);m=min(len(mix)-pos,len(pcm));mix[pos:pos+m]+=pcm[:m]
    mix*=min(1,.95/max(.001,np.max(abs(mix))))
    mix[-480:]*=np.linspace(1.,0.,480)[:,None];wave=work/(key+'.wav');sf.write(wave,mix,sr,subtype='PCM_24')
    subprocess.run([FF,'-loglevel','error','-y','-i',str(video),'-i',str(wave),'-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',str(reviews/(key+'.mp4'))],check=True)
    (reviews/(key+'.json')).write_text(json.dumps(stamps,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
    st=Stage(W,H,1.08)
    for n,(key,items) in enumerate(groups.items(),1):
        if len(sys.argv)==1 or str(n) in sys.argv[1:]:render(st,n,key,items)
