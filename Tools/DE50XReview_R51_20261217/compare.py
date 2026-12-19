from labels import *
from stage import Stage
from fractions import Fraction
import av
st=Stage(1280,720,1.6);m=np.load(w/'camera.npy')
p=np.load(w/'final.npy','r')
path=dest/'DE50X_R51_Contact.mp4'
a=av.open(str(path),'w',options={'movflags':'+faststart'})
video=a.add_stream('h264_nvenc',rate=20)
video.width=1920;video.height=760;video.pix_fmt='yuv420p'
video.options={'preset':'p5','rc':'constqp','qp':'16','bf':'0'}
count=0
for j in [6,13,29]:
    e=cuts[j];label=describe(e)
    t=Image.new('RGB',(1920,760),'#0d161f');d=ImageDraw.Draw(t)
    d.text((36,43),label,font=cn,anchor='lm',fill='#f3f8f9')
    d.text((1880,43),e['id']+'   /   1/3x',font=num,fill='#92abba',anchor='rm')
    for ix,key in enumerate(['R5    原始手模','R5.1    接触修正']):
        d.text((ix*960+35,124),key,font=cn,anchor='lm',fill=('#ffc37b','#8de2d3')[ix])
    d.line((959,100,959,733),fill='#4d6374',width=1)
    for k,f in enumerate(getframes(e)):
        canvas=t.copy()
        for ix,surface in enumerate((xyz,p)):
            im=Image.fromarray(st.render(f,surface[f],m[f])).resize((936,526),Image.Resampling.LANCZOS)
            canvas.paste(im,(12+ix*960,169))
        d=ImageDraw.Draw(canvas)
        d.text((36,725),'F %03d / %03d'%(k+1,e['samples']),font=latin,fill='#c3d8e6',anchor='lm')
        d.text((1884,725),'同机位  ·  同帧  ·  三分之一速度',font=small,fill='#abc0cc',anchor='rm')
        d.line((226,725,226+int(1205*(k+1)/e['samples']),725),fill='#8de2d3',width=3)
        pic=av.VideoFrame.from_image(canvas);pic.pts=count;pic.time_base=Fraction(1,20)
        for packet in video.encode(pic):a.mux(packet)
        count+=1
        if j==6 and k in [56,74]:canvas.save(dest/('Contact_%03d.jpg'%(k+1)),quality=96)
for packet in video.encode(None):a.mux(packet)
a.close()
print('Comparison frames',count)
