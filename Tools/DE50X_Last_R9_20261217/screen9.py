from transfer import *
import view
from view import hero,ctx,gl,Image,ImageDraw,ImageFont
s=hero.s
def shellmesh(folder=work):
    me=np.load(folder/'Shell.npz')
    blob=np.column_stack((me['co'][me['vi']],me['norm'],me['uv'])).astype('f')
    s.objs[3].buf.write(blob)
shellmesh()
def write(u,m):u.write(np.ascontiguousarray(m.T,dtype='f'))
class ReviewStage(s.Stage):
    def __init__(self,W,H,ss=2.,fov=82.):
        super().__init__(W,H,ss)
        self.map0=CAM.T;self.fov=fov
    def draw(self,p,mx):
        m=mx.copy();eye=m[5].copy();m[5]=np.eye(4)
        s.objs[5].update(p)
        near,far=1.3*S,160*S
        Y=4/(3*np.tan(np.radians(self.fov*.5)))
        proj=np.array([[Y*9/16,0,0,0],[0,Y,0,0],[0,0,-(far+near)/(far-near),-2*far*near/(far-near)],[0,0,-1,0]])
        self.sun[:3,3]=-self.sun[:3,:3]@(m[0,:3,:3]@np.array([0,38,-13])+m[0,:3,3])
        write(s.zprog['sun'],self.sun);write(s.prog['sun'],self.sun)
        write(s.prog['vp'],proj@np.linalg.inv(eye));s.prog['eye'].value=tuple(eye[:3,3])
        self.light.use();self.light.clear()
        for i in range(6):
            write(s.zprog['m'],m[i]);s.objs[i].zvao.render()
        self.scene.use();self.scene.clear();self.z.use(3)
        for i in range(6):
            write(s.prog['m'],m[i]);s.objs[i].paint()
        self.output.use();self.output.clear();self.col.use(0);self.depth.use(1);s.back.use(2)
        s.finish['sep'].value=(1./self.hi[0],1./self.hi[1]);s.finish['dz'].value=near
        write(s.finish['map'],self.map0@eye[:3,:3]);s.fsq.render(vertices=3)
        return np.frombuffer(self.output.read(components=3),np.uint8).reshape(self.H,self.W,3)[::-1].copy()
def take(label):
    d=np.load(work/(label+'.npz'))
    return d['p'],d['m'],d['bones']
def controller(name,W,H,ss=1.65):
    clip=Clip(name)
    total=int(round(clip.duration*180))+1
    class Cache:
        start=-1
        def at(self,t):
            k=int(round(t*180))
            if self.start<0 or not self.start<=k<self.start+len(self.pose):
                self.start=k
                self.pose=clip.sample(np.arange(k,min(k+360,total))/180)
            return self.pose[k-self.start]
    ref=Cache()
    view.source=lambda:(ref.at,clip.names,None)
    a=view.Viewer(W,H,ss)
    a.fov=90.
    v=ReviewStage(W,H,ss,90.)
    return a,v
def sheet(name,label,ids,suffix=None,width=372,cols=2,fov=90):
    d=np.load(work/(label+'.npz'));p=d['p'];m=d['m']
    W=width;H=int(width*9/16);a,v=controller(name,W,H);a.fov=v.fov=fov
    sheet=Image.new('RGB',(cols*W*2,H*((len(ids)+cols-1)//cols)))
    for j,i in enumerate(ids):
        for loc,tile in enumerate([a.draw(i/180),v.draw(p[i],m[i])]):
            im=Image.fromarray(tile);ImageDraw.Draw(im).text((4,5),('%d / '%i)+('R9' if loc else 'Source'),fill='white')
            sheet.paste(im,((2*(j%cols)+loc)*W,j//cols*H))
    sheet.save(work/((suffix or label)+'_sheet.jpg'),quality=96)
def contact():
    p,m,b=take('candidates')
    st=ReviewStage(560,315,2,68.)
    plate=Image.new('RGB',(1680,630))
    for j,v in enumerate(p):
        im=Image.fromarray(st.draw(v,m[j]));ImageDraw.Draw(im).text((11,10),str(j))
        plate.paste(im,((j%3)*560,j//3*315))
    plate.save(work/'contact.jpg',quality=97)
if __name__=='__main__':
    if len(sys.argv)==1:contact()
    else:sheet(sys.argv[1],sys.argv[2],list(map(int,sys.argv[3:])))
