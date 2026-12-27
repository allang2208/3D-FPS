"""Silent 60 Hz UE-pose review using the exact runtime strand vertices.
No interpolated video, motion blur, or screen-space distortion."""
from pathlib import Path
import sys,os,struct,math
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'FlightReview'))
sys.path.insert(0,str(Path(os.environ['MOTH_REVIEW_WORK']).parent/'CrimsonAntlerMothPreviewR4/lib'))
import stage as st
from stage import gl,ctx,np,cv2,work,ue,pack,W,H
from motion import blend,out
from encode import label,red,low,ink,bar,write,end,gif,sp,exe
from shots import moves,camera_params,travel
out.mkdir(exist_ok=True,parents=True)
program=ctx.program(vertex_shader="""#version 330
uniform mat4 vp;
in vec3 pos;
in vec4 ink;
in vec2 coords;
out vec4 color;
out vec2 uv;
void main(){
  gl_Position=vp*vec4(pos.x,-pos.y,pos.z+31.9,1.);
  color=ink;
  uv=coords;
}""",fragment_shader="""#version 330
in vec2 uv;
in vec4 color;
out vec4 f;
void main(){
  float d=max(0.,1.-dot(uv,uv));
  float w=color.a*d*d*(.38+.62*d*d)*smoothstep(12.,55.,1./gl_FragCoord.w);
  f=vec4(pow(color.rgb,vec3(.78))*min(1.,1.32*w),1.);
}""")
buf=ctx.buffer(reserve=4*9*4*4096,dynamic=True)
inds=(np.arange(4096)[:,None]*4+np.array([[0,1,2,0,2,3]])).astype('u4')
ibo=ctx.buffer(inds.tobytes())
strands=ctx.vertex_array(program,[(buf,'3f 2f 4f','pos','coords','ink')],ibo)
def filaments(blob):
    if not blob:return
    assert len(blob)<=buf.size
    buf.write(blob)
    ctx.enable(gl.BLEND)
    ctx.blend_func=gl.ONE,gl.ONE
    st.frame.depth_mask=False
    program['vp'].write(pack(st.vp))
    strands.render(vertices=len(blob)//(36*4)*6)
    st.frame.depth_mask=True
    ctx.disable(gl.BLEND)
def load(key,wide):
    result=[]
    with open(work/(key+str(wide)+'.bin'),'rb') as stream:
        while raw:=stream.read(4):
            result.append(stream.read(4*struct.unpack('<I',raw)[0]))
    return result
def display(key,clip,f,wide,blobs):
    span=len(ue[clip])-1
    t=f/60.
    params=camera_params(key,t,wide)
    st.camera(*params)
    st.floorprog['worldShift'].value=travel(key,t)
    st.floorprog['arena'].value=float(wide and key in ('gust','song'))
    idle=ue['Idle']
    if f<0:pose=idle[(30+f)%96]
    elif f<=span:
        pose=ue[clip][f]
        if f<9:pose=blend(idle[29],pose,f/8.4)
    else:
        pose=blend(ue[clip][-1],idle[(f-span)%96],(f-span)/8.4)
    blob=blobs[f] if 0<=f<len(blobs) else b''
    im=st.render(pose,lambda:filaments(blob))
    return im
def saveplates(effects):
    sets=[[14,27,30,39],[12,23,38,47],[20,30,37,47],[26,35,42,68],[25,73,86,98]]
    allframes=[]
    for (key,clip,_,num,_),seq in zip(moves,sets):
        panels=[]
        for i,f in enumerate(seq):
            wide=int(i>=2 and key in ('gust','song'))
            frames=load(key,wide) if effects else []
            a=display(key,clip,f,wide,frames)
            panels.append(cv2.resize(a,(380,228),interpolation=cv2.INTER_AREA))
        allframes.append(np.hstack(panels))
    cv2.imwrite(str(work/('effects.jpg' if effects else 'poses.jpg')),np.vstack(allframes),[cv2.IMWRITE_JPEG_QUALITY,95])
    print('rendered on',ctx.info['GL_RENDERER'],flush=True)
titles={'ram':'赤角重撞','sweep':'翼爪横扫','dive':'折翼俯冲','gust':'绯尘翼风','song':'琥珀催眠礼赞'}
cues={'ram':['蓄力','顶撞','回弹'],'sweep':['拧身','左翼','右翼','收势'],'dive':['振翅拔高','收翼下扑','交叉爪击','展翼制动'],'gust':['合翼蓄风','第一道风压','第二道风压','眠雾滞留'],'song':['展翼','弱点暴露','声波扩散','恢复悬停']}
times={'ram':[23,33],'sweep':[18,39,58],'dive':[22,34,43],'gust':[30,55,77],'song':[16,86,118]}
hits={'ram':[27],'sweep':[23,47],'dive':[35],'gust':[33,58],'song':[86]}
def produce(item):
    key,clip,action,count,event=item
    # Each spell has a close view of its cast and a second survey of the whole arena.
    for wide in (0,1):
        stem=key+('-wide' if wide else '')
        blobs=load(key,wide)
        assert len(blobs)==count+1
        last=(92 if key=='gust' and not wide else count)+17
        first=-16
        rate=60 if not wide or key in ('gust','song') else 30
        p=write(stem,1280,768,rate)
        for i in range(first,last):
            im=display(key,clip,i,wide,blobs)
            im=cv2.resize(im,(1280,768),interpolation=cv2.INTER_AREA)
            im[32:61,32:37]=red[::-1]
            label(im,48,45,titles[key],29)
            label(im,1249,45,'全景' if wide and rate==60 else ('0.5x' if wide else '1.0x'),22,low,rate!=60 or wide==0,'r')
            tag=cues[key][sum(i>=x for x in times[key])]
            label(im,28,707,tag,21,ink)
            label(im,1250,707,'R6   /   '+'%05.2f s'%max(0,i/60),21,low,True,'r')
            bar(im,(i-first+1)/(last-first),[(k-first)/(last-first) for k in hits[key]],29)
            p.stdin.write(im.tobytes())
        end(p)
        print('movie',stem,flush=True)
        if not wide or key=='gust':gif(stem)
def combine():
    for base in ('gust','song'):
        source=work/(base+'-pair.txt')
        source.write_text(''.join("file '"+(out/(base+suffix+'.mp4')).as_posix()+"'\n" for suffix in ('','-wide')))
        filt='fps=24,scale=680:-1:flags=lanczos,split[s][p];[p]palettegen=max_colors=256:stats_mode=diff:reserve_transparent=0[pal];[s][pal]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle'
        sp.run([exe,'-loglevel','error','-y','-f','concat','-safe','0','-i',str(source),'-filter_complex_threads','2','-filter_complex',filt,'-loop','0',str(out/(base+'-pair.gif'))],check=True)
    paths=[key+suffix for key,*_ in moves for suffix in ('','-wide')]
    lst=work/'join.txt'
    # Normalize the slow-motion inspection inserts to the common 60 Hz timebase.
    for key in ['ram','sweep','dive']:
        sp.run([exe,'-loglevel','error','-y','-i',str(out/(key+'-wide.mp4')),'-vf','fps=60','-c:v','libx264','-preset','fast','-threads','3','-crf','15',str(work/(key+'-wide.mp4'))],check=True)
    lst.write_text(''.join("file '"+str((work if p in ('ram-wide','sweep-wide','dive-wide') else out)/(p+'.mp4')).replace(chr(92),'/')+"'\n" for p in paths))
    sp.run([exe,'-loglevel','error','-y','-f','concat','-safe','0','-i',str(lst),'-c','copy','-movflags','+faststart',str(out/'CrimsonAntlerMoth-R6.mp4')],check=True)
if __name__=='__main__':
    mode=sys.argv[1]
    if mode in ['poses','effects']:saveplates(mode=='effects')
    else:
        for entry in moves:
            if mode=='all' or mode==entry[0]:produce(entry)
        if mode in ('all','combine'):combine()
