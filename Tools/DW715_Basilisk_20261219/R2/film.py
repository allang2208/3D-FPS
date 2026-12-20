"""Read-back review reels with synchronized source audio and two camera options."""
import os,sys,subprocess,math,json,time
import cv2,numpy as np,soundfile as sf,imageio_ffmpeg as ff
from PIL import Image,ImageFont,ImageDraw
from film_stage import D,Stage,draw,root,assets,tool,production
from scipy.ndimage import gaussian_filter1d
from scipy.signal import resample_poly
from functools import lru_cache
dest=production.parent/'ArtReviews'/tool.name/'R2';dest.mkdir(exist_ok=True,parents=True)
ffmpeg=ff.get_ffmpeg_exe()
W,H=1920,1080
rate,sr=60,48000
cv2.setNumThreads(2)
labels={'draw_first':'首次装备','draw':'拔枪','holster':'收枪','charge_hip':'击锤预备  ·  腰射','charge_ads':'击锤预备  ·  瞄准'}
for i,num in enumerate('一二三',1):
    for mode,n in [('miss','挥空'),('hit','命中')]:labels['melee_%s_%02d'%(mode,i)]='近战'+num+'  ·  '+n
amber=(245,184,100);white=(244,247,248);grey=(188,207,221)
@lru_cache(None)
def ft(face,size):return ImageFont.truetype('C:/Windows/Fonts/'+face,size)
def text(d,x,y,v,sz,c=white,face='msyhbd.ttc',anchor='lm'):
    d.text((x,y),v,font=ft(face,sz),fill=c,anchor=anchor)
def panel(title,mode,speed,idx):
    hud=Image.new('RGBA',(W,152),(0,0,0,0));d=ImageDraw.Draw(hud)
    for i in range(152):d.line((0,i,W,i),fill=(6,11,18,round(176*(1.-i/152)**1.8)))
    d.rectangle((58,43,62,114),fill=amber)
    text(d,85,55,'DAN-WESSON 715    /    R2',24,amber,'bahnschrift.ttf')
    text(d,83,94,title,37)
    text(d,W-56,54,mode,25,white,'msyh.ttc','rm')
    text(d,W-56,96,idx+'    /    '+speed,26,amber,'bahnschrift.ttf','rm')
    a=np.asarray(hud).astype('f');t=a[:,:,3:4]/255
    return t,a[:,:,:3]*t
def place(rgb,p):
    x=rgb.copy();t,b=p
    x[:152]=x[:152]*(1.-t)+b
    return x
@lru_cache(maxsize=4)
def data(key):return dict(np.load(D/(key+'.npz')))
class Film:
    def __init__(self):
        self.stem='DW715_R2_GameCamera'
        self.raw=D/(self.stem+'_raw.mp4');self.wav=D/(self.stem+'.wav')
        self.pipe=subprocess.Popen([ffmpeg,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','60','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-threads','6','-preset','veryfast','-crf','15','-g','60',str(self.raw)],stdin=subprocess.PIPE)
        self.n=0;self.mix=np.zeros((sr*50,2),'f');self.mark=[]
    def write(self,rgb):
        self.pipe.stdin.write(memoryview(np.ascontiguousarray(rgb)));self.n+=1
    def take(self,key,mode,title,idx,pre,post,slow=1,start=0,last=None):
        d=data(key);count=len(d['frames']);hz=180//int(d['frames'][1]-d['frames'][0])
        last=count-1 if last is None else last
        n=round((last-start)/hz*60*slow)+1
        frames=np.clip(np.rint(np.arange(-pre,n+post)*hz/(60*slow)+start),start,last).astype(int)
        camname=('FPSGAME  \u00b7  \u673a\u7784  55\u00b0' if key=='charge_ads' else 'FPSGAME  \u00b7  \u8170\u5c04  75\u00b0')
        h=panel(title,camname,'1x' if slow==1 else '1/'+str(slow)+'x',idx)
        begin=self.n+pre
        self.mark.append(dict(key=key,action=title,camera=camname,first_frame=begin,seconds=round(begin/rate,3),speed=1/slow))
        a,s=sf.read(assets/'Audio'/(key+'.wav'),always_2d=True,dtype='float32')
        k=begin*800;audio=a[round(s*start/hz):]
        if s!=sr or slow>1:audio=resample_poly(audio,slow*sr,s,axis=0)
        audio=audio[:(n+post)*800].copy()
        fade=min(1200,len(audio));audio[-fade:]*=np.linspace(1.,0.,fade)[:,None]
        self.mix[k:k+len(audio)]+=audio*(.84 if slow==1 else .64)
        prev=None
        for j,i in enumerate(frames):
            if prev!=i:
                rgb=place(draw(stage,d,i),h);prev=i
            if i==48 and key=='melee_hit_03' and slow==1:Image.fromarray(rgb).save(dest/'DW715_R2_Detail.jpg',quality=95)
            self.write(rgb)
        print(self.stem,'%06.2f'%(self.n/60),key,mode,flush=True)
    def finish(self):
        self.pipe.stdin.close()
        if self.pipe.wait():raise RuntimeError('video encode')
        sf.write(self.wav,self.mix[:self.n*800],sr,'PCM_24')
        target=dest/(self.stem+'.mp4')
        subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-y','-i',str(self.raw),'-i',str(self.wav),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-ar','48000','-movflags','+faststart','-metadata','title=Dan-Wesson 715 / R2',str(target)],check=True)
        (dest/(self.stem+'.json')).write_text(json.dumps(dict(master='DW715_Basilisk_R2.blend',fps=60,frames=self.n,chapters=self.mark),ensure_ascii=False,indent=2),encoding='utf8')
        print('SAVED',target,self.n,flush=True)
def main():
    film=Film()
    for i,key in enumerate(labels,1):
        pre,post=(21,35) if 'charge_' in key else (6,18)
        if key in ['draw','draw_first']:pre=0
        if key=='holster':post=12
        film.take(key,'fp',labels[key],'%02d  /  11'%i,pre,post)
    for i,key in enumerate(['draw_first','melee_hit_01','melee_hit_02','melee_hit_03'],1):
        film.take(key,'fp',labels[key]+'  \u00b7  \u6162\u653e','%02d  /  04'%i,5,16,3)
    film.finish()
if __name__=='__main__':
    stage=Stage(W,H,1.45)
    main()
