"""Offline animated review from 60 Hz pose caches plus the GMA-sourced sound mix."""
from library import *
from stage import Stage,ctx
from PIL import Image,ImageFont,ImageDraw
import cv2, subprocess, imageio_ffmpeg, soundfile as sf, time, math
dest=WORK/'Review'
dest.mkdir(exist_ok=True)
W,H,FPS=1280,720,30
fonts=[ImageFont.truetype('C:/Windows/Fonts/'+path,size) for path,size in (
    ('bahnschrift.ttf',26),('msyhbd.ttc',21),('msyh.ttc',16),('consola.ttf',17))]
palette={'OT':'#b7d2d6','EX':'#ff7158','RL':'#ffb6cc'}
labels={'OT':'FACTORY','EX':'ECLIPSE-X','RL':'ROSELINE'}
def titlebar(var,key,index,num,slow=False):
    image=Image.new('RGB',(W,64),(15,21,28));d=ImageDraw.Draw(image)
    accent=palette[var]
    d.rectangle((0,0,8,63),fill=accent)
    d.text((29,18),'ASH-12',font=fonts[0],fill='white')
    d.text((145,19),skins[var],font=fonts[1],fill=accent)
    d.text((226,23),labels[var],font=fonts[3],fill=accent)
    d.line((372,15,372,49),fill='#415164')
    d.text((397,17),title(key),font=fonts[1],fill='white')
    d.text((662,22),key.upper(),font=fonts[3],fill='#8eacbd')
    note='0.5x    /    ' if slow else ''
    d.text((1065,22),note+('30 RD' if key.endswith('_long') else '20 RD'),anchor='ra',font=fonts[3],fill=accent)
    d.text((1249,22),f'{index:02d}  /  {num:02d}',anchor='ra',font=fonts[3],fill='#e0e7eb')
    return np.array(image)
def detail(m,t,capacity):
    # A rear three-quarter tracking angle reveals the magwell behind the grip.
    u=smooth(1.93,2.35,t)
    target=np.array([0.,-4.,-20. if capacity==20 else -23.])*(1-u)+np.array([1.,16.,-7.])*u
    eye=target+np.array([46.,-12.+12.*u,0.5+10.*u])
    d=unit(target-eye);x=unit(np.cross(d,[0.,0.,1.]));y=np.cross(x,d)
    return m[0]@mat(np.stack((x,y,-d),axis=1),eye)

def flash(image, m, phase, fov, MUZZLE_CM):
    if phase > 0.050:
        return
    img_h, img_w = image.shape[:2]
    pt = inv(m[7]) @ m[0] @ np.append(MUZZLE_CM, 1.0)
    F = img_h * 2.0 / (3.0 * np.tan(np.radians(fov * 0.5)))
    if pt[2] > -2.0:
        return
    x = int(img_w * 0.5 - F * pt[0] / pt[2])
    y = int(img_h * 0.5 + F * pt[1] / pt[2])
    r = int(136 * img_h / H)
    x0, x1 = max(0, x - r), min(img_w, x + r)
    y0, y1 = max(0, y - r), min(img_h, y + r)
    if x1 <= x0 or y1 <= y0:
        return
    a, b = np.meshgrid(np.arange(x0, x1) - x, np.arange(y0, y1) - y)
    ang = np.arctan2(b, a)
    rad = np.sqrt(a * a + b * b) * (H / float(img_h))
    u = rad / (28.0 + 9.0 * np.sin(5.0 * ang) + 5.0 * np.sin(11.0 * ang))
    alpha = (np.exp(-u * u * 1.12) + 0.26 * np.exp(-rad * rad / 5400.0)) * (0.82 if phase < 0.018 else 0.42)
    shade = image[y0:y1, x0:x1].astype('f')
    image[y0:y1, x0:x1] = np.minimum(255, shade + alpha[:, :, None] * [255, 174, 72]).astype('u1')

