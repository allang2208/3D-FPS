"""Red Spine, 4096px side sheets and fitted relief fields in the existing DE50 grip frame."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from red import *
import cv2
from scipy.ndimage import maximum_filter,gaussian_filter,map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import Polygon
cv2.setNumThreads(4)
N=4096
W=N//2
def smooth(x):
    x=np.clip(x,0,1);return x*x*(3.-2.*x)
def mix(a,b,w):return a+(b-a)*w
def win(x,a,b,w=.05):return smooth((x-a)/w)*smooth((b-x)/w)
def capsule(x,z,ax,az,bx,bz):
    dx=bx-ax;dz=bz-az;t=np.clip(((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz),0.,1.)
    return np.sqrt((x-ax-t*dx)**2+(z-az-t*dz)**2)
def save(tag,data):
    a=np.clip(data,0,255).astype(np.uint8)
    if a.ndim==3:a=cv2.cvtColor(a,cv2.COLOR_RGB2BGR)
    cv2.imwrite(str(tex/('T_DE50_'+tag+'.png')),a,[cv2.IMWRITE_PNG_COMPRESSION,3])
def hmap(tag,a):
    cv2.imwrite(str(tex/('T_DE50_'+tag+'_Height.png')),np.clip(32768+a*12100,0,65535).astype('uint16'))
def normals(h,strength=.38):
    a=cv2.Sobel(h,cv2.CV_32F,1,0,ksize=3)*-strength;b=cv2.Sobel(h,cv2.CV_32F,0,1,ksize=3)*strength
    nh=127.49/np.sqrt(1+a*a+b*b)
    return np.dstack((128+a*nh,128+b*nh,128+nh)).clip(0.,255.).astype('uint8')
def write(label,col,orm,nor,height):
    save(label+'_BC',col);save(label+'_ORM',orm);save(label+'_N_GL',nor)
    dx=nor.copy();dx[:,:,1]=255-dx[:,:,1];save(label+'_N_DX',dx)
    hmap(label,height)
    for j,k in enumerate(('AO','Roughness','Metallic')):save(label+'_'+k,orm[:,:,j])
def granules(x,y):
    # Staggered vulcanised peaks. Vary the grain scale without stretching the backstrap.
    dx=x/.76+.12*np.sin(y*1.21)+.04*np.sin(x*4.73)
    dy=y/.71+.065*np.cos(x*3.9)+.032*np.sin(y*2.73)
    i=np.floor(dy)
    dx=(dx+i*.5)%1.-.5
    dy=dy%1.-.5
    return smooth((.525-np.sqrt(dx*dx+dy*dy))/.36)
def flutes(q,z):
    # Six scalloped sweeps from the leading edge of the original insert.
    h=np.zeros_like(q);light=h.copy();rim=h.copy()
    for j in range(6):
        x=-j*.17; y=-34.5-j*4.75
        r=capsule(q,z,1.9+x,y,10.7+.75*np.sin(j*.83),y+3.18)
        h+=smooth((.89-r)/.57)
        rim+=win(r,.73,1.,.11)
        light+=smooth((.35-capsule(q,z,2.05+x,y,3.18+x,y+.41))/.14)
    return h,rim,light
def field(q,z,points,r=1.6):
    poly=Polygon(points).buffer(-r,quad_segs=9).buffer(r,quad_segs=9)
    data=np.zeros(q.shape,np.uint8)
    pts=np.array(poly.exterior.coords)
    px=np.stack(((pts[:,0]+22.)*W/44,(pts[:,1]+95.)*N/88),axis=1)
    cv2.fillPoly(data,[np.round(px).astype('int32')],1)
    return (cv2.distanceTransform(data,cv2.DIST_L2,5)-cv2.distanceTransform(1-data,cv2.DIST_L2,5))*(44./W)
def plate():
    rng=np.random.default_rng(89512)
    U,V=np.meshgrid((np.arange(W,dtype='f')+.5)*44/W-22.,(np.arange(N,dtype='f')+.5)*88/N-95.)
    x=U;z=V
    roughnoise=rng.standard_normal(x.shape,dtype=np.float32)
    broad=cv2.resize(rng.standard_normal((288,142),dtype='f'),(W,N),interpolation=cv2.INTER_CUBIC)
    fine=cv2.resize(rng.standard_normal((1236,644),dtype='f'),(W,N),interpolation=cv2.INTER_CUBIC)
    # Rolled perimeter, recessed trim channel, six indexing flutes, two shallow scoops.
    border=field(x,z,[(-21.52,-14.65),(21.12,-14.65),(21.12,-87.95),(-21.52,-87.95)],4.15)
    pad=field(x,z,[(.85,-29.4),(11.2,-18.35),(18.72,-17.85),(18.72,-85.33),(12.54,-84.9),(-3.32,-76.25)],2.4)
    cup=field(x,z,[(-17.35,-19.25),(5.53,-19.25),(-.45,-26.84),(-14.71,-35.28),(-17.2,-34.11)],1.45)
    blade=field(x,z,[(-16.65,-40.13),(-12.42,-42.81),(-9.26,-48.12),(-9.3,-76.17),(-15.65,-82.8)],1.85)
    groove,ridge,index=flutes(x,z)
    inset=smooth((pad-1.28)/.36)
    grain=granules(x+.018*broad,z+.025*fine)
    lip=win(pad,-.46,1.62,.24)
    red=win(pad,.33,1.22,.12)
    trim=win(border,.36,1.58,.22)
    seat=win(border,1.5,2.41,.29)
    thumb=(smooth(cup/1.88)+smooth(blade/1.67))
    swept=win(cup,-.11,.94,.4)+win(blade,-.07,.98,.47)
    studs=(1.-np.maximum(abs(((x*.64+z*.59)%1)-.5),abs(((x*.64-z*.59)%1)-.5))*2.)
    knurl=win(border,2.7,27,.6)*(1-smooth((pad+1.)/.5))*(1-smooth((cup+.8)/.4))*(1-smooth((blade+.8)/.4))
    # Turning marks, annular recesses and relief around the pair of seats.
    boss=np.hypot((x-9-d*(z+68))/c,z+68)
    collar=win(boss,3.51,4.82,.3)
    guard=win(boss,4.73,5.35,.22)
    topbolt=np.hypot((x+10.8-d*(z+26))/c,z+26)
    accent=win(topbolt,1.79,2.84,.26)
    def band(dist,stops):return np.interp(dist,*zip(*stops)).astype('f')
    bevel=band(border,[(-1.,-1.7),(0,-1.2),(.13,-.46),(.26,-.11),(.43,.03),(.87,.15),(1.4,.14),(1.72,.06),(2.03,0),(2.34,.072),(2.82,.155),(4.8,.25),(15.,.3)])
    height=bevel-.195*thumb-.16*lip+.295*inset-.194*groove*inset-.145*guard+.13*collar-.12*accent
    np.save(info/'relief.npy',height)
    for label,metalcolor in [('Stock',[103,110,118]),('Pyre',[218,155,68])]:
        gold=label=='Pyre'
        alloy=np.array(metalcolor,dtype='f')
        col=np.zeros((*x.shape,3),'f')+np.array([39.,42.,46.] if not gold else [36.,34.,33.],dtype='f')
        def paint(mask,color):
            col[:]+=mask[...,None]*(np.asarray(color,dtype='f')-col)
        paint(thumb,[23,25,29]);paint(swept*.67,[62,65,68])
        paint(seat,[12,13,15]);paint(trim,alloy*.91)
        paint(inset,[24,26,29]);paint(lip,[10,11,12]);paint(red,[137,28,30] if not gold else [139,29,24])
        paint(guard,[13,14,13]);paint(collar,alloy);paint(accent,alloy)
        paint(inset*groove,[10,11,14]);paint(inset*ridge*.68,[57,60,62]);paint(index*inset,alloy if gold else [169,39,32])
        ring=win(boss,5.55,5.81,.09)*win(pad,2.,50.,.1)
        paint(ring,alloy*.78)
        keys=np.maximum(0.,np.cos(np.arctan2(z+68,x-9)*12.))
        paint(collar*win(keys,.48,1.2,.15)*.56,[74,60,43] if gold else [47,50,56])
        mask=inset*(1-smooth(groove))*(1-guard)*(1-collar)*smooth((boss-5.8)/.5)
        if gold:
            # A smaller version of the Pyre waffle, with a polished plateau on each tooth.
            gx=(x-1.)/2.38;gz=(z-.285*x)/2.32
            px=abs((gx%.999)-.4995);pz=abs((gz%.999)-.4995)
            tooth=np.clip((.44-np.maximum(px,pz))*4.6,0,1)
            knobs=knurl*tooth
            paint(knurl*.82,[20,21,23])
            paint(knurl*win(np.maximum(px,pz),.21,.26,.015)*.52,[122,95,54])
            paint(win(border,2.01,2.31,.068),alloy*.89)
            paint(win(blade,.62,.97,.087),alloy*.76)
            paint(win(cup,.62,.97,.087),alloy*.76)
        else:knobs=knurl*studs
        baseNoise=broad*1.65+roughnoise*1.45+fine*1.28
        col+=(baseNoise+knobs*(28.8 if gold else 7.)+mask*grain*14.+1.88*trim*np.sin(z*88))[:,:,None]
        orm=np.zeros_like(col);orm[:,:,0]=np.clip(248.-47*lip-39*guard-50*seat-49*groove*inset-20*thumb,40,255)
        orm[:,:,1]=np.clip(115.+inset*38-trim*48-54*(collar+accent)+6*fine+roughnoise*3+3*broad-11*grain*mask,34,205)
        orm[:,:,2]=np.clip(111.-inset*103+139*trim+201*(collar+accent)+knurl*(71 if gold else -76)+30*thumb+16*swept,0,255)
        micro=knobs*(.255 if gold else .061)+mask*(grain*.077+fine*.014)+roughnoise*.002+fine*.005
        micro+=height*.32+red*.031+.004*np.sin(z*86)*trim
        n=normals(micro,4.25 if gold else 3.1)
        def pack(t):return np.concatenate((t,t),axis=1)
        write('RedSpine_'+label,pack(col),pack(orm),pack(n),pack(height+micro))
        print('painted',label,flush=True)
if __name__=='__main__':plate()
