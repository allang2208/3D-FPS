"""Object-space figured walnut, face-specific sheen, pressed checkering, patinated steel."""
from paths import *
import finish as previous
from finish import smooth,noise,clamp,cv2,np
import time
wood=cv2.imread(str(SOURCE/'Walnut.png'))[:,:,::-1].copy()
h0,w0=wood.shape[:2]
def walnut(x,y,z):
    fore=x<600
    # A continuous figure around the stock, with the strongest curl behind the comb.
    xx=np.where(fore,.035+(x-322)*.00227,.036+(x-624)*.00248)
    zz=np.where(fore,.755-(z-41)*.00474,.5-(z+10)*.00528)
    zz+=y*.00188+.00014*abs(y)**1.4
    n=len(x)
    def column(a):return np.pad(a.astype('f'),(0,(-n)%512)).reshape(-1,512)
    scan=cv2.remap(wood,column(xx*w0),column(zz*h0),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT).reshape(-1,3)[:n].astype('f')
    grain=scan[:,0]/145
    pore=noise(xx*182,zz*1542)
    fibre=noise(xx*293,zz*701)
    brash=noise(xx*35,zz*33)
    cleft=clamp((-pore-1.4)*1.55)
    base=scan*[.93,.975,1.045]+[6,4,3]+(pore*.9+fibre*1.6)[:,None]
    # Face wax is rubbed into the grain. Checkering stays drier and less reflective.
    h=.50+.009*pore+.009*fibre+.035*grain-.035*cleft
    r=.308+.021*fibre+.022*brash+.074*cleft-.052*(grain-.58)
    coat=.30+.065*brash+.039*fibre-.11*cleft+.038*grain
    def region(planes):
        return np.maximum.reduce(planes)
    # Signed distance to the swept borders of the two wrist panels in art coordinates.
    u=(x-447)/109
    m=region([353-x,x-534,(z-52.5)+u**2*2.0,26.7-z+u**2*1.65,
        (373-x)*.70+(z-50)*.66,(x-516)*.66+(z-51)*.71,
        (x-512)*.70+(27-z)*.68,(374-x)*.76+(27-z)*.63])
    xx=x-710
    t=z+.434*xx
    w=region([t-46.5,19.4-t,(671-x)*.8+(t-46)*.22,(677-x)*.62+(35-t)*.76,
             (x-752)*.73+(t-21)*.59,(x-745)*.64+(24.-t)*.81])
    d=np.where(fore,m,w)
    # Closely spaced diamonds, two slender inlaid rules and a small eased margin.
    side=smooth((abs(y)-7.8)*.95)
    inside=smooth((-d-.76)*3.4)*side
    line=clamp(np.exp(-((d-1.38)/.19)**2)+.75*np.exp(-((d-.36)/.235)**2))*side
    pitch=np.where(fore,.433,.442)
    a=np.where(fore,x*pitch+z*.76,x*.683+z*.572)
    b=np.where(fore,x*pitch-z*.76,x*.225-z*.819)
    diamond=np.minimum(abs((a%1)-.5),abs((b%1)-.5))*2
    base*=(1-.255*line-inside*(.37-.24*diamond))[:,None]
    h+=-.124*line+(.283*diamond-.19)*inside
    r+=.11*inside+.07*line
    coat=clamp(coat-.27*inside-.16*line)
    return base,h,r,coat

def metal(x,y,z,k):
    table=np.array([[107,62,38],[49,56,66],[193,189,180],[72,74,75],[222,177,100],[39,31,28],[135,137,135],[16,15,15],[169,56,43]],'f')
    rough=np.array([.30,.246,.301,.355,.266,.68,.326,.74,.24],'f')
    u=x;v=z*.78+y*.87
    big=noise(x*.066,v*.132)
    stria=noise(x*.07,v*5.125)
    micro=noise(x*4.11,v*7.82)
    tiny=clamp((noise(x*.31,v*7.41+x*.63)-2.25)*1.6)
    burnish=smooth((abs(y)-7)*.64)*smooth((x-48)*.03)*(k==1)
    base=table[k]*(1+.012*big+.008*stria+.008*micro+.06*tiny)[:,None]
    base+=(burnish*.9)[:,None]*[1.,1.25,2.]
    # Brushed silver, soft blueing, very fine hairlines, and a dry dark pad.
    height=.5+.0022*stria+.002*micro-.012*tiny
    height+=np.where(k==5,.031*micro,0.)
    r=rough[k]+.01*big+.013*stria+.010*micro+.102*tiny
    coat=np.where(k==1,.105+.018*big,.027)
    return base,height,r,coat
if __name__=='__main__':
    previous.BASE=MASTER
    previous.WORK=WORK
    previous.alloy=metal
    previous.walnut=walnut
    for i in (0,1):
        for pl in ('raster','bake'):
            file=pl+str(i)+'.npz'
            if not (WORK/file).exists():shutil.copyfile(OLD/file,WORK/file)
        while not (WORK/f'ao{i}.npy').is_file():time.sleep(2)
        previous.bake(i)
