from depth import *
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
def finish(n):
    a=np.load(work/(n+'.npz'))
    p,m,b,g=a['p'],a['m'],a['bones'],a['contact']
    pressure=np.load(work/n/'inset_cm.npy')
    # Only the transient entry into the two-hand pose requires additional clearance.
    extent=np.clip(pressure-.097,0,.75)
    amount=np.maximum(gaussian_filter1d(maximum_filter1d(extent,3),1.18),extent)
    for i in np.flatnonzero(amount>.001):
        x,y,z=xform(p[i],inv(m[i,0])).T
        weight=np.exp(-((x+3.25)/2.25)**2-((y-34.2)/4.8)**2-((z+15.)/4.12)**2)
        weight*=smooth(0.,-2.5,x)*(~right)
        p[i]+=np.outer(weight*amount[i],m[i,0,:3,:3]@[-1.43,.055,-.04])
    np.savez(work/(n+'.npz'),p=p,m=m,bones=b,contact=g)
if __name__=='__main__':
    for n in ['equip','inspect']:
        finish(n);probe(n);measure(n)
