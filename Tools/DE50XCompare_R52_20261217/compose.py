from view import *
import av,math,os,json
from fractions import Fraction
from PIL import ImageFont
import time
dest=work/'Review'
dest.mkdir(exist_ok=True)
def readMotion():
    d=np.load(base/'Work/DE50XHero_R52_20261217/finished.npz')
    return d['p'],d['m']
def font(name,n):return ImageFont.truetype('C:/Windows/Fonts/'+name,n)
cn=font('msyhbd.ttc',40);small=font('msyh.ttc',27);foot=font('msyh.ttc',24)
num=font('consolab.ttf',34);sub=font('consola.ttf',26);mini=font('consola.ttf',22)
def speed(m,fps=180):
    z=np.asarray(m,dtype='d')
    rv=Rotation.from_matrix(z[1:,:,:]@z[:-1,:,:].transpose(0,2,1)).as_rotvec()
    return np.degrees(np.linalg.norm(rv,axis=1))*fps
def peaks(q,fps):
    return {'peak_deg_s':round(float(np.max(q)),3),'peak_s':round((int(q.argmax())+.5)/fps,4),
            'total_deg':round(float(q.sum())/fps,3),'end_s':round(len(q)/fps,5)}
class Encoder:
    def __init__(self,name):
        self.name=name
        self.dest=dest/(name+'.mp4');self.o=av.open(str(self.dest),'w',options={'movflags':'+faststart'})
        st=self.o.add_stream('h264_nvenc',rate=60)
        st.width=2560;st.height=1024;st.pix_fmt='yuv420p'
        st.options={'preset':'p5','rc':'constqp','qp':'15','bf':'0','g':'60','profile':'high'}
        self.stream=st;self.idx=0
    def write(self,im):
        frame=av.VideoFrame.from_ndarray(im,format='rgb24')
        frame.pts=self.idx;frame.time_base=Fraction(1,60)
        for p in self.stream.encode(frame):self.o.mux(p)
        self.idx+=1
    def close(self):
        for p in self.stream.encode():self.o.mux(p)
        self.o.close()
        print(self.name,self.idx,'frames',self.dest.stat().st_size,flush=True)
amber=(253,191,112);mint=(118,224,209);ink=(244,247,250);secondary=(164,184,199);hair=(50,64,78)
class Layout:
    def __init__(self,s1,s2,wide=False,runtime=False):
        self.s1=s1;self.s2=s2;self.native=runtime;self.wide=wide
        self.T=max(len(s1),len(s2))
        self.maxV=math.ceil(max(max(s1),max(s2))/10.)*10
        self.x=501;self.X=2310;self.y=981;self.y0=861
        self.base=Image.new('RGB',(2560,1024),(11,19,29))
        d=ImageDraw.Draw(self.base)
        d.rectangle((0,0,2559,104),fill=(16,25,37))
        d.line((1280,0,1280,110),fill=hair,width=2)
        left='GMod  /  实机录制' if runtime else 'GMod  /  原版 MDL 离线播放'
        leftsub='mg_iw9_decho     ·     reload   /   P0' if not wide else '加宽视野观察    ·    reload   /   P0'
        for x,col,title,label in [(38,amber,left,leftsub),(1317,mint,'R5.2  /  项目动画','DE-50X    +    V9     ·     标准换弹')]:
            d.rounded_rectangle((x,22,x+6,83),radius=3,fill=col)
            d.text((x+26,35),title,anchor='lm',font=cn,fill=ink)
            d.text((x+28,80),label,anchor='lm',font=foot,fill=col)
        d.line((0,825,2559,825),fill=hair,width=2)
        d.text((37,865),'镜头角速度',font=font('msyhbd.ttc',31),anchor='lm',fill=ink)
        d.text((37,916),'GMod',font=num,anchor='lm',fill=amber)
        d.text((37,968),'R5.2',font=num,anchor='lm',fill=mint)
        for f in [0,.5,1.,1.5,2.]:
            if f>self.T/180.:continue
            x=self.cx(f*180)
            d.line((x,self.y0,x,self.y),fill=hair,width=1)
            d.text((x,1002),'%.1fs'%f,font=mini,anchor='mm',fill=secondary)
        for f in [0.,.5,1.]:
            y=self.cy(f*self.maxV)
            d.line((self.x,y,self.X,y),fill=hair,width=1)
            d.text((self.x-18,y),str(int(f*self.maxV)),font=mini,anchor='rm',fill=secondary)
        for signal,col in [(s1,amber),(s2,mint)]:
            d.line([(self.cx(j+.5),self.cy(v)) for j,v in enumerate(signal)],fill=col,width=4,joint='curve')
        d.text((2514,916),'同一起点',anchor='rm',font=foot,fill=secondary)
        d.text((2514,961),'真实时长',anchor='rm',font=foot,fill=secondary)
        self.fills=[]
        for i in range(2):
            h=self.base.copy();d=ImageDraw.Draw(h)
            sign='原速  1×' if not i else '慢放  1/3×'
            d.rounded_rectangle((2304,24,2516,81),radius=10,fill=(36,50,64))
            d.text((2410,52),sign,font=font('msyhbd.ttc',29),anchor='mm',fill=ink)
            self.fills.append(np.array(h))
    def cx(self,k):return int(self.x+(self.X-self.x)*k/self.T)
    def cy(self,v):return int(self.y-(self.y-self.y0)*v/self.maxV)
    def compose(self,left,right,j,slow):
        body=self.fills[int(slow)]
        body[105:825,:1280]=left;body[105:825,1280:]=right
        body[105:825,1279:1281]=hair
        panel=Image.fromarray(body)
        d=ImageDraw.Draw(panel)
        t=j/180.
        d.text((1244,53),'%06.3f s'%t,font=font('consolab.ttf',38),fill=ink,anchor='rm')
        x=self.cx(j);d.line((x,self.y0-8,x,self.y+5),fill=ink,width=2)
        for line,numy,col in [(self.s1,915,amber),(self.s2,968,mint)]:
            val=line[j] if j<len(line) else 0
            y=self.cy(val);d.ellipse((x-6,y-6,x+6,y+6),fill=col,outline=ink,width=2)
            d.text((208,numy),('%5.1f'%val)+' °/s',font=num,anchor='lm',fill=col)
        if j>len(self.s2):
            d.text((2490,776),'R5.2 已结束  ·  末帧保持',font=foot,fill=ink,stroke_width=2,stroke_fill=(8,17,28),anchor='rm')
        if j>len(self.s1):
            d.text((1210,776),'原版已结束  ·  末帧保持',font=foot,fill=ink,stroke_width=2,stroke_fill=(8,17,28),anchor='rm')
        return np.array(panel)
