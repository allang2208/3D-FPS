"""A laid scale is a curved, closed leaf. Row direction is from the buried root toward its tip."""
from needle import basis, M, sheet, grid, mix, unit, np, smooth, map_coordinates
from armour import coat_field

# A common parameter domain keeps the edge of a leaf on the next rank even on a tapered support.
X=np.array([-1.,-.895,-.63,-.26,0.,.26,.63,.895,1.])
T=np.array([0.,.20,.46,.69,.87,1.])
if globals().get('compact'):
    X=np.array([-1.,-.79,-.298,0.,.298,.79,1.])
    T=np.array([0.,.29,.62,.88,1.])
n=len(X);m=len(T);size=m*n
ids=np.arange(size).reshape(m,n)
border=np.r_[ids[0,:-1],ids[:-1,-1],ids[-1,:0:-1],ids[:0:-1,0]]
A=grid(m,n)
# The loops run in the same direction as the perimeter of the top face.
B=np.arange(len(border))+size
wall=[]
for ring,following in ((border,B),(B,border+size+len(B))):
    for i in range(len(ring)):
        j=(i+1)%len(ring)
        wall.extend([[ring[j],ring[i],following[i]],[ring[j],following[i],following[j]]])
F=np.vstack((A,wall,A[:,::-1]+size+len(B)))
x,t=np.meshgrid(X,T)
x=x.ravel();t=t.ravel()
u=np.r_[x*.957,x[border]*.994,x*.929]
v=np.r_[.014+.968*t,t[border],.019+.951*t]
edge=np.r_[np.zeros(size),np.full(len(B),-.061),np.full(size,-.143)]
def leaf(tag,tile,profile,weight,depth=1.):
    # Do not taper both sides to a triangle. The shoulders of each scallop
    # still cover the seam while its point descends over the middle of the next joint.
    tip=1.-((u*u+.006)**.708-.006**.708)/(1.006**.708-.006**.708)
    drop=v*(1.073+.514*tip)
    rise=.468*drop+(.066*(1-u*u)+.071*np.exp(-23*u*u))*(.52+.48*v)+edge
    base,normal=profile(.5*u,drop)
    P=base+normal*rise[:,None]*depth
    tex=(np.array([tile%4,tile//4])+np.stack([.5+.45*u,.05+.9*v],axis=1))*.25
    i=size//2+n//2
    outward=np.dot(np.cross(P[i+1]-P[i-1],P[i+n]-P[i-n]),normal[i])
    sheet(P,weight,tex,F if outward>0 else F[:,::-1],3,tag)

def drape():
    field=coat_field()
    def torso(angle,z,clearance):
        rays=np.stack([np.sin(angle),np.cos(angle),np.zeros_like(angle)],-1)
        q=np.stack([field(a,h,r) for a,h,r in zip(angle,z,clearance)])
        return q,rays
    def mount(fn):
        q,_=fn(np.zeros(2),np.array([.12,.82]))
        return mix(*basis.coat.wt(q),.38)
    # Five ranks, alternating centres and joints, over a continuous shallow V.
    # Angle depends on the total descent, not the row, so the rows never walk apart.
    def breast(col,y):
        a=.209*col*(1.-.085*smooth((y-2.85)/2.8))
        z=124.91-2.815*y-1.41*np.cos(2.*a)-.72*np.sin(a)*smooth((y-2.7)/2.5)
        return torso(a,z,1.017+.986*np.exp(-((z-116.8)/4.25)**2))
    for row,count in enumerate([9,8,9,8,9]):
        for j in range(count):
            c=j-(count-1)*.5
            def at(s,d):return breast(c+s,row+d)
            leaf('Scale_breast_%02d'%row,(j*5+row*7)%16,at,mount(at))
    for sign in (-1,1):
        side='l' if sign>0 else 'r'
        # The two fans keep the coat opening clear and tuck up beneath the angled belt.
        def flank(col,y):
            a=sign*(.652+col*.192-.022*y)
            z=103.5-2.905*y+2.44*(np.abs(a)-.74)-1.10*np.sin(a)-.72*np.cos(col*.96)
            return torso(a,z,.66+.165*smooth(y/.69))
        for row,count in enumerate([4,5,4,3,2]):
            for j in range(count):
                c=j-(count-1)*.5
                def at(s,d):return flank(c+s,row+d)
                leaf('Scale_flank_'+side,(j*3+row*5+3*sign)%16,at,mount(at),.94)
        # Project the whole plate (including both ends) onto the sleeve. The outside
        # follows a deeper arc than the inside, leaving the underarm and elbow free.
        p,w,N=M.all_layers['Sleeve_'+side]
        centre=10 if sign>0 else 30
        def shoulder(col,y):
            k=centre+col*(3.16-.082*y)
            i=10.63+2.32*y+.88*np.cos(col*.88)
            def interp(q):
                return np.stack([map_coordinates(axis,[i,k],order=1,mode='nearest')
                                 for axis in q.transpose(2,0,1)],axis=-1)
            D=unit(interp(N))
            return interp(p)+.475*D,D
        for row,count in enumerate([5,6,5,4]):
            for j in range(count):
                c=j-(count-1)*.5
                def at(s,d):return shoulder(c+s,row+d)
                # Use a single local binding per leaf. Hinges are between plates.
                i=round(10.63+2.32*row+.88*np.cos(c*.88))
                k=round(centre+c*(3.16-.082*row))
                wt=mix(w[i,k],w[i+2,k],.57)
                leaf('Shell_mantle_'+side,(j*7+row*3+sign)%16,at,wt,.87)
