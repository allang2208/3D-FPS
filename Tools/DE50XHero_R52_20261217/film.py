from preview import *
import av
from fractions import Fraction
dest=out/'Review';dest.mkdir(exist_ok=True)
def font(name,size):return ImageFont.truetype('C:/Windows/Fonts/'+name,size)
F1=font('msyhbd.ttc',34);F2=font('consolab.ttf',23);F3=font('msyhbd.ttc',23)
class Writer:
    def __init__(self,name,W=1920,H=1080):
        self.container=av.open(str(dest/(name+'.mp4')),'w',options={'movflags':'+faststart'})
        v=self.container.add_stream('h264_nvenc',rate=60)
        v.width=W;v.height=H;v.pix_fmt='yuv420p'
        v.options={'preset':'p5','rc':'constqp','qp':'15','bf':'0','g':'60','profile':'high'}
        self.v=v;self.n=0
    def __call__(self,im):
        frame=av.VideoFrame.from_ndarray(np.ascontiguousarray(im),format='rgb24')
        frame.pts=self.n;frame.time_base=Fraction(1,60)
        for pkt in self.v.encode(frame):self.container.mux(pkt)
        self.n+=1
    def end(self):
        for pkt in self.v.encode(None):self.container.mux(pkt)
        self.container.close()
def label(text,minor,orange=False):
    tag=Image.new('RGBA',(344,112));d=ImageDraw.Draw(tag);accent='#ffca8c' if orange else '#90decd'
    d.rounded_rectangle((0,1,343,110),9,fill=(8,15,24,190))
    d.rectangle((0,14,4,99),fill=accent)
    d.text((25,32),text,font=F1,anchor='lm',fill='white')
    d.text((25,81),minor,font=F2,anchor='lm',fill=accent)
    a=np.asarray(tag);alpha=a[:,:,3:].astype('f')/255.
    return a[:,:,:3]*alpha,1-alpha
def stamped(img,tag):
    a=img.copy();v=a[39:151,45:389];v[:]=v*tag[1]+tag[0];return a
def render():
    st=s.Stage(1920,1080,2.)
    x,y=load('idle');p,m=load('finished')
    tag=label('待机','DE-50X   /   R5.2')
    orig=label('标准换弹','DE-50X   /   1x')
    slow=label('标准换弹 · 慢放','DE-50X   /   1/3x',True)
    video=Writer('DE50X_R52_Full')
    clean=Writer('DE50X_R52_Clean');slowmo=Writer('DE50X_R52_Slow')
    for i in range(len(y)-1):
        a=st.render(i,x[i],y[i],near=12.)
        video(stamped(a,tag))
        if i==0: Image.fromarray(a).save(dest/'Idle.jpg',quality=97)
    print('idle complete',flush=True)
    for i in range(len(p)):
        a=st.render(i,p[i],m[i],near=12.)
        if i%3==0:video(stamped(a,orig));clean(a)
        if i in [45,138,153,204,216,294]:
            Image.fromarray(a).save(dest/('Shot_%03d.jpg'%(i//3+1)),quality=97)
        slowmo(stamped(a,slow))
    for i in range(1,61):video(stamped(st.render(i,x[i],y[i],near=12.),tag))
    for obj in (clean,video,slowmo):obj.end();print('frames',obj.n,flush=True)
    # A second review shows the normally occluded side of the V9 mesh.
    st=s.Stage(944,531,2.)
    dual=Writer('DE50X_R52_Dual',1920,736)
    base=Image.new('RGB',(1920,736),'#0e151d');d=ImageDraw.Draw(base)
    for j,(title,caption) in enumerate([('第一人称','01    VIEWMODEL'),('侧面检查','02    CONTACT')]):
        off=960*j
        d.text((30+off,24),caption,font=F2,fill='#83dcd1')
        d.text((30+off,52),title,font=F1,fill='white')
    d.text((1883,67),'R5.2   /   DE-50X   /   1/3x',font=F2,anchor='rm',fill='#ffcb8f')
    for i in range(len(p)):
        fr=base.copy()
        u=i/3
        aa=m[i].copy()
        a=ramp(14.,43.,u)*(1.-ramp(78.,101.,u))
        center=transform(np.array([[0.,35,-15.8]]),aa[0])[0]
        alt=transform(np.array([[0.,0.,3.6]]),aa[4])[0]
        if u<29:alt=transform(np.array([[0.,34.,-25.]]),aa[0])[0]
        c=center*(1.-a*.76)+alt*.76*a
        distance=aa[0,:3,:3]@np.array([17.+a*2,24.,-4.-a*2])
        aa[5]=view(c+distance,c)
        for j,z in enumerate((m[i],aa)):
            fr.paste(Image.fromarray(st.render(i,p[i],z,near=3.5)),(8+960*j,116))
        d=ImageDraw.Draw(fr);d.text((28,692),'F %03d / 379'%(i+1),anchor='lm',font=F2,fill='white')
        d.rectangle((253,689,1878,693),fill='#2c3945')
        d.rectangle((253,689,253+int(i/378*1625),693),fill='#90decd')
        dual(np.asarray(fr))
    dual.end()
    print('dual',dual.n,flush=True)
def ramp(a,b,x):
    u=np.clip((x-a)/(b-a),0.,1.);return u*u*(3-2*u)
if __name__=='__main__':render()
