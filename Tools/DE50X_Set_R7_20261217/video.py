from pathlib import Path
from fractions import Fraction
import json,os,av,cv2
import numpy as np
from PIL import Image
here=Path(__file__).resolve().parent;work=here.parents[1]/'Work'/here.name
dest=work/'Review'
clips=json.loads((work/'Project/Timeline.json').read_text())
def merge(order,path,suffix):
    frames=0;rows=[]
    with av.open(str(path),'w',options={'movflags':'+faststart'}) as mov:
        for i,c in enumerate(order):
            count=0
            with av.open(str(dest/(c['key']+'_'+suffix+'.mp4'))) as inp:
                src=inp.streams.video[0]
                if not i:
                    track=mov.add_stream_from_template(src);track.time_base=Fraction(1,12000)
                if src.average_rate!=60:raise ValueError('fps')
                for y in inp.demux(src):
                    if y.pts is None:continue
                    if y.pts!=y.dts:raise ValueError('order')
                    y.stream=track;y.dts=y.pts=frames;y.time_base=Fraction(1,60);y.duration=1
                    mov.mux(y);frames+=1;count+=1
                expected=c['samples'] if suffix.endswith('Slow') else (c['samples']-1)//3+1
                if count!=expected:raise ValueError((suffix,count,expected))
                rows.append([c['key'],count])
    with av.open(str(path)) as f:
        assert f.streams.video[0].frames==frames and f.streams.video[0].average_rate==60
    print(path.name,frames,rows,flush=True)
def read(name,expected,clean=False):
    pics=[]
    with av.open(str(dest/name)) as src:
        s=src.streams.video[0];s.thread_type='FRAME';s.thread_count=4
        for j,f in enumerate(src.decode(video=0)):
            if abs(float(f.time)-j/60.)>.0001:raise ValueError('timecode')
            if not (j%expected):
                tile=f.reformat(width=640 if not clean else 320,height=234 if not clean else 180,format='rgb24').to_ndarray()
                pics.append(tile[28:205] if not clean else tile[2:179])
        assert s.frames==j+1
    return np.stack(pics)
def verify(c):
    n=c['key'];summary={}
    for mode in ('Wide','NativeFOV'):
        x=read(n+'_'+mode+'_1x.mp4',1);y=read(n+'_'+mode+'_Slow.mp4',3)
        d=np.abs(x.astype('f')-y).mean((1,2,3))
        if len(x)!=(c['samples']-1)//3+1 or d.max()>3:raise ValueError((n,mode,'failed'))
        summary[mode]=[len(x),float(np.median(d)),float(d.max())]
        if mode=='Wide':
            z=read(n+'_Clean.mp4',1,True)
            q=np.abs(x[:,:,320:].astype('f')-z).mean((1,2,3))
            summary['clean']=[len(z),float(np.median(q)),float(q.max())]
            count=12;page=Image.new('RGB',(1280,6*177))
            for j,k in enumerate(np.linspace(0,len(x)-1,num=count,endpoint=True).astype(int)):
                page.paste(Image.fromarray(x[k]),(640*(j%2),177*(j//2)))
            page.save(work/(n+'_final.jpg'),quality=95)
    print('Decoded',n,summary,flush=True)
    return summary
if __name__=='__main__':
    for suffix in ('Wide_1x','Wide_Slow','NativeFOV_1x','NativeFOV_Slow','Clean'):
        merge(clips[:3],dest/('New_'+suffix+'.mp4'),suffix)
        if suffix in ('Wide_1x','Wide_Slow','Clean'):merge(clips,dest/('Set_'+suffix+'.mp4'),suffix)
    data={}
    for row in [clips[0],clips[2],clips[3],clips[1]]:
        data[row['key']]=verify(row)
    (work/'Project/Media.json').write_text(json.dumps(data,indent=2))
