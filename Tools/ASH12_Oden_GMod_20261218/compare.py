"""Create a 3-body x 2-angle synchronous review from the rendered animation tracks."""
from pathlib import Path
import numpy as np
import cv2, subprocess,json,imageio_ffmpeg
from PIL import Image,ImageDraw,ImageFont
here=Path(__file__).resolve().parent
out=here.parents[1]/'Work'/here.name/'Review'
ff=imageio_ffmpeg.get_ffmpeg_exe()
def reader(tag):
    return cv2.VideoCapture(str(out/('ASH12_'+tag+'.mp4')),cv2.CAP_FFMPEG)
def rows(tag):
    return json.loads((out/('ASH12_'+tag+'.json')).read_text('utf8'))
def position(src,tag,k,variant):
    r=next(r for r in rows(tag) if r['key']==k and r['variant']==variant)
    assert r['fps']==(30 if tag=='Magazine' else 60)
    src.set(cv2.CAP_PROP_POS_FRAMES,round(r['start']*r['fps']))
    return r['count']
def frame(src):
    ok,im=src.read()
    if not ok:raise RuntimeError('Frame unavailable')
    return cv2.resize(im[:720],(640,360),interpolation=cv2.INTER_AREA)
def banner(size):
    header=Image.new('RGB',(1920,66),'#101720')
    d=ImageDraw.Draw(header)
    font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',24)
    f2=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',20)
    for i,(title,sub,accent) in enumerate(zip(['原厂','蚀日','蔷薇线'],['FACTORY','ECLIPSE-X','ROSELINE'],['#c1dbe0','#ff7e67','#fbbcd4'])):
        x=i*640
        d.rectangle((x+23,18,x+27,49),fill=accent)
        d.text((x+43,16),title,font=font,fill=accent)
        d.text((x+147,23),sub,font=f2,fill='#d5e0e8')
        d.text((x+611,23),'ASH-12    /    %d RD    /    0.5x'%size,anchor='ra',font=f2,fill='#8da5b7')
    return np.array(header)[:,:,::-1]
ids=['OT','EX','RL']
fps=30
pipe=subprocess.Popen([ff,'-nostdin','-y','-loglevel','error','-f','rawvideo','-s','1920x788','-pix_fmt','bgr24','-r','30','-i','-','-an','-c:v','libx264','-threads','5','-preset','fast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'ASH12_Compare.mp4')],stdin=subprocess.PIPE)
time=0;listings=[]
for size,key in [(20,'reload_empty'),(30,'reload_empty_long')]:
    caps=[reader(tag) for tag in ids+['Magazine']*3]
    counts=[position(c,tag,key,var) for c,tag,var in zip(caps,ids+['Magazine']*3,ids*2)]
    assert len(set(counts))==1
    listings.append(dict(variant='ALL',title='空仓换弹 · 双机位',key=key,start=time/30,count=counts[0],fps=30,capacity=size))
    buf=np.zeros((788,1920,3),'uint8');buf[:66]=banner(size)
    for i in range(counts[0]):
        buf[66:426]=np.hstack([frame(c) for c in caps[:3]])
        buf[428:]=np.hstack([frame(c) for c in caps[3:]])
        buf[:,639:641]=buf[:,1279:1281]=(32,23,16)
        pipe.stdin.write(buf.tobytes())
        if i in (24,99,154) and size==30:
            cv2.imwrite(str(out/f'ASH12_Compare_{i}.jpg'),buf,[cv2.IMWRITE_JPEG_QUALITY,96])
        time+=1
    for c in caps:c.release()
pipe.stdin.close()
if pipe.wait():raise RuntimeError('encoder')
(out/'ASH12_Compare.json').write_text(json.dumps(listings,ensure_ascii=False,indent=2),encoding='utf8')
subprocess.run([ff,'-loglevel','error','-y','-ss','7.4','-i',str(out/'ASH12_Compare.mp4'),'-t','7.4','-vf','fps=15,scale=1110:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff:max_colors=192[p];[b][p]paletteuse=dither=bayer:bayer_scale=3','-loop','0',str(out/'ASH12_Compare.gif')],check=True)
print('Synchronous comparison',time,'frames.')
