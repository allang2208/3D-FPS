"""GPU contact sheets and 60 Hz dailies from the reopened Blender action board."""
from paths import *
import numpy as np,cv2,math,time
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(PROJ/'Work/CrimsonAntlerMothPreviewR4/lib'))
import moderngl as gl
VS="""#version 430
layout(std430,binding=0) readonly buffer Animation {mat4 skin[];};
in vec3 p;in vec3 normal;in vec2 uv;in vec4 T;in vec4 J;in vec4 W;in float layer;
out vec3 pos,n,tn;out vec4 lightP;out vec2 st;flat out int m;out float sgn;
uniform mat4 vp,lp;
void main(){
mat4 M=skin[int(J.x)]*W.x+skin[int(J.y)]*W.y+skin[int(J.z)]*W.z+skin[int(J.w)]*W.w;
vec4 q=M*vec4(p,1);pos=q.xyz;n=mat3(M)*normal;tn=mat3(M)*T.xyz;sgn=T.w;st=uv;m=int(layer+.1);lightP=lp*q;gl_Position=vp*q;
}"""
FS="""#version 430
in vec3 pos,n,tn;in vec4 lightP;in vec2 st;flat in int m;in float sgn;
uniform vec3 eye;uniform sampler2D alb[4],bump[4],orm[4];uniform sampler2DShadow depth;
out vec4 frag;
float sat(float x){return clamp(x,0,1);}
float shadow(){
 vec3 q=.5+.5*lightP.xyz;
 if(any(lessThan(q.xy,vec2(.003)))||any(greaterThan(q.xy,vec2(.997))))return 1.;
 float f=0.;
 for(int j=-1;j<=1;j++)for(int k=-1;k<=1;k++)
 f+=texture(depth,q+vec3(float(j)*.00052,float(k)*.00052,-.00195));
 return f/9.;
}
vec3 beam(vec3 N,vec3 V,vec3 L,vec3 f0,float rough,vec3 dif){
 L=normalize(L);vec3 H=normalize(V+L);
 float nl=sat(dot(N,L)),nv=sat(dot(N,V)),nh=sat(dot(N,H)),vh=sat(dot(V,H));
 float a2=pow(rough,4.),k=pow(rough+1.,2.)*.125;
 float d=a2/(3.141593*pow(nh*nh*(a2-1.)+1.,2.)+.00001);
 vec3 f=mix(f0,vec3(1),pow(1.-vh,5.));
 return nl*(dif*.34+f*d/max(.003,4.*(nv*(1.-k)+k)*(nl*(1.-k)+k)));
}
void main(){
 vec3 N=normalize(n),V=normalize(eye-pos);
 vec3 B;float a=1.,r=.30,met=0.;
 if(m<=3){
   vec3 t=normalize(tn-N*dot(N,tn)),b=cross(N,t)*sign(sgn);
   vec3 A=texture(alb[m],st).rgb;B=pow(A,vec3(2.2));
   vec3 nm=texture(bump[m],st).rgb*2.-1.;
   vec3 mask=texture(orm[m],st).rgb;
   a=mask.r;r=clamp(mask.g,.18,.76);met=mask.b;
   if(m==3){nm.y*=-1.;met=0.;a=.51+.49*a;r=.61;B*=vec3(.67,.60,.55);}
   N=normalize(N+(t*nm.x+b*nm.y)*(m==2?.9:m==1?.25:m==3?.55:.72));
 }else{
   if(m==4){B=vec3(.38,.012,.007);r=.38;}
   else if(m==5){B=vec3(.72,.36,.071);met=.93;}
   else if(m==6){B=vec3(.072,.028,.019);r=.57;}
   else {B=vec3(.43,.37,.28);met=.93;}
 }
 if(dot(N,V)<0.)N=-N;
 vec3 F=mix(vec3(.039),B,met),R=reflect(-V,N),dif=B*(1.-met);
 float edge=pow(1.-sat(dot(V,N)),4.);
 vec3 env=mix(vec3(.21,.18,.15),vec3(.50,.62,.73),sat(.5+.5*R.z));
 env+=vec3(1.3,1.25,1.17)*exp(-pow((R.z-.62)/(.076+.39*r),2.));
 env+=vec3(.9,.81,.69)*exp(-pow((R.x+.74)/(.065+.29*r),2.));
 float sh=.18+.82*shadow();
 vec3 c=dif*vec3(.33,.35,.39)+env*(F+(.74-F)*edge)*(.97-.54*r);
 c+=vec3(3.0,2.76,2.46)*beam(N,V,vec3(-.46,-.36,.81),F,max(r,.31),dif)*sh;
 c+=vec3(.91,1.18,1.60)*beam(N,V,vec3(.52,.56,.44),F,max(.38,r),dif);
 c+=vec3(.51,.395,.31)*beam(N,V,vec3(.36,-.66,-.24),F,max(.5,r),dif);
 c*=mix(.36,1.,a)*(.80+.2*sh);
 if(m==0)c+=.038*env;
 if(m==3)c+=B*vec3(.13,.046,.038)*edge;
 c=max(c,vec3(0.));
 c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
 frag=vec4(pow(clamp(c,0.,1.),vec3(1./2.2)),1.);
}"""
BG="""#version 430
out vec4 frag;in vec2 p;
float gaussian(vec2 coord,vec2 spread){vec2 d=coord/spread;return exp(-dot(d,d));}
void main(){
vec2 uv=p;
vec3 c=mix(vec3(.075,.102,.116),vec3(.26,.327,.356),gaussian(uv-vec2(-.13,.28),vec2(1.22,.87)));
c+=vec3(.15,.092,.036)*gaussian(uv-vec2(.75,.48),vec2(.56,.7));
c+=vec3(.025,.047,.053)*gaussian(uv-vec2(-.72,.36),vec2(.31,.77));
c+=.0026*(fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.54)-.5);
frag=vec4(c,1.);
}"""
def unit(x):return x/np.linalg.norm(x)
def basis(target,eye):
    back=unit(eye-target);right=unit(np.cross([0,0,1],back));up=np.cross(back,right)
    a=np.eye(4);a[:3,:3]=np.stack([right,up,back],1);a[:3,3]=eye;return a
