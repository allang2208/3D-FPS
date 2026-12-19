from base import *
from solve import W,spread,G,correct,report
from anatomy import ch
from scipy.ndimage import map_coordinates
from scipy.sparse import coo_matrix,diags
from scipy.interpolate import PchipInterpolator as Curve,CubicSpline
def unitv(v):return v/max(np.linalg.norm(v),1.e-12)
def orientation(x,z):
    x=-unitv(np.asarray(x,'d'));y=unitv(np.cross(z,x))
    return np.stack([x,y,np.cross(x,y)],1)
def fingerpose(h,wrist,R,axes):
    dst=ch.guide(h,np.array(wrist,'d'),R,{})
    for name,directions in axes.items():
        p=dst[name+'_01_l'][0]
        for k,dr in enumerate(directions,1):
            key=name+'_0'+str(k)+'_l'
            axisdir=[-.02,-.1,-1.] if name!='thumb' else [-.28,.4,-.94]
            if name=='thumb' and k==1:axisdir=[0,1,-.27]
            if wrist[1]<10:
                if name!='thumb':axisdir=[.425,.36,-1.]
                elif k==1:axisdir=[-.47,1,-.45]
                else:axisdir=[-.87,.46,-.62]
            q=orientation(dr,axisdir)
            dst[key]=(p.copy(),q)
            if k<3:
                child=name+'_0'+str(k+1)+'_l'
                p=p+unitv(np.asarray(dr,'d'))*np.linalg.norm(h[child][0]-h[key][0])
    return dst
idle=fingerpose(ch.neutral,[-7.42,31.59,-15.84],ch.rot(-8,12,-9),{
 'thumb':[(.42,1,.53),(1,.88,.035),(.23,1,-.13)],
 'index':[(1,.38,-.087),(.98,.04,-.08),(.90,-.4,-.04)],
 'middle':[(1,.31,-.022),(.98,-.26,.012),(.90,-.64,-.028)],
 'ring':[(1,.34,-.09),(.96,-.232,-.013),(.84,-.48,.009)],
 'pinky':[(1,.38,-.32),(.85,-.46,-.03),(.25,-1,.01)]})
def grip(op=0):
    # Pose in the moving artwork's local frame.
    raw=ch.transform(ch.loose,ch.rot(0,0,-29),np.zeros(3))
    original=ch.rot(0,0,-29)@np.array([-2.46,-3.84,-7.31])+[0,0,4.2]
    d=op
    h=fingerpose(raw,original+[-.60,.53,.10],np.eye(3),{
     'thumb':[(.36,-.28,.92),(.27,.78,.74),(-.015,.81,.26)],
     'index':[(.945,-.248,.451),(.77,-.80,.20),(-.045,-1,.05)],
     'middle':[(.78,-.49,.259),(.26,-1,.16),(-.13,-1,.08)],
     'ring':[(.68,-.68,.20),(.06,-1,.10),(-.24,-1,.10)],
     'pinky':[(.58,-.84,-.15),(-.09,-1,.035),(-.36,-1,.04)]})
    return h
closed=grip()
def openpose(src,amount=1.):
    h={k:(p.copy(),q.copy()) for k,(p,q) in src.items()}
    for i,digit in enumerate(['index','middle','ring','pinky','thumb']):
        pivot=None
        rot=np.eye(3)
        for k in [1,2,3]:
            nm=digit+'_0'+str(k)+'_l';q=src[nm][1]
            if k==1:pivot=src[nm][0]
            else:pivot+=rot@(src[nm][0]-src[prev][0])
            rot=r('z',amount*((7+9*(k==2)) if i!=4 else (-11 if k==2 else -6)))@rot
            h[nm]=(pivot.copy(),rot@q);prev=nm
    return h
def inframe(h,m):return ch.transform(h,m[:3,:3],m[:3,3])
def curve(x,pts):return Curve(*[np.array([q[0] for q in pts]),np.array([q[1:] for q in pts])])(x)
def gripT(pose,display,cam):
    local=inframe(pose,invert(display))
    result=ch.skin(local,(display[:3,:3],display[:3,3]))
    q=ch.smooth(result,4,.45)
    fac=spread((weights[:,1]+weights[:,4]*.32+weights[:,6]*.42),7)[LI]
    q+=(ch.smooth(q,20,.59)-q)*np.clip(fac*1.8,0,1)[:,None]
    q+=(ch.smooth(q,19,.58)-q)*np.clip(.85*ch.finger_weight('ring_metacarpal','pinky_metacarpal','ring_01','pinky_01'),0,1)
    return transform(q,display)
def makegrids():
    L=[]
    for name in ('Display','Crown','Accent','Shell','Shell'):
        grid=np.load((out if name=='Shell' else w)/(name+'_grid.npz'))
        L.append((grid['sdf'],grid['origin'],float(grid['step'])))
    return L
