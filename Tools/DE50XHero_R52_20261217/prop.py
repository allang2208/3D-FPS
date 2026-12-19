"""A solid stylised animation insert. All geometry is cosmetic, with closed caps and an original trim sheet."""
from base import *
from PIL import Image,ImageDraw,ImageFont
import cv2
def art():
    Q=4096
    tex=out/'Rig'/'Maps';tex.mkdir(exist_ok=True,parents=True)
    rng=np.random.default_rng(52)
    # Square UV sheet. The two large islands cover opposed faces.
    a=np.zeros((Q,Q,3),'u1');a[:]=[58,64,74]
    mat=np.full((Q,Q),173,'u1');spec=np.full((Q,Q),108,'u1')
    h=np.full((Q,Q),112,'u1')
    def panel(box,r,vals):
        x1,y1,x2,y2=[int(v) for v in box]
        for arr,col in zip((a,h,mat,spec),vals):
            cv2.rectangle(arr,(x1+r,y1),(x2-r,y2),col,-1)
            cv2.rectangle(arr,(x1,y1+r),(x2,y2-r),col,-1)
            for x in (x1+r,x2-r):
                for y in (y1+r,y2-r):cv2.circle(arr,(x,y),r,col,-1,cv2.LINE_AA)
    colors=[
    ((64,70,78),110,194,101),((36,41,48),100,168,126),((88,94,103),127,197,91),
    ((30,33,38),112,126,133),((120,127,137),130,212,89),((170,124,74),110,184,112),
    ((48,51,56),101,110,136),((72,80,91),119,188,98)]
    for j,c in enumerate(colors):panel((j*512,3620,j*512+510,4095),0,c)
    for k,x in enumerate([0,1472]):
        panel((x+12,10,x+1458,3588),120,colors[0])
        panel((x+95,205,x+1369,3485),65,((81,87,94),108,188,98))
        panel((x+105,215,x+1359,3475),56,colors[1])
        panel((x+124,234,x+1340,3456),47,colors[0])
        for a1,a2 in [(206,327),(1120,1241)]:
            panel((x+a1,605,x+a2,3070),55,((43,47,53),80,175,111))
            panel((x+a1+10,619,x+a2-10,3056),43,((83,89,97),132,190,96))
            panel((x+a1+24,636,x+a2-18,3042),32,((70,76,87),144,192,95))
        for j in range(4):
            y=1040+j*355;cx=x+729
            for rad,col,level in [(72,(84,90,99),125),(64,(43,48,57),100),(53,(25,30,36),83),(38,(42,47,54),83)]:
                cv2.circle(a,(cx,y),rad,col,-1,cv2.LINE_AA);cv2.circle(h,(cx,y),rad,level,-1,cv2.LINE_AA)
            cv2.line(a,(cx+117,y),(cx+203,y),(128,134,141),9,cv2.LINE_AA)
        for j in range(3):
            y=2765+j*55;cv2.line(a,(x+546,y),(x+912,y),(113,118,121),12)
        cv2.putText(a,'AX / 05',(x+422,559),cv2.FONT_HERSHEY_DUPLEX,4.7,(172,171,160),9,cv2.LINE_AA)
        cv2.putText(h,'AX / 05',(x+422,559),cv2.FONT_HERSHEY_DUPLEX,4.7,94,9,cv2.LINE_AA)
        cv2.putText(a,'V 9',(x+585,2650),cv2.FONT_HERSHEY_DUPLEX,4,(145,150,155),7,cv2.LINE_AA)
    for j in range(2):
        x=2950+565*j
        panel((x,0,x+555,3599),0,colors[0])
        for y in (385,458,531,604,677,750):
            panel((x+112,y,x+442,y+40),18,colors[1])
        panel((x+203,994,x+351,3026),56,colors[1]);panel((x+220,1011,x+334,3008),40,colors[7])
    for _ in range(2900):
        x,y=rng.integers(4,Q-6,2);d=rng.integers(3,48)
        if y<3620 and abs(x%1472-730)<435 and rng.uniform()<.88:continue
        cv2.line(a,(x,y),(x+rng.integers(-d,d),y+d),tuple(map(int,rng.integers(60,119,3))),1,cv2.LINE_AA)
    noise=rng.normal(0,3,(Q,Q)).astype('f')
    streaks=cv2.GaussianBlur(noise,(1,45),0)*2.7
    patch=cv2.resize(rng.normal(0,2,(72,72)).astype('f'),(Q,Q),interpolation=cv2.INTER_CUBIC)
    rgb=np.clip(a.astype('f')+(noise+streaks+patch)[:,:,None],0,255).astype('u1')
    H=cv2.GaussianBlur(h.astype('f'),(19,19),4)
    y,x=np.gradient(H+noise*.085+streaks*.088)
    nm=unit(np.stack([-x,y,np.full_like(x,5.0)],2))
    orm=np.stack((np.clip(247+np.minimum(H-110,0)*1.2,0,255),np.clip(spec+noise+patch*3+streaks,0,255),mat),2).astype('u1')
    for label,value in [('BaseColor',rgb),('NormalGL',(nm*127.5+127.5).astype('u1')),('ORM',orm),('Height',(H*257).astype('uint16'))]:
        Image.fromarray(value).save(tex/('T_AW52_'+label+'.png'),compress_level=2)