def pack(m):return np.ascontiguousarray(m.swapaxes(-1,-2),'f').tobytes()
def perspective(fov,aspect):
    f=1./np.tan(np.radians(fov/2));n=.012;fa=30.
    return np.array([[f,0,0,0],[0,f*aspect,0,0],[0,0,(fa+n)/(n-fa),2*fa*n/(n-fa)],[0,0,-1,0]])
class Scene:
    def __init__(self,width=1280,height=720,samples=1):
        self.w=width;self.h=height
        self.ctx=ctx=gl.create_standalone_context(require=430)
        V=np.load(WORK/'draw.npy')
        P=np.load(WORK/'poses.npz');self.M=P['m'];self.C=P['c']
        self.shader=p=ctx.program(vertex_shader=VS,fragment_shader=FS)
        self.sprog=sp=ctx.program(vertex_shader=VS,fragment_shader='#version 430\nvoid main(){}')
        geo=ctx.buffer(V.tobytes())
        self.bones=ctx.buffer(reserve=self.M[0].nbytes);self.bones.bind_to_storage_buffer(0)
        self.va=ctx.vertex_array(p,[(geo,'3f 3f 2f 4f 4f 4f f','p','normal','uv','T','J','W','layer')])
        self.sa=ctx.vertex_array(sp,[(geo,'3f 36x 4f 4f 4x','p','J','W')])
        self.fb=ctx.simple_framebuffer((width,height),components=3,samples=samples if samples>1 else 0)
        self.final=ctx.simple_framebuffer((width,height),components=3) if samples>1 else self.fb
        self.images=[]
        for j,kind in enumerate(['BaseColor','NormalGL','ORM']):
            for i,label in enumerate(['Walnut','Bluing','Chase','Skin']):
                fn=SRC/f'Textures/{label}/AP_{label}_{kind}_4K.png' if i<3 else BODY/('Textures/T_BareSkinV10_'+['Colour','Normal','Masks'][j]+'.png')
                with Image.open(fn) as im:arr=np.asarray(im.convert('RGB'))[::-1].copy()
                tex=ctx.texture((arr.shape[1],arr.shape[0]),3,arr.tobytes())
                tex.build_mipmaps();tex.anisotropy=4;tex.use(j*4+i);self.images.append(tex)
            p[['alb','bump','orm'][j]].value=tuple(range(4*j,4*j+4))
        self.depth=ctx.depth_texture((2048,2048));self.depth.compare_func='<=';self.depth.use(12);p['depth'].value=12
        self.shadow=ctx.framebuffer(depth_attachment=self.depth)
        lp=np.diag([1.8,1.8,-.58,1.])@np.linalg.inv(basis(np.array([0,.29,-.078]),np.array([-.46,-.07,.732])))
        lp[2,3]-=.58
        sp['vp'].write(pack(lp));p['lp'].write(pack(lp))
        bgs=ctx.program(vertex_shader='#version 430\nout vec2 p;void main(){p=vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.;gl_Position=vec4(p,0.,1.);}',fragment_shader=BG)
        self.bg=ctx.vertex_array(bgs,[])
    def draw(self,f,cam=None,fov=94):
        C=self.C[f].astype('d') if cam is None else cam
        ctx=self.ctx;self.bones.write(pack(self.M[f]))
        self.shader['eye'].value=tuple(C[:3,3]);self.shader['vp'].write(pack(perspective(fov,self.w/self.h)@np.linalg.inv(C)))
        self.shadow.use();ctx.enable_only(gl.DEPTH_TEST);self.shadow.clear(depth=1.);self.sa.render()
        self.fb.use();self.fb.clear();ctx.disable(gl.DEPTH_TEST);self.bg.render(vertices=3)
        ctx.enable(gl.DEPTH_TEST);self.va.render()
        if self.final!=self.fb:ctx.copy_framebuffer(self.final,self.fb)
        return np.frombuffer(self.final.read(components=3,alignment=1),dtype=np.uint8).reshape(self.h,self.w,3)[::-1].copy()
def sheet(frames,name='views',cols=4,w=464):
    h=round(w*9/16);sc=Scene(w,h,2)
    out=Image.new('RGB',(cols*w,math.ceil(len(frames)/cols)*(h+24)),(19,27,31));d=ImageDraw.Draw(out)
    for i,f in enumerate(frames):
        x=(i%cols)*w;y=i//cols*(h+24)
        out.paste(Image.fromarray(sc.draw(f)),(x,y));d.text((x+10,y+h+2),str(f),font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',16))
    out.save(STUDY/(name+'.jpg'),quality=93)
if __name__=='__main__':sheet([int(i) for i in sys.argv[1:]])