fields=makegrids()
def pad_lip(p,m,amp=1.):
    u=transform(p[LI],invert(m))
    x,y,z=u.T
    f=np.exp(-((x+1.17)/1.47)**2-((y-1.72)/1.69)**2-((z-.18)/1.72)**2)
    u+=np.array([-.77,.12,.08])*f[:,None]*amp
    p[LI]=transform(u,m)
def tighten(p,m,margin=.12):
    for j in (0,3,4,0):
        tr=invert(m[:,j]).astype('f')
        correct(p,side,tr,*fields[j],G.indptr,G.indices,margin,11)
def rh():
    p=before[0].copy()
    x,y,z=p.T
    def radial(x0,y0,z0,sx,sy,sz):return np.exp(-((x-x0)/sx)**2-((y-y0)/sy)**2-((z-z0)/sz)**2)
    j=weights
    # Restore the outer palm silhouette where it was compressed against the side panel.
    p[:,0]+=.63*radial(1.45,31,-15.,1.3,2.05,4.6)-.32*radial(-1.58,36.6,-17.55,1.42,1.2,2.25)-.19*radial(-1.75,33.13,-10.1,1,1.65,1.25)
    p[:,2]+=.145*spread(j[:,38:41].sum(1))-.165*spread(j[:,42:45].sum(1))-.26*spread(j[:,46:49].sum(1))
    p+=spread((spread(p,5)-p)*(.49+.48*spread(j[:,46:49].sum(1)))[:,None],1)
    # Smooth folded distal skin only.
    palm=ch.P-ch.rig.ref_t['pinky_01_r'];axisZ=ch.rig.ref_q['pinky_01_r'].as_matrix()[:,2]
    T=unitv(ch.rig.ref_t['pinky_03_r']-ch.rig.ref_t['pinky_01_r'])
    t=palm@T
    width=palm@np.cross(axisZ,T)
    depth=palm@axisZ
    curv=CubicSpline([-1.,0.,1.5,3.7,5.85,7.1,8.6,10],[[4.47,33.6,-18.07],[4.43,34.65,-18.32],[3.58,36.34,-18.55],[1.48,37.88,-18.75],[-.67,37.88,-18.64],[-2.43,37.46,-18.75],[-2.94,35.99,-18.94],[-2.76,34.,-19.]])
    baseC=curv(t);tan=unit(curv(t,1));b=unit(np.cross(tan,[0,0,1]));c=np.cross(b,tan)
    profile=baseC+b*(width+.43*np.clip(t*.25,0,1))[:,None]*.91+c*(depth[:,None]*.91-.115)
    f=spread(j[:,46:49].sum(1),2)
    f=np.clip(f*1.4,0,1)*np.clip(t*.67+.15,0,1)
    p+=f[:,None]*(profile-p)
    p+=spread(j[:,46:49].sum(1),5)[:,None]*(spread(p,4)-p)*.54
    return p
def refine(p,m,tucked):
    # Pressure correction on soft tissue of the palm; bone lengths and wrist anchors stay put.
    u=transform(p[LI],invert(m[0]))
    x,y,z=u.T
    pad=np.exp(-((x+3.33)/2.25)**2-((y-34.98)/2.42)**2-((z+17.33)/2.9)**2)
    u[:,0]-=tucked*(.96*pad+.61*np.exp(-((x+3)/1.38)**2-((y-37.61)/1.39)**2-((z+18.89)/1.36)**2))
    u[:,1]+=.36*tucked*np.exp(-((x-2.75)/1.35)**2-((y-39.2)/1.65)**2-((z+18.9)/1.25)**2)
    p[LI]=transform(u,m[0])
    return p
def snapshot():
    raw=[];mx=[]
    for j in range(3):
        row=cam0[[0,441,459][j]].astype('d')
        row[3]=row[0]@rest if j!=1 else M()*1.e-6
        row[4]=M()*1.e-6 if j!=1 else cam0[441,4]@M(pos=[-9,0,0])@rest@M(pos=[0,0,-2.6])
        row[3:,3,3]=1
        mx.append(row)
        p=transform(rh(),row[0])
        l=gripT(inframe(idle,row[0]) if j!=1 else inframe(closed,row[4]),row[0],row[5])
        p[LI]=l
        if j==1:pad_lip(p,row[4])
        raw.append(refine(p,row,j!=1))
    p=np.array(raw,'f');m=np.array(mx,'f')
    np.savez(out/'rough.npz',p=p,m=m)
    tighten(p,m,.122)
    np.savez(out/'fit.npz',p=p,m=m)
    for h in [idle,closed]:
        for k,(pt,t) in h.items():
            if 'metacarpal' not in k:print(k,pt.round(2),end=' ')
        print()
if __name__=='__main__':snapshot()