def shell():
    P=[];F=[];U=[];K=[]
    def loft(profiles,ma,side_uv=False,angle=0.,pos=(0,0,0),orientation=np.eye(3)):
        n=32;rings=[];x0=len(P)
        for z,a,b,bevel in profiles:
            ring=[]
            for k in range(4):
                for th in np.linspace(np.pi*.5*k,np.pi*.5*(k+1),n//4):
                    x=(a-bevel)*(1 if k in [0,3] else -1)+bevel*np.cos(th)
                    y=(b-bevel)*(1 if k<2 else -1)+bevel*np.sin(th)
                    ring.append(len(P));P.append(orientation@np.array([x,y,z+y*angle])+pos)
            rings.append(ring)
        def add(t,m,idx=0):
            F.append(t);K.append(m)
            if m<0:
                uv=[]
                for j in t:
                    x,y,z=P[j]
                    if idx==0:u=733-y*341
                    if idx==1:u=2205+y*341
                    if idx==2:u=3227-x*211
                    if idx==3:u=3792+x*211
                    uv.append([u/4096.,1-(3530-z*322)/4096.])
            else:
                uv=[[((m+.5)*512+P[j][0]*92+P[j][1]*12)/4096.,(202+P[j][1]*48+P[j][2]*5)/4096.] for j in t]
            U.append(uv)
        for j in range(len(rings)-1):
            for k in range(n):
                v=(k+1)%n;i0,i1=rings[j],rings[j+1]
                q=(i0[k],i0[v],i1[v],i1[k])
                x,y,z=np.mean([P[i] for i in q],axis=0)
                idx=(0 if x<0 else 1) if abs(x/1.18)>abs(y/1.95) else (2 if y<0 else 3)
                m=ma if isinstance(ma,int) else ma[j]
                add([q[0],q[1],q[2]],m,idx);add([q[2],q[3],q[0]],m,idx)
        for ring,m in [(rings[0][::-1],3),(rings[-1],2)]:
            center=len(P);P.append(np.mean([P[i] for i in ring],axis=0))
            for i in range(n):add([center,ring[i],ring[(i+1)%n]],m)
    loft([(.06,1.09,1.86,.28),(.22,1.16,1.965,.27),(.42,1.18,1.97,.24),(8.84,1.18,1.97,.24),(9.36,1.15,1.925,.27),(9.92,1.05,1.77,.29),(10.43,1.03,1.67,.28),(10.53,.965,1.60,.25),(10.57,.82,1.47,.23)],[1,2,-1,-1,-1,0,4,1])
    loft([(9.22,1.14,1.91,.27),(9.25,1.17,1.96,.28),(9.35,1.17,1.96,.28),(9.4,1.14,1.91,.27)],[2,1,4])
    loft([(9.45,1.10,1.86,.28),(9.47,1.145,1.918,.27),(9.52,1.14,1.91,.27),(9.54,1.1,1.82,.27)],[1,4,2])
    loft([(-.23,1.13,1.94,.21),(.0,1.26,2.19,.26),(.24,1.26,2.19,.26),(.30,1.22,2.13,.25),(.36,1.18,2.01,.23)],[1,3,2,1],False,.14)
    loft([(-.46,1.18,2.42,.28),(-.40,1.33,2.56,.29),(-.33,1.395,2.65,.31),(-.18,1.41,2.69,.32),(-.085,1.35,2.61,.3),(-.062,1.30,2.56,.27)],[3,2,6,7,4],False,.239)
    loft([(-.463,.8,1.9,.26),(-.461,.95,2.11,.29),(-.432,1.,2.18,.3)],1,False,.239)
    for a in (-1,1):
        for y in (-1.38,1.38):
            loft([(-.012,.042,3.25,.036),(.016,.082,3.38,.06),(.043,.077,3.36,.055),(.074,.04,3.30,.034)],[1,2,7],pos=(a*1.18,y,5.05),orientation=r('y',90*a)@r('z',90))
        loft([(-.01,.104,.56,.082),(.016,.098,.514,.082),(.031,.077,.49,.072)],[3,5],pos=(a*1.179,0,8.25),orientation=r('y',90*a))
    P=np.array(P,dtype='f');F=np.array(F,'i');U=np.array(U,'f')
    # Smooth only adjacent faces with a shallow break. Retain the section edges.
    T=P[F];vec=unit(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]));ns=np.zeros_like(T)
    link=[[] for p in P]
    for t,tri in enumerate(F):
        for i in tri:link[i].append(t)
    for t,tri in enumerate(F):
        for j,i in enumerate(tri):
            near=vec[link[i]];ns[t,j]=unit(near[near@vec[t]>.83].mean(0))
    np.savez(out/'Shell.npz',co=P,vi=F.ravel(),tri=np.arange(F.size,dtype='i').reshape(-1,3),norm=ns.reshape(-1,3),uv=U.reshape(-1,2),mid=np.zeros(len(F),'i'),ma=['AW52'],indices=F)
    print('shell',len(F),'triangles')
def grid():
    from field import volume
    m=np.load(out/'Shell.npz')
    points=m['co'].astype('d');tri=m['indices'];o=points.min(0)-.5;step=.038
    cells=np.zeros(np.ceil((points.max(0)+.52-o)/step).astype(int),np.int16)
    volume((points-o)/step,tri,cells)
    mask=cells.cumsum(axis=0,dtype=np.int16)>0
    d=edt(~mask).astype('f')-edt(mask).astype('f')
    np.savez(out/'Shell_grid.npz',sdf=gaussian_filter((d-.5*np.sign(d))*step,.74),origin=o,step=step)
if __name__=='__main__':shell();grid();art()
