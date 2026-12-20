from fit import *
from scipy.optimize import least_squares
b=mesh("BodySK");I=b.idx
hand=I['hand_l']
def below(n):
    out=[n]
    for i in range(n+1,len(b.parents)):
        if b.parents[i] in out:out.append(i)
    return np.array(out)
def rot(a):
 return R.from_rotvec(np.radians(a)).as_matrix()
def shift(m,ids,r,origin):
    m[ids,:3,3]=(m[ids,:3,3]-origin)@r.T+origin
    m[ids,:3,:3]=r@m[ids,:3,:3]
fingers=['index','middle','ring','pinky','thumb']
children={(f,k,s):below(I[f+'_%02d_'%k+s]) for f in fingers for k in [1,2,3] for s in ['l','r']}
def bend(m,s,ang):
    h=I['hand_'+s];r=m[h,:3,:3]
    for i,f in enumerate(fingers):
        for j in range(3):
            if i==4:
                x=ang[12+j*3:15+j*3]
            else:x=[0,0,-ang[i*3+j]]
            ids=children[f,j+1,s]
            shift(m,ids,r@rot(x)@r.T,m[ids[0],:3,3].copy())
def finger_fit(radius,deg):
    # Anatomical phalanges on the real Smith skin. Keep the hand's reference metacarpal arcs.
    base=b.inv[hand]@b.rest
    h=b.verts([2]);h=h[b.v[h,0]>0]
    mtx=b.S[h]
    w=mtx[:,3::4]
    groups=[]
    for f in fingers:
        ids=children[f,1,'l'];groups.append(np.flatnonzero(np.asarray(w[:,ids].sum(1)).ravel()>.52))
    def skin(ang):
        m=base.copy()
        bend(m,'l',ang)
        return mtx@(m@b.inv)[:,:3,:].transpose(0,2,1).reshape(-1,3)
    guess=np.r_[np.tile([17.,35.,25.],4),[0.,-24.,-25.,-16.,-22.,-24.,0.,0.,-24.],9.8,2.45+radius]
    guess[:21]=np.array({**read("grips"),**read("grips2")}[str(radius)][:21])
    guess[9]=-16
    guess[-2:]=[9.45,2.72+radius]

    def residual(x):
        v=skin(x)
        a=math.radians(deg)
        gap=np.hypot((v[:,0]-x[-2])*math.cos(a)+v[:,2]*math.sin(a),v[:,1]+x[-1])-radius
        out=[np.minimum(gap-.10,0)*2.,np.array([gap[ids].min()-.13 for ids in groups])*6]
        for j in range(5):
            pts=groups[j];rr=np.sort(gap[pts]);out.append(np.array([rr[30]-.18,rr[90]-.39])*1.4)
        out.append((x-guess)*np.r_[np.ones(12)*.013,np.ones(9)*.009,.46,.6])
        return np.concatenate(out)
    bounds=(np.r_[np.tile([-29.,-15.,-15.],4),np.full(9,-68.),8.7,1.90+radius],np.r_[np.tile([54.,68.,56.],4),np.full(9,68.),11.1,3.25+radius])
    bounds[1][9]=0.
    bounds[1][-2]=10.15
    res=least_squares(residual,guess,bounds=bounds,ftol=.0005,max_nfev=34,diff_step=1.e-4)
    x=res.x
    print(radius,x.round(2),'gap',res.fun[:len(h)].min(),res.cost,flush=True)
    return x
if __name__=="__main__":
 data={}
 for r,d in [(2.65,18),(2.65,14),(2.65,23),(1.93,16),(1.93,24),(1.93,10),(2.82,12),(1.55,16),(1.99,10),(2.65,10)]:
    data[f"{r}_{d}"]=finger_fit(r,d)
    save("angle_grips",data)
