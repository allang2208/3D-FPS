"""V26. Transfer from the moving lower chain eye to the original hand socket."""
from pathlib import Path
import sys,json,numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.optimize import least_squares
from scipy.sparse import diags,eye,kron,vstack
from scipy.interpolate import PchipInterpolator
root=Path(sys.argv[1]);b=root/'Master'
bind=json.loads((b/'bind.json').read_text());names=list(bind)
a={s:np.array(v[1],float) for s,v in bind.items()}
parent={s:v[0] for s,v in bind.items()}

H=np.load(b/'hands.npz')
mount=json.loads((b/'mount.json').read_text())
basis=np.load(b/'layout.npz')['handBasis']
def parts(x):return dict(zip(names,x.swapaxes(0,1)))
def collect(m):return np.stack([m[k] for k in names],1)
def q(m,k):return m[k][...,:3,:3]
def loc(m,k):return q(m,k)@a[k]+m[k][...,:3,3]
def tr(r):return r.swapaxes(-2,-1)
def mv(r,v):return np.einsum('...ij,...j->...i',r,v)
def norm(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(1.e-9,norm(x)[...,None])
def dot(x,y):return (x*y).sum(-1)
def angle(x,y):return np.degrees(np.arccos(dot(unit(x),unit(y)).clip(-1.,1.)))
def turn(d):return Rot.from_rotvec(np.deg2rad(d)).as_matrix()
def euler(d):return Rot.from_euler('xyz',d,degrees=True).as_matrix()
def aim(x,y):
    u,v=unit(x),unit(y)
    return turn(unit(np.cross(u,v))*angle(x,y)[...,None])
def mix(U,V,x):return turn(np.degrees(Rot.from_matrix(V@tr(U)).as_rotvec())*x[:,None])@U
def blend(u,v,x):return u+(v-u)*x[:,None]
def ramp(f,i,j):
    z=np.clip((f-i)/(j-i),0.,1.)
    return z*z*z*(10-15*z+6*z*z)
def curve(f,rows):
    d=np.array(rows,float)
    return PchipInterpolator(d[:,0],d[:,1:],axis=0)(np.clip(f,d[0,0],d[-1,0]))
def put(k,r,p):
    M=np.tile(np.eye(4),(len(r),1,1));M[:,:3,:3]=r;M[:,:3,3]=p-r@a[k]
    return M
def place(m,k,r):
    p=parent[k];m[k]=put(k,r,loc(m,p)+q(m,p)@(a[k]-a[p]))
def local(m,k,r):place(m,k,q(m,parent[k])@r)
def rel(m,k):return tr(q(m,parent[k]))@q(m,k)
def follow(m,k,src):m[k]=m[parent[k]]@np.linalg.inv(src[parent[k]])@src[k]
def triad(x,side):
    e=unit(x);n=unit(np.cross(x,side))
    return np.stack([e,np.cross(n,e),n],-1)

gripOffset=H['right_center']-a['hand_r']
def grip(m):
    W=q(m,'hand_r')
    return loc(m,'hand_r')+W@gripOffset,W@basis
def chain_end(m):
    G,D=grip(m)
    return G+40*D[:,:,2]
def length_err(m,anchors):return norm(chain_end(m)-anchors)
def arm_parts(side):
    joints=[s+'_'+side for s in ('upperarm','lowerarm','hand','middle_01')]
    f,g,p=np.diff([a[k] for k in joints],axis=0)
    return f,g,p,unit(np.cross(f,g)),angle(f,g)
F,G,palm,hinge,bend=arm_parts('r')
# Encode only two independent upper-arm tilt angles, a twist about the humerus,
# the elbow hinge, forearm pronation and wrist deviation in hand space.
def forward(x,side='r'):
    f,g,p,N,base=arm_parts(side)
    v=unit(f)
    u=mv(turn(np.c_[x[:,:2],np.zeros(len(x))]),v)
    A=turn(u*x[:,2,None])@aim(v,u)
    B=A@turn((x[:,3]-base)[:,None]*N)@turn(x[:,4,None]*unit(g))
    C=B@turn(x[:,5:8])
    return A,B,C
def pose_arm(m,x,side):
    for k,r in zip(('upperarm','lowerarm','hand'),forward(x,side)):place(m,k+'_'+side,r)

inputs=root/'Inputs'
def encode_dir(d,side='r'):
    v=unit(arm_parts(side)[0])
    def bend_angle(t):return (mv(turn(np.c_[t.reshape(-1,2),np.zeros(len(d))]),v)-unit(d)).ravel()
    guess=np.degrees(Rot.from_matrix(aim(v,d)).as_rotvec())[:,:2]
    return least_squares(bend_angle,guess.ravel(),jac_sparsity=kron(eye(len(d)),np.ones((3,2))),max_nfev=14).x.reshape(-1,2)
def source_arm(m,side='r'):
    f,g,p,N,base=arm_parts(side)
    U,V,W=[q(m,k+'_'+side) for k in ('upperarm','lowerarm','hand')]
    u=U@f;v=V@g
    tilt=encode_dir(u,side)
    twist=dot(np.degrees(Rot.from_matrix(U@tr(aim(f,u))).as_rotvec()),unit(u))
    flex=angle(u,v)
    lower=U@turn((flex-base)[:,None]*N)
    roll=np.degrees(Rot.from_matrix(tr(lower)@V).as_rotvec())@unit(g)
    deviation=np.degrees(Rot.from_matrix(tr(V)@W).as_rotvec())
    return np.c_[tilt,twist,flex,roll,deviation]

def pre(key='Change'):
    data=np.load(inputs/(key+'.npz'))
    src=parts(data['poses'])
    eye=data['stoneP']+data['stoneR']@mount['eye']
    S=loc(src,'upperarm_r')
    return data,src,eye,S

def solve(src,eyelet):
    # The two axe trajectories are preserved. Reach after release with the
    # clavicle leading, palm open until the shaft is between the fingers.
    body={k:v.copy() for k,v in src.items()}
    frames=np.arange(len(body['root']))
    reach=ramp(frames,179,197)*(1-ramp(frames,205,224))
    place(body,'clavicle_r',euler(np.c_[reach*0,-13.*reach,-19.*reach])@q(src,'clavicle_r'))
    section=slice(173,233)
    f=frames[section]
    n=len(f)
    pre={k:v[section] for k,v in src.items()}
    pose={k:v[section] for k,v in body.items()}
    previous=source_arm(pre)
    ref=eyelet[section]
    C=q(pose,'clavicle_r')
    shoulder=loc(pose,'clavicle_r')+C@(a['upperarm_r']-a['clavicle_r'])
    keep=ramp(f,175,189)*(1-ramp(f,214,229))
    want=curve(f,[(174,-2,8,14,88,70,13,3,-12),(184,7,38,24,86,58,9,1,-7),
        (191,27,36,44,96,53,5,-4,1),(198,38,16,57,115,57,-3,-12,6),
        (204,33,15,59,114,56,-5,-11,7),(211,13,20,54,109,55,0,-11,5),
        (220,-33,40,54,90,50,9,-14,-2),(231,*previous[-2])])
    seed=blend(previous,want,keep)
    hand=curve(f,[(174,14,-217,118),(182,-109,-144,92),(188,-187,-114,103),
        (193,-207,-87,122),(197,-188,-72,143),(200,-180,-68,146),
        (204,-179,-70,151),(210,-174,-85,171),(216,-157,-122,204),
        (223,-137,-150,221),(231,-110,-163,229)])
    direction=unit(curve(f,[(174,-.2,-.91,.18),(184,-.1,-.56,.68),
        (193,.08,-.16,.99),(200,.14,.10,.98),(210,.06,.29,.96),(225,.14,.32,.95)]))
    active=ramp(f,176,187)*(1.-ramp(f,217,230))
    close=ramp(f,188,197)*(1.-ramp(f,205,216))
    carry=ramp(f,193,197)
    tighten=ramp(f,208,220)
    goal=curve(f,[(196,165),(199,164),(202,160),(206,156),(212,160),(220,167),(232,167)])[:,0]
    pos=lambda x:np.maximum(0,x)
    def err(x):
        u,v,h=forward(x)
        E=shoulder+u@F;W=E+v@G;P=W+h@gripOffset;D=h@basis[:,2]
        L=norm(P+40*D-ref)
        roll=angle((aim(C@F,E-shoulder)@C)@hinge,u@hinge)
        return np.column_stack([(x-want)*active[:,None]/[34,24,27,24,30,24,24,24],
            (P-hand)*active[:,None]*(.09+.074*close[:,None]),(D-direction)*active[:,None]*(3.+4*close[:,None]),
            (L-goal)*carry*(1.-ramp(f,220,229))*.68,pos(L-167.8)*carry*2.1,
            pos(x[:,3]-117)*active,pos(33.-x[:,3])*active,
            pos(abs(x[:,4])-63)*active,pos(norm(x[:,5:])-18.)*active,
            pos(roll-41)*active*.83,pos(angle(v@G,h@palm)-19)*active,
            pos(E[:,0]-shoulder[:,0]+21.)*active*.44,
            pos(61.-norm(W-loc(pose,'head')))*active,
            pos(53.-norm(E-loc(pose,'chest')))*active,
            pos(48.-norm(P-loc(pose,'calf_r')))*active])
    cols=np.repeat((f>175)&(f<230),8)
    size=seed.size
    ops=[diags(c,np.arange(len(c))*8,shape=(size-8*(len(c)-1),size))
        for c in ([-1.,1.],[1.,-2.,1.],[-1.,3.,-3.,1.])]
    J=vstack([kron(eye(n),np.ones((err(seed).shape[1],8))),*(abs(o) for o in ops)],format='csr')[:,cols]
    def loss(z):
        s=seed.ravel().copy();s[cols]=z
        return np.r_[err(s.reshape(n,8)).ravel(),.17*(ops[0]@s),1.15*(ops[1]@s),1.4*(ops[2]@s)]
    opt=least_squares(loss,seed.ravel()[cols],jac_sparsity=J,diff_step=1.e-5,max_nfev=54,ftol=1.e-6)
    X=seed.copy();X.ravel()[cols]=opt.x
    pose_arm(pose,X,'r')
    for k in ('upperarm_r','lowerarm_r','hand_r'):body[k][176:230]=pose[k][3:-3]
    for j,left in enumerate(H['keys'].tolist()):
        k=left[:-1]+'r'
        # Index and middle stop the swing; the thumb traps the shaft last.
        lag=[1.35,0.,.15,.55,.92][j//3]+.12*(j%3)
        curl=ramp(frames,196.8+lag,203.2+lag)
        old=rel(src,k)
        angles=mix(np.tile(np.eye(3),(len(frames),1,1)),np.tile(old[205],(len(frames),1,1)),curl)
        local(body,k,mix(old,angles,ramp(frames,189,196)*(1-ramp(frames,205,211))))
    follow(body,'grip_r',src)
    for k in names:
        body[k][:176]=src[k][:176]
        body[k][230:]=src[k][230:]
    return body,X
if __name__=='__main__':
    data,src,A,S=pre()
    body,X=solve(src,A);p,r=grip(body)
    for i in [177,181,186,190,193,195,197,199,201,203,205,207,210,213,217,220,225,229]:
        x=X[i-173]
        print(i,'hand/axis/length/angles',*np.r_[p[i],100*r[i,:,2],norm(p[i]+40*r[i,:,2]-A[i]),x[:5],norm(x[5:])].round().astype(int))
