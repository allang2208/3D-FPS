from opts import *
for k,label in [('inspect_empty','A'),('inspect_xmaglrg_empty','L')]:
 a=oldclip(k)
 for z in ['actors','bones']:a[z]=a[z].astype('d')
 for i,(spot,bias) in enumerate([((-1.32,-6.22,-5.24),(-.25,-1.,1.)),((-1.24,-6.06,-4.66),(-.25,-.87,1.25)),((-1.04,-5.93,-4.17),(0,-1,1.55)),((-1.09,-6.13,-4.86),(.25,-1.,.71)),((-1.07,-6.03,-4.49),(0,-.72,1.1))]):
    for n,heel in enumerate([[.22,-.32,.1],[.22,-.31,.3],[.28,-.54,.28],[.45,-.55,.5],[0,-.22,.53],[0,-.43,.44],[0,-.32,.2],[0,0,0]]):
        b=dict(a,bones=a['bones'].copy());thumb(b,k,spot,bias,.15,heel)
        add('thumb%s%d.%d'%(label,i,n),b,320)
write()
