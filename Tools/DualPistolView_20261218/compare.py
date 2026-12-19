"""Side-by-side gameplay films. Both original stride tracks, equal clock, no synthetic frames."""
from pathlib import Path
import sys,subprocess,json,os,numpy as np
import imageio_ffmpeg
ff=imageio_ffmpeg.get_ffmpeg_exe()
tool=Path(__file__).resolve().parent
work=tool.parents[1]/'Work'/tool.name
root=Path(os.environ.get("FPS_FIELD_REVIEW","F:/FPSGAMEData/ArtReviews"))/tool.name/'First'
target=work/'Delivery';target.mkdir(parents=True,exist_ok=True)
keys=['V5','R3'];dirs=[root/k/'ue_m1911+ue_m1911' for k in keys]
meta={};series={};clocks=[]
for k,folder in zip(keys,dirs):
    a=np.loadtxt(folder/'paired.csv',delimiter=',')
    s=np.genfromtxt(folder/'samples.csv',delimiter=',',skip_header=1,usecols=(1,2,3,4,5))
    n=len(s)
    if len(a)!=n or not all((folder/f'frame_{i:04d}.png').exists() for i in range(n)):raise ValueError('Incomplete take '+k)
    good=s[:,3]>.98
    times=a[:,1];hz=round(1./np.median(np.diff(times)))
    begin,end=np.flatnonzero(good)[[0,-1]]
    heights=a[:,[9,6]]
    series[k]=heights
    clocks.append(np.c_[a[:,[0,1,2,3,10]],s])
    meta[k]=dict(frames=n,fps=hz,steady=[int(begin),int(end)],peak_speed=float(s[:,2].max()),
                 height_correlation=float(np.corrcoef(heights[good].T)[0,1]),height_ranges_cm=np.ptp(heights[good],axis=0).tolist(),
                 samples=heights.tolist())
if not np.allclose(*clocks,rtol=0,atol=.0001):raise ValueError('Take clocks differ')
(work/'measurements.json').write_text(json.dumps(meta,indent=2))
def run(*cmd):
    subprocess.run([ff,'-nostdin','-hide_banner','-loglevel','error','-y',*map(str,cmd)],cwd=work,check=True)
def at(i,rate):
    cs=round(100*i/rate)
    return f'0:{cs//6000:02d}:{cs//100%60:02d}.{cs%100:02d}'
def sub(speed):
    hz_out=hz*speed
    titles=['旧版双持','现版双持']
    orange='86BCFE';cyan='DACA57';white='F5F2EE';muted='BEAC99';gray='473727'
    lines=['[Script Info]','ScriptType: v4.00+','PlayResX: 2048','PlayResY: 800','ScaledBorderAndShadow: yes','WrapStyle: 2',
           '[V4+ Styles]','Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
           'Style: Main,Microsoft YaHei,36,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1','[Events]','Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    def add(value,z=2,start=0,stop=n):
        lines.append(f'Dialogue: {z},{at(start,hz_out)},{at(stop,hz_out)},Main,,0,0,0,,{value}')
    def label(x,y,t,color,sz,bold=0,align=4,start=0,stop=n):
        sty=r'{\an%d\pos(%d,%d)\fs%d\b%d\1c&H%s&}'%(align,x,y,sz,bold,color)
        add(sty+t,3,start,stop)
    def path(commands,color,z=0,start=0,stop=n):
        add((r'{\an7\pos(0,0)\p1\1c&H%s&}'%color)+commands,z,start,stop)
    def rect(x,y,w,h,color,z=0,start=0,stop=n):
        path(f'm {x} {y} l {x+w} {y} {x+w} {y+h} {x} {y+h} {x} {y}',color,z,start,stop)
    for side,k in enumerate(keys):
        x=1024*side;c=[orange,cyan][side]
        rect(x+30,25,7,40,c)
        label(x+58,44,k,c,43,1)
        label(x+144,44,titles[side],white,38,1)
        label(x+335,45,'M1911  /  '+('原版枪身' if side==0 else '夜鹰枪身'),muted,26)
        label(x+990,44,'1×  原速' if speed==1 else '0.5×  慢放',white,31,1,6)
        label(x+33,706,'枪身高度',muted,26)
        label(x+32,750,'左枪',cyan,25,1)
        label(x+105,750,'右枪',orange,25,1)
        start=x+200;span=784
        for y in (696,730,764):rect(start,y,span,2,gray)
        def xpos(i):return round(start+span*i/(n-1))
        for hand,col in [(1,orange),(0,cyan)]:
            # Camera-relative root height in cm, common baseline for both versions.
            arr=np.clip(np.round(730-9.0*(series[k][:,hand]+8.4)),674,786).astype(int)
            line=[(xpos(i),arr[i]-2) for i in range(n)]+[(xpos(i),arr[i]+2) for i in reversed(range(n))]
            path('m %d %d l '%line[0]+' '.join('%d %d'%pt for pt in line[1:]),col,1)
        for i in range(n):
            rect(xpos(i)-1,672,3,117,white,2,i,i+1)
    rect(1022,0,4,800,gray)
    for a,b,caption in [(0,begin,'起步'),(begin,end+1,'冲刺循环'),(end+1,n,'减速回握')]:
        for x in (803,1827):label(x,44,caption,muted,26,0,6,a,b)
    name='titles'+str(int(speed*10))+'.ass'
    (work/name).write_text('\n'.join(lines),encoding='utf-8-sig')
    return name
for speed,key in [(1,'normal'),(.5,'slow')]:
    name=sub(speed)
    args=[]
    for folder in dirs:args+=['-framerate',str(round(hz*speed)),'-i',folder/'frame_%04d.png']
    filters=f'[0:v][1:v]hstack=shortest=1,pad=2048:800:0:88:color=#101a25,ass={name},fps=30,format=yuv420p'
    run(*args,'-filter_complex',filters,'-c:v','libx264','-threads','5','-preset','fast','-crf','16','-an','-movflags','+faststart',target/(key+'.mp4'))
    run('-i',target/(key+'.mp4'),'-filter_complex','fps=15,scale=1120:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle','-loop','0',target/(key+'.gif'))
(work/'concat.txt').write_text("file 'Delivery/normal.mp4'\nfile 'Delivery/slow.mp4'\n")
run('-f','concat','-safe','0','-i','concat.txt','-c','copy','-movflags','+faststart',target/'M1911_V5_vs_R3.mp4')
print('Completed',n,hz,[(k,round(v['height_correlation'],4)) for k,v in meta.items()])
