"""Side-by-side from evaluated meshes. Both panels derive from a single camera projection and crop window."""
from base12 import *
from film12 import Encoder,ReviewStage,Instrument,change,font,Image,ImageDraw,mint,amber,white,dark,dim
from encode12 import gif
from scipy.ndimage import gaussian_filter1d
def render():
    W,H=3456,1944
    width,height=736,568
    stage=ReviewStage(W,H,1.16,90.)
    obj=Instrument();change(True)
    views=[np.load(folder/'empty/evaluated.npy','r') for folder in (root11,root12)]
    m=np.load(root12/'empty.npz')['m']
    loc=inv(m[:,5])@m[:,0]@np.array([-2.8,34.17,-10.23,1])
    natural=np.column_stack((W/2-2*H/3*loc[:,0]/loc[:,2],H/2+2*H/3*loc[:,1]/loc[:,2]))
    natural=gaussian_filter1d(natural,1.45,axis=0)
    still=Image.new('RGB',(width*2,height+142),dark)
    f=font('msyhbd.ttc',28);mono=font('consolab.ttf',28)
    art=ImageDraw.Draw(still)
    for j,(label,col) in enumerate([('R11   /   调整前',amber),('R12   /   右拇指修正',mint)]):
        x=width*j
        art.rounded_rectangle((x+28,19,x+34,52),3,fill=col)
        art.text((x+54,34),label,font=f,fill=white,anchor='lm')
    art.text((width*2-26,34),'V9   /   DE-50X',font=mono,fill=dim,anchor='rm')
    art.text((width*2-28,height+104),'1/6×  慢放',font=f,fill=white,anchor='rm')
    enc=Encoder('Thumb_Slow',width*2,height+142)
    for i in range(112,280):
        obj.set(obj.track[i]);im=still.copy()
        l,t=np.rint(natural[i]-[width/2,height/2]).astype(int)
        l=int(np.clip(l,0,W-width));t=int(np.clip(t,0,H-height))
        for j,pts in enumerate(views):
            pix=stage.draw(pts[i],m[i])
            crop=Image.fromarray(pix[t:t+height,l:l+width])
            im.paste(crop,(width*j,70))
        draw=ImageDraw.Draw(im)
        draw.line((width,70,width,height+69),fill=dark,width=4)
        draw.text((28,height+104),'%05.3f s'%(i/180),font=mono,anchor='lm',fill=mint)
        k=sum(i>=j for j in (181,196,207,220))
        for j,label in enumerate(['抬起','接触','按下','复进','收回']):
            cx=width+126*(j-2)
            if k==j:draw.rounded_rectangle((cx-51,height+83,cx+52,height+127),6,fill='#164338')
            draw.text((cx,height+104),label,font=f,anchor='mm',fill=mint if k==j else dim)
        if i in [130,157,179,190,207,213,222,236,249]:
            im.save(film12/('Thumb_%03d.jpg'%i),quality=97,subsampling=0)
        enc.send(np.asarray(im));enc.send(np.asarray(im))
    enc.end()
    shutil.copyfile(root12/'Review/Thumb_Slow.mp4',film12/'Thumb_Slow.mp4')
    gif('Thumb_Slow','Thumb_Slow',1088,25,1,'full')
    gif('Thumb_Slow','Thumb_Preview',704,16,1,'diff')
if __name__=='__main__':render()
