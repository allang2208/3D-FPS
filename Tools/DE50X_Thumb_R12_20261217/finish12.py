"""Maintain the proximal pad thickness as the grip turns across the view."""
from volume12 import *
def finish():
    data=np.load(root12/'full.npz')
    p=data['p'];b=data['bones']
    for i in range(38,303):
        q=xform(p[i,idx],h[i])
        r=h[i]@b[i,THUMB]
        y=unit(r[2,:3,3]-r[1,:3,3])
        across=unit(-np.cross(y,np.cross([1.,0.,0.],y)))
        u=(q-r[1,:3,3])@y
        v=(q-r[1,:3,3])@across
        x=q[:,0]
        strength=smooth(38.,69.,i)*smooth(118.,86.,i)+smooth(211.,250.,i)*smooth(303.,271.,i)*.80
        anchor=(smooth(-1.94,-2.65,x)*smooth(.31,.78,w)*smooth(-.3,1.6,u)*smooth(4.25,2.33,u))
        corr=np.outer((-.24+.38*np.tanh((v-.03)*2.45))*strength*anchor,across)
        for _ in range(7):corr+=.33*(G@corr-corr*weights1[:,None])
        p[i,idx]+=corr@M[i,0,:3,:3].T
    np.savez(root12/'new.npz',p=p,m=M,bones=b,contact=data['contact'])
if __name__=='__main__':finish()
