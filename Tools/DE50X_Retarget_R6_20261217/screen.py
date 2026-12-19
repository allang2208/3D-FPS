from transfer import *
import view
from view import hero,ctx,gl,Image,ImageDraw,ImageFont
s=hero.s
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
def sheet(label,frames,tag='sheet',cols=2,W=400):
    p,m,b=take(label);H=W*9//16
    a=view.Viewer(W,H,1.5);a.fov=82.
    v=ReviewStage(W,H,1.5)
    out=Image.new('RGB',(2*W*cols,H*((len(frames)+cols-1)//cols)))
    for j,f in enumerate(frames):
        for q,im in enumerate((a.draw(TIME[f]),v.draw(p[f],m[f]))):
            tile=Image.fromarray(im)
            ImageDraw.Draw(tile).text((7,7),('MDL' if not q else label)+'   '+str(f),fill='white')
            out.paste(tile,((j%cols*2+q)*W,j//cols*H))
    out.save(work/(tag+'.jpg'),quality=96)
if __name__=='__main__':sheet(sys.argv[1],list(map(int,sys.argv[2:])) or [0,21,50,67,85,104,122,143,169,194,210,222,227,233,251,266,294,313,333,390])
