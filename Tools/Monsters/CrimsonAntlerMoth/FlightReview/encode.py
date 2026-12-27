"""Silent motion review. No in-between synthesis, camera tracking, or motion blur."""
from pathlib import Path
import imageio_ffmpeg as ff
import json,os,cv2
import numpy as np
import subprocess as sp
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
from motion import work,out,batch,r5
version='R5' if r5 else 'R4'
cv2.setNumThreads(2)
out.mkdir(parents=True,exist_ok=True)
exe=ff.get_ffmpeg_exe()
ink=(237,239,244)
red=(255,132,107)
low=(168,184,197)
@lru_cache(maxsize=40)
def font(sz,latin=False):
    return ImageFont.truetype('C:/Windows/Fonts/'+('bahnschrift.ttf' if latin else 'msyhbd.ttc'),sz)
@lru_cache(maxsize=100)
def letters(text,sz,color,latin=False):
    f=font(sz,latin)
    im=Image.new('RGBA',(round(f.getlength(text))+12,sz*2))
    d=ImageDraw.Draw(im)
    d.text((5,sz),text,font=f,anchor='lm',fill=color,stroke_width=1,stroke_fill=(10,16,25,90))
    return np.array(im)[:,:,[2,1,0,3]]
def label(im,x,y,text,size,c=ink,ascii=False,align='l'):
    pic=letters(text,size,c,ascii)
    if align=='r':x-=pic.shape[1]
    if align=='c':x-=pic.shape[1]//2
    v=im[y-size:y+size,x:x+pic.shape[1]]
    alpha=pic[:,:,3:4].astype(np.float32)/255.
    v[:]=(v*(1-alpha)+pic[:,:,:3]*alpha+.5).astype('u1')
def write(name,width,height,fps):
    return sp.Popen([exe,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','bgr24',
             '-video_size',f'{width}x{height}','-framerate',str(fps),'-i','pipe:0','-an',
             '-filter_threads','2','-vf','scale=iw:ih:out_color_matrix=bt709,format=yuv420p',
             '-c:v','libx264','-preset','fast','-threads','4','-crf','15','-g',str(fps),
             '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',
             str(out/(name+'.mp4'))],stdin=sp.PIPE)
def end(p):
    p.stdin.close()
    if p.wait():raise RuntimeError('encoder failed')
def frame(k,i):
    return cv2.imread(str(work/k/f'{i:04d}.jpg'))
def tags(k):return json.loads((work/k/'frames.json').read_text())
def bar(im,step,start,where=28):
    h,w=im.shape[:2]
    x=32;y=h-where
    im[y:y+2,x:-x]=(im[y:y+2,x:-x]*.55+np.array([108,100,96])).astype('u1')
    im[y-1:y+3,x:x+int((w-2*x)*step)]=red[::-1]
    for p in start:
        u=x+int((w-2*x)*p)
        im[y-3:y+5,u-1:u+1]=ink[::-1]
def part(k,tag,index):
    if tag=='Idle':return '悬停' if index<30 else '恢复悬停'
    if tag=='Knockdown':return '击倒'
    if tag=='KnockdownRecover':return '起身复飞'
    if tag=='DownedLoop':return '倒地挣扎'
    if tag=='Death':return '倒地后死亡' if k=='finish' else '死亡'
def single(k):
    a=tags(k)
    cut=[i/len(a) for i in range(1,len(a)) if a[i][0]!=a[i-1][0]]
    detail=k in ('hold','lift')
    w=1600 if detail else 1280
    p=write(k,w,960,30 if detail else 60)
    for i,(tag,_) in enumerate(a):
        im=frame(k,i)
        im[35:64,34:40]=red[::-1]
        if k=='lift':
            cue='蓄力' if i<18 else '第一次扑翼' if i<35 else '第二次扑翼' if i<57 else '起飞回稳'
        else:cue='倒地挣扎 · 近景' if k=='hold' else part(k,tag,i)
        label(im,51,48,cue,30)
        label(im,w-29,48,version+('     0.5x' if detail else '     1.0x'),25,low,True,'r')
        bar(im,(i+1)/len(a),cut)
        p.stdin.write(im.tobytes())
    end(p)
    print('encoded',k,len(a),flush=True)
def comparison():
    p=write('compare',1920,816,30)
    for k in ('fall','death'):
        a=tags(k)
        cut=[i/len(a) for i in range(1,len(a)) if a[i][0]!=a[i-1][0]]
        for i,(tag,_,) in enumerate(a):
            im=np.empty((816,1920,3),dtype='u1'); im[:]=(23,17,12)
            for j,n in enumerate(['prev-'+k,k]):
                x=960*j
                im[72:792,x:x+960]=cv2.resize(frame(n,i),(960,720),interpolation=cv2.INTER_AREA)
            im[73:792,959:961]=(52,43,32)
            label(im,28,38,'调整前    '+('R4' if r5 else 'V3'),30,low)
            label(im,988,38,'当前    '+version,30,red)
            label(im,1891,38,'0.5x',27,ink,True,'r')
            label(im,926,38,part(k,tag,i),29,ink,False,'r')
            bar(im,(i+1)/len(a),cut,15)
            p.stdin.write(im.tobytes())
    end(p);print('comparison',flush=True)
def gif(name):
    width=680 if name!='hold' else 780
    flt=f'fps=24,scale={width}:-1:flags=lanczos,split[s][p];[p]palettegen=max_colors=256:stats_mode=diff:reserve_transparent=0[pal];[s][pal]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle'
    sp.run([exe,'-hide_banner','-loglevel','error','-y','-threads','2','-i',str(out/(name+'.mp4')),'-filter_complex_threads','2','-filter_complex',flt,'-loop','0',str(out/(name+'.gif'))],check=True)
    print('gif',name,flush=True)
if __name__=='__main__':
    for k in ('fall','death','hold','finish'):single(k)
    if r5:single('lift')
    comparison()
    for k in ['fall','death','hold']:gif(k)
