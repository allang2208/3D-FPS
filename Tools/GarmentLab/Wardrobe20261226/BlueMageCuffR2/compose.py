"""Assemble synchronized UE readbacks into paired, silent review videos. No retiming within a pair."""
import argparse
import csv
from pathlib import Path
from functools import lru_cache
import shutil
import subprocess
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFont
import imageio_ffmpeg
work=Path(__file__).resolve().parents[4]/'Work/BlueMageCuffR2'
import json

fonts=Path("C:/Windows/Fonts")
@lru_cache(None)
def font(sz,bold=False):
    return ImageFont.truetype(str(fonts/('msyhbd.ttc' if bold else 'msyh.ttc')),sz)
ff=imageio_ffmpeg.get_ffmpeg_exe()

def band(w,h,entries):
    card=Image.new("RGB",(w,h),"#101620")
    canvas=ImageDraw.Draw(card)
    for x,y,s,size,col,align,strong in entries:
        canvas.text((x,y),s,font=font(size,strong),anchor=align,fill=col)
    return cv2.cvtColor(np.asarray(card),cv2.COLOR_RGB2BGR)

def encode(size,out,fps=30):
    return subprocess.Popen([ff,"-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{size[0]}x{size[1]}",
          "-r",str(fps),"-i","pipe:0","-an","-c:v","libx264","-threads","5","-preset","fast","-crf","15","-pix_fmt","yuv420p",
          "-movflags","+faststart",str(out)],stdin=subprocess.PIPE)

def close(p):
    p.stdin.close()
    if p.wait():raise RuntimeError("AVC export failed")

def frame(src,k,ver,f):
    return cv2.cvtColor(np.fromfile(src/f'{k}_{ver}_{f:04}.bgra',dtype=np.uint8).reshape(1080,1920,4),cv2.COLOR_BGRA2BGR)

