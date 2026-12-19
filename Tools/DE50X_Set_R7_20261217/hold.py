from screen7 import *
from sample import r6
from PIL import ImageDraw,ImageFont
import av
out=work/'Review'
def f(n,size):return ImageFont.truetype('C:/Windows/Fonts/'+n,size)
def run():
    prior=np.load(r6/'R6.npz')
    a=prior['p'][0];b=np.load(work/'idle/evaluated.npy','r')[0]
    m=np.load(work/'idle/motion.npz')['m'][0]
    # One framing and one camera for both generations, no retiming.
    st=ReviewStage(1920,1080,1.5,90)
    card=Image.new('RGB',(1984,834),'#0b151f')
    d=ImageDraw.Draw(card)
    d.text((40,21),'DE-50X   /   V9      •      IDLE     /     01',font=f('consolab.ttf',28),fill='#8be0d4')
    d.text((38,62),'待机左手收束   ·   同机位局部对照',font=f('msyhbd.ttc',39),fill='#f4f7fc')
    for i,pose in enumerate([a,b]):
        x=22+i*980
        im=Image.fromarray(st.draw(pose,m)).crop((502,466,1462,1080))
        card.paste(im,(x,135))
        d.text((x+24,785),['R6    /    原握姿','R7    /    左腕内收'][i],font=f('msyhbd.ttc',28),fill=['#ffbe85','#8be0d4'][i],anchor='lm')
    c=np.load(work/'idle/motion.npz')['bones'][0,index['hand_l'],:3,3]-prior['bones'][0,index['hand_l'],:3,3]
    print('wrist delta',c)
    card.save(out/'Grip.jpg',quality=96,subsampling=0)
    card.thumbnail((1180,570));card.save(work/'side.jpg',quality=94)
def preview():
    dest=Image.new('RGB',(1280,360*3))
    for k,n in enumerate([54,224,5019,5110,5443,5944]):
        im=Image.open(out/('Blender_%04d.png'%n)).resize((640,360),Image.Resampling.LANCZOS)
        dest.paste(im,(k%2*640,k//2*360))
    dest.save(work/'stills.jpg',quality=94)
if __name__=='__main__':run();preview()
