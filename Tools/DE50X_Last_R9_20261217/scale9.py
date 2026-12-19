"""Tight tracked shot. Same image plane, crop centre and focal length for the three subjects."""
from films9 import *
from scipy.ndimage import gaussian_filter1d
from setup9 import w8
W=2304;H=1296;angle=112.
a,g=controller('inspect',W,H,1.12)
a.fov=g.fov=angle
x8=np.load(w8/'inspect/evaluated.npy','r');x9=np.load(work/'inspect/evaluated.npy','r')
m=np.load(work/'inspect.npz')['m']
p=mv(m[:,3,:3,:3],[0,-.8,6.35])+m[:,3,:3,3]
c=mv(inv(m[:,5])[:,:3,:3],p-m[:,5,:3,3])
D=H*2/(3*np.tan(np.deg2rad(angle*.5)))
xy=np.column_stack([W/2-D*c[:,0]/c[:,2],H/2+D*c[:,1]/c[:,2]])
xy=gaussian_filter1d(xy,2.05,axis=0)
out=work/'Show'
video=Encoder('Scale',1440,608)
titles=['GMod    /    原版','R8    /    调整前','R9    /    调整后']
base=Image.new('RGB',(1440,608),dark);dr=ImageDraw.Draw(base)
for j,title in enumerate(titles):
    dr.rounded_rectangle((23+j*480,16,29+j*480,53),3,fill=[white,amber,mint][j])
    dr.text((44+j*480,35),title,font=font('msyhbd.ttc',26),fill=[white,amber,mint][j],anchor='lm')
dr.text((25,572),'DE-50X     /     INSPECT     •     1/3×',font=sm,fill=mint,anchor='lm')
dr.text((750,572),'同机位等比例局部跟随',font=note,fill=white,anchor='mm')
for i in range(42,223):
    plate=base.copy();cx,cy=xy[i]
    l=int(np.clip(cx-206,0,W-412));t=int(np.clip(cy-206,0,H-412))
    img0=a.draw(i/180.)
    shellmesh(old);img1=g.draw(x8[i],m[i])
    shellmesh(work);img2=g.draw(x9[i],m[i])
    for k,pic in enumerate([img0,img1,img2]):
        tile=Image.fromarray(pic[t:t+412,l:l+412]).resize((468,468),Image.Resampling.LANCZOS)
        plate.paste(tile,(6+k*480,68))
    ImageDraw.Draw(plate).text((1408,573),'%5.3f s'%(i/180),font=num,fill=white,anchor='rm')
    if i in [58,72,96,124,141,158,180,205]:plate.save(dest/('Scale_%03d.jpg'%i),quality=96)
    video.send(np.asarray(plate))
video.end()
import shutil
shutil.copyfile(dest/'Scale.mp4',out/'Scale.mp4')
