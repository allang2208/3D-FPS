from pads9 import *
from relax6 import band,spread_mask,correct_fold
def solve(n):
    first=n+'Fit'
    a=np.load(work/(first+'.npz'));p,m,b=a['p'],a['m'],a['bones']
    t=np.arange(len(m))
    fl=np.load(work/(first+'_pairs.npz'))['mask']
    if n=='inspect':
        # Film offset shifts the rear edge of the enlarged floorplate into the palm heel.
        for j in range(128,417):
            g=smooth(128,143,j)*smooth(416,398,j)
            x,y,z=xform(p[j],inv(m[j,3])).T
            v=np.exp(-((x+1.21)/1.43)**2-((y+3.2)/1.61)**2-((z+.96)/1.57)**2)*(~right)
            p[j]+=np.outer(g*v,m[j,3,:3,:3]@[-.23,-.24,-.54])
    if n=='reload':
        # Keep the nested handoff together. The larger pad needs a small clearance at its pass by the right palm.
        old=np.load(w7/'reload.npz')
        raw=old['p']
        for j in range(89,137):
            u=smooth(89,105,j)*smooth(136,122,j)
            direction=m[j,4,:3,:3]@np.array([.29,1.15,0.])
            m[j,4,:3,3]+=u*direction
            x,y,z=xform(raw[j],inv(m[j,4])).T
            mask=smooth(5.6,1.,np.sqrt(x*x+y*y))*smooth(-5.,.1,z)*smooth(16.,11.,z)
            mask[right]=0
            p[j]+=np.outer(mask*u,direction)
            p[j,right]+=(raw[j,right]-p[j,right])*u
        fl[:,right]=0
    if n=='empty':
        # Resolve extension from the same source axis as the approved R8 inspect.
        clip=Clip(n);world=clip.sample(t/180)
        base=inv(world[:,clip.names.index('tag_pistol_offset')])
        loc=base@world[:,clip.names.index('j_index_ri_3')]
        ext=gaussian_filter1d(smooth(.25,.935,loc[:,0,0]),1.6)
        sample=np.load(w8/'inspect.npz');q=sample['bones'];mm=sample['m'];surf=sample['p']
        end=inv(mm[600,0]);begin=inv(mm[0,0])
        ideal=xform(surf[600],end);neutral=xform(surf[0],begin)
        grip=weight([k for k in bones if k.endswith('_r') and not k.startswith(('lowerarm','upperarm','clavicle'))])
        finger=weight([k for k in bones if k.endswith('_r') and k.startswith(('thumb','index','middle','pinky','ring'))])
        aa=smooth(.05,.86,grip)*(.56+.44*smooth(.1,.76,finger))
        for i in range(len(t)):
            # Reduce the overall correction close to the two-hand neutral pose.
            w=smooth(1.,12.,i)*smooth(325.,298.,i)
            if w>.001:
                target=xform(neutral+(ideal-neutral)*ext[i],m[i,0])
                p[i]+=aa[:,None]*w*(target-p[i])
        for j,k in enumerate(bones):
            if not k.endswith('_r') or not k.startswith(('index','middle','pinky','ring','thumb')):continue
            r0=begin@q[0,j];r1=end@q[600,j]
            dest=mat(turn(np.repeat(r0[None,:3,:3],len(t),0),np.repeat(r1[None,:3,:3],len(t),0),ext),r0[:3,3]+ext[:,None]*(r1[:3,3]-r0[:3,3]))
            dest=m[:,0]@dest
            strength=smooth(1,12,t)*smooth(325,298,t)
            b[:,j,:3,3]+=(dest[:,:3,3]-b[:,j,:3,3])*strength[:,None]
            b[:,j,:3,:3]=turn(b[:,j,:3,:3],dest[:,:3,:3],strength)
        for i in range(229,287):
            a0=smooth(229,243,i)*smooth(287,271,i);x,y,z=xform(p[i],inv(m[i,1])).T
            top=np.exp(-((x-1.)/1.55)**2-((y-33.)/2.35)**2-((z+2.75)/1.3)**2)*(~right)
            low=np.exp(-((x+2.04)/1.65)**2-((y-31.)/2.35)**2-((z+7.3)/1.7)**2)*(~right)
            p[i]+=np.outer(top*a0,m[i,1,:3,2]*.49)+np.outer(low*a0,m[i,1,:3,0]*(-.41))
        prev=np.load(work/'last.npz')
        # The last-shot end and reload start share the original registration.
        for i in range(14):
            g=smooth(14,0,i)
            target=xform(prev['p'][-1],m[i,0]@inv(prev['m'][-1,0]))
            for s in (True,False):
                w=g*float(s or i<6)
                if not s:w=smooth(6,0,i)
                part=right==s
                p[i,part]+=(target[part]-p[i,part])*w
        # Only blend skin near the hand. Keep the entire arm skeleton continuous at the join.
        for i in range(10):
            anchor=m[i,0]@inv(prev['m'][-1,0])@prev['bones'][-1]
            g=smooth(10,0,i)
            b[i,:,:3,:3]=turn(b[i,:,:3,:3],anchor[:,:3,:3],g)
            b[i,:,:3,3]+=g*(anchor[:,:3,3]-b[i,:,:3,3])
    folds=band(spread_mask((fl&2)>0,12,9.),5,1.5)
    for i in np.where(folds.max(1)>.001)[0]:
        v=folds[i,:,None]
        for _ in range(32):p[i]+=.64*v*(W@p[i]-p[i])
    for i in range(0,len(p),156):
        sel=slice(i,i+156)
        order=(0,1,2,3,4,0) if n=='reload' else (3,0,1,2,3,0)
        project(p[sel],m[sel],.044,order,6)
        envelope(p[sel],m[sel],order,.067)
    np.savez(work/(n+'B.npz'),p=p,m=m,bones=b,contact=a['contact'])
    print('next',n,flush=True)
if __name__=='__main__':
    for n in sys.argv[1:]:solve(n)
