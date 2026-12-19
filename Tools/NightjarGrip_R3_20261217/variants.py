from focus import *
from solve import *
st=Detail(1488,1.32)
samples=[{},dict(spot=(-1.55,-4.78,-5.24)),dict(spot=(-1.42,-5.94,-5.04),bias=(-1.,.1,.85),slack=.43),dict(spot=(-1.40,-6.05,-5.37),bias=(-.66,-.65,1.),slack=.28),dict(spot=(-1.58,-4.77,-4.58),bias=(-.78,0.,1.),slack=.23),dict(spot=(-1.16,-6.15,-5.00),bias=(-.25,-1.,1.),slack=.25)]
key='inspect_empty';canvas=Image.new('RGB',(1280,6*193))
for i,opts in enumerate(samples):
    a=oldclip(key)
    for z in ['actors','bones']:a[z]=a[z].astype('d')
    thumb(a,key,**opts)
    ix=[309,320,339,350]
    for j,f in enumerate(ix):
        roi=st.crop(key,f,a,(.33,.62),(.28,.303))
        canvas.paste(Image.fromarray(cv2.resize(roi,(320,193),interpolation=cv2.INTER_AREA)),(j*320,i*193))
    q=inv(a['actors'][ix,9])[:,None]@a['bones'][ix]
    p=deform(q)[:,wts[:,index['thumb_03_l']]>.24]
    sep=np.maximum(np.abs(p[...,0])-.76,-p[...,1]-4.108+.248*p[...,2])
    print(i,np.round(10*sep.min(1),2))
canvas.save(work/'variants.jpg',quality=96)
