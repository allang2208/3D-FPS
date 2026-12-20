"""Offline 1P and inspection-angle film. No motion estimated from video."""
from pose import *
from stage16 import Stage,ctx
from stills import side
from PIL import Image,ImageFont,ImageDraw
import cv2,time,subprocess,imageio_ffmpeg,soundfile as sf
FF=imageio_ffmpeg.get_ffmpeg_exe()
out=W/'Review';out.mkdir(exist_ok=True)
wd,ht=1280,720
tints={'OT':(129,220,193),'DV':(249,192,99),'AO':(114,190,255)}
title=dict(titles)
title.update(draw_first='首次装备',reload='战术换弹',reload_empty='空仓换弹',fire='单发',fire_last='末发挂机',fire_ads='瞄准射击',walk_loop='步行',jog_loop='慢跑',sprint_loop='普通冲刺',super_sprint_loop='战术冲刺',reload_drum='大弹鼓换弹',reload_empty_drum='大弹鼓空仓换弹',inspect='检视')
for key in title:title[key]=title[key].split(' · ')[0]
def name(v,k):
    if k.startswith('burst') and v=='AO':return ('瞄准' if k=='burst_ads' else '')+'五联齐射'
    return title[k]
def font(sz,file='msyhbd.ttc'):return ImageFont.truetype('C:/Windows/Fonts/'+file,sz)
zh=font(20);small=font(16,'msyh.ttc');en=font(24,'bahnschrift.ttf');number=font(17,'consola.ttf')
idx=np.load(M/'Animation/V9_Index.npz')
zone=idx['zone'];delta=idx['delta'].astype('d')
def camera(a,style,f,j):
    if style=='fps':return None
    if style=='support':
        ang=0.31*np.cos(j*np.pi)
        return side(a,[0.,29.,4.8 if f=='base' else 1.5],[29.,6.+23.*ang,-9.])
    if style=='port':return side(a,[0.,25.,5.4],[-37.,10.-19*j,4.])
    if style=='profile':return side(a,[0.,32.,6.],[-54.,-2.-24.*j,14.])
    if style=='mag':return side(a,[0.,16.,-2.],[-39.,5.-15*j,1.])
    if style=='loading':return side(a,[0.,10.,.2],[42.,-6.+20*j,-6.])
def poseview(st,v,f,k,d,ids,style='fps',fracs=None):
    if fracs is None:fracs=np.linspace(0.,1.,len(ids))
    xyz=m.deform(d['bones'][ids].astype('d'),d['index_weight'][ids],zone,delta)
    mag='drum' if k.endswith('_drum') else 'ext' if k.endswith('_ext') else 'std'
    for j,i in enumerate(ids):
        a=d['actors'][i]
        cam=camera(a,style,f,fracs[j])
        fov={'support':53.,'port':56.,'profile':62.,'mag':62.,'loading':65.}.get(style,78.)
        if style=='fps':
            if k in ['aim_idle','fire_ads','burst_ads']:fov=65.
            if k in ['ads_in','ads_out']:fov=78.-13.*np.clip((24.4-a[0,1,3])/11.35,0.,1.)
            if k.startswith(('inspect','sprint','super_sprint','melee','walk','jog','jump','freefall')):fov=84.
        im=st.frame(xyz[j],a,fov,cam,v,f,mag,d['vis_mag'][i])
        yield im
def clip(v,f,k):
    with np.load(W/'Clips'/v/f/(k+'.npz')) as d:return {j:d[j] for j in d.files}
def header(v,f,k,style,ordinal,total):
    im=Image.new('RGB',(wd,54),(15,21,28));pen=ImageDraw.Draw(im)
    accent=tints[v]
    pen.rectangle((0,0,7,53),fill=accent)
    pen.text((25,15),'M16A2',font=en,fill='#f2f5f6')
    pen.text((132,13),labels[variants.index(v)],font=zh,fill=accent)
    pen.text((270,14),names[families.index(f)],font=small,fill='#ced7dc')
    pen.line((411,12,411,40),fill='#495862')
    pen.text((441,12),name(v,k),font=zh,fill='white')
    pen.text((771,17),'第一人称' if style=='fps' else '左手特写' if style in ['port','support'] else '侧面视角',font=small,fill=accent)
    count=60 if k.endswith('drum') else 40 if k.endswith('ext') else 30
    pen.text((938,17),f'{count} RD   /   MW19',font=number,fill='#afbec9')
    pen.text((1253,17),f'{ordinal:02d} / {total:02d}',anchor='ra',font=number,fill='#ebeff1')
    return np.asarray(im)
def flare(im,v,a,style,phase,num):
    if not 0.<=phase<.038 or style!='fps':return
    point=(inv(a[7])@a[0]@np.array([0.,79.6 if v=='AO' else 78.9,9.2,1.]))[:3]
    if point[2]>-2.:return
    fl=ht*2./(3.*np.tan(np.radians(39.)))
    cx=int(wd*.5-fl*point[0]/point[2]);cy=int(ht*.5+fl*point[1]/point[2])
    x0=max(cx-114,0);x1=min(cx+114,wd);y0=max(cy-114,0);y1=min(cy+114,ht)
    if x1<=x0 or y1<=y0:return
    x,y=np.meshgrid(np.arange(x0,x1)-cx,np.arange(y0,y1)-cy)
    phi=np.arctan2(y,x)+num*1.23;r=np.hypot(x,y)
    z=np.exp(-r*r/1800.)*.20+np.exp(-(r/(19.+9.*np.sin(5.*phi)+4.*np.cos(9.*phi)))**2)
    color=(122.,202.,255.) if v=='AO' else (255.,175.,74.)
    im[y0:y1,x0:x1]=np.clip(im[y0:y1,x0:x1]+np.array(color)*z[:,:,None]*np.exp(-phase*65.),0.,255.)
