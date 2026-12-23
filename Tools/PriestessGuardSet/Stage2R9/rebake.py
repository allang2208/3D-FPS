"""Reproject the registered R7/R8 Cycles normal bakes into the new LOD0 tangents.
Use the project's GarmentLab DrownedNunR4 frame transfer with a second padding pass."""
from paths_pg import *
import moderngl as gl
from PIL import Image
ctx=gl.create_standalone_context(require=330)
folder=OUT/'Maps'
folder.mkdir(exist_ok=True)
stage="""#version 330
in vec2 st;in vec3 normal;in vec3 tangent;in float hand;
out vec3 n;out vec3 t;out float w;
void main(){n=normal;t=tangent;w=hand;gl_Position=vec4(st*2.-1.,0,1);}
"""
common="""#version 330
in vec3 n;in vec3 t;in float w;
uniform sampler2D field;
out vec4 result;
mat3 basis(){
 vec3 N=normalize(n);
 vec3 T=normalize(t-N*dot(t,N));
 return mat3(T,cross(N,T)*sign(w),N);
}
"""
high=ctx.program(vertex_shader=stage,fragment_shader=common+"""
void main(){
 vec3 old=texelFetch(field,ivec2(gl_FragCoord.xy),0).xyz*2.-1.;
 result=vec4(normalize(basis()*old),1.);
}""")
low=ctx.program(vertex_shader=stage,fragment_shader=common+"""
void main(){
 vec4 sampleN=texelFetch(field,ivec2(gl_FragCoord.xy),0);
 if(sampleN.a<.5)discard;
 vec3 local=transpose(basis())*sampleN.xyz;
 local.z=max(local.z,.23);
 result=vec4(.5+.5*normalize(local),1.);
}""")
dilate=ctx.program(vertex_shader="""#version 330
void main(){vec2 c=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(c*2.-1.,0.,1.);}""",fragment_shader="""#version 330
uniform sampler2D field;
out vec4 result;
void main(){
 ivec2 a=ivec2(gl_FragCoord.xy);
 vec4 n=texelFetch(field,a,0);
 if(n.a<.5){
   vec3 sum=vec3(0.);
   for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){
     vec4 b=texelFetch(field,clamp(a+ivec2(i,j),ivec2(0),textureSize(field,0)-1),0);
     sum+=b.a*(2.*b.xyz-1.);
   }
   if(dot(sum,sum)>1.e-6)n=vec4(.5+.5*normalize(sum),1.);
 }
 result=n;
}""")
for program in (high,low,dilate):program['field'].value=0
quad=ctx.vertex_array(dilate,[])
def draw(dest,source,prog,phase):
    dest.use();dest.clear(0.,0.,0.,0.)
    source.use(0)
    data=np.load(WORK/(phase+'_'+name+'.npy'))
    buf=ctx.buffer(data.astype('f').tobytes())
    va=ctx.vertex_array(prog,[(buf,'2f 3f 3f 1f','st','normal','tangent','hand')])
    va.render(gl.TRIANGLES)
    va.release();buf.release()

records={}
for name in ('Plate','HelmPlate','Mail','HelmMail'):
    src=(PREV if name.startswith('Helm') else BODY)/'Maps'/(name+'_NormalGL.png')
    im=Image.open(src).convert('RGB')
    initial=ctx.texture(im.size,3,im.tobytes('raw','RGB',0,-1))
    field=ctx.texture(im.size,4,dtype='f2')
    t1=ctx.texture(im.size,4);t2=ctx.texture(im.size,4)
    srcfb=ctx.framebuffer([field]); f1=ctx.framebuffer([t1]); f2=ctx.framebuffer([t2])
    ctx.viewport=(0,0,*im.size)
    draw(srcfb,initial,high,'src')
    draw(f1,field,low,'dest')
    for it in range(9):
        f2.use();t1.use(0);quad.render(vertices=3)
        f1,f2=f2,f1;t1,t2=t2,t1
    img=np.frombuffer(t1.read(),np.uint8).reshape(im.height,im.width,4)[::-1]
    y=np.asarray(im).copy()
    mask=img[:,:,3]!=0
    y[mask]=img[mask,:3]
    Image.fromarray(y).save(folder/(name+'_NormalGL.png'),compress_level=3)
    y[:,:,1]=255-y[:,:,1]
    Image.fromarray(y).save(folder/(name+'_NormalDX.png'),compress_level=3)
    records[name]=dict(source=str(src),pixels=list(im.size),bleed=9)
    for x in (srcfb,f1,f2,initial,field,t1,t2):x.release()
    print('Transferred',name,im.size,flush=True)
store(RECEIPTS/'maps.json',records)
