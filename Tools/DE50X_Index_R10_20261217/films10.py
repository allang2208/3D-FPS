from skin10 import *
work=out
from sample import selected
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
    def __init__(self,wide,slow,label,total):
        self.last=total-1
        a=Image.new('RGB',(2560,936),dark);d=ImageDraw.Draw(a)
        self.slow=slow
        for x,col,label,tag in [(0,amber,'GMod  /  原版'+label+'','ORIGINAL    ·    LOCAL MDL'),(1280,mint,'R10  /  V9 骨骼重定向','RETARGET    ·    DE-50X   /   V9')]:
            d.rounded_rectangle((x+39,26,x+46,78),3,fill=col)
            d.text((x+68,50),label,font=txt,anchor='lm',fill=white)
            d.text((x+1229,53),tag,font=sm,anchor='rm',fill=col)
        d.line((1280,20,1280,83),fill='#354657',width=2)
        d.line((0,825,2560,825),fill='#384652',width=2)
        d.rounded_rectangle((38,853,235,909),9,fill='#233444')
        d.text((136,880),'1/3×  慢放' if slow else '1×  原速',font=font('msyhbd.ttc',28),anchor='mm',fill=white)
        d.text((267,881),'双侧加宽' if wide else '原视野参数',font=note,anchor='lm',fill=dim)
        for j in range(61):
            x=round(665+1279*j/60)
            d.line((x,883,x,893+(6 if j%5==0 else 0)),fill='#516579' if j%5 else '#a8b4c5',width=2)
        d.rectangle((665,868,1944,874),fill='#324657')
        d.text((2502,880),'镜头角速度',font=note,anchor='rm',fill=dim)
        self.template=np.array(a)
    def draw(self,L,R,i,a,b):
        img=self.template.copy()
        img[105:825,:1280]=L;img[105:825,1280:]=R
        img[105:825,1279:1281]=[23,39,50]
        img[868:875,665:666+round(i/self.last*1279)]=[128,224,208]
        im=Image.fromarray(img);d=ImageDraw.Draw(im)
        x=round(665+i*1279/self.last)
        d.rounded_rectangle((x-2,860,x+2,905),2,fill=white)
        d.text((604,880),'%.3f s'%(i/180.),font=num,anchor='rm',fill=white)
        d.text((2004,880),'%5.1f °/s'%a,font=num,anchor='lm',fill=amber)
        d.text((2196,880),'%5.1f °/s'%b,font=num,anchor='lm',fill=mint)
        return np.asarray(im)
def velocity(m):
    r=Rotation.from_matrix(m[1:]@m[:-1].transpose(0,2,1))
    return np.r_[np.degrees(r.magnitude())*FREQ,0.]
def main(n,modes):
    folder=work/n
    label={'idle':'动态待机','equip':'首次装备','inspect':'普通检视','reload':'标准换弹','fire':'普通开火','last':'末发后锁','empty':'空仓换弹'}[n]
    clip=Clip(n)
    a,r=controller(n,1280,720,1.65)
    standalone=ReviewStage(1920,1080,1.50,90.)
    pts=np.load(folder/'evaluated.npy','r')
    take=np.load(folder/'motion.npz' if n=='idle' else work/(n+'.npz'))
    m=take['m'];times=np.arange(len(m))/180.
    poses=clip.world(clip.p,clip.q)
    icam=clip.names.index('tag_camera')
    left=np.stack([view.source_camera(z[icam])[0] for z in poses])
    b=C.T@m[:,5,:3,:3]@CAM.T@C
    va=velocity(b)
    # Angular speed uses the independently sampled original camera, not the project clip.
    right=va;orig=[]
    for block in range(0,len(times),324):
        frame=clip.sample(times[block:block+324])
        orig.extend([view.source_camera(z[icam])[0] for z in frame])
    orig=np.array(orig);va=velocity(orig)
    result=dict(id=n,source=selected[n],samples=clip.count,frames=len(times),duration=clip.duration,rate=clip.playback,
                camera_basis_error=float(abs(b-orig).max()),speed_error=float(abs(right-va).max()),
                peak=float(va.max()),rotation_travel=float(va.sum()/180))
    (dest/(n+'_sync.json')).write_text(json.dumps(result,indent=2))
    print(result,flush=True)
    points={'idle':[0,1800,3500],'equip':[54,110,190],'inspect':[92,178,277,600],'reload':[105,180,225],'fire':[6,18,30,51,108],'last':[0,3,8,22,39],'empty':[39,54,124,145,168,247,276,289,328]}[n]
    start=time.time()
    if n in ['fire','last']:
        tr=np.load(folder/'trigger.npz')
        obj=s.objs[0]
        selector=np.full(len(obj.norm),-1,dtype=int)
        selector[tr['ids']]=np.arange(len(tr['ids']))
        ids=selector[obj.ids]
        mask=ids>=0
    for mode in modes:
        wide=mode=='Wide'
        a.fov=r.fov=90. if wide else 64.
        stem=n+'_'+mode
        normal=Encoder(stem+'_1x');slow=Encoder(stem+'_Slow')
        if wide:single=Encoder(n+'_Clean',1920,1080)
        fast=Pair(wide,False,label,len(pts));sl=Pair(wide,True,label,len(pts))
        for j,t in enumerate(times):
            if n in ['fire','last']:
                obj.buf[mask,:3]=(tr['start']+tr['delta']*tr['track'][j])[ids[mask]]
                obj.vbo.write(obj.buf)
            L=a.draw(t);R=r.draw(pts[j],m[j])
            if j%3==0:
                normal.send(fast.draw(L,R,j,va[j],right[j]))
                if wide:single.send(standalone.draw(pts[j],m[j]))
            pair=sl.draw(L,R,j,va[j],right[j]);slow.send(pair)
            if wide and j in points:Image.fromarray(pair).save(dest/('%s_%04d.jpg'%(n,j)),quality=97)
            if j%300==0:print(n,mode,j,len(times),round(time.time()-start,2),flush=True)
        normal.end();slow.end()
        if wide:single.end()
if __name__=='__main__':main(sys.argv[1],sys.argv[2:] or ['Wide','NativeFOV'])
