"""Headless GPU skinning of the real R15 and R14 meshes. No UE session, camera tricks or screen cuts."""
import os,sys,json,subprocess
from pathlib import Path
from PIL import Image
import numpy as np
import moderngl as gl
here=Path(__file__).resolve().parent
src=Path(os.environ['TIDE_SRC'])
root=Path(os.environ['TIDE_REVIEW'])
day=Path(os.environ['AF_DAY'])
six=Path(os.environ['AF_SIX'])
clothes=Path(os.environ['DN_WORK'])
ff=os.environ['TIDE_FFMPEG']
def unit(q):return q/np.linalg.norm(q)
def direction(yaw,elevation):
    x,z=np.deg2rad([yaw,elevation])
    return unit(np.array([np.sin(x)*np.cos(z),np.cos(x)*np.cos(z),np.sin(z)]))
def matrix(view,target,w,h):
    right=unit(np.cross(view,[0.,0.,1.]))
    top=unit(np.cross(right,view))
    R=np.stack([right*2./w,top*2./h,-view/240.])
    return np.vstack([np.c_[R,-R@target],[0,0,0,1]]),right,top
def matwrite(m,v):m.write(v.T.astype('f').tobytes())
def file(s):return (here/s).read_text()
ctx=gl.create_standalone_context(require=330)
print(ctx.info['GL_RENDERER'],flush=True)
main=ctx.program(vertex_shader=file('skin.vert'),fragment_shader=file('studio.frag'))
depth=ctx.program(vertex_shader=file('skin.vert'),fragment_shader='#version 330\nvoid main(){}')
ground=ctx.program(vertex_shader='''#version 330
out vec2 screenUV;
void main(){vec2 corner=vec2((gl_VertexID<<1)&2,gl_VertexID&2);screenUV=corner*2.-1.;gl_Position=vec4(screenUV,.9999,1.);}''',fragment_shader=file('ground.frag'))
quad=ctx.vertex_array(ground,[])
shadow=ctx.depth_texture((2048,2048));shadow.compare_func='<=';shadow.repeat_x=shadow.repeat_y=False
caster=ctx.framebuffer(depth_attachment=shadow)
sun=direction(-41.,46.)
lightVP,_,_=matrix(sun,[0,2.,78.],312.,326.)
matwrite(depth['vp'],lightVP);matwrite(main['lightvp'],lightVP);matwrite(ground['lightvp'],lightVP)
for prog in (depth,main):prog['rig']=0
for prog in (ground,main):prog['shadow']=1
for name,slot in [('colour',2),('bumps',3),('orm',4)]:main[name]=slot
main['key']=tuple(sun)
def texture(path):
    with Image.open(path) as img:
        q=ctx.texture(img.size,3,img.convert('RGB').tobytes(),alignment=1)
    q.build_mipmaps();q.anisotropy=4
    q.repeat_x=q.repeat_y=False
    return q
materials={}
for j,folder,name in [(0,six,'Cloth'),(1,six,'Findings'),(2,six,'Trims'),(4,day,'Hood')]:
    materials[j]=[texture(folder/'Game'/(name+'_'+k+'.png')) for k in ['BaseColor','NormalDX','ORM']]
materials[3]=materials[1]
materials[6]=[texture(day/'Source/Sea.png'),*materials[4][1:]]
meshes=[]
def read(path,offset):
    data=json.loads(path.read_bytes())
    p=np.array(data['positions'],dtype='f');n=np.array(data['normals'],dtype='f')
    uv=np.array(data['uv'],dtype='f')
    mask=np.asarray(data.get('motion',np.zeros(len(p))),dtype='f')/255.
    v=np.zeros((len(p),8,2),'f')
    for k,row in enumerate(data['weights']):v[k,:len(row)]=row
    buf=ctx.buffer(np.column_stack([p,n,uv,v[:,:,0],v[:,:,1],mask]).astype('f').tobytes())
    tri=np.array(data['triangles'],dtype='i')
    slots=np.array(data['slots'])+offset
    for j in sorted(np.unique(slots)):
        ix=ctx.buffer(tri[slots==j].tobytes())
        args=[(buf,'3f 3f 2f 4f 4f 4f 4f 1f','restPos','restNorm','texcoord','ids1','ids2','weight1','weight2','amount')]
        va=[ctx.vertex_array(p,args,index_buffer=ix,skip_errors=True)for p in (main,depth)]
        meshes.append((j,*va))
    return data['bones']
