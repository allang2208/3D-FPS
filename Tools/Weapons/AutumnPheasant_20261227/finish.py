"""Generate bespoke 4K maps on the orthogonal CAD charts. Height is surface microrelief only."""
from form import *
import cv2,time,json
from scipy.ndimage import distance_transform_edt
cv2.setNumThreads(6)
rng=np.random.default_rng(2301)
table=rng.standard_normal((1024,1024),dtype='f')
def noise(x,y):
    shape=x.shape
    # OpenCV requires dimensions below int16 for remap.
    n=len(x);pad=(-n)%1024
    def arr(a):return np.pad(a.astype('f'),(0,pad)).reshape(-1,1024)
    return cv2.remap(table,arr(x),arr(y),cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP).ravel()[:n]
def clamp(a):return np.clip(a,0,1)
def smooth(t):
    q=clamp(t);return q*q*(3-2*q)
def walnut(x,y,z):
    # Ribbon figure, warm amber summer grain, latewood veins, wax and open pores.
    X=x;Z=z+.052*(x-700)+.0041*y*y
    n0=noise(X*.014,Z*.034)
    n1=noise(X*.033,Z*.10)
    n2=noise(X*.069,Z*.215)
    curve=4.1*n0+2.05*n1+.64*n2+.21*noise(X*.14,Z*.48)
    r=Z+curve+.13*noise(X*.36,Z*1.44)+1.9*np.sin(x*.022+y*.033)
    phase=r*1.14+.82*noise(X*.021,r*.23)+.65*np.sin(x*.013)
    fire=.52*np.sin(phase)+.38*np.sin(phase*1.94)+.11*np.sin(phase*6.1)
    late=clamp((np.cos(phase*2.15)-.43)*1.9)**1.8
    pores=clamp((noise(x*.64,r*4.7)-1.)*1.4)
    fibres=noise(x*.123,r*2.75)
    grain=noise(x*.70,r*9)
    silk=np.cos(.198*x+.29*r+n0*1.4+.21*n2)
    f=.51+.156*n0+.135*n1+.14*fire-.112*late-.18*pores+.062*fibres+.034*grain+.09*silk
    base=np.array([39,12,8],'f')+clamp(f*1.06-.04)[:,None]*np.array([127,76,42],'f')
    base+=np.array([6,3,-.5],'f')*n0[:,None]
    h=.52+.019*fibres+.014*grain-.084*pores-.014*late
    rough=.273+.023*silk-.023*f+.019*grain+.046*pores
    # Swept border and cross-cut chequering at the wrist and under the forend.
    fx=(x-439)/87.;gx=(x-717)/53.
    kz=z-42.1+.42*(x-674)
    f0=(np.abs(fx)**5+np.abs((z-39+.00036*(x-445)**2)/14.8)**4)**.25
    f1=(np.abs(gx)**3+np.abs(kz/14.3)**2.25)**.43
    mask=np.where(x<600,f0,f1)
    edge=smooth((1.055-mask)*61)*smooth((mask-.987)*80)
    panel=smooth((.923-mask)*73)*smooth((abs(y)-7.2)*1.5)
    a=np.where(x<600,x*.34+z*.53,x*.51+z*.37)
    b=np.where(x<600,x*.34-z*.53,x*.21-z*.49)
    cut=np.minimum(np.abs(.5-(a%1)),np.abs(.5-(b%1)))*2.
    base*=(1.-.39*edge-.22*panel-.27*(1-cut)*panel)[:,None]
    h-=.19*edge+panel*(.26-.32*cut)
    rough+=.152*panel+.07*edge
    coat=np.clip(.54-.34*panel-.16*pores+.05*silk,0,1)
    return base,h,rough,coat
colors=np.array([[94,48,20],[42,57,81],[215,216,213],[88,97,104],[246,189,88],[34,27,27],[143,146,144],[13,14,17],[108,20,8]],'f')
metal=np.array([0,.94,1.,.96,1.,.01,.93,.52,.83],'f')
roughs=np.array([.25,.194,.229,.324,.184,.57,.315,.68,.12],'f')
codes=np.array([[145,68,30],[44,110,191],[233,237,246],[81,93,90],[246,199,29],[80,43,52],[131,184,191],[22,24,26],[199,28,46]],'u1')
def alloy(x,y,z,idx):
    a=noise(x*.053,y*.17+z*.23);b=noise(x*.083,z*4.82+y*3.26)
    c=noise(x*2.3,y*5.1+z*4)
    etch=clamp((noise(x*.4,(z+y)*6+x*.27)-2.)*1.2)
    base=colors[idx]*(1+.018*a+.015*b+.013*c-.08*etch)[:,None]
    r=roughs[idx]+.014*a+.014*b+.015*c+.071*etch
    h=.50+.006*b+.005*c-.029*etch
    coat=np.where(idx==BLUE,.36,.055)
    # Fine guilloche on the silversmith's ground, limited to the inset field.
    mask=(idx==DARK)&(abs(y)>18.63)&(x<661)&(x>558)&(z>23)&(z<63)
    a=np.sin(x*3.2+z*3.6+np.sin(z*.8));b=np.cos(x*3.2-z*3.6+np.cos(x*.8))
    k=np.where(mask,clamp((a*b+.2)*1.12),0)
    h-=.040*k;r+=.08*k;base*=1.-.21*k[:,None]
    # Leather end pad.
    h+=np.where(idx==RUBBER,.05*c,0)
    base+=np.where((idx==BLUE)[:,None],np.array([2.,3.,7.])*np.sin(.26*z+.035*x+a*.33)[:,None],0)
    return base,h,r,coat
