"""The comparison reads post-modifier V9 coordinates from the two saved masters.
Same framing, shader, lighting, prop transforms and source time on each side."""
from views import *
from PIL import ImageDraw,ImageFont
import imageio_ffmpeg as ff,subprocess as sp
from scipy.ndimage import gaussian_filter1d
F=ff.get_ffmpeg_exe()
dest=work/'ReviewDE' if de else reviews
dest.mkdir(exist_ok=True)
font='C:/Windows/Fonts/'
med=ImageFont.truetype(font+'msyh.ttc',20)
bold=ImageFont.truetype(font+'msyhbd.ttc',23)
mono=ImageFont.truetype(font+'consolab.ttf',23)
color='#79dfc9';old='#e4bc89';fg='#d9e3ec';bg=(13,21,31)
W,H=768,444
def heading(k,full=False):
    label='沙漠之鹰   /   普通检视' if de else '夜鹰   /   '+('空仓检视' if 'empty' in k else '普通检视')
    canvas=Image.new('RGB',(W*2,58),bg);pen=ImageDraw.Draw(canvas)
    for j in range(2):
        x=j*W
        tone=color if j else old
        pen.rounded_rectangle((x+23,16,x+28,41),2,tone)
        pen.text((x+44,11),(['R12   原版','R13   修订'] if de else ['R4   原版','R5   修订'])[j],font=bold,fill=tone)
        pen.text((x+223,13),label,font=med,fill=fg)
    return np.asarray(canvas)
def foot(i,lo,hi,rate):
    pic=Image.new('RGB',(W*2,52),bg);pen=ImageDraw.Draw(pic)
    pen.text((24,13),'DE-50X    /    V9' if de else 'NIGHTJAR   N9    /    V9',font=mono,fill=fg)
    pen.rectangle((390,23,1135,26),fill='#36495c')
    pen.rectangle((390,23,390+int(745*(i-lo)/(hi-lo)),26),fill=color)
    pen.text((1190,13),f'0.5x     {i/rate:05.3f} s     F{i:03d}',font=mono,fill=fg)
    return np.asarray(pic)
def enc(file,w,h,wav=None):
    cmd=[F,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{w}x{h}','-r','30','-i','-']
    if wav:cmd+=['-i',str(wav),'-c:a','aac','-b:a','192k','-shortest']
    return sp.Popen(cmd+['-c:v','libx264','-threads','5','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(file)],stdin=sp.PIPE)
def finish(enc):
    enc.stdin.close()
    if enc.wait():raise RuntimeError('encoder')
def comparison():
    w,h=2304,1296
    draw=setup(w,h,1.18)
    vid=enc(dest/('DE50X_Index_Half.mp4' if de else 'N9_Index_Half.mp4'),2*W,H+110)
    stills=[]
    for k,lo,hi,mark in ([('de',510,768,600)] if de else [('inspect_empty',40,217,124),('inspect',60,237,156)]):
        rate=180 if de else 60
        ids=np.arange(lo,hi+1,rate//60)
        a=eagle() if de else previous(k)
        points=np.load(work/'CloseRead'/(k+'.npz'));read=points['p'];lookup={t:j for j,t in enumerate(points['ids'])}
        before=a['p'][ids] if de else deform(a['bones'][ids].astype('d'))
        xy=gaussian_filter1d(track(a,ids,w,h),1.25,axis=0,mode='nearest')
        head=heading(k)
        still=[]
        for j,i in enumerate(ids):
            m=a['actors'][i].astype('d')
            pair=[]
            for side,p in enumerate([before[j],read[lookup[i]]]):
                img=draw(p,m,a,i,k,side>0)
                box=crop(img,xy[j],704 if not de else 626,407 if not de else 362)
                pair.append(cv2.resize(box,(W,H),interpolation=cv2.INTER_LANCZOS4))
            pair=np.hstack(pair);pair[:,W-1:W+1]=[46,61,73]
            vid.stdin.write(np.vstack([head,pair,foot(i,lo,hi,rate)]).tobytes())
            if i==mark:
                header=Image.fromarray(head.copy())
                for x in (0,W):ImageDraw.Draw(header).text((x+596,17),f'{i/rate:.3f} s',font=mono,fill=fg)
                stills.append(np.vstack([np.asarray(header),pair]))
            if (i-lo)%(10*(rate//60))==0:still.append(cv2.resize(pair[:,W:],(320,185),interpolation=cv2.INTER_AREA))
        while len(still)%4:still.append(np.zeros_like(still[0]))
        Image.fromarray(np.vstack([np.hstack(still[i:i+4]) for i in range(0,len(still),4)])).save(work/(k+'_roll.jpg'),quality=91)
        print('compare',k,flush=True)
    finish(vid)
    Image.fromarray(np.vstack(stills)).save(dest/('DE50X_Index.png' if de else 'N9_Index.png'))
def full():
    w,h=1440,810
    draw=setup(w,h,1.25)
    for k in (['de'] if de else ['inspect_empty','inspect']):
        a=eagle() if de else previous(k)
        rate=180 if de else 60
        ids=np.arange(0,len(a['bones'])-1,rate//30)
        points=np.load(work/'CloseRead'/(k+'.npz'));read=points['p'];lookup={t:j for j,t in enumerate(points['ids'])}
        wav=de_out/'Audio/inspect.wav' if de else out/'Audio'/(k+'.wav')
        vid=enc(dest/('DE50X_R13_Inspect.mp4' if de else 'N9_R5_'+k+'.mp4'),w,h+64,wav)
        name='DE-50X    R13     /     普通检视' if de else 'NIGHTJAR    R5     /     '+('空仓检视' if 'empty' in k else '普通检视')
        for j,i in enumerate(ids):
            p=read[lookup[i]] if i in lookup else deform(a['bones'][i:i+1].astype('d'))[0]
            m=a['actors'][i].astype('d')
            img=draw(p,m,a,i,k)
            bar=Image.new('RGB',(w,64),bg);pen=ImageDraw.Draw(bar)
            pen.rounded_rectangle((24,17,29,45),2,fill=color)
            pen.text((45,13),name,font=bold,fill=fg)
            pen.rectangle((525,31,1090,34),fill='#394955')
            pen.rectangle((525,31,525+int(565*(j+1)/len(ids)),34),fill=color)
            pen.text((1150,19),f'1x     {i/rate:05.2f} / {len(ids)/30:05.2f} s',font=mono,fill=fg)
            vid.stdin.write(np.vstack([img,np.asarray(bar)]).tobytes())
        finish(vid);print('full',k,flush=True)
if __name__=='__main__':
    if 'full' in sys.argv:full()
    else:comparison()
