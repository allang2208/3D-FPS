from base import *
from PIL import Image,ImageFont,ImageDraw
from fractions import Fraction
import av
dest=out/'Review'
def font(k,n):return ImageFont.truetype('C:/Windows/Fonts/'+k,n)
head=font('msyhbd.ttc',40);cn=font('msyh.ttc',24);tb=font('msyhbd.ttc',25)
m=font('consolab.ttf',24);mono=font('consola.ttf',22)
timing=json.loads((out/'timing.json').read_text())
A=Image.new('RGB',(1690,945),'#0d151e');d=ImageDraw.Draw(A)
teal='#92e5d0';gold='#f0b982';grey='#8fa8b9';white='#eff3f9'
d.text((72,45),'DE-50X     /     V9    +    R5.2      •      01    STANDARD',font=m,fill=teal)
d.text((70,94),'标准换弹的速度峰值出现在哪里？',font=head,fill=white)
d.text((73,164),'横轴是整段动画进度。标记表示各项速度最大时的位置，越靠右出现得越晚。',font=cn,fill=grey)
def X(t):return int(384+11.78*t)
for k in range(0,101,10):
    x=X(k);d.line((x,278,x,752),fill='#223440',width=2);d.text((x,257),str(k)+'%',font=mono,fill=grey,anchor='mm')
for j,(k,title) in enumerate([('left_travel','左手移动'),('right_travel','右手移动'),('camera_turn','镜头转动')]):
    y=311+j*163
    d.text((69,y+41),title,anchor='lm',font=tb,fill=white)
    for h,(g,col,t) in enumerate([('mdl','#c8d1ff','本地 MDL'),('R51',gold,'R5.1'),('R52',teal,'R5.2')]):
        yy=y+h*42;d.text((330,yy),t,anchor='rm',font=cn if h==0 else m,fill=col)
        pct=timing[g][k]['peak_pct'][0];x=X(pct)
        d.line((384,yy,1562,yy),fill='#192a37',width=2)
        d.line((384,yy,x,yy),fill=col,width=3);d.ellipse((x-7,yy-7,x+7,yy+7),fill=col)
        d.text((x+16,yy),'%.1f%%'%pct,font=m,fill=col,anchor='lm')
    d.line((70,y+122,1609,y+122),fill='#2c3b48',width=1)
d.text((71,807),'源数据取左右腕骨与镜头骨。项目取 V9 手部权重中心与预览相机，位置口径略有差异。',font=cn,fill=grey)
d.text((71,855),'这里只比较峰值时机，不能据此判断整条曲线、动作姿态或游戏内合成效果完全相同。',font=cn,fill=grey)
A.save(dest/'Timing.png')
# One near-contact still per beat, directly from the encoded take.
targets=[('Full',367),('Slow',379),('Clean',127),('Dual',379)]
sheet=Image.new('RGB',(1500,1124),'#11171c')
for lab,count in targets:
    with av.open(str(dest/('DE50X_R52_'+lab+'.mp4'))) as f:
        stream=f.streams.video[0]
        assert stream.frames==count and stream.average_rate==60
        n=0
        for i,frame in enumerate(f.decode(video=0)):
            n+=1
            picks=[0,43,133,185,204,214,216,219,240,274,301,378]
            if lab=='Slow' and i in picks:
                q=picks.index(i)
                im=frame.reformat(width=500,height=281,format='rgb24').to_image();sheet.paste(im,(q%3*500,q//3*281))
            if lab=='Dual' and i in [139,213,294]:
                frame.to_image().save(dest/('Check_%03d.jpg'%i),quality=96)
        assert n==count
        print(lab,n,stream.width,stream.height)
sheet.save(out/'inspection.jpg',quality=94)
prev=np.array(json.loads((out/'old_hits.json').read_text())[0]['hits'])
for lab in ('idle','finished'):
    z=json.loads((out/(lab+'_hits.json')).read_text());hits=np.array([v['hits'] for v in z])
    print(lab,len(z),'triangle flags',int(hits.sum()))
    assert not hits.any()
# Use exactly the same world camera for the left-right/new comparison.
print('Old reference, first sample: ',prev)