def pair(src,k,f,w):
    a=[frame(src,k,i,f) for i in (0,1)]
    if w!=1920:a=[cv2.resize(im,(w,9*w//16),interpolation=cv2.INTER_AREA) for im in a]
    return np.hstack([a[0],np.full((len(a[0]),4,3),[45,35,29],np.uint8),a[1]])

def header(w,action):
    text={'reload':"M4A1 换弹  ·  左腕",'swing':"符文剑挥砍  ·  右腕",'cross':"挥砍反侧  ·  右腕"}[action]
    h=(w//16)//2*2
    return band(w*2+4,h,[
       (w*.029,h//2,"R1",max(18,round(w*.025)),'#f6f6f4','lm',True),
       (w*1.03+4,h//2,"R2",max(18,round(w*.025)),'#90d9ff','lm',True),
       (w*1.97,h//2,"蓝法袍    /    "+text,max(15,round(w*.020)),'#c0cad8','rm',False)])

def bar(w,action,f,last,rate):
    h=round(w*.049/2)*2
    barimg=band(w*2+4,h,[
       (w*.029,h//2,"反侧近景" if action=='cross' else "袖口近景",round(w*.0185),'#ccdae9','lm',True),
       (w*1.97,h//2, f'{f/60:.2f} s     /     {rate}',round(w*.018),'#d9e2ef','rm',False)])
    if last:
        x0,x1=int(.18*w),int(1.66*w)
        y=h//2
        barimg[y-2:y+2,x0:x1]=[76,58,44]
        barimg[y-2:y+2,x0:int(x0+(x1-x0)*f/last)]=[235,190,117]
    return barimg

def presentation(src,out,action,still,summary_movie,other=None):
    name='swing' if action=='cross' else action
    frames=sorted(int(p.stem.split('_')[-1])for p in src.glob('view_0_*.bgra'))
    if not frames:raise ValueError(src)
    n=frames[-1]
    with (src/'pose.csv').open(encoding='utf8') as f:
        poses=list(csv.DictReader(f))
    if any(int(p['cpd'])!=36 for p in poses):raise RuntimeError("Missing sleeve stream")
    assert len(poses)==n+1 and set(frames)==set(range(0,n+1,2))|{n}
    w=1152
    top=header(w,action)
    dest=None
    for speed,repeat in (('原速',1),('慢放  0.33×',3)):
        for i,f in enumerate(frames):
            # Both closeups cut together when the far arm crosses the lens.
            # Do not change the wide camera or the source animation time.
            swap=other is not None and 58<=f<=80
            near=other if swap else src
            angle='cross' if swap else action
            image=np.vstack([top,pair(src,'view',f,w),bar(w,angle,f,n,speed),pair(near,'detail',f,w)])
            if dest is None:dest=encode((image.shape[1],image.shape[0]),out/f'{name}.mp4')
            packet=image.tobytes()
            for _ in range(repeat+(8 if i in (0,len(frames)-1) else 0)):
                dest.stdin.write(packet)
            if repeat==1 and summary_movie:
                for _ in range(2+(6 if i in (0,len(frames)-1) else 0)):
                    summary_movie.stdin.write(np.vstack([header(512,angle),pair(near,'detail',f,512)]).tobytes())
    close(dest)
    for f in still:
        if f not in frames:raise ValueError(f)
        canvas=np.vstack([header(1920,action),pair(src,'view',f,1920),bar(1920,action,f,0,'同步帧'),pair(src,'detail',f,1920)])
        cv2.imwrite(str(out/f'{action}-{f:03}-full.png'),canvas)
        cv2.imwrite(str(out/f'{action}-{f:03}-detail.png'),np.vstack([header(1024,action),pair(src,'detail',f,1024),bar(1024,action,f,0,'同步帧')]))
    shutil.copyfile(src/'pose.csv',out/f'{action}-pose.csv')

def proof(src,action,f,w,label):
    caption=band(2*w+4,48,[(w*.03,24,f'{f/60:.2f} s     /     '+label,19,'#d6e2ed','lm',False)])
    return np.vstack([header(w,action),pair(src,'detail',f,w),caption])

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('dest',type=Path)
    ap.add_argument('take')
    ap.add_argument('--reload',nargs='+',type=int,default=[0,18,46,58])
    ap.add_argument('--swing',nargs='+',type=int,default=[14,54,82])
    ap.add_argument('--cross',nargs='+',type=int,default=[26,68,78])
    args=ap.parse_args()
    base=work/args.take
    out=args.dest
    rev=out/'reverse'
    rev.mkdir(parents=True,exist_ok=True)
    preview=encode((1028,320),out/'detail.mp4',30)
    presentation(base/'reload',out,'reload',args.reload,preview)
    presentation(base/'swing',out,'swing',args.swing,preview,base/'reverse'/'swing')
    close(preview)
    (out/'straight').mkdir(exist_ok=True)
    presentation(base/'swing',out/'straight','swing',[],None)
    presentation(base/'reverse'/'swing',rev,'cross',args.cross,None)
    subprocess.run([ff,'-v','error','-y','-i',str(out/'detail.mp4'),'-filter_complex',
        'fps=15,scale=880:-2:flags=lanczos,split[x][y];[x]palettegen=stats_mode=full[p];[y][p]paletteuse=dither=bayer:bayer_scale=3',
        '-loop','0',str(out/'detail.gif')],check=True)
    cv2.imwrite(str(out/'wrist.png'),proof(base/'reload','reload',18,1024,'换弹时的内袖与手腕'))
    cv2.imwrite(str(out/'folds.png'),np.vstack([
        proof(base/'reload','reload',args.reload[-1],800,'换弹时的袖口受力'),
        proof(base/'swing','swing',args.swing[-1],800,'收剑时的褶皱和卷边')]))
    shutil.copyfile(base/'capture.json',out/'capture.json')
    shutil.copyfile(Path(__file__).with_name('compare.html'),out/'compare.html')
    print('DELIVERED',out)