bones=read(clothes/'Game/Traveler.json',0)
if read(day/'Game/Hood.json',4)!=bones:raise RuntimeError('Head rig mismatch')
rig=ctx.texture((3,len(bones)+1),4,dtype='f4')
for prog in (main,depth):prog['carrier']=len(bones)
def lens(yaw,elev,H,ratio,focus):
    cam=direction(yaw,elev)
    VP,right,top=matrix(cam,focus,H*ratio,H)
    matwrite(main['vp'],VP)
    main['camera']=tuple(cam);ground['camera']=tuple(cam)
    ground['horizontal']=tuple(right);ground['vertical']=tuple(top)
    ground['extent']=(H*.5*ratio,H*.5);ground['center']=tuple(focus)
def render(q,load,points):
    rig.write(np.concatenate([q,load[None]]).astype('f').tobytes());rig.use(0)
    caster.use();caster.clear(depth=1.);ctx.enable_only(gl.DEPTH_TEST)
    for k,vao,s in meshes:
        if k!=8 and k!=6:s.render()
    screen.use();screen.clear(0.,0.,0.,1.,depth=1.)
    shadow.use(1)
    for part,key in [('l','toeA'),('r','toeB')]:
        foot=points[bones.index('foot_'+part)]
        ball=points[bones.index('ball_'+part)]
        ground[key]=tuple(np.r_[.35*foot[:2]+.65*ball[:2],ball[2]])
    quad.render(vertices=3)
    for k,vao,s in meshes:
        for u,image in enumerate(materials.get(k,materials[4])):image.use(2+u)
        main['material']=int(k)
        if k==8:
            ctx.enable(gl.BLEND);ctx.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
        vao.render()
    ctx.copy_framebuffer(resolve,screen)
    return resolve.read(components=3,alignment=1)
def sequence(no):
    d=np.load(src/'Candidates'/('Tide_v%02d.npz'%no))
    return d['matrices'],d['carry'],d['positions']
def frames(no,seq):
    T,b,P=sequence(no)
    for f in seq:yield render(T[f],b[f],P[f])
def save(p,rgb):
    Image.frombytes('RGB',(W,H),rgb,'raw','RGB',0,-1).save(p,compress_level=2)
def shoot(no,tag,seq):
    out=root/(f'Tide_v{no:02d}'+tag+'.mp4')
    with subprocess.Popen([ff,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','60','-i','-',
                           '-vf','vflip','-an','-vcodec','libx264','-pix_fmt','yuv420p','-threads','4','-preset','veryfast','-crf','15','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)as proc:
        for f,rgb in zip(seq,frames(no,seq)):
            proc.stdin.write(rgb)
            if f in [0,17,26,42,56,67,74,80,90,96,114,143] and not tag:save(root/f'v{no:02d}_{f:03d}.png',rgb)
        proc.stdin.close()
        if proc.wait():raise RuntimeError('AVC encoding')
    print(out.name,flush=True)
if __name__=='__main__':
    run=sys.argv[1]
    W,H=(432,600)if run=='key' else (720,1000)
    screen=ctx.framebuffer([ctx.renderbuffer((W,H),4,samples=4)],ctx.depth_renderbuffer((W,H),samples=4))
    resolve=ctx.simple_framebuffer((W,H),components=4)
    lens(-5.,5.,221.,W/H,[-5.,2.,96.])
    which=[int(i) for i in sys.argv[2:]] or [1,2,3,4]
    if run=='key':
        keys=[0,42,74,92,114,143]
        for no in which:
            for f,rgb in zip(keys,frames(no,keys)):save(root/f'key{no}_{f}.png',rgb)
    elif run=='hero':
        for no in which:shoot(no,'',range(144))
    elif run=='side':
        lens(65.,5.,226.,W/H,[0.,16.,97.])
        for no in which:shoot(no,'_side',range(144))