def show():
    a=Viewer(1280,720,2);b=hero.s.Stage(1280,720,2.)
    pts,cam=readMotion()
    assert len(pts)==379
    # No stretching: the original sequence spans 65 time intervals at 30 Hz.
    times=np.arange(391)/180.
    src=[source_camera(a.at(t)[a.cam])[0] for t in times]
    s1=speed(src);s2=speed(cam[:,5,:3,:3])
    info={'source':peaks(s1,180),'R52':peaks(s2,180),'timescale':1,'source_branch':'reload P0, record 79','runtime':False,
          'model_sha256':hashlib.sha256(get(key)).hexdigest(),'right':hashlib.sha256((base/'Work/DE50XHero_R52_20261217/finished.npz').read_bytes()).hexdigest()}
    print(info,flush=True)
    (dest/'Timing.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    wide=Layout(s1,s2,True)
    regular=Layout(s1,s2)
    normal=Encoder('Original_vs_R52_1x')
    slow=Encoder('Original_vs_R52_Slow')
    opened=Encoder('Original_vs_R52_Wide')
    wide_normal=Encoder('Original_vs_R52_Wide_1x')
    t0=time.perf_counter();sheet=Image.new('RGB',(1280,6*256))
    for j,t in enumerate(times):
        a.fov=64.
        L=a.draw(t);k=min(j,len(pts)-1)
        R=b.render(k,pts[k],cam[k],near=12.)
        panel=regular.compose(L,R,j,True)
        slow.write(panel)
        if j%3==0:normal.write(regular.compose(L,R,j,False))
        if j==0 or j==180 or j==219:Image.fromarray(panel).save(dest/('Compare_%03d.jpg'%j),quality=96,subsampling=0)
        a.fov=90.
        view90=a.draw(t)
        if j%3==0:wide_normal.write(wide.compose(view90,R,j,False))
        detail=wide.compose(view90,R,j,True)
        opened.write(detail)
        if j==180:Image.fromarray(detail).save(dest/'Wide_1000ms.jpg',quality=96,subsampling=0)
        for ix,v in enumerate([0,42,72,105,138,161,180,213,235,265,298,348]):
            if j==v:
                sheet.paste(Image.fromarray(panel if ix%2==0 else detail).resize((640,256),Image.Resampling.LANCZOS),(ix%2*640,ix//2*256))
        if not j%64:print('comparing',j,'/',len(times),round(time.perf_counter()-t0,2),flush=True)
    for a in (normal,slow,opened,wide_normal):a.close()
    sheet.save(work/'compare-check.jpg',quality=95)
if __name__=='__main__':show()
