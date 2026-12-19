from film11 import *
from encode11 import gif
from scipy.ndimage import gaussian_filter1d
def render():
    tool=Instrument();change(True)
    w,h=1000,602
    W,H=4096,2304
    st=ReviewStage(W,H,1.06,90)
    pts=np.load(root11/'empty/evaluated.npy','r')
    m=np.load(root11/'empty.npz')['m']
    q=inv(m[:,5])@m[:,0]@np.array([-1.73,36.45,-8.68,1])
    uv=np.stack([W/2-(2*H/3)*q[:,0]/q[:,2],H/2+(2*H/3)*q[:,1]/q[:,2]],axis=1)
    uv=gaussian_filter1d(uv,1.4,axis=0)
    base=Image.new('RGB',(w,h+140),dark);d=ImageDraw.Draw(base)
    d.text((28,34),'R11 B   /   解脱杆局部',font=font('msyhbd.ttc',29),fill=mint,anchor='lm')
    d.text((w-34,34),'1/6×    慢放',font=font('msyhbd.ttc',25),fill=white,anchor='rm')
    ft=font('msyhbd.ttc',28)
    writer=Encoder('Thumb',w,h+140)
    for i in range(141,244):
        tool.set(tool.track[i])
        pic=st.draw(pts[i],m[i])
        x,y=np.rint(uv[i]-[w/2,h/2]).astype(int)
        x=np.clip(x,0,W-w);y=np.clip(y,0,H-h)
        tile=base.copy()
        tile.paste(Image.fromarray(pic[y:y+h,x:x+w]),(0,68))
        d=ImageDraw.Draw(tile)
        labels=['抬起','接触','按下','复进','回位']
        k=sum(i>=t for t in [182,196,207,219])
        for j,title in enumerate(labels):
            l=32+129*j
            if j==k:d.rounded_rectangle((l,684,l+106,726),7,fill='#193d3c')
            d.text((l+53,704),title,font=ft,fill=mint if j==k else dim,anchor='mm')
        d.text((w-33,706),'%5.3f s'%(i/180),font=num,fill=white,anchor='rm')
        frame=np.asarray(tile);writer.send(frame);writer.send(frame)
        if i in (166,190,201,207,214,219,232):
            tile.save(dest/('Thumb_%03d.jpg'%i),quality=98,subsampling=0)
    writer.end()
    shutil.copyfile(dest/'Thumb.mp4',show/'Thumb.mp4')
    gif('Thumb','Thumb',780,30,1,'full')
if __name__=='__main__':render()