def save(path,img):
    data=img[::-1]
    if data.ndim==3:data=data[:,:,::-1]
    if not cv2.imwrite(str(path),np.ascontiguousarray(data),[cv2.IMWRITE_PNG_COMPRESSION,3]):raise IOError(path)
def bake(i):
    label=SHEETS[i]
    path=BASE/'Textures'/label;path.mkdir(exist_ok=True,parents=True)
    atlas=np.load(WORK/f'raster{i}.npz')
    ids,ab=atlas['ids'],atlas['ab']
    geom=np.load(WORK/f'bake{i}.npz');p,n,mat=geom['p'],geom['n'],geom['mat']
    valid=ids>=0
    ao=np.load(WORK/f'ao{i}.npy')
    N=4096
    h=np.full((N,N),.50,'f');rough=np.zeros_like(h);coat=np.zeros_like(h)
    col=np.zeros((N,N,3),'u1');ns=np.zeros((N,N,3),'f')
    for j in range(0,N,128):
        sl=slice(j,j+128);ok=valid[sl];k=ids[sl][ok];u,v=ab[sl][ok].T
        if not len(k):continue
        def inter(a):return (a[k,0]*(1-u-v)[:,None]+a[k,1]*u[:,None]+a[k,2]*v[:,None])
        pt=inter(p)
        color,height,r,c=walnut(*pt.T) if not i else alloy(*pt.T,mat[k])
        col[sl][ok]=np.clip(color,2,255).astype('u1')
        rough[sl][ok]=r;h[sl][ok]=height;coat[sl][ok]=c
        ns[sl][ok]=unit(inter(n))
    # Exact nearest-texel dilation. Preserve inter-chart separation and flat margins.
    dist,jump=distance_transform_edt(~valid,return_indices=True)
    sel=(dist>0)&(dist<12)
    ix=tuple(jump[:,sel])
    idx=mat[ids]
    for x in (col,h,rough,idx,ns,ao,coat):x[sel]=x[ix]
    def byte(a):return (clamp(a)*255+.5).astype('u1')
    def store(name,b):save(path/('AP_'+label+'_'+name+'_4K.png'),b)
    ao=cv2.bilateralFilter(ao,5,.12,1.25)
    ao=np.where(dist<12,ao,1.)
    mt=byte(metal[idx]);mt[dist>=12]=0
    mass=codes[idx];mass[dist>=12]=0
    rough=byte(rough)
    store('BaseColor',col);store('AO',byte(ao));store('Roughness',rough);store('Metallic',mt)
    store('ORM',np.dstack([byte(ao),rough,mt]));store('MaterialID',mass)
    store('Coat',byte(coat))
    store('Height16',(clamp(h)*65535).astype(np.uint16))
    edge=np.linalg.norm(ns-cv2.GaussianBlur(ns,(0,0),2.1),axis=2)
    curv=.5+1.6*(h-cv2.GaussianBlur(h,(0,0),1.35))+.35*edge-.46*(1-ao)
    store('Curvature',byte(curv))
    dx=cv2.Sobel(h,cv2.CV_32F,1,0,ksize=3)/8
    dy=cv2.Sobel(h,cv2.CV_32F,0,1,ksize=3)/8
    slope=4.5 if not i else 2.3
    gl=unit(np.dstack([-dx*slope,-dy*slope,np.ones_like(dx)]))
    gl[dist>2]=[0,0,1]
    store('NormalGL',byte(.5+.5*gl));gl[:,:,1]*=-1
    store('NormalDX',byte(.5+.5*gl))
    print('Finished',label,flush=True)
if __name__=='__main__':
    for i in ([int(q) for q in sys.argv[1:]] or [0,1,2]):
        while not (WORK/f'ao{i}.npy').exists():time.sleep(2)
        bake(i)
