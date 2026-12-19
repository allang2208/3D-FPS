from screen import *
from fractions import Fraction
import av,cv2,time
dest=work/'Review'
dest.mkdir(exist_ok=True)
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
class Pair:
    def __init__(self,wide,slow):
        a=Image.new('RGB',(2560,936),dark);d=ImageDraw.Draw(a)
        self.slow=slow
        for x,col,label,tag in [(0,amber,'GMod  /  原版换弹','ORIGINAL    ·    MDL   /   P0'),(1280,mint,'R6  /  V9 骨骼重定向','RETARGET    ·    DE-50X   /   V9')]:
            d.rounded_rectangle((x+39,26,x+46,78),3,fill=col)
            d.text((x+68,50),label,font=txt,anchor='lm',fill=white)
            d.text((x+1229,53),tag,font=sm,anchor='rm',fill=col)
        d.line((1280,20,1280,83),fill='#354657',width=2)
        d.line((0,825,2560,825),fill='#384652',width=2)
        d.rounded_rectangle((38,853,235,909),9,fill='#233444')
        d.text((136,880),'1/3×  慢放' if slow else '1×  原速',font=font('msyhbd.ttc',28),anchor='mm',fill=white)
        d.text((267,881),'双侧加宽' if wide else '原视野参数',font=note,anchor='lm',fill=dim)
        for j in range(66):
            x=round(665+1279*j/65)
            d.line((x,883,x,893+(6 if j%5==0 else 0)),fill='#516579' if j%5 else '#a8b4c5',width=2)
        d.rectangle((665,868,1944,874),fill='#324657')
        d.text((2502,880),'镜头角速度',font=note,anchor='rm',fill=dim)
        self.template=np.array(a)
    def draw(self,L,R,i,a,b):
        img=self.template.copy()
        img[105:825,:1280]=L;img[105:825,1280:]=R
        img[105:825,1279:1281]=[23,39,50]
        img[868:875,665:666+round(i/390*1279)]=[128,224,208]
        im=Image.fromarray(img);d=ImageDraw.Draw(im)
        x=round(665+i*1279/390)
        d.rounded_rectangle((x-2,860,x+2,905),2,fill=white)
        d.text((604,880),'%.3f s'%(i/180.),font=num,anchor='rm',fill=white)
        d.text((2004,880),'%5.1f °/s'%a,font=num,anchor='lm',fill=amber)
        d.text((2196,880),'%5.1f °/s'%b,font=num,anchor='lm',fill=mint)
        return np.asarray(im)
def velocity(m):
    r=Rotation.from_matrix(m[1:]@m[:-1].transpose(0,2,1))
    return np.r_[np.degrees(r.magnitude())*FREQ,0.]
def main():
    a=view.Viewer(1280,720,2);r=ReviewStage(1280,720,2)
    standalone=ReviewStage(1920,1080,1.6,90.)
    p=np.load(work/'evaluated.npy',mmap_mode='r');t=np.load(work/'R6.npz');m=t['m']
    left=np.array([view.source_camera(a.at(z)[a.cam])[0] for z in TIME])
    right=C.T@m[:,5,:3,:3]@CAM.T@C
    va=velocity(left);vb=velocity(right)
    data={'fps':60,'source_samples':66,'duration_s':float(TIME[-1]),'samples':len(p),'source_tag_peak_deg_s':float(va.max()),
          'target_camera_peak_deg_s':float(vb.max()),'peak_error_deg_s':float(abs(va-vb).max()),'camera_basis_error':float(abs(right-left).max()),
          'source_angular_travel':float(va.sum()/FREQ),'project_angular_travel':float(vb.sum()/FREQ)}
    print(data,flush=True);(dest/'sync.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    # Source samples at their native time. Every third output sample also goes to the 1x video.
    start=time.time()
    for wide in (True,False):
        name='Wide' if wide else 'NativeFOV'
        a.fov=r.fov=90. if wide else 64.
        normal=Encoder('DE50X_R6_'+name+'_1x');slow=Encoder('DE50X_R6_'+name+'_Slow')
        if wide:single=Encoder('DE50X_R6_Clean',1920,1080)
        normal_frame=Pair(wide,False);slow_frame=Pair(wide,True)
        for i,sec in enumerate(TIME):
            L=a.draw(sec);R=r.draw(p[i],m[i])
            if i%3==0:
                normal.send(normal_frame.draw(L,R,i,va[i],vb[i]))
                if wide:single.send(standalone.draw(p[i],m[i]))
            pair=slow_frame.draw(L,R,i,va[i],vb[i]);slow.send(pair)
            if wide and i in [0,102,180,225,248,322]:
                Image.fromarray(pair).save(dest/('Pair_%03d.jpg'%i),quality=97,subsampling=0)
            if i%90==0:print(name,i,round(time.time()-start,1),flush=True)
        normal.end();slow.end()
        if wide:single.end()
if __name__=='__main__':main()
