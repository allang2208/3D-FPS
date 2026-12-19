"""Use the DE V9 localized relief over the same UVs. Original shader is retained for the left column."""
import stage as lib
import numpy as np
from library import de_root
layer=np.load(de_root/'T_R10_IndexDetail.npz')['data']
height=lib.ctx.texture((4096,4096),3,layer.tobytes())
height.build_mipmaps();height.filter=lib.gl.LINEAR_MIPMAP_LINEAR,lib.gl.LINEAR;height.anisotropy=8.
extra="""
 vec3 fold=texture(index_detail,st).rgb;
 float h=fold.r*.025;
 vec3 tang=cross(dy,n);
 vec3 binormal=cross(n,dx);
 float det=dot(tang,dx);
 vec3 grad=sign(det)*(dFdx(h)*tang+dFdy(h)*binormal);
 n=normalize(n-grad/max(abs(det),.000001));
 base*=mix(vec3(1.),vec3(1.027,.939,.916),fold.b);
 base*=mix(vec3(1.),vec3(.83,.78,.75),fold.g);
 rough=clamp(rough+fold.g*.04,.46,.85);
"""
old=lib.hands;prev=lib.prog
fs=lib.fs.replace('void main(){','layout(binding=5) uniform sampler2D index_detail;\nvoid main(){').replace(' vec3 l=normalize(vec3(-.65',extra+' vec3 l=normalize(vec3(-.65')
fine=lib.ctx.program(vertex_shader=lib.vs,fragment_shader=fs)
class Hand(lib.Draw):
    def paint(self):
        height.use(5)
        for name in ['sun','m','vp','eye']:fine[name].write(prev[name].read())
        for k,v in self.kinds:
            for j,tex in enumerate(lib.textures[4]):tex.use(j)
            fine['kind'].value=k
            v.render()
lib.prog=fine
new=Hand('V9')
lib.prog=prev
def show5(flag):lib.hands=new if flag else old
