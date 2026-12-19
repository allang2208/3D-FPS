from angle import *
from pulse import motion
from scipy.ndimage import gaussian_filter1d
def generate():
    H=np.load(out/'hero.npz');p=H['p'];m=H['m']
    for i in range(127):
        a=1.-ramp(0.,11.,i)+ramp(94.,104.,i)
        rest_adjust(p[i],m[i],2.28*a,-3.6*(1.-ramp(3,18,i)+ramp(84,101,i)))
    # Ease angle changes into the first and last authored frames.
    np.savez(out/'locked.npz',m=m,p=p)
    def idle():
        mat=[];points=[]
        for i in range(181):
            a=2.*np.pi*i/180
            b=.71*np.sin(a)+.29*np.sin(a*2)
            c=.64*(1.-np.cos(a))+.12*np.sin(3*a)
            q=r('xyz',[.26*b,-.27*c,.29*b])
            centre=np.array([1.,30.,-14.])
            adj=M(q,centre-q@centre+[.074*c,.046*c,.154*b])
            cp=m[0].copy()
            cp[:5]=adj@cp[:5]
            cp[5]=cp[5]@M(r('xyz',[-.084*b,.065*c,.056*b]))
            points.append(transform(p[0],adj));mat.append(cp)
        return np.array(points,'f'),np.array(mat,'f')
    x,y=idle()
    np.savez(out/'idle.npz',p=x,m=y)
    a,b=75,60
    pts=np.concatenate((x[-1-a:-1],p,x[1:b+1]))
    mats2=np.concatenate((y[-1-a:-1],m,y[1:b+1]))
    # The two shells occupy the same resting silhouette. Keep the second actor visible after the cut.
    mats2[-b:,[3,4]]=mats2[-b:,[4,3]]
    np.savez(out/'edit.npz',p=pts,m=mats2)
    z=weights**3;z/=z.sum(0,keepdims=True)
    core=z.T@p
    stats=json.loads((out/'pulse.json').read_text())
    stats['R52']=motion(core,m)
    for key in ('mdl','R51','R52'):
        print(key,[stats[key][q]['peak_pct'][0] for q in ['left_travel','right_travel','camera_turn']],flush=True)
    for j in [0,26]:
        a=core[:,j:];u=unit(a[:,3]-a[:,4]);v=unit(a[:,12]-.66*a[:,2]-.34*a[:,3])
        ang=np.degrees(np.arccos(np.sum(u*v,axis=1).clip(-1,1)))
        print('bend',j,pct(ang),ang.argmax())
        stats['R52']['bend_'+str(j)]=[float(d) for d in pct(ang)]
    (out/'timing.json').write_text(json.dumps(stats,indent=2))
if __name__=='__main__':generate()
