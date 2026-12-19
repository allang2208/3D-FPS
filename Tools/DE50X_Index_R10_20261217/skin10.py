from base10 import *
from screen9 import *
import screen9
# The dual-view renderer reuses all R9 geometry. Only V9's skin shader samples the independent local relief.
oldhand=s.objs[5]
detail=np.load(out/'Project/T_R10_IndexDetail.npz')['data']
height=ctx.texture((4096,4096),3,detail.tobytes())
height.build_mipmaps();height.filter=gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR;height.anisotropy=8.
extra="""
 vec3 fold=texture(index_detail,st).rgb;
 float h=fold.r*.042;
 vec3 tang=cross(dy,n);
 vec3 binormal=cross(n,dx);
 float det=dot(tang,dx);
 vec3 grad=sign(det)*(dFdx(h)*tang+dFdy(h)*binormal);
 n=normalize(n-grad/max(abs(det),.000001));
 base*=mix(vec3(1.),vec3(1.027,.939,.916),fold.b);
 base*=mix(vec3(1.),vec3(.76,.685,.642),fold.g);
 rough=clamp(rough+fold.g*.04,.46,.85);
"""
skin_fs=s.fs.replace('void main(){','layout(binding=5) uniform sampler2D index_detail;\nvoid main(){').replace(' vec3 l=normalize(vec3(-.65',extra+' vec3 l=normalize(vec3(-.65')
std=s.prog
fine=ctx.program(vertex_shader=s.vs,fragment_shader=skin_fs)
s.prog=fine
newhand=s.Draw('V9')
s.prog=std
def change(flag):
    if flag:
        s.objs[5]=newhand
        height.use(5)
    else:s.objs[5]=oldhand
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
        custom_pose(m[5],eye,proj@np.linalg.inv(eye),self.sun)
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

def controller(name,W,H,ss=1.65):
    ref,_=screen9.controller(name,W,H,ss)
    change(True)
    return ref,ReviewStage(W,H,ss,90.)

def custom_pose(m,eye,vp,sun):
    write(fine['sun'],sun);write(fine['vp'],vp);write(fine['m'],m)
    fine['eye'].value=tuple(eye[:3,3]);fine['kind'].value=2
    height.use(5)
