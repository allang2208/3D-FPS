from solve import *
mags=[];slides=[];pts=[];labels=[]
def add(label,a,f):
    m=a['actors'][f];mat=inv(m[0]);mags.append(mat@m[9]);slides.append(mat@m[1]);pts.append(deform((mat@a['bones'][f])[None])[0]);labels.append(label)
def write():
    np.savez(work/'options.npz',pts=pts,labels=labels,mags=mags,slide=slides)
def left():
    a=oldclip('idle')
    for z in ['actors','bones']:a[z]=a[z].astype('d')
    de,old=sand()
    for i in range(11):
        b=a['bones'].copy()
        for k,j in index.items():
            if k.endswith('_l') and not k.startswith(('clavicle','upperarm','lowerarm')):
                x=interpolate(old[j],de[j],i/10)
                x[:3,:3]=blend_R(old[None,j,:3,:3],de[None,j,:3,:3],np.array([i/10]))[0]
                b[0,j]=a['actors'][0,0]@x
        add('left%02d'%i,dict(a,bones=b),0)
    for dy in [-.3,0,.3,.6,.9]:
        b=a['bones'].copy()
        for k,j in index.items():
            if k.endswith('_l') and not k.startswith(('clavicle','upperarm','lowerarm')):
                x=de[j].copy()
                if k.startswith(('index','middle','ring','pinky')): x[1,3]+=dy
                b[0,j]=a['actors'][0,0]@x
        add('leftY%.1f'%dy,dict(a,bones=b),0)
def right():
    a=corrected('inspect');f=156
    for sz in (0.,.10,.20,.30,.40,.50,.60):
        b=a['bones'].copy()
        for k,j in index.items():
            if k.endswith('_r') and k.startswith(('middle','ring','pinky')) and not 'metacarpal' in k:
                factor=.46 if k.startswith('middle') else -.54 if k.startswith('ring') else -.45
                b[f,j,:3,3]+=a['actors'][f,0,:3,2]*sz*factor
        add('right%.2f'%sz,dict(a,bones=b),f)
def th():
    for i,opt in enumerate([dict(),dict(spot=(-1.53,-4.7,-4.5),bias=(-.7,.0,1.),slack=.25),dict(spot=(-1.43,-5.98,-5.1),bias=(-1.,.1,.85),slack=.43),dict(spot=(-1.32,-6.22,-5.24)),dict(spot=(-1.13,-6.,-4.68),bias=(-.5,-1.,1.2),slack=.21),dict(spot=(-1.13,-6.17,-5.33),bias=(-1.,-.22,1.),slack=.25),dict(spot=(-1.29,-5.90,-4.93),bias=(-.62,-.5,1.),slack=.4)]):
        for k in ['inspect_empty','inspect_xmag_empty','inspect_xmaglrg_empty']:
            a=oldclip(k)
            for z in ['actors','bones']:a[z]=a[z].astype('d')
            thumb(a,k,**opt);add('thumb%d_%s'%(i,len(k)),a,320)
if __name__=='__main__':
    left();right();th();write()