def track(im,t,v):
    # Calibrated source-time tick strip with unit spacing. The two groups are at 0 and 340 ms.
    astro=v=='AO'
    x0,y0=29,615
    cv2.rectangle(im,(x0,y0),(x0+448,y0+80),(16,23,31),-1)
    text='5x   /   400 ms' if astro else '3x   /   80 ms  +  80 ms   /   180 ms'
    cv2.putText(im,text,(x0+18,y0+28),cv2.FONT_HERSHEY_SIMPLEX,.54,(225,232,235),1,cv2.LINE_AA)
    cv2.line(im,(x0+19,y0+58),(x0+430,y0+58),(87,100,112),1)
    for i,time0 in enumerate(events(v,'burst')):
        px=x0+28+int(716*time0)
        col=tints[v] if t>=time0 else (86,102,115)
        cv2.rectangle(im,(px-3,y0+46),(px+3,y0+68),col,-1)
        if 0<=t-time0<.072:cv2.circle(im,(px,y0+57),15,col,2,cv2.LINE_AA)
def cut(v):
    root,_,f=v.partition('_')
    return [(root,f or 'base',k,'fps',0,None,1) for k in keys]
def highlights():
    return [
      ('OT','base','draw_first'),('OT','base','idle','fps',0,1.25),('OT','base','burst'),('OT','base','ads_in'),('OT','base','burst_ads'),('OT','base','ads_out'),
      ('OT','base','reload'),('OT','base','walk_loop','fps',0,1.5),('OT','base','super_sprint_in'),('OT','base','super_sprint_loop'),('OT','base','super_sprint_out'),
      ('DV','angled','idle','profile',0,1.35),('DV','angled','burst'),('DV','angled','reload_empty'),
      ('DV','vertical','idle','support',0,1.25),('DV','vertical','burst'),('DV','vertical','reload_ext'),
      ('AO','canted','idle','profile',0,1.35),('AO','canted','burst'),('AO','canted','inspect'),
      ('AO','tactical_vertical','reload_empty_drum'),('OT','prism','reload_empty','mag'),
      ('OT','base','burst','fps',0,1.,.4)]
def inspections():
    return [(v,f,'idle','support',0,1.5) for f in families for v in variants]
def encode(st,file,items,fps):
    raw=out/(file+'_raw.mp4')
    cmd=[FF,'-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s:v',f'{wd}x{ht}','-r',str(fps),'-i','-','-an','-c:v','libx264','-threads','4','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',str(raw)]
    enc=subprocess.Popen(cmd,stdin=subprocess.PIPE);elapsed=0;wav=[];rows=[];start=time.time()
    for j,entry in enumerate(items):
        v,f,k,style,offset,end,speed=list(entry)+['fps',0,None,1][len(entry)-3:]
        d=clip(v,f,k)
        secs=len(d['t'])/60.
        if k in ['idle','idle_empty'] and end is None:end=2.8
        duration=min(end or secs,secs)-offset
        ns=round(duration*fps/speed)
        ids=np.minimum((offset*60.+np.arange(ns)*60./fps*speed).round().astype(int),len(d['t'])-1)
        hdr=header(v,f,k,style,j+1,len(items));times=events(v,k)
        for a0 in range(0,ns,45):
            batch=ids[a0:a0+45]
            for r,img in enumerate(poseview(st,v,f,k,d,batch,style,(a0+np.arange(len(batch)))/max(1,ns-1))):
                n=a0+r;t=offset+n*speed/fps
                if times:
                    ii=np.searchsorted(times,t+1e-7,side='right')-1
                    if ii>=0:flare(img,v,d['actors'][batch[r]],style,t-times[ii],ii)
                img[:54]=hdr
                if speed!=1:cv2.putText(img,'0.4x',(30,100),cv2.FONT_HERSHEY_SIMPLEX,.9,tints[v],2,cv2.LINE_AA)
                if k.startswith('burst'):track(img,t,v)
                img[-4:,:int(wd*(n+1)/ns)]=tints[v]
                enc.stdin.write(img.tobytes())
        audio=sf.read(W/'Audio'/v/(k+'.wav'),always_2d=True)[0][round(offset*48000):]
        if speed!=1.:
            from scipy.signal import resample_poly
            audio=resample_poly(audio,5,2,axis=0)
        buf=np.zeros((ns*(48000//fps),2));L=min(len(buf),len(audio));buf[:L]=audio[:L];buf[-240:]*=np.linspace(1,0,240)[:,None]
        wav.append(buf)
        rows.append(dict(start=elapsed/fps,frames=ns,variant=v,grip=f,clip=k,title=name(v,k),style=style,rate=speed))
        elapsed+=ns
        print(file,k,elapsed,round(time.time()-start,1),flush=True)
    enc.stdin.close()
    if enc.wait():raise RuntimeError('encode failed')
    audio=out/(file+'.wav')
    sf.write(audio,np.vstack(wav),48000,subtype='PCM_24')
    subprocess.run([FF,'-y','-loglevel','error','-i',str(raw),'-i',str(audio),'-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',str(out/(file+'.mp4'))],check=True)
    dump(out/(file+'.json'),dict(fps=fps,frames=elapsed,clips=rows))
if __name__=='__main__':
    st=Stage(wd,ht,1.4)
    for t in sys.argv[1:] or ['Highlights','Grips','OT','DV','AO']:
        encode(st,t,highlights() if t=='Highlights' else inspections() if t=='Grips' else cut(t),60 if t=='Highlights' else 30)
