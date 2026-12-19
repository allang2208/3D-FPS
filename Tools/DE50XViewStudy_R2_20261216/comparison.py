"""Cut sheets assembled from the original Cycles renders at equal framing."""
from encode import out, dest, ff, wait
from pathlib import Path
a=out.parent/'DE50XViewStudy_20261216'/'Frames'
b=out/'Frames'
def paired(images,name,foot):
    inp=[];layers=[];stripe=[]
    height=72
    for i,(p0,p1) in enumerate(images):
        w,h=(960,584) if foot else (960,540)
        for j,p in enumerate((p0,p1)):
            inp.extend(['-i',p])
            f='scale=960:584:force_original_aspect_ratio=increase:flags=lanczos,crop=960:584' if foot else ('scale=960:540:flags=lanczos' if i==0 else 'crop=1200:675:156:135,scale=960:540:flags=lanczos')
            if i==0:
                label=('V2    原版','V2.1    下沿修订')[j] if foot else ('R1    原版','R2    调整后')[j]
                color=('0x93A4B8','0xFFC283')[j]
                f+=",pad=iw:ih+72:0:72:color=0x121820,drawbox=x=29:y=20:w=4:h=32:color="+color+":t=fill,drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':text='"+label+"':fontcolor=white:fontsize=26:x=49:y=22"
            layers.append(f'[{i*2+j}:v]'+f+',format=rgb24[v'+str(i)+str(j)+']')
        layers.append(f'[v{i}0][v{i}1]hstack=inputs=2[row{i}]')
        stripe.append(f'[row{i}]')
    layers.append(''.join(stripe)+f'vstack=inputs={len(images)},drawbox=x=958:y=0:w=4:h=ih:color=0x121820:t=fill'+''.join(f',drawbox=x=0:y={72+h*k-2}:w=iw:h=4:color=0x121820:t=fill' for k in range(1,len(images)))+'[canvas]')
    ff(*inp,'-filter_complex_threads','3','-filter_complex',';'.join(layers),'-map','[canvas]','-frames:v','1',dest/name)
paired([(dest/('R1_'+k+'.png'),dest/(k+'.png')) for k in ['Foot','Heel','End']],'LowerEdge_Comparison.png',True)
wait(157)
paired([(a/('%04d.png'%f),b/('%04d.png'%f)) for f in (157,76)],'Grip_Comparison.png',False)
