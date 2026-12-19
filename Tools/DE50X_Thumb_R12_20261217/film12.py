"""Two independently evaluated sequences, a single continuous clock and projection."""
from base12 import *
from view11 import *
root11=root12
from PIL import Image,ImageDraw,ImageFont
import av,cv2,time
from fractions import Fraction
dest=root11/'Review';show=root11/'Show'
def font(key,n):return ImageFont.truetype('C:/Windows/Fonts/'+key,n)
txt=font('msyhbd.ttc',36);note=font('msyh.ttc',26);num=font('consolab.ttf',30);sm=font('consola.ttf',26)
white='#f4f7fa';dim='#a2b6c7';amber='#ffbd77';mint='#80e4cf';dark='#0b131c'
class Encoder:
    def __init__(self,name,W=2560,H=936):
        self.name=name;self.o=av.open(str(dest/(name+'.mp4')),'w',options={'movflags':'+faststart'})
        st=self.o.add_stream('h264_nvenc',rate=60);st.width=W;st.height=H;st.pix_fmt='yuv420p'
        st.options={'preset':'p5','rc':'constqp','qp':'14','bf':'0','g':'60','profile':'high'}
        self.st=st;self.n=0
    def send(self,im):
        pic=av.VideoFrame.from_ndarray(np.ascontiguousarray(im),format='rgb24')
        pic.pts=self.n;pic.time_base=Fraction(1,60)
        for pack in self.st.encode(pic):self.o.mux(pack)
        self.n+=1
    def end(self):
        for p in self.st.encode(None):self.o.mux(p)
        self.o.close();print(self.name,self.n,flush=True)

def original_title(t):
    if t<42:return '旧弹匣退出'
    if t<175:return '新弹匣入位'
    if t<206:return '插入完成'
    if t<258:return '左手移向套筒'
    if t<276:return '后拉'
    if t<288:return '复进'
    if t<332:return '回握'
    return '待机'
def custom_title(t):
    if t<42:return '旧弹匣退出'
    if t<147:return '新弹匣入位'
    if t<187:return '拇指抬起'
    if t<196:return '接触解脱杆'
    if t<207:return '按压解脱杆'
    if t<219:return '套筒复进'
    if t<243:return '复进到位'
    if t<300:return '回握'
    return '待机'
def title(rate):
    bg=Image.new('RGB',(2560,936),dark)
    d=ImageDraw.Draw(bg)
    for k,(color,label,code) in enumerate([(amber,'GMod   /   原版空仓换弹','ORIGINAL   /   MDL'),(mint,'R12 B   /   拇指按压解脱杆','DE-50X   /   V9')]):
        x=k*1280+35
        d.rounded_rectangle((x,23,x+9,77),4,fill=color)
        d.text((x+30,52),label,font=font('msyhbd.ttc',41),fill=white,anchor='lm')
        d.text((x+1204,52),code,font=font('consolab.ttf',28),anchor='rm',fill=color)
        d.ellipse((x,868,x+16,884),fill=color)
    d.line((0,824,2559,824),fill='#344452',width=2)
    d.line((1279,0,1279,823),fill='#243341',width=3)
    d.line((685,890,1875,890),fill='#2b414f',width=6)
    d.text((685,860),'原速    1×' if rate==1 else '慢放    1/3×',font=font('msyhbd.ttc',29),anchor='lm',fill=white)
    d.text((1875,860),'02.267 s',font=num,anchor='rm',fill=dim)
    return np.array(bg)
label_font=font('msyhbd.ttc',35)
def card(base,left,right,i):
    im=base.copy()
    im[103:823,:1278]=left[:,:1278];im[103:823,1281:]=right[:,1:]
    a=Image.fromarray(im);d=ImageDraw.Draw(a)
    d.text((72,876),original_title(i),anchor='lm',font=label_font,fill=amber)
    d.text((2488,876),custom_title(i),anchor='rm',font=label_font,fill=mint)
    d.text((1280,858),'%06.3f s'%(i/180),anchor='mm',font=num,fill=white)
    x=round(685+1190*i/408)
    d.line((685,890,x,890),fill=mint,width=6)
    d.ellipse((x-7,883,x+7,897),fill=white)
    return np.asarray(a)
def pair():
    ref,stage=controller('empty',1280,720,1.68)
    single=ReviewStage(1920,1080,1.44,90.)
    ref.fov=90.;stage.fov=90.
    p=np.load(root11/'empty/evaluated.npy','r');m=np.load(root11/'empty.npz')['m']
    tool=Instrument();frame1=title(1);frame3=title(3)
    normal=Encoder('Release_1x');slow=Encoder('Release_Slow');clean=Encoder('Release_B',1920,1080)
    for i in range(len(p)):
        tool.set(tool.track[i])
        left=ref.draw(i/180)
        right=stage.draw(p[i],m[i])
        plate=card(frame3,left,right,i)
        if i%3==0:
            normal.send(card(frame1,left,right,i))
            clean.send(single.draw(p[i],m[i]))
        slow.send(plate)
        if i in [45,140,185,195,202,207,213,219,250,280,296]:Image.fromarray(plate).save(dest/('Pair_%03d.jpg'%i),quality=97)
        if i%90==0:print('frame',i,flush=True)
    for encoder in (normal,slow,clean):encoder.end()
if __name__=='__main__':pair()
