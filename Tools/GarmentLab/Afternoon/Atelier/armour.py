"""Articulated ivory shell work. Rigid attachments, scale backing and skived brass returns."""
from needle import *
from scipy.ndimage import gaussian_filter1d
def scale(name,at,wt,seed,accent=True):
    # Round the engraved edge of each lamella. The shank remains embedded in the backing.
    curve=np.array([[-.76,.90],[-.944,.68],[-1.,.14],[-.93,-.24],[-.64,-.56],[-.28,-.885],
                    [.01,-1.09],[.32,-.895],[.65,-.57],[.91,-.26],[1,.19],[.94,.67],[.72,.90],[0.,.965]])
    cnt=len(curve);v=[];tri=[];tex=[]
    for s,depth in [(.87,-.173),(1.,-.063),(.984,.012),(.909,.067),(.58,.124)]:
        for u,h in curve:
            v.append(at(s*u,s*h,depth+.108*(1.-abs(u)*s)))
            tex.append([.5+.483*u*s,.51-.433*h*s])
    v.extend([at(.0,-.048,.35),at(0.,0.,-.21)]);tex.extend([[.507,.56],[.5,.5]])
    for i in range(cnt):
        j=(i+1)%cnt
        tri.extend([[cnt*5,cnt*4+j,cnt*4+i],[cnt*5+1,i,j]])
        for layer in range(4):
            q=cnt*layer
            tri.extend([[q+i,q+j+cnt,q+j],[q+i,q+i+cnt,q+j+cnt]])
    # Shell laminate and a fine gold leaf return below the curve.
    sheet(v,wt,swatch('Pearl',tex),tri,1,name)
    border=np.stack([v[2*cnt+2:2*cnt+11],v[3*cnt+2:3*cnt+11]])
    border+=.032*unit(border-at(0,0,-3.5))
    surface('Chased_shell',border,wt,'Brass',True)
    if accent:
        crest=np.stack([at(0,q,.23+.14*(1.-abs(q)))for q in np.linspace(-.83,.27,6)])
        thin_tube('Pearl_keel',crest,.038,wt,'Book',4)
def coat_field():
    heights=np.arange(82,128.55,.48)
    angles=np.linspace(-1.44,1.44,91)
    position=np.stack([basis.coat.ring(z,angles,.0) for z in heights])
    position=gaussian_filter1d(position,1.2,axis=0)
    def at(angle,z,offset):
        t=(z-heights[0])/.48;c=(angle-angles[0])/(angles[1]-angles[0])
        i=min(max(int(t),0),len(heights)-2);j=min(max(int(c),0),len(angles)-2)
        f=t-i;g=c-j
        p=(1-f)*((1-g)*position[i,j]+g*position[i,j+1])+f*((1-g)*position[i+1,j]+g*position[i+1,j+1])
        p[2]=z
        return p+np.array([np.sin(angle),np.cos(angle),0])*offset
    return at
def plates():
    drift=np.random.default_rng(1318);field=coat_field()
    # The front fastening runs underneath 5 interlocking rows. Gold edging follows the lobes.
    for row in range(5):
        count=[9,10,9,8,7][row]
        span=[.82,.91,.91,.88,.83][row]
        for j,t in enumerate(np.linspace(-span,span,count)):
            z=122.71-2.88*row-.86*np.cos(2*t)+.135*drift.normal()
            w=1.26*span/(count-1);lean=.33*np.sin(2*t)
            def at(u,h,r):
                a=t+w*(u+h*lean)
                b=z+2.05*h-.28*u*np.sign(t)
                clearance=1.14+1.13*np.exp(-((b-116.8)/4.6)**2)
                return field(a,b,clearance+r+.43*(1.-h))
            wt=mix(basis.coat.wt(at(0,0,0)),basis.coat.wt(at(0,.67,0)),.49)
            scale('Scale_'+str(row),at,wt,j,j%2==0)
    # Paired descending waist tassets overlap the coat instead of bridging the split.
    for sign in (-1,1):
        for row in range(4):
            for col in range(4-row):
                center=.296+col*.19+row*.024
                z=101.77-3.16*row-2.65*(.91-center)
                def at(u,h,r):
                    angle=sign*center+.123*u+sign*.049*h
                    zz=z+h*2.28+sign*.55*u
                    return field(angle,zz,.95+.42*(1.-h)+r)
                scale('Scale_hip',at,basis.coat.wt(at(0,.22,0)),row,col==0)
        # Sweep diagonal ranks up to each shoulder. Keep the wrist and elbow clear.
        p,w,N=M.all_layers['Sleeve_'+('l'if sign==1 else 'r')]
        for row in range(3):
            for j in range(5):
                i=12+row*2
                k=(10 if sign>0 else 30)+(j-2)*3+(row%2)
                mid=p[i,k];D=N[i,k];U=unit(p[i-1,k]-p[i+1,k]);X=unit(np.cross(D,U))
                def at(u,h,r):
                    return mid+1.91*u*X+U*(2.05*h+.16*u*sign)+D*(1.10-.20*u*u+.4*(1-h)+r)
                scale('Shell_epaulette',at,w[i,k],j,j==2)
def gauntlets():
    for side,sign in [('l',1),('r',-1)]:
        hand=joints['hand_'+side];knuckles=[joints[f+'_01_'+side] for f in ['index','middle','ring','pinky']]
        F=unit(knuckles[1]-hand);X=unit(knuckles[0]-knuckles[3])
        D=unit(np.cross(F,X))*sign
        # Turn along the dorsum; all knuckles continue to obey the native finger weights.
        if D[0]*sign<0:D=-D
        X=unit(np.cross(D,F));wt=solid('hand_'+side)
        for j in (0,1,2):
            C=hand+F*(3.05+j*1.48)+D*1.52
            u,t=square(5,12);cross=(u-.5)*2.
            pts=C+X*(cross*(2.21+j*.29))[...,None]+F*((t-.5)*1.81+cross**2*.28)[...,None]
            pts+=D*(.26*(1-cross**2)+t*.079-j*.06)[...,None]
            surface('Dorsal_lame',pts,wt,'Brass')
            thin_tube('Engraved_joint',pts[0]+D*.031,.053,wt,'Boot',4)
        for bone in ['index','middle','ring','pinky']:
            P=joints[bone+'_01_'+side];Q=joints[bone+'_02_'+side]
            axis=unit(Q-P);x=unit(np.cross(axis,D))
            y=unit(np.cross(x,axis));name=bone+'_01_'+side
            for i in [-1,1]:disc('Knuckle_pivot',P+x*i*.846,x*i,.19,.112,solid(name),'Brass',8)
            path=np.stack([P+(Q-P)*z+y*.816 for z in [.28,.53,.76]])
            thin_tube('Finger_ridge',path,.051,solid(name),'Boot',4)