def render(name,program,slow=False):
    FPS=30 if slow else 60
    ticks=0;chap=[];mix=[]
    proc=subprocess.Popen([FF,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H+64}','-r',str(FPS),'-i','-','-c:v','libx264','-threads','5','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',str(WORK/(name+'.mp4'))],stdin=subprocess.PIPE)
    buf=np.empty((H+64,W,3),'u1')
    try:
        for j,(var,key) in enumerate(program):
            item=np.load(OUT/var/'Poses'/(key+'.npz'));times=item['t']
            duration=float(times[-1]);capacity=30 if key.endswith('_long') else 20
            n=max(2,round(min(4.0 if key=='idle' else duration,duration)*FPS*(2 if slow else 1)))
            ids=np.minimum(np.arange(n),len(times)-1)
            poses=item['bones'][ids].astype('d');actors=item['actors'][ids].astype('d');vis=item['vis_mag'][ids]
            buf[H:]=titlebar(var,key,j+1,len(program),slow)
            chap.append(dict(variant=var,key=key,title=title(key),start=ticks/FPS,count=n,fps=FPS,capacity=capacity))
            samples=np.zeros(((48000//FPS)*n,2),'f')
            wav=OUT/'Audio'/(key+'.wav')
            if wav.exists() and not slow:
                aud,sr=sf.read(wav,dtype='float32',always_2d=True)
                end=min(len(aud),len(samples));samples[:end]=aud[:end]
                samples[-400:]*=np.linspace(1,0,400)[:,None]
            mix.append(samples)
            for i0 in range(0,n,48):
                hands=deform(poses[i0:i0+48])
                for k,p in enumerate(hands):
                    i=i0+k; t=times[ids[i]]; m=actors[i]
                    fov=78.
                    if key=='ads_in':fov-=14*smooth(0,duration,t)
                    if key=='ads_out':fov-=14*(1-smooth(0,duration,t))
                    if key=='aim_idle' or key.endswith('_ads') or key.endswith('_ads_long'):fov=64.
                    if key.startswith('melee'):fov=82.
                    cam=detail(m,float(t),capacity) if slow else None
                    frame=st.frame(p,m,66. if slow else fov,custom_cam=cam,variant=var,size=capacity,vis=vis[i])
                    if key in ('fire','fire_ads','fire_last','fire_last_ads'):
                        muzzle=np.array([0.,84.5 if var=='RL' else 49.,-8.9])
                        flash(frame,m,t,fov,muzzle)
                    buf[:H]=frame
                    buf[H:H+2,:round((i+1)*W/n)]=np.array([185,211,215] if var=='OT' else [255,114,91] if var=='EX' else [255,188,210])
                    if (key=='inspect' and i==94 or key=='idle' and i==0 or key=='reload_empty' and i in (24,98,154) or key=='super_sprint_loop' and i==20) and not slow:
                        Image.fromarray(frame).save(dest/f'{var}_{key}_{i}.jpg',quality=96)
                    if slow and i in (24,99,153):
                        Image.fromarray(frame).save(dest/f'{var}_side_{capacity}_{i}.jpg',quality=96)
                    proc.stdin.write(buf.tobytes())
            ticks+=n
            print(name,key,ticks,'frames',round(time.perf_counter()-start,1),flush=True)
    finally:
        proc.stdin.close()
        if proc.wait():raise RuntimeError(name)
    audpath=WORK/(name+'.wav')
    sf.write(audpath,np.vstack(mix),48000,subtype='PCM_24')
    args=['-i',str(audpath),'-c:a','aac','-b:a','192k'] if not slow else ['-an']
    subprocess.run([FF,'-loglevel','error','-y','-i',str(WORK/(name+'.mp4')),*args,'-c:v','copy','-movflags','+faststart',str(dest/(name+'.mp4'))],check=True)
    (dest/(name+'.json')).write_text(json.dumps(chap,indent=2,ensure_ascii=False),encoding='utf8')

FF=imageio_ffmpeg.get_ffmpeg_exe()
show=[('OT',k) for k in ['draw_first','ads_in','fire_ads','ads_out','reload']]+[('EX',k) for k in ['inspect','super_sprint_in','super_sprint_loop','super_sprint_out','reload_empty_long']]+[('RL',k) for k in ['draw','fire','reload_fast','reload_empty_fast_long','inspect']]
movies={'ASH12_Showcase':show,'ASH12_Magazine':[(v,k) for v in variants for k in ('reload_empty','reload_empty_long')]}
for var in variants:movies['ASH12_'+var]=[(var,k) for section in groups.values() for k in section]
if __name__=='__main__':
    start=time.perf_counter()
    print(ctx.info['GL_RENDERER'],flush=True)
    st=Stage(W,H,1.18)
    for name in sys.argv[1:] or movies:
        render(name,movies[name],name=='ASH12_Magazine')
    print('DONE',time.perf_counter()-start)
